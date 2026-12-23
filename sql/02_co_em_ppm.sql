-- CO de µg/m³ para ppm, a unidade da Conama 506/2024 (ADR 0008).
-- Rodar uma vez, antes de carregar as planilhas do formato novo. Rodar de novo não faz nada:
-- só converte enquanto a variável ainda está em µg/m³. Tudo numa transação.
-- Fator: 1 ppm = 1145,6 µg/m³ a 25 °C e 760 mmHg. Sentinelas (99999 e -9999) não mudam.
\set ON_ERROR_STOP on
SET client_encoding = 'UTF8';
BEGIN;

UPDATE ar.f_medicao_ar AS f
SET valor_bruto = CASE WHEN f.valor_bruto IN (99999, -9999) THEN f.valor_bruto ELSE f.valor_bruto / 1145.6 END,
    valor_validado = f.valor_validado / 1145.6
FROM public.dim_variavel AS v
WHERE v.id_variavel = f.id_variavel AND v.codigo = 'co' AND v.unidade = 'µg/m³';

UPDATE public.dim_variavel SET unidade = 'ppm' WHERE codigo = 'co' AND unidade = 'µg/m³';

COMMIT;
