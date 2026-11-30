"""Gráficos de desempenho do painel (aba 3), a partir de app/dados/resultados.csv (cópia de benchmarks/resultados.csv).
Medianas descartam a 1ª repetição (execução fria). Paleta acessível da Parte 1."""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

PASTA = Path(__file__).resolve().parent / "dados"
AZUL, LARANJA, VERDE = "#2a78d6", "#eb6834", "#1baf7a"
TINTA, MUDO, GRADE = "#0b0b0b", "#52514e", "#e1e0d9"
TOTAL = 54_629_733
NOME = {"pandas": "pandas (1 núcleo)", "duckdb": "DuckDB (6 núcleos)", "pyspark_cluster": "PySpark (6 núcleos)",
        "spark_sql": "Spark SQL (HDFS)", "supabase": "Supabase (PostgreSQL)", "mongodb_atlas": "MongoDB Atlas"}
COR = {"pandas": LARANJA, "duckdb": VERDE, "pyspark_cluster": AZUL, "spark_sql": AZUL, "supabase": VERDE, "mongodb_atlas": LARANJA}
FORMA = {"spark_sql": "square", "supabase": "circle", "mongodb_atlas": "diamond"}


def carregar() -> pd.DataFrame:
    df = pd.read_csv(PASTA / "resultados.csv", dtype=str)
    for c in ("Tempo_s", "Fracao_dados", "Executores", "Repeticao", "tempo_servidor_ms", "latencia_rede_ms"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["falha"] = df.Tempo_s.isna()
    return df


def _med(d, chaves):
    q = d[(d.Repeticao > 1) & ~d.falha]
    return q.groupby(chaves)["Tempo_s"].median().reset_index()


def _layout(fig, titulo, altura=430):
    fig.update_layout(title=dict(text=titulo, x=0, font=dict(size=15, color=TINTA)), height=altura, template="plotly_white",
                      margin=dict(t=70, b=50, l=60, r=20), legend=dict(orientation="h", y=-0.2), font=dict(color=MUDO))
    fig.update_xaxes(gridcolor=GRADE); fig.update_yaxes(gridcolor=GRADE)
    return fig


def fig_escala(df):
    fig = make_subplots(rows=1, cols=2, subplot_titles=("Consulta leve (4 colunas, E1)", "Pipeline largo (75 colunas, E5)"))
    for col, exp in ((1, "E1"), (2, "E5")):
        d = df[df.Experimento == exp]
        for tec in ("pandas", "duckdb", "pyspark_cluster"):
            dt = d[d.Tecnologia == tec]
            m = _med(dt, ["Fracao_dados"])
            fig.add_trace(go.Scatter(x=m.Fracao_dados * TOTAL, y=m.Tempo_s, mode="lines+markers", name=NOME[tec],
                                     legendgroup=tec, showlegend=(col == 1), line=dict(color=COR[tec], width=2.5),
                                     marker=dict(size=9, color=COR[tec], line=dict(color="white", width=1.5)),
                                     hovertemplate="%{x:,.0f} linhas<br>%{y:.2f} s<extra>" + NOME[tec] + "</extra>"), row=1, col=col)
            falhas = dt[dt.falha].Fracao_dados.unique()
            if len(falhas):
                x0 = float(min(falhas)) * TOTAL
                fig.add_annotation(x=np.log10(x0), y=0.98, xref=f"x{'' if col == 1 else 2}", yref=f"y{'' if col == 1 else 2} domain",
                                   text=f"✕ {NOME[tec].split(' ')[0]}: falha de memória", showarrow=False, font=dict(color=COR[tec], size=11),
                                   xanchor="right", yanchor="top")
        fig.update_xaxes(type="log", title_text="linhas processadas (escala log)", tickvals=[5e5, 1e6, 5e6, 1e7, 5e7],
                         ticktext=["0,5 mi", "1 mi", "5 mi", "10 mi", "50 mi"], row=1, col=col)
        fig.update_yaxes(type="log", title_text="tempo (s, escala log)", tickvals=[0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50],
                         ticktext=["0,02", "0,05", "0,1", "0,2", "0,5", "1", "2", "5", "10", "20", "50"], row=1, col=col)
    return _layout(fig, "O DuckDB, em uma máquina só, venceu o cluster Spark; o pandas não terminou nos conjuntos grandes")


def fig_speedup(df):
    e2 = _med(df[df.Experimento == "E2"], ["Executores"]).sort_values("Executores")
    e2["speedup"] = e2.Tempo_s.iloc[0] / e2.Tempo_s
    melhor = e2.loc[e2.speedup.idxmax()]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=e2.Executores, y=e2.Executores, mode="lines", name="speedup ideal", line=dict(color=MUDO, dash="dash")))
    fig.add_trace(go.Scatter(x=e2.Executores, y=e2.speedup, mode="lines+markers+text", name="medido", line=dict(color=AZUL, width=2.5),
                             marker=dict(size=10, color=AZUL, line=dict(color="white", width=1.5)),
                             text=[f"{t:.0f} s" for t in e2.Tempo_s], textposition="bottom center",
                             hovertemplate="%{x} executores<br>speedup %{y:.2f}×<extra></extra>"))
    fig.update_xaxes(title_text="executores de 1 núcleo", tickvals=list(e2.Executores)); fig.update_yaxes(title_text="speedup (tempo com 1 ÷ tempo com N)")
    return _layout(fig, f"O ganho para em {melhor.speedup:.1f}×, com {int(melhor.Executores)} executores, e cai com 6".replace(".", ","))


def fig_formatos(df):
    tam = pd.read_csv(PASTA / "tamanho_formatos.csv").set_index("formato").tamanho_mb
    t = _med(df[df.Experimento == "E3"], ["Formato"]).set_index("Formato").Tempo_s
    nomes = {"csv": "CSV", "csv_gzip": "CSV + gzip", "parquet_snappy": "Parquet (snappy)", "parquet_zstd": "Parquet (zstd)", "orc": "ORC (zstd)"}
    ordem = tam.sort_values().index.tolist()
    fig = make_subplots(rows=1, cols=2, subplot_titles=("Espaço em disco (MB)", "Tempo da consulta (s)"), horizontal_spacing=0.18)
    for col, serie, un in ((1, tam, "MB"), (2, t, "s")):
        fig.add_trace(go.Bar(y=[nomes[o] for o in ordem], x=[serie[o] for o in ordem], orientation="h", marker_color=AZUL, showlegend=False,
                             text=[f"{serie[o]:.1f} {un}".replace(".", ",") for o in ordem], textposition="outside", cliponaxis=False,
                             hovertemplate="%{y}: %{x:.2f} " + un + "<extra></extra>"), row=1, col=col)
        fig.update_xaxes(range=[0, serie.max() * 1.45], row=1, col=col)
    return _layout(fig, f"Parquet ocupa {tam['csv'] / tam['parquet_zstd']:.0f}× menos disco que o CSV e responde {t['csv'] / t['parquet_zstd']:.0f}× mais rápido", 380)


def fig_silver_gold(df):
    e4 = _med(df[df.Experimento == "E4"], ["consulta", "Formato"])
    consultas = {"taxa_falta_por_ano": "Taxa de falta por ano", "mt_por_renda_e_rede": "MT por renda × rede",
                 "top10_ufs_inscritos_100mil_2024": "Top 10 UFs por inscritos/100 mil"}
    camadas = [("silver", "Silver (tabela plana)", AZUL), ("gold_estrela", "Gold: esquema estrela", LARANJA), ("gold_agregada", "Gold: tabela agregada", VERDE)]
    fig = go.Figure()
    for cam, nome, cor in camadas:
        y = [e4[(e4.consulta == q) & (e4.Formato == cam)].Tempo_s.squeeze() if len(e4[(e4.consulta == q) & (e4.Formato == cam)]) else None for q in consultas]
        fig.add_trace(go.Bar(name=nome, x=list(consultas.values()), y=y, marker_color=cor,
                             text=[f"{v:.2f} s".replace(".", ",") if v is not None else "" for v in y], textposition="outside"))
    fig.update_layout(barmode="group", bargroupgap=0.08); fig.update_yaxes(title_text="tempo (s)")
    return _layout(fig, "O estrela venceu a Silver em 2 de 3 consultas; a agregada responde em 0,06 s")


def fig_servicos(df):
    n = df[df.Experimento.isin(["E10", "E11", "E12"]) & (df.Repeticao > 1) & ~df.falha]
    qs = ["Q04", "Q09", "Q06", "Q08", "Q02", "Q05", "Q10", "Q03", "Q07", "Q01"]
    q = n.groupby(["consulta", "Tecnologia"]).Tempo_s.median().reset_index()
    fig = go.Figure()
    for tec in ("spark_sql", "supabase", "mongodb_atlas"):
        s = q[q.Tecnologia == tec].set_index("consulta").Tempo_s
        fig.add_trace(go.Scatter(x=qs, y=[s.get(c, np.nan) * 1000 for c in qs], mode="markers", name=NOME[tec],
                                 marker=dict(size=11, symbol=FORMA[tec], color=COR[tec], line=dict(color="white", width=1.5)),
                                 hovertemplate="%{x}: %{y:.0f} ms<extra>" + NOME[tec] + "</extra>"))
    piso = n[n.Experimento == "E10"].latencia_rede_ms.median()
    fig.update_yaxes(type="log", range=[np.log10(15), np.log10(2500)], title_text="tempo ponta a ponta (ms, escala log)",
                     tickvals=[20, 50, 100, 200, 500, 1000, 2000], ticktext=["20", "50", "100", "200", "500", "1.000", "2.000"])
    fig.add_shape(type="line", xref="paper", x0=0, x1=1, yref="y", y0=piso, y1=piso, line=dict(color=MUDO, dash="dash", width=1.3))
    fig.add_annotation(xref="paper", x=1, yref="y", y=np.log10(piso), text=f"latência de rede ≈ {piso:.0f} ms", showarrow=False,
                       xanchor="right", yanchor="bottom", font=dict(color=MUDO, size=11))
    return _layout(fig, "O PostgreSQL foi ~5× mais rápido que o MongoDB nas varreduras, 1,6× nas seletivas e igual nas agregadas", 470)
