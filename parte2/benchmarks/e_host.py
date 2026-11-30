"""Executor de UMA combinação (experimento, tecnologia, conjunto) para motores de nó único: pandas e DuckDB.
Roda `repeticoes` vezes no mesmo processo e imprime uma linha JSON por repetição (tempo, CPU, pico de memória, resultado).
Chamado por benchmarks/rodar_host.py em processo separado (pico de memória limpo e teto de memória do pandas).
Uso: python benchmarks/e_host.py <E1|E5> <pandas|duckdb> <diretorio_parquet> [repeticoes]
"""
import json
import resource
import sys
import time

E, TECNICA, DIR = sys.argv[1], sys.argv[2], sys.argv[3]
REPS = int(sys.argv[4]) if len(sys.argv) > 4 else 5
if TECNICA == "pandas":  # teto de 6 GiB de memória virtual: estouro vira MemoryError (registrado), não trava a máquina
    resource.setrlimit(resource.RLIMIT_AS, (6 * 2**30, 6 * 2**30))


def e1_pandas():
    import pandas as pd
    df = pd.read_parquet(DIR, columns=["ano", "sigla_uf", "treineiro", "nota_mt"])
    d = df[~(df["treineiro"] == True)]  # noqa: E712  (nulo conta como não treineiro, como `IS NOT TRUE`)
    g = d.groupby(["ano", "sigla_uf"])["nota_mt"].agg(["mean", "size"])
    return int(len(g)), int(g["size"].sum())


def e1_duckdb():
    import duckdb
    c = duckdb.connect()
    c.execute("SET threads=6")
    r = c.execute(f"""SELECT COUNT(*), SUM(n) FROM (SELECT ano, sigla_uf, AVG(nota_mt) m, COUNT(*) n
        FROM read_parquet('{DIR}/*.parquet') WHERE treineiro IS NOT TRUE GROUP BY ano, sigla_uf)""").fetchone()
    return int(r[0]), int(r[1])


def e5_pandas():
    import pandas as pd
    df = pd.read_parquet(DIR)
    cols = [c for c in df.columns if c != "NU_INSCRICAO"]
    return int(len(df)), int(df.duplicated(subset=cols, keep=False).sum())


def e5_duckdb():
    import duckdb
    c = duckdb.connect()
    c.execute("SET threads=6")
    c.execute("SET memory_limit='5GB'")
    r = c.execute(f"""SELECT SUM(n), SUM(CASE WHEN c > 1 THEN c ELSE 0 END) FROM (
        SELECT COUNT(*) c, COUNT(*) n FROM (SELECT hash(x) h FROM (SELECT * EXCLUDE (NU_INSCRICAO)
        FROM read_parquet('{DIR}/*.parquet')) x) GROUP BY h)""").fetchone()
    return int(r[0]), int(r[1])


FN = {("E1", "pandas"): e1_pandas, ("E1", "duckdb"): e1_duckdb, ("E5", "pandas"): e5_pandas, ("E5", "duckdb"): e5_duckdb}[(E, TECNICA)]
for i in range(1, REPS + 1):
    t0, c0 = time.perf_counter(), time.process_time()
    try:
        res = FN()
        out = {"rep": i, "t": time.perf_counter() - t0, "cpu_s": time.process_time() - c0, "resultado": res}
    except MemoryError:
        out = {"rep": i, "falha": "falha_memoria", "t": time.perf_counter() - t0}
    except Exception as e:  # pyarrow/duckdb sem memória costumam subir como outros tipos
        txt = str(e).lower()
        out = {"rep": i, "falha": "falha_memoria" if ("memory" in txt or "alloc" in txt) else f"erro:{type(e).__name__}",
               "t": time.perf_counter() - t0}
    out["pico_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(json.dumps(out), flush=True)
    if "falha" in out:
        break  # repetir um estouro de memória não acrescenta informação
