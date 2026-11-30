"""Prepara os conjuntos de dados dos benchmarks (colunas da consulta E1: ano, sigla_uf, treineiro, nota_mt).

  /gold_local/bench/mt_f<fracao>/      Parquet zstd, fração das linhas da Silver (0,01 / 0,1 / 0,5 / 1,0), semente fixa
  /gold_local/bench/formatos/<fmt>/    a fração 0,5 em CSV, CSV.gz, Parquet snappy, Parquet zstd e ORC (E3)
Registra o tamanho em disco de cada saída em benchmarks/tamanho_formatos.csv.
"""
import csv
import os

from pyspark.sql import functions as F

from comum import SILVER, sessao

spark = sessao("08_bench_dados")
base = (spark.read.parquet(f"{SILVER}/resultados")
        .select("ano", "sigla_uf", "treineiro", "nota_mt"))
RAIZ = "/gold_local/bench"


def tamanho_mb(caminho):
    return sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(caminho) for f in fs) / 2**20


linhas = []
for frac in (0.01, 0.1, 0.5, 1.0):
    df = base if frac == 1.0 else base.sample(False, frac, 20261124)
    destino = f"{RAIZ}/mt_f{frac}"
    df.coalesce(8).write.mode("overwrite").parquet("file://" + destino)
    n = spark.read.parquet("file://" + destino).count()
    print(f"[ok] mt_f{frac}: {n:,} linhas, {tamanho_mb(destino):.1f} MB", flush=True)

meio = spark.read.parquet(f"file://{RAIZ}/mt_f0.5")
for nome, escrever in {
    "csv": lambda d, p: d.write.mode("overwrite").option("header", True).csv(p),
    "csv_gzip": lambda d, p: d.write.mode("overwrite").option("header", True).option("compression", "gzip").csv(p),
    "parquet_snappy": lambda d, p: d.write.mode("overwrite").option("compression", "snappy").parquet(p),
    "parquet_zstd": lambda d, p: d.write.mode("overwrite").option("compression", "zstd").parquet(p),
    "orc": lambda d, p: d.write.mode("overwrite").option("compression", "zstd").orc(p),
}.items():
    destino = f"{RAIZ}/formatos/{nome}"
    escrever(meio.coalesce(8), "file://" + destino)
    linhas.append((nome, round(tamanho_mb(destino), 1)))
    print(f"[ok] formato {nome}: {linhas[-1][1]} MB", flush=True)
with open("/benchmarks/tamanho_formatos.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["formato", "tamanho_mb"])
    w.writerows(linhas)
os.chmod("/benchmarks/tamanho_formatos.csv", 0o666)
spark.stop()
