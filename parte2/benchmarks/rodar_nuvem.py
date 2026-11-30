"""E9–E12: Supabase (PostgreSQL) × MongoDB Atlas, mesmas 10 consultas sobre o MESMO recorte, com usuários SOMENTE LEITURA.

  E9   latência de rede: consulta trivial (SELECT 1 / comando ping), 30 repetições
  E10  consultas sobre as agregadas (Q04, Q09)          E11  consultas seletivas, 1 ano (Q06, Q08)
  E12  varreduras da fato (Q01, Q02, Q03, Q05, Q07, Q10)
Por execução: Tempo_s (ponta a ponta, do cliente), latencia_rede_ms (mediana de 10 pings logo antes) e tempo_servidor_ms
(EXPLAIN ANALYZE no PostgreSQL; explain executionStats no MongoDB, em execução à parte). Repetições INTERCALADAS entre
tecnologias e consultas para que variações de rede/horário afetem os dois igualmente. A 1ª repetição é a 'fria'.
Só agregados são lidos. Uso: python benchmarks/rodar_nuvem.py
"""
import csv
import json
import os
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "mongodb"))
sys.path.insert(0, str(RAIZ / "supabase"))
sys.path.insert(0, str(RAIZ / "benchmarks"))
from pipelines import PIPELINES, cliente_leitura  # noqa: E402
from rodar_consultas import blocos  # noqa: E402

load_dotenv(RAIZ / ".env")
ARQ = RAIZ / "benchmarks" / "resultados.csv"
CAMPOS = ["Experimento", "Tecnologia", "Formato", "Fracao_dados", "Executores", "Repeticao", "Tempo_s", "consulta", "memoria_mb",
          "shuffle_mb", "linhas_resultado", "latencia_rede_ms", "tempo_servidor_ms", "cpu_s", "timestamp", "observacao"]
GRUPOS = {"E10": ["Q04", "Q09"], "E11": ["Q06", "Q08"], "E12": ["Q01", "Q02", "Q03", "Q05", "Q07", "Q10"]}
REPS = 5


def agora():
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")


def pg():
    return psycopg.connect(host=os.environ["SUPABASE_HOST"], port=os.environ["SUPABASE_PORT"], dbname=os.environ["SUPABASE_DB"],
                           user=os.environ["SUPABASE_USER_LEITURA"], password=os.environ["SUPABASE_PASSWORD_LEITURA"],
                           sslmode="require", connect_timeout=30, autocommit=True)


def ms(f):
    t = time.perf_counter()
    r = f()
    return (time.perf_counter() - t) * 1000, r


def servidor_mongo(db, colecao, pipe):
    plano = db.command("explain", {"aggregate": colecao, "pipeline": pipe, "cursor": {}, "allowDiskUse": True},
                       verbosity="executionStats")
    achados = []

    def achar(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "executionTimeMillis":
                    achados.append(v)
                achar(v)
        elif isinstance(o, list):
            for v in o:
                achar(v)
    achar(plano)
    return max(achados) if achados else ""


def main():
    sql = {nome: corpo for nome, _, corpo in blocos()}
    con, mdb = pg(), cliente_leitura()["dw_enem"]
    linhas = []

    def reg(exp, tec, fmt, rep, tempo_ms, consulta, n, rede, srv, obs=""):
        linhas.append({"Experimento": exp, "Tecnologia": tec, "Formato": fmt, "Fracao_dados": "recorte", "Executores": "–",
                       "Repeticao": rep, "Tempo_s": round(tempo_ms / 1000, 4), "consulta": consulta, "linhas_resultado": n,
                       "latencia_rede_ms": round(rede, 1), "tempo_servidor_ms": "" if srv == "" else round(float(srv), 1),
                       "timestamp": agora(), "observacao": ("fria " if rep == 1 else "") + obs})

    # E9: latência trivial
    for rep in range(1, 31):
        t, _ = ms(lambda: con.execute("SELECT 1").fetchall())
        reg("E9", "supabase", "postgres", rep, t, "SELECT 1", 1, t, "", "pooler sa-east-1")
        t, _ = ms(lambda: mdb.command("ping"))
        reg("E9", "mongodb_atlas", "documento", rep, t, "ping", 1, t, "", "sa-east-1")
    print("E9 ok", flush=True)

    def rede_pg():
        return statistics.median(ms(lambda: con.execute("SELECT 1").fetchall())[0] for _ in range(10))

    def rede_mongo():
        return statistics.median(ms(lambda: mdb.command("ping"))[0] for _ in range(10))

    for rep in range(1, REPS + 1):  # repetições intercaladas
        for exp, qs in GRUPOS.items():
            for q in qs:
                colecao, pipe, _ = PIPELINES[q]
                r = rede_pg()
                t, rs = ms(lambda: con.execute(sql[q]).fetchall())
                _, plano = ms(lambda: con.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + sql[q]).fetchall())
                dados = plano[0][0]
                dados = dados if isinstance(dados, list) else json.loads(dados)
                reg(exp, "supabase", "postgres", rep, t, q, len(rs), r, dados[0]["Execution Time"])
                r = rede_mongo()
                t, rs = ms(lambda: list(mdb[colecao].aggregate(pipe, allowDiskUse=True)))
                reg(exp, "mongodb_atlas", "documento", rep, t, q, len(rs), r, servidor_mongo(mdb, colecao, pipe))
        print(f"repetição {rep}/{REPS} ok", flush=True)

    novo = not ARQ.exists()
    with open(ARQ, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        if novo:
            w.writeheader()
        w.writerows(linhas)
    print(f"{len(linhas)} linhas acrescentadas a {ARQ.name}")


if __name__ == "__main__":
    main()
