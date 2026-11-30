-- Visões materializadas equivalentes às agregadas da Gold, mas calculadas SOBRE O RECORTE (a fato carregada).
-- Servem para comparar o custo de materializar no próprio banco; os números da Gold completa estão nas tabelas agg_*.
CREATE MATERIALIZED VIEW dw.mv_uf_ano_amostra AS
SELECT f.ano, g.sigla_uf, g.regiao, COUNT(*) AS inscritos, SUM(f.presente_dia1) AS presentes_dia1,
       AVG(f.faltou_algum_dia) AS taxa_falta_algum_dia,
       AVG(CASE WHEN p.treineiro IS NOT TRUE THEN f.nota_mt END) AS media_mt,
       AVG(CASE WHEN p.treineiro IS NOT TRUE AND f.redacao_valida = 1 THEN f.nota_redacao END) AS media_redacao
FROM dw.fato_inscricao f
JOIN dw.dim_geografia g ON g.municipio_sk = f.municipio_prova_sk
JOIN dw.dim_perfil p    ON p.perfil_sk = f.perfil_sk
GROUP BY f.ano, g.sigla_uf, g.regiao;

CREATE MATERIALIZED VIEW dw.mv_renda_rede_amostra AS
SELECT f.ano, g.sigla_uf, e.rede_grupo, p.renda_faixa, COUNT(*) AS inscritos,
       AVG(f.faltou_algum_dia) AS taxa_falta_algum_dia, AVG(f.nota_mt) AS media_mt
FROM dw.fato_inscricao f
JOIN dw.dim_geografia g ON g.municipio_sk = f.municipio_prova_sk
JOIN dw.dim_perfil p    ON p.perfil_sk = f.perfil_sk
JOIN dw.dim_escola e    ON e.escola_sk = f.escola_sk
WHERE p.perfil_vinculado AND p.treineiro IS NOT TRUE
GROUP BY f.ano, g.sigla_uf, e.rede_grupo, p.renda_faixa;

CREATE MATERIALIZED VIEW dw.mv_absenteismo_amostra AS
SELECT f.ano, p.sexo, p.cor_raca, p.faixa_etaria_grupo, p.renda_faixa, COUNT(*) AS inscritos,
       SUM(f.faltou_algum_dia) AS faltaram_algum_dia
FROM dw.fato_inscricao f
JOIN dw.dim_perfil p ON p.perfil_sk = f.perfil_sk
WHERE p.perfil_vinculado
GROUP BY f.ano, p.sexo, p.cor_raca, p.faixa_etaria_grupo, p.renda_faixa;
