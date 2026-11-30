"""Conjuntos largos para o E5/E2 (75 colunas de texto, como a Bronze): subconjuntos da Bronze em Parquet LOCAL,
lidos igualmente por pandas, DuckDB e Spark. /gold_local/bench/bronze_n<tamanho>/"""
from pyspark.sql import functions as F

from comum import BRONZE, SCHEMA_DADOS, sessao

spark = sessao("08b_bench_bronze")
RAIZ = "/gold_local/bench"


def anos(lista):
    caminhos = [f"{BRONZE}/ano={a}/dados.parquet" for a in lista]
    return spark.read.schema(SCHEMA_DADOS).parquet(*caminhos)


for rotulo, df in {
    "0.5M": anos([2021]).limit(500_000),
    "3.4M": anos([2021]),
    "12.6M": anos([2020, 2021, 2022]),
    "50.3M": anos(range(2015, 2024)),
}.items():
    destino = f"file://{RAIZ}/bronze_n{rotulo}"
    df.coalesce(8).write.mode("overwrite").parquet(destino)
    print(f"[ok] bronze_n{rotulo}: {spark.read.parquet(destino).count():,} linhas", flush=True)
spark.stop()
