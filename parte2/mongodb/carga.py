"""Carga no MongoDB Atlas (banco dw_enem) a partir do MESMO recorte do Supabase (data/gold/servico/).

Modelo de documentos (decisões no relatório, seção 6.3):
  fatos          1 documento por inscrição do recorte, DESNORMALIZADO, com CHAVES CURTAS (o nome de cada campo é gravado
                 em todo documento; o M0 tem 512 MB contando o dataSize sem compressão de TODOS os bancos do cluster):
                   t {a: ano, m: mês}   l {mun, uf, reg}   p {id, sx, cor, fe, rf, tr, v}   e {r: rede, loc}
                   pa {sit: situação da redação, lc: presença}   n {cn, ch, lc, mt, red}   f {d1, fa, rv}
                 Embutido: o que as consultas filtram/agrupam. Referenciado: p.id -> dim_perfil (atributos largos).
                 Fora do documento (só na Gold e no Supabase): competências, flags de qualidade, presença por prova
                 (exceto LC), município da escola.
  dim_perfil     só os perfis referenciados pelo recorte (dimensão completa = 97.113 no Supabase)
  dim_geografia  municípios IBGE (5.572)
  agg_*          as 4 agregadas exatas da Gold completa
Valores nulos são OMITIDOS do documento (economiza espaço; $avg/$sum ignoram campos ausentes).
Credenciais de .env (nunca impressas). Tempos em benchmarks/cargas.csv. Aborta se a cota do cluster (todos os bancos) passar de 480 MB.
Uso: python mongodb/carga.py
"""
import csv
import os
import time
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote_plus

import duckdb
from dotenv import load_dotenv
from pymongo import ASCENDING, MongoClient

RAIZ = Path(__file__).resolve().parents[1]
load_dotenv(RAIZ / ".env")
SERV = RAIZ.parent / "data" / "gold" / "servico"
LOTE = 5_000
LIMITE_MB = 480
REGISTRO = RAIZ / "benchmarks" / "cargas.csv"


def cliente(escrita=True):
    u, s = ("MONGO_USER_ESCRITA", "MONGO_PASSWORD_ESCRITA") if escrita else ("MONGO_USER_LEITURA", "MONGO_PASSWORD_LEITURA")
    uri = (f"mongodb+srv://{quote_plus(os.environ[u])}:{quote_plus(os.environ[s])}@{os.environ['MONGO_HOST']}"
           "/?retryWrites=true&w=majority")
    return MongoClient(uri, serverSelectionTimeoutMS=30000)


def registrar(etapa, colecao, linhas, segundos):
    novo = not REGISTRO.exists()
    with open(REGISTRO, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if novo:
            w.writerow(["servico", "etapa", "tabela", "linhas", "tempo_s"])
        w.writerow(["mongodb_atlas", etapa, colecao, linhas, round(segundos, 2)])
    print(f"  [{etapa}] {colecao}: {linhas:,} em {segundos:.1f}s", flush=True)


def pq(nome):
    return f"read_parquet('{SERV}/{nome}/*.parquet')"


def sem_nulos(d):
    """Remove chaves nulas (recursivamente); documentos vazios também saem."""
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            v = sem_nulos(v)
            if not v:
                continue
        if isinstance(v, Decimal):  # BSON não tem Decimal Python; os agregados usam double
            v = float(v)
        if v is not None:
            out[k] = v
    return out


def documento(r):
    return sem_nulos({
        "t": {"a": r["ano_edicao"], "m": r["mes_aplicacao"]},
        "l": {"mun": r["nome_municipio"], "uf": r["sigla_uf"], "reg": r["regiao"]},
        "p": {"id": r["perfil_sk"], "sx": r["sexo"], "cor": r["cor_raca"], "fe": r["faixa_etaria_grupo"],
              "rf": r["renda_faixa"], "tr": r["treineiro"], "v": r["perfil_vinculado"]},
        "e": {"r": r["rede_grupo"], "loc": r["localizacao_escola"]},
        "pa": {"sit": r["situacao_redacao"], "lc": r["presenca_lc"]},
        "n": {"cn": r["nota_cn"], "ch": r["nota_ch"], "lc": r["nota_lc"], "mt": r["nota_mt"], "red": r["nota_redacao"]},
        "f": {"d1": r["presente_dia1"], "fa": r["faltou_algum_dia"], "rv": r["redacao_valida"]},
    })


def tamanho(db):
    """(dataSize, storageSize, indexSize) em MB do banco dw_enem."""
    s = db.command("dbStats", scale=1024 * 1024)
    return s["dataSize"], s["storageSize"], s["indexSize"]


def cota_total_mb(cli):
    """O Atlas M0 conta dataSize + indexSize (sem compressão) de TODOS os bancos do cluster."""
    total = 0.0
    for nome in cli.list_database_names():
        if nome in ("local", "admin", "config"):
            continue
        s = cli[nome].command("dbStats", scale=1024 * 1024)
        total += s["dataSize"] + s["indexSize"]
    return total


def carregar_simples(db, nome, consulta, id_campo=None):
    t0 = time.perf_counter()
    db[nome].drop()
    leitor = duckdb.connect().sql(consulta).fetch_arrow_reader(20_000)
    n = 0
    for lote in leitor:
        docs = [sem_nulos(d) for d in lote.to_pylist()]
        if id_campo:
            for d in docs:
                d["_id"] = d.pop(id_campo)
        db[nome].insert_many(docs, ordered=False)
        n += len(docs)
    registrar("carga", nome, n, time.perf_counter() - t0)


def main():
    cli = cliente()
    db = cli["dw_enem"]
    carregar_simples(db, "dim_geografia", f"SELECT * FROM {pq('dim_geografia')}", "municipio_sk")
    carregar_simples(db, "dim_perfil", f"SELECT * FROM {pq('dim_perfil')} WHERE perfil_sk IN "
                     f"(SELECT DISTINCT perfil_sk FROM {pq('fato_inscricao')})", "perfil_sk")
    for a in ("agg_uf_ano", "agg_municipio_ano", "agg_renda_rede_uf_ano", "agg_absenteismo_perfil"):
        carregar_simples(db, a, f"SELECT * FROM {pq(a)}")

    consulta = f"""
        SELECT f.*, t.ano_edicao, t.mes_aplicacao, t.periodo,
               g.codigo_municipio, g.nome_municipio, g.sigla_uf, g.regiao,
               p.sexo, p.cor_raca, p.faixa_etaria_grupo, p.renda_faixa, p.treineiro, p.perfil_vinculado,
               e.rede_escola, e.rede_grupo, e.localizacao_escola,
               pa.presenca_cn, pa.presenca_ch, pa.presenca_lc, pa.presenca_mt, pa.situacao_redacao, pa.lingua_estrangeira
        FROM {pq('fato_inscricao')} f
        JOIN {pq('dim_tempo')} t ON t.tempo_sk = f.tempo_sk
        JOIN {pq('dim_geografia')} g ON g.municipio_sk = f.municipio_prova_sk
        JOIN {pq('dim_perfil')} p ON p.perfil_sk = f.perfil_sk
        JOIN {pq('dim_escola')} e ON e.escola_sk = f.escola_sk
        JOIN {pq('dim_participacao')} pa ON pa.participacao_sk = f.participacao_sk
        ORDER BY f.ano"""
    db["fatos"].drop()
    t0 = time.perf_counter()
    n = 0
    for i, lote in enumerate(duckdb.connect().sql(consulta).fetch_arrow_reader(LOTE)):
        db["fatos"].insert_many([documento(r) for r in lote.to_pylist()], ordered=False)
        n += lote.num_rows
        if i % 20 == 0:
            usado = cota_total_mb(cli)
            print(f"    {n:,} docs | cota usada no cluster (todos os bancos): {usado:.0f} MB", flush=True)
            if usado > LIMITE_MB:
                raise SystemExit(f"ABORTADO: {usado:.0f} MB > {LIMITE_MB} MB após {n:,} documentos")
    registrar("carga", "fatos", n, time.perf_counter() - t0)

    t0 = time.perf_counter()
    f = db["fatos"]
    f.create_index([("t.a", ASCENDING), ("l.uf", ASCENDING)], name="ix_ano_uf")
    f.create_index([("t.a", ASCENDING), ("p.rf", ASCENDING), ("e.r", ASCENDING)], name="ix_ano_renda_rede")
    f.create_index([("t.a", ASCENDING), ("l.reg", ASCENDING)], name="ix_ano_regiao")
    db["agg_uf_ano"].create_index([("ano", ASCENDING), ("sigla_uf", ASCENDING)], name="ix_ano_uf")
    db["agg_municipio_ano"].create_index([("ano", ASCENDING), ("media_redacao", -1)], name="ix_ano_media_redacao")
    registrar("indices", "(todas)", 0, time.perf_counter() - t0)

    dados, armaz, idx = tamanho(db)
    print(f"cota total do cluster: {cota_total_mb(cli):.0f} MB de 512 MB")
    print(f"dataSize {dados:.1f} MB | storageSize {armaz:.1f} MB | indexSize {idx:.1f} MB")
    with open(RAIZ / "benchmarks" / "tamanho_atlas.csv", "w", newline="") as fcsv:
        w = csv.writer(fcsv)
        w.writerow(["metrica", "mb"])
        w.writerows([("dataSize", round(dados, 2)), ("storageSize", round(armaz, 2)), ("indexSize", round(idx, 2))])
        for c in db.list_collection_names():
            s = db.command("collStats", c, scale=1024 * 1024)
            w.writerow([f"{c}.storageSize", round(s["storageSize"], 2)])
            w.writerow([f"{c}.totalIndexSize", round(s["totalIndexSize"], 2)])
            w.writerow([f"{c}.avgObjSize_bytes", s.get("avgObjSize", 0)])


if __name__ == "__main__":
    main()
