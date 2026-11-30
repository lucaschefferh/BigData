-- Índices da fato: um por chave estrangeira usada em junções/filtros + um composto para o filtro mais comum (ano, UF).
CREATE INDEX ix_fato_ano_municipio  ON dw.fato_inscricao (ano, municipio_prova_sk);
CREATE INDEX ix_fato_tempo          ON dw.fato_inscricao (tempo_sk);
CREATE INDEX ix_fato_perfil         ON dw.fato_inscricao (perfil_sk);
CREATE INDEX ix_fato_escola         ON dw.fato_inscricao (escola_sk);
CREATE INDEX ix_fato_participacao   ON dw.fato_inscricao (participacao_sk);
CREATE INDEX ix_fato_mun_escola     ON dw.fato_inscricao (municipio_escola_sk);
-- Colunas mais filtradas nas dimensões
CREATE INDEX ix_geo_uf              ON dw.dim_geografia (sigla_uf);
CREATE INDEX ix_geo_codigo          ON dw.dim_geografia (codigo_municipio);
CREATE INDEX ix_perfil_renda        ON dw.dim_perfil (renda_faixa);
CREATE INDEX ix_agg_renda_ano_uf    ON dw.agg_renda_rede_uf_ano (ano, sigla_uf);
CREATE INDEX ix_agg_abs_ano         ON dw.agg_absenteismo_perfil (ano);
