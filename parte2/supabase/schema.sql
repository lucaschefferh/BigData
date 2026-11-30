-- Esquema estrela do ENEM no Supabase (PostgreSQL), schema `dw`. Tipos enxutos: smallint/integer/numeric/date.
-- Dimensões completas; fato = recorte estratificado (1,5%); agregadas exatas da Gold completa.
-- Índices e visões materializadas ficam em indices.sql e views.sql (criados DEPOIS da carga, o que a acelera).
DROP SCHEMA IF EXISTS dw CASCADE;
CREATE SCHEMA dw;

CREATE TABLE dw.dim_tempo (
    tempo_sk       smallint PRIMARY KEY,
    ano_edicao     smallint NOT NULL,
    ano_aplicacao  smallint NOT NULL,
    mes_aplicacao  smallint NOT NULL,
    mes_ano_prova  varchar(7) NOT NULL,
    periodo        varchar(16) NOT NULL,
    data_aplicacao date NOT NULL              -- 1º dia do mês de aplicação
);

CREATE TABLE dw.dim_geografia (
    municipio_sk     integer PRIMARY KEY,     -- 0 = não informado
    codigo_municipio integer NOT NULL,
    nome_municipio   varchar(64) NOT NULL,
    codigo_uf        smallint,
    sigla_uf         varchar(2) NOT NULL,
    nome_uf          varchar(32) NOT NULL,
    regiao           varchar(16) NOT NULL
);

CREATE TABLE dw.dim_perfil (
    perfil_sk             integer PRIMARY KEY,
    faixa_etaria_grupo    varchar(16),
    sexo                  varchar(10),
    cor_raca              varchar(16),
    situacao_conclusao    varchar(32),
    treineiro             boolean,
    renda_letra           char(1),
    renda_faixa           varchar(16),
    renda_sm              numeric(5,2),
    internet_em_casa      boolean,
    computador_em_casa    boolean,
    escolaridade_mae      varchar(40),
    tipo_escola_declarada varchar(24),
    perfil_vinculado      boolean NOT NULL
);

CREATE TABLE dw.dim_escola (
    escola_sk          smallint PRIMARY KEY,
    rede_escola        varchar(16) NOT NULL,
    rede_grupo         varchar(16) NOT NULL,
    localizacao_escola varchar(8)
);

CREATE TABLE dw.dim_participacao (
    participacao_sk    smallint PRIMARY KEY,
    presenca_cn        varchar(10),
    presenca_ch        varchar(10),
    presenca_lc        varchar(10),
    presenca_mt        varchar(10),
    situacao_redacao   varchar(48),
    lingua_estrangeira varchar(10)
);

CREATE TABLE dw.fato_inscricao (
    ano                        smallint NOT NULL,
    tempo_sk                   smallint NOT NULL REFERENCES dw.dim_tempo,
    municipio_prova_sk         integer  NOT NULL REFERENCES dw.dim_geografia,
    municipio_escola_sk        integer  NOT NULL REFERENCES dw.dim_geografia,
    perfil_sk                  integer  NOT NULL REFERENCES dw.dim_perfil,
    escola_sk                  smallint NOT NULL REFERENCES dw.dim_escola,
    participacao_sk            smallint NOT NULL REFERENCES dw.dim_participacao,
    nota_cn                    numeric(5,1),
    nota_ch                    numeric(5,1),
    nota_lc                    numeric(5,1),
    nota_mt                    numeric(5,1),
    nota_redacao               smallint,
    comp1 smallint, comp2 smallint, comp3 smallint, comp4 smallint, comp5 smallint,
    presente_dia1              smallint,
    presente_dia2              smallint,
    faltou_algum_dia           smallint,
    branco_cn smallint, branco_ch smallint, branco_lc smallint, branco_mt smallint,
    redacao_valida             smallint,
    redacao_inconsistente      smallint,
    suspeita_duplicata         smallint,
    duplicata_aparente_ausente smallint
);

-- Agregadas exatas da Gold completa (54,6 mi de inscrições)
CREATE TABLE dw.agg_uf_ano (
    ano smallint, codigo_uf smallint, sigla_uf varchar(2), regiao varchar(16),
    inscritos bigint, presentes_dia1 bigint, taxa_falta_algum_dia double precision,
    media_mt double precision, media_redacao double precision, populacao bigint,
    inscritos_100mil_hab double precision,
    PRIMARY KEY (ano, sigla_uf)
);
CREATE TABLE dw.agg_municipio_ano (
    ano smallint, codigo_municipio integer, nome_municipio varchar(64), sigla_uf varchar(2),
    inscritos bigint, presentes_dia1 bigint, media_mt double precision, media_redacao double precision,
    populacao bigint, inscritos_100mil_hab double precision,
    PRIMARY KEY (ano, codigo_municipio)
);
CREATE TABLE dw.agg_renda_rede_uf_ano (
    ano smallint, sigla_uf varchar(2), rede_grupo varchar(16), renda_faixa varchar(16),
    inscritos bigint, presentes_dia1 bigint, taxa_falta_algum_dia double precision,
    media_mt double precision, media_redacao double precision
);
CREATE TABLE dw.agg_absenteismo_perfil (
    ano smallint, sexo varchar(10), cor_raca varchar(16), faixa_etaria_grupo varchar(16),
    renda_faixa varchar(16), inscritos bigint, faltaram_algum_dia bigint
);
