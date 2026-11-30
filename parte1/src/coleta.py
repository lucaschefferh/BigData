"""Coleta dos microdados do ENEM (INEP) e conversão para Parquet.

Uso:
    python parte1/src/coleta.py                 # 2019–2024
    python parte1/src/coleta.py --anos 2019     # só um ano (teste)

Etapas por ano: download do zip (com retry e skip se já existir) → extração do
CSV principal e do dicionário → conversão para Parquet (DuckDB, em streaming) →
comparação CSV × Parquet → registro em reports/metadados_coleta.csv.

O script imprime apenas metadados (tamanhos, contagens, tempos), nunca registros.
"""

from __future__ import annotations

import argparse
import csv
import re
import time
import zipfile
from datetime import datetime
from pathlib import Path

import duckdb
import requests

RAIZ = Path(__file__).resolve().parents[2]   # raiz do repositório (data/ e certs/ são compartilhados)
DIR_ZIP = RAIZ / "data" / "bronze" / "enem" / "zip"
DIR_CSV = RAIZ / "data" / "bronze" / "enem" / "csv"
DIR_PARQUET = RAIZ / "data" / "bronze" / "enem" / "parquet"
DIR_DICIONARIO = RAIZ / "data" / "bronze" / "enem" / "dicionario"
ARQ_METADADOS = RAIZ / "parte1" / "reports" / "metadados_coleta.csv"

URL_BASE = "https://download.inep.gov.br/microdados/microdados_enem_{ano}.zip"
ANOS_PADRAO = list(range(2019, 2025))

TENTATIVAS = 5
CHUNK = 1024 * 1024  # 1 MiB

# O servidor do INEP não envia o certificado intermediário da cadeia TLS, o que
# faz a verificação falhar ("unable to get local issuer certificate"). Em vez de
# desligar a verificação, juntamos o intermediário oficial (URL do campo AIA do
# certificado) às CAs do certifi.
URL_INTERMEDIARIO = "http://secure.globalsign.com/cacert/rnpicpedugr46ovtlsca2025.crt"
ARQ_BUNDLE = RAIZ / "certs" / "ca_bundle_inep.pem"


def mb(nbytes: int) -> float:
    return round(nbytes / 1024**2, 1)


def preparar_certificados() -> Path:
    if ARQ_BUNDLE.exists():
        return ARQ_BUNDLE
    import base64
    import textwrap

    import certifi

    der = requests.get(URL_INTERMEDIARIO, timeout=30).content
    pem = "-----BEGIN CERTIFICATE-----\n" + "\n".join(
        textwrap.wrap(base64.b64encode(der).decode(), 64)
    ) + "\n-----END CERTIFICATE-----\n"
    ARQ_BUNDLE.parent.mkdir(parents=True, exist_ok=True)
    ARQ_BUNDLE.write_text(Path(certifi.where()).read_text() + pem)
    return ARQ_BUNDLE


# --------------------------------------------------------------------------- #
# Download
# --------------------------------------------------------------------------- #
def tamanho_remoto(url: str) -> int | None:
    try:
        r = requests.head(url, allow_redirects=True, timeout=30, verify=preparar_certificados())
        r.raise_for_status()
        return int(r.headers.get("Content-Length", 0)) or None
    except requests.RequestException:
        return None


def baixar(url: str, destino: Path) -> Path:
    """Baixa com retry/backoff exponencial. Pula se o arquivo já está completo."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    esperado = tamanho_remoto(url)

    if destino.exists() and (esperado is None or destino.stat().st_size == esperado):
        print(f"  [skip] {destino.name} já baixado ({mb(destino.stat().st_size)} MB)")
        return destino

    parcial = destino.with_suffix(destino.suffix + ".part")
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            # Retoma de onde parou, se o servidor aceitar Range
            inicio = parcial.stat().st_size if parcial.exists() else 0
            headers = {"Range": f"bytes={inicio}-"} if inicio else {}
            with requests.get(
                url, headers=headers, stream=True, timeout=60,
                verify=preparar_certificados(),
            ) as r:
                r.raise_for_status()
                modo = "ab" if inicio and r.status_code == 206 else "wb"
                with open(parcial, modo) as f:
                    for bloco in r.iter_content(CHUNK):
                        f.write(bloco)

            if esperado and parcial.stat().st_size != esperado:
                raise IOError(
                    f"tamanho divergente: {parcial.stat().st_size} != {esperado}"
                )
            parcial.rename(destino)
            print(f"  [ok] {destino.name} ({mb(destino.stat().st_size)} MB)")
            return destino
        except (requests.RequestException, IOError) as erro:
            espera = 2**tentativa
            print(f"  [erro] tentativa {tentativa}/{TENTATIVAS}: {erro} — nova em {espera}s")
            time.sleep(espera)

    raise RuntimeError(f"falha ao baixar {url} após {TENTATIVAS} tentativas")


# --------------------------------------------------------------------------- #
# Extração
# --------------------------------------------------------------------------- #
def tabelas_do_zip(nomes: list[str], ano: int) -> dict[str, str]:
    """Identifica os CSVs de dados do zip.

    Até 2023 o INEP publica um único MICRODADOS_ENEM_<ano>.csv. A partir de 2024
    os dados vêm em dois arquivos sem chave em comum (PARTICIPANTES traz
    NU_INSCRICAO; RESULTADOS traz NU_SEQUENCIAL), então cada um vira uma tabela.
    """
    padroes = {
        "dados": rf"MICRODADOS_ENEM_{ano}\.csv$",
        "participantes": rf"PARTICIPANTES_{ano}\.csv$",
        "resultados": rf"RESULTADOS_{ano}\.csv$",
    }
    achados = {}
    for tabela, padrao in padroes.items():
        for nome in nomes:
            if re.search(padrao, nome, re.IGNORECASE):
                achados[tabela] = nome
    if not achados:
        raise FileNotFoundError(f"nenhum CSV de dados reconhecido no zip de {ano}")
    return achados


def extrair(zip_path: Path, ano: int) -> tuple[dict[str, Path], int]:
    """Extrai os CSVs de dados e os dicionários.

    Retorna {tabela: caminho do CSV} e o número de arquivos dentro do zip.
    """
    destino_dic = DIR_DICIONARIO / str(ano)
    csvs = {}

    with zipfile.ZipFile(zip_path) as z:
        nomes = z.namelist()
        for tabela, nome in tabelas_do_zip(nomes, ano).items():
            destino_csv = DIR_CSV / Path(nome).name
            csvs[tabela] = destino_csv
            if destino_csv.exists():
                print(f"  [skip] {destino_csv.name} já extraído")
                continue
            destino_csv.parent.mkdir(parents=True, exist_ok=True)
            with z.open(nome) as src, open(destino_csv, "wb") as dst:
                while bloco := src.read(CHUNK):
                    dst.write(bloco)
            print(f"  [ok] extraído {destino_csv.name} ({mb(destino_csv.stat().st_size)} MB)")

        # Dicionário de dados (xlsx/ods dentro da pasta DICION*)
        for nome in nomes:
            if re.search(r"dicion", nome, re.IGNORECASE) and nome.lower().endswith(
                (".xlsx", ".xls", ".ods")
            ):
                alvo = destino_dic / Path(nome).name
                if not alvo.exists():
                    alvo.parent.mkdir(parents=True, exist_ok=True)
                    alvo.write_bytes(z.read(nome))

    return csvs, len(nomes)


# --------------------------------------------------------------------------- #
# Conversão e comparação
# --------------------------------------------------------------------------- #
def ler_csv_sql(csv_path: Path) -> str:
    # Bronze guarda tudo como texto: a tipagem é decisão da limpeza (silver),
    # e evita que a inferência do DuckDB falhe em colunas com códigos mistos.
    return (
        f"read_csv('{csv_path}', delim=';', header=true, encoding='latin-1', "
        f"all_varchar=true, quote='\"')"
    )


def converter(csv_path: Path, destino: Path, con: duckdb.DuckDBPyConnection) -> Path:
    if destino.exists():
        print(f"  [skip] {destino.relative_to(RAIZ)} já existe")
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    con.execute(
        f"COPY (SELECT * FROM {ler_csv_sql(csv_path)}) "
        f"TO '{destino}' (FORMAT parquet, COMPRESSION zstd)"
    )
    print(f"  [ok] Parquet {mb(destino.stat().st_size)} MB")
    return destino


def cronometrar(con: duckdb.DuckDBPyConnection, origem: str, coluna: str) -> float:
    # Consulta que força a leitura de uma coluna inteira (COUNT(*) puro em
    # Parquet usaria só os metadados e tornaria a comparação injusta).
    inicio = time.perf_counter()
    con.execute(f'SELECT COUNT(DISTINCT "{coluna}") FROM {origem}').fetchone()
    return round(time.perf_counter() - inicio, 2)


def perfil(csv_path: Path, parquet_path: Path, con) -> dict:
    origem_pq = f"read_parquet('{parquet_path}', hive_partitioning=false)"
    colunas = [c[0] for c in con.execute(f"DESCRIBE SELECT * FROM {origem_pq}").fetchall()]
    linhas = con.execute(f"SELECT COUNT(*) FROM {origem_pq}").fetchone()[0]
    coluna_teste = colunas[-1]
    return {
        "linhas": linhas,
        "colunas": len(colunas),
        "tempo_leitura_csv_s": cronometrar(con, ler_csv_sql(csv_path), coluna_teste),
        "tempo_leitura_parquet_s": cronometrar(con, origem_pq, coluna_teste),
    }


# --------------------------------------------------------------------------- #
# Metadados
# --------------------------------------------------------------------------- #
CAMPOS = [
    "ano", "tabela", "url", "data_download", "arquivos_no_zip", "tamanho_zip_mb",
    "tamanho_csv_mb", "tamanho_parquet_mb", "reducao_parquet_pct", "linhas",
    "colunas", "tempo_leitura_csv_s", "tempo_leitura_parquet_s",
]


def chave(r: dict) -> tuple[str, str]:
    return str(r["ano"]), r.get("tabela") or "dados"


def carregar_metadados() -> dict[tuple[str, str], dict]:
    if not ARQ_METADADOS.exists():
        return {}
    with open(ARQ_METADADOS, newline="", encoding="utf-8") as f:
        return {chave(r): {**r, "tabela": chave(r)[1]} for r in csv.DictReader(f)}


def salvar_metadados(registros: list[dict]) -> None:
    ARQ_METADADOS.parent.mkdir(parents=True, exist_ok=True)
    existentes = carregar_metadados()
    for r in registros:
        existentes[chave(r)] = r
    with open(ARQ_METADADOS, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        for k in sorted(existentes):
            w.writerow(existentes[k])


# --------------------------------------------------------------------------- #
def ano_concluido(ano: int, metadados: dict) -> bool:
    """Ano já processado: há registro nos metadados e o Parquet correspondente."""
    tabelas = [t for (a, t) in metadados if a == str(ano)]
    return bool(tabelas) and all(
        (DIR_PARQUET / f"ano={ano}" / f"{t}.parquet").exists() for t in tabelas
    )


def processar_ano(ano: int, con, manter_csv: bool) -> list[dict]:
    print(f"\n=== ENEM {ano} ===")
    url = URL_BASE.format(ano=ano)
    zip_path = baixar(url, DIR_ZIP / f"microdados_enem_{ano}.zip")
    csvs, n_arquivos = extrair(zip_path, ano)

    registros = []
    for tabela, csv_path in csvs.items():
        parquet_path = converter(
            csv_path, DIR_PARQUET / f"ano={ano}" / f"{tabela}.parquet", con
        )
        p = perfil(csv_path, parquet_path, con)
        t_csv, t_pq = csv_path.stat().st_size, parquet_path.stat().st_size
        registro = {
            "ano": ano,
            "tabela": tabela,
            "url": url,
            "data_download": datetime.fromtimestamp(zip_path.stat().st_mtime).isoformat(timespec="seconds"),
            "arquivos_no_zip": n_arquivos,
            "tamanho_zip_mb": mb(zip_path.stat().st_size),
            "tamanho_csv_mb": mb(t_csv),
            "tamanho_parquet_mb": mb(t_pq),
            "reducao_parquet_pct": round(100 * (1 - t_pq / t_csv), 1),
            **p,
        }
        print(
            f"  [{tabela}] linhas={p['linhas']:,} colunas={p['colunas']} | "
            f"CSV {registro['tamanho_csv_mb']} MB → Parquet {registro['tamanho_parquet_mb']} MB "
            f"(-{registro['reducao_parquet_pct']}%) | leitura {p['tempo_leitura_csv_s']}s → "
            f"{p['tempo_leitura_parquet_s']}s"
        )
        if not manter_csv:
            csv_path.unlink()  # o zip continua no bronze; o CSV é recriável
        registros.append(registro)
    return registros


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--anos", type=int, nargs="+", default=ANOS_PADRAO)
    parser.add_argument(
        "--manter-csv", action="store_true",
        help="não apaga o CSV extraído após a conversão (ocupa vários GB por ano)",
    )
    parser.add_argument(
        "--forcar", action="store_true",
        help="reprocessa anos já concluídos (o download continua sendo reaproveitado)",
    )
    args = parser.parse_args()

    con = duckdb.connect()
    con.execute("SET memory_limit='6GB'")  # margem para os ~8 GB livres da máquina
    con.execute("SET preserve_insertion_order=false")  # reduz memória no COPY

    for ano in args.anos:
        if not args.forcar and ano_concluido(ano, carregar_metadados()):
            print(f"\n=== ENEM {ano} === [skip] já concluído")
            continue
        try:
            salvar_metadados(processar_ano(ano, con, args.manter_csv))
        except Exception as erro:  # um ano com falha não derruba os demais
            print(f"  [falha] {ano}: {erro}")

    metadados = carregar_metadados().values()
    anos = sorted({r["ano"] for r in metadados})
    linhas = sum(int(r["linhas"]) for r in metadados if r["tabela"] in ("dados", "resultados"))
    print(
        f"\nTotal: {len(anos)} ano(s) ({', '.join(anos)}), {linhas:,} linhas de resultados. "
        f"Metadados em {ARQ_METADADOS.relative_to(RAIZ)}"
    )


if __name__ == "__main__":
    main()
