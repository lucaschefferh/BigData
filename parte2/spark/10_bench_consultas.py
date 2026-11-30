"""E10–E12 no Spark SQL: as mesmas 10 consultas sobre o MESMO recorte (banco `servico`), 5 repetições (1ª = fria).
Complementa benchmarks/rodar_nuvem.py (Supabase e Atlas). Uso: spark-submit 10_bench_consultas.py"""
import re

from comum import agora, medir_spark, registrar_bench, sessao

GRUPOS = {"E10": ["Q04", "Q09"], "E11": ["Q06", "Q08"], "E12": ["Q01", "Q02", "Q03", "Q05", "Q07", "Q10"]}
spark = sessao("10_bench_consultas", catalogo=True)
spark.sparkContext.setLogLevel("ERROR")
partes = re.split(r"^-- @(Q\d\d) ", open("/warehouse/consultas.sql", encoding="utf-8").read(), flags=re.M)[1:]
sql = {partes[i]: partes[i + 1].partition("\n")[2].strip().rstrip(";").replace("gold.", "servico.") for i in range(0, len(partes), 2)}
for exp, qs in GRUPOS.items():
    for q in qs:
        saidas = medir_spark(lambda: (len(spark.sql(sql[q]).collect()), 0))
        registrar_bench([{"Experimento": exp, "Tecnologia": "spark_sql", "Formato": "parquet_hdfs", "Fracao_dados": "recorte",
                          "Executores": 2, "Repeticao": i, "Tempo_s": round(s["t"], 4), "consulta": q, "memoria_mb": s["memoria_mb"],
                          "shuffle_mb": s["shuffle_mb"], "cpu_s": s["cpu_s"], "linhas_resultado": s["r"][0],
                          "timestamp": agora(), "observacao": "fria" if i == 1 else ""} for i, s in enumerate(saidas, 1)])
        ts = sorted(s["t"] for s in saidas[1:])
        print(f"[ok] {exp} {q}: mediana {ts[len(ts) // 2]:.3f}s (fria {saidas[0]['t']:.2f}s)", flush=True)
spark.stop()
