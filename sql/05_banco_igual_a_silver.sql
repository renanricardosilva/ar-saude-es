-- 05_banco_igual_a_silver.sql
-- Faz a carga perceber mudanças de regra e o banco recusar códigos de falha (#78).
-- Quem executa é o python -m src.database.carga_ramqar, no início. Pode rodar de novo sem efeito.

-- Impressão digital do conteúdo carregado. O sha256 é o da planilha original: ele não muda quando a
-- regra de leitura muda, e por isso não basta para saber se o banco está em dia com a silver.
ALTER TABLE ar.manifesto_ingestao ADD COLUMN IF NOT EXISTS sha256_conteudo char(64);
COMMENT ON COLUMN ar.manifesto_ingestao.sha256_conteudo IS 'SHA-256 das linhas da silver gravadas nesta carga. Nulo nas cargas anteriores a 30/12/2026.';

-- 99999 e -9999 são códigos de falha do equipamento (ADR 0002). NOT VALID: vale já para o que for
-- gravado; as linhas antigas são conferidas pela carga, depois de corrigidas.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'f_medicao_ar_sem_codigo_de_falha') THEN
        ALTER TABLE ar.f_medicao_ar ADD CONSTRAINT f_medicao_ar_sem_codigo_de_falha
            CHECK (valor_validado NOT IN (99999, -9999)) NOT VALID;
    END IF;
END
$$;
