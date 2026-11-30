"""Executa supabase/consultas.sql no Supabase, compara cada resultado com a referência do Spark SQL sobre o MESMO recorte
(reports/consultas_recorte/Qnn.csv, gerada por spark/06_consultas_gold.py servico consultas_recorte) e guarda
EXPLAIN (ANALYZE, BUFFERS) de 3 consultas. Só agregados são lidos/gravados.
Uso: python supabase/rodar_consultas.py
"""
import csv
import os
import re
from decimal import Decimal
from pathlib import Path

import psycopg
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
load_dotenv(RAIZ / ".env")
SAIDA = RAIZ / "reports" / "consultas_supabase"
SAIDA.mkdir(exist_ok=True)
EXPLAIN = ("Q01", "Q06", "Q10")


def blocos():
    texto = (RAIZ / "supabase" / "consultas.sql").read_text(encoding="utf-8")
    partes = re.split(r"^-- @(Q\d\d) ", texto, flags=re.M)[1:]
    for i in range(0, len(partes), 2):
        desc, _, sql = partes[i + 1].partition("\n")
        yield partes[i], desc, sql.strip().rstrip(";")


def norm(v):
    if v is None or v == "":
        return None
    if isinstance(v, (int, float, Decimal)):
        return round(float(v), 3)
    try:
        return round(float(v), 3)
    except (TypeError, ValueError):
        return str(v)


def comparavel(linhas):
    return sorted(tuple(norm(v) for v in l) for l in linhas)


def main():
    con = psycopg.connect(host=os.environ["SUPABASE_HOST"], port=os.environ["SUPABASE_PORT"], dbname=os.environ["SUPABASE_DB"],
                          user=os.environ["SUPABASE_USER_LEITURA"], password=os.environ["SUPABASE_PASSWORD_LEITURA"],
                          sslmode="require", connect_timeout=30)
    ok = 0
    for nome, desc, sql in blocos():
        cur = con.execute(sql)
        cols = [d.name for d in cur.description]
        linhas = cur.fetchall()
        with open(SAIDA / f"{nome}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(linhas)
        with open(RAIZ / "reports" / "consultas_recorte" / f"{nome}.csv", newline="", encoding="utf-8") as f:
            ref = list(csv.reader(f))[1:]
        a, b = comparavel(linhas), comparavel(ref)
        # tolerância numérica 1e-3 (PG calcula AVG em numeric; Spark em double)
        igual = len(a) == len(b) and all(
            all((x == y) or (isinstance(x, float) and isinstance(y, float) and abs(x - y) <= 1e-2 * max(1, abs(y)) * 0.1)
                for x, y in zip(ra, rb)) for ra, rb in zip(a, b))
        ok += igual
        print(f"[{'OK' if igual else 'DIVERGE'}] {nome}: {len(linhas):>3} linhas (Spark: {len(ref)}) — {desc[:60]}")
        if nome in EXPLAIN:
            plano = con.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql).fetchall()
            (RAIZ / "reports" / f"explain_supabase_{nome}.txt").write_text("\n".join(r[0] for r in plano), encoding="utf-8")
    print(f"{ok}/10 consultas idênticas ao Spark SQL sobre o mesmo recorte")


if __name__ == "__main__":
    main()
