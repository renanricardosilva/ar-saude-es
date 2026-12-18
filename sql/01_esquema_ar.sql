-- 01_esquema_ar.sql
-- Cria o esquema "ar" no banco ambiental_es, compartilhado com o chuva-es (ADR 0005).
-- Pré-requisito: o banco do chuva-es criado pelo sql/01_criar_tabelas.sql de lá.
-- Pode ser executado mais de uma vez: só cria o que ainda não existe.
SET client_encoding = 'UTF8';

DO $$
BEGIN
    IF to_regclass('public.dim_estacao') IS NULL OR to_regclass('public.dim_variavel') IS NULL THEN
        RAISE EXCEPTION 'Tabelas do chuva-es não encontradas. Rode antes o sql/01_criar_tabelas.sql do chuva-es.';
    END IF;
END
$$;

CREATE SCHEMA IF NOT EXISTS ar;
COMMENT ON SCHEMA ar IS 'Qualidade do ar (projeto ar-saude-es). Fatos próprios; estações, variáveis, fonte e municípios compartilhados com o chuva-es no esquema public.';

-- Fonte dos dados da RAMQAr, na dimensão compartilhada
INSERT INTO public.dim_fonte (sigla, nome, url) VALUES
    ('IEMA', 'Instituto Estadual de Meio Ambiente e Recursos Hídricos do Espírito Santo', 'https://iema.es.gov.br')
ON CONFLICT (sigla) DO UPDATE SET nome = EXCLUDED.nome, url = EXCLUDED.url;

-- Extensão da dim_estacao com o que é só do monitoramento do ar
CREATE TABLE IF NOT EXISTS ar.dim_estacao_ar (
    id_estacao        integer PRIMARY KEY REFERENCES public.dim_estacao (id_estacao),
    rede              text NOT NULL,
    regiao            text NOT NULL CHECK (regiao IN ('Grande Vitória', 'Sul')),
    id_api            smallint UNIQUE,
    nome_ramqar       text,
    fonte_coordenada  text NOT NULL CHECK (fonte_coordenada IN ('api_iqar', 'relatorio_anual_2024')),
    primeira_medicao  timestamptz,
    ultima_medicao    timestamptz
);
COMMENT ON TABLE ar.dim_estacao_ar IS 'Atributos das estações de qualidade do ar: rede, região, código na API e período com medições (primeira e última hora com valor válido, em UTC).';

-- Extensão da dim_variavel: código da silver, categoria e se a média precisa ser circular
CREATE TABLE IF NOT EXISTS ar.dim_variavel_ar (
    id_variavel  smallint PRIMARY KEY REFERENCES public.dim_variavel (id_variavel),
    parametro    text NOT NULL UNIQUE,
    categoria    text NOT NULL CHECK (categoria IN ('Qualidade do Ar', 'Meteorologia')),
    circular     boolean NOT NULL DEFAULT false
);
COMMENT ON TABLE ar.dim_variavel_ar IS 'Parâmetros da RAMQAr. parametro é o código da silver (ex.: MP10). circular = true: direção do vento, que não pode ser agregada por média aritmética.';

-- Manifesto de ingestão: uma linha por arquivo de origem carregado
CREATE TABLE IF NOT EXISTS ar.manifesto_ingestao (
    id_carga        integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fonte           text NOT NULL CHECK (fonte IN ('ramqar', 'api')),
    arquivo_origem  text NOT NULL,
    sha256          char(64) NOT NULL,
    hash_de         text NOT NULL CHECK (hash_de IN ('bronze', 'silver')),
    linhas          integer NOT NULL CHECK (linhas >= 0),
    inicio_utc      timestamptz,
    fim_utc         timestamptz,
    carregado_em    timestamptz NOT NULL DEFAULT now()
);
COMMENT ON TABLE ar.manifesto_ingestao IS 'Cada carga de um arquivo de origem: nome, SHA-256 (do original da bronze ou, sem ele, da silver), linhas e período.';
CREATE INDEX IF NOT EXISTS idx_manifesto_arquivo ON ar.manifesto_ingestao (fonte, arquivo_origem, sha256);

-- Medições horárias da qualidade do ar (contrato da silver, ADR 0002 e 0003)
CREATE TABLE IF NOT EXISTS ar.f_medicao_ar (
    id_estacao       integer          NOT NULL REFERENCES public.dim_estacao (id_estacao),
    id_variavel      smallint         NOT NULL REFERENCES public.dim_variavel (id_variavel),
    hora_inicio_utc  timestamptz      NOT NULL,
    valor_bruto      double precision,
    flag             text,
    classe_flag      char(1)          CHECK (classe_flag IN ('V', 'I', '?')),
    valor_validado   double precision,
    censurado        boolean          NOT NULL DEFAULT false,
    origem           text             NOT NULL CHECK (origem IN ('validado', 'preliminar')),
    id_carga         integer          NOT NULL REFERENCES ar.manifesto_ingestao (id_carga),
    PRIMARY KEY (id_estacao, id_variavel, hora_inicio_utc),
    CHECK (valor_validado IS NULL OR classe_flag = 'V')
);
COMMENT ON TABLE ar.f_medicao_ar IS 'Medições horárias da RAMQAr. hora_inicio_utc é o início da hora de medição. valor_validado só existe com flag válida; classe_flag nula = flag fora da legenda (inválida, ADR 0002).';
CREATE INDEX IF NOT EXISTS idx_medicao_ar_carga ON ar.f_medicao_ar (id_carga);

-- Leitura com os códigos e a data local (UTC−3 fixo, ADR 0003)
CREATE OR REPLACE VIEW ar.vw_medicao_ar AS
SELECT
    e.codigo                                               AS estacao,
    v.parametro,
    d.unidade,
    m.hora_inicio_utc,
    (m.hora_inicio_utc AT TIME ZONE 'UTC') - interval '3 hours'          AS hora_inicio_local,
    ((m.hora_inicio_utc AT TIME ZONE 'UTC') - interval '3 hours')::date  AS data_local,
    m.valor_bruto,
    m.flag,
    m.classe_flag,
    m.valor_validado,
    m.censurado,
    m.origem
FROM ar.f_medicao_ar AS m
JOIN public.dim_estacao  AS e USING (id_estacao)
JOIN ar.dim_variavel_ar  AS v USING (id_variavel)
JOIN public.dim_variavel AS d USING (id_variavel);
COMMENT ON VIEW ar.vw_medicao_ar IS 'Medições do ar com os códigos da estação e do parâmetro, e a hora e a data locais (UTC−3 fixo).';
