"""Utilitários dos notebooks da Parte 2 (importados com `from utils import *`).

REEXECUTAR=1 (variável de ambiente) refaz as etapas pesadas (download, jobs Spark, cargas em nuvem; horas). Por padrão, os notebooks
rodam rápido: conferem e mostram os resultados já produzidos pelo pipeline. Só agregados são exibidos; credenciais vêm do .env e nunca são impressas.
"""
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote_plus

import pandas as pd
from dotenv import load_dotenv
from IPython.display import Image, Markdown, display

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ.parent / "parte1" / "src"), str(RAIZ / "src"), str(RAIZ / "app"), str(RAIZ / "benchmarks")]
load_dotenv(RAIZ / ".env")
import enem  # noqa: E402  (estilo da Parte 1; as figuras da Parte 2 vão para reports/figuras)
enem.FIGURAS = RAIZ / "reports" / "figuras"
REEXECUTAR = os.environ.get("REEXECUTAR", "0") == "1"
PY = f'"{sys.executable}"'   # com aspas: o caminho do projeto tem espaços
pd.set_option("display.width", 160, "display.max_columns", 30, "display.float_format", lambda x: f"{x:,.2f}")
RUIDO = ("WARN", "INFO", "SLF4J", "Setting default log", "To adjust logging")


def sh(cmd: str, timeout: int = 7200, mostrar: int = 25, retorno: bool = False):
    """Executa um comando a partir da raiz do projeto; devolve a saída (sem ruído de log) e levanta erro se falhar."""
    r = subprocess.run(cmd, shell=True, cwd=RAIZ, capture_output=True, text=True, timeout=timeout)
    linhas = [l for l in (r.stdout + r.stderr).splitlines() if l.strip() and not any(k in l for k in RUIDO)]
    if r.returncode != 0:
        raise RuntimeError(f"falhou ({r.returncode}): {cmd}\n" + "\n".join(linhas[-15:]))
    saida = "\n".join(linhas[-mostrar:])
    print(saida)
    return saida if retorno else None   # sem `retorno`, o notebook não repete o texto na saída da célula


def pesado(descricao: str, cmd: str, **kw):
    """Etapa cara: roda só com REEXECUTAR=1; caso contrário, avisa e segue (os artefatos já existem)."""
    if REEXECUTAR:
        print(f"[executando] {descricao}")
        sh(cmd, **kw)
        return
    print(f"[pulado] {descricao}  (REEXECUTAR=1 refaz; comando: {cmd.replace(PY, 'python')})")


def spark(job: str, *args) -> str:
    return sh(f"spark/submit.sh {job} " + " ".join(map(str, args)), timeout=7200)


def figura(nome: str, largura: int = 900):
    display(Image(filename=str(RAIZ / "reports" / "figuras" / f"{nome}.png"), width=largura))


def ler_csv(caminho: str, **kw) -> pd.DataFrame:
    return pd.read_csv(RAIZ / caminho, **kw)


def supabase():
    from fontes import Supabase
    e = os.environ
    return Supabase(e["SUPABASE_HOST"], e["SUPABASE_PORT"], e["SUPABASE_DB"], e["SUPABASE_USER_LEITURA"], e["SUPABASE_PASSWORD_LEITURA"])


def mongo_db():
    from pymongo import MongoClient
    e = os.environ
    uri = f"mongodb+srv://{quote_plus(e['MONGO_USER_LEITURA'])}:{quote_plus(e['MONGO_PASSWORD_LEITURA'])}@{e['MONGO_HOST']}/?retryWrites=true&w=majority"
    return MongoClient(uri, serverSelectionTimeoutMS=30000)["dw_enem"]


def sql(consulta: str, params=None) -> pd.DataFrame:
    """SELECT agregado no Supabase com o usuário somente leitura."""
    import psycopg
    e = os.environ
    with psycopg.connect(host=e["SUPABASE_HOST"], port=e["SUPABASE_PORT"], dbname=e["SUPABASE_DB"], user=e["SUPABASE_USER_LEITURA"],
                         password=e["SUPABASE_PASSWORD_LEITURA"], sslmode="require", connect_timeout=30) as con:
        cur = con.execute(consulta, params)
        return pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])
