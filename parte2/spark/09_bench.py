"""Benchmarks do cluster Spark (protocolo: 5 repetições; a 1ª é a execução 'fria'; ação forçada com collect()).

  E1  escala de dados      mt_f0.01 … mt_f1.0, consulta leve (média de MT por ano × UF), 2 executores / 6 núcleos
  E2  speedup              pipeline largo (bronze_n12.6M, hash de 75 colunas), N executores de 1 núcleo (N = argv[2])
  E3  formato de arquivo   a fração 0,5 em CSV, CSV.gz, Parquet (snappy, zstd) e ORC
  E4  Silver × Gold        3 consultas na Silver plana, no esquema estrela e nas agregadas
  E5  pipeline largo       bronze_n0.5M … bronze_n50.3M, hash de 75 colunas e contagem de duplicatas aparentes
Uso: spark-submit 09_bench.py <E1|E2|E3|E4|E5> [N_executores]
"""
import sys

from pyspark.sql import functions as F

from comum import COLS_DADOS, GOLD, SILVER, agora, medir_spark, registrar_bench, sessao

EXP = sys.argv[1]
N = int(sys.argv[2]) if len(sys.argv) > 2 else None
TOTAL = 54_629_733
LOCAL = "file:///gold_local/bench"
E1 = {"mt_f0.01": 546_544, "mt_f0.1": 5_463_930, "mt_f0.5": 27_316_534, "mt_f1.0": 54_629_733}
E5 = {"bronze_n0.5M": 500_000, "bronze_n3.4M": 3_389_832, "bronze_n12.6M": 12_649_046, "bronze_n50.3M": 50_296_789}

if EXP == "E2":  # N executores de 1 núcleo e 800 MB: até 6 no cluster (3 por worker de 2,5 GB)
    spark = sessao("09_bench_E2", executores_max=N, spark__executor__cores="1", spark__executor__memory="800m")
else:
    spark = sessao(f"09_bench_{EXP}", catalogo=(EXP == "E4"))
spark.sparkContext.setLogLevel("ERROR")


def linhas(exp, formato, frac, execs, consulta, saidas, obs_extra=""):
    out = []
    for i, s in enumerate(saidas, 1):
        out.append({"Experimento": exp, "Tecnologia": "pyspark_cluster", "Formato": formato, "Fracao_dados": frac,
                    "Executores": execs, "Repeticao": i, "Tempo_s": round(s["t"], 3), "consulta": consulta,
                    "memoria_mb": s["memoria_mb"], "shuffle_mb": s["shuffle_mb"], "cpu_s": s["cpu_s"],
                    "linhas_resultado": s["r"][0], "timestamp": agora(),
                    "observacao": ("fria " if i == 1 else "") + obs_extra})
    registrar_bench(out)
    ts = sorted(s["t"] for s in saidas[1:])
    print(f"[ok] {exp} {consulta} {formato} frac={frac} exec={execs}: mediana {ts[len(ts) // 2]:.2f}s "
          f"(fria {saidas[0]['t']:.2f}s) shuffle {saidas[-1]['shuffle_mb']} MB", flush=True)


SQL_E1 = """SELECT ano, sigla_uf, AVG(nota_mt) AS m, COUNT(*) AS n FROM t WHERE treineiro IS NOT TRUE GROUP BY ano, sigla_uf"""


def consulta_e1(df):
    df.createOrReplaceTempView("t")
    r = spark.sql(SQL_E1).agg(F.count("*"), F.sum("n")).collect()[0]
    return int(r[0]), int(r[1])


def hash_dups(df):
    cols = [c for c in COLS_DADOS if c != "NU_INSCRICAO"]
    g = df.select(F.xxhash64(*[F.col(c) for c in cols]).alias("h")).groupBy("h").count()
    r = g.agg(F.sum("count"), F.sum(F.when(F.col("count") > 1, F.col("count")).otherwise(0))).collect()[0]
    return int(r[0]), int(r[1])


if EXP == "E1":
    for nome, n in E1.items():
        df = spark.read.parquet(f"{LOCAL}/{nome}")
        linhas("E1", "parquet", round(n / TOTAL, 4), 2, "media_mt_por_ano_uf", medir_spark(lambda: consulta_e1(df)),
               "6 núcleos")
elif EXP == "E5":
    for nome, n in E5.items():
        df = spark.read.parquet(f"{LOCAL}/{nome}")
        linhas("E5", "parquet", round(n / TOTAL, 4), 2, "duplicatas_hash_75_colunas", medir_spark(lambda: hash_dups(df)),
               "6 núcleos")
elif EXP == "E2":
    df = spark.read.parquet(f"{LOCAL}/bronze_n12.6M")
    linhas("E2", "parquet", round(E5["bronze_n12.6M"] / TOTAL, 4), N, "duplicatas_hash_75_colunas",
           medir_spark(lambda: hash_dups(df)), f"{N} executor(es) de 1 núcleo, 800 MB")
elif EXP == "E3":
    from pyspark.sql.types import BooleanType, FloatType, ShortType, StringType, StructField, StructType
    esq = StructType([StructField("ano", ShortType()), StructField("sigla_uf", StringType()),
                      StructField("treineiro", BooleanType()), StructField("nota_mt", FloatType())])
    leitores = {"csv": lambda: spark.read.schema(esq).option("header", True).csv(f"{LOCAL}/formatos/csv"),
                "csv_gzip": lambda: spark.read.schema(esq).option("header", True).csv(f"{LOCAL}/formatos/csv_gzip"),
                "parquet_snappy": lambda: spark.read.parquet(f"{LOCAL}/formatos/parquet_snappy"),
                "parquet_zstd": lambda: spark.read.parquet(f"{LOCAL}/formatos/parquet_zstd"),
                "orc": lambda: spark.read.orc(f"{LOCAL}/formatos/orc")}
    for fmt, abrir in leitores.items():
        linhas("E3", fmt, 0.5, 2, "media_mt_por_ano_uf", medir_spark(lambda: consulta_e1(abrir())))
elif EXP == "E4":
    spark.read.parquet(f"{SILVER}/resultados").createOrReplaceTempView("silver")
    spark.read.parquet(GOLD.rsplit("/", 1)[0] + "/bronze/ibge/populacao_uf.parquet").createOrReplaceTempView("pop")
    consultas = {
        "taxa_falta_por_ano": {
            "silver": "SELECT ano, COUNT(*) n, AVG(CAST(faltou_algum_dia AS INT)) t FROM silver GROUP BY ano",
            "gold_estrela": """SELECT t.ano_edicao, COUNT(*) n, AVG(f.faltou_algum_dia) t FROM gold.fato_inscricao f
                JOIN gold.dim_tempo t ON t.tempo_sk = f.tempo_sk GROUP BY t.ano_edicao"""},
        "mt_por_renda_e_rede": {
            "silver": """SELECT renda_faixa, rede_grupo, AVG(nota_mt) m, COUNT(nota_mt) n FROM silver
                WHERE perfil_vinculado AND treineiro IS NOT TRUE AND rede_grupo <> 'não informada'
                GROUP BY renda_faixa, rede_grupo""",
            "gold_estrela": """SELECT p.renda_faixa, e.rede_grupo, AVG(f.nota_mt) m, COUNT(f.nota_mt) n FROM gold.fato_inscricao f
                JOIN gold.dim_perfil p ON p.perfil_sk = f.perfil_sk JOIN gold.dim_escola e ON e.escola_sk = f.escola_sk
                WHERE p.perfil_vinculado AND p.treineiro IS NOT TRUE AND e.rede_grupo <> 'não informada'
                GROUP BY p.renda_faixa, e.rede_grupo"""},
        "top10_ufs_inscritos_100mil_2024": {
            "silver": """SELECT s.sigla_uf, COUNT(*) * 100000.0 / MAX(p.populacao) r FROM silver s
                JOIN pop p ON p.codigo = s.codigo_uf AND p.ano = s.ano WHERE s.ano = 2024 GROUP BY s.sigla_uf
                ORDER BY r DESC LIMIT 10""",
            "gold_estrela": """SELECT g.sigla_uf, COUNT(*) * 100000.0 / MAX(pu.populacao) r FROM gold.fato_inscricao f
                JOIN gold.dim_tempo t ON t.tempo_sk = f.tempo_sk JOIN gold.dim_geografia g ON g.municipio_sk = f.municipio_prova_sk
                JOIN gold.fato_populacao_uf pu ON pu.codigo_uf = g.codigo_uf AND pu.ano = t.ano_edicao
                WHERE t.ano_edicao = 2024 GROUP BY g.sigla_uf ORDER BY r DESC LIMIT 10""",
            "gold_agregada": "SELECT sigla_uf, inscritos_100mil_hab r FROM gold.agg_uf_ano WHERE ano = 2024 ORDER BY r DESC LIMIT 10"},
    }
    for nome, camadas in consultas.items():
        for camada, sql in camadas.items():
            def rodar(sql=sql):
                rs = spark.sql(sql).collect()
                return len(rs), 0
            linhas("E4", camada, 1.0, 2, nome, medir_spark(rodar))
spark.stop()
