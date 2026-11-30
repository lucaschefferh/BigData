"""Gera apresentacao/dados_slides.json (séries dos gráficos do deck) direto de benchmarks/resultados.csv. Medianas descartam a 1ª repetição.
Uso: python apresentacao/gerar_dados_slides.py   e depois   PPTX_SKILL_DIR=<pasta do skill pptx> NODE_PATH=<node_modules> node apresentacao/gerar_slides.js"""
import json
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
df = pd.read_csv(RAIZ / "benchmarks" / "resultados.csv", dtype=str)
for c in ("Tempo_s", "Fracao_dados", "Executores", "Repeticao"):
    df[c] = pd.to_numeric(df[c], errors="coerce")
df["falha"] = df.Tempo_s.isna()


def med(d, ch):
    q = d[(d.Repeticao > 1) & ~d.falha]
    return q.groupby(ch).Tempo_s.median()


out = {}
linhas = {0.0092: "0,5 mi", 0.0621: "3,4 mi", 0.2315: "12,6 mi", 0.9207: "50,3 mi"}
e5 = df[df.Experimento == "E5"]
out["e5"] = {"rotulos": list(linhas.values()), "series": {
    t: [round(float(m[f]), 2) if f in m.index else None for f in linhas]
    for t in ("pandas", "duckdb", "pyspark_cluster") for m in [med(e5[e5.Tecnologia == t], "Fracao_dados")]}}
e2 = med(df[df.Experimento == "E2"], "Executores").sort_index()
out["e2"] = {"n": [int(i) for i in e2.index], "speedup": [round(float(e2.iloc[0] / v), 2) for v in e2.values], "seg": [round(float(v), 1) for v in e2.values]}
tam = pd.read_csv(RAIZ / "benchmarks" / "tamanho_formatos.csv").set_index("formato").tamanho_mb
t3 = med(df[df.Experimento == "E3"], "Formato")
ordem = ["csv", "csv_gzip", "orc", "parquet_snappy", "parquet_zstd"]
nom = {"csv": "CSV", "csv_gzip": "CSV + gzip", "orc": "ORC", "parquet_snappy": "Parquet snappy", "parquet_zstd": "Parquet zstd"}
out["e3"] = {"rotulos": [nom[o] for o in ordem], "mb": [round(float(tam[o]), 1) for o in ordem], "s": [round(float(t3[o]), 2) for o in ordem]}
e4 = med(df[df.Experimento == "E4"], ["consulta", "Formato"])
qs = ["taxa_falta_por_ano", "mt_por_renda_e_rede", "top10_ufs_inscritos_100mil_2024"]
out["e4"] = {"rotulos": ["Taxa de falta por ano", "MT por renda × rede", "Top 10 UFs por inscritos/100 mil"],
             "silver": [round(float(e4[(q, "silver")]), 2) for q in qs], "estrela": [round(float(e4[(q, "gold_estrela")]), 2) for q in qs],
             "agregada": [None, None, round(float(e4[(qs[2], "gold_agregada")]), 2)]}
n = df[df.Experimento.isin(["E10", "E11", "E12"]) & (df.Repeticao > 1) & ~df.falha]
g = n.groupby(["Experimento", "consulta", "Tecnologia"]).Tempo_s.median().reset_index().groupby(["Experimento", "Tecnologia"]).Tempo_s.mean() * 1000
out["nuvem"] = {"rotulos": ["Agregadas (2 consultas)", "Seletivas, 1 ano (2)", "Varreduras (6)"],
                **{t: [round(float(g[(e, t)]), 0) for e in ("E10", "E11", "E12")] for t in ("spark_sql", "supabase", "mongodb_atlas")}}
(RAIZ / "apresentacao" / "dados_slides.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("dados_slides.json gerado")
