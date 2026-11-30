"""Perfil agregado da Silver (por tabela, ano e coluna): linhas, nulos, soma de booleanos, média de numéricos.
Grava reports/validacao_silver_spark.csv; src/validar_silver.py compara com a Silver da Parte 1 (DuckDB).
Só agregados: nenhum registro individual é impresso ou gravado.
"""
from pyspark.sql import functions as F
from pyspark.sql.types import BooleanType, NumericType

from comum import SILVER, sessao

spark = sessao("03_validar_silver")
linhas = []
for tabela in ("resultados", "participantes"):
    df = spark.read.parquet(f"{SILVER}/{tabela}")
    aggs = [F.count(F.lit(1)).alias("__n")]
    for f in df.schema.fields:
        if f.name == "ano":
            continue
        aggs.append(F.sum(F.col(f.name).isNull().cast("long")).alias(f"{f.name}__nulos"))
        if isinstance(f.dataType, BooleanType):
            aggs.append(F.sum(F.col(f.name).cast("long")).alias(f"{f.name}__soma"))
        elif isinstance(f.dataType, NumericType) and f.name not in ("codigo_uf", "codigo_municipio_prova", "codigo_municipio_escola"):
            aggs.append(F.round(F.avg(F.col(f.name).cast("double")), 3).alias(f"{f.name}__media"))
    for r in df.groupBy("ano").agg(*aggs).collect():
        d = r.asDict()
        for k, v in d.items():
            if k == "ano":
                continue
            col, _, met = k.partition("__")
            linhas.append((tabela, int(d["ano"]), col or "*", met or "n", None if v is None else float(v)))
import csv

with open("/reports/validacao_silver_spark.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["tabela", "ano", "coluna", "metrica", "valor"])
    w.writerows(linhas)  # poucas centenas de linhas: só agregados
spark.stop()
