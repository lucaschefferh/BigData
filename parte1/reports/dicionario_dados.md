# Dicionário de dados — variáveis usadas

Gerado por `parte1/src/dicionario.py` a partir dos dicionários oficiais do INEP (2019–2024).
A lista completa, com os anos em que cada variável aparece, está em `dicionario_dados.csv`.

| Variável | Descrição | Tipo | Anos | Domínio |
|---|---|---|---|---|
| `CO_MUNICIPIO_PROVA` | Código do município da aplicação da prova | Numérica | 2019,2020,2021,2022,2023,2024 |  |
| `CO_UF_PROVA` | Código da Unidade da Federação da aplicação da prova | Alfanumérica | 2019,2020,2021,2022,2023,2024 |  |
| `IN_TREINEIRO` | Indica se o inscrito fez a prova com intuito de apenas treinar seus conhecimentos | Numérica | 2019,2020,2021,2022,2023,2024 | 1 = Sim; 0 = Não |
| `NU_ANO` | Ano do Enem | Numérica | 2019,2020,2021,2022,2023,2024 |  |
| `NU_NOTA_CH` | Nota da prova de Ciências Humanas | Numérica | 2019,2020,2021,2022,2023,2024 | 0 a 1000 |
| `NU_NOTA_CN` | Nota da prova de Ciências da Natureza | Numérica | 2019,2020,2021,2022,2023,2024 | 0 a 1000 |
| `NU_NOTA_COMP1` | Nota da competência 1 - Demonstrar domínio da modalidade escrita formal da Língua Portuguesa. | Numérica | 2019,2020,2021,2022,2023,2024 | 0 a 200 |
| `NU_NOTA_COMP2` | Nota da competência 2 - Compreender a proposta de redação e aplicar conceitos das várias áreas de conhecimento para desenvolver o tema, dentro dos limites estruturais do texto dissertativo-argumentativo em prosa. | Numérica | 2019,2020,2021,2022,2023,2024 | 0 a 200 |
| `NU_NOTA_COMP3` | Nota da competência 3 - Selecionar, relacionar, organizar e interpretar informações, fatos, opiniões e argumentos em defesa de um ponto de vista. | Numérica | 2019,2020,2021,2022,2023,2024 | 0 a 200 |
| `NU_NOTA_COMP4` | Nota da competência 4 - Demonstrar conhecimento dos mecanismos linguísticos necessários para a construção da argumentação. | Numérica | 2019,2020,2021,2022,2023,2024 | 0 a 200 |
| `NU_NOTA_COMP5` | Nota da competência 5 - Elaborar proposta de intervenção para o problema abordado, respeitando os direitos humanos. | Numérica | 2019,2020,2021,2022,2023,2024 | 0 a 200 |
| `NU_NOTA_LC` | Nota da prova de Linguagens e Códigos | Numérica | 2019,2020,2021,2022,2023,2024 | 0 a 1000 |
| `NU_NOTA_MT` | Nota da prova de Matemática | Numérica | 2019,2020,2021,2022,2023,2024 | 0 a 1000 |
| `NU_NOTA_REDACAO` | Nota da prova de redação | Numérica | 2019,2020,2021,2022,2023,2024 | 0 a 1000 |
| `Q001` | Até que série seu pai, ou o homem responsável por você, estudou? | Alfanumérica | 2019,2020,2021,2022,2023,2024 | A = Nunca estudou.; B = Não completou a 4ª série/5º ano do Ensino Fundamental.; C = Completou a 4ª série/5º ano, mas não completou a 8ª série/9º ano do Ensino Fundamental.; D = Completou a 8ª série/9º ano do Ensino Fundamental, mas não completou o Ensino Médio.; E = Completou o Ensino Médio, mas … |
| `Q002` | Até que série sua mãe, ou a mulher responsável por você, estudou? | Alfanumérica | 2019,2020,2021,2022,2023,2024 | A = Nunca estudou.; B = Não completou a 4ª série/5º ano do Ensino Fundamental.; C = Completou a 4ª série/5º ano, mas não completou a 8ª série/9º ano do Ensino Fundamental.; D = Completou a 8ª série/9º ano do Ensino Fundamental, mas não completou o Ensino Médio.; E = Completou o Ensino Médio, mas … |
| `Q006` | Você possui renda? | Alfanumérica | 2019,2020,2021,2022,2023,2024 | A = Não; B = Sim |
| `Q007` | Qual é a renda mensal de sua família? (Considere a sua renda com a das pessoas que moram com você.) | Alfanumérica | 2019,2020,2021,2022,2023,2024 | A = Nenhuma Renda; B = Até R$ 1.412,00.; C = De R$ 1.412,01 até R$ 2.118,00.; D = De R$ 2.118,01 até R$ 2.824,00.; E = De R$ 2.824,01 até R$ 3.530,00.; F = De R$ 3.530,01 até R$ 4.236,00.; G = De R$ 4.236,01 até R$ 5.648,00.; H = De R$ 5.648,01 até R$ 7.060,00.; I = De R$ 7.060,01 até R$ 8.472,00… |
| `Q020` | Em sua casa, existe acesso à internet por rede wi-fi? | Alfanumérica | 2019,2020,2021,2022,2023,2024 | A = Não.; B = Sim. |
| `Q021` | Em sua casa, existe computador/notebook? | Alfanumérica | 2019,2020,2021,2022,2023,2024 | A = Não.; B = Sim, um.; C = Sim, dois.; D = Sim, três.; E = Sim, quatro ou mais. |
| `Q023` | Em que tipo de escola você frequentou ou frequenta o Ensino Médio? | Alfanumérica | 2019,2020,2021,2022,2023,2024 | A = Somente em escola pública.; B = Parte em escola pública e parte em escola privada sem bolsa de estudo integral.; C = Parte em escola pública e parte em escola privada com bolsa de estudo integral; D = Somente em escola privada sem bolsa de estudo integral; E = Somente em escola privada com bo… |
| `Q024` | Na sua residência tem computador? | Alfanumérica | 2019,2020,2021,2022,2023 | A = Não.; B = Sim, um.; C = Sim, dois.; D = Sim, três.; E = Sim, quatro ou mais. |
| `Q025` | Na sua residência tem acesso à Internet? | Alfanumérica | 2019,2020,2021,2022,2023 | A = Não.; B = Sim. |
| `SG_UF_PROVA` | Sigla da Unidade da Federação da aplicação da prova | Alfanumérica | 2019,2020,2021,2022,2023,2024 |  |
| `TP_COR_RACA` | Cor/raça | Numérica | 2019,2020,2021,2022,2023,2024 | 0 = Não declarado; 1 = Branca; 2 = Preta; 3 = Parda; 4 = Amarela; 5 = Indígena; 6 = Não dispõe da informação |
| `TP_DEPENDENCIA_ADM_ESC` | Dependência administrativa (Escola) | Numérica | 2019,2020,2021,2022,2023,2024 | 1 = Federal; 2 = Estadual; 3 = Municipal; 4 = Privada |
| `TP_ESCOLA` | Tipo de escola do Ensino Médio | Numérica | 2019,2020,2021,2022,2023 | 1 = Não Respondeu; 2 = Pública; 3 = Privada |
| `TP_FAIXA_ETARIA` | Faixa etária | Numérica | 2019,2020,2021,2022,2023,2024 | 1 = Menor de 17 anos; 2 = 17 anos; 3 = 18 anos; 4 = 19 anos; 5 = 20 anos; 6 = 21 anos; 7 = 22 anos; 8 = 23 anos; 9 = 24 anos; 10 = 25 anos; 11 = Entre 26 e 30 anos; 12 = Entre 31 e 35 anos; 13 = Entre 36 e 40 anos; 14 = Entre 41 e 45 anos; 15 = Entre 46 e 50 anos; 16 = Entre 51 e 55 anos; 17 = En… |
| `TP_LINGUA` | Língua Estrangeira | Numérica | 2019,2020,2021,2022,2023,2024 | 0 = Inglês; 1 = Espanhol |
| `TP_LOCALIZACAO_ESC` | Localização (Escola) | Numérica | 2019,2020,2021,2022,2023,2024 | 1 = Urbana; 2 = Rural |
| `TP_PRESENCA_CH` | Presença na prova objetiva de Ciências Humanas | Numérica | 2019,2020,2021,2022,2023,2024 | 0 = Faltou à prova; 1 = Presente na prova; 2 = Eliminado na prova |
| `TP_PRESENCA_CN` | Presença na prova objetiva de Ciências da Natureza | Numérica | 2019,2020,2021,2022,2023,2024 | 0 = Faltou à prova; 1 = Presente na prova; 2 = Eliminado na prova |
| `TP_PRESENCA_LC` | Presença na prova objetiva de Linguagens e Códigos | Numérica | 2019,2020,2021,2022,2023,2024 | 0 = Faltou à prova; 1 = Presente na prova; 2 = Eliminado na prova |
| `TP_PRESENCA_MT` | Presença na prova objetiva de Matemática | Numérica | 2019,2020,2021,2022,2023,2024 | 0 = Faltou à prova; 1 = Presente na prova; 2 = Eliminado na prova |
| `TP_SEXO` | Sexo | Alfanumérica | 2019,2020,2021,2022,2023,2024 | M = Masculino; F = Feminino |
| `TP_STATUS_REDACAO` | Situação da redação do participante | Numérica | 2019,2020,2021,2022,2023,2024 | 1 = Sem problemas; 2 = Anulada; 3 = Cópia Texto Motivador; 4 = Em Branco; 6 = Fuga ao tema; 7 = Não atendimento ao tipo textual; 8 = Texto insuficiente; 9 = Parte desconectada |
| `TP_ST_CONCLUSAO` | Situação de conclusão do Ensino Médio | Numérica | 2019,2020,2021,2022,2023,2024 | 1 = Já concluí o Ensino Médio; 2 = Estou cursando e concluirei o Ensino Médio em 2024; 3 = Estou cursando e concluirei o Ensino Médio após 2024; 4 = Não concluí e não estou cursando o Ensino Médio |

## Harmonização do questionário (2024)

Em 2024 o INEP renumerou o questionário socioeconômico: a mesma pergunta mudou de
código. Além disso, perfil/questionário (`PARTICIPANTES`) e notas (`RESULTADOS`) vêm
em arquivos sem chave em comum, então em 2024 o questionário não pode ser cruzado
com as notas por candidato.

| Conceito | 2019–2023 | 2024 |
|---|---|---|
| Renda mensal familiar (faixas em salários mínimos, letras A–Q) | `Q006` | `Q007` |
| Computador em casa (A = não; B–E = um a quatro ou mais) | `Q024` | `Q021` |
| Acesso à internet em casa (A = não; B = sim; 2024: wi-fi) | `Q025` | `Q020` |
| Escolaridade do pai | `Q001` | `Q001` |
| Escolaridade da mãe | `Q002` | `Q002` |
| Tipo de escola no ensino médio | `TP_ESCOLA` | `Q023 (participantes)` |
