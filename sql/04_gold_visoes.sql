-- 04_gold_visoes.sql
-- Camada gold: séries diárias da Grande Vitória (ADR 0009). Recria tudo a cada execução.
-- Quem executa é o python -m src.database.gold, depois de carregar as tabelas do 03.

-- Da última para a primeira. Sem CASCADE: se algo de fora depender delas, a execução para e avisa.
DROP VIEW IF EXISTS ar.vw_gold_defasagem;
DROP MATERIALIZED VIEW IF EXISTS ar.mv_gold_dia;
DROP VIEW IF EXISTS ar.vw_gold_internacao_dia;
DROP MATERIALIZED VIEW IF EXISTS ar.mv_gold_ar_regional_dia;
DROP VIEW IF EXISTS ar.vw_gold_ar_estacao_dia;
DROP MATERIALIZED VIEW IF EXISTS ar.mv_ar_estacao_dia;
DROP VIEW IF EXISTS ar.vw_municipio_gv;

-- Recorte da gold: os quatro municípios com estação (decisão do PO, 23/12/2026)
CREATE VIEW ar.vw_municipio_gv AS
SELECT * FROM (VALUES ('320530', 'Vitória'), ('320500', 'Serra'), ('320520', 'Vila Velha'), ('320130', 'Cariacica'))
    AS m (municipio, nome);

-- 1. Um valor por estação, parâmetro e dia local, na média que o padrão usa:
--    NO2: maior média de 1 h; O3 e CO: maior média móvel de 8 h; os demais: média de 24 h.
--    Só há valor com pelo menos 16 das 24 horas válidas; a janela de 8 h pede 6 horas válidas
--    e pertence ao dia da sua última hora.
CREATE MATERIALIZED VIEW ar.mv_ar_estacao_dia AS
WITH horas AS (
    SELECT m.id_estacao, v.parametro, m.hora_inicio_utc, m.valor_validado AS valor,
           ((m.hora_inicio_utc AT TIME ZONE 'UTC') - interval '3 hours')::date AS data_local
    FROM ar.f_medicao_ar AS m
    JOIN ar.dim_variavel_ar AS v USING (id_variavel)
    WHERE m.valor_validado IS NOT NULL
      AND v.parametro IN ('MP10', 'MP2_5', 'PTS', 'SO2', 'NO2', 'O3', 'CO', 'TEMP', 'UR', 'VV_ESC')
),
moveis AS (
    SELECT id_estacao, parametro, data_local,
           avg(valor) OVER j AS media_8h, count(*) OVER j AS horas_8h
    FROM horas
    WHERE parametro IN ('O3', 'CO')
    WINDOW j AS (PARTITION BY id_estacao, parametro ORDER BY hora_inicio_utc
                 RANGE BETWEEN interval '7 hours' PRECEDING AND CURRENT ROW)
),
maximas_8h AS (
    SELECT id_estacao, parametro, data_local, max(media_8h) AS maxima_8h
    FROM moveis WHERE horas_8h >= 6
    GROUP BY id_estacao, parametro, data_local
),
dias AS (
    SELECT id_estacao, parametro, data_local, count(*) AS horas_validas, avg(valor) AS media_24h, max(valor) AS maxima_1h
    FROM horas
    GROUP BY id_estacao, parametro, data_local
)
SELECT d.id_estacao, d.parametro, d.data_local, d.horas_validas::smallint AS horas_validas,
       CASE d.parametro WHEN 'NO2' THEN '1h' WHEN 'O3' THEN '8h' WHEN 'CO' THEN '8h' ELSE '24h' END AS media,
       CASE WHEN d.horas_validas >= 16 THEN
           CASE d.parametro WHEN 'NO2' THEN d.maxima_1h WHEN 'O3' THEN x.maxima_8h WHEN 'CO' THEN x.maxima_8h
                            ELSE d.media_24h END
       END AS valor
FROM dias AS d
LEFT JOIN maximas_8h AS x USING (id_estacao, parametro, data_local);
CREATE UNIQUE INDEX ON ar.mv_ar_estacao_dia (id_estacao, parametro, data_local);
COMMENT ON MATERIALIZED VIEW ar.mv_ar_estacao_dia IS 'Valor diário por estação e parâmetro, na média que o padrão usa. valor nulo = menos de 16 horas válidas no dia.';

-- 2. A mesma série com o limite vigente na data. Havendo dois (PTS), vale o mais restritivo.
CREATE VIEW ar.vw_gold_ar_estacao_dia AS
SELECT e.codigo AS estacao, e.nome, a.regiao, s.parametro, d.unidade, s.data_local AS data, s.media,
       s.horas_validas, s.valor, p.valor AS limite, p.norma AS limite_norma, p.etapa AS limite_etapa,
       s.valor > p.valor AS acima_do_limite
FROM ar.mv_ar_estacao_dia AS s
JOIN public.dim_estacao  AS e USING (id_estacao)
JOIN ar.dim_estacao_ar   AS a USING (id_estacao)
JOIN ar.dim_variavel_ar  AS v USING (parametro)
JOIN public.dim_variavel AS d USING (id_variavel)
LEFT JOIN LATERAL (
    SELECT q.valor, q.norma, q.etapa FROM ar.padrao_qualidade_ar AS q
    WHERE q.parametro = s.parametro AND q.media = s.media
      AND s.data_local >= q.inicio AND (q.fim IS NULL OR s.data_local <= q.fim)
    ORDER BY q.valor LIMIT 1
) AS p ON true;
COMMENT ON VIEW ar.vw_gold_ar_estacao_dia IS 'Série diária por estação, com o limite vigente na data. É nesta série que se verifica ultrapassagem. Antes de 09/07/2024, limite nulo (padrões anteriores não cadastrados).';

-- 3. Média entre as estações da Grande Vitória
CREATE MATERIALIZED VIEW ar.mv_gold_ar_regional_dia AS
SELECT data, parametro, unidade, media,
       avg(valor)                                   AS valor,
       count(valor)::smallint                       AS estacoes,
       max(valor)                                   AS maior_estacao,
       limite, limite_norma, limite_etapa,
       CASE WHEN limite IS NOT NULL THEN count(*) FILTER (WHERE acima_do_limite) END::smallint AS estacoes_acima
FROM ar.vw_gold_ar_estacao_dia
WHERE regiao = 'Grande Vitória' AND valor IS NOT NULL
GROUP BY data, parametro, unidade, media, limite, limite_norma, limite_etapa;
CREATE UNIQUE INDEX ON ar.mv_gold_ar_regional_dia (parametro, data);
COMMENT ON MATERIALIZED VIEW ar.mv_gold_ar_regional_dia IS 'Média diária entre as estações da Grande Vitória com dado válido, quantas entraram e quantas passaram do limite vigente. A média regional serve à análise de saúde; o limite vale por estação.';

-- 4. Internações por dia, causa e faixa etária, com zeros nos dias sem caso
CREATE VIEW ar.vw_gold_internacao_dia AS
WITH periodo AS (
    SELECT min(data_internacao) AS inicio, max(data_internacao) AS fim
    FROM ar.f_internacao_dia WHERE NOT mes_incompleto
),
grade AS (
    SELECT dia::date AS data, g.grupo, f.faixa_etaria, f.ordem
    FROM periodo, generate_series(inicio::timestamp, fim::timestamp, interval '1 day') AS dia,
         (VALUES ('respiratoria'), ('circulatoria')) AS g (grupo),
         (VALUES ('<1', 1), ('1-4', 2), ('5-9', 3), ('10-19', 4), ('20-39', 5), ('40-59', 6),
                 ('60-69', 7), ('70-79', 8), ('80+', 9)) AS f (faixa_etaria, ordem)
)
SELECT g.data, g.grupo, g.faixa_etaria, g.ordem AS ordem_faixa,
       coalesce(sum(i.internacoes) FILTER (WHERE NOT i.eletiva), 0)::integer AS nao_eletivas,
       coalesce(sum(i.internacoes) FILTER (WHERE i.eletiva), 0)::integer     AS eletivas
FROM grade AS g
LEFT JOIN (
    SELECT * FROM ar.f_internacao_dia
    WHERE municipio_residencia IN (SELECT municipio FROM ar.vw_municipio_gv)
) AS i ON i.data_internacao = g.data AND i.grupo = g.grupo AND i.faixa_etaria = g.faixa_etaria
GROUP BY g.data, g.grupo, g.faixa_etaria, g.ordem;
COMMENT ON VIEW ar.vw_gold_internacao_dia IS 'Internações do SUS de residentes em Vitória, Serra, Vila Velha e Cariacica, por dia, causa e faixa etária. Só meses completos; 0 = nenhum caso no dia.';

-- 5. A junção: uma linha por dia, sem buraco no calendário
CREATE MATERIALIZED VIEW ar.mv_gold_dia AS
WITH saude AS (
    SELECT data,
           sum(nao_eletivas) FILTER (WHERE grupo = 'respiratoria')::integer AS respiratorias,
           sum(nao_eletivas) FILTER (WHERE grupo = 'circulatoria')::integer AS circulatorias,
           sum(eletivas)     FILTER (WHERE grupo = 'respiratoria')::integer AS respiratorias_eletivas,
           sum(eletivas)     FILTER (WHERE grupo = 'circulatoria')::integer AS circulatorias_eletivas
    FROM ar.vw_gold_internacao_dia GROUP BY data
),
ar_dia AS (
    SELECT data,
           max(valor) FILTER (WHERE parametro = 'MP10')  AS mp10,  max(estacoes) FILTER (WHERE parametro = 'MP10')  AS mp10_estacoes,
           max(valor) FILTER (WHERE parametro = 'MP2_5') AS mp2_5, max(estacoes) FILTER (WHERE parametro = 'MP2_5') AS mp2_5_estacoes,
           max(valor) FILTER (WHERE parametro = 'PTS')   AS pts,   max(estacoes) FILTER (WHERE parametro = 'PTS')   AS pts_estacoes,
           max(valor) FILTER (WHERE parametro = 'SO2')   AS so2,   max(estacoes) FILTER (WHERE parametro = 'SO2')   AS so2_estacoes,
           max(valor) FILTER (WHERE parametro = 'NO2')   AS no2,   max(estacoes) FILTER (WHERE parametro = 'NO2')   AS no2_estacoes,
           max(valor) FILTER (WHERE parametro = 'O3')    AS o3,    max(estacoes) FILTER (WHERE parametro = 'O3')    AS o3_estacoes,
           max(valor) FILTER (WHERE parametro = 'CO')    AS co,    max(estacoes) FILTER (WHERE parametro = 'CO')    AS co_estacoes,
           max(valor) FILTER (WHERE parametro = 'TEMP')   AS temperatura,
           max(valor) FILTER (WHERE parametro = 'UR')     AS umidade,
           max(valor) FILTER (WHERE parametro = 'VV_ESC') AS vento
    FROM ar.mv_gold_ar_regional_dia GROUP BY data
)
SELECT s.data, extract(isodow FROM s.data)::smallint AS dia_semana,
       s.respiratorias, s.circulatorias, s.respiratorias_eletivas, s.circulatorias_eletivas,
       a.mp10, a.mp10_estacoes, a.mp2_5, a.mp2_5_estacoes, a.pts, a.pts_estacoes, a.so2, a.so2_estacoes,
       a.no2, a.no2_estacoes, a.o3, a.o3_estacoes, a.co, a.co_estacoes, a.temperatura, a.umidade, a.vento
FROM saude AS s
LEFT JOIN ar_dia AS a USING (data);
CREATE UNIQUE INDEX ON ar.mv_gold_dia (data);
COMMENT ON MATERIALIZED VIEW ar.mv_gold_dia IS 'Uma linha por dia: internações não eletivas (e eletivas à parte) e poluição média na Grande Vitória. Calendário sem buracos; poluente nulo = nenhuma estação com dado suficiente.';

-- 6. Formato longo com defasagens de 0 a 7 dias. O calendário é completo, então lag(n) = n dias antes.
CREATE VIEW ar.vw_gold_defasagem AS
SELECT p.poluente, g.data, g.dia_semana, g.respiratorias, g.circulatorias, g.temperatura, g.umidade,
       p.valor AS lag0, lag(p.valor, 1) OVER w AS lag1, lag(p.valor, 2) OVER w AS lag2, lag(p.valor, 3) OVER w AS lag3,
       lag(p.valor, 4) OVER w AS lag4, lag(p.valor, 5) OVER w AS lag5, lag(p.valor, 6) OVER w AS lag6,
       lag(p.valor, 7) OVER w AS lag7
FROM ar.mv_gold_dia AS g
CROSS JOIN LATERAL (VALUES ('MP10', g.mp10), ('MP2_5', g.mp2_5), ('PTS', g.pts), ('SO2', g.so2),
                           ('NO2', g.no2), ('O3', g.o3), ('CO', g.co)) AS p (poluente, valor)
WINDOW w AS (PARTITION BY p.poluente ORDER BY g.data);
COMMENT ON VIEW ar.vw_gold_defasagem IS 'Internações do dia e o poluente no mesmo dia (lag0) e de 1 a 7 dias antes.';
