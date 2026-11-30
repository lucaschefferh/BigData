# Log de limpeza

Gerado por `parte1/src/limpeza.py`. Nenhuma inscrição é removida da silver (26,011,116 linhas antes e depois); as decisões anulam valores impossíveis ou criam indicadores.

| # | Problema | Decisão | Justificativa | Linhas afetadas |
|---|---|---|---|---|
| 1 | Nomes em maiúsculas com prefixos do INEP; tudo armazenado como texto | Renomear para snake_case sem acentos e tipar (SMALLINT/TINYINT/INTEGER/FLOAT/BOOLEAN) | Padroniza a base e reduz memória; códigos viram rótulos legíveis | 26,011,116 |
| 2 | Colunas pesadas sem uso nas perguntas (TX_RESPOSTAS_*, TX_GABARITO_*, CO_PROVA_*, NU_INSCRICAO) | Não levar para a silver; manter só o indicador de prova em branco derivado delas | Ocupam ~80% do espaço comprimido e não respondem nenhuma pergunta | 26,011,116 |
| 3 | 2024: perfil e notas em arquivos sem chave em comum | Silver com duas tabelas (resultados e participantes); perfil de 2024 nulo em resultados (perfil_vinculado = false) | Unir por posição seria tentar desfazer a anonimização do INEP | 4,332,944 |
| 4 | 2024: questionário renumerado (renda Q006→Q007, internet Q025→Q020, computador Q024→Q021) | Harmonizar para nomes conceituais: renda_*, internet_em_casa, computador_em_casa | Mesma pergunta e mesmas categorias (verificado nos dicionários) | 4,332,944 |
| 5 | Cor/raça: código 6 ('Não dispõe da informação') só existe a partir de 2021 | Unir 0 e 6 em 'não declarado' | Mantém a categoria comparável entre os anos | 5 |
| 6 | Notas ausentes (faltou ou eliminado) — ausência estrutural | Manter nulas; criar presenca_*, presente_dia1/2 e faltou_algum_dia; nunca imputar | Não é dado perdido: a prova não foi feita. Imputar criaria notas inexistentes | 9,469,238 |
| 7 | Nota 0 em prova objetiva = cartão de respostas em branco (pico em CN/2023) | Nota passa a nula e branco_* = true | Nota 0 da TRI não é comparável às demais (mínimo real ≈ 300); viesaria médias para baixo | 53,386 |
| 8 | Redação desclassificada (anulada, em branco, fuga ao tema…) recebe nota 0 | Manter a nota 0 e criar redacao_valida; médias de redação só com válidas | Separa desclassificação de desempenho; a taxa de desclassificação é analisável à parte | 720,398 |
| 9 | Redação com competências fora do domínio ou nota ≠ soma das competências; presente sem situação | Anular nota e competências (redacao_inconsistente = true) | Valores impossíveis segundo o dicionário; volume desprezível | 2 |
| 10 | Treineiros (fazem a prova só para treinar) misturados aos demais | Marcar (treineiro = true) e excluir das análises de desempenho 2019–2023 | Perfil e motivação diferentes; viesam médias | 2,744,081 |
| 11 | 2024: treineiro e perfil indisponíveis junto das notas | treineiro = nulo em resultados 2024; declarar como limitação | Sem chave entre PARTICIPANTES e RESULTADOS | 4,332,944 |
| 12 | Dados da escola ausentes para 64–84% dos inscritos | Categoria própria 'não informada' em rede_escola/rede_grupo; Q5 restrita a quem informou | Só quem declara a escola (em geral concluintes) tem esse dado; imputar seria arbitrário | 19,669,107 |
| 13 | Linhas idênticas (exceto ID) entre ausentes | Manter; marcar duplicata_aparente_ausente | IDs distintos; coincidem por terem quase todas as colunas vazias | 1,192,822 |
| 14 | Linhas idênticas (exceto ID) entre presentes | Manter; marcar suspeita_duplicata | Coincidência improvável mas possível; remover sem confirmação poderia apagar pessoas reais | 264 |
| 15 | 2020: inscritos sem questionário socioeconômico | Manter como 'não respondeu' nas variáveis de perfil | Ausência concentrada num ano; não há como recuperar | 95,968 |
| 16 | Integração com IBGE (municípios e população) | Join por código IBGE de 7 dígitos (município) e 2 dígitos (UF) × ano; ver reports/integracao.csv | Necessário para região, taxas por 100 mil e mapa | 0 |
| 17 | População: sem estimativa do IBGE para 2022 e 2023 | 2022 = Censo; 2023 = interpolação linear 2022–2024 (coluna fonte_pop) | Única forma de ter denominador anual; quebra de série 2021→2022 declarada como limitação | 54 |
