"""Conexão com o banco ambiental_es, compartilhado com o chuva-es."""
import psycopg
from dotenv import load_dotenv


def conectar() -> psycopg.Connection:
    """Abre a conexão a partir das variáveis PG* do arquivo .env (as mesmas do chuva-es).

    O psycopg lê sozinho PGHOST, PGPORT, PGDATABASE, PGUSER e PGPASSWORD do ambiente;
    o load_dotenv só as traz do .env, sem sobrescrever as que já existem.

    autocommit: cada bloco `with conn.transaction()` é uma transação de verdade,
    gravada ao terminar (sem ele, tudo ficaria numa só transação aberta).
    client_encoding: os dados vão em UTF-8 (µg/m³), qualquer que seja a
    codificação padrão do servidor no Windows.
    """
    load_dotenv()
    return psycopg.connect(autocommit=True, client_encoding="UTF8")
