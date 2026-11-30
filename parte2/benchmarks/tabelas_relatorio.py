"""Gera as tabelas Markdown da seção 8 do relatório a partir de benchmarks/resultados.csv (mediana de 4 repetições + desvio)."""
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
df = pd.read_csv(RAIZ / "benchmarks" / "resultados.csv", dtype=str)
for c in ("Tempo_s", "Fracao_dados", "Executores", "Repeticao", "memoria_mb", "shuffle_mb", "cpu_s", "linhas_resultado"):
    df[c] = pd.to_numeric(df[c], errors="coerce")
df["falha"] = df.Tempo_s.isna()
TOTAL = 54_629_733


def v(x, d=2):
    return "–" if pd.isna(x) else f"{x:.{d}f}".replace(".", ",")


def estat(g):
    ok = g[~g.falha].sort_values("Repeticao")
    q = ok[ok.Repeticao > 1]
    return (q.Tempo_s.median() if len(q) else float("nan"), q.Tempo_s.std() if len(q) > 1 else float("nan"),
            ok.Tempo_s.iloc[0] if len(ok) else float("nan"), ok)


def cel(g, d=2):
    m, s, f, ok = estat(g)
    if ok.empty:
        return "**falha de memória**"
    return f"{v(m, d)} ± {v(s, d)}"


def tabela_escala(exp):
    d = df[df.Experimento == exp]
    fr = sorted(d.Fracao_dados.unique())
    lin = ["| Linhas | pandas | DuckDB | PySpark | Spark: shuffle (MB) | Spark: CPU (s) | DuckDB: CPU (s) |", "|---|---|---|---|---|---|---|"]
    for f in fr:
        g = d[d.Fracao_dados == f]
        n = round(f * TOTAL)
        n = {0.0092: 500_000, 0.0621: 3_389_832, 0.2315: 12_649_046, 0.9207: 50_296_789}.get(f, n)
        gp = g[g.Tecnologia == "pyspark_cluster"]; gd = g[g.Tecnologia == "duckdb"]
        lin.append(f"| {f'{n / 1e6:.1f}'.replace('.', ',')} mi | {cel(g[g.Tecnologia == 'pandas'])} | {cel(gd)} | {cel(gp)} | "
                   f"{v(gp[~gp.falha].shuffle_mb.median(), 1)} | {v(gp[~gp.falha].cpu_s.median(), 1)} | {v(gd[~gd.falha].cpu_s.median(), 1)} |")
    return "\n".join(lin)


def tabela_e2():
    d = df[df.Experimento == "E2"]
    t1 = estat(d[d.Executores == 1])[0]
    lin = ["| Executores | Tempo (s) | Speedup | Eficiência | CPU total (s) |", "|---|---|---|---|---|"]
    for n in sorted(d.Executores.unique()):
        g = d[d.Executores == n]
        m, s, _, ok = estat(g)
        lin.append(f"| {int(n)} | {v(m, 1)} ± {v(s, 1)} | {v(t1 / m, 2)}× | {v(100 * t1 / m / n, 0)}% | {v(ok.cpu_s.median(), 1)} |")
    return "\n".join(lin)


def tabela_e3():
    tam = pd.read_csv(RAIZ / "benchmarks" / "tamanho_formatos.csv").set_index("formato").tamanho_mb
    d = df[df.Experimento == "E3"]
    nomes = {"csv": "CSV", "csv_gzip": "CSV + gzip", "parquet_snappy": "Parquet (snappy)", "parquet_zstd": "Parquet (zstd)", "orc": "ORC (zstd)"}
    lin = ["| Formato | Disco (MB) | Tempo (s) | CPU (s) |", "|---|---|---|---|"]
    for f in tam.sort_values().index:
        g = d[d.Formato == f]
        m, s, _, ok = estat(g)
        lin.append(f"| {nomes[f]} | {v(tam[f], 1)} | {v(m, 2)} ± {v(s, 2)} | {v(ok.cpu_s.median(), 1)} |")
    return "\n".join(lin)


def tabela_e4():
    d = df[df.Experimento == "E4"]
    nomes = {"taxa_falta_por_ano": "Taxa de falta por ano", "mt_por_renda_e_rede": "MT por renda × rede",
             "top10_ufs_inscritos_100mil_2024": "Top 10 UFs por inscritos/100 mil (2024)"}
    cam = {"silver": "Silver (plana)", "gold_estrela": "Gold (estrela)", "gold_agregada": "Gold (agregada)"}
    lin = ["| Consulta | Camada | Tempo (s) | CPU (s) |", "|---|---|---|---|"]
    for q, nome in nomes.items():
        for c, cn in cam.items():
            g = d[(d.consulta == q) & (d.Formato == c)]
            if g.empty:
                continue
            m, s, _, ok = estat(g)
            lin.append(f"| {nome} | {cn} | {v(m, 2)} ± {v(s, 2)} | {v(ok.cpu_s.median(), 1)} |")
    return "\n".join(lin)


if __name__ == "__main__":
    for nome, f in (("E1", lambda: tabela_escala("E1")), ("E5", lambda: tabela_escala("E5")), ("E2", tabela_e2),
                    ("E3", tabela_e3), ("E4", tabela_e4)):
        print(f"### {nome}\n{f()}\n")


def tabela_nuvem():
    d = df[df.Experimento.isin(["E10", "E11", "E12"]) & (df.Repeticao > 1)].copy()
    for c in ("tempo_servidor_ms", "latencia_rede_ms"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    r = {}
    for (q, t), g in d.groupby(["consulta", "Tecnologia"]):
        r[(q, t)] = g.Tempo_s.median() * 1000, g.latencia_rede_ms.median()
    grupos = [("agregadas", ["Q04", "Q09"]), ("seletivas (1 ano)", ["Q06", "Q08"]),
              ("varreduras", ["Q02", "Q05", "Q10", "Q03", "Q07", "Q01"])]
    lin = ["| Tipo | Consulta | Spark SQL | Supabase | Atlas | Atlas ÷ Supabase | Servidor Supabase | Servidor Atlas |", "|---|---|---|---|---|---|---|---|"]
    for nome, qs in grupos:
        for q in qs:
            s, p, m = r[(q, "spark_sql")][0], r[(q, "supabase")], r[(q, "mongodb_atlas")]
            lin.append(f"| {nome} | {q} | {s:.0f} ms | {p[0]:.0f} ms | {m[0]:.0f} ms | {m[0] / p[0]:.1f}× | "
                       f"{max(p[0] - p[1], 0):.0f} ms | {max(m[0] - m[1], 0):.0f} ms |".replace(".", ","))
    return "\n".join(lin)
