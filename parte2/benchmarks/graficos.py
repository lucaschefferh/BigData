"""Gráficos de desempenho da Parte 2 (a partir de benchmarks/resultados.csv): reports/figuras/p2_perf_*.png.
Medianas descartam a 1ª repetição (execução fria). Paleta e estilo da Parte 1 (parte1/src/enem.py).
Uso: python benchmarks/graficos.py"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mt
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ.parent / "parte1" / "src"))
import enem  # noqa: E402
enem.FIGURAS = RAIZ / "reports" / "figuras"   # figuras da Parte 2

TOTAL = 54_629_733
enem.estilo()
C = enem.CORES
COR = {"pandas": C[1], "duckdb": C[2], "pyspark_cluster": C[0], "spark_sql": C[0], "supabase": C[2], "mongodb_atlas": C[1]}
NOME = {"pandas": "pandas (1 núcleo)", "duckdb": "DuckDB (6 núcleos)", "pyspark_cluster": "PySpark (6 núcleos, 2 executores)",
        "supabase": "Supabase (PostgreSQL)", "mongodb_atlas": "MongoDB Atlas", "spark_sql": "Spark SQL (HDFS)"}
FONTE = ("Fonte: benchmarks/resultados.csv. Medianas de 4 repetições (1ª, fria, descartada); um computador de 12 threads e 15 GB. "
         "Elaboração própria.")

df = pd.read_csv(RAIZ / "benchmarks" / "resultados.csv", dtype=str)
df["falha"] = pd.to_numeric(df["Tempo_s"], errors="coerce").isna()
for c in ("Tempo_s", "Fracao_dados", "Executores", "Repeticao", "tempo_servidor_ms", "latencia_rede_ms", "shuffle_mb"):
    df[c] = pd.to_numeric(df[c], errors="coerce")


def med(d):
    q = d[(d.Repeticao > 1) & ~d.falha]
    return q.groupby(list(q.columns.intersection(["Tecnologia", "Fracao_dados", "Executores", "Formato", "consulta"])))["Tempo_s"].median()


def fmt_linhas(x, _):
    return f"{x / 1e6:g} mi" if x >= 1e6 else f"{x / 1e3:g} mil"


# ---------------------------------------------------------------- G1: tempo × tamanho (E1 e E5)
fig, eixos = plt.subplots(1, 2, figsize=(11.5, 4.6), sharey=False)
for ax, (exp, titulo, nota) in zip(eixos, [("E1", "Consulta leve (4 colunas)", "média de MT por ano × UF"),
                                           ("E5", "Pipeline largo (75 colunas de texto)", "detecção de duplicatas por hash")]):
    d = df[df.Experimento == exp]
    for tec in ("pandas", "duckdb", "pyspark_cluster"):
        dt = d[d.Tecnologia == tec]
        m = med(dt).reset_index()
        x = m.Fracao_dados * TOTAL
        ax.plot(x, m.Tempo_s, marker="o", color=COR[tec], label=NOME[tec], markersize=7, markeredgecolor=enem.FUNDO, markeredgewidth=1.5)
        falhas = dt[dt.falha].Fracao_dados.unique()
        if len(falhas):
            x0 = min(falhas) * TOTAL
            ax.plot([x0], [0.955], marker="X", color=COR[tec], markersize=11, linestyle="none", clip_on=False,
                    transform=ax.get_xaxis_transform(), markeredgecolor=enem.FUNDO)
            ax.annotate("pandas: falha de memória\n(teto de 6 GiB)", (x0, 0.955), xycoords=ax.get_xaxis_transform(),
                        xytext=(-10, 0), textcoords="offset points", ha="right", va="center", fontsize=8.5, color=enem.TINTA_2)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.xaxis.set_major_formatter(mt.FuncFormatter(fmt_linhas))
    ax.set_xlabel("linhas processadas (escala log)"); ax.set_ylabel("tempo (s, escala log)")
    ax.set_title(titulo); enem.subtitulo(ax, nota)
eixos[0].legend(loc="lower right")
eixos[1].legend(loc="lower right")
fig.suptitle("O DuckDB, em uma máquina só, venceu o cluster Spark; o pandas não terminou nos conjuntos grandes",
             x=0.01, ha="left", fontsize=12.5, fontweight="bold", y=1.09)
enem.fonte(fig, FONTE); enem.salvar(fig, "p2_perf_tempo_tamanho"); plt.close(fig)

# ---------------------------------------------------------------- G2: speedup (E2)
e2 = med(df[df.Experimento == "E2"]).reset_index().sort_values("Executores")
t1 = e2[e2.Executores == 1].Tempo_s.iloc[0]
e2["speedup"] = t1 / e2.Tempo_s
fig, ax = plt.subplots(figsize=(7.2, 4.6))
ns = e2.Executores.values
ax.plot(ns, ns, linestyle="--", color=enem.MUDO, linewidth=1.5, label="speedup ideal")
ax.plot(ns, e2.speedup, marker="o", color=C[0], markersize=8, markeredgecolor=enem.FUNDO, markeredgewidth=1.5, label="medido")
for n, s, t in zip(ns, e2.speedup, e2.Tempo_s):
    ax.annotate(f"{t:.0f} s", (n, s), xytext=(0, -15), textcoords="offset points", ha="center", fontsize=8.5, color=enem.TINTA_2)
ax.set_ylim(0.6, 6.3); ax.set_xticks(ns); ax.set_xlabel("executores de 1 núcleo"); ax.set_ylabel("speedup (tempo com 1 executor ÷ tempo com N)")
ax.set_title(f"O ganho para em {e2.loc[e2.speedup.idxmax(), 'speedup']:.1f}×, com 4 executores, e cai com 6".replace(".", ",")); enem.subtitulo(ax, "pipeline largo, 12,6 mi de linhas")
ax.legend(loc="upper left")
enem.fonte(fig, FONTE); enem.salvar(fig, "p2_perf_speedup"); plt.close(fig)

# ---------------------------------------------------------------- G3: formato (E3) em disco e em tempo
tam = pd.read_csv(RAIZ / "benchmarks" / "tamanho_formatos.csv").set_index("formato").tamanho_mb
e3 = med(df[df.Experimento == "E3"]).reset_index().set_index("Formato").Tempo_s
ordem = tam.sort_values().index.tolist()
rot = {"csv": "CSV", "csv_gzip": "CSV + gzip", "parquet_snappy": "Parquet (snappy)", "parquet_zstd": "Parquet (zstd)", "orc": "ORC (zstd)"}
fig, eixos = plt.subplots(1, 2, figsize=(11.5, 3.9))
for ax, serie, tit, un in ((eixos[0], tam, "Espaço em disco", "MB"), (eixos[1], e3, "Tempo da consulta", "s")):
    y = np.arange(len(ordem))[::-1]
    ax.barh(y, [serie[o] for o in ordem], color=C[0], height=0.62)
    for yy, o in zip(y, ordem):
        ax.annotate(f"{serie[o]:.1f} {un}".replace(".", ","), (serie[o], yy), xytext=(5, 0), textcoords="offset points", va="center", fontsize=9, color=enem.TINTA_2)
    ax.set_yticks(y); ax.set_yticklabels([rot[o] for o in ordem]); ax.set_xlabel(un); ax.set_title(tit)
    ax.set_xlim(0, serie.max() * 1.22); ax.grid(axis="y", visible=False)
fig.suptitle(f"Parquet ocupa {tam['csv'] / tam['parquet_zstd']:.0f}× menos disco que o CSV e responde {e3['csv'] / e3['parquet_zstd']:.0f}× mais rápido",
             x=0.01, ha="left", fontsize=12.5, fontweight="bold", y=1.12)
enem.fonte(fig, FONTE + " 27,3 mi de linhas, 4 colunas."); enem.salvar(fig, "p2_perf_formatos"); plt.close(fig)

# ---------------------------------------------------------------- G4: Silver × Gold (E4)
e4 = med(df[df.Experimento == "E4"]).reset_index()
consultas = ["taxa_falta_por_ano", "mt_por_renda_e_rede", "top10_ufs_inscritos_100mil_2024"]
rotc = {"taxa_falta_por_ano": "Taxa de falta\npor ano", "mt_por_renda_e_rede": "MT por renda\n× rede", "top10_ufs_inscritos_100mil_2024": "Top 10 UFs por\ninscritos/100 mil"}
camadas = [("silver", "Silver (tabela plana)", C[0]), ("gold_estrela", "Gold: esquema estrela", C[1]), ("gold_agregada", "Gold: tabela agregada", C[2])]
fig, ax = plt.subplots(figsize=(8.6, 4.6))
larg = 0.26
for k, (cam, nome, cor) in enumerate(camadas):
    vals = [e4[(e4.consulta == q) & (e4.Formato == cam)].Tempo_s.squeeze() if len(e4[(e4.consulta == q) & (e4.Formato == cam)]) else np.nan
            for q in consultas]
    xs = np.arange(len(consultas)) + (k - 1) * (larg + 0.02)
    ax.bar(xs, vals, width=larg, color=cor, label=nome)
    for x, v in zip(xs, vals):
        if not np.isnan(v):
            ax.annotate(f"{v:.2f} s".replace(".", ","), (x, v), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8.5, color=enem.TINTA_2)
ax.set_xticks(range(len(consultas))); ax.set_xticklabels([rotc[q] for q in consultas]); ax.set_ylabel("tempo (s)")
ax.grid(axis="x", visible=False); ax.legend(loc="upper right")
ax.set_title("O estrela venceu a Silver em 2 de 3 consultas; a agregada responde em 0,06 s"); enem.subtitulo(ax, "Spark SQL, 54,6 mi de inscrições")
enem.fonte(fig, FONTE); enem.salvar(fig, "p2_perf_silver_gold"); plt.close(fig)

# ---------------------------------------------------------------- G5: Spark × Supabase × Atlas (E10–E12)
n = df[df.Experimento.isin(["E10", "E11", "E12"])]
if {"supabase", "mongodb_atlas", "spark_sql"} <= set(n.Tecnologia):
    q = n[(n.Repeticao > 1) & ~n.falha].groupby(["consulta", "Tecnologia"]).agg(
        total=("Tempo_s", "median"), servidor=("tempo_servidor_ms", "median"), rede=("latencia_rede_ms", "median")).reset_index()
    qs = ["Q04", "Q09", "Q06", "Q08", "Q02", "Q05", "Q10", "Q03", "Q07", "Q01"]
    fig, ax = plt.subplots(figsize=(11, 4.9))
    tecs = ["spark_sql", "supabase", "mongodb_atlas"]
    marcas = {"spark_sql": "s", "supabase": "o", "mongodb_atlas": "D"}  # forma além da cor: identidade nunca só pela cor
    for k, tec in enumerate(tecs):
        sub = q[q.Tecnologia == tec].set_index("consulta")
        xs = np.arange(len(qs)) + (k - 1) * 0.22
        ax.plot(xs, [sub.total.get(c, np.nan) * 1000 for c in qs], linestyle="none", marker=marcas[tec], markersize=9,
                color=COR[tec], markeredgecolor=enem.FUNDO, markeredgewidth=1.5, label=NOME[tec])
    piso = n[(n.Experimento == "E10")].latencia_rede_ms.median()
    ax.axhline(piso, color=enem.MUDO, linestyle="--", linewidth=1.3, zorder=0)
    ax.text(1.005, piso, f"latência\nde rede\n≈ {piso:.0f} ms", transform=ax.get_yaxis_transform(), va="center", ha="left",
            fontsize=8.5, color=enem.TINTA_2)
    for x in (1.5, 3.5):
        ax.axvline(x, color=enem.GRADE, linewidth=1.2, zorder=0)
    ax.set_yscale("log"); ax.set_xticks(range(len(qs))); ax.set_xticklabels(qs); ax.set_ylabel("tempo ponta a ponta (ms, escala log)")
    ax.set_ylim(15, 2500); ax.grid(axis="x", visible=False)
    for x, rot in ((0.5, "agregadas"), (2.5, "seletivas (1 ano)"), (6.5, "varreduras da fato")):
        ax.text(x, 1.0, rot, transform=ax.get_xaxis_transform(), ha="center", va="bottom", fontsize=9, color=enem.TINTA_2)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.07), ncol=3)
    ax.set_title("O PostgreSQL foi ~5× mais rápido que o MongoDB nas varreduras, 1,6× nas seletivas e igual nas agregadas", pad=26)
    enem.subtitulo(ax, "")
    enem.fonte(fig, FONTE + " Mesmo recorte de 821.792 inscrições nos três."); enem.salvar(fig, "p2_perf_servicos"); plt.close(fig)
    print("p2_perf_servicos gerado")
else:
    print("E10–E12 incompletos (falta Atlas): p2_perf_servicos não gerado")
print("ok")
