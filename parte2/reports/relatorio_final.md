# Distribuído ou não? Processamento e armazenamento para os microdados do ENEM (2015–2024)

**Projeto Final — Big Data e Data Analytics · Partes 1 e 2**  
Repositório: <https://github.com/lucaschefferh/BigData> · Painel: **[a publicar — seção 7]**  
Notebooks: `parte1/notebooks/01_eda`, `02_limpeza`, `03_visualizacoes` (Parte 1) e `parte2/notebooks/00`–`06` (Parte 2) · Reprodução: `README.md`

> **Estado do documento:** seções 2–9 estão escritas com resultados medidos. A seção 7 está escrita, mas o **link público do painel** está **[PENDENTE]** (publicação no Streamlit Community Cloud).

---

## 1. Resumo

**Problema.** O ENEM publica milhões de inscrições por ano. Para essa base e as consultas analíticas deste projeto, quando vale a pena usar
processamento distribuído, e qual modelo de armazenamento, relacional ou de documentos, serve melhor ao consumo analítico?

**Base.** 54.629.733 inscrições (10 edições, 2015–2024) do INEP, integradas à população do IBGE: ~24 GB em CSV (10,9 GB só nas
edições da Parte 1) e 4,1 GB em Parquet no HDFS.

**Arquitetura.** HDFS (1 NameNode, 2 DataNodes) + Spark 3.5.3 em Docker Compose; camadas Bronze → Silver → Gold (esquema estrela com
5 dimensões); camada de serviço no Supabase (PostgreSQL) e no MongoDB Atlas; painel Streamlit.

**Conclusões parciais (medidas):**
1. A Silver em PySpark reproduz a da Parte 1 sem divergência (612 métricas conferidas) e a Gold bate com a Parte 1 em 162 pares UF × ano.
2. Em Spark, o *broadcast join* da tabela pequena foi **5,9× mais rápido** que o *sort-merge* (0,89 s × 5,24 s) e o schema explícito, **1,8×** mais rápido que a inferência.
3. As 10 consultas portadas para o Supabase retornam resultado **idêntico** ao Spark SQL sobre o mesmo recorte, com a camada de serviço ocupando 149,5 MB (30% do limite).
4. Para os mesmos 821.792 registros, o PostgreSQL ocupa ~2× menos espaço que o MongoDB e carrega ~22× mais rápido; as 10 consultas dão resultado idêntico nos três motores.
5. **Processamento:** em uma única máquina, o DuckDB venceu o Spark em todos os tamanhos (8,3 × 55,9 s em 50,3 mi de linhas × 75 colunas), e o pandas falhou por memória a partir de 3,4 mi; o speedup do Spark parou em 2,4× (4 executores).
6. **Armazenamento:** o PostgreSQL foi 4,8× a 6,4× mais rápido que o MongoDB nas varreduras e empatou nas agregadas, onde a rede (~23 ms) domina.
7. **Recomendação** (seção 9): Parquet + DuckDB para processar em uma máquina; Spark quando os dados passarem dela; Supabase (agregadas + recorte) para servir o painel.

## 2. Contexto e perguntas de pesquisa

O ENEM é a principal porta de entrada no ensino superior; o período estudado atravessa a pandemia (a edição de 2020 foi aplicada em
janeiro de 2021) e uma mudança no formato de publicação dos microdados em 2024. As perguntas da Parte 1 continuam valendo, agora sobre
uma série de dez anos:

1. **Q1.** Como evoluiu a nota entre as edições e a pandemia deixou efeito que varia por região?
2. **Q2.** Quanto renda familiar e tipo de escola se associam à nota?
3. **Q3.** Qual a taxa de inscritos por 100 mil habitantes por UF?
4. **Q4.** Qual o tamanho do absenteísmo e como varia por ano, UF e perfil?
5. **Q5.** Em quais UFs a distância de nota entre escola pública e privada é maior?

**Perguntas da Parte 2 (técnicas):** (a) quando o processamento distribuído compensa o custo de montá-lo? (b) para as mesmas consultas,
o esquema estrela relacional ou o modelo de documentos responde melhor? (c) quanto custa, em tempo e espaço, servir a Gold em nuvem gratuita?

## 3. Parte 1 resumida

**Fonte e volume.** Microdados do INEP (CC BY-ND 3.0) e população do IBGE (SIDRA 6579, 4709 e 9514). Na Parte 1, 26.011.116 inscrições
(2019–2024); na Parte 2 a base foi ampliada para **54.629.733** com as edições 2015–2018, porque o enunciado exige no mínimo 50 milhões
de linhas e essas edições mantêm o layout de 2019 (o mesmo conjunto de colunas e as mesmas categorias de renda e escola).

**Principais problemas de qualidade e decisões** (log completo em `parte1/reports/log_limpeza.md`; princípio: *marcar em vez de apagar*):

| Problema | Decisão | Linhas afetadas |
|---|---|---|
| Notas ausentes de quem faltou (23–55% por ano) | Manter nulas; criar indicadores de presença; nunca imputar | 9,5 mi (2019–2024) |
| Nota 0 nas provas objetivas = cartão em branco | Anular a nota e marcar `branco_*` | 53.386 |
| Redação desclassificada recebe 0 | `redacao_valida`; médias só com válidas (+21 a +34 pontos na média) | 720.398 |
| Treineiros misturados aos demais | Marcar e excluir das médias (2019–2023) | 2,7 mi |
| Escola não informada (64–84%) | Categoria própria; Q5 só com quem informou | 19,7 mi |
| Layout de 2024: perfil e notas sem chave em comum | Duas tabelas na Silver; `perfil_vinculado = false` | 4,3 mi |
| Questionário renumerado em 2024 | Harmonizar por conceito (renda `Q006`→`Q007`) | 4,3 mi |

**Novo na Parte 2 (2015–2018).** Os domínios foram comparados com os de 2019 e exigiram três ajustes: (i) códigos de situação da redação
`5` (fere os direitos humanos) e `98` (item 2.2.5 do edital), só em 2015–2016; (ii) tipo de escola `4` (exterior); (iii) **em 2015 o INEP
codificou quem faltou como redação "em branco" com nota 0 (2,1 milhões de linhas)**, o que, sem tratamento, derrubaria a média de
redação de 2015 para 388; após alinhar com os demais anos ela é 534,5.

**Achados da EDA e da análise (Parte 1, 2019–2024):** a redação válida sobe em todas as regiões (+58 a +78 pontos), mas a alta de 2021–2022
coincide com a queda de 41% nos inscritos (efeito de seleção, e não de aprendizado); a mediana de Matemática vai de 459 (pública, até 1 SM)
a 687 (privada, mais de 10 SM); o absenteísmo é de 44% na renda mais baixa contra 21% acima de 5 SM; a vantagem da escola privada em
Matemática vai de +64 pontos (RR) a +157 (CE).

![Redação por região](../../parte1/reports/figuras/v01_redacao_regiao.png)

## 4. Arquitetura da Parte 2

### 4.1 Ambiente

| Componente | Configuração |
|---|---|
| Máquina hospedeira | Intel Core i5-13420H (8 núcleos físicos, 12 *threads*), 15 GB de RAM, SSD NVMe (um único computador) |
| HDFS | Hadoop 3.3.6 (Java 8): 1 NameNode (1 GB) + 2 DataNodes (768 MB); bloco 128 MB; **replicação 2** |
| Spark | 3.5.3 standalone (Java 11, Python 3.8): 1 master (2 GB) + 2 workers de **3 núcleos e 2,5 GB**; executor de 2 GB |
| Catálogo | Hive Metastore embutido (Derby em volume), banco `gold` |
| Orquestração | `docker-compose.yml`: `docker compose up -d`; jobs via `spark/submit.sh` |

**Escolha do gerenciador:** Spark *standalone* no lugar de YARN. O enunciado cita HDFS + YARN, mas o YARN consumiria ~2 GB extras de uma
máquina de 15 GB sem alterar nada do que é medido aqui (os executores e o *shuffle* são os mesmos). Fica como limitação.

![HDFS: visão geral](figuras/p2_hdfs_overview.png)

**Verificação do HDFS (`hdfs fsck`, Bronze):** 77 arquivos, 67 blocos, tamanho 4,41 GB, **0 blocos sub-replicados, 0 corrompidos**,
replicação média 2,0. Observação instrutiva: o cliente Spark não lê o `hdfs-site.xml` do servidor e gravou inicialmente com 3 réplicas num
cluster de 2 nós (100% dos blocos sub-replicados no `fsck`); corrigido com `setrep` e `spark.hadoop.dfs.replication=2`. Os blocos têm em
média 65 MB, menores que os 128 MB configurados, porque os arquivos Parquet gravados são menores que um bloco.

### 4.2 Camadas

| Camada | Conteúdo | Local e formato | Tamanho |
|---|---|---|---|
| **Bronze** | Dados como vieram do INEP (texto) + `data_ingestao` e `arquivo_origem` | `/datalake/bronze/enem/ano=AAAA/` (Parquet zstd) | 4,1 GB (8,2 GB com réplicas) |
| **Silver** | Limpos, tipados, decodificados; 2 tabelas (`resultados`, `participantes`) | `/datalake/silver/` Parquet particionado por **ano e UF** (270 partições) | 0,94 GB |
| **Gold** | Esquema estrela + 4 agregadas + 2 fatos de população | `/datalake/gold/`, catálogo `gold` | 0,63 GB (fato) |

**Chave de partição da Silver.** `ano` e `sigla_uf`: são os filtros de quase todas as consultas e do painel (poda de partições), e
10 × 27 = 270 partições de ~200 mil linhas evitam a explosão de arquivos pequenos que `município` causaria (5,5 mil valores).

### 4.3 Processamento (Etapa 2)

- **Schema explícito × inferência.** Ler 9 anos de `dados` (≈ 49 mi de linhas) com `StructType` levou **0,70 s** (mediana de 4 repetições, desvio 0,02 s) contra **1,29 s** com `mergeSchema` (desvio 0,30 s); a primeira execução com inferência custou 7,1 s. A inferência abre o rodapé de cada arquivo para unir as colunas extras de 2015–2016.
- **Integração com o IBGE por *join*.** Fato (54,6 mi) × municípios (5.571 linhas): *broadcast* **0,89 s** × *sort-merge* **5,24 s** (5,9×); em ambos, 0 linhas sem correspondência. No plano do *broadcast* a tabela pequena (1,3 MB) é replicada e a fato nunca é redistribuída; no *sort-merge* as duas são particionadas por chave e ordenadas.
- **Spark SQL e DataFrame API.** `indicadores_uf_ano` (SQL: junção com população e taxas por 100 mil) e `uf_ano_janelas` (DataFrame API: média móvel de 3 edições, variação com `lag` e `rank` por ano).
- **Validação da Silver.** Contagem por ano idêntica à Bronze nos 10 anos; contra a Silver da Parte 1 (DuckDB), **612 métricas** (nulos por coluna, somas de indicadores, médias de notas, por tabela e ano, 2019–2024) com **0 divergências**.

![Plano do broadcast join](figuras/p2_ui_join_broadcast_dag.png)

**Análise de estágios (Spark UI).** Na construção da Gold (`04_gold`), o estágio de leitura da Silver (15 tarefas, 689 MiB de entrada) escreve
**3,0 GiB de *shuffle*** para redistribuir a fato por `(ano, bucket)` antes da gravação; o estágio seguinte lê esses 3,0 GiB e grava os
627 MiB da fato em 29 s. O *shuffle* é, portanto, quase cinco vezes o tamanho do dado final: é o custo de reparticionar para controlar o número
de arquivos, e o principal candidato a otimização.

![Estágios do job de construção da Gold](figuras/p2_ui_gold_stages.png)

## 5. Modelo dimensional (Gold)

**Processo de negócio:** a inscrição de um participante. **Grão:** 1 linha = 1 inscrição em 1 edição (54.629.733 linhas).
Diagrama e dicionário completos em `warehouse/dicionario_gold.md` e `warehouse/gold.dbml`.

| Tabela | Linhas | Papel |
|---|---|---|
| `fato_inscricao` | 54.629.733 | 6 chaves substitutas + 16 medidas |
| `dim_tempo` | 10 | edição, aplicação, período (pré/pandemia/pós) |
| `dim_geografia` | 5.572 | município → UF → região; **papel duplo** (prova e escola) |
| `dim_perfil` | 97.113 | mini-dimensão do candidato (idade em grupos, sexo, cor, renda, escolaridade da mãe…) |
| `dim_escola` | 9 | rede e localização |
| `dim_participacao` | 142 | presença por prova, situação da redação, língua |
| `fato_populacao_uf` / `_municipio` | 270 / 55.709 | denominador das taxas (outro grão) |
| 4 agregadas | 270 a 17.371 | `agg_uf_ano`, `agg_municipio_ano`, `agg_renda_rede_uf_ano`, `agg_absenteismo_perfil` |

**Decisões.** Flags 0/1 como medidas **aditivas** (taxa = `AVG`) e notas como **não aditivas**; chaves substitutas determinísticas
(`row_number` sobre a chave natural); membro `0 – não informado` para escolas sem município. A primeira versão de `dim_perfil` tinha 197 mil
linhas por incluir a idade em 20 faixas; reduzir para 6 grupos a levou a 97 mil, sem perda analítica.

**Integridade.** `fato` = Silver = 54.629.733 linhas; 0 chaves estrangeiras órfãs nas 6 FKs; `agg_uf_ano` × Gold da Parte 1: diferença zero em 162 pares.

**As 10 consultas analíticas** (`warehouse/consultas.sql`, executadas sobre a Gold; 5 retomam Q1–Q5 e 5 são novas):

| # | Pergunta | Tabelas | Linhas |
|---|---|---|---|
| Q01 | Média de MT e redação por região e ano | fato + 3 dims | 50 |
| Q02 | Inscritos e taxa de falta por edição e período | fato + tempo | 10 |
| Q03 | MT por renda × rede | fato + 2 dims | 12 |
| Q04 | Top 10 UFs por inscritos / 100 mil (2024) | `agg_uf_ano` | 10 |
| Q05 | Taxa de falta por faixa de renda | fato + perfil | 5 |
| Q06 | Vantagem da escola privada por UF (2023) | fato + 4 dims | 27 |
| Q07 | Motivos de desclassificação da redação por ano | fato + 2 dims | 82 |
| Q08 | Distribuição de MT em faixas de 100 pontos (2019) | fato + 3 dims | 14 |
| Q09 | Municípios com maior média de redação (2023) | `agg_municipio_ano` | 10 |
| Q10 | MT por sexo ao longo dos anos | fato + 2 dims | 18 |

Os resultados reproduzem a Parte 1: CE com a maior vantagem da escola privada (+156,8 pontos), RR com a menor (+63,8), AP com mais inscritos por 100 mil em 2024 (3.818).

## 6. Camada de serviço: Supabase e MongoDB Atlas

### 6.1 Recorte e justificativa

A Gold completa (54,6 mi de inscrições) não cabe nos planos gratuitos (500 MB no Supabase, 512 MB no Atlas). A camada de serviço recebe:
as **dimensões completas**, as **4 agregadas exatas** calculadas sobre a Gold inteira e um **recorte da fato**, o mesmo nos dois bancos.

| Decisão | Valor | Por quê |
|---|---|---|
| Método | Amostra **estratificada** por ano × UF da prova (270 estratos) | Mantém a distribuição por edição e por UF; amostra simples sub-representaria UFs pequenas |
| Fração | **1,5%** → **821.792 linhas** (1,50% da Gold) | Estimativa de ~110 bytes por linha + índices cabe com folga; medido abaixo |
| Piso por estrato | 300 linhas (aplicado em 7 dos 270 estratos) | Evita que RR, AP e AC fiquem com poucas linhas em algum ano |
| Semente | 20261124 | Reprodutível; `spark/07_recorte.py` |

**Consequência para a leitura dos resultados:** as consultas Q04 e Q09 usam as agregadas e retornam o valor **exato** da Gold completa; as demais
(Q01–Q03, Q05–Q08, Q10) leem o recorte e retornam **estimativas** (amostra de 1,5%). Por isso a validação entre bancos é feita sobre o
mesmo recorte, e não contra a Gold completa.

### 6.2 Supabase (PostgreSQL)

**Esquema** (`supabase/schema.sql`, schema `dw`): 5 dimensões com chave primária substituta e a fato com 6 chaves estrangeiras;
tipos `smallint`, `integer`, `numeric(5,1)` (as notas têm exatamente 1 casa), `boolean` e `date` (`data_aplicacao` em `dim_tempo`).
**Índices** (`indices.sql`): 6 na fato (um por FK, mais o composto `(ano, municipio_prova_sk)`) e 3 nas dimensões, criados **depois**
da carga. **Visões materializadas** (`views.sql`): 3, equivalentes às agregadas da Gold mas calculadas sobre o recorte.
**Acesso do painel:** papel `painel_leitura` com `SELECT` e `default_transaction_read_only = on`; teste confirmou leitura (821.792 linhas) e
bloqueio de escrita (`ReadOnlySqlTransaction`).

**Tempo de carga** (`benchmarks/cargas.csv`; carga via `COPY` em lotes de 100 mil linhas, de um notebook para o pooler `sa-east-1`):

| Etapa | Linhas | Tempo |
|---|---|---|
| Dimensões (5) | 102.846 | 1,4 s |
| **Fato** | **821.792** | **28,1 s** (≈ 29 mil linhas/s) |
| Agregadas (4) | 24.812 | 0,7 s |
| Índices / visões materializadas / `ANALYZE` | | 3,9 s / 2,0 s / 0,9 s |

**Espaço ocupado** (`pg_database_size` e `pg_total_relation_size`; `benchmarks/tamanho_supabase.csv`): **149,5 MB** no banco
(138,5 MB no schema `dw`), 30% do limite de 500 MB.

| Objeto | Total | Dados | Índices |
|---|---|---|---|
| `fato_inscricao` | 116,6 MB | 82,7 MB | 33,9 MB |
| `dim_perfil` (97.113 linhas) | 16,4 MB | 13,6 MB | 2,8 MB |
| `agg_municipio_ano` | 2,5 MB | 2,1 MB | 0,4 MB |
| demais (7 tabelas + 3 visões) | 2,9 MB | | |

**Consultas.** As 10 consultas foram portadas (`supabase/consultas.sql`, mesmo SQL com o prefixo `dw.`) e **as 10 retornam resultado
idêntico ao Spark SQL sobre o mesmo recorte** (comparação linha a linha, tolerância de 10⁻³). Três planos com `EXPLAIN (ANALYZE, BUFFERS)`:

| Consulta | Tempo no servidor | Plano |
|---|---|---|
| Q01: média por região e ano (varre a fato) | 421,9 ms | *Hash Join* + `Parallel Seq Scan` na fato |
| Q06: vantagem da privada por UF, 2023 | **28,9 ms** | filtra `ano = 2023` pelo índice `ix_fato_tempo` (acessa ~14 mil linhas) |
| Q10: MT por sexo e ano | 283,8 ms | `Parallel Seq Scan` + *Hash Join* |

O índice só ajuda quando o filtro é seletivo (Q06 lê ~1/10 da fato); consultas que agregam todos os anos continuam varrendo a tabela inteira.

### 6.3 MongoDB Atlas

**Modelo de documentos** (`mongodb/carga.py`, banco `dw_enem`). Uma coleção de fatos desnormalizada (1 documento = 1 inscrição do recorte),
duas coleções de dimensão referenciadas e as 4 agregadas exatas. Exemplo de estrutura (nomes curtos, ver abaixo):
`{t:{a,m}, l:{mun,uf,reg}, p:{id,sx,cor,fe,rf,tr,v}, e:{r,loc}, pa:{sit,lc}, n:{cn,ch,lc,mt,red}, f:{d1,fa,rv}}`.

| Decisão | Escolha | Justificativa |
|---|---|---|
| **Embutido** | tempo (ano, mês), local da prova (município, UF, região), escola (rede, localização), participação (situação da redação, presença LC), notas e flags de presença | Toda consulta filtra ou agrupa por eles; embutir elimina o `$lookup` e mantém a leitura em uma única coleção |
| **Embutido (subconjunto)** do perfil | sexo, cor/raça, faixa etária, faixa de renda, treineiro, vinculado | São os atributos das consultas Q03, Q05, Q10 e dos filtros do painel |
| **Referenciado** | `p.id` → `dim_perfil` (33.410 perfis, só os usados pelo recorte) | Os demais 8 atributos do perfil são largos (textos longos) e raramente lidos; repeti-los em 822 mil documentos aumentaria cada documento sem servir a nenhuma das 10 consultas |
| **Fora do documento** | competências, `branco_*`, flags de duplicata/inconsistência, município da escola | Nenhuma das 10 consultas usa; continuam na Gold e no Supabase |
| **Chaves curtas** (`t`, `l`, `p`…) | em vez de `tempo`, `local`, `perfil`… | O MongoDB grava o nome de cada campo em **todo** documento: 811 B/doc com nomes longos × **344 B/doc** com chaves curtas |
| Valores nulos | omitidos do documento | `$avg` e `$sum` ignoram campos ausentes; `treineiro` ausente (2024) passa em `{$ne: true}` como o `IS NOT TRUE` do SQL |

**A cota do M0 mudou o projeto do documento.** A primeira carga (nomes completos, 811 B/doc, 635 MB estimados) foi **interrompida pelo Atlas
em 520 MB de 512 MB**. A cota do plano M0 conta o `dataSize` **sem compressão** mais os índices de **todos** os bancos do cluster, inclusive
`sample_mflix`, os dados de exemplo que o Atlas instala (142 MB). A compressão em disco não ajuda: os 323 MB de dados ocupavam 55 MB no
`storageSize`, e mesmo assim a cota estourou. A solução foi medir *offline* (`bson.encode`) três variantes antes de recarregar, escolher
a de 328 B/doc e trocar a trava do script por uma que soma todos os bancos.

**Índices** (compostos, alinhados aos filtros): `{t.a, l.uf}`, `{t.a, p.rf, e.r}`, `{t.a, l.reg}` na fato e `{ano, sigla_uf}` e
`{ano, media_redacao}` nas agregadas. **Carga** (`pymongo`, `insert_many` em lotes de 5.000, de um notebook para `sa-east-1`):

| Etapa | Documentos | Tempo |
|---|---|---|
| Dimensões e agregadas (6 coleções) | 63.794 | 34,8 s |
| **Fatos** | **821.792** | **798,8 s** (≈ 1.030 docs/s) |
| 5 índices | | 12,2 s |

**Espaço** (`db.stats()`; `benchmarks/tamanho_atlas.csv`): `dataSize` **287 MB**, `storageSize` 66 MB (compressão ~4,3×), `indexSize` **38 MB**;
cota do cluster **467 de 512 MB** (91%), dos quais 142 MB são do `sample_mflix`. `fatos`: 344 B/doc, 59 MB em disco e 35 MB de índices.

**Pipelines** (`mongodb/pipelines.py`): **as 10 consultas** foram reescritas com `$match`, `$group`, `$project`, `$sort`, `$cond`, `$switch`,
`$floor` e `$setWindowFields` (Q07, o percentual por ano), e **as 10 retornam resultado idêntico ao Spark SQL sobre o mesmo recorte**
(e, portanto, ao Supabase). Usuário somente leitura (`painel`); escrita bloqueada. Três planos com `explain("executionStats")`:

| Consulta | Tempo no servidor | Plano |
|---|---|---|
| Q01: média por região e ano | 1.596 ms | `COLLSCAN`: 821.792 documentos examinados |
| Q06: vantagem da privada por UF, 2023 | **53 ms** | `IXSCAN` em `{t.a, …}`: 14.372 documentos examinados (as mesmas 14.372 linhas do PostgreSQL) |
| Q10: MT por sexo e ano | 1.252 ms | `COLLSCAN`: 821.792 documentos examinados |

### 6.4 Comparação Spark SQL × Supabase × MongoDB Atlas

| Critério | Spark SQL (Gold no HDFS) | Supabase (PostgreSQL) | MongoDB Atlas |
|---|---|---|---|
| **Dados** | 54,6 mi de linhas (completa) | recorte de 821.792 linhas + dimensões completas | recorte de 821.792 documentos + 33.410 perfis |
| **Modelagem** | estrela normalizada (1 fato + 5 dim.), SKs | a mesma estrela, com PK/FK e 9 índices | 1 coleção desnormalizada, perfil referenciado |
| **Linguagem de consulta** | SQL (Spark SQL) | SQL (PostgreSQL) | *pipeline* de agregação (JSON) |
| **Facilidade das 10 consultas** | escritas em SQL padrão | **mesmo texto**, só o prefixo `dw.` no lugar de `gold.` | reescrita completa; exige entender a semântica de nulos e ausentes (`{$ne: true}`) e de `$avg` |
| **Tempo das 10 consultas** (mediana, ponta a ponta; seção 8.6) | 128–808 ms (sem rede, mesmo recorte) | 24–306 ms (rede ≈ 24 ms) | 23–1.564 ms (rede ≈ 23 ms) |
| **Tamanho ocupado** | 627 MB (fato, Parquet zstd), 4,1 GB (Bronze) | **149,5 MB** (116,6 MB a fato com índices) | 287 MB de dados + 38 MB de índices sem compressão (66 MB em disco) |
| **Tempo de carga** | Gold: 122 s (esquema estrela) + 41 s (agregadas), sobre 54,6 mi | **36 s** (fato: 28,1 s, `COPY` em lotes) | **~14 min** (fatos: 798,8 s) |
| **Limitações** | exige o cluster; custo de partida de cada job | 500 MB, pausa após 7 dias, pooler | 512 MB contando `dataSize` sem compressão de todos os bancos; sem `$lookup` caro; modelo rígido às perguntas previstas |

**Leitura** (detalhes e tempos com 5 repetições na seção 8.6): (i) os três motores respondem às 10 consultas com **resultado idêntico**; (ii) para os mesmos 821.792 registros, o
PostgreSQL ocupa **~2× menos espaço** e carrega **~22× mais rápido**; (iii) nas consultas, o PostgreSQL empata com o MongoDB nas agregadas (a rede domina), é **1,6× mais rápido** nas seletivas e
**4,8× a 6,4× mais rápido** nas varreduras; (iv) o modelo de documentos só atende às 10 consultas porque foi desenhado *para elas*, e perderia flexibilidade para perguntas novas.

## 7. Resultados analíticos e painel Streamlit

### 7.1 O painel (`app/streamlit_app.py`)

O painel lê a camada de serviço em nuvem e deixa **escolher a fonte** na barra lateral: **Supabase (PostgreSQL)** ou **MongoDB Atlas**. Cada consulta existe nas duas versões (SQL e *pipeline*) em `app/fontes.py`, com as
mesmas colunas de saída. `app/testar_fontes.py` comparou as duas fontes em **11 combinações de filtros** (períodos, regiões, redes e rendas diferentes): **as 11 devolveram números idênticos**.

| Requisito do enunciado | Como foi atendido |
|---|---|
| Conexão com os dois bancos e seletor | Botão de rádio "Fonte de dados"; conexões reutilizadas (`st.cache_resource`) |
| ≥ 3 filtros aplicados **na consulta** | Período, região/UF, rede e faixa de renda: viram `WHERE` (SQL) ou `$match` (Mongo); nada é filtrado depois de trazer os dados |
| ≥ 3 páginas | **Visão geral** (indicadores com `st.metric`), **Análises** (mapa, ranking, renda × rede, desclassificação, distribuição) e **Desempenho da arquitetura** (gráficos de `resultados.csv`) |
| Tempo de resposta e fonte de cada consulta | Rodapé de cada gráfico (fonte, consulta, ms no banco, ms de resposta, cache) e tabela das consultas da sessão |
| Cache | `st.cache_data(ttl=3600)` nas consultas e `st.cache_resource` nas conexões; a 2ª leitura responde em ~0 ms |
| Credenciais em `st.secrets` | `app/.streamlit/secrets.toml` (gerado por `app/gerar_secrets.py` só com os **usuários somente leitura**); `.env` e `secrets.toml` no `.gitignore` |

Os indicadores e gráficos de série usam as **agregadas exatas** da Gold completa (54,6 mi de inscrições); só os de motivos de desclassificação e distribuição de notas usam o recorte (amostra de 1,5%) e dizem isso no rodapé.
As médias entre UFs são ponderadas pelos presentes no 1º dia (≈), pois a agregada não guarda o número de provas.

![Painel: visão geral (Supabase)](figuras/p2_painel_geral_supabase.png)

![Painel: análises (Atlas), com os mesmos números da fonte Supabase](figuras/p2_painel_analises_atlas.png)

### 7.2 O que os dados mostram (2015–2024)

Oito visualizações analíticas no painel (incluindo o **mapa coroplético** e as de filtros interativos, com *hover* e legenda clicável); os achados, com os valores calculados sobre a Gold completa, salvo quando indicado:

- **Participação:** os inscritos passaram de 7,75 mi (2015) para um pico de **8,63 mi em 2016**, caíram para **3,39 mi em 2021** (−61% desde o pico) e voltaram a **4,33 mi em 2024** (−44% frente a 2015; +28% frente a 2021).
- **Absenteísmo:** **55,2% em 2020** (edição de janeiro de 2021, na pandemia) contra 27% a 34% nos demais anos; 31,0% em 2024.
- **Notas:** a Matemática média foi de 467 (2015) para **527** (2024), com pico de 542 em 2022; a redação válida, de 543 para **659** (+116 pontos). Como a participação mudou muito, parte do avanço é **composição** de quem presta a prova, e não só aprendizado.
- **Território (mapa):** em 2024, **o Amapá teve 3,2× mais inscritos por habitante que Santa Catarina**, valor igual ao da Parte 1; em Matemática, **SP lidera (560)** e **AP fecha o ranking (480)**, 80 pontos de distância.
- **Renda × rede (2015–2023):** a rede privada fica à frente em **todas** as faixas de renda, por **58 a 64 pontos** (524 × 466 até 1 SM; 666 × 605 acima de 10 SM). Renda e rede se associam à nota separadamente.
- **O Sul destoa em 2024:** o absenteísmo foi de **39,7%** na região, contra 28% a 34% nas demais (Nordeste 28,2%; Sudeste 29,1%; Centro-Oeste 32,8%; Norte 34,2%). A data coincide com as enchentes no Rio Grande do Sul em 2024, mas **essa explicação não foi testada** com os dados.
- **Redação (amostra de 1,5%):** "fuga ao tema" teve pico de **5,1% das redações em 2017** e caiu para 1,0% em 2024; já "em branco" **cresce até 2,8% em 2024**, o maior valor da série.
- **Distribuição em Matemática (2024, amostra):** a moda da rede pública está em **400–499 pontos (47,9% dos participantes)** e a da privada em **600–699 (32,7%)**.

![Absenteísmo por região, 2015–2024 (notebook 06)](figuras/p2_viz_02_absenteismo_regiao.png)

![Painel: desempenho da arquitetura](figuras/p2_painel_desempenho.png)

### 7.3 Publicação

**Link do painel:** **[PENDENTE: publicar no Streamlit Community Cloud]**. O painel foi executado e validado localmente (`streamlit run app/streamlit_app.py`), com teste automatizado nas duas fontes e sem exceções. Para publicar:
repositório no GitHub com a pasta `app/` e `app/requirements.txt`, e os segredos colados em *Settings → Secrets* (o `secrets.toml` não vai para o Git). No Atlas, o *Network Access* precisa permitir `0.0.0.0/0` (os IPs do Streamlit Cloud variam), o que é aceitável aqui
porque o usuário do painel é somente leitura e a base é pública.

## 8. Testes de desempenho

### 8.1 Protocolo e ambiente

Cada configuração roda **5 vezes**; a 1ª é a execução "fria" (registrada à parte) e as tabelas trazem **mediana ± desvio-padrão das 4 seguintes**.
Toda execução do Spark é forçada por uma ação (`collect`), e **os três motores foram conferidos: calculam o mesmo resultado** (E1: 270 grupos e
4.893.270 linhas; E5: 660 duplicatas em 500 mil linhas e 7.398 em 3,39 mi). Todas as linhas, uma por execução, estão em `benchmarks/resultados.csv`
(com CPU, *shuffle*, memória e data/hora em UTC); falhas são registradas como resultado.

| Motor | Configuração |
|---|---|
| pandas | 1 núcleo; **teto de 6 GiB de memória virtual** (a máquina tinha ~8 GB livres com o cluster no ar); estouro vira `falha_memoria` |
| DuckDB | 6 *threads*; limite de 5 GB |
| PySpark | 6 núcleos em 2 executores de 2 GB (E1, E3, E4, E5); no E2, N executores de 1 núcleo e 800 MB |
| Hardware | Intel Core i5-13420H (8 núcleos físicos, 12 *threads*), 15 GB de RAM, NVMe; Spark e HDFS em contêineres na mesma máquina |

**Limites do método.** O cache de páginas do sistema operacional não pôde ser esvaziado (exige *root*); logo, a execução "fria" reflete o aquecimento da JVM e
de arquivos já em memória, e **não** de disco frio. A memória do Spark é o pico de *heap* dos executores reportado pela interface, cumulativo na aplicação, e
vale como ordem de grandeza (daí não aparecer nas tabelas). Os experimentos rodaram em sequência, sem outra carga na máquina.

### 8.2 E1 e E5: quando o processamento distribuído compensa?

**E1, consulta leve** (média de MT por ano × UF; lê 4 colunas, 68 MB em Parquet):

| Linhas | pandas | DuckDB | PySpark | Spark: shuffle (MB) | Spark: CPU (s) | DuckDB: CPU (s) |
|---|---|---|---|---|---|---|
| 0,5 mi | 0,07 ± 0,00 | 0,02 ± 0,00 | 0,43 ± 0,09 | 0,0 | 0,3 | 0,0 |
| 5,5 mi | 0,52 ± 0,07 | 0,04 ± 0,00 | 0,36 ± 0,07 | 0,0 | 0,5 | 0,1 |
| 27,3 mi | 2,48 ± 0,05 | 0,12 ± 0,01 | 0,44 ± 0,03 | 0,0 | 1,3 | 0,5 |
| 54,6 mi | **falha de memória** | 0,23 ± 0,01 | 0,64 ± 0,02 | 0,0 | 2,2 | 1,0 |

**E5, pipeline largo** (detecção de duplicatas por *hash* de 75 colunas de texto, o passo mais caro da limpeza; 3,7 GB em Parquet):

| Linhas | pandas | DuckDB | PySpark | Spark: shuffle (MB) | Spark: CPU (s) | DuckDB: CPU (s) |
|---|---|---|---|---|---|---|
| 0,5 mi | 1,08 ± 0,10 | 0,27 ± 0,00 | 2,17 ± 0,58 | 5,4 | 2,1 | 0,3 |
| 3,4 mi | **falha de memória** | 0,68 ± 0,03 | 4,11 ± 0,37 | 36,7 | 19,1 | 3,3 |
| 12,6 mi | **falha de memória** | 2,06 ± 0,06 | 18,03 ± 0,49 | 136,9 | 77,7 | 10,3 |
| 50,3 mi | **falha de memória** | 8,34 ± 0,27 | 55,85 ± 3,07 | 544,9 | 277,0 | 48,0 |

![Tempo por tecnologia e tamanho](figuras/p2_perf_tempo_tamanho.png)

- **O Spark tem custo fixo de ~0,4 s** (E1): é mais lento que o pandas em 0,5 mi de linhas (0,43 × 0,07 s), já o supera em 5,5 mi (0,36 × 0,52 s) e fica 5,6× mais rápido em 27 mi.
- **O DuckDB venceu o cluster em todos os tamanhos**: 2,8× mais rápido em 54,6 mi de linhas (E1) e **6,7×** no pipeline largo com 50,3 mi (8,3 × 55,9 s).
  O Spark consumiu **5,8× mais CPU** para o mesmo resultado (277 × 48 s): *shuffle* de 545 MB, serialização e coleta de lixo da JVM, custos que só se pagam quando há outra máquina a ganhar.
- **O pandas não escala**: falha de memória nos 54,6 mi (E1) e **já a partir de 3,4 mi de linhas** no pipeline largo (E5), pois guarda os textos como objetos Python.
  Este é o único cenário em que o processamento distribuído (ou um motor colunar) é *necessário*, e não opcional.
- O tempo do Spark cresce quase linearmente com o volume (E5: 2,2 → 4,1 → 18,0 → 55,9 s); nos três maiores tamanhos o desvio é de no máximo 9% da mediana.

### 8.3 E2: speedup com o número de executores

Pipeline largo do E5 com 12,6 mi de linhas, N executores de 1 núcleo:

| Executores | Tempo (s) | Speedup | Eficiência | CPU total (s) |
|---|---|---|---|---|
| 1 | 44,4 ± 1,2 | 1,00× | 100% | 42,0 |
| 2 | 23,9 ± 0,4 | 1,86× | 93% | 44,1 |
| 3 | 20,3 ± 1,2 | 2,18× | 73% | 54,2 |
| 4 | 18,8 ± 1,3 | 2,37× | 59% | 64,1 |
| 6 | 23,8 ± 1,4 | 1,87× | 31% | 89,5 |

![Speedup](figuras/p2_perf_speedup.png)

O ganho é **sublinear e para em 2,4× com 4 executores**; com 6 o tempo piora (23,8 s). O volume de *shuffle* não explica (é idêntico em todas as
configurações, 136,9 MB); o que cresce é o **trabalho total**: o CPU sobe de 42 para 90 s. A hipótese compatível com isso, **não isolada por experimento**, é que 6 executores de 800 MB
disputam os 12 *threads* do processador (8 núcleos físicos: 4 de desempenho com *hyper-threading* e 4 de eficiência) com o HDFS e a coleta de lixo de cada JVM. Em todo caso, o *speedup* medido aqui
reflete só paralelismo de CPU em **uma** máquina e **não representa** o de um cluster real, em que cada nó traria discos, memória e rede próprios.

### 8.4 E3: formato de arquivo

27,3 mi de linhas e 4 colunas; a mesma consulta do E1:

| Formato | Disco (MB) | Tempo (s) | CPU (s) |
|---|---|---|---|
| Parquet (zstd) | 34,2 | 0,50 ± 0,03 | 1,4 |
| Parquet (snappy) | 35,2 | 0,64 ± 0,15 | 1,8 |
| ORC (zstd) | 42,9 | 0,51 ± 0,07 | 1,6 |
| CSV + gzip | 58,2 | 4,45 ± 0,16 | 18,7 |
| CSV | 468,1 | 3,65 ± 0,21 | 18,3 |

![Formatos](figuras/p2_perf_formatos.png)

O Parquet (zstd) ocupa **14× menos** disco que o CSV e responde **7× mais rápido**, usando 13× menos CPU. O **CSV comprimido (gzip) ficou menor, mas mais lento que o CSV puro**
(4,5 × 3,6 s): o gzip não é divisível, então cada arquivo é lido por uma só tarefa, e ainda há o custo de descompressão. ORC e Parquet empatam em tempo, e o Parquet é um pouco menor.

### 8.5 E4: consultas na Silver × Gold

Spark SQL sobre os 54,6 mi de inscrições, nas três camadas:

| Consulta | Camada | Tempo (s) | CPU (s) |
|---|---|---|---|
| Taxa de falta por ano | Silver (plana) | 0,99 ± 0,33 | 2,6 |
| Taxa de falta por ano | Gold (estrela) | 0,75 ± 0,03 | 1,9 |
| MT por renda × rede | Silver (plana) | 2,00 ± 0,04 | 7,6 |
| MT por renda × rede | Gold (estrela) | 1,45 ± 0,08 | 5,7 |
| Top 10 UFs por inscritos/100 mil (2024) | Silver (plana) | 0,37 ± 0,10 | 0,5 |
| Top 10 UFs por inscritos/100 mil (2024) | Gold (estrela) | 0,65 ± 0,14 | 1,5 |
| Top 10 UFs por inscritos/100 mil (2024) | Gold (agregada) | 0,06 ± 0,01 | 0,0 |

![Silver × Gold](figuras/p2_perf_silver_gold.png)

O esquema estrela venceu a Silver plana em **2 de 3 consultas** (1,3× e 1,4×), pois lê chaves inteiras e *flags* em vez de textos repetidos, mas **perdeu** na terceira (0,65 × 0,37 s), em que a Silver
filtra um ano pela partição e a estrela precisa de três junções. A **tabela agregada** responde em 0,06 s, **6,5× mais rápido** que a Silver e **11×** que o estrela: é o que justifica materializá-las para o painel.

### 8.6 E9–E12: Spark SQL × Supabase × MongoDB Atlas

As 10 consultas sobre o **mesmo recorte de 821.792 inscrições**, com os usuários somente leitura. As repetições foram **intercaladas** entre os dois bancos e entre as consultas, na
mesma janela de tempo, para que a variação de rede e de horário recaísse igualmente nos dois (planos gratuitos, recursos compartilhados). O cliente fica no Brasil, e os dois serviços em `sa-east-1`.

**E9, latência de rede** (`SELECT 1` e comando `ping`, 30 repetições): **Atlas 22,5 ms** (desvio 0,6; 21,5 a 23,9) e **Supabase 24,0 ms** (desvio 4,6; 22,6 a 48,5). Praticamente iguais; o
Supabase tem mais variação. A 1ª execução do Atlas levou 300 ms (abertura das conexões do *pool*), a do Supabase não.

**Como separar a rede do servidor.** O tempo do servidor foi estimado como *tempo ponta a ponta − latência medida* na mesma repetição. O `EXPLAIN ANALYZE` do PostgreSQL **não serve para isso**: ele instrumenta cada nó do plano
e superestimou o tempo (Q02: 221 ms no plano contra 182 ms ponta a ponta). Os valores brutos de `EXPLAIN` e `explain("executionStats")` seguem no CSV (`tempo_servidor_ms`).

Mediana de 4 repetições (ponta a ponta; as colunas "Servidor" descontam a latência de rede):

| Tipo | Consulta | Spark SQL | Supabase | Atlas | Atlas ÷ Supabase | Servidor Supabase | Servidor Atlas |
|---|---|---|---|---|---|---|---|
| agregadas | Q04 | 205 ms | 24 ms | 24 ms | 1,0× | 1 ms | 2 ms |
| agregadas | Q09 | 128 ms | 25 ms | 23 ms | 0,9× | 1 ms | 1 ms |
| seletivas (1 ano) | Q06 | 808 ms | 44 ms | 69 ms | 1,6× | 20 ms | 47 ms |
| seletivas (1 ano) | Q08 | 495 ms | 45 ms | 71 ms | 1,6× | 22 ms | 49 ms |
| varreduras | Q02 | 286 ms | 182 ms | 906 ms | 5,0× | 159 ms | 884 ms |
| varreduras | Q05 | 280 ms | 197 ms | 1267 ms | 6,4× | 173 ms | 1245 ms |
| varreduras | Q10 | 280 ms | 224 ms | 1256 ms | 5,6× | 200 ms | 1234 ms |
| varreduras | Q03 | 335 ms | 168 ms | 892 ms | 5,3× | 145 ms | 870 ms |
| varreduras | Q07 | 337 ms | 155 ms | 748 ms | 4,8× | 131 ms | 726 ms |
| varreduras | Q01 | 503 ms | 306 ms | 1564 ms | 5,1× | 282 ms | 1542 ms |

![Spark SQL × Supabase × Atlas](figuras/p2_perf_servicos.png)

- **Agregadas (E10): empate técnico, e a rede é o único custo.** O servidor gasta ~1 ms; o tempo medido (23–25 ms) é a latência. Para o painel, **ler as agregadas custa o mesmo nos dois bancos**.
- **Seletivas, 1 ano (E11): PostgreSQL 1,6× mais rápido** (44–45 × 69–71 ms), e, no Q06 (único com plano medido nos dois), ambos usam índice e leem as mesmas 14.372 linhas.
- **Varreduras (E12): PostgreSQL 4,8× a 6,4× mais rápido** (155–306 ms contra 748–1.564 ms). O MongoDB examina os 821.792 documentos (`COLLSCAN`; nenhum índice atende a consulta). Uma **hipótese não testada**
  é que o PostgreSQL lê muito menos bytes (linhas de ~100 B contra documentos de 344 B) e usa paralelismo.
- **Spark SQL no mesmo recorte** (sem rede): 128–808 ms. O PostgreSQL foi **1,3× a 2,2× mais rápido nas varreduras** e muito mais nas curtas (Q06: 44 × 808 ms): com 821 mil linhas, o custo fixo de cada *job* do Spark (~0,1 a 0,2 s) domina.
- **Variação entre repetições** (desvio ÷ mediana): em Supabase e Atlas, até 10% na maioria das combinações; as exceções são Q05 (28%) e Q01 (11%) no Supabase e Q06 (56%, uma repetição atípica), Q10 (21%) e Q05 (14%) no Atlas. O **Spark SQL foi o mais instável** (13% a 40% em 8 das 10 consultas e 271% no Q04, por uma repetição lenta), o que torna as comparações com ele indicativas; as medianas, porém, são robustas a esses pontos.

**Limitações.** Um único cliente, uma região e uma janela de horário; o plano M0 compartilha CPU, o que pode penalizar o MongoDB mais do que penalizaria um cluster dedicado; o tamanho
é pequeno (1,5% da base). O resultado vale para esta base, este recorte e estas consultas.

## 9. Discussão e recomendação

**Resposta à pergunta central.** Para esta base (54,6 mi de inscrições) e estas consultas, **o processamento distribuído não compensou em uma única máquina**, e
**o modelo relacional serviu melhor ao consumo analítico** que o de documentos. Os dados que sustentam isso:

**1. Processamento: distribuído × nó único.**

| | pandas | DuckDB | Spark (6 núcleos) |
|---|---|---|---|
| Consulta leve, 54,6 mi (E1) | falha de memória | **0,23 s** | 0,64 s |
| Pipeline largo, 50,3 mi × 75 col. (E5) | falha de memória (desde 3,4 mi) | **8,3 s** | 55,9 s |
| CPU gasta no pipeline largo | | 48 s | 277 s |

O Spark compensa **contra o pandas** (que não termina), mas não contra um motor colunar de nó único com NVMe, que fez o mesmo trabalho 6,7× mais rápido e com 5,8× menos CPU. O *speedup* do Spark (2,4× com 4 executores)
mostra que o paralelismo local satura rápido. **Custo × benefício:** montar HDFS + Spark custa horas de configuração, ~2 GB de RAM em repouso e ~0,4 s de custo fixo por consulta; só se paga quando os dados excedem uma máquina
ou há vários nós. Como **este experimento rodou em uma única máquina, ele não mede o ganho real de escalabilidade horizontal** (sem disco, memória e rede por nó), e esse ganho permanece em aberto.

**2. *Data warehouse* (Gold).** O esquema estrela venceu a Silver plana em 2 de 3 consultas (1,3× e 1,4×) e perdeu uma (0,65 × 0,37 s). Seu valor está menos na velocidade e mais na **definição única** das medidas
(flags aditivas, notas não aditivas), na integridade (0 chaves órfãs) e nas **agregadas, 6,5× mais rápidas que a Silver**: materializar os indicadores do painel é o ganho mensurável. Parquet em vez de CSV (14× menos disco, 7× mais rápido) é a
decisão de maior retorno por menor custo.

**3. Banco de serviço: Supabase × Atlas.** Os dois serviram as agregadas igualmente bem (a rede domina). O PostgreSQL ocupou **2× menos espaço**, carregou **22× mais rápido**, foi **1,6× a 6,4× mais rápido** em
consultas com filtro ou varredura e executou as 10 consultas com o **mesmo SQL** do Spark (só o prefixo mudou). O MongoDB exigiu reescrever tudo como *pipelines*, e o modelo precisou descartar campos para caber nos 512 MB do M0. Seu ponto forte, a leitura de
um documento já desnormalizado por chave, **não é o padrão de acesso desta base**, que é analítico (agregar milhões de linhas).

**Recomendação.**
- **Processar** com Parquet + DuckDB (ou pandas apenas para amostras pequenas); adotar Spark/HDFS quando os dados ou o número de máquinas justificarem.
- **Modelar** em estrela, materializando as agregadas usadas pelo painel.
- **Servir** pelo **Supabase (PostgreSQL)**: agregadas completas + recorte da fato, com usuário somente leitura.
- **Usar o MongoDB** apenas se o consumo mudar para consultas por chave de documentos inteiros.

**Custos.** Os dois serviços foram gratuitos, mas com limites que moldaram o projeto: 500 MB e pausa por inatividade (Supabase); 512 MB contados sem compressão, incluindo dados de exemplo (Atlas).

## 10. Limitações

- **Um único computador:** o "cluster" são contêineres numa máquina de 12 threads (8 núcleos físicos); não há latência de rede entre nós, os discos e a RAM são compartilhados e o ganho de escalabilidade horizontal real **não é medido** (speedup por executor reflete só paralelismo de CPU).
- **Spark standalone, sem YARN**, por restrição de memória.
- **Herdadas da Parte 1:** 2024 sem vínculo perfil × nota (treineiros desconhecidos); efeito de seleção entre as edições; escola informada para só 16–36% dos inscritos; quebra de série da população entre 2021 e 2022 e 2023 interpolado; Q6 com falácia ecológica.
- **2015–2018:** ficaram de fora as edições de 2009–2014; o layout antigo (questionário diferente) exigiria nova harmonização.
- **Planos gratuitos:** limites de 500 MB (Supabase) e 512 MB (Atlas), pausa por inatividade do Supabase após 7 dias e recursos compartilhados, que aumentam a variação dos tempos. O recorte de 1,5% torna estimativas as consultas que leem a fato (a margem de erro por UF pequena é maior). A cota do Atlas M0 inclui os dados de exemplo (142 MB) e é medida sem compressão, o que impôs documentos compactos e descartou campos do modelo.
- **Credenciais:** em `.env` e `.streamlit/secrets.toml`, fora do Git; o painel usa usuários somente leitura.

## 11. Referências e fontes de dados

- INEP. *Microdados do ENEM* (2015–2024). <https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/enem> (CC BY-ND 3.0).
- IBGE. SIDRA tabelas 6579, 4709 e 9514; API de localidades e malhas. <https://servicodados.ibge.gov.br>
- Apache Hadoop 3.3.6 e Apache Spark 3.5.3 (documentação oficial). Kimball, R.; Ross, M. *The Data Warehouse Toolkit*, 3ª ed. Wiley, 2013.
