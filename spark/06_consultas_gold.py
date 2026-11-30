"""Executa as 10 consultas de warehouse/consultas.sql sobre a Gold (Spark SQL): confere que rodam e guarda
o resultado (agregado, poucas linhas) em reports/consultas_gold/Qnn.csv — referência para validar Supabase e Atlas.
Uso: spark-submit 06_consultas_gold.py [banco=gold] [pasta_saida=consultas_gold]
  banco `servico` = o RECORTE enviado ao Supabase/Atlas (referência para validar os bancos em nuvem)."""
import csv
import os
import re
import sys
import time

from comum import sessao

BANCO = sys.argv[1] if len(sys.argv) > 1 else "gold"
SAIDA = "/reports/" + (sys.argv[2] if len(sys.argv) > 2 else "consultas_gold")
spark = sessao("06_consultas_gold", catalogo=True)
texto = open("/warehouse/consultas.sql", encoding="utf-8").read()
blocos = re.split(r"^-- @(Q\d\d) ", texto, flags=re.M)[1:]
os.makedirs(SAIDA, exist_ok=True)
os.chmod(SAIDA, 0o777)
for i in range(0, len(blocos), 2):
    nome, corpo = blocos[i], blocos[i + 1]
    desc, _, sql = corpo.partition("\n")
    t0 = time.perf_counter()
    df = spark.sql(sql.strip().rstrip(";").replace("gold.", BANCO + "."))
    linhas = df.collect()
    dt = time.perf_counter() - t0
    with open(f"{SAIDA}/{nome}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(df.columns)
        w.writerows(linhas)
    os.chmod(f"{SAIDA}/{nome}.csv", 0o666)
    print(f"[ok] {nome}: {len(linhas):>4} linhas em {dt:5.1f}s — {desc[:70]}", flush=True)
spark.stop()
