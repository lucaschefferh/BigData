"""Ponte entre o painel e as fontes: segredos (st.secrets), conexões reutilizadas (st.cache_resource) e cache das
consultas (st.cache_data com ttl). Registra, para cada consulta, a fonte, o tempo no banco e se veio do cache."""
import json
import time

import pandas as pd
import streamlit as st

from fontes import Mongo, Supabase

FONTES = ["Supabase (PostgreSQL)", "MongoDB Atlas"]
TTL = 3600  # 1 h: os dados não mudam durante a apresentação


@st.cache_resource(show_spinner=False)
def _fonte(nome: str):
    """Uma conexão por fonte, reutilizada entre sessões e reexecuções do script."""
    if nome == FONTES[0]:
        s = st.secrets["supabase"]
        return Supabase(s["host"], s["port"], s["dbname"], s["user"], s["password"])
    m = st.secrets["mongo"]
    return Mongo(m["host"], m["user"], m["password"], m.get("db", "dw_enem"))


_exec = {"rodou": False}


@st.cache_data(ttl=TTL, show_spinner=False)
def _cacheada(fonte: str, consulta: str, params_json: str):
    _exec["rodou"] = True  # só roda em cache MISS
    t0 = time.perf_counter()
    df = _fonte(fonte).consulta(consulta, json.loads(params_json))
    return df, (time.perf_counter() - t0) * 1000


def consultar(consulta: str, **params) -> tuple[pd.DataFrame, dict]:
    """Executa a consulta na fonte escolhida na barra lateral. Devolve (DataFrame, info) com fonte, ms e cache."""
    fonte = st.session_state["fonte"]
    _exec["rodou"] = False
    t0 = time.perf_counter()
    df, ms_banco = _cacheada(fonte, consulta, json.dumps(params, sort_keys=True))
    info = {"consulta": consulta, "fonte": fonte, "ms_banco": ms_banco, "cache": not _exec["rodou"],
            "ms_resposta": (time.perf_counter() - t0) * 1000, "linhas": len(df)}
    st.session_state.setdefault("log", []).append(info)
    return df, info


def rodape(info: dict) -> str:
    cache = "cache (resposta instantânea)" if info["cache"] else "banco de dados"
    return (f"Fonte: **{info['fonte']}** · consulta `{info['consulta']}` · {info['ms_banco']:.0f} ms no banco "
            f"· respondido em {info['ms_resposta']:.0f} ms ({cache}) · {info['linhas']} linhas")
