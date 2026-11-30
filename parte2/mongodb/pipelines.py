"""As 10 consultas analíticas como pipelines de agregação do MongoDB (banco dw_enem).

Cada entrada: (coleção, pipeline, colunas na ordem do SQL). Resultados são validados contra o Spark SQL sobre o MESMO
recorte (reports/consultas_recorte/Qnn.csv). Documentos usam chaves curtas (ver mongodb/carga.py).
Uso: python mongodb/pipelines.py            (usa o usuário SOMENTE LEITURA do painel)
"""
import csv
import json
import os
import sys
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv
from pymongo import MongoClient

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "benchmarks"))
from comparar import iguais  # noqa: E402

load_dotenv(RAIZ / ".env")
NAO_TREINEIRO = {"$match": {"p.tr": {"$ne": True}}}  # equivale a `treineiro IS NOT TRUE` (ausente/nulo também passa)
TEM_NOTA_MT = {"$cond": [{"$isNumber": "$n.mt"}, 1, 0]}
PROJ = lambda *campos: {"$project": {"_id": 0, **{c: 1 for c in campos}}}  # noqa: E731

PIPELINES = {
    "Q01": ("fatos", [
        NAO_TREINEIRO,
        {"$group": {"_id": {"ano": "$t.a", "regiao": "$l.reg"}, "media_mt": {"$avg": "$n.mt"},
                    "media_redacao": {"$avg": {"$cond": [{"$eq": ["$f.rv", 1]}, "$n.red", None]}},
                    "inscritos": {"$sum": 1}}},
        {"$project": {"_id": 0, "ano": "$_id.ano", "regiao": "$_id.regiao", "media_mt": 1, "media_redacao": 1, "inscritos": 1}},
        {"$sort": {"ano": 1, "regiao": 1}}],
        ["ano", "regiao", "media_mt", "media_redacao", "inscritos"]),
    "Q02": ("fatos", [
        {"$group": {"_id": "$t.a", "inscritos": {"$sum": 1}, "faltaram_algum_dia": {"$sum": "$f.fa"},
                    "taxa_falta": {"$avg": "$f.fa"}}},
        {"$project": {"_id": 0, "ano": "$_id", "inscritos": 1, "faltaram_algum_dia": 1, "taxa_falta": 1,
                      "periodo": {"$switch": {"branches": [{"case": {"$lte": ["$_id", 2019]}, "then": "pré-pandemia"},
                                                           {"case": {"$lte": ["$_id", 2021]}, "then": "pandemia"}],
                                              "default": "pós-pandemia"}}}},
        {"$sort": {"ano": 1}}],
        ["ano", "periodo", "inscritos", "faltaram_algum_dia", "taxa_falta"]),
    "Q03": ("fatos", [
        {"$match": {"p.v": True, "p.tr": {"$ne": True}, "e.r": {"$ne": "não informada"}}},
        {"$group": {"_id": {"renda_faixa": "$p.rf", "rede_grupo": "$e.r"}, "media_mt": {"$avg": "$n.mt"},
                    "provas": {"$sum": TEM_NOTA_MT}}},
        {"$project": {"_id": 0, "renda_faixa": "$_id.renda_faixa", "rede_grupo": "$_id.rede_grupo", "media_mt": 1, "provas": 1}},
        {"$sort": {"renda_faixa": 1, "rede_grupo": 1}}],
        ["renda_faixa", "rede_grupo", "media_mt", "provas"]),
    "Q04": ("agg_uf_ano", [
        {"$match": {"ano": 2024}}, {"$sort": {"inscritos_100mil_hab": -1}}, {"$limit": 10},
        PROJ("sigla_uf", "regiao", "inscritos", "populacao", "inscritos_100mil_hab")],
        ["sigla_uf", "regiao", "inscritos", "populacao", "inscritos_100mil_hab"]),
    "Q05": ("fatos", [
        {"$match": {"p.v": True, "p.rf": {"$ne": "não respondeu"}}},
        {"$group": {"_id": "$p.rf", "inscritos": {"$sum": 1}, "taxa_falta": {"$avg": "$f.fa"}}},
        {"$project": {"_id": 0, "renda_faixa": "$_id", "inscritos": 1, "taxa_falta": 1}}, {"$sort": {"renda_faixa": 1}}],
        ["renda_faixa", "inscritos", "taxa_falta"]),
    "Q06": ("fatos", [
        {"$match": {"t.a": 2023, "p.tr": {"$ne": True}, "e.r": {"$ne": "não informada"}}},
        {"$group": {"_id": "$l.uf",
                    "media_privada": {"$avg": {"$cond": [{"$eq": ["$e.r", "privada"]}, "$n.mt", None]}},
                    "media_publica": {"$avg": {"$cond": [{"$eq": ["$e.r", "pública"]}, "$n.mt", None]}}}},
        {"$project": {"_id": 0, "sigla_uf": "$_id", "media_privada": 1, "media_publica": 1,
                      "vantagem_privada": {"$subtract": ["$media_privada", "$media_publica"]}}},
        {"$sort": {"vantagem_privada": -1}}],
        ["sigla_uf", "media_privada", "media_publica", "vantagem_privada"]),
    "Q07": ("fatos", [
        {"$match": {"pa.lc": "presente", "pa.sit": {"$exists": True}}},
        {"$group": {"_id": {"ano": "$t.a", "sit": "$pa.sit"}, "redacoes": {"$sum": 1}}},
        {"$project": {"_id": 0, "ano": "$_id.ano", "situacao_redacao": "$_id.sit", "redacoes": 1}},
        {"$setWindowFields": {"partitionBy": "$ano", "output": {"total_ano": {"$sum": "$redacoes", "window": {"documents": ["unbounded", "unbounded"]}}}}},
        {"$project": {"ano": 1, "situacao_redacao": 1, "redacoes": 1,
                      "pct_do_ano": {"$multiply": [{"$divide": ["$redacoes", "$total_ano"]}, 100]}}},
        {"$sort": {"ano": 1, "redacoes": -1}}, {"$project": {"_id": 0}}],
        ["ano", "situacao_redacao", "redacoes", "pct_do_ano"]),
    "Q08": ("fatos", [
        {"$match": {"t.a": 2019, "n.mt": {"$type": "double"}, "p.tr": {"$ne": True}, "e.r": {"$ne": "não informada"}}},
        {"$group": {"_id": {"faixa": {"$multiply": [{"$floor": {"$divide": ["$n.mt", 100]}}, 100]}, "rede": "$e.r"},
                    "participantes": {"$sum": 1}}},
        {"$project": {"_id": 0, "faixa_mt": "$_id.faixa", "rede_grupo": "$_id.rede", "participantes": 1}},
        {"$sort": {"faixa_mt": 1, "rede_grupo": 1}}],
        ["faixa_mt", "rede_grupo", "participantes"]),
    "Q09": ("agg_municipio_ano", [
        {"$match": {"ano": 2023, "presentes_dia1": {"$gte": 1000}}}, {"$sort": {"media_redacao": -1}}, {"$limit": 10},
        PROJ("nome_municipio", "sigla_uf", "presentes_dia1", "media_redacao", "media_mt")],
        ["nome_municipio", "sigla_uf", "presentes_dia1", "media_redacao", "media_mt"]),
    "Q10": ("fatos", [
        {"$match": {"p.v": True, "p.tr": {"$ne": True}}},
        {"$group": {"_id": {"ano": "$t.a", "sexo": "$p.sx"}, "media_mt": {"$avg": "$n.mt"}, "provas": {"$sum": TEM_NOTA_MT}}},
        {"$project": {"_id": 0, "ano": "$_id.ano", "sexo": "$_id.sexo", "media_mt": 1, "provas": 1}},
        {"$sort": {"ano": 1, "sexo": 1}}],
        ["ano", "sexo", "media_mt", "provas"]),
}


def cliente_leitura():
    uri = (f"mongodb+srv://{quote_plus(os.environ['MONGO_USER_LEITURA'])}:{quote_plus(os.environ['MONGO_PASSWORD_LEITURA'])}"
           f"@{os.environ['MONGO_HOST']}/?retryWrites=true&w=majority")
    return MongoClient(uri, serverSelectionTimeoutMS=30000)


def executar(db, nome):
    colecao, pipe, colunas = PIPELINES[nome]
    docs = list(db[colecao].aggregate(pipe, allowDiskUse=True))
    return colunas, [[d.get(c) for c in colunas] for d in docs]


def main():
    db = cliente_leitura()["dw_enem"]
    saida = RAIZ / "reports" / "consultas_mongo"
    saida.mkdir(exist_ok=True)
    ok = 0
    for nome in PIPELINES:
        colunas, linhas = executar(db, nome)
        with open(saida / f"{nome}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(colunas)
            w.writerows(linhas)
        with open(RAIZ / "reports" / "consultas_recorte" / f"{nome}.csv", newline="", encoding="utf-8") as f:
            ref = list(csv.reader(f))[1:]
        igual = iguais(linhas, ref)
        ok += igual
        print(f"[{'OK' if igual else 'DIVERGE'}] {nome}: {len(linhas):>3} linhas (Spark: {len(ref)})")
        if nome in ("Q01", "Q06", "Q10"):
            colecao, pipe, _ = PIPELINES[nome]
            plano = db.command("explain", {"aggregate": colecao, "pipeline": pipe, "cursor": {}, "allowDiskUse": True},
                               verbosity="executionStats")
            (RAIZ / "reports" / f"explain_mongo_{nome}.json").write_text(json.dumps(plano, default=str, indent=1), encoding="utf-8")
    print(f"{ok}/10 pipelines idênticos ao Spark SQL sobre o mesmo recorte")


if __name__ == "__main__":
    main()
