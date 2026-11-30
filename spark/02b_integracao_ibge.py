"""Integração com a 2ª fonte (IBGE) na Silver: broadcast × sort-merge, Spark SQL, DataFrame API e janelas.

Saídas: /datalake/silver/indicadores_uf_ano (SQL) · /datalake/silver/uf_ano_janelas (DataFrame API + janelas)
        /reports/explain_*.txt (planos físicos) · linhas E0_join em /benchmarks/resultados.csv
"""
import contextlib
import io

from pyspark.sql import Window
from pyspark.sql import functions as F

from comum import BRONZE, SILVER, cronometrar, registrar_bench, resumo, sessao

spark = sessao("02b_integracao_ibge")
res = spark.read.parquet(f"{SILVER}/resultados")
mun = spark.read.parquet(f"{BRONZE.rsplit('/', 1)[0]}/ibge/municipios.parquet").select(
    F.col("codigo_municipio").cast("int").alias("codigo_municipio"), "nome_municipio")
pop_uf = spark.read.parquet(f"{BRONZE.rsplit('/', 1)[0]}/ibge/populacao_uf.parquet")


def plano(df, arquivo):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        df.explain("formatted")
    open(f"/reports/{arquivo}", "w", encoding="utf-8").write(buf.getvalue())
    os_chmod(f"/reports/{arquivo}")


def os_chmod(p):
    import os
    os.chmod(p, 0o666)


# ---------------------------------------------------------------- 1) join fato (54,6 mi) × municípios (5,6 mil)
def enriquecer(estrategia):
    j = res.join(mun if estrategia == "sort_merge" else F.broadcast(mun),
                 res.codigo_municipio_prova == mun.codigo_municipio, "left")
    return j.agg(F.count("*").alias("n"), F.sum(F.col("nome_municipio").isNull().cast("int")).alias("sem_match"))


linhas = []
for estrategia in ("sort_merge", "broadcast"):
    # sort_merge: desliga o broadcast automático e pede MERGE explicitamente; broadcast: dica explícita
    spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "-1" if estrategia == "sort_merge" else "10485760")
    if estrategia == "sort_merge":
        f = lambda: (res.join(mun.hint("merge"), res.codigo_municipio_prova == mun.codigo_municipio, "left")
                     .agg(F.count("*"), F.sum(F.col("nome_municipio").isNull().cast("int"))).collect()[0])
        plano(res.join(mun.hint("merge"), res.codigo_municipio_prova == mun.codigo_municipio, "left")
              .agg(F.count("*")), "explain_join_sort_merge.txt")
    else:
        f = lambda: enriquecer("broadcast").collect()[0]
        plano(enriquecer("broadcast"), "explain_join_broadcast.txt")
    saidas = cronometrar(f, 5)
    med, dp = resumo([t for t, _ in saidas])
    n, sem = saidas[0][1][0], saidas[0][1][1]
    print(f"join {estrategia}: mediana={med:.2f}s dp={dp:.2f}s fria={saidas[0][0]:.2f}s linhas={n:,} sem_match={sem}", flush=True)
    for i, (t, r) in enumerate(saidas, 1):
        linhas.append({"Experimento": "E0_join", "Tecnologia": "pyspark_cluster", "Formato": "parquet",
                       "Fracao_dados": 1.0, "Executores": 2, "Repeticao": i, "Tempo_s": round(t, 3),
                       "consulta": f"join_fato_municipios_{estrategia}", "linhas_resultado": 1,
                       "observacao": "fria" if i == 1 else ""})
registrar_bench(linhas)
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "10485760")

# ---------------------------------------------------------------- 2) Spark SQL: indicadores UF × ano
res.createOrReplaceTempView("resultados")
pop_uf.createOrReplaceTempView("populacao_uf")
indicadores = spark.sql("""
    SELECT r.ano, r.codigo_uf, r.sigla_uf, r.regiao,
           COUNT(*)                                                    AS inscritos,
           SUM(CAST(r.presente_dia1 AS INT))                           AS presentes_dia1,
           AVG(CAST(r.faltou_algum_dia AS INT))                        AS taxa_falta_algum_dia,
           AVG(CASE WHEN r.treineiro IS NOT TRUE THEN r.nota_mt END)   AS media_mt,
           AVG(CASE WHEN r.treineiro IS NOT TRUE AND r.redacao_valida THEN r.nota_redacao END) AS media_redacao,
           MAX(p.populacao)                                            AS populacao,
           COUNT(*) / MAX(p.populacao) * 100000                        AS inscritos_100mil_hab
    FROM resultados r
    LEFT JOIN populacao_uf p ON p.codigo = r.codigo_uf AND p.ano = r.ano
    GROUP BY r.ano, r.codigo_uf, r.sigla_uf, r.regiao
""")
plano(indicadores, "explain_indicadores_sql.txt")
indicadores.coalesce(1).write.mode("overwrite").parquet(f"{SILVER}/indicadores_uf_ano")
print("indicadores_uf_ano:", spark.read.parquet(f"{SILVER}/indicadores_uf_ano").count(), "linhas (UF × ano)", flush=True)

# ---------------------------------------------------------------- 3) DataFrame API + funções de janela
ind = spark.read.parquet(f"{SILVER}/indicadores_uf_ano")
por_uf = Window.partitionBy("sigla_uf").orderBy("ano")
movel3 = por_uf.rowsBetween(-2, 0)  # média móvel de 3 edições
por_ano = Window.partitionBy("ano").orderBy(F.desc("media_mt"))
janelas = (ind
           .withColumn("media_mt_movel3", F.avg("media_mt").over(movel3))
           .withColumn("var_media_mt", F.col("media_mt") - F.lag("media_mt").over(por_uf))
           .withColumn("ranking_mt_no_ano", F.rank().over(por_ano))
           .withColumn("ranking_inscritos_100mil", F.rank().over(Window.partitionBy("ano").orderBy(F.desc("inscritos_100mil_hab")))))
plano(janelas, "explain_janelas.txt")
janelas.coalesce(1).write.mode("overwrite").parquet(f"{SILVER}/uf_ano_janelas")
print("uf_ano_janelas gravada:", spark.read.parquet(f"{SILVER}/uf_ano_janelas").count(), "linhas", flush=True)
spark.stop()
