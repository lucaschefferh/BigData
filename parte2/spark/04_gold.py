"""Gold: esquema estrela do ENEM (2015–2024), registrado no catálogo (banco `gold`).

Processo de negócio: a INSCRIÇÃO de um participante no ENEM. Granularidade: 1 linha = 1 inscrição em 1 edição.

  fato_inscricao ──┬─ dim_tempo        (edição / aplicação)
                   ├─ dim_geografia    (município → UF → região)  papel 1: município da PROVA; papel 2: da ESCOLA
                   ├─ dim_perfil       (perfil socioeconômico do candidato; 2024 = "não vinculado")
                   ├─ dim_escola       (rede, grupo de rede, localização)
                   └─ dim_participacao (presença por prova, situação da redação, língua)

Chaves substitutas: inteiros densos gerados por row_number() sobre a chave natural ordenada (determinísticas).
Membro desconhecido: SK 0 ("não informado") em geografia, para escolas sem município.
Medidas — aditivas: flags 0/1 (presença, falta, prova em branco, redação válida...). Não aditivas: notas e
competências (usar AVG/contagem de não nulos; nunca SUM entre linhas).
Uso: spark-submit 04_gold.py
"""
import time

from pyspark.sql import Window
from pyspark.sql import functions as F

from comum import BRONZE, GOLD, SILVER, sessao

spark = sessao("04_gold", catalogo=True)
spark.sql("CREATE DATABASE IF NOT EXISTS gold LOCATION '" + GOLD + "'")
IBGE = BRONZE.rsplit("/", 1)[0] + "/ibge"
res = spark.read.parquet(f"{SILVER}/resultados")


def chave(cols):
    """Hash de 64 bits da chave natural (nulos tratados); permite juntar fato e dimensão sem null-safe de 12 colunas."""
    return F.xxhash64(*[F.coalesce(F.col(c).cast("string"), F.lit("∅")) for c in cols])


def registrar(df, nome, caminho=None, particao=None):
    destino = f"{GOLD}/{nome}"
    w = df.write.mode("overwrite").option("path", destino)
    if particao:
        w = w.partitionBy(particao)
    w.format("parquet").saveAsTable(f"gold.{nome}")
    n = spark.table(f"gold.{nome}").count()
    print(f"[ok] gold.{nome}: {n:,} linhas", flush=True)
    return n


def dimensao(origem, colunas, sk, nome):
    d = origem.select(*colunas).distinct()
    d = d.withColumn("_h", chave(colunas)).withColumn(sk, F.row_number().over(Window.orderBy(*colunas)).cast("int"))
    assert d.count() == d.select("_h").distinct().count(), f"colisão de hash em {nome}"
    registrar(d.select(sk, *colunas), nome)
    return d.select("_h", sk)


t0 = time.perf_counter()

# ---- dim_tempo ---------------------------------------------------------------------------------
tempo = (res.select("ano", "mes_ano_prova").distinct()
         .withColumn("ano_aplicacao", F.substring("mes_ano_prova", 1, 4).cast("smallint"))
         .withColumn("mes_aplicacao", F.substring("mes_ano_prova", 6, 2).cast("tinyint"))
         .withColumn("periodo", F.when(F.col("ano") <= 2019, "pré-pandemia")
                     .when(F.col("ano") <= 2021, "pandemia").otherwise("pós-pandemia"))
         .withColumnRenamed("ano", "ano_edicao"))
tempo = tempo.withColumn("tempo_sk", F.row_number().over(Window.orderBy("ano_edicao")).cast("int"))
registrar(tempo.select("tempo_sk", "ano_edicao", "ano_aplicacao", "mes_aplicacao", "mes_ano_prova", "periodo"), "dim_tempo")
k_tempo = tempo.select(F.col("ano_edicao").alias("ano"), "tempo_sk")

# ---- dim_geografia (IBGE: 5.571 municípios + membro desconhecido) ---------------------------------
mun = spark.read.parquet(f"{IBGE}/municipios.parquet").select(
    F.col("codigo_municipio").cast("int").alias("codigo_municipio"), "nome_municipio",
    F.col("codigo_uf").cast("tinyint").alias("codigo_uf"), "sigla_uf", "nome_uf", "regiao")
desconhecido = spark.createDataFrame(
    [(0, "Não informado", None, "NI", "Não informado", "Não informado")],
    "codigo_municipio int, nome_municipio string, codigo_uf tinyint, sigla_uf string, nome_uf string, regiao string")
geo = (mun.unionByName(desconhecido)
       .withColumn("municipio_sk", F.row_number().over(Window.orderBy("codigo_municipio")).cast("int") - 1))
registrar(geo.select("municipio_sk", "codigo_municipio", "nome_municipio", "codigo_uf", "sigla_uf", "nome_uf", "regiao"),
          "dim_geografia")
k_geo = geo.select("codigo_municipio", "municipio_sk")

# ---- dimensões por combinação de atributos --------------------------------------------------------
c_perfil = ["faixa_etaria_grupo", "sexo", "cor_raca", "situacao_conclusao", "treineiro",
            "renda_letra", "renda_faixa", "renda_sm", "internet_em_casa", "computador_em_casa",
            "escolaridade_mae", "tipo_escola_declarada", "perfil_vinculado"]
c_escola = ["rede_escola", "rede_grupo", "localizacao_escola"]
c_part = ["presenca_cn", "presenca_ch", "presenca_lc", "presenca_mt", "situacao_redacao", "lingua_estrangeira"]
k_perfil = dimensao(res, c_perfil, "perfil_sk", "dim_perfil")
k_escola = dimensao(res, c_escola, "escola_sk", "dim_escola")
k_part = dimensao(res, c_part, "participacao_sk", "dim_participacao")

# ---- fato_inscricao ---------------------------------------------------------------------------------
B = lambda c: F.col(c).cast("tinyint")
f = (res
     .withColumn("_hp", chave(c_perfil)).withColumn("_he", chave(c_escola)).withColumn("_ha", chave(c_part))
     .join(F.broadcast(k_tempo), "ano")
     .join(F.broadcast(k_perfil.withColumnRenamed("_h", "_hp")), "_hp")
     .join(F.broadcast(k_escola.withColumnRenamed("_h", "_he")), "_he")
     .join(F.broadcast(k_part.withColumnRenamed("_h", "_ha")), "_ha")
     .join(F.broadcast(k_geo.withColumnRenamed("codigo_municipio", "_mp").withColumnRenamed("municipio_sk", "municipio_prova_sk")),
           F.col("codigo_municipio_prova") == F.col("_mp"), "left")
     .join(F.broadcast(k_geo.withColumnRenamed("codigo_municipio", "_me").withColumnRenamed("municipio_sk", "_mesk")),
           F.col("codigo_municipio_escola") == F.col("_me"), "left")
     .withColumn("municipio_escola_sk", F.coalesce(F.col("_mesk"), F.lit(0)))
     .select(
         "tempo_sk", "municipio_prova_sk", "municipio_escola_sk", "perfil_sk", "escola_sk", "participacao_sk",
         "nota_cn", "nota_ch", "nota_lc", "nota_mt", "nota_redacao", "comp1", "comp2", "comp3", "comp4", "comp5",
         B("presente_dia1").alias("presente_dia1"), B("presente_dia2").alias("presente_dia2"),
         B("faltou_algum_dia").alias("faltou_algum_dia"),
         B("branco_cn").alias("branco_cn"), B("branco_ch").alias("branco_ch"),
         B("branco_lc").alias("branco_lc"), B("branco_mt").alias("branco_mt"),
         B("redacao_valida").alias("redacao_valida"), B("redacao_inconsistente").alias("redacao_inconsistente"),
         B("suspeita_duplicata").alias("suspeita_duplicata"),
         B("duplicata_aparente_ausente").alias("duplicata_aparente_ausente"),
         "ano")
     .repartition(F.col("ano"), (F.rand(7) * 3).cast("int")))
n_fato = registrar(f, "fato_inscricao", particao="ano")
n_silver = res.count()
assert n_fato == n_silver, f"fato perdeu/duplicou linhas: {n_fato} != {n_silver}"
print(f"Gold concluída em {time.perf_counter() - t0:.0f}s — fato = silver = {n_silver:,}", flush=True)
spark.stop()
