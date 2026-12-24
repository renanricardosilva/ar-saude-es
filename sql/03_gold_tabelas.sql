-- 03_gold_tabelas.sql
-- Tabelas que alimentam a camada gold (ADR 0009). Pode ser executado mais de uma vez.
-- Quem carrega é o python -m src.database.gold.

CREATE TABLE IF NOT EXISTS ar.padrao_qualidade_ar (
    norma        text NOT NULL,
    parametro    text NOT NULL,
    media        text NOT NULL,
    estatistica  text NOT NULL,
    etapa        text NOT NULL,
    valor        double precision NOT NULL,
    unidade      text NOT NULL,
    inicio       date,
    fim          date,
    observacao   text,
    PRIMARY KEY (norma, parametro, media, etapa)
);
COMMENT ON TABLE ar.padrao_qualidade_ar IS 'Padrões de qualidade do ar por etapa e vigência, copiados de data/referencia/padroes_qualidade_ar.csv (ADR 0008). inicio nulo = sem data definida.';

CREATE TABLE IF NOT EXISTS ar.f_internacao_dia (
    data_internacao       date    NOT NULL,
    municipio_residencia  char(6) NOT NULL,
    grupo                 text    NOT NULL CHECK (grupo IN ('respiratoria', 'circulatoria')),
    faixa_etaria          text    NOT NULL,
    eletiva               boolean NOT NULL,
    mes_incompleto        boolean NOT NULL,
    internacoes           integer NOT NULL CHECK (internacoes > 0),
    obitos                integer NOT NULL CHECK (obitos BETWEEN 0 AND internacoes),
    PRIMARY KEY (data_internacao, municipio_residencia, grupo, faixa_etaria, eletiva)
);
COMMENT ON TABLE ar.f_internacao_dia IS 'Internações do SUS por dia, município de residência (IBGE, 6 dígitos), causa, faixa etária e caráter, contadas da silver (ADR 0007). Só há linhas com pelo menos uma internação.';
