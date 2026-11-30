"""Gera o dicionário de dados em português a partir dos dicionários do INEP.

Uso:
    python parte1/src/dicionario.py

Lê os .xlsx extraídos pela coleta (um por ano), normaliza o formato
"variável + linhas de categoria" e produz:
    reports/dicionario_dados.md           dicionário legível (variáveis usadas)
    reports/dicionario_dados.csv          todas as variáveis, com anos em que aparecem
    data/bronze/enem/dominios.parquet     variável × ano × código → rótulo (para decodificar)
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]   # raiz do repositório (data/ e certs/ são compartilhados)
DIR_DICIONARIO = RAIZ / "data" / "bronze" / "enem" / "dicionario"
DIR_REPORTS = RAIZ / "parte1" / "reports"

# Variáveis que o projeto usa (o restante fica no CSV completo)
USADAS = [
    "NU_ANO", "TP_FAIXA_ETARIA", "TP_SEXO", "TP_COR_RACA", "TP_ST_CONCLUSAO",
    "TP_ESCOLA", "IN_TREINEIRO", "TP_DEPENDENCIA_ADM_ESC", "TP_LOCALIZACAO_ESC",
    "CO_MUNICIPIO_PROVA", "CO_UF_PROVA", "SG_UF_PROVA",
    "TP_PRESENCA_CN", "TP_PRESENCA_CH", "TP_PRESENCA_LC", "TP_PRESENCA_MT",
    "NU_NOTA_CN", "NU_NOTA_CH", "NU_NOTA_LC", "NU_NOTA_MT",
    "TP_STATUS_REDACAO", "NU_NOTA_COMP1", "NU_NOTA_COMP2", "NU_NOTA_COMP3",
    "NU_NOTA_COMP4", "NU_NOTA_COMP5", "NU_NOTA_REDACAO", "TP_LINGUA",
    "Q001", "Q002", "Q006", "Q007", "Q020", "Q021", "Q023", "Q024", "Q025",
]

# Em 2024 o questionário foi renumerado. Mapa do conceito para a variável de cada layout
# (verificado comparando as descrições dos dicionários de 2019–2023 com o de 2024).
HARMONIZACAO = [
    ("Renda mensal familiar (faixas em salários mínimos, letras A–Q)", "Q006", "Q007"),
    ("Computador em casa (A = não; B–E = um a quatro ou mais)", "Q024", "Q021"),
    ("Acesso à internet em casa (A = não; B = sim; 2024: wi-fi)", "Q025", "Q020"),
    ("Escolaridade do pai", "Q001", "Q001"),
    ("Escolaridade da mãe", "Q002", "Q002"),
    ("Tipo de escola no ensino médio", "TP_ESCOLA", "Q023 (participantes)"),
]


def limpar(texto) -> str:
    if pd.isna(texto):
        return ""
    # Remove números de nota de rodapé grudados ao fim da descrição ("inscrição1")
    return re.sub(r"(?<=[a-zà-ú\)])\d+$", "", str(texto).strip())


def ler_aba(arquivo: Path, aba: str, ano: int) -> tuple[list[dict], list[dict]]:
    bruto = pd.read_excel(arquivo, sheet_name=aba, header=None, skiprows=4)
    variaveis, dominios = [], []
    atual = None
    for _, linha in bruto.iterrows():
        nome, desc, cat, cat_desc, tamanho, tipo = (linha.tolist() + [None] * 6)[:6]
        if pd.notna(nome) and re.fullmatch(r"[A-Z][A-Z0-9_]+", str(nome).strip()):
            atual = str(nome).strip()
            variaveis.append(
                {
                    "variavel": atual,
                    "ano": ano,
                    "tabela_inep": aba.rsplit("_", 1)[0].lower(),
                    "descricao": limpar(desc),
                    "tamanho": tamanho,
                    "tipo": limpar(tipo),
                }
            )
        elif pd.notna(nome):
            atual = None  # cabeçalho de seção ou nota de rodapé
            continue
        if atual and pd.notna(cat) and pd.notna(cat_desc):
            dominios.append(
                {"variavel": atual, "ano": ano,
                 "codigo": re.sub(r"\.0$", "", str(cat).strip()),  # 2024 grava "1.0"
                 "rotulo": str(cat_desc).strip()}
            )
    return variaveis, dominios


def main() -> None:
    variaveis, dominios = [], []
    for pasta in sorted(DIR_DICIONARIO.iterdir()):
        ano = int(pasta.name)
        arquivo = next(pasta.glob("*.xlsx"))
        for aba in pd.ExcelFile(arquivo).sheet_names:
            if aba.startswith("ITENS_PROVA"):
                continue
            v, d = ler_aba(arquivo, aba, ano)
            variaveis += v
            dominios += d

    var = pd.DataFrame(variaveis)
    dom = pd.DataFrame(dominios).drop_duplicates()
    dom.to_parquet(RAIZ / "data" / "bronze" / "enem" / "dominios.parquet", index=False)

    # Uma linha por variável, com a descrição mais recente e os anos de presença
    anos = var.groupby("variavel")["ano"].apply(lambda s: ",".join(map(str, sorted(set(s)))))
    ultima = var.sort_values("ano").groupby("variavel").last()
    completo = ultima[["descricao", "tipo", "tamanho"]].join(anos.rename("anos")).reset_index()
    completo["usada"] = completo["variavel"].isin(USADAS)
    completo.to_csv(DIR_REPORTS / "dicionario_dados.csv", index=False)

    # Domínio resumido (ano mais recente da variável) para o Markdown
    dom_rec = dom.merge(ultima["ano"].rename("ano_ref").reset_index(), on="variavel")
    dom_rec = dom_rec[dom_rec["ano"] == dom_rec["ano_ref"]]
    resumo = dom_rec.groupby("variavel").apply(
        lambda g: "; ".join(f"{c} = {r}" for c, r in zip(g["codigo"], g["rotulo"])),
        include_groups=False,
    )

    linhas = [
        "# Dicionário de dados — variáveis usadas",
        "",
        "Gerado por `parte1/src/dicionario.py` a partir dos dicionários oficiais do INEP (2019–2024).",
        "A lista completa, com os anos em que cada variável aparece, está em `dicionario_dados.csv`.",
        "",
        "| Variável | Descrição | Tipo | Anos | Domínio |",
        "|---|---|---|---|---|",
    ]
    for _, r in completo[completo["usada"]].iterrows():
        dominio = resumo.get(r["variavel"], "")
        if r["variavel"].startswith("NU_NOTA"):
            dominio = "0 a 200" if "COMP" in r["variavel"] else "0 a 1000"
        dominio = dominio if len(dominio) < 300 else dominio[:297] + "…"
        linhas.append(
            f"| `{r['variavel']}` | {r['descricao']} | {r['tipo']} | {r['anos']} | {dominio} |"
        )
    linhas += [
        "",
        "## Harmonização do questionário (2024)",
        "",
        "Em 2024 o INEP renumerou o questionário socioeconômico: a mesma pergunta mudou de",
        "código. Além disso, perfil/questionário (`PARTICIPANTES`) e notas (`RESULTADOS`) vêm",
        "em arquivos sem chave em comum, então em 2024 o questionário não pode ser cruzado",
        "com as notas por candidato.",
        "",
        "| Conceito | 2019–2023 | 2024 |",
        "|---|---|---|",
    ] + [f"| {c} | `{a}` | `{b}` |" for c, a, b in HARMONIZACAO]
    faltando = sorted(set(USADAS) - set(completo["variavel"]))
    if faltando:
        linhas += ["", f"Variáveis previstas e ausentes nos dicionários: {', '.join(faltando)}"]
    (DIR_REPORTS / "dicionario_dados.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")

    print(f"variáveis: {len(completo)} (usadas: {completo['usada'].sum()}); "
          f"categorias de domínio: {len(dom):,}")
    mudancas = var.groupby("variavel")["ano"].nunique()
    print("variáveis que não aparecem em todos os 6 anos:",
          ", ".join(sorted(mudancas[mudancas < 6].index)))


if __name__ == "__main__":
    main()
