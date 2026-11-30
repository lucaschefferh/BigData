"""Coleta da segunda fonte: IBGE (população, municípios e malha das UFs).

Uso:
    python parte1/src/coleta_ibge.py

Saídas em data/bronze/ibge/:
    populacao_uf.parquet         UF × ano (2019–2024)
    populacao_municipio.parquet  município × ano (2019–2024)
    populacao_17a19_uf.parquet   UF, Censo 2022 (teste de sensibilidade)
    municipios.parquet           código IBGE, nome, UF, região
    malha_uf.geojson             polígonos das UFs (para os mapas)

Lacuna da fonte: as estimativas (SIDRA 6579) não existem para 2022 e 2023.
2022 vem do Censo (SIDRA 4709); 2023 é interpolado linearmente entre 2022 e
2024. A coluna `fonte_pop` registra a origem de cada valor.
"""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd
import requests

RAIZ = Path(__file__).resolve().parents[2]   # raiz do repositório (data/ e certs/ são compartilhados)
DIR_IBGE = RAIZ / "data" / "bronze" / "ibge"

API = "https://servicodados.ibge.gov.br/api"
ANOS_ESTIMATIVA = [2019, 2020, 2021, 2024]
TENTATIVAS = 5


def get_json(url: str):
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            r = requests.get(url, timeout=120)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as erro:
            espera = 2**tentativa
            print(f"  [erro] tentativa {tentativa}/{TENTATIVAS}: {erro} — nova em {espera}s")
            time.sleep(espera)
    raise RuntimeError(f"falha ao acessar {url}")


def sidra(tabela: int, periodos: str, variavel: int, nivel: str, classif: str = "") -> pd.DataFrame:
    """Consulta a API de agregados (v3) e devolve formato longo: codigo, ano, valor."""
    url = (
        f"{API}/v3/agregados/{tabela}/periodos/{periodos}/variaveis/{variavel}"
        f"?localidades={nivel}%5Ball%5D{classif}"
    )
    linhas = []
    for resultado in get_json(url)[0]["resultados"]:
        for serie in resultado["series"]:
            for ano, valor in serie["serie"].items():
                linhas.append(
                    {"codigo": int(serie["localidade"]["id"]), "ano": int(ano), "valor": valor}
                )
    df = pd.DataFrame(linhas)
    df["valor"] = pd.to_numeric(df["valor"], errors="coerce")
    return df


def populacao(nivel: str) -> pd.DataFrame:
    estim = sidra(6579, "|".join(map(str, ANOS_ESTIMATIVA)), 9324, nivel).assign(
        fonte_pop="estimativa"
    )
    censo = sidra(4709, "2022", 93, nivel).assign(fonte_pop="censo_2022")
    pop = pd.concat([estim, censo], ignore_index=True)

    # 2023: interpolação linear entre Censo 2022 e estimativa 2024
    larga = pop.pivot(index="codigo", columns="ano", values="valor")
    interp = ((larga[2022] + larga[2024]) / 2).round().rename("valor").reset_index()
    interp = interp.assign(ano=2023, fonte_pop="interpolado_2022_2024")
    pop = pd.concat([pop, interp], ignore_index=True)

    pop = pop.rename(columns={"valor": "populacao"}).sort_values(["codigo", "ano"])
    pop["populacao"] = pop["populacao"].astype("Int64")
    return pop[["codigo", "ano", "populacao", "fonte_pop"]]


def populacao_17a19() -> pd.DataFrame:
    # Classificação 287 (idade): 17, 18 e 19 anos; sexo e forma de declaração = total
    classif = "&classificacao=287%5B6574,6575,6576%5D%7C2%5B6794%5D%7C286%5B113635%5D"
    df = sidra(9514, "2022", 93, "N3", classif)
    return df.groupby("codigo", as_index=False)["valor"].sum().rename(
        columns={"valor": "populacao_17a19_2022"}
    )


def municipios() -> pd.DataFrame:
    dados = get_json(f"{API}/v1/localidades/municipios")
    linhas = []
    for m in dados:
        # Alguns municípios vêm sem microrregião; a UF fica no caminho da região imediata
        uf = (m.get("microrregiao") or {}).get("mesorregiao", {}).get("UF") or m[
            "regiao-imediata"
        ]["regiao-intermediaria"]["UF"]
        linhas.append(
            {
                "codigo_municipio": m["id"],
                "nome_municipio": m["nome"],
                "codigo_uf": uf["id"],
                "sigla_uf": uf["sigla"],
                "nome_uf": uf["nome"],
                "regiao": uf["regiao"]["nome"],
            }
        )
    return pd.DataFrame(linhas)


def malha_uf() -> bytes:
    url = (
        f"{API}/v3/malhas/paises/BR?formato=application/vnd.geo%2Bjson"
        f"&intrarregiao=UF&qualidade=minima"
    )
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            r = requests.get(url, timeout=120)
            r.raise_for_status()
            return r.content
        except requests.RequestException:
            time.sleep(2**tentativa)
    raise RuntimeError("falha ao baixar a malha das UFs")


def main() -> None:
    DIR_IBGE.mkdir(parents=True, exist_ok=True)
    saidas = {
        "populacao_uf.parquet": lambda: populacao("N3"),
        "populacao_municipio.parquet": lambda: populacao("N6"),
        "populacao_17a19_uf.parquet": populacao_17a19,
        "municipios.parquet": municipios,
    }
    for nome, gerar in saidas.items():
        destino = DIR_IBGE / nome
        if destino.exists():
            print(f"[skip] {nome}")
            continue
        df = gerar()
        df.to_parquet(destino, index=False)
        print(f"[ok] {nome}: {len(df):,} linhas, {df.shape[1]} colunas")

    destino = DIR_IBGE / "malha_uf.geojson"
    if not destino.exists():
        destino.write_bytes(malha_uf())
        print(f"[ok] malha_uf.geojson ({destino.stat().st_size / 1024:.0f} KB)")
    else:
        print("[skip] malha_uf.geojson")


if __name__ == "__main__":
    main()
