# Gold — modelo dimensional e dicionário

**Processo de negócio:** a inscrição de um participante no ENEM. **Grão da fato:** 1 linha = 1 inscrição em 1 edição
(54.629.733 linhas, 2015–2024). Catálogo: banco `gold` (Hive Metastore embutido), dados em `hdfs:///datalake/gold/`.
Diagrama editável: [`gold.dbml`](gold.dbml) (cole em dbdiagram.io).

```mermaid
erDiagram
    fato_inscricao }o--|| dim_tempo : tempo_sk
    fato_inscricao }o--|| dim_geografia : "municipio_prova_sk / municipio_escola_sk"
    fato_inscricao }o--|| dim_perfil : perfil_sk
    fato_inscricao }o--|| dim_escola : escola_sk
    fato_inscricao }o--|| dim_participacao : participacao_sk
    fato_populacao_uf }o--|| dim_geografia : codigo_uf
    fato_populacao_municipio }o--|| dim_geografia : codigo_municipio
```

## Decisões de modelagem

| Decisão | Justificativa |
|---|---|
| Grão = inscrição | É a menor unidade que a fonte publica; todas as perguntas da Parte 1 agregam a partir dela |
| `dim_geografia` com **papel duplo** (município da prova e da escola) | Evita duas dimensões idênticas; escola sem município aponta para o membro `0 – Não informado` |
| `dim_perfil` como *mini-dimensão* de atributos do candidato (97.113 combinações observadas) | Atributos de baixa cardinalidade combinados; manter na fato geraria 14 colunas de texto por linha. Idade detalhada (20 faixas) foi descartada: o grupo etário (6 faixas) é o que as análises usam, e reduziu a dimensão de 197 mil para 97 mil linhas |
| `dim_participacao` (142 combinações) | Presença por prova + situação da redação + língua: descreve *como* a pessoa participou |
| Chaves substitutas inteiras e densas | `row_number()` sobre a chave natural ordenada: determinísticas, reprodutíveis entre execuções |
| Flags 0/1 na fato como medidas **aditivas** | Permitem `SUM` e `AVG` de taxas em qualquer nível sem reler o grão |
| 2024 em `dim_perfil` com `perfil_vinculado = false` | O INEP publicou perfil e notas sem chave em comum; as linhas existem, mas sem perfil |
| População em fatos próprios (UF e município × ano) | É uma medida em outro grão (UF × ano); misturá-la à fato de inscrição a multiplicaria |

## Medidas da fato

| Medida | Tipo | Aditividade | Observação |
|---|---|---|---|
| `presente_dia1`, `presente_dia2`, `faltou_algum_dia` | tinyint 0/1 | **aditiva** | taxa = `AVG(flag)` |
| `branco_cn/ch/lc/mt` | tinyint 0/1 | aditiva | prova objetiva em branco (nota 0 anulada) |
| `redacao_valida`, `redacao_inconsistente` | tinyint 0/1 | aditiva | médias de redação só com `redacao_valida = 1` |
| `suspeita_duplicata`, `duplicata_aparente_ausente` | tinyint 0/1 | aditiva | marcações da limpeza; nada é removido |
| `nota_cn`, `nota_ch`, `nota_lc`, `nota_mt` | float | **não aditiva** | usar `AVG`; nula se faltou ou prova em branco |
| `nota_redacao`, `comp1`…`comp5` | smallint | **não aditiva** | nula se não houve redação (faltou) |

## Tabelas

### `fato_inscricao` (partição: `ano`; 54.629.733 linhas; ~627 MB no HDFS)
`ano`, `tempo_sk`, `municipio_prova_sk`, `municipio_escola_sk`, `perfil_sk`, `escola_sk`, `participacao_sk` + medidas acima.

### `dim_tempo` (10 linhas)
| Coluna | Descrição |
|---|---|
| `tempo_sk` | chave substituta |
| `ano_edicao` | edição do ENEM (2015–2024) |
| `ano_aplicacao`, `mes_aplicacao`, `mes_ano_prova` | quando a prova foi aplicada (a edição 2020 foi aplicada em jan/2021) |
| `periodo` | `pré-pandemia` (≤ 2019), `pandemia` (2020–2021), `pós-pandemia` (≥ 2022) |

### `dim_geografia` (5.572 linhas: 5.571 municípios IBGE + membro `0`)
`municipio_sk`, `codigo_municipio` (IBGE, 7 dígitos), `nome_municipio`, `codigo_uf`, `sigla_uf`, `nome_uf`, `regiao`.

### `dim_perfil` (97.113 linhas)
| Coluna | Descrição |
|---|---|
| `faixa_etaria_grupo` | até 17 · 18 · 19 a 20 · 21 a 25 · 26 a 35 · 36 ou mais |
| `sexo`, `cor_raca`, `situacao_conclusao` | decodificados pelo dicionário do INEP; `cor_raca` une 0 e 6 em "não declarado" |
| `treineiro` | verdadeiro/falso; **nulo em 2024** |
| `renda_letra`, `renda_faixa`, `renda_sm` | renda familiar (letra do questionário, faixa em salários mínimos, ponto médio) |
| `internet_em_casa`, `computador_em_casa` | derivados do questionário (harmonizados entre as numerações dos anos) |
| `escolaridade_mae`, `tipo_escola_declarada` | questionário |
| `perfil_vinculado` | falso em 2024 |

### `dim_escola` (9 linhas)
`rede_escola` (federal, estadual, municipal, privada, não informada), `rede_grupo` (pública, privada, não informada), `localizacao_escola` (urbana, rural, nula).

### `dim_participacao` (142 linhas)
`presenca_cn/ch/lc/mt` (faltou, presente, eliminado), `situacao_redacao` (sem problemas, anulada, em branco, fuga ao tema, ...), `lingua_estrangeira`.

### Fatos de população
`fato_populacao_uf` (270 linhas) e `fato_populacao_municipio` (55.709): `codigo_*`, `ano`, `populacao`, `fonte_pop` (`estimativa`, `censo_2022`, `interpolado_2022_2024`).

### Agregadas (derivadas do estrela)
| Tabela | Linhas | Grão | Uso |
|---|---|---|---|
| `agg_uf_ano` | 270 | UF × ano | inscritos, falta, médias, inscritos por 100 mil hab. |
| `agg_municipio_ano` | 17.371 | município × ano | ranking de municípios |
| `agg_renda_rede_uf_ano` | 3.799 | renda × rede × UF × ano | Q2/Q5 sem varrer a fato |
| `agg_absenteismo_perfil` | 3.372 | ano × sexo × cor × idade × renda | Q4 sem varrer a fato |

## Validações
- `fato` = Silver = **54.629.733** linhas (verificado na carga).
- **0 chaves estrangeiras órfãs** nas 6 FKs (`spark/05_agregadas.py`).
- `agg_uf_ano` × `uf_ano.parquet` da Parte 1: 162 pares UF × ano (2019–2024), diferença **zero** em inscritos, presentes, falta, médias e população.
