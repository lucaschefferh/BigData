"""Camada de dados do painel: a MESMA interface para o Supabase (SQL) e o MongoDB Atlas (pipelines de agregação).

Cada consulta recebe parâmetros simples e devolve um DataFrame com as MESMAS colunas nas duas fontes. Todo filtro (período,
UF, rede, renda) é aplicado NO BANCO (WHERE / $match), nunca depois de trazer os dados. Sem dependência do Streamlit,
para poder ser testada isoladamente (app/testar_fontes.py).

Dois conjuntos de dados:
  * agregadas EXATAS da Gold completa (54,6 mi de inscrições): agg_uf_ano, agg_renda_rede_uf_ano
  * RECORTE da fato (amostra estratificada de 1,5%): consultas de motivos de desclassificação e distribuição de notas
Médias entre UFs são ponderadas pelos presentes no 1º dia (aproximação: a agregada não guarda o nº de provas).
"""
from __future__ import annotations

from decimal import Decimal
from urllib.parse import quote_plus

import pandas as pd

UF_REGIAO = {
    "AC": "Norte", "AM": "Norte", "AP": "Norte", "PA": "Norte", "RO": "Norte", "RR": "Norte", "TO": "Norte",
    "AL": "Nordeste", "BA": "Nordeste", "CE": "Nordeste", "MA": "Nordeste", "PB": "Nordeste", "PE": "Nordeste",
    "PI": "Nordeste", "RN": "Nordeste", "SE": "Nordeste",
    "DF": "Centro-Oeste", "GO": "Centro-Oeste", "MS": "Centro-Oeste", "MT": "Centro-Oeste",
    "ES": "Sudeste", "MG": "Sudeste", "RJ": "Sudeste", "SP": "Sudeste", "PR": "Sul", "RS": "Sul", "SC": "Sul",
}
REDES = ["pública", "privada"]
RENDAS = ["1. até 1 SM", "2. 1 a 2,5 SM", "3. 2,5 a 5 SM", "4. 5 a 10 SM", "5. mais de 10 SM"]


def _numerico(df: pd.DataFrame) -> pd.DataFrame:
    """Decimal (PostgreSQL numeric) -> float, para os gráficos."""
    for c in df.columns:
        if not pd.api.types.is_numeric_dtype(df[c]) and df[c].notna().any() and isinstance(df[c].dropna().iloc[0], Decimal):
            df[c] = df[c].astype(float)
    return df


# --------------------------------------------------------------------------- #
# Supabase (PostgreSQL)
# --------------------------------------------------------------------------- #
_PESO_MT = "SUM(media_mt * presentes_dia1) / NULLIF(SUM(CASE WHEN media_mt IS NOT NULL THEN presentes_dia1 END), 0)"
_PESO_RED = "SUM(media_redacao * presentes_dia1) / NULLIF(SUM(CASE WHEN media_redacao IS NOT NULL THEN presentes_dia1 END), 0)"

SQL = {
    "serie": f"""SELECT ano, SUM(inscritos)::bigint AS inscritos,
            SUM(taxa_falta_algum_dia * inscritos) / NULLIF(SUM(inscritos), 0) AS taxa_falta,
            {_PESO_MT} AS media_mt, {_PESO_RED} AS media_redacao,
            SUM(inscritos) * 100000.0 / NULLIF(SUM(populacao), 0) AS inscritos_100mil
        FROM dw.agg_uf_ano WHERE ano BETWEEN %(ano_ini)s AND %(ano_fim)s AND sigla_uf = ANY(%(ufs)s)
        GROUP BY ano ORDER BY ano""",
    "por_uf": """SELECT codigo_uf, sigla_uf, regiao, inscritos, inscritos_100mil_hab AS inscritos_100mil, media_mt, media_redacao,
            taxa_falta_algum_dia AS taxa_falta
        FROM dw.agg_uf_ano WHERE ano = %(ano)s AND sigla_uf = ANY(%(ufs)s) ORDER BY sigla_uf""",
    "renda_rede": f"""SELECT renda_faixa, rede_grupo, SUM(inscritos)::bigint AS inscritos, {_PESO_MT} AS media_mt,
            SUM(taxa_falta_algum_dia * inscritos) / NULLIF(SUM(inscritos), 0) AS taxa_falta
        FROM dw.agg_renda_rede_uf_ano
        WHERE ano BETWEEN %(ano_ini)s AND %(ano_fim)s AND sigla_uf = ANY(%(ufs)s)
          AND rede_grupo = ANY(%(redes)s) AND renda_faixa = ANY(%(rendas)s)
        GROUP BY renda_faixa, rede_grupo ORDER BY renda_faixa, rede_grupo""",
    "desclassificacao": """SELECT f.ano, pa.situacao_redacao, COUNT(*)::bigint AS redacoes
        FROM dw.fato_inscricao f
        JOIN dw.dim_participacao pa ON pa.participacao_sk = f.participacao_sk
        JOIN dw.dim_geografia g ON g.municipio_sk = f.municipio_prova_sk
        WHERE pa.presenca_lc = 'presente' AND pa.situacao_redacao IS NOT NULL
          AND f.ano BETWEEN %(ano_ini)s AND %(ano_fim)s AND g.sigla_uf = ANY(%(ufs)s)
        GROUP BY f.ano, pa.situacao_redacao ORDER BY f.ano, pa.situacao_redacao""",
    "dist_mt": """SELECT (FLOOR(f.nota_mt / 100) * 100)::int AS faixa_mt, e.rede_grupo, COUNT(*)::bigint AS participantes
        FROM dw.fato_inscricao f
        JOIN dw.dim_escola e ON e.escola_sk = f.escola_sk
        JOIN dw.dim_perfil p ON p.perfil_sk = f.perfil_sk
        JOIN dw.dim_geografia g ON g.municipio_sk = f.municipio_prova_sk
        WHERE f.ano = %(ano)s AND f.nota_mt IS NOT NULL AND p.treineiro IS NOT TRUE
          AND e.rede_grupo = ANY(%(redes)s) AND g.sigla_uf = ANY(%(ufs)s)
        GROUP BY 1, 2 ORDER BY 1, 2""",
}


class Supabase:
    nome = "Supabase (PostgreSQL)"

    def __init__(self, host, port, dbname, user, password):
        self._cfg = dict(host=host, port=port, dbname=dbname, user=user, password=password,
                         sslmode="require", connect_timeout=30, autocommit=True)
        self._con = None

    def _conectar(self):
        import psycopg
        self._con = psycopg.connect(**self._cfg)

    def consulta(self, nome: str, p: dict) -> pd.DataFrame:
        import psycopg
        for tentativa in (1, 2):  # o pooler derruba conexões ociosas: reconecta uma vez
            try:
                if self._con is None or self._con.closed:
                    self._conectar()
                with self._con.cursor() as cur:
                    cur.execute(SQL[nome], p)
                    colunas = [d.name for d in cur.description]
                    return _numerico(pd.DataFrame(cur.fetchall(), columns=colunas))
            except (psycopg.OperationalError, psycopg.InterfaceError):
                self._con = None
                if tentativa == 2:
                    raise


# --------------------------------------------------------------------------- #
# MongoDB Atlas (pipelines; documentos com chaves curtas, ver mongodb/carga.py)
# --------------------------------------------------------------------------- #
def _media_ponderada(campo, peso="presentes_dia1"):
    return {"$sum": {"$multiply": [{"$ifNull": [f"${campo}", 0]}, f"${peso}"]}}, \
           {"$sum": {"$cond": [{"$isNumber": f"${campo}"}, f"${peso}", 0]}}


def _razao(num, den):
    return {"$cond": [{"$gt": [f"${den}", 0]}, {"$divide": [f"${num}", f"${den}"]}, None]}


def pipeline(nome: str, p: dict):
    if nome == "serie":
        nm, dm = _media_ponderada("media_mt")
        nr, dr = _media_ponderada("media_redacao")
        return "agg_uf_ano", [
            {"$match": {"ano": {"$gte": p["ano_ini"], "$lte": p["ano_fim"]}, "sigla_uf": {"$in": p["ufs"]}}},
            {"$group": {"_id": "$ano", "inscritos": {"$sum": "$inscritos"}, "pop": {"$sum": "$populacao"},
                        "nt": {"$sum": {"$multiply": ["$taxa_falta_algum_dia", "$inscritos"]}},
                        "nm": nm, "dm": dm, "nr": nr, "dr": dr}},
            {"$project": {"_id": 0, "ano": "$_id", "inscritos": 1, "taxa_falta": _razao("nt", "inscritos"),
                          "media_mt": _razao("nm", "dm"), "media_redacao": _razao("nr", "dr"),
                          "inscritos_100mil": {"$cond": [{"$gt": ["$pop", 0]},
                                                         {"$divide": [{"$multiply": ["$inscritos", 100000]}, "$pop"]}, None]}}},
            {"$sort": {"ano": 1}}]
    if nome == "por_uf":
        return "agg_uf_ano", [
            {"$match": {"ano": p["ano"], "sigla_uf": {"$in": p["ufs"]}}},
            {"$project": {"_id": 0, "codigo_uf": 1, "sigla_uf": 1, "regiao": 1, "inscritos": 1,
                          "inscritos_100mil": "$inscritos_100mil_hab", "media_mt": 1, "media_redacao": 1,
                          "taxa_falta": "$taxa_falta_algum_dia"}},
            {"$sort": {"sigla_uf": 1}}]
    if nome == "renda_rede":
        nm, dm = _media_ponderada("media_mt")
        return "agg_renda_rede_uf_ano", [
            {"$match": {"ano": {"$gte": p["ano_ini"], "$lte": p["ano_fim"]}, "sigla_uf": {"$in": p["ufs"]},
                        "rede_grupo": {"$in": p["redes"]}, "renda_faixa": {"$in": p["rendas"]}}},
            {"$group": {"_id": {"renda_faixa": "$renda_faixa", "rede_grupo": "$rede_grupo"}, "inscritos": {"$sum": "$inscritos"},
                        "nm": nm, "dm": dm, "nt": {"$sum": {"$multiply": ["$taxa_falta_algum_dia", "$inscritos"]}}}},
            {"$project": {"_id": 0, "renda_faixa": "$_id.renda_faixa", "rede_grupo": "$_id.rede_grupo", "inscritos": 1,
                          "media_mt": _razao("nm", "dm"), "taxa_falta": _razao("nt", "inscritos")}},
            {"$sort": {"renda_faixa": 1, "rede_grupo": 1}}]
    if nome == "desclassificacao":
        return "fatos", [
            {"$match": {"pa.lc": "presente", "pa.sit": {"$exists": True}, "t.a": {"$gte": p["ano_ini"], "$lte": p["ano_fim"]},
                        "l.uf": {"$in": p["ufs"]}}},
            {"$group": {"_id": {"ano": "$t.a", "sit": "$pa.sit"}, "redacoes": {"$sum": 1}}},
            {"$project": {"_id": 0, "ano": "$_id.ano", "situacao_redacao": "$_id.sit", "redacoes": 1}},
            {"$sort": {"ano": 1, "situacao_redacao": 1}}]
    if nome == "dist_mt":
        return "fatos", [
            {"$match": {"t.a": p["ano"], "n.mt": {"$type": "double"}, "p.tr": {"$ne": True}, "e.r": {"$in": p["redes"]},
                        "l.uf": {"$in": p["ufs"]}}},
            {"$group": {"_id": {"faixa": {"$multiply": [{"$floor": {"$divide": ["$n.mt", 100]}}, 100]}, "rede": "$e.r"},
                        "participantes": {"$sum": 1}}},
            {"$project": {"_id": 0, "faixa_mt": {"$toInt": "$_id.faixa"}, "rede_grupo": "$_id.rede", "participantes": 1}},
            {"$sort": {"faixa_mt": 1, "rede_grupo": 1}}]
    raise KeyError(nome)


class Mongo:
    nome = "MongoDB Atlas"

    def __init__(self, host, user, password, db="dw_enem"):
        self._uri = (f"mongodb+srv://{quote_plus(user)}:{quote_plus(password)}@{host}/?retryWrites=true&w=majority")
        self._db_nome = db
        self._db = None

    def consulta(self, nome: str, p: dict) -> pd.DataFrame:
        from pymongo import MongoClient
        if self._db is None:
            self._db = MongoClient(self._uri, serverSelectionTimeoutMS=30000)[self._db_nome]
        colecao, pipe = pipeline(nome, p)
        return pd.DataFrame(list(self._db[colecao].aggregate(pipe, allowDiskUse=True)))
