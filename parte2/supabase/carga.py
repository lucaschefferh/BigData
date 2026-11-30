"""Carga no Supabase: schema -> dimensões -> fato (COPY em lotes) -> agregadas -> índices -> views -> ANALYZE.

Lê Parquet de data/gold/servico/ (gerado por spark/07_recorte.py) e credenciais de .env (nunca impressas).
Registra o tempo de cada etapa em benchmarks/cargas.csv. Cria o usuário somente leitura do painel.
Uso: python supabase/carga.py
"""
import csv
import io
import os
import secrets
import time
from pathlib import Path

import duckdb
import psycopg
import pyarrow.csv as pacsv
from dotenv import load_dotenv, set_key

RAIZ = Path(__file__).resolve().parents[1]
load_dotenv(RAIZ / ".env")
SERV = RAIZ.parent / "data" / "gold" / "servico"
LOTE = 100_000
REGISTRO = RAIZ / "benchmarks" / "cargas.csv"


def conectar():
    return psycopg.connect(
        host=os.environ["SUPABASE_HOST"], port=os.environ["SUPABASE_PORT"], dbname=os.environ["SUPABASE_DB"],
        user=os.environ["SUPABASE_USER_ESCRITA"], password=os.environ["SUPABASE_PASSWORD_ESCRITA"],
        sslmode="require", connect_timeout=30, autocommit=True)


def registrar(etapa, tabela, linhas, segundos):
    novo = not REGISTRO.exists()
    with open(REGISTRO, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if novo:
            w.writerow(["servico", "etapa", "tabela", "linhas", "tempo_s"])
        w.writerow(["supabase", etapa, tabela, linhas, round(segundos, 2)])
    print(f"  [{etapa}] {tabela}: {linhas:,} linhas em {segundos:.1f}s", flush=True)


def copiar(con, tabela, colunas, consulta):
    """COPY em lotes de LOTE linhas a partir de um resultado do DuckDB (Arrow), sem passar por pandas."""
    t0 = time.perf_counter()
    leitor = duckdb.connect().sql(consulta).fetch_arrow_reader(LOTE)
    n = 0
    with con.cursor() as cur, cur.copy(f"COPY dw.{tabela} ({', '.join(colunas)}) FROM STDIN (FORMAT csv)") as cp:
        for lote in leitor:
            buf = io.BytesIO()
            pacsv.write_csv(lote, buf, pacsv.WriteOptions(include_header=False))
            cp.write(buf.getvalue())
            n += lote.num_rows
    registrar("carga", tabela, n, time.perf_counter() - t0)


def pq(nome):
    return f"read_parquet('{SERV}/{nome}/*.parquet')"


def executar_arquivo(con, nome):
    t0 = time.perf_counter()
    con.execute((RAIZ / "supabase" / nome).read_text(encoding="utf-8"))
    registrar("ddl", nome, 0, time.perf_counter() - t0)


def main():
    con = conectar()
    executar_arquivo(con, "schema.sql")

    copiar(con, "dim_tempo", ["tempo_sk", "ano_edicao", "ano_aplicacao", "mes_aplicacao", "mes_ano_prova", "periodo", "data_aplicacao"],
           f"SELECT tempo_sk, ano_edicao, ano_aplicacao, mes_aplicacao, mes_ano_prova, periodo, "
           f"make_date(ano_aplicacao, mes_aplicacao, 1) AS data_aplicacao FROM {pq('dim_tempo')} ORDER BY 1")
    for tab, cols in {
        "dim_geografia": ["municipio_sk", "codigo_municipio", "nome_municipio", "codigo_uf", "sigla_uf", "nome_uf", "regiao"],
        "dim_perfil": ["perfil_sk", "faixa_etaria_grupo", "sexo", "cor_raca", "situacao_conclusao", "treineiro", "renda_letra",
                       "renda_faixa", "renda_sm", "internet_em_casa", "computador_em_casa", "escolaridade_mae",
                       "tipo_escola_declarada", "perfil_vinculado"],
        "dim_escola": ["escola_sk", "rede_escola", "rede_grupo", "localizacao_escola"],
        "dim_participacao": ["participacao_sk", "presenca_cn", "presenca_ch", "presenca_lc", "presenca_mt",
                             "situacao_redacao", "lingua_estrangeira"],
    }.items():
        copiar(con, tab, cols, f"SELECT {', '.join(cols)} FROM {pq(tab)} ORDER BY 1")

    cols_f = ["ano", "tempo_sk", "municipio_prova_sk", "municipio_escola_sk", "perfil_sk", "escola_sk", "participacao_sk",
              "nota_cn", "nota_ch", "nota_lc", "nota_mt", "nota_redacao", "comp1", "comp2", "comp3", "comp4", "comp5",
              "presente_dia1", "presente_dia2", "faltou_algum_dia", "branco_cn", "branco_ch", "branco_lc", "branco_mt",
              "redacao_valida", "redacao_inconsistente", "suspeita_duplicata", "duplicata_aparente_ausente"]
    copiar(con, "fato_inscricao", cols_f, f"SELECT {', '.join(cols_f)} FROM {pq('fato_inscricao')}")

    for tab, cols in {
        "agg_uf_ano": ["ano", "codigo_uf", "sigla_uf", "regiao", "inscritos", "presentes_dia1", "taxa_falta_algum_dia",
                       "media_mt", "media_redacao", "populacao", "inscritos_100mil_hab"],
        "agg_municipio_ano": ["ano", "codigo_municipio", "nome_municipio", "sigla_uf", "inscritos", "presentes_dia1",
                              "media_mt", "media_redacao", "populacao", "inscritos_100mil_hab"],
        "agg_renda_rede_uf_ano": ["ano", "sigla_uf", "rede_grupo", "renda_faixa", "inscritos", "presentes_dia1",
                                  "taxa_falta_algum_dia", "media_mt", "media_redacao"],
        "agg_absenteismo_perfil": ["ano", "sexo", "cor_raca", "faixa_etaria_grupo", "renda_faixa", "inscritos",
                                   "faltaram_algum_dia"],
    }.items():
        copiar(con, tab, cols, f"SELECT {', '.join(cols)} FROM {pq(tab)}")

    executar_arquivo(con, "indices.sql")
    executar_arquivo(con, "views.sql")
    t0 = time.perf_counter()
    con.execute("ANALYZE")
    registrar("analyze", "(todas)", 0, time.perf_counter() - t0)

    # Usuário somente leitura para o painel (senha gerada e gravada no .env; nunca impressa)
    if not os.environ.get("SUPABASE_PASSWORD_LEITURA"):
        senha = secrets.token_urlsafe(18)
        con.execute(f"CREATE ROLE painel_leitura LOGIN PASSWORD '{senha}'")
        projeto = os.environ["SUPABASE_USER_ESCRITA"].split(".", 1)[1]
        set_key(str(RAIZ / ".env"), "SUPABASE_USER_LEITURA", f"painel_leitura.{projeto}")
        set_key(str(RAIZ / ".env"), "SUPABASE_PASSWORD_LEITURA", senha)
        print("  usuário painel_leitura criado e salvo no .env")
    con.execute("GRANT USAGE ON SCHEMA dw TO painel_leitura")
    con.execute("GRANT SELECT ON ALL TABLES IN SCHEMA dw TO painel_leitura")
    con.execute("ALTER ROLE painel_leitura SET default_transaction_read_only = on")
    con.close()


if __name__ == "__main__":
    main()
