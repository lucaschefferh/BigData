"""Recorte da Gold para a camada de serviço (Supabase e Atlas): MESMO recorte nos dois bancos.

Fato: amostra ESTRATIFICADA por (ano × UF da prova), fração `f` (padrão 1,5%) com piso de PISO linhas por estrato,
para que UFs pequenas (RR, AP, AC) sigam representadas. Semente fixa => reproduzível.
Dimensões: COMPLETAS. Agregadas: as 4 da Gold completa (exatas, não amostradas).
Saídas: banco `servico` no catálogo + Parquet em /gold_local/servico/<tabela>/ (lido pelas cargas).
Uso: spark-submit 07_recorte.py [fracao] [piso]
"""
import sys

from pyspark.sql import functions as F

from comum import GOLD, sessao

FRACAO = float(sys.argv[1]) if len(sys.argv) > 1 else 0.015
PISO = int(sys.argv[2]) if len(sys.argv) > 2 else 300
SEMENTE = 20261124

spark = sessao("07_recorte", catalogo=True)
spark.sql("CREATE DATABASE IF NOT EXISTS servico LOCATION '" + GOLD + "/servico'")

fato = spark.table("gold.fato_inscricao")
uf = spark.table("gold.dim_geografia").select("municipio_sk", "codigo_uf")
f = (fato.join(F.broadcast(uf), fato.municipio_prova_sk == uf.municipio_sk, "left")
     .withColumn("estrato", F.col("ano") * 100 + F.coalesce(F.col("codigo_uf"), F.lit(0)).cast("int")))

contagem = {r["estrato"]: r["n"] for r in f.groupBy("estrato").agg(F.count("*").alias("n")).collect()}
fracoes = {k: min(1.0, max(FRACAO, PISO / n)) for k, n in contagem.items()}
piso_ativo = sum(1 for k, n in contagem.items() if PISO / n > FRACAO)
print(f"estratos: {len(contagem)} | com piso aplicado: {piso_ativo}", flush=True)

amostra = (f.sampleBy("estrato", fracoes, SEMENTE)
           .drop("estrato", "municipio_sk", "codigo_uf"))
amostra.write.mode("overwrite").option("path", f"{GOLD}/servico/fato_inscricao").format("parquet") \
    .partitionBy("ano").saveAsTable("servico.fato_inscricao")
n_fato = spark.table("servico.fato_inscricao").count()
print(f"[ok] servico.fato_inscricao: {n_fato:,} linhas ({100 * n_fato / sum(contagem.values()):.2f}% da Gold)", flush=True)

# Dimensões completas e agregadas da Gold completa: cópia no banco `servico`
for nome in ("dim_tempo", "dim_geografia", "dim_perfil", "dim_escola", "dim_participacao",
             "agg_uf_ano", "agg_municipio_ano", "agg_renda_rede_uf_ano", "agg_absenteismo_perfil"):
    d = spark.table(f"gold.{nome}")
    d.write.mode("overwrite").option("path", f"{GOLD}/servico/{nome}").format("parquet").saveAsTable(f"servico.{nome}")
    print(f"[ok] servico.{nome}: {spark.table('servico.' + nome).count():,} linhas", flush=True)

# Exporta para arquivos locais (a carga em nuvem roda no host): um Parquet por tabela
for nome in ("fato_inscricao", "dim_tempo", "dim_geografia", "dim_perfil", "dim_escola", "dim_participacao",
             "agg_uf_ano", "agg_municipio_ano", "agg_renda_rede_uf_ano", "agg_absenteismo_perfil"):
    (spark.table(f"servico.{nome}").coalesce(1).write.mode("overwrite")
     .parquet(f"file:///gold_local/servico/{nome}"))
print("exportado em data/gold/servico/", flush=True)
spark.stop()
