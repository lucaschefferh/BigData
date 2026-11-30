"""Confere que Supabase e Atlas devolvem OS MESMOS NÚMEROS para cada consulta do painel (com vários filtros).
Credenciais de .env (somente leitura). Uso: python app/testar_fontes.py"""
import itertools
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
load_dotenv(RAIZ / ".env")
from fontes import RENDAS, REDES, UF_REGIAO, Mongo, Supabase  # noqa: E402

pg = Supabase(os.environ["SUPABASE_HOST"], os.environ["SUPABASE_PORT"], os.environ["SUPABASE_DB"],
              os.environ["SUPABASE_USER_LEITURA"], os.environ["SUPABASE_PASSWORD_LEITURA"])
mg = Mongo(os.environ["MONGO_HOST"], os.environ["MONGO_USER_LEITURA"], os.environ["MONGO_PASSWORD_LEITURA"])
TODAS = sorted(UF_REGIAO)
SUL = [u for u, r in UF_REGIAO.items() if r == "Sul"]
CASOS = {
    "serie": [dict(ano_ini=2015, ano_fim=2024, ufs=TODAS), dict(ano_ini=2019, ano_fim=2022, ufs=SUL), dict(ano_ini=2024, ano_fim=2024, ufs=["AP", "SP"])],
    "por_uf": [dict(ano=2024, ufs=TODAS), dict(ano=2019, ufs=SUL)],
    "renda_rede": [dict(ano_ini=2015, ano_fim=2023, ufs=TODAS, redes=REDES, rendas=RENDAS),
                   dict(ano_ini=2019, ano_fim=2021, ufs=SUL, redes=["privada"], rendas=RENDAS[:2])],
    "desclassificacao": [dict(ano_ini=2015, ano_fim=2024, ufs=TODAS), dict(ano_ini=2020, ano_fim=2022, ufs=["CE", "PI"])],
    "dist_mt": [dict(ano=2019, redes=REDES, ufs=TODAS), dict(ano=2023, redes=["pública"], ufs=SUL)],
}
ok = total = 0
for nome, casos in CASOS.items():
    for i, p in enumerate(casos, 1):
        a, b = pg.consulta(nome, p), mg.consulta(nome, p)
        chaves = [c for c in a.columns if not pd.api.types.is_numeric_dtype(a[c]) or c in ("ano", "faixa_mt", "codigo_uf")]
        a, b = a.sort_values(chaves).reset_index(drop=True), b[a.columns].sort_values(chaves).reset_index(drop=True)
        num = [c for c in a.columns if c not in chaves]
        igual = len(a) == len(b) and all(np.allclose(a[c].astype(float), b[c].astype(float), rtol=1e-6, equal_nan=True) for c in num) \
            and all((a[c].astype(str) == b[c].astype(str)).all() for c in chaves)
        total += 1; ok += igual
        print(f"[{'OK' if igual else 'DIVERGE'}] {nome} #{i}: {len(a)} linhas (Supabase) × {len(b)} (Atlas)")
print(f"{ok}/{total} combinações idênticas nas duas fontes")
