# Desempenho no ENEM, 2019–2024: coleta, qualidade e primeiros resultados

**Projeto Final — Etapa 1 · Big Data e Data Analytics**  
Repositório: <https://github.com/lucaschefferh/BigData>  
Notebooks: `notebooks/01_eda.ipynb`, `02_limpeza.ipynb`, `03_visualizacoes.ipynb` · Pipeline: `src/` · Reprodução: `README.md`

---

## 1. Contexto e perguntas

O ENEM é a principal porta de entrada no ensino superior brasileiro e reúne, a cada edição, de 3 a 6 milhões de inscritos. O período
2019–2024 atravessa a pandemia (a edição de 2020 foi aplicada em janeiro de 2021), uma queda brusca de participação e uma mudança
no formato de publicação dos microdados. O objetivo desta etapa é construir uma base confiável e reprodutível e responder:

1. **Q1.** Como evoluiu a nota média entre 2019 e 2024, e a pandemia deixou efeito que varia por região?
2. **Q2.** Quanto a renda familiar e o tipo de escola se associam à diferença de nota?
3. **Q3.** Qual a taxa de inscritos por 100 mil habitantes por UF e como evoluiu?
4. **Q4.** Qual o tamanho do absenteísmo e como varia por ano, UF e perfil?
5. **Q5.** Em quais UFs a distância de nota entre escola pública e privada é maior?

## 2. Fontes e volume

| Fonte | Conteúdo | Acesso |
|---|---|---|
| INEP — Microdados do ENEM | 6 edições, uma linha por inscrição | `src/coleta.py` (download com retry e retomada) |
| IBGE — SIDRA 6579, 4709, 9514; localidades; malhas | População UF/município (2019–2024), Censo 2022 por idade, municípios, polígonos das UFs | `src/coleta_ibge.py` (API) |

**Volume total coletado: 26.011.116 inscrições** (5,1 mi em 2019; 5,8 mi em 2020; 3,4 mi em 2021; 3,5 mi em 2022; 3,9 mi em 2023;
4,3 mi em 2024), 76 colunas por ano, 3,3 GB em zips e **10,9 GB em CSV**.

**Quanto o Parquet reduziu:** de 10,9 GB para **1,9 GB (−82%)**. Uma consulta que lê uma coluna inteira cai de 3,4–6,0 s no CSV para
0,02–0,06 s no Parquet (~200× mais rápido): o formato colunar lê só a coluna pedida, já comprimida. Na base tratada (silver), com tipos
compactos e sem as colunas de respostas, o total cai para 0,56 GB.

**Dificuldades impostas pelas fontes:**

- **Certificado TLS incompleto no servidor do INEP**: a cadeia não inclui o certificado intermediário e a conexão é recusada. O script
  baixa o intermediário oficial e monta um conjunto de CAs, **sem desligar a verificação**.
- **Mudança de layout em 2024**: os dados passaram a vir em dois arquivos — `PARTICIPANTES` (perfil e questionário) e `RESULTADOS`
  (notas) — **sem chave em comum**. Perfil e nota de 2024 não podem ser cruzados por candidato.
- **Questionário renumerado em 2024**: a pergunta de renda passou de `Q006` para `Q007` (e quase todas as outras mudaram de número).
  Sem a comparação dos dicionários, a "renda" de 2024 seria, na verdade, a pergunta "Você possui renda?".
- **Republicações** do INEP (2022 e 2025) e um novo código de cor/raça a partir de 2021.
- **IBGE sem estimativa de população para 2022 e 2023**: usamos o Censo 2022 e interpolamos 2023. As estimativas até 2021 projetavam
  a partir do Censo 2010 e ficaram ~10 milhões acima do Censo 2022 — uma quebra de série.

## 3. Principais problemas de qualidade e decisões

A análise exploratória (notebook 01) identificou 14 problemas, priorizados por impacto. A estratégia de limpeza foi **marcar em vez de
apagar**: nenhuma inscrição sai da base (26.011.116 linhas antes e depois); valores impossíveis são anulados e indicadores permitem que
cada análise aplique o recorte adequado. O log completo está em `reports/log_limpeza.md`.

| Problema | Evidência | Decisão | Linhas afetadas |
|---|---|---|---|
| Notas ausentes de quem faltou ou foi eliminado (23–55% por ano) | Presença e nota 100% consistentes | Manter nulas; criar indicadores de presença; **nunca imputar** | 9.469.238 |
| Nota 0 nas provas objetivas | Nota 0 ⇔ cartão em branco; fora disso, mínimo ≈ 300 (piso da TRI); pico de 16,5 mil em CN/2023 | Nota anulada + `branco_*` | 53.386 |
| Redação desclassificada recebe 0 | 720 mil redações anuladas, em branco, fuga ao tema… | `redacao_valida`; médias só com válidas | 720.398 |
| Treineiros misturados aos demais (12% → 19,5%) | Perfil e motivação diferentes | Marcar e excluir das médias (2019–2023) | 2.744.081 |
| Escola não informada | 64–84% sem dados da escola | Categoria "não informada"; Q5 só com quem informou | 19.669.107 |
| Linhas idênticas exceto o ID | Quase todas de ausentes (linhas quase vazias) | Manter e marcar; 264 entre presentes marcadas como suspeitas | 1.193.086 |
| Valores impossíveis na redação | Competências fora do domínio / nota ≠ soma | Anular | 2 |
| Questionário renumerado e layout de 2024 | Dicionários comparados ano a ano | Harmonizar nomes; tabelas separadas na base | 4.332.944 |

Outras padronizações: nomes em `snake_case` sem acentos, tipos compactos (`TINYINT`, `SMALLINT`, `FLOAT`, `BOOLEAN`), decodificação
dos códigos pelo dicionário oficial e variáveis derivadas (região, faixa etária agrupada, faixa de renda em salários mínimos e seu
ponto médio, mês/ano da prova, taxas por 100 mil habitantes). **A integração com o IBGE casou 100%**: nenhum código de município (prova
ou escola) ou par UF × ano ficou sem correspondência.

**Efeito medido.** Em Matemática as decisões quase não mudam a média (−2,4 a +1,2 ponto). Na redação, retirar as desclassificadas eleva a
média em **21 a 34 pontos** — é a decisão com maior impacto nas conclusões.

![Antes × depois](figuras/limpeza_antes_depois_redacao.png)

## 4. Resultados

**Recortes:** médias excluem treineiros (2019–2023), provas em branco e redações desclassificadas; contagens e faltas usam todas as
inscrições. Em 2024 não é possível excluir treineiros das notas.

### Q1 — Evolução e pandemia

![Redação por região](figuras/v01_redacao_regiao.png)

A redação válida sobe em todas as regiões entre 2019 e 2024, de +58 (Norte) a +78 pontos (Centro-Oeste). As provas objetivas têm pico
em 2022 em todas as regiões e depois recuam. A alta de 2021–2022 coincide com a **queda de 41% no número de inscritos entre 2020 e 2021**:
quem continuou fazendo a prova tinha perfil mais favorecido (efeito de seleção). Os dados agregados não indicam queda de desempenho
pós-pandemia; o que mudou foi *quem* fez a prova. A ordem regional é estável: Sudeste e Sul à frente; Norte e Nordeste atrás.

![MT por UF](figuras/v04_mt_uf.png)

Entre UFs, em 2023, SP tem a maior média de Matemática (571) e AM a menor (483): 87 pontos de distância.

### Q2 — Renda e tipo de escola (2019–2023)

![MT por renda e rede](figuras/v05_mt_renda_rede.png)

A mediana de Matemática vai de 459 (escola pública, renda até 1 salário mínimo) a 687 (privada, mais de 10 SM). Cada faixa de renda
desloca toda a distribuição para cima, e a privada fica à frente da pública **dentro de todas as faixas** (medianas 49 a 78 pontos acima).
Renda e rede têm, portanto, associação própria, mas são correlacionadas entre si: a privada concentra as rendas altas.

![Renda × nota por UF](figuras/v06_renda_nota_uf.png)

O mesmo gradiente aparece entre UFs: a renda familiar média dos inscritos explica boa parte da diferença de nota (r = 0,81; cerca de
+26 pontos de MT por salário mínimo).

### Q3 — Inscritos por habitante

![Inscritos por 100 mil](figuras/v02_inscritos_100mil.png)

As inscrições por 100 mil habitantes caíram 42% de 2020 para 2021 e, embora em recuperação, em 2024 (2.038) ainda estavam abaixo de
2019 (2.425). Com a população de 17–19 anos como denominador, a trajetória é a mesma.

![Mapa](figuras/v07_mapa_inscritos.png)

Em 2024, AP teve 3,2× mais inscritos por habitante que SC. As maiores taxas estão no Norte e no Nordeste (AP, PI, PB, SE, AC) —
volume de participação e desempenho médio são dimensões distintas.

### Q4 — Absenteísmo

![Absenteísmo](figuras/v03_absenteismo.png)

Em 2020, 52% faltaram ao primeiro dia; nos demais anos, cerca de 27%, e o segundo dia (CN e MT) sempre perde mais candidatos. O
absenteísmo tem forte gradiente de renda: **44% entre quem tem renda familiar de até 1 SM, contra 21% acima de 5 SM**. Entre UFs,
Amazonas (46%), Roraima (37%) e Rondônia (36%) têm as maiores taxas fora de 2020; Piauí e Sergipe (27%), as menores.

### Q5 — Pública × privada por UF

![Pública × privada](figuras/v08_publica_privada_uf.png)

A vantagem da escola privada em Matemática (2023) existe em todas as UFs, mas vai de +64 pontos (RR) a +157 (CE). A comparação usa só
quem informou a escola e não controla renda: parte da distância é composição socioeconômica, não "efeito da escola".

## 5. Limitações

- **2024 sem vínculo perfil × nota:** Q2 restrita a 2019–2023; médias de 2024 incluem treineiros (~19,5% dos inscritos), o que torna a
  comparação 2023→2024 menos limpa.
- **Efeito de seleção:** médias descrevem quem compareceu; com participação variando de 45% a 73%, comparações entre anos misturam
  desempenho e composição.
- **Escola informada para só 16–36%** dos inscritos; Q5 vale para esse subconjunto.
- **População:** quebra de série 2021→2022 (projeção do Censo 2010 × Censo 2022) e 2023 interpolado; taxas de 2019–2021 ficam levemente
  subestimadas.
- **Associações, não causas:** nenhuma das análises isola efeitos causais.

## 6. Próximos passos (Parte 2)

1. **Decompor o efeito de seleção** da pandemia: reponderar as edições pelo perfil de 2019 (renda, rede, região, idade) e comparar
   médias padronizadas.
2. **Modelar a nota** (regressão multinível: candidato dentro de município dentro de UF) com renda, rede, escolaridade dos pais, internet e
   cor/raça, separando a contribuição de cada fator; incluir a "vantagem da privada" por UF como efeito aleatório.
3. **Prever o absenteísmo** a partir do perfil (classificação), útil para políticas de permanência na prova.
4. **2024:** acompanhar se o INEP volta a publicar uma chave entre `PARTICIPANTES` e `RESULTADOS`.
