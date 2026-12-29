"""Prepara e confere o servidor PostgreSQL do Azure (ADR 0012).

    python -m src.database.servidor_azure --preparar   # cria o banco e habilita o PostGIS
    python -m src.database.servidor_azure              # só confere

A preparação é idempotente: rodar de novo não apaga nem recria nada.
"""
import argparse
import logging

import psycopg
from psycopg import sql

from src.database.conexao import conectar_azure, parametros_azure

log = logging.getLogger(__name__)


def criar_banco(conn: psycopg.Connection, nome: str) -> bool:
    """Cria o banco em UTF-8, se ainda não existir. Devolve se criou."""
    if conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (nome,)).fetchone():
        return False
    conn.execute(sql.SQL("CREATE DATABASE {} ENCODING 'UTF8' TEMPLATE template0").format(sql.Identifier(nome)))
    return True


def habilitar_postgis(conn: psycopg.Connection) -> None:
    """Habilita o PostGIS no banco da conexão."""
    try:
        conn.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    except (psycopg.errors.FeatureNotSupported, psycopg.errors.InsufficientPrivilege) as erro:
        raise SystemExit(
            "O servidor recusou o PostGIS. No portal: servidor > Configurações > Parâmetros do servidor > "
            f"azure.extensions > marque POSTGIS > Salvar.\nResposta do servidor: {erro}"
        ) from erro


def conferir(conn: psycopg.Connection) -> dict[str, str]:
    """Lê do próprio servidor o que os critérios da #59 pedem, sem confiar no portal."""
    versao, codificacao, tamanho = conn.execute(
        "SELECT current_setting('server_version'), current_setting('server_encoding'),"
        " pg_size_pretty(pg_database_size(current_database()))"
    ).fetchone()
    postgis = conn.execute("SELECT extversion FROM pg_extension WHERE extname = 'postgis'").fetchone()
    tls = conn.execute("SELECT version FROM pg_stat_ssl WHERE pid = pg_backend_pid() AND ssl").fetchone()
    return {
        "banco": conn.info.dbname,
        "PostgreSQL": versao,
        "PostGIS": postgis[0] if postgis else "AUSENTE",
        "criptografia": tls[0] if tls else "AUSENTE",
        "codificação": codificacao,
        "tamanho": tamanho,
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    argumentos = argparse.ArgumentParser(description="Prepara e confere o PostgreSQL do Azure")
    argumentos.add_argument("--preparar", action="store_true", help="cria o banco e habilita o PostGIS")
    args = argumentos.parse_args()

    banco = parametros_azure()["dbname"]
    if args.preparar:
        with conectar_azure("postgres") as conn:
            log.info("Banco %s %s", banco, "criado" if criar_banco(conn, banco) else "já existia")
        with conectar_azure() as conn:
            habilitar_postgis(conn)

    with conectar_azure() as conn:
        resultado = conferir(conn)
    for item, valor in resultado.items():
        log.info("%-13s %s", item, valor)
    if "AUSENTE" in resultado.values():
        raise SystemExit("Conferência reprovada: veja o item AUSENTE acima.")
    log.info("Conferência aprovada")


if __name__ == "__main__":
    main()
