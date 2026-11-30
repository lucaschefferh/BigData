"""Ingestão Bronze: Parquet local (texto, como veio do INEP) -> HDFS, particionado por ano.

Regra da camada: dados NUNCA são alterados; só se acrescentam `data_ingestao` e `arquivo_origem`.
Uso: spark-submit /opt/jobs/01_ingestao.py [ano ...]
"""
import glob
import os
import sys
import time
from datetime import datetime

from pyspark.sql import functions as F

from comum import ANOS, BRONZE, LOCAL_BRONZE, sessao

spark = sessao("01_ingestao_bronze")
anos = [int(a) for a in sys.argv[1:]] if sys.argv[1:] else ANOS
agora = datetime.now().isoformat(timespec="seconds")

for ano in anos:
    for arq in sorted(glob.glob(f"{LOCAL_BRONZE}/enem/parquet/ano={ano}/*.parquet")):
        tabela = os.path.basename(arq)  # dados.parquet | participantes.parquet | resultados.parquet
        destino = f"{BRONZE}/ano={ano}/{tabela}"
        t0 = time.perf_counter()
        df = (spark.read.parquet("file://" + arq)
              .withColumn("data_ingestao", F.lit(agora))
              .withColumn("arquivo_origem", F.lit(f"microdados_enem_{ano}.zip/{tabela}")))
        df.write.mode("overwrite").parquet(destino)
        n = spark.read.parquet(destino).count()
        print(f"[ok] {ano} {tabela}: {n:,} linhas em {time.perf_counter() - t0:.1f}s -> {destino}", flush=True)

# Segunda fonte (IBGE): pequenas tabelas, também na Bronze
for arq in sorted(glob.glob(f"{LOCAL_BRONZE}/ibge/*.parquet")):
    nome = os.path.basename(arq)
    df = (spark.read.parquet("file://" + arq).withColumn("data_ingestao", F.lit(agora))
          .withColumn("arquivo_origem", F.lit(f"API IBGE/{nome}")))
    df.coalesce(1).write.mode("overwrite").parquet(f"{BRONZE.rsplit('/', 1)[0]}/ibge/{nome}")
    print(f"[ok] ibge {nome}: {df.count():,} linhas", flush=True)
spark.stop()
