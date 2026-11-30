"""Gold (parte 2): fatos de população, integridade referencial e tabelas agregadas (todas derivadas do estrela).

Agregadas (registradas em `gold`):
  agg_uf_ano                indicadores principais por UF × ano (inscritos, falta, médias, por 100 mil hab.)
  agg_municipio_ano         inscritos, presentes, média MT/redação e por 100 mil hab. por município × ano
  agg_renda_rede_uf_ano     média de MT/redação e falta por renda × rede × UF × ano (só perfil vinculado)
  agg_absenteismo_perfil    inscritos e faltantes por ano × sexo × cor/raça × grupo etário × faixa de renda
"""
from pyspark.sql import functions as F

from comum import BRONZE, GOLD, sessao

spark = sessao("05_agregadas", catalogo=True)
IBGE = BRONZE.rsplit("/", 1)[0] + "/ibge"


def registrar(df, nome):
    df.write.mode("overwrite").option("path", f"{GOLD}/{nome}").format("parquet").saveAsTable(f"gold.{nome}")
    print(f"[ok] gold.{nome}: {spark.table('gold.' + nome).count():,} linhas", flush=True)


# ---- fatos de população (denominador das taxas): 2ª fonte, grão UF × ano e município × ano ----------
registrar(spark.read.parquet(f"{IBGE}/populacao_uf.parquet")
          .select(F.col("codigo").cast("tinyint").alias("codigo_uf"), F.col("ano").cast("smallint").alias("ano"),
                  "populacao", "fonte_pop"), "fato_populacao_uf")
registrar(spark.read.parquet(f"{IBGE}/populacao_municipio.parquet")
          .select(F.col("codigo").cast("int").alias("codigo_municipio"), F.col("ano").cast("smallint").alias("ano"),
                  "populacao", "fonte_pop"), "fato_populacao_municipio")

# ---- integridade referencial: nenhuma FK órfã ----------------------------------------------------------
orfas = spark.sql("""
    SELECT
      SUM(CASE WHEN t.tempo_sk IS NULL THEN 1 ELSE 0 END)           AS tempo,
      SUM(CASE WHEN gp.municipio_sk IS NULL THEN 1 ELSE 0 END)      AS municipio_prova,
      SUM(CASE WHEN ge.municipio_sk IS NULL THEN 1 ELSE 0 END)      AS municipio_escola,
      SUM(CASE WHEN p.perfil_sk IS NULL THEN 1 ELSE 0 END)          AS perfil,
      SUM(CASE WHEN e.escola_sk IS NULL THEN 1 ELSE 0 END)          AS escola,
      SUM(CASE WHEN pa.participacao_sk IS NULL THEN 1 ELSE 0 END)   AS participacao
    FROM gold.fato_inscricao f
    LEFT JOIN gold.dim_tempo t         ON t.tempo_sk = f.tempo_sk
    LEFT JOIN gold.dim_geografia gp    ON gp.municipio_sk = f.municipio_prova_sk
    LEFT JOIN gold.dim_geografia ge    ON ge.municipio_sk = f.municipio_escola_sk
    LEFT JOIN gold.dim_perfil p        ON p.perfil_sk = f.perfil_sk
    LEFT JOIN gold.dim_escola e        ON e.escola_sk = f.escola_sk
    LEFT JOIN gold.dim_participacao pa ON pa.participacao_sk = f.participacao_sk
""").collect()[0].asDict()
print("FKs órfãs:", orfas, flush=True)
assert all(v == 0 for v in orfas.values()), "há chaves estrangeiras órfãs"

# ---- visão base (fato + dimensões) para as agregadas ------------------------------------------------------
spark.sql("""
    CREATE OR REPLACE TEMPORARY VIEW base AS
    SELECT t.ano_edicao AS ano, g.codigo_municipio, g.nome_municipio, g.codigo_uf, g.sigla_uf, g.regiao,
           p.sexo, p.cor_raca, p.faixa_etaria_grupo, p.renda_faixa, p.treineiro, p.perfil_vinculado,
           e.rede_grupo, f.nota_mt, f.nota_redacao, f.redacao_valida, f.presente_dia1, f.faltou_algum_dia
    FROM gold.fato_inscricao f
    JOIN gold.dim_tempo t      ON t.tempo_sk = f.tempo_sk
    JOIN gold.dim_geografia g  ON g.municipio_sk = f.municipio_prova_sk
    JOIN gold.dim_perfil p     ON p.perfil_sk = f.perfil_sk
    JOIN gold.dim_escola e     ON e.escola_sk = f.escola_sk
""")
D = "(treineiro IS NOT TRUE)"  # médias de desempenho excluem treineiros (2024: treineiro desconhecido → incluído)

registrar(spark.sql(f"""
    SELECT b.ano, b.codigo_uf, b.sigla_uf, b.regiao,
           COUNT(*) AS inscritos, SUM(presente_dia1) AS presentes_dia1,
           AVG(faltou_algum_dia) AS taxa_falta_algum_dia,
           AVG(CASE WHEN {D} THEN nota_mt END) AS media_mt,
           AVG(CASE WHEN {D} AND redacao_valida = 1 THEN nota_redacao END) AS media_redacao,
           MAX(pu.populacao) AS populacao, COUNT(*) * 100000.0 / MAX(pu.populacao) AS inscritos_100mil_hab
    FROM base b
    LEFT JOIN gold.fato_populacao_uf pu ON pu.codigo_uf = b.codigo_uf AND pu.ano = b.ano
    GROUP BY b.ano, b.codigo_uf, b.sigla_uf, b.regiao"""), "agg_uf_ano")

registrar(spark.sql(f"""
    SELECT b.ano, b.codigo_municipio, MAX(b.nome_municipio) AS nome_municipio, MAX(b.sigla_uf) AS sigla_uf,
           COUNT(*) AS inscritos, SUM(presente_dia1) AS presentes_dia1,
           AVG(CASE WHEN {D} THEN nota_mt END) AS media_mt,
           AVG(CASE WHEN {D} AND redacao_valida = 1 THEN nota_redacao END) AS media_redacao,
           MAX(pm.populacao) AS populacao, COUNT(*) * 100000.0 / MAX(pm.populacao) AS inscritos_100mil_hab
    FROM base b
    LEFT JOIN gold.fato_populacao_municipio pm ON pm.codigo_municipio = b.codigo_municipio AND pm.ano = b.ano
    GROUP BY b.ano, b.codigo_municipio"""), "agg_municipio_ano")

registrar(spark.sql(f"""
    SELECT ano, sigla_uf, rede_grupo, renda_faixa, COUNT(*) AS inscritos, SUM(presente_dia1) AS presentes_dia1,
           AVG(faltou_algum_dia) AS taxa_falta_algum_dia,
           AVG(nota_mt) AS media_mt, AVG(CASE WHEN redacao_valida = 1 THEN nota_redacao END) AS media_redacao
    FROM base WHERE perfil_vinculado AND {D}
    GROUP BY ano, sigla_uf, rede_grupo, renda_faixa"""), "agg_renda_rede_uf_ano")

registrar(spark.sql("""
    SELECT ano, sexo, cor_raca, faixa_etaria_grupo, renda_faixa, COUNT(*) AS inscritos,
           SUM(faltou_algum_dia) AS faltaram_algum_dia
    FROM base WHERE perfil_vinculado
    GROUP BY ano, sexo, cor_raca, faixa_etaria_grupo, renda_faixa"""), "agg_absenteismo_perfil")
spark.stop()
