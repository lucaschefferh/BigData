# Ficha da proposta — Semana 1

| Item | Definição |
|---|---|
| **Tema** | Desempenho no ENEM |
| **Fonte principal** | INEP — Microdados do ENEM (https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/enem), licença CC BY-ND 3.0 |
| **Segunda fonte** | IBGE — população por UF/município (SIDRA 6579, 4709, 9514), tabela de municípios e malha das UFs |
| **Recorte temporal** | 2019 a 2024 (6 edições; ENEM 2020 aplicado em jan/2021) |
| **Recorte geográfico** | Brasil, 27 UFs (UF e município de aplicação da prova) |
| **Estimativa de volume** | ~26 milhões de inscrições; ~11 GB em CSV, ~2 GB em Parquet |
| **Linguagem / ferramentas** | Python, DuckDB, pandas, matplotlib, geopandas |
| **Repositório** | GitHub |

## Perguntas de pesquisa

1. Como evoluiu a nota média (por área e redação) entre 2019 e 2024, e a pandemia deixou efeito que varia por região?
2. Quanto a renda familiar e o tipo de escola se associam à diferença de nota?
3. Qual a taxa de inscritos por 100 mil habitantes por UF e como evoluiu?
4. Qual o tamanho do absenteísmo e como varia por ano, UF e perfil?
5. Em quais UFs a distância de nota entre escola pública e privada é maior?
