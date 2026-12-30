"""Monta a camada gold no banco ambiental_es, esquema ar (ADR 0009).

Passos: cria as tabelas (sql/03), carrega os padrões de qualidade do ar e as internações
por dia, contadas da silver, e recria as visões diárias (sql/04). Tudo numa transação:
se algo falhar, a gold anterior continua no lugar.

As internações vêm da silver publicada no Azure, lida para a memória (ADR 0011).

Uso: python -m src.database.gold           (depois da carga da RAMQAr; precisa de az login)
     python -m src.database.gold --local   (usa a silver de data/silver/internacao)
     python -m src.database.gold --azure   (monta no banco do Azure; ADR 0012)
"""
import argparse
import io
import logging
import sys
import time
from pathlib import Path

import pandas as pd
import psycopg

from src.database.conexao import conectar, conectar_azure
from src.nuvem import silver_azure
from src.nuvem.bronze_azure import cliente_do_conteiner

log = logging.getLogger(__name__)

RAIZ = Path(__file__).resolve().parents[2]
SQL = RAIZ / "sql"
PADROES = RAIZ / "data" / "referencia" / "padroes_qualidade_ar.csv"
SILVER_SIH = RAIZ / "data" / "silver" / "internacao"
CHAVE = ["data_internacao", "municipio_residencia", "grupo", "faixa_etaria", "eletiva"]
COLUNAS = CHAVE + ["mes_incompleto", "obito"]


def contar_por_dia(silver: pd.DataFrame) -> pd.DataFrame:
    """Internações e óbitos por dia e chave. Recusa linhas sem alguma parte da chave."""
    if silver[CHAVE].isna().any().any():
        raise ValueError("há internações sem data, município, causa, faixa etária ou caráter")
    contagem = (silver.assign(data_internacao=silver["data_internacao"].dt.date)
                .groupby(CHAVE)
                .agg(mes_incompleto=("mes_incompleto", "max"), internacoes=("obito", "size"), obitos=("obito", "sum"))
                .reset_index())
    return contagem[CHAVE + ["mes_incompleto", "internacoes", "obitos"]]


def ler_silver_sih(pasta: Path = SILVER_SIH) -> pd.DataFrame:
    partes = sorted(pasta.glob("ano=*/internacoes.parquet"))
    if not partes:
        raise FileNotFoundError(f"silver de internações não encontrada em {pasta}; rode python -m src.transform.sih")
    return pd.concat([pd.read_parquet(p, columns=COLUNAS, partitioning=None)
                      for p in partes], ignore_index=True)


def substituir(conn: psycopg.Connection, tabela: str, df: pd.DataFrame) -> None:
    """Troca todo o conteúdo da tabela pelo do DataFrame (colunas na mesma ordem)."""
    conn.execute(f"TRUNCATE {tabela}")
    buffer = io.StringIO()
    df.to_csv(buffer, index=False, header=False)
    with conn.cursor().copy(f"COPY {tabela} FROM STDIN (FORMAT csv)") as copy:
        copy.write(buffer.getvalue().encode("utf-8"))


def montar(conn: psycopg.Connection, silver_sih: pd.DataFrame, padroes: Path = PADROES) -> None:
    with conn.transaction():
        conn.execute((SQL / "03_gold_tabelas.sql").read_text(encoding="utf-8"))
        substituir(conn, "ar.padrao_qualidade_ar", pd.read_csv(padroes, dtype=str))
        substituir(conn, "ar.f_internacao_dia", contar_por_dia(silver_sih))
        conn.execute("ANALYZE ar.f_internacao_dia")
        conn.execute((SQL / "04_gold_visoes.sql").read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--local", action="store_true", help="lê a silver desta máquina, e não a do Azure")
    parser.add_argument("--azure", action="store_true", help="monta no banco do Azure, e não no do computador")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("azure").setLevel(logging.WARNING)
    inicio = time.monotonic()
    if args.local:
        silver = ler_silver_sih()
    else:
        silver, atual = silver_azure.ler_atual(cliente_do_conteiner(conteiner=silver_azure.CONTEINER), COLUNAS)
        log.info("silver do Azure: %s, impressão digital %s", atual["versao"], atual["impressao"][:16])
    with (conectar_azure if args.azure else conectar)() as conn:
        log.info("%s internações na silver; montando a gold (pode levar alguns minutos)", len(silver))
        montar(conn, silver)
        dias, de, ate, resp, circ, eletivas = conn.execute("""
            SELECT count(*), min(data), max(data), sum(respiratorias), sum(circulatorias),
                   sum(respiratorias_eletivas + circulatorias_eletivas) FROM ar.mv_gold_dia""").fetchone()
        log.info("mv_gold_dia: %s dias, de %s a %s", dias, de, ate)
        log.info("não eletivas: %s respiratórias e %s circulatórias; eletivas: %s", resp, circ, eletivas)
        for parametro, n, media, estacoes, acima in conn.execute("""
                SELECT r.parametro, count(*), round(avg(r.valor)::numeric, 2), round(avg(r.estacoes), 1),
                       sum(r.estacoes_acima)
                FROM ar.mv_gold_ar_regional_dia AS r
                WHERE r.data BETWEEN %s AND %s
                GROUP BY r.parametro ORDER BY r.parametro""", (de, ate)):
            log.info("%-6s %s dias com dado, média %s, %s estações por dia%s", parametro, n, media, estacoes,
                     "" if acima is None else f"; {acima} dias-estação acima do limite vigente")
    log.info("gold pronta em %.0f s", time.monotonic() - inicio)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
