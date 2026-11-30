"""Compara a Silver da Parte 2 (Spark/HDFS) com a da Parte 1 (DuckDB), por tabela × ano × coluna × métrica.

Uso: python src/validar_silver.py   (depois de spark/submit.sh 03_validar_silver.py)
Saída: reports/validacao_silver.csv (todas as métricas comparadas) e resumo no terminal. Só agregados.
"""
from pathlib import Path

import duckdb
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
spark = pd.read_csv(RAIZ / "reports" / "validacao_silver_spark.csv")
spark = spark[spark.ano.between(2019, 2024)].rename(columns={"valor": "spark"})

con = duckdb.connect()
linhas = []
for tabela in ("resultados", "participantes"):
    q = f"read_parquet('{RAIZ.parent}/data/silver/{tabela}/**/*.parquet', hive_partitioning=true)"
    cols = con.sql(f"DESCRIBE SELECT * FROM {q}").df()
    aggs = ["COUNT(*) AS __n"]
    for nome, tipo in zip(cols.column_name, cols.column_type):
        if nome == "ano":
            continue
        aggs.append(f'SUM(("{nome}" IS NULL)::BIGINT) AS "{nome}__nulos"')
        if tipo == "BOOLEAN":
            aggs.append(f'SUM("{nome}"::BIGINT) AS "{nome}__soma"')
        elif tipo in ("TINYINT", "SMALLINT", "INTEGER", "BIGINT", "FLOAT", "DOUBLE") and nome not in (
                "codigo_uf", "codigo_municipio_prova", "codigo_municipio_escola"):
            aggs.append(f'ROUND(AVG("{nome}"::DOUBLE), 3) AS "{nome}__media"')
    df = con.sql(f"SELECT ano, {', '.join(aggs)} FROM {q} GROUP BY ano").df()
    for _, r in df.iterrows():
        for k, v in r.items():
            if k == "ano":
                continue
            col, _, met = k.partition("__")
            linhas.append((tabela, int(r["ano"]), col or "*", met or "n", None if pd.isna(v) else float(v)))
p1 = pd.DataFrame(linhas, columns=["tabela", "ano", "coluna", "metrica", "parte1"])

m = spark.merge(p1, on=["tabela", "ano", "coluna", "metrica"], how="outer")
m["coluna"] = m["coluna"].replace("*", "(linhas)")
# colunas só da Parte 2 / só da Parte 1 aparecem com NaN em um dos lados
m["bate"] = ((m.spark - m.parte1).abs() <= 0.0015) | (m.spark.isna() & m.parte1.isna())
m.to_csv(RAIZ / "reports" / "validacao_silver.csv", index=False)
print(f"métricas comparadas: {len(m):,} | divergentes: {(~m.bate).sum()}")
print(m[~m.bate].groupby(["tabela", "coluna", "metrica"]).size().to_string())
