-- 10 consultas analíticas sobre a Gold (Spark SQL). SQL padrão: o mesmo texto roda no PostgreSQL trocando o prefixo
-- `gold.` por `dw.` (supabase/consultas.sql). Cada consulta começa com o marcador `-- @Qnn`.
-- Convenção: médias de desempenho excluem treineiros (`treineiro IS NOT TRUE`; em 2024 o campo é desconhecido).
-- Flags da fato (presente_dia1, faltou_algum_dia, redacao_valida...) valem 0/1 e são aditivas; notas NÃO são.

-- @Q01 Como evoluiu a média de Matemática e de redação por região entre 2015 e 2024? (Q1 da Parte 1, série ampliada)
SELECT t.ano_edicao AS ano, g.regiao,
       AVG(f.nota_mt) AS media_mt,
       AVG(CASE WHEN f.redacao_valida = 1 THEN f.nota_redacao END) AS media_redacao,
       COUNT(*) AS inscritos
FROM gold.fato_inscricao f
JOIN gold.dim_tempo t     ON t.tempo_sk = f.tempo_sk
JOIN gold.dim_geografia g ON g.municipio_sk = f.municipio_prova_sk
JOIN gold.dim_perfil p    ON p.perfil_sk = f.perfil_sk
WHERE p.treineiro IS NOT TRUE
GROUP BY t.ano_edicao, g.regiao
ORDER BY t.ano_edicao, g.regiao;

-- @Q02 Quantos se inscreveram e qual a taxa de falta em cada edição, por período (pré, pandemia, pós)? (Q4, nova série)
SELECT t.ano_edicao AS ano, t.periodo, COUNT(*) AS inscritos,
       SUM(f.faltou_algum_dia) AS faltaram_algum_dia,
       AVG(f.faltou_algum_dia) AS taxa_falta
FROM gold.fato_inscricao f
JOIN gold.dim_tempo t ON t.tempo_sk = f.tempo_sk
GROUP BY t.ano_edicao, t.periodo
ORDER BY t.ano_edicao;

-- @Q03 Quanto renda e rede de ensino se associam à nota de Matemática? (Q2; só perfil vinculado, 2015–2023)
SELECT p.renda_faixa, e.rede_grupo, AVG(f.nota_mt) AS media_mt, COUNT(f.nota_mt) AS provas
FROM gold.fato_inscricao f
JOIN gold.dim_perfil p  ON p.perfil_sk = f.perfil_sk
JOIN gold.dim_escola e  ON e.escola_sk = f.escola_sk
WHERE p.perfil_vinculado AND p.treineiro IS NOT TRUE AND e.rede_grupo <> 'não informada'
GROUP BY p.renda_faixa, e.rede_grupo
ORDER BY p.renda_faixa, e.rede_grupo;

-- @Q04 Quais UFs tinham mais inscritos por 100 mil habitantes em 2024? (Q3; usa a agregada agg_uf_ano)
SELECT sigla_uf, regiao, inscritos, populacao, inscritos_100mil_hab
FROM gold.agg_uf_ano
WHERE ano = 2024
ORDER BY inscritos_100mil_hab DESC
LIMIT 10;

-- @Q05 O absenteísmo cai com a renda? Taxa de falta por faixa de renda (Q4; só perfil vinculado, 2015–2023)
SELECT p.renda_faixa, COUNT(*) AS inscritos, AVG(f.faltou_algum_dia) AS taxa_falta
FROM gold.fato_inscricao f
JOIN gold.dim_perfil p ON p.perfil_sk = f.perfil_sk
WHERE p.perfil_vinculado AND p.renda_faixa <> 'não respondeu'
GROUP BY p.renda_faixa
ORDER BY p.renda_faixa;

-- @Q06 Em quais UFs a vantagem da escola privada em Matemática é maior em 2023? (Q5)
SELECT g.sigla_uf,
       AVG(CASE WHEN e.rede_grupo = 'privada' THEN f.nota_mt END) AS media_privada,
       AVG(CASE WHEN e.rede_grupo = 'pública' THEN f.nota_mt END) AS media_publica,
       AVG(CASE WHEN e.rede_grupo = 'privada' THEN f.nota_mt END)
         - AVG(CASE WHEN e.rede_grupo = 'pública' THEN f.nota_mt END) AS vantagem_privada
FROM gold.fato_inscricao f
JOIN gold.dim_tempo t     ON t.tempo_sk = f.tempo_sk
JOIN gold.dim_geografia g ON g.municipio_sk = f.municipio_prova_sk
JOIN gold.dim_escola e    ON e.escola_sk = f.escola_sk
JOIN gold.dim_perfil p    ON p.perfil_sk = f.perfil_sk
WHERE t.ano_edicao = 2023 AND p.treineiro IS NOT TRUE AND e.rede_grupo <> 'não informada'
GROUP BY g.sigla_uf
ORDER BY vantagem_privada DESC;

-- @Q07 Nova: por que as redações são desclassificadas, e isso mudou ao longo dos anos? (% das redações de quem compareceu)
SELECT t.ano_edicao AS ano, pa.situacao_redacao, COUNT(*) AS redacoes,
       COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (PARTITION BY t.ano_edicao) AS pct_do_ano
FROM gold.fato_inscricao f
JOIN gold.dim_tempo t         ON t.tempo_sk = f.tempo_sk
JOIN gold.dim_participacao pa ON pa.participacao_sk = f.participacao_sk
WHERE pa.presenca_lc = 'presente' AND pa.situacao_redacao IS NOT NULL
GROUP BY t.ano_edicao, pa.situacao_redacao
ORDER BY t.ano_edicao, redacoes DESC;

-- @Q08 Nova: como se distribui a nota de Matemática (faixas de 100 pontos) entre rede pública e privada em 2019?
SELECT FLOOR(f.nota_mt / 100) * 100 AS faixa_mt, e.rede_grupo, COUNT(*) AS participantes
FROM gold.fato_inscricao f
JOIN gold.dim_tempo t  ON t.tempo_sk = f.tempo_sk
JOIN gold.dim_escola e ON e.escola_sk = f.escola_sk
JOIN gold.dim_perfil p ON p.perfil_sk = f.perfil_sk
WHERE t.ano_edicao = 2019 AND f.nota_mt IS NOT NULL AND p.treineiro IS NOT TRUE AND e.rede_grupo <> 'não informada'
GROUP BY FLOOR(f.nota_mt / 100) * 100, e.rede_grupo
ORDER BY faixa_mt, e.rede_grupo;

-- @Q09 Nova: quais municípios tiveram as maiores médias de redação em 2023 (mínimo de 1.000 presentes)? (agregada por município)
SELECT nome_municipio, sigla_uf, presentes_dia1, media_redacao, media_mt
FROM gold.agg_municipio_ano
WHERE ano = 2023 AND presentes_dia1 >= 1000
ORDER BY media_redacao DESC
LIMIT 10;

-- @Q10 Nova: a diferença de nota de Matemática entre homens e mulheres mudou entre 2015 e 2023? (perfil vinculado)
SELECT t.ano_edicao AS ano, p.sexo, AVG(f.nota_mt) AS media_mt, COUNT(f.nota_mt) AS provas
FROM gold.fato_inscricao f
JOIN gold.dim_tempo t  ON t.tempo_sk = f.tempo_sk
JOIN gold.dim_perfil p ON p.perfil_sk = f.perfil_sk
WHERE p.perfil_vinculado AND p.treineiro IS NOT TRUE
GROUP BY t.ano_edicao, p.sexo
ORDER BY t.ano_edicao, p.sexo;
