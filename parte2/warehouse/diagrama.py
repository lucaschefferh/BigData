"""Desenha o diagrama do esquema estrela a partir de warehouse/gold.dbml.

Uso (dentro de parte2/):
    python warehouse/diagrama.py      # grava reports/figuras/p2_modelo_dimensional.png
"""
import re
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

RAIZ = Path(__file__).resolve().parents[1]
DBML = RAIZ / "warehouse" / "gold.dbml"
SAIDA = RAIZ / "reports" / "figuras" / "p2_modelo_dimensional.png"

TINTA, CINZA, LINHA, FUNDO_CAB = "#0b0b0b", "#52514e", "#898781", "#e8eef8"
COR_FATO = "#2a78d6"


def ler_tabelas(texto: str) -> dict[str, list[tuple[str, str, str]]]:
    """{tabela: [(coluna, tipo, atributos)]} a partir do DBML."""
    tabelas = {}
    for nome, corpo in re.findall(r"Table (\w+) \{(.*?)\n\}", texto, flags=re.S):
        cols = []
        for linha in corpo.strip().splitlines():
            m = re.match(r"\s*(\w+) (\w+)(?: \[(.*)\])?", linha)
            if m and not linha.strip().startswith("Note"):
                cols.append((m.group(1), m.group(2), m.group(3) or ""))
        tabelas[nome] = cols
    return tabelas


def caixa(ax, x, y, largura, titulo, linhas, destaque=False):
    """Desenha uma tabela com cabeçalho; devolve (x, y, largura, altura)."""
    h_linha, h_cab = 0.42, 0.62
    altura = h_cab + h_linha * len(linhas) + 0.15
    cor = COR_FATO if destaque else LINHA
    ax.add_patch(FancyBboxPatch((x, y - altura), largura, altura, boxstyle="round,pad=0,rounding_size=0.12",
                                fc="white", ec=cor, lw=2.2 if destaque else 1.3, zorder=3))
    ax.add_patch(FancyBboxPatch((x, y - h_cab), largura, h_cab, boxstyle="round,pad=0,rounding_size=0.12",
                                fc=COR_FATO if destaque else FUNDO_CAB, ec="none", zorder=4))
    ax.text(x + 0.2, y - h_cab / 2, titulo, va="center", ha="left", fontsize=11.5, fontweight="bold",
            color="white" if destaque else TINTA, zorder=5)
    for i, (texto, peso) in enumerate(linhas):
        ax.text(x + 0.2, y - h_cab - 0.3 - i * h_linha, texto, va="center", ha="left", fontsize=9.2,
                color=TINTA if peso else CINZA, fontweight="bold" if peso == 2 else "normal", zorder=5)
    return x, y, largura, altura


def linhas_dimensao(cols):
    saida = []
    for nome, tipo, attr in cols:
        if "pk" in attr:
            saida.append((f"🔑 {nome}  (PK)".replace("🔑 ", "PK  ").replace("  (PK)", ""), 2))
        else:
            saida.append((f"{nome}", 0))
    return saida


def main():
    t = ler_tabelas(DBML.read_text(encoding="utf-8"))
    fato = t["fato_inscricao"]
    chaves = [c for c, _, a in fato if "ref:" in a]
    nao_aditivas = [c for c, tp, _ in fato if c.startswith(("nota_", "comp"))]
    aditivas = [c for c, tp, _ in fato if tp == "tinyint" and c not in chaves]

    fig, ax = plt.subplots(figsize=(16, 10.5))
    ax.set_xlim(-0.6, 32); ax.set_ylim(0, 21); ax.axis("off")

    linhas_fato = ([("Grão: 1 inscrição em 1 edição (54,6 mi de linhas)", 1), ("", 0)] + [("FK  " + c, 2) for c in chaves] + [("ano  (partição)", 1), ("", 0),
                   ("Medidas não aditivas (média, mediana):", 1)]
                   + [(", ".join(nao_aditivas[i:i + 4]), 0) for i in range(0, len(nao_aditivas), 4)]
                   + [("", 0), ("Medidas aditivas (indicadores 0/1, somáveis):", 1)]
                   + [(", ".join(aditivas[i:i + 3]), 0) for i in range(0, len(aditivas), 3)])
    fx, fy, fw, fh = caixa(ax, 11.2, 16.2, 9.6, "fato_inscricao", linhas_fato, destaque=True)

    pos = {  # (x, y_topo, largura)
        "dim_tempo": (11.9, 20.6, 8.2),
        "dim_geografia": (0.4, 15.2, 7.4),
        "dim_perfil": (24.1, 20.6, 7.5),
        "dim_escola": (24.1, 7.6, 7.5),
        "dim_participacao": (12.4, 5.0, 7.2),
        "fato_populacao_uf": (0.4, 7.0, 7.4),
        "fato_populacao_municipio": (0.4, 3.4, 7.4),
    }
    caixas = {}
    for nome, (x, y, w) in pos.items():
        cols = t[nome]
        if nome.startswith("fato_"):
            linhas = [("FK  " + c if "ref:" in a else c, 2 if "ref:" in a else 0) for c, _, a in cols]
        else:
            linhas = linhas_dimensao(cols)
        if nome == "dim_tempo":  # caixa larga e baixa: duas colunas por linha
            linhas = [linhas[0]] + [(", ".join(n for n, _ in linhas[1:][i:i + 3]), 0) for i in range(0, len(linhas) - 1, 3)]
        caixas[nome] = caixa(ax, x, y, w, nome, linhas, destaque=False)

    def ponto(nome, lado):
        x, y, w, h = caixas[nome] if nome in caixas else (fx, fy, fw, fh)
        return {"esq": (x, y - h / 2), "dir": (x + w, y - h / 2), "cima": (x + w / 2, y), "baixo": (x + w / 2, y - h)}[lado]

    def liga(a, la, b, lb, rotulo=None, deslocamento=0.0):
        (x1, y1), (x2, y2) = ponto(a, la), ponto(b, lb)
        y1 += deslocamento; y2 += deslocamento
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1), zorder=2,
                    arrowprops=dict(arrowstyle="-|>", color=LINHA, lw=1.4, shrinkA=0, shrinkB=0))
        if rotulo:
            ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.25, rotulo, ha="center", va="bottom", fontsize=8.6, color=CINZA,
                    bbox=dict(fc="white", ec="none", pad=0.5), zorder=6)

    liga("fato", "cima", "dim_tempo", "baixo")
    liga("fato", "esq", "dim_geografia", "dir", "município da prova", 0.9)
    liga("fato", "esq", "dim_geografia", "dir", "município da escola", -0.9)
    liga("fato", "dir", "dim_perfil", "esq")
    liga("fato", "dir", "dim_escola", "esq")
    liga("fato", "baixo", "dim_participacao", "cima")
    liga("fato_populacao_uf", "cima", "dim_geografia", "baixo", "codigo_uf")
    # fato_populacao_municipio → dim_geografia: cotovelo pela margem esquerda (não cruza as outras caixas)
    (xm, ym), (xg, yg) = ponto("fato_populacao_municipio", "esq"), ponto("dim_geografia", "esq")
    ax.plot([xm, xm - 0.45, xm - 0.45], [ym, ym, yg], color=LINHA, lw=1.4, zorder=2)
    ax.annotate("", xy=(xg, yg), xytext=(xg - 0.45, yg), zorder=2, arrowprops=dict(arrowstyle="-|>", color=LINHA, lw=1.4, shrinkA=0, shrinkB=0))
    ax.text(xm - 0.55, (ym + yg) / 2, "codigo_municipio", rotation=90, ha="right", va="center", fontsize=8.6, color=CINZA)

    ax.text(0.4, 0.35, "Gold (Spark, catálogo Hive) — esquema estrela: 1 fato + 5 dimensões com chaves substitutas (SK). "
            "dim_geografia tem papel duplo; fato_populacao_* (outro grão) dá o denominador das taxas. Fonte: warehouse/gold.dbml.",
            fontsize=8.6, color=CINZA)
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(SAIDA, dpi=150, bbox_inches="tight", facecolor="white")
    print(f"gravado: {SAIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
