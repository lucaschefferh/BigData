# Desempenho no ENEM (2019–2024)

Projeto Final, Etapa 1 — Big Data e Data Analytics. Coleta, análise exploratória, limpeza e visualização dos microdados do ENEM
(≈ 26 milhões de inscrições), integrados à população e às malhas do IBGE.

- `PRD.md` — requisitos e critérios de sucesso
- `PLANO_METODOLOGICO.md` — método e cronograma
- `reports/relatorio.md` / `reports/relatorio.pdf` — relatório final (7 páginas)

## Estrutura

```
data/bronze/   # dados brutos: zips do INEP, Parquet bruto, IBGE — não versionado
data/silver/   # base tratada, Parquet particionado por ano — não versionado
data/gold/     # agregados UF × ano para os gráficos — não versionado
notebooks/     # 01_eda, 02_limpeza, 03_visualizacoes (executados, só agregados)
src/           # scripts do pipeline
reports/       # relatório, log de limpeza, dicionário, metadados, figuras
```

## Como reproduzir

Requisitos: Python ≥ 3.11, ~25 GB livres em disco durante a coleta (~6 GB ao final), ~8 GB de RAM.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python src/coleta.py          # ENEM 2019–2024: download, Parquet, metadados  (~15–30 min)
python src/coleta_ibge.py     # IBGE: população UF/município, municípios, malha (~1 min)
python src/dicionario.py      # dicionário de dados em português + mapa de harmonização
python src/limpeza.py         # bronze → silver → gold + log de limpeza          (~1 min)

jupyter nbconvert --to notebook --execute --inplace notebooks/01_eda.ipynb
jupyter nbconvert --to notebook --execute --inplace notebooks/02_limpeza.ipynb
jupyter nbconvert --to notebook --execute --inplace notebooks/03_visualizacoes.ipynb
python src/relatorio_pdf.py   # reports/relatorio.md → reports/relatorio.pdf (confere o limite de 10 páginas)
```

Todos os scripts são idempotentes: pulam o que já foi feito (`src/coleta.py --forcar` reprocessa).

| Script | Entrada | Saída |
|---|---|---|
| `src/coleta.py` | site do INEP | `data/bronze/enem/{zip,parquet,dicionario}`, `reports/metadados_coleta.csv` |
| `src/coleta_ibge.py` | API do IBGE (SIDRA 6579, 4709, 9514; localidades; malhas) | `data/bronze/ibge/` |
| `src/dicionario.py` | dicionários do INEP | `reports/dicionario_dados.{md,csv}`, `data/bronze/enem/dominios.parquet` |
| `src/limpeza.py` | bronze | `data/silver/`, `data/gold/`, `reports/log_limpeza.{md,csv}`, `reports/integracao.csv` |
| `src/enem.py` | — | utilitários comuns (visões DuckDB, estilo dos gráficos) |

## Dificuldades impostas pelas fontes

- **Certificado TLS incompleto no servidor do INEP** (falta o intermediário). `coleta.py` baixa o intermediário oficial (URL do campo
  AIA do certificado) e monta um bundle de CAs em `certs/` — sem desligar a verificação.
- **Layout de 2024 mudou**: os dados vêm em `PARTICIPANTES` e `RESULTADOS`, sem chave em comum; o questionário foi renumerado
  (renda passou de `Q006` para `Q007` etc.). Ver `reports/dicionario_dados.md`.
- **IBGE sem estimativa de população para 2022 e 2023**: 2022 usa o Censo; 2023 é interpolado.

## Privacidade

Os microdados são anonimizados pelo INEP. Mesmo assim, notebooks, logs e relatórios exibem apenas agregados; nenhum registro
individual é versionado ou impresso.

## Fontes e licença

- **ENEM:** INEP, microdados — https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/enem (CC BY-ND 3.0).
- **População, municípios e malhas:** IBGE — https://servicodados.ibge.gov.br

Os dados não são redistribuídos neste repositório; os scripts os recriam.
