"""Limpeza e tratamento: bronze → silver (+ agregados gold) e log de limpeza.

Uso:
    python parte1/src/limpeza.py

Saídas:
    data/silver/resultados/ano=<ano>/dados.parquet     uma linha por inscrição (2019–2024)
    data/silver/participantes/ano=<ano>/dados.parquet  perfil harmonizado (2019–2024)
    data/gold/*.parquet                                agregados UF × ano para os gráficos
    reports/log_limpeza.csv / .md                      problema · decisão · justificativa · linhas afetadas
    reports/integracao.csv                             registros que não casaram com o IBGE

Estratégia: **marcar em vez de apagar**. Nenhuma inscrição é removida da silver; indicadores
(treineiro, prova em branco, redação válida, suspeita de duplicata) permitem que cada
análise aplique o recorte adequado. Os registros impossíveis têm o valor anulado.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import enem  # noqa: E402

LOG: list[dict] = []
IBGE = enem.BRONZE / "ibge"

# Mês/ano de aplicação (o ENEM 2020 foi aplicado em jan/2021 por causa da pandemia)
MES_ANO_PROVA = {2019: "2019-11", 2020: "2021-01", 2021: "2021-11", 2022: "2022-11",
                 2023: "2023-11", 2024: "2024-11"}


def registrar(problema: str, decisao: str, justificativa: str, linhas: int) -> None:
    LOG.append({"problema": problema, "decisao": decisao, "justificativa": justificativa,
                "linhas_afetadas": int(linhas or 0)})


def case(col: str, mapa: dict, senao: str = "NULL") -> str:
    ramos = " ".join(f"WHEN '{k}' THEN {v if v == 'NULL' else repr(v)}" for k, v in mapa.items())
    return f"CASE {col} {ramos} ELSE {senao} END"


def faixas_etarias() -> tuple[str, str]:
    dom = pd.read_parquet(enem.BRONZE / "enem" / "dominios.parquet")
    rot = dom[(dom.variavel == "TP_FAIXA_ETARIA") & (dom.ano == 2024)].set_index("codigo").rotulo
    grupo = {}
    for cod in rot.index:
        c = int(cod)
        grupo[cod] = ("até 17 anos" if c <= 2 else "18 anos" if c == 3 else "19 a 20 anos" if c <= 5
                      else "21 a 25 anos" if c <= 10 else "26 a 35 anos" if c <= 12 else "36 anos ou mais")
    return case("TP_FAIXA_ETARIA", rot.to_dict()), case("TP_FAIXA_ETARIA", grupo)


REGIAO = case("LEFT(CO_UF_PROVA, 1)", {"1": "Norte", "2": "Nordeste", "3": "Sudeste",
                                       "4": "Sul", "5": "Centro-Oeste"})
REDE = case("TP_DEPENDENCIA_ADM_ESC", {"1": "federal", "2": "estadual", "3": "municipal",
                                       "4": "privada"}, "'não informada'")
REDE_GRUPO = ("CASE WHEN TP_DEPENDENCIA_ADM_ESC IN ('1','2','3') THEN 'pública' "
              "WHEN TP_DEPENDENCIA_ADM_ESC = '4' THEN 'privada' ELSE 'não informada' END")
PRESENCA = {"0": "faltou", "1": "presente", "2": "eliminado"}
STATUS_RED = {"1": "sem problemas", "2": "anulada", "3": "cópia do texto motivador",
              "4": "em branco", "6": "fuga ao tema", "7": "não atendimento ao tipo textual",
              "8": "texto insuficiente", "9": "parte desconectada"}
COR = {"0": "não declarado", "6": "não declarado", "1": "branca", "2": "preta", "3": "parda",
       "4": "amarela", "5": "indígena"}
CONCLUSAO = {"1": "já concluiu", "2": "concluirá no ano", "3": "concluirá após o ano",
             "4": "não concluiu nem cursa"}
# Faixas de renda: mesmas letras em múltiplos do salário mínimo em todos os anos
RENDA_SM = {"A": 0, "B": 0.5, "C": 1.25, "D": 1.75, "E": 2.25, "F": 2.75, "G": 3.5, "H": 4.5,
            "I": 5.5, "J": 6.5, "K": 7.5, "L": 8.5, "M": 9.5, "N": 11, "O": 13.5, "P": 17.5,
            "Q": 25}
RENDA_FAIXA = {**dict.fromkeys("AB", "1. até 1 SM"), **dict.fromkeys("CDE", "2. 1 a 2,5 SM"),
               **dict.fromkeys("FGH", "3. 2,5 a 5 SM"), **dict.fromkeys("IJKLM", "4. 5 a 10 SM"),
               **dict.fromkeys("NOPQ", "5. mais de 10 SM")}
ESC_MAE = {**dict.fromkeys("ABC", "fundamental incompleto ou menos"), "D": "fundamental completo",
           "E": "médio completo", **dict.fromkeys("FG", "superior completo"), "H": "não sabe"}


def sql_perfil(renda: str, internet: str, computador: str) -> str:
    """Colunas de perfil decodificadas (mesmo SQL para 2019–2023 e PARTICIPANTES 2024)."""
    faixa, faixa_grupo = faixas_etarias()
    return f""",
        {faixa} AS faixa_etaria, {faixa_grupo} AS faixa_etaria_grupo,
        {case('TP_SEXO', {'F': 'feminino', 'M': 'masculino'})} AS sexo,
        {case('TP_COR_RACA', COR)} AS cor_raca,
        {case('TP_ST_CONCLUSAO', CONCLUSAO)} AS situacao_conclusao,
        (IN_TREINEIRO = '1') AS treineiro,
        {renda} AS renda_letra,
        {case(renda, RENDA_FAIXA, "'não respondeu'")} AS renda_faixa,
        CAST({case(renda, RENDA_SM)} AS FLOAT) AS renda_sm,
        CASE {internet} WHEN 'B' THEN TRUE WHEN 'A' THEN FALSE END AS internet_em_casa,
        CASE WHEN {computador} = 'A' THEN FALSE WHEN {computador} IN ('B','C','D','E') THEN TRUE END
            AS computador_em_casa,
        {case('Q002', ESC_MAE, "'não respondeu'")} AS escolaridade_mae"""


def sql_resultados(ano: int) -> str:
    if ano == 2024:
        fonte = enem._pq(2024, "resultados")
        idc = "NU_SEQUENCIAL"
        perfil = """,
        NULL::VARCHAR AS faixa_etaria, NULL::VARCHAR AS faixa_etaria_grupo, NULL::VARCHAR AS sexo,
        NULL::VARCHAR AS cor_raca, NULL::VARCHAR AS situacao_conclusao, NULL::BOOLEAN AS treineiro,
        NULL::VARCHAR AS renda_letra, NULL::VARCHAR AS renda_faixa, NULL::FLOAT AS renda_sm,
        NULL::BOOLEAN AS internet_em_casa, NULL::BOOLEAN AS computador_em_casa,
        NULL::VARCHAR AS escolaridade_mae, NULL::VARCHAR AS tipo_escola_declarada,
        FALSE AS perfil_vinculado"""
    else:
        fonte = enem._pq(ano, "dados")
        idc = "NU_INSCRICAO"
        perfil = sql_perfil("Q006", "Q025", "Q024") + f""",
        {case('TP_ESCOLA', {'1': 'não respondeu', '2': 'pública', '3': 'privada'})} AS tipo_escola_declarada,
        TRUE AS perfil_vinculado"""

    notas = []
    for a in enem.AREAS:
        nota = f"TRY_CAST(NU_NOTA_{a} AS FLOAT)"
        notas.append(f"""
        {case(f'TP_PRESENCA_{a}', PRESENCA)} AS presenca_{a.lower()},
        (TP_PRESENCA_{a} = '1' AND {nota} = 0) AS branco_{a.lower()},
        CASE WHEN {nota} > 0 THEN {nota} END AS nota_{a.lower()}""")

    comps_validas = " AND ".join(
        f"TRY_CAST({c} AS INT) BETWEEN 0 AND 200 AND TRY_CAST({c} AS INT) % 20 = 0" for c in enem.COMPS)
    soma = " + ".join(f"TRY_CAST({c} AS INT)" for c in enem.COMPS)
    redacao_ok = f"(TP_STATUS_REDACAO IS NOT NULL AND {comps_validas} AND TRY_CAST(NU_NOTA_REDACAO AS INT) = {soma})"

    return f"""
    WITH base AS (
        SELECT x.*, hash(x) AS h FROM (SELECT * EXCLUDE ({idc}) FROM {fonte}) x
    ), marcada AS (
        SELECT *, COUNT(*) OVER (PARTITION BY h) AS n_iguais FROM base
    )
    SELECT
        CAST(NU_ANO AS SMALLINT) AS ano,
        '{MES_ANO_PROVA[ano]}' AS mes_ano_prova,
        CAST(CO_UF_PROVA AS TINYINT) AS codigo_uf,
        SG_UF_PROVA AS sigla_uf,
        {REGIAO} AS regiao,
        CAST(CO_MUNICIPIO_PROVA AS INTEGER) AS codigo_municipio_prova,
        CAST(CO_MUNICIPIO_ESC AS INTEGER) AS codigo_municipio_escola,
        {REDE} AS rede_escola,
        {REDE_GRUPO} AS rede_grupo,
        {case('TP_LOCALIZACAO_ESC', {'1': 'urbana', '2': 'rural'})} AS localizacao_escola,
        {','.join(notas)},
        (TP_PRESENCA_LC = '1' AND TP_PRESENCA_CH = '1') AS presente_dia1,
        (TP_PRESENCA_CN = '1' AND TP_PRESENCA_MT = '1') AS presente_dia2,
        (TP_PRESENCA_LC <> '1' OR TP_PRESENCA_CH <> '1' OR TP_PRESENCA_CN <> '1' OR TP_PRESENCA_MT <> '1')
            AS faltou_algum_dia,
        {case('TP_STATUS_REDACAO', STATUS_RED)} AS situacao_redacao,
        (TP_STATUS_REDACAO = '1' AND {redacao_ok}) AS redacao_valida,
        CASE WHEN {redacao_ok} THEN CAST(NU_NOTA_REDACAO AS SMALLINT) END AS nota_redacao,
        {', '.join(f"CASE WHEN {redacao_ok} THEN CAST({c} AS SMALLINT) END AS comp{i}" for i, c in enumerate(enem.COMPS, 1))},
        (TP_PRESENCA_LC = '1' AND NOT {redacao_ok}) AS redacao_inconsistente,
        {case('TP_LINGUA', {'0': 'inglês', '1': 'espanhol'})} AS lingua_estrangeira,
        (n_iguais > 1 AND (TP_PRESENCA_CN = '1' OR TP_PRESENCA_LC = '1')) AS suspeita_duplicata,
        (n_iguais > 1 AND TP_PRESENCA_CN <> '1' AND TP_PRESENCA_LC <> '1') AS duplicata_aparente_ausente
        {perfil}
    FROM marcada
    """


def sql_participantes(ano: int) -> str:
    if ano == 2024:
        fonte = enem._pq(2024, "participantes")
        perfil = sql_perfil("Q007", "Q020", "Q021")
        escola = case("Q023", {"A": "pública", "B": "pública e privada", "C": "pública e privada",
                               "D": "privada", "E": "privada", "F": "não frequentou"},
                      "'não respondeu'")
    else:
        fonte = enem._pq(ano, "dados")
        perfil = sql_perfil("Q006", "Q025", "Q024")
        escola = case("TP_ESCOLA", {"1": "não respondeu", "2": "pública", "3": "privada"})
    return f"""
    SELECT CAST(NU_ANO AS SMALLINT) AS ano, '{MES_ANO_PROVA[ano]}' AS mes_ano_prova,
        CAST(LEFT(CO_MUNICIPIO_PROVA, 2) AS TINYINT) AS codigo_uf, SG_UF_PROVA AS sigla_uf,
        {case("LEFT(CO_MUNICIPIO_PROVA, 1)", {"1": "Norte", "2": "Nordeste", "3": "Sudeste", "4": "Sul", "5": "Centro-Oeste"})} AS regiao,
        CAST(CO_MUNICIPIO_PROVA AS INTEGER) AS codigo_municipio_prova
        {perfil},
        {escola} AS tipo_escola_declarada,
        (Q006 IS NULL AND Q001 IS NULL AND Q002 IS NULL) AS sem_questionario
    FROM {fonte}
    """


def escrever(con, sql: str, tabela: str, ano: int) -> int:
    destino = enem.SILVER / tabela / f"ano={ano}"
    destino.mkdir(parents=True, exist_ok=True)
    arq = destino / "dados.parquet"
    # `ano` vira partição (pasta); a coluna fica fora do arquivo para não duplicar
    con.sql(f"COPY (SELECT * EXCLUDE (ano) FROM ({sql})) TO '{arq}' (FORMAT parquet, COMPRESSION zstd)")
    return con.sql(f"SELECT COUNT(*) FROM read_parquet('{arq}')").fetchall()[0][0]


def um(con, sql: str):
    return con.sql(sql).fetchall()[0]


def main() -> None:
    con = enem.conectar()
    con.sql("SET threads=6")

    for pasta in ("resultados", "participantes"):
        shutil.rmtree(enem.SILVER / pasta, ignore_errors=True)

    print("Escrevendo silver…")
    n_bronze = n_res = n_par = 0
    for ano in enem.ANOS_UNICO + [2024]:
        n_res += escrever(con, sql_resultados(ano), "resultados", ano)
        n_par += escrever(con, sql_participantes(ano), "participantes", ano)
        print(f"  {ano} ok")
    n_bronze = um(con, "SELECT COUNT(*) FROM bronze_resultados")[0]
    assert n_res == n_bronze, f"silver perdeu linhas: {n_res} != {n_bronze}"
    enem.criar_visoes_silver(con)

    # ------------------------------------------------------------------ log
    s = um(con, f"""SELECT COUNT(*),
        SUM(branco_cn::INT + branco_ch::INT + branco_lc::INT + branco_mt::INT),
        SUM((branco_cn OR branco_ch OR branco_lc OR branco_mt)::INT),
        SUM((presenca_lc = 'presente' AND NOT redacao_valida AND NOT redacao_inconsistente)::INT),
        SUM(redacao_inconsistente::INT),
        SUM(COALESCE(treineiro, FALSE)::INT), SUM((treineiro IS NULL)::INT),
        SUM((rede_grupo = 'não informada')::INT),
        SUM(suspeita_duplicata::INT), SUM(duplicata_aparente_ausente::INT),
        SUM(faltou_algum_dia::INT), SUM((cor_raca = 'não declarado')::INT)
        FROM resultados""")
    (n, brancos, insc_branco, red_descl, red_incons, trein, trein_desc, sem_escola,
     susp, dup_aus, faltou, cor_nd) = s
    n_2024 = um(con, "SELECT COUNT(*) FROM participantes WHERE ano = 2024")[0]
    sem_q = um(con, "SELECT SUM(sem_questionario::INT) FROM participantes")[0]
    cor6 = sum(um(con, f"SELECT COUNT(*) FROM {enem._pq(a, 'dados')} WHERE TP_COR_RACA = '6'")[0]
               for a in enem.ANOS_UNICO)

    registrar("Nomes em maiúsculas com prefixos do INEP; tudo armazenado como texto",
              "Renomear para snake_case sem acentos e tipar (SMALLINT/TINYINT/INTEGER/FLOAT/BOOLEAN)",
              "Padroniza a base e reduz memória; códigos viram rótulos legíveis", n)
    registrar("Colunas pesadas sem uso nas perguntas (TX_RESPOSTAS_*, TX_GABARITO_*, CO_PROVA_*, NU_INSCRICAO)",
              "Não levar para a silver; manter só o indicador de prova em branco derivado delas",
              "Ocupam ~80% do espaço comprimido e não respondem nenhuma pergunta", n)
    registrar("2024: perfil e notas em arquivos sem chave em comum",
              "Silver com duas tabelas (resultados e participantes); perfil de 2024 nulo em resultados (perfil_vinculado = false)",
              "Unir por posição seria tentar desfazer a anonimização do INEP", n_2024)
    registrar("2024: questionário renumerado (renda Q006→Q007, internet Q025→Q020, computador Q024→Q021)",
              "Harmonizar para nomes conceituais: renda_*, internet_em_casa, computador_em_casa",
              "Mesma pergunta e mesmas categorias (verificado nos dicionários)", n_2024)
    registrar("Cor/raça: código 6 ('Não dispõe da informação') só existe a partir de 2021",
              "Unir 0 e 6 em 'não declarado'", "Mantém a categoria comparável entre os anos", cor6)
    registrar("Notas ausentes (faltou ou eliminado) — ausência estrutural",
              "Manter nulas; criar presenca_*, presente_dia1/2 e faltou_algum_dia; nunca imputar",
              "Não é dado perdido: a prova não foi feita. Imputar criaria notas inexistentes", faltou)
    registrar("Nota 0 em prova objetiva = cartão de respostas em branco (pico em CN/2023)",
              "Nota passa a nula e branco_* = true",
              "Nota 0 da TRI não é comparável às demais (mínimo real ≈ 300); viesaria médias para baixo",
              insc_branco)
    registrar("Redação desclassificada (anulada, em branco, fuga ao tema…) recebe nota 0",
              "Manter a nota 0 e criar redacao_valida; médias de redação só com válidas",
              "Separa desclassificação de desempenho; a taxa de desclassificação é analisável à parte",
              red_descl)
    registrar("Redação com competências fora do domínio ou nota ≠ soma das competências; presente sem situação",
              "Anular nota e competências (redacao_inconsistente = true)",
              "Valores impossíveis segundo o dicionário; volume desprezível", red_incons)
    registrar("Treineiros (fazem a prova só para treinar) misturados aos demais",
              "Marcar (treineiro = true) e excluir das análises de desempenho 2019–2023",
              "Perfil e motivação diferentes; viesam médias", trein)
    registrar("2024: treineiro e perfil indisponíveis junto das notas",
              "treineiro = nulo em resultados 2024; declarar como limitação",
              "Sem chave entre PARTICIPANTES e RESULTADOS", trein_desc)
    registrar("Dados da escola ausentes para 64–84% dos inscritos",
              "Categoria própria 'não informada' em rede_escola/rede_grupo; Q5 restrita a quem informou",
              "Só quem declara a escola (em geral concluintes) tem esse dado; imputar seria arbitrário",
              sem_escola)
    registrar("Linhas idênticas (exceto ID) entre ausentes",
              "Manter; marcar duplicata_aparente_ausente",
              "IDs distintos; coincidem por terem quase todas as colunas vazias", dup_aus)
    registrar("Linhas idênticas (exceto ID) entre presentes",
              "Manter; marcar suspeita_duplicata",
              "Coincidência improvável mas possível; remover sem confirmação poderia apagar pessoas reais", susp)
    registrar("2020: inscritos sem questionário socioeconômico",
              "Manter como 'não respondeu' nas variáveis de perfil",
              "Ausência concentrada num ano; não há como recuperar", sem_q)

    # ------------------------------------------------------------ integração IBGE
    con.sql(f"CREATE OR REPLACE VIEW municipios AS SELECT * FROM read_parquet('{IBGE}/municipios.parquet')")
    integ = con.sql("""
        SELECT 'município da prova' AS chave, COUNT(*) AS registros,
               SUM((m.codigo_municipio IS NULL)::INT) AS sem_correspondencia
        FROM resultados r LEFT JOIN municipios m ON m.codigo_municipio = r.codigo_municipio_prova
        UNION ALL
        SELECT 'município da escola', COUNT(*), SUM((m.codigo_municipio IS NULL)::INT)
        FROM resultados r LEFT JOIN municipios m ON m.codigo_municipio = r.codigo_municipio_escola
        WHERE r.codigo_municipio_escola IS NOT NULL
        UNION ALL
        SELECT 'UF × ano (população)', COUNT(*), SUM((p.populacao IS NULL)::INT)
        FROM (SELECT DISTINCT ano, codigo_uf FROM resultados) r
        LEFT JOIN read_parquet('""" + str(IBGE / "populacao_uf.parquet") + """') p
          ON p.codigo = r.codigo_uf AND p.ano = r.ano
        UNION ALL
        SELECT 'município da prova × ano (população)', COUNT(*), SUM((p.populacao IS NULL)::INT)
        FROM (SELECT DISTINCT ano, codigo_municipio_prova FROM resultados) r
        LEFT JOIN read_parquet('""" + str(IBGE / "populacao_municipio.parquet") + """') p
          ON p.codigo = r.codigo_municipio_prova AND p.ano = r.ano
    """).df()
    integ["pct_sem_correspondencia"] = (100 * integ.sem_correspondencia / integ.registros).round(4)
    integ.to_csv(enem.RAIZ / "parte1" / "reports" / "integracao.csv", index=False)
    registrar("Integração com IBGE (municípios e população)",
              "Join por código IBGE de 7 dígitos (município) e 2 dígitos (UF) × ano; ver reports/integracao.csv",
              "Necessário para região, taxas por 100 mil e mapa",
              int(integ.sem_correspondencia.sum()))
    registrar("População: sem estimativa do IBGE para 2022 e 2023",
              "2022 = Censo; 2023 = interpolação linear 2022–2024 (coluna fonte_pop)",
              "Única forma de ter denominador anual; quebra de série 2021→2022 declarada como limitação", 27 * 2)

    log = pd.DataFrame(LOG)
    log.to_csv(enem.RAIZ / "parte1" / "reports" / "log_limpeza.csv", index=False)
    linhas = ["# Log de limpeza", "", "Gerado por `parte1/src/limpeza.py`. Nenhuma inscrição é removida da silver "
              f"({n:,} linhas antes e depois); as decisões anulam valores impossíveis ou criam indicadores.", "",
              "| # | Problema | Decisão | Justificativa | Linhas afetadas |", "|---|---|---|---|---|"]
    linhas += [f"| {i} | {r.problema} | {r.decisao} | {r.justificativa} | {r.linhas_afetadas:,} |"
               for i, r in enumerate(log.itertuples(), 1)]
    (enem.RAIZ / "parte1" / "reports" / "log_limpeza.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")

    print(f"silver/resultados: {n_res:,} linhas | silver/participantes: {n_par:,} linhas")
    print(integ.to_string(index=False))
    gerar_gold(con)


def gerar_gold(con) -> None:
    """Agregados UF × ano usados nas visualizações (nenhum registro individual)."""
    enem.GOLD.mkdir(parents=True, exist_ok=True)
    desemp = "(treineiro IS NOT TRUE)"  # 2024: treineiro desconhecido (nulo) — limitação declarada
    uf = con.sql(f"""
        SELECT r.ano, r.codigo_uf, r.sigla_uf, r.regiao,
            COUNT(*) AS inscritos,
            SUM(presente_dia1::INT) AS presentes_dia1,
            AVG(faltou_algum_dia::INT) AS taxa_falta_algum_dia,
            AVG((presenca_lc <> 'presente')::INT) AS taxa_falta_dia1,
            AVG((presenca_cn <> 'presente')::INT) AS taxa_falta_dia2,
            AVG(CASE WHEN {desemp} THEN nota_cn END) AS media_cn,
            AVG(CASE WHEN {desemp} THEN nota_ch END) AS media_ch,
            AVG(CASE WHEN {desemp} THEN nota_lc END) AS media_lc,
            AVG(CASE WHEN {desemp} THEN nota_mt END) AS media_mt,
            AVG(CASE WHEN {desemp} AND redacao_valida THEN nota_redacao END) AS media_redacao,
            AVG(CASE WHEN {desemp} AND rede_grupo = 'pública' THEN nota_mt END) AS media_mt_publica,
            AVG(CASE WHEN {desemp} AND rede_grupo = 'privada' THEN nota_mt END) AS media_mt_privada,
            AVG(CASE WHEN {desemp} AND rede_grupo = 'pública' AND redacao_valida THEN nota_redacao END) AS media_red_publica,
            AVG(CASE WHEN {desemp} AND rede_grupo = 'privada' AND redacao_valida THEN nota_redacao END) AS media_red_privada,
            p.populacao, p.fonte_pop
        FROM resultados r
        LEFT JOIN read_parquet('{IBGE}/populacao_uf.parquet') p ON p.codigo = r.codigo_uf AND p.ano = r.ano
        GROUP BY ALL ORDER BY r.ano, r.sigla_uf
    """).df()
    uf["inscritos_100mil_hab"] = uf.inscritos / uf.populacao * 1e5
    uf["gap_mt_privada_publica"] = uf.media_mt_privada - uf.media_mt_publica
    uf["gap_red_privada_publica"] = uf.media_red_privada - uf.media_red_publica
    jovens = pd.read_parquet(IBGE / "populacao_17a19_uf.parquet").rename(columns={"codigo": "codigo_uf"})
    uf = uf.merge(jovens, on="codigo_uf", how="left")
    uf["inscritos_100mil_17a19"] = uf.inscritos / uf.populacao_17a19_2022 * 1e5
    uf.to_parquet(enem.GOLD / "uf_ano.parquet", index=False)
    print(f"gold/uf_ano: {len(uf)} linhas")


if __name__ == "__main__":
    main()
