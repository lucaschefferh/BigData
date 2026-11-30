# Desempenho no ENEM — Projeto Final de Big Data e Data Analytics

| Parte | Conteúdo | Onde |
|---|---|---|
| **Parte 1** | Coleta, EDA, limpeza e visualizações do ENEM 2019–2024 (26 mi de inscrições, uma máquina, DuckDB) | [`parte1/`](parte1/README.md) — relatório em `parte1/reports/relatorio.pdf` |
| **Parte 2** | HDFS + Spark, data warehouse, Supabase, MongoDB Atlas, benchmarks e painel (ENEM 2015–2024) | raiz do repositório (este README) — relatório em `reports/relatorio_final.pdf` |

As pastas `data/` (Bronze, Silver e Gold locais, não versionadas) e `.venv/` são compartilhadas pelas duas partes.

## Parte 2 — Big Data: do HDFS ao painel (ENEM 2015–2024)

A Parte 2 leva a mesma base pública para um ambiente de Big Data, organiza em camadas, publica a Gold em dois bancos em nuvem e compara as tecnologias com testes controlados.

> **Pergunta central:** *para esta base e estas consultas, quando vale a pena usar processamento distribuído, e qual modelo de armazenamento, relacional ou de documentos, serve melhor ao consumo analítico?*

**Resposta, em cinco linhas** (números medidos; detalhes no relatório, `reports/relatorio_final.pdf`):
1. **54,6 milhões de inscrições** (ENEM 2015–2024), processadas em HDFS + Spark; Silver e Gold **idênticas** à Parte 1 nos anos em comum (612 métricas, 0 divergências).
2. **Em uma única máquina, o DuckDB venceu o Spark** (8,3 × 55,9 s num pipeline de 50 mi de linhas × 75 colunas); o **pandas falha por memória** a partir de 3,4 mi de linhas. O *speedup* do Spark para em 2,4× (4 executores).
3. **Parquet** é 14× menor e 7× mais rápido que CSV; as tabelas **agregadas** são 6,5× mais rápidas que a Silver.
4. **PostgreSQL (Supabase) ≥ MongoDB (Atlas)** para consumo analítico: empate nas agregadas (a rede domina), 1,6× mais rápido nas seletivas e **4,8× a 6,4× nas varreduras**; ocupa 2× menos espaço e carrega 22× mais rápido.
5. Recomendação: Parquet + DuckDB para processar em uma máquina; Spark quando os dados passarem dela; Supabase para servir o painel.

### Arquitetura

```
Fonte (INEP, IBGE) ──► script de coleta ──► HDFS /datalake/bronze ──► Spark: limpeza ──► /datalake/silver ──► Spark: modelagem ──► /datalake/gold
                                               (Parquet, texto, +ano)   (PySpark)        (Parquet, ano×UF)                        (esquema estrela, catálogo Hive)
                                                                                                                                         │
                                         recorte estratificado (1,5% da fato) + dimensões completas + 4 agregadas exatas ◄───────────────┘
                                                              │                                  │
                                                  Supabase (PostgreSQL, schema dw)     MongoDB Atlas (banco dw_enem)
                                                              └──────────────┬───────────────────┘
                                                                    Painel Streamlit (seletor de fonte)
```

Cluster (Docker Compose, **uma máquina**): HDFS (1 NameNode + 2 DataNodes, replicação 2), Spark *standalone* (1 master + 2 workers de 3 núcleos e 2,5 GB) e History Server. Sem YARN, por limite de memória.

### Estrutura

| Pasta / arquivo | Conteúdo |
|---|---|
| `docker-compose.yml`, `hdfs/` | cluster e configuração do Hadoop; `hdfs/fsck_bronze.txt` |
| `spark/` | jobs PySpark numerados (ingestão, Silver, Gold, recorte, benchmarks); `submit.sh` envia ao cluster |
| `warehouse/` | `consultas.sql` (10 consultas), `dicionario_gold.md` (modelo e dicionário), `gold.dbml` (diagrama para dbdiagram.io) |
| `supabase/` | `schema.sql`, `indices.sql`, `views.sql`, `carga.py`, `consultas.sql`, `rodar_consultas.py` |
| `mongodb/` | `carga.py` (modelo de documentos), `pipelines.py` (as 10 consultas como *pipelines*) |
| `app/` | painel Streamlit (`streamlit_app.py`) e seu `requirements.txt`; ver `app/LEIAME.md` |
| `benchmarks/` | scripts, `resultados.csv` (uma linha por execução), tamanhos e gráficos |
| `notebooks/` | `00_parte1_revisada` … `06_visualizacoes` (executados; só agregados) |
| `apresentacao/` | slides de 15 min (`ENEM_Big_Data_Partes_1_e_2.pptx`) e o gerador (`gerar_slides.js`; dados em `gerar_dados_slides.py`) |
| `reports/` | `relatorio_final.md/.pdf` (Partes 1 e 2), figuras `p2_*`, planos de execução, validações |
| `src/` | scripts auxiliares da Parte 2: `coleta_ibge_p2.py`, `validar_silver.py`, `relatorio_pdf_final.py` |
| `parte1/` | Parte 1 completa: `src/`, `notebooks/`, `reports/` e seu README |
| `.env.example` | modelo das credenciais (o `.env` real **não** vai para o Git) |

### Como reproduzir (do download à Gold, à nuvem e ao painel)

**Requisitos:** Docker com Compose, Python ≥ 3.11, ~30 GB livres em disco (≈ 6 GB ao final), ~8 GB de RAM livres, contas gratuitas no **Supabase** e no **MongoDB Atlas** (e, para publicar, no **Streamlit Community Cloud**).

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements_parte2.txt
cp .env.example .env            # preencha as credenciais (ver abaixo); NUNCA versione o .env
docker compose up -d            # sobe HDFS + Spark (≈ 1 min); UIs: HDFS :9870, Spark :8080, History :18080
```

**1. Coleta** (a Parte 1 baixa 2019–2024; os anos novos entram para passar de 50 milhões de linhas)
```bash
python parte1/src/coleta.py                              # 2019–2024 (~15–30 min)
python parte1/src/coleta.py --anos 2015 2016 2017 2018   # ≈ 3,5 GB
python parte1/src/dicionario.py                          # domínios dos códigos (usado pela Silver)
python parte1/src/coleta_ibge.py                         # IBGE 2019–2024 (Parte 1)
rm data/bronze/ibge/populacao_uf.parquet data/bronze/ibge/populacao_municipio.parquet && python src/coleta_ibge_p2.py   # IBGE 2015–2024
```

**2. HDFS e camadas** (tempos medidos nesta máquina)
```bash
spark/submit.sh 01_ingestao.py          # Bronze no HDFS (≈ 3,5 min)
spark/submit.sh 02_silver.py            # Silver em Parquet por ano × UF (≈ 8 min)
spark/submit.sh 02b_integracao_ibge.py  # join com o IBGE, Spark SQL, DataFrame API e janelas
spark/submit.sh 03_validar_silver.py && python src/validar_silver.py   # Silver × Parte 1: 612 métricas, 0 divergências
spark/submit.sh 04_gold.py              # esquema estrela (≈ 2 min)
spark/submit.sh 05_agregadas.py         # fatos de população, FKs órfãs e 4 agregadas
spark/submit.sh 06_consultas_gold.py    # as 10 consultas (resultados em reports/consultas_gold/)
```

**3. Nuvem** — preencha no `.env` as credenciais do Supabase e do Atlas (usuário de **escrita** para a carga; o usuário `painel_leitura` do Supabase é criado pela própria carga)
```bash
spark/submit.sh 07_recorte.py           # amostra estratificada de 1,5% (821.792 linhas) + dimensões; exporta Parquet
python supabase/carga.py                # schema, dimensões, fato (COPY), índices, visões, usuário somente leitura (≈ 40 s)
python mongodb/carga.py                 # modelo de documentos (≈ 14 min; aborta se a cota do M0 se aproximar do limite)
python supabase/rodar_consultas.py      # 10/10 consultas idênticas ao Spark SQL sobre o mesmo recorte
python mongodb/pipelines.py             # 10/10 pipelines idênticos
```
No Atlas crie também o usuário somente leitura (`painel`, papel *Only read any database*), preencha `MONGO_USER_LEITURA/PASSWORD_LEITURA` no `.env` e libere o IP em *Network Access*.

**4. Benchmarks** (≈ 1 h; protocolo: 5 repetições, 1ª fria descartada, mediana ± desvio)
```bash
spark/submit.sh 08_bench_dados.py && spark/submit.sh 08b_bench_bronze.py     # conjuntos de teste
python benchmarks/rodar_host.py E1 E5                                        # pandas e DuckDB
for e in E1 E5 E3 E4; do spark/submit.sh 09_bench.py $e; done                # Spark
for n in 6 4 3 2 1; do spark/submit.sh 09_bench.py E2 $n; done               # speedup por executores
python benchmarks/rodar_nuvem.py && spark/submit.sh 10_bench_consultas.py    # E9–E12: Supabase × Atlas × Spark SQL
python benchmarks/graficos.py                                                # reports/figuras/p2_perf_*.png
```

**5. Painel**
```bash
python app/gerar_secrets.py             # cria app/.streamlit/secrets.toml (só usuários de leitura; ignorado pelo Git)
streamlit run app/streamlit_app.py
python app/testar_fontes.py             # Supabase × Atlas devolvem os mesmos números (11 combinações de filtros)
```
Publicação no Streamlit Community Cloud: ver `app/LEIAME.md`.

**6. Notebooks e relatório**
```bash
cd notebooks && jupyter nbconvert --to notebook --execute --inplace 0*.ipynb   # confere os resultados (~1 min)
REEXECUTAR=1 jupyter nbconvert --to notebook --execute --inplace 0*.ipynb             # refaz as etapas pesadas
python src/relatorio_pdf_final.py       # reports/relatorio_final.md → .pdf (limite de 20 páginas)
```

### Credenciais e privacidade

- Credenciais ficam em `.env` e `app/.streamlit/secrets.toml`, **ambos no `.gitignore`**; os scripts as leem sem imprimi-las. O painel usa **usuários somente leitura**.
- Os microdados são anonimizados pelo INEP; mesmo assim, notebooks, logs, relatórios e o painel exibem **apenas agregados**. Nenhum registro individual é versionado.

### Armadilhas conhecidas (todas ocorreram neste projeto)

| Sintoma | Causa e solução |
|---|---|
| `Permission denied` ao gravar de fora do contêiner | Os contêineres gravam como *root*. As pastas `reports/`, `benchmarks/` e `spark-events/` precisam de `chmod 777`; os jobs aplicam `chmod 666` às saídas |
| HDFS com 100% de blocos sub-replicados | O cliente Spark não lê o `hdfs-site.xml`: `spark.hadoop.dfs.replication=2` está em `spark/comum.py` |
| Atlas: *"you are over your space quota"* | A cota do M0 conta o `dataSize` **sem compressão** de **todos** os bancos (inclusive `sample_mflix`, 142 MB). Por isso os documentos usam chaves curtas |
| Atlas: *SSL handshake failed* | Seu IP mudou: libere-o em *Network Access* |
| Supabase pausa | Planos gratuitos pausam após 7 dias sem uso: acesse o painel na véspera da apresentação |
| Mapa do painel vira um retângulo | Os polígonos precisam estar no sentido horário (D3/Plotly): `app/dados/malha_uf.geojson` já está corrigido; reinicie o Streamlit depois de trocar o arquivo (cache) |
| Comando de shell falha com `not found` | O caminho do projeto tem espaços: sempre entre aspas (`utils.PY` nos notebooks) |

### Limitações

- **Um único computador:** o "cluster" são contêineres numa máquina de 12 *threads*; o ganho de escalabilidade horizontal de um cluster real **não é medido** (o *speedup* reflete só paralelismo de CPU).
- **Recorte de 1,5%** na camada de serviço: consultas sobre a fato são estimativas; as agregadas são exatas (Gold completa).
- Planos gratuitos (500 MB / 512 MB, CPU compartilhada); um cliente, uma região, uma janela de horário.
- Herdadas da Parte 1: 2024 sem vínculo entre perfil e nota; efeito de seleção entre edições; escola informada para 16–36% dos inscritos.

### Fontes e licença

INEP (microdados do ENEM, CC BY-ND 3.0), IBGE (SIDRA, localidades e malhas). Os dados não são redistribuídos; os scripts os recriam.
