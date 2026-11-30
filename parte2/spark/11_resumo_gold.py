"""Resumo da Gold para o notebook 03: linhas por tabela, chaves estrangeiras órfãs e partições. Só agregados -> /reports/gold_resumo.json"""
import json
import os

from comum import sessao

spark = sessao("11_resumo_gold", catalogo=True)
spark.sparkContext.setLogLevel("ERROR")
tabelas = [r.tableName for r in spark.sql("SHOW TABLES IN gold").collect()]
resumo = {"tabelas": {t: spark.table(f"gold.{t}").count() for t in sorted(tabelas)},
          "colunas": {t: [(f.name, f.dataType.simpleString()) for f in spark.table(f"gold.{t}").schema.fields] for t in sorted(tabelas)}}
orf = spark.sql("""
    SELECT SUM(CASE WHEN t.tempo_sk IS NULL THEN 1 ELSE 0 END) tempo, SUM(CASE WHEN gp.municipio_sk IS NULL THEN 1 ELSE 0 END) municipio_prova,
           SUM(CASE WHEN ge.municipio_sk IS NULL THEN 1 ELSE 0 END) municipio_escola, SUM(CASE WHEN p.perfil_sk IS NULL THEN 1 ELSE 0 END) perfil,
           SUM(CASE WHEN e.escola_sk IS NULL THEN 1 ELSE 0 END) escola, SUM(CASE WHEN pa.participacao_sk IS NULL THEN 1 ELSE 0 END) participacao
    FROM gold.fato_inscricao f LEFT JOIN gold.dim_tempo t ON t.tempo_sk = f.tempo_sk
    LEFT JOIN gold.dim_geografia gp ON gp.municipio_sk = f.municipio_prova_sk LEFT JOIN gold.dim_geografia ge ON ge.municipio_sk = f.municipio_escola_sk
    LEFT JOIN gold.dim_perfil p ON p.perfil_sk = f.perfil_sk LEFT JOIN gold.dim_escola e ON e.escola_sk = f.escola_sk
    LEFT JOIN gold.dim_participacao pa ON pa.participacao_sk = f.participacao_sk""").collect()[0].asDict()
resumo["fk_orfas"] = {k: int(v or 0) for k, v in orf.items()}
resumo["fato_por_ano"] = {int(r["ano"]): r["n"] for r in spark.sql("SELECT ano, COUNT(*) n FROM gold.fato_inscricao GROUP BY ano ORDER BY ano").collect()}
with open("/reports/gold_resumo.json", "w", encoding="utf-8") as f:
    json.dump(resumo, f, ensure_ascii=False, indent=1)
os.chmod("/reports/gold_resumo.json", 0o666)
print("[ok] /reports/gold_resumo.json:", len(tabelas), "tabelas")
spark.stop()
