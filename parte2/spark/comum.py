"""Utilitários comuns dos jobs Spark (Python 3.8 dentro do contêiner)."""
from pyspark.sql import SparkSession

HDFS = "hdfs://namenode:8020"
BRONZE = HDFS + "/datalake/bronze/enem"
SILVER = HDFS + "/datalake/silver"
GOLD = HDFS + "/datalake/gold"
LOCAL_BRONZE = "/bronze_local"
ANOS = list(range(2015, 2025))


def sessao(nome, executores_max=None, catalogo=False, **conf):
    b = (SparkSession.builder.appName(nome)
         .config("spark.eventLog.enabled", "true")
         .config("spark.eventLog.dir", "file:///spark-events")
         .config("spark.hadoop.dfs.replication", "2")  # só há 2 DataNodes; o cliente Spark não lê o hdfs-site
         .config("spark.sql.parquet.compression.codec", "zstd")
         .config("spark.sql.shuffle.partitions", "24")
         .config("spark.driver.memory", "1g")
         .config("spark.executor.memory", "2g"))
    if catalogo:  # Hive Metastore embutido (Derby): tabelas registradas no banco `gold` sobrevivem às sessões
        b = (b.enableHiveSupport()
             .config("spark.sql.warehouse.dir", GOLD)
             .config("spark.hadoop.javax.jdo.option.ConnectionURL",
                     "jdbc:derby:;databaseName=/metastore/metastore_db;create=true"))
    if executores_max:
        b = b.config("spark.cores.max", str(executores_max))
    for k, v in conf.items():
        b = b.config(k.replace("__", "."), v)
    return b.getOrCreate()


# --------------------------------------------------------------------------- #
# Schemas EXPLÍCITOS da Bronze (tudo texto, como veio do INEP). Ler só estas colunas, sem inferência,
# evita varrer os rodapés do Parquet de todos os anos para unir (mergeSchema) as colunas extras de 2015–2016.
# --------------------------------------------------------------------------- #
from pyspark.sql.types import StringType, StructField, StructType  # noqa: E402

COLS_DADOS = """NU_INSCRICAO NU_ANO TP_FAIXA_ETARIA TP_SEXO TP_ESTADO_CIVIL TP_COR_RACA TP_NACIONALIDADE
TP_ST_CONCLUSAO TP_ANO_CONCLUIU TP_ESCOLA TP_ENSINO IN_TREINEIRO CO_MUNICIPIO_ESC NO_MUNICIPIO_ESC CO_UF_ESC
SG_UF_ESC TP_DEPENDENCIA_ADM_ESC TP_LOCALIZACAO_ESC TP_SIT_FUNC_ESC CO_MUNICIPIO_PROVA NO_MUNICIPIO_PROVA
CO_UF_PROVA SG_UF_PROVA TP_PRESENCA_CN TP_PRESENCA_CH TP_PRESENCA_LC TP_PRESENCA_MT CO_PROVA_CN CO_PROVA_CH
CO_PROVA_LC CO_PROVA_MT NU_NOTA_CN NU_NOTA_CH NU_NOTA_LC NU_NOTA_MT TX_RESPOSTAS_CN TX_RESPOSTAS_CH
TX_RESPOSTAS_LC TX_RESPOSTAS_MT TP_LINGUA TX_GABARITO_CN TX_GABARITO_CH TX_GABARITO_LC TX_GABARITO_MT
TP_STATUS_REDACAO NU_NOTA_COMP1 NU_NOTA_COMP2 NU_NOTA_COMP3 NU_NOTA_COMP4 NU_NOTA_COMP5 NU_NOTA_REDACAO
Q001 Q002 Q003 Q004 Q005 Q006 Q007 Q008 Q009 Q010 Q011 Q012 Q013 Q014 Q015 Q016 Q017 Q018 Q019 Q020 Q021
Q022 Q023 Q024 Q025""".split()
COLS_PARTICIPANTES_2024 = """NU_INSCRICAO NU_ANO TP_FAIXA_ETARIA TP_SEXO TP_ESTADO_CIVIL TP_COR_RACA TP_NACIONALIDADE
TP_ST_CONCLUSAO TP_ANO_CONCLUIU TP_ENSINO IN_TREINEIRO CO_MUNICIPIO_PROVA NO_MUNICIPIO_PROVA CO_UF_PROVA
SG_UF_PROVA Q001 Q002 Q003 Q004 Q005 Q006 Q007 Q008 Q009 Q010 Q011 Q012 Q013 Q014 Q015 Q016 Q017 Q018 Q019
Q020 Q021 Q022 Q023""".split()
COLS_RESULTADOS_2024 = """NU_SEQUENCIAL NU_ANO CO_ESCOLA CO_MUNICIPIO_ESC NO_MUNICIPIO_ESC CO_UF_ESC SG_UF_ESC
TP_DEPENDENCIA_ADM_ESC TP_LOCALIZACAO_ESC TP_SIT_FUNC_ESC CO_MUNICIPIO_PROVA NO_MUNICIPIO_PROVA CO_UF_PROVA
SG_UF_PROVA TP_PRESENCA_CN TP_PRESENCA_CH TP_PRESENCA_LC TP_PRESENCA_MT CO_PROVA_CN CO_PROVA_CH CO_PROVA_LC
CO_PROVA_MT NU_NOTA_CN NU_NOTA_CH NU_NOTA_LC NU_NOTA_MT TX_RESPOSTAS_CN TX_RESPOSTAS_CH TX_RESPOSTAS_LC
TX_RESPOSTAS_MT TP_LINGUA TX_GABARITO_CN TX_GABARITO_CH TX_GABARITO_LC TX_GABARITO_MT TP_STATUS_REDACAO
NU_NOTA_COMP1 NU_NOTA_COMP2 NU_NOTA_COMP3 NU_NOTA_COMP4 NU_NOTA_COMP5 NU_NOTA_REDACAO""".split()


def schema_texto(colunas):
    return StructType([StructField(c, StringType(), True) for c in colunas])


SCHEMA_DADOS = schema_texto(COLS_DADOS)
SCHEMA_PARTICIPANTES_2024 = schema_texto(COLS_PARTICIPANTES_2024)
SCHEMA_RESULTADOS_2024 = schema_texto(COLS_RESULTADOS_2024)


# --------------------------------------------------------------------------- #
# Benchmarks: uma linha por execução em benchmarks/resultados.csv (formato do enunciado + colunas extras)
# --------------------------------------------------------------------------- #
import csv  # noqa: E402
import os  # noqa: E402
import statistics  # noqa: E402
import time  # noqa: E402

CAMPOS_BENCH = ["Experimento", "Tecnologia", "Formato", "Fracao_dados", "Executores", "Repeticao", "Tempo_s",
                "consulta", "memoria_mb", "shuffle_mb", "linhas_resultado", "latencia_rede_ms",
                "tempo_servidor_ms", "cpu_s", "timestamp", "observacao"]
ARQ_BENCH = "/benchmarks/resultados.csv"


def registrar_bench(linhas):
    """Acrescenta linhas (dicts) ao CSV de resultados; campos ausentes ficam vazios."""
    novo = not os.path.exists(ARQ_BENCH)
    with open(ARQ_BENCH, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS_BENCH)
        if novo:
            w.writeheader()
        for l in linhas:
            w.writerow({c: l.get(c, "") for c in CAMPOS_BENCH})
    os.chmod(ARQ_BENCH, 0o666)


def agora():
    import datetime
    return datetime.datetime.now().isoformat(timespec="seconds")


def _get(url):
    import json
    import urllib.request
    return json.load(urllib.request.urlopen(url, timeout=10))


def estado_rest():
    """Totais cumulativos da aplicação em execução (Spark UI REST, porta 4040): shuffle, entrada, CPU dos executores."""
    try:
        base = "http://localhost:4040/api/v1/applications"
        app = _get(base)[0]["id"]
        st = _get(f"{base}/{app}/stages")
        ex = _get(f"{base}/{app}/allexecutors")
        pico = max([(e.get("peakMemoryMetrics") or {}).get("JVMHeapMemory", 0) for e in ex if e["id"] != "driver"] or [0])
        return {"shuffle": sum(s.get("shuffleWriteBytes", 0) for s in st), "entrada": sum(s.get("inputBytes", 0) for s in st),
                "cpu_ns": sum(s.get("executorCpuTime", 0) for s in st), "pico_heap": pico}
    except Exception:
        return {"shuffle": 0, "entrada": 0, "cpu_ns": 0, "pico_heap": 0}


def medir_spark(fn, repeticoes=5):
    """Como cronometrar(), mas devolve também, por repetição: shuffle (MB), CPU dos executores (s) e pico de heap (MB)."""
    saidas = []
    for _ in range(repeticoes):
        a = estado_rest()
        t0 = time.perf_counter()
        r = fn()
        dt = time.perf_counter() - t0
        b = estado_rest()
        saidas.append({"t": dt, "r": r, "shuffle_mb": round((b["shuffle"] - a["shuffle"]) / 2**20, 2),
                       "cpu_s": round((b["cpu_ns"] - a["cpu_ns"]) / 1e9, 2), "memoria_mb": round(b["pico_heap"] / 2**20, 1)})
    return saidas


def cronometrar(fn, repeticoes=5):
    """Executa fn() `repeticoes` vezes e devolve [(tempo_s, resultado)]; a 1ª repetição é a execução 'fria'."""
    saidas = []
    for _ in range(repeticoes):
        t0 = time.perf_counter()
        r = fn()
        saidas.append((time.perf_counter() - t0, r))
    return saidas


def resumo(tempos):
    q = [t for t in tempos[1:]] or tempos  # descarta a 1ª (aquecimento)
    return statistics.median(q), (statistics.stdev(q) if len(q) > 1 else 0.0)
