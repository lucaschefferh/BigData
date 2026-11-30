"""Versões dos gráficos da Parte 1 para os slides 5 e 6.

Mesmas consultas de parte1/notebooks/03_visualizacoes.ipynb, mas com o tamanho exato do espaço no slide (em polegadas)
e fontes de projeção (≥ 12 pt). O título fica no slide; o gráfico traz só eixos, rótulos diretos e a fonte.

Uso (dentro de parte2/):
    python apresentacao/graficos_parte1.py      # grava apresentacao/p1_*.png
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "parte1" / "src"))
import enem  # noqa: E402

SAIDA = Path(__file__).resolve().parent
DESEMP = "treineiro IS NOT TRUE"
FONTE = "Fonte: INEP (microdados do ENEM); IBGE."

enem.estilo()
plt.rcParams.update({"font.size": 13, "axes.labelsize": 13, "xtick.labelsize": 12.5, "ytick.labelsize": 12.5,
                     "legend.fontsize": 12.5, "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white"})


def salvar(fig, nome):
    fig.text(0.01, 0.01, FONTE, fontsize=9.5, color=enem.MUDO, ha="left", va="bottom")
    fig.savefig(SAIDA / f"{nome}.png", dpi=200)
    plt.close(fig)
    print("gravado:", nome)


con = enem.conectar()
enem.criar_visoes_silver(con)
q = lambda sql: con.sql(sql).df()
gold = pd.read_parquet(RAIZ / "data" / "gold" / "uf_ano.parquet")
REGIOES = list(enem.COR_REGIAO)
num = lambda v: f"{v:,.0f}".replace(",", ".")

# ---- slide 5, esquerda: inscritos por 100 mil habitantes (5,95 × 3,1 pol.)
br = gold.groupby("ano").agg(inscritos=("inscritos", "sum"), pop=("populacao", "sum"))
taxa = br.inscritos / br["pop"] * 1e5
fig, ax = plt.subplots(figsize=(5.95, 3.1))
fig.subplots_adjust(left=0.16, right=0.97, top=0.86, bottom=0.2)
ax.axvspan(2019.6, 2021.4, color=enem.GRADE, alpha=0.6, lw=0)
ax.plot(taxa.index, taxa, marker="o", color=enem.CORES[0], lw=2.5, markersize=8)
for a, v in taxa.items():
    ax.annotate(num(v), (a, v), xytext=(0, -20 if a == 2021 else 10), textcoords="offset points", ha="center", fontsize=12.5,
                color=enem.TINTA, fontweight="bold" if a in (2020, 2021) else "normal")
ax.set_ylim(0, taxa.max() * 1.25); ax.set_xlim(2018.6, 2024.4)
ax.set_xticks(taxa.index)
ax.set_ylabel("inscritos por 100 mil hab.")
ax.set_title("Inscritos por 100 mil habitantes", loc="left", fontsize=13, color=enem.TINTA_2, fontweight="normal", pad=8)
salvar(fig, "p1_inscritos_100mil")

# ---- slide 5, direita: redação válida por região (5,95 × 3,1 pol.)
reg = q(f"""SELECT ano, regiao, AVG(CASE WHEN {DESEMP} AND redacao_valida THEN nota_redacao END) redacao
            FROM resultados GROUP BY 1, 2 ORDER BY 1, 2""")
red = reg.pivot(index="ano", columns="regiao", values="redacao")[REGIOES]
fig, ax = plt.subplots(figsize=(5.95, 3.1))
fig.subplots_adjust(left=0.13, right=0.77, top=0.86, bottom=0.2)
ax.axvspan(2019.6, 2021.4, color=enem.GRADE, alpha=0.6, lw=0)
for r in REGIOES:
    ax.plot(red.index, red[r], marker="o", color=enem.COR_REGIAO[r], lw=2.2, markersize=6)
# rótulos diretos à direita, afastados para não colidir
fim = red.loc[2024].sort_values()
pos, ult = {}, -1e9
for r, v in fim.items():
    pos[r] = max(v, ult + 9.5); ult = pos[r]
for r in fim.index:
    ax.annotate(r, (2024, fim[r]), xytext=(2024.25, pos[r]), textcoords="data", va="center", fontsize=12, color=enem.TINTA,
                annotation_clip=False)
ax.set_xlim(2018.7, 2024.15); ax.set_xticks(red.index)
ax.set_ylabel("nota média")
ax.set_title("Redação válida, média por região", loc="left", fontsize=13, color=enem.TINTA_2, fontweight="normal", pad=8)
salvar(fig, "p1_redacao_regiao")

# ---- slide 6, esquerda: MT por renda e rede (7,3 × 3,5 pol.)
box = q(f"""SELECT renda_faixa, rede_grupo, QUANTILE_CONT(nota_mt, [0.05, 0.25, 0.5, 0.75, 0.95]) q
            FROM resultados WHERE {DESEMP} AND perfil_vinculado AND renda_faixa <> 'não respondeu'
              AND rede_grupo <> 'não informada' AND nota_mt IS NOT NULL
            GROUP BY 1, 2 ORDER BY 1, 2""")
box[["p5", "q1", "med", "q3", "p95"]] = pd.DataFrame(box.q.tolist(), index=box.index)
faixas = sorted(box.renda_faixa.unique())
fig, ax = plt.subplots(figsize=(7.3, 3.5))
fig.subplots_adjust(left=0.1, right=0.97, top=0.88, bottom=0.22)
for rede, cor, dx in [("pública", enem.CORES[0], -0.19), ("privada", enem.CORES[1], 0.19)]:
    sub = box[box.rede_grupo == rede].set_index("renda_faixa").loc[faixas]
    stats = [dict(med=r.med, q1=r.q1, q3=r.q3, whislo=r.p5, whishi=r.p95, label="") for r in sub.itertuples()]
    ax.bxp(stats, positions=np.arange(len(faixas)) + dx, widths=0.32, showfliers=False, patch_artist=True,
           boxprops=dict(facecolor=cor, edgecolor=cor), medianprops=dict(color="white", lw=2.2),
           whiskerprops=dict(color=cor, lw=1.5), capprops=dict(color=cor, lw=1.5))
    for i, r in enumerate(sub.itertuples()):  # mediana nas pontas (menor renda pública e maior renda privada)
        if (rede == "pública" and i == 0) or (rede == "privada" and i == len(faixas) - 1):
            ax.annotate(f"{r.med:.0f}", (i + dx, r.med), xytext=(-33 if rede == "pública" else 33, 0), textcoords="offset points",
                        ha="center", va="center", fontsize=12.5, fontweight="bold", color=enem.TINTA)
ax.set_xticks(range(len(faixas)), [f.split(". ")[1] for f in faixas])
ax.set_xlabel("renda familiar mensal (salários mínimos)"); ax.set_ylabel("nota de Matemática")
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for c in enem.CORES[:2]], labels=["pública", "privada"], loc="upper left", frameon=False)
ax.set_title("Nota de Matemática, 2019–2023 (caixa: Q1–Q3; haste: P5–P95)", loc="left", fontsize=13, color=enem.TINTA_2, fontweight="normal", pad=8)
salvar(fig, "p1_mt_renda_rede")

# ---- slide 6, direita: pública × privada por UF, 2023 (4,5 × 4,95 pol.)
g5 = gold[gold.ano == 2023].dropna(subset=["media_mt_publica", "media_mt_privada"]).sort_values("gap_mt_privada_publica")
fig, ax = plt.subplots(figsize=(4.5, 4.95))
fig.subplots_adjust(left=0.11, right=0.98, top=0.85, bottom=0.15)
ax.hlines(g5.sigla_uf, g5.media_mt_publica, g5.media_mt_privada, color=enem.EIXO, lw=2, zorder=1)
ax.scatter(g5.media_mt_publica, g5.sigla_uf, color=enem.CORES[0], s=28, zorder=2, label="pública")
ax.scatter(g5.media_mt_privada, g5.sigla_uf, color=enem.CORES[1], s=28, zorder=2, label="privada")
for row in g5.itertuples():
    destaque = row.sigla_uf in (g5.iloc[0].sigla_uf, g5.iloc[-1].sigla_uf)
    ax.text(row.media_mt_privada + 5, row.sigla_uf, f"+{row.gap_mt_privada_publica:.0f}", va="center",
            fontsize=10.5 if destaque else 9, fontweight="bold" if destaque else "normal", color=enem.TINTA if destaque else enem.TINTA_2)
ax.tick_params(axis="y", labelsize=9.5, length=0); ax.tick_params(axis="x", labelsize=11)
ax.grid(axis="y", visible=False)
ax.legend(loc="lower left", bbox_to_anchor=(-0.02, 0.995), ncol=2, frameon=False, fontsize=11, handletextpad=0.1, columnspacing=0.8)
ax.set_xlim(g5.media_mt_publica.min() - 10, g5.media_mt_privada.max() + 38)
ax.set_xlabel("nota média de MT, 2023", fontsize=11.5)
ax.set_title("Vantagem da privada, por UF", loc="left", fontsize=13, color=enem.TINTA_2, fontweight="normal", pad=26)
salvar(fig, "p1_publica_privada_uf")
