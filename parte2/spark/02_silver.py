"""Silver em PySpark: reescreve a limpeza da Parte 1 (parte1/src/limpeza.py) sobre a Bronze no HDFS.

Duas tabelas, como na Parte 1 (em 2024 perfil e notas não têm chave em comum):
  /datalake/silver/resultados     notas, presença, redação, escola      (ano, sigla_uf)
  /datalake/silver/participantes  perfil harmonizado                    (ano, sigla_uf)
Partição por ano e UF: são os filtros de quase todas as consultas e do painel; 10 anos × 27 UFs = 270 partições
de ~200 mil linhas (cada uma vira ~1 arquivo, evitando o excesso de arquivos pequenos).
Regra herdada: marcar em vez de apagar; nenhuma inscrição sai.
Uso: spark-submit 02_silver.py [ano ...]
"""
import sys
import time

from pyspark.sql import Window
from pyspark.sql import functions as F

from comum import (ANOS, BRONZE, COLS_DADOS, COLS_RESULTADOS_2024, LOCAL_BRONZE, SCHEMA_DADOS,
                   SCHEMA_PARTICIPANTES_2024, SCHEMA_RESULTADOS_2024, SILVER, sessao)

MES_ANO_PROVA = {2015: "2015-10", 2016: "2016-11", 2017: "2017-11", 2018: "2018-11", 2019: "2019-11",
                 2020: "2021-01", 2021: "2021-11", 2022: "2022-11", 2023: "2023-11", 2024: "2024-11"}
REGIOES = {"1": "Norte", "2": "Nordeste", "3": "Sudeste", "4": "Sul", "5": "Centro-Oeste"}
REDE = {"1": "federal", "2": "estadual", "3": "municipal", "4": "privada"}
PRESENCA = {"0": "faltou", "1": "presente", "2": "eliminado"}
STATUS_RED = {"1": "sem problemas", "2": "anulada", "3": "cópia do texto motivador", "4": "em branco",
              "5": "fere os direitos humanos", "6": "fuga ao tema", "7": "não atendimento ao tipo textual",
              "8": "texto insuficiente", "9": "parte desconectada",
              "98": "não atendimento ao item 2.2.5 do edital"}  # 5 e 98: só em 2015–2016
COR = {"0": "não declarado", "6": "não declarado", "1": "branca", "2": "preta", "3": "parda",
       "4": "amarela", "5": "indígena"}
CONCLUSAO = {"1": "já concluiu", "2": "concluirá no ano", "3": "concluirá após o ano",
             "4": "não concluiu nem cursa"}
RENDA_SM = {"A": 0, "B": 0.5, "C": 1.25, "D": 1.75, "E": 2.25, "F": 2.75, "G": 3.5, "H": 4.5, "I": 5.5,
            "J": 6.5, "K": 7.5, "L": 8.5, "M": 9.5, "N": 11, "O": 13.5, "P": 17.5, "Q": 25}
RENDA_FAIXA = {**dict.fromkeys("AB", "1. até 1 SM"), **dict.fromkeys("CDE", "2. 1 a 2,5 SM"),
               **dict.fromkeys("FGH", "3. 2,5 a 5 SM"), **dict.fromkeys("IJKLM", "4. 5 a 10 SM"),
               **dict.fromkeys("NOPQ", "5. mais de 10 SM")}
ESC_MAE = {**dict.fromkeys("ABC", "fundamental incompleto ou menos"), "D": "fundamental completo",
           "E": "médio completo", **dict.fromkeys("FG", "superior completo"), "H": "não sabe"}
ESCOLA_DECL = {"1": "não respondeu", "2": "pública", "3": "privada", "4": "exterior"}  # 4: só 2015–2018
ESCOLA_2024 = {"A": "pública", "B": "pública e privada", "C": "pública e privada", "D": "privada",
               "E": "privada", "F": "não frequentou"}
AREAS = ["CN", "CH", "LC", "MT"]
COMPS = [f"NU_NOTA_COMP{i}" for i in range(1, 6)]


def mapear(col, mapa, padrao=None):
    """Decodifica um código por dicionário (equivale ao CASE WHEN da Parte 1)."""
    m = F.create_map(*[F.lit(x) for kv in mapa.items() for x in kv])
    e = m[F.col(col)] if isinstance(col, str) else m[col]
    return F.coalesce(e, F.lit(padrao)) if padrao is not None else e


def faixas_etarias(spark):
    dom = spark.read.parquet("file://" + LOCAL_BRONZE + "/enem/dominios.parquet")
    rot = {r["codigo"]: r["rotulo"] for r in
           dom.filter((F.col("variavel") == "TP_FAIXA_ETARIA") & (F.col("ano") == 2024)).collect()}
    grupo = {k: ("até 17 anos" if int(k) <= 2 else "18 anos" if int(k) == 3 else "19 a 20 anos" if int(k) <= 5
                 else "21 a 25 anos" if int(k) <= 10 else "26 a 35 anos" if int(k) <= 12 else "36 anos ou mais")
             for k in rot}
    return rot, grupo


def perfil_cols(renda, internet, computador, rot, grupo):
    """Colunas de perfil decodificadas (mesmas para 2015–2023 e para PARTICIPANTES 2024)."""
    return [
        mapear("TP_FAIXA_ETARIA", rot).alias("faixa_etaria"),
        mapear("TP_FAIXA_ETARIA", grupo).alias("faixa_etaria_grupo"),
        mapear("TP_SEXO", {"F": "feminino", "M": "masculino"}).alias("sexo"),
        mapear("TP_COR_RACA", COR).alias("cor_raca"),
        mapear("TP_ST_CONCLUSAO", CONCLUSAO).alias("situacao_conclusao"),
        (F.col("IN_TREINEIRO") == "1").alias("treineiro"),
        F.col(renda).alias("renda_letra"),
        mapear(renda, RENDA_FAIXA, "não respondeu").alias("renda_faixa"),
        mapear(renda, RENDA_SM).cast("float").alias("renda_sm"),
        F.when(F.col(internet) == "B", True).when(F.col(internet) == "A", False).alias("internet_em_casa"),
        F.when(F.col(computador) == "A", False).when(F.col(computador).isin("B", "C", "D", "E"), True)
        .alias("computador_em_casa"),
        mapear("Q002", ESC_MAE, "não respondeu").alias("escolaridade_mae"),
    ]


def resultados(spark, ano, rot, grupo):
    if ano == 2024:
        bruto = spark.read.schema(SCHEMA_RESULTADOS_2024).parquet(f"{BRONZE}/ano={ano}/resultados.parquet")
        idc, comuns = "NU_SEQUENCIAL", COLS_RESULTADOS_2024
    else:
        bruto = spark.read.schema(SCHEMA_DADOS).parquet(f"{BRONZE}/ano={ano}/dados.parquet")
        idc, comuns = "NU_INSCRICAO", COLS_DADOS
    # Duplicata aparente: todas as colunas iguais, exceto o identificador (hash de 64 bits + função de janela)
    b = bruto.withColumn("h", F.xxhash64(*[F.col(c) for c in comuns if c != idc]))
    b = b.withColumn("n_iguais", F.count(F.lit(1)).over(Window.partitionBy("h")))

    comps_ok = F.lit(True)
    for c in COMPS:
        v = F.col(c).cast("int")
        comps_ok = comps_ok & v.between(0, 200) & (v % 20 == 0)
    soma = sum(F.col(c).cast("int") for c in COMPS)
    redacao_ok = F.col("TP_STATUS_REDACAO").isNotNull() & comps_ok & (F.col("NU_NOTA_REDACAO").cast("int") == soma)
    status = F.col("TP_STATUS_REDACAO")
    if ano < 2019:
        # 2015 codifica quem FALTOU (presença 0) como redação "em branco" (2,1 mi de linhas) com nota 0; nos demais
        # anos o faltoso fica nulo. Alinhamos: sem prova não há situação nem nota de redação.
        faltou_lc = F.col("TP_PRESENCA_LC") == "0"
        redacao_ok = redacao_ok & ~faltou_lc
        status = F.when(faltou_lc, F.lit(None)).otherwise(status)

    cols = [
        F.col("NU_ANO").cast("smallint").alias("ano"), F.lit(MES_ANO_PROVA[ano]).alias("mes_ano_prova"),
        F.col("CO_UF_PROVA").cast("tinyint").alias("codigo_uf"), F.col("SG_UF_PROVA").alias("sigla_uf"),
        mapear(F.substring("CO_UF_PROVA", 1, 1), REGIOES).alias("regiao"),
        F.col("CO_MUNICIPIO_PROVA").cast("int").alias("codigo_municipio_prova"),
        F.col("CO_MUNICIPIO_ESC").cast("int").alias("codigo_municipio_escola"),
        mapear("TP_DEPENDENCIA_ADM_ESC", REDE, "não informada").alias("rede_escola"),
        F.when(F.col("TP_DEPENDENCIA_ADM_ESC").isin("1", "2", "3"), "pública")
        .when(F.col("TP_DEPENDENCIA_ADM_ESC") == "4", "privada").otherwise("não informada").alias("rede_grupo"),
        mapear("TP_LOCALIZACAO_ESC", {"1": "urbana", "2": "rural"}).alias("localizacao_escola"),
    ]
    for a in AREAS:
        nota = F.col(f"NU_NOTA_{a}").cast("float")
        cols += [mapear(f"TP_PRESENCA_{a}", PRESENCA).alias(f"presenca_{a.lower()}"),
                 ((F.col(f"TP_PRESENCA_{a}") == "1") & (nota == 0)).alias(f"branco_{a.lower()}"),
                 F.when(nota > 0, nota).alias(f"nota_{a.lower()}")]
    p = {a: F.col(f"TP_PRESENCA_{a}") for a in AREAS}
    cols += [
        ((p["LC"] == "1") & (p["CH"] == "1")).alias("presente_dia1"),
        ((p["CN"] == "1") & (p["MT"] == "1")).alias("presente_dia2"),
        ((p["LC"] != "1") | (p["CH"] != "1") | (p["CN"] != "1") | (p["MT"] != "1")).alias("faltou_algum_dia"),
        mapear(status, STATUS_RED).alias("situacao_redacao"),
        ((status == "1") & redacao_ok).alias("redacao_valida"),
        F.when(redacao_ok, F.col("NU_NOTA_REDACAO").cast("smallint")).alias("nota_redacao"),
        *[F.when(redacao_ok, F.col(c).cast("smallint")).alias(f"comp{i}") for i, c in enumerate(COMPS, 1)],
        ((p["LC"] == "1") & ~redacao_ok).alias("redacao_inconsistente"),
        mapear("TP_LINGUA", {"0": "inglês", "1": "espanhol"}).alias("lingua_estrangeira"),
        ((F.col("n_iguais") > 1) & ((p["CN"] == "1") | (p["LC"] == "1"))).alias("suspeita_duplicata"),
        ((F.col("n_iguais") > 1) & (p["CN"] != "1") & (p["LC"] != "1")).alias("duplicata_aparente_ausente"),
    ]
    if ano == 2024:  # perfil indisponível: PARTICIPANTES não tem chave em comum com RESULTADOS
        tipos = {"faixa_etaria": "string", "faixa_etaria_grupo": "string", "sexo": "string", "cor_raca": "string",
                 "situacao_conclusao": "string", "treineiro": "boolean", "renda_letra": "string",
                 "renda_faixa": "string", "renda_sm": "float", "internet_em_casa": "boolean",
                 "computador_em_casa": "boolean", "escolaridade_mae": "string", "tipo_escola_declarada": "string"}
        cols += [F.lit(None).cast(t).alias(n) for n, t in tipos.items()] + [F.lit(False).alias("perfil_vinculado")]
    else:
        cols += perfil_cols("Q006", "Q025", "Q024", rot, grupo) + [
            mapear("TP_ESCOLA", ESCOLA_DECL).alias("tipo_escola_declarada"),
            F.lit(True).alias("perfil_vinculado")]
    return b.select(*cols)


def participantes(spark, ano, rot, grupo):
    if ano == 2024:
        b = spark.read.schema(SCHEMA_PARTICIPANTES_2024).parquet(f"{BRONZE}/ano={ano}/participantes.parquet")
        perfil = perfil_cols("Q007", "Q020", "Q021", rot, grupo)
        escola = mapear("Q023", ESCOLA_2024, "não respondeu")
    else:
        b = spark.read.schema(SCHEMA_DADOS).parquet(f"{BRONZE}/ano={ano}/dados.parquet")
        perfil = perfil_cols("Q006", "Q025", "Q024", rot, grupo)
        escola = mapear("TP_ESCOLA", ESCOLA_DECL)
    return b.select(
        F.col("NU_ANO").cast("smallint").alias("ano"), F.lit(MES_ANO_PROVA[ano]).alias("mes_ano_prova"),
        F.substring("CO_MUNICIPIO_PROVA", 1, 2).cast("tinyint").alias("codigo_uf"),
        F.col("SG_UF_PROVA").alias("sigla_uf"),
        mapear(F.substring("CO_MUNICIPIO_PROVA", 1, 1), REGIOES).alias("regiao"),
        F.col("CO_MUNICIPIO_PROVA").cast("int").alias("codigo_municipio_prova"),
        *perfil, escola.alias("tipo_escola_declarada"),
        (F.col("Q006").isNull() & F.col("Q001").isNull() & F.col("Q002").isNull()).alias("sem_questionario"))


def gravar(df, tabela, ano):
    destino = f"{SILVER}/{tabela}"
    # uma partição Spark por UF => ~1 arquivo por (ano, UF); evita milhares de arquivos pequenos
    (df.repartition("sigla_uf").write.mode("overwrite").partitionBy("ano", "sigla_uf")
       .option("partitionOverwriteMode", "dynamic").parquet(destino))


if __name__ == "__main__":
    spark = sessao("02_silver", **{"spark__sql__sources__partitionOverwriteMode": "dynamic"})
    anos = [int(a) for a in sys.argv[1:]] or ANOS
    rot, grupo = faixas_etarias(spark)
    for ano in anos:
        t0 = time.perf_counter()
        n_bronze = spark.read.parquet(f"{BRONZE}/ano={ano}/" + ("resultados" if ano == 2024 else "dados") + ".parquet").count()
        gravar(resultados(spark, ano, rot, grupo), "resultados", ano)
        gravar(participantes(spark, ano, rot, grupo), "participantes", ano)
        n_res = spark.read.parquet(f"{SILVER}/resultados").filter(F.col("ano") == ano).count()
        n_par = spark.read.parquet(f"{SILVER}/participantes").filter(F.col("ano") == ano).count()
        ok = "OK" if n_bronze == n_res == n_par else "DIVERGE"
        print(f"[{ok}] {ano}: bronze={n_bronze:,} silver_res={n_res:,} silver_par={n_par:,} "
              f"({time.perf_counter() - t0:.1f}s)", flush=True)
    spark.stop()
