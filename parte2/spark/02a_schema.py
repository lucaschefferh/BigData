"""E0 — Leitura da Bronze: schema explícito (StructType) × inferência (mergeSchema).

Lê os 'dados' de 2015–2023 (9 anos, ~49 mi de linhas) e força a execução com uma agregação. A inferência precisa
abrir o rodapé de cada arquivo Parquet e unir os schemas (2015–2016 têm colunas extras); o schema explícito não.
"""
from pyspark.sql import functions as F

from comum import BRONZE, SCHEMA_DADOS, cronometrar, registrar_bench, resumo, sessao

spark = sessao("02a_schema")
caminhos = [f"{BRONZE}/ano={a}/dados.parquet" for a in range(2015, 2024)]


def inferido():
    df = spark.read.option("mergeSchema", "true").parquet(*caminhos)
    return df.agg(F.count("NU_NOTA_MT")).collect()[0][0]


def explicito():
    df = spark.read.schema(SCHEMA_DADOS).parquet(*caminhos)
    return df.agg(F.count("NU_NOTA_MT")).collect()[0][0]


linhas = []
for nome, fn in (("inferencia_mergeSchema", inferido), ("schema_explicito", explicito)):
    saidas = cronometrar(fn, 5)
    mediana, dp = resumo([t for t, _ in saidas])
    print(f"{nome}: mediana={mediana:.2f}s dp={dp:.2f}s (1ª/fria={saidas[0][0]:.2f}s) resultado={saidas[0][1]:,}", flush=True)
    for i, (t, r) in enumerate(saidas, 1):
        linhas.append({"Experimento": "E0_schema", "Tecnologia": "pyspark_cluster", "Formato": "parquet",
                       "Fracao_dados": 0.9, "Executores": 2, "Repeticao": i, "Tempo_s": round(t, 3),
                       "consulta": nome, "linhas_resultado": 1,
                       "observacao": "fria" if i == 1 else ""})
registrar_bench(linhas)
spark.stop()
