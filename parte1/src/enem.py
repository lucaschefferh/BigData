"""Utilitários compartilhados pelos notebooks: conexão DuckDB, visões e estilo.

Visões criadas sobre o bronze (tudo texto, como saiu do INEP):
    bronze_resultados  notas, presença e escola — 2019–2023 (arquivo único) + 2024 (RESULTADOS)
    bronze_perfil      perfil e questionário harmonizado — 2019–2023 + 2024 (PARTICIPANTES)
    bronze_unico       2019–2023 completo (perfil e notas na mesma linha)

Em 2024 perfil e notas não têm chave em comum; por isso as duas primeiras visões
são separadas e análises que cruzam perfil × nota usam 2019–2023.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import matplotlib as mpl
import matplotlib.pyplot as plt

RAIZ = Path(__file__).resolve().parents[2]   # raiz do repositório (data/ e certs/ são compartilhados)
BRONZE = RAIZ / "data" / "bronze"
SILVER = RAIZ / "data" / "silver"
GOLD = RAIZ / "data" / "gold"
FIGURAS = RAIZ / "parte1" / "reports" / "figuras"   # a Parte 2 redefine para reports/figuras

PQ = BRONZE / "enem" / "parquet"
ANOS_UNICO = [2019, 2020, 2021, 2022, 2023]

AREAS = ["CN", "CH", "LC", "MT"]
NOTAS = [f"NU_NOTA_{a}" for a in AREAS] + ["NU_NOTA_REDACAO"]
COMPS = [f"NU_NOTA_COMP{i}" for i in range(1, 6)]

# Colunas de resultado comuns aos dois layouts
COLS_RESULTADO = [
    "NU_ANO", "CO_MUNICIPIO_PROVA", "CO_UF_PROVA", "SG_UF_PROVA",
    "CO_MUNICIPIO_ESC", "TP_DEPENDENCIA_ADM_ESC", "TP_LOCALIZACAO_ESC",
    *[f"TP_PRESENCA_{a}" for a in AREAS], *NOTAS, "TP_STATUS_REDACAO", *COMPS,
    "TP_LINGUA",
]

# Perfil: (nome harmonizado, coluna 2019–2023, coluna 2024)
COLS_PERFIL = [
    ("NU_ANO", "NU_ANO", "NU_ANO"),
    ("SG_UF_PROVA", "SG_UF_PROVA", "SG_UF_PROVA"),
    ("CO_MUNICIPIO_PROVA", "CO_MUNICIPIO_PROVA", "CO_MUNICIPIO_PROVA"),
    ("TP_FAIXA_ETARIA", "TP_FAIXA_ETARIA", "TP_FAIXA_ETARIA"),
    ("TP_SEXO", "TP_SEXO", "TP_SEXO"),
    ("TP_COR_RACA", "TP_COR_RACA", "TP_COR_RACA"),
    ("TP_ST_CONCLUSAO", "TP_ST_CONCLUSAO", "TP_ST_CONCLUSAO"),
    ("IN_TREINEIRO", "IN_TREINEIRO", "IN_TREINEIRO"),
    ("Q_ESC_PAI", "Q001", "Q001"),
    ("Q_ESC_MAE", "Q002", "Q002"),
    ("Q_RENDA", "Q006", "Q007"),
    ("Q_COMPUTADOR", "Q024", "Q021"),
    ("Q_INTERNET", "Q025", "Q020"),
]


def conectar(memoria: str = "6GB") -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{memoria}'")
    con.execute("SET preserve_insertion_order=false")
    criar_visoes_bronze(con)
    return con


def _pq(ano: int, tabela: str) -> str:
    return f"read_parquet('{PQ / f'ano={ano}' / f'{tabela}.parquet'}', hive_partitioning=false)"


def criar_visoes_bronze(con: duckdb.DuckDBPyConnection) -> None:
    sel_res = ", ".join(f'"{c}"' for c in COLS_RESULTADO)
    partes = [f"SELECT {sel_res} FROM {_pq(a, 'dados')}" for a in ANOS_UNICO]
    partes.append(f"SELECT {sel_res} FROM {_pq(2024, 'resultados')}")
    con.execute("CREATE OR REPLACE VIEW bronze_resultados AS " + " UNION ALL ".join(partes))

    sel_19 = ", ".join(f'"{antigo}" AS {novo}' for novo, antigo, _ in COLS_PERFIL)
    sel_24 = ", ".join(f'"{novo24}" AS {novo}' for novo, _, novo24 in COLS_PERFIL)
    partes = [f"SELECT {sel_19} FROM {_pq(a, 'dados')}" for a in ANOS_UNICO]
    partes.append(f"SELECT {sel_24} FROM {_pq(2024, 'participantes')}")
    con.execute("CREATE OR REPLACE VIEW bronze_perfil AS " + " UNION ALL ".join(partes))

    partes = [f"SELECT * FROM {_pq(a, 'dados')}" for a in ANOS_UNICO]
    con.execute("CREATE OR REPLACE VIEW bronze_unico AS " + " UNION ALL ".join(partes))


def criar_visoes_silver(con: duckdb.DuckDBPyConnection) -> None:
    for tabela in ("resultados", "participantes"):
        con.execute(
            f"CREATE OR REPLACE VIEW {tabela} AS SELECT * FROM "
            f"read_parquet('{SILVER / tabela}/*/*.parquet', hive_partitioning=true)"
        )


# --------------------------------------------------------------------------- #
# Estilo dos gráficos (paleta de referência validada: scripts/validate_palette.js)
# --------------------------------------------------------------------------- #
CORES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
SEQUENCIAL = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
DIVERGENTE = ("#2a78d6", "#f0efec", "#e34948")
TINTA, TINTA_2, MUDO = "#0b0b0b", "#52514e", "#898781"
GRADE, EIXO, FUNDO = "#e1e0d9", "#c3c2b7", "#fcfcfb"

# Cor fixa por região (a cor segue a entidade, não a posição)
COR_REGIAO = {
    "Norte": CORES[0], "Nordeste": CORES[1], "Centro-Oeste": CORES[2],
    "Sudeste": CORES[3], "Sul": CORES[4],
}


def estilo() -> None:
    mpl.rcParams.update({
        "figure.facecolor": FUNDO, "axes.facecolor": FUNDO, "savefig.facecolor": FUNDO,
        "axes.edgecolor": EIXO, "axes.labelcolor": TINTA_2, "axes.titlecolor": TINTA,
        "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.titlepad": 22,
        "axes.labelsize": 10, "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRADE, "grid.linewidth": 0.6,
        "axes.axisbelow": True, "xtick.color": MUDO, "ytick.color": MUDO,
        "xtick.labelsize": 9, "ytick.labelsize": 9, "lines.linewidth": 2,
        "lines.markersize": 6, "legend.frameon": False, "legend.fontsize": 9,
        "font.size": 10, "figure.dpi": 110, "savefig.dpi": 150,
        "axes.prop_cycle": mpl.cycler(color=CORES),
    })


def salvar(fig, nome: str) -> Path:
    FIGURAS.mkdir(parents=True, exist_ok=True)
    caminho = FIGURAS / f"{nome}.png"
    fig.savefig(caminho, bbox_inches="tight")
    return caminho


def subtitulo(ax, texto: str) -> None:
    ax.text(0, 1.015, texto, transform=ax.transAxes, fontsize=9, color=TINTA_2, va="bottom")


def rotulos_diretos(ax, x, valores: dict[str, float], folga: float | None = None, **kw) -> None:
    """Rótulos no fim das linhas, afastando verticalmente os que ficariam sobrepostos."""
    if folga is None:
        y0, y1 = ax.get_ylim()
        folga = (y1 - y0) * 0.045
    itens = sorted(valores.items(), key=lambda kv: kv[1])
    posicoes = []
    for _, y in itens:
        posicoes.append(max(y, posicoes[-1] + folga) if posicoes else y)
    for (nome, _), y in zip(itens, posicoes):
        ax.annotate(nome, (x, y), xytext=(8, 0), textcoords="offset points", va="center",
                    fontsize=9, color=kw.get("color", TINTA_2), annotation_clip=False)


def fonte(fig, texto: str = "Fonte: INEP, microdados do ENEM; IBGE. Elaboração própria.") -> None:
    fig.text(0.01, -0.02, texto, fontsize=8, color=MUDO, ha="left", va="top")
