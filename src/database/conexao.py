"""Conexão com o banco ambiental_es, compartilhado com o chuva-es.

Dois endereços possíveis: o computador (arquivo .env) e o Azure (arquivo .env.azure).
"""
import getpass
import os

import certifi
import psycopg
from dotenv import dotenv_values, load_dotenv

ARQUIVO_AZURE = ".env.azure"
SUFIXO_AZURE = ".postgres.database.azure.com"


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


def parametros_azure(arquivo: str = ARQUIVO_AZURE) -> dict[str, str]:
    """Lê o endereço do servidor do Azure e exige conexão criptografada.

    O arquivo é lido à parte, sem passar pelo ambiente: assim as variáveis do
    banco local nunca se misturam com as do Azure, nem o contrário.
    verify-full: além de criptografar, confere pelo certificado que o servidor
    é mesmo o do endereço, antes de a senha ser enviada.
    """
    valores = dotenv_values(arquivo)
    faltam = [nome for nome in ("PGHOST", "PGUSER") if not valores.get(nome)]
    if faltam:
        raise SystemExit(f"Falta {' e '.join(faltam)} em {arquivo} (modelo: .env.azure.example).")
    if not valores["PGHOST"].endswith(SUFIXO_AZURE):
        raise SystemExit(f"O PGHOST de {arquivo} não é um servidor do Azure (*{SUFIXO_AZURE}).")
    return {
        "host": valores["PGHOST"],
        "port": valores.get("PGPORT") or "5432",
        "dbname": valores.get("PGDATABASE") or "ambiental_es",
        "user": valores["PGUSER"],
        "sslmode": "verify-full",
        "sslrootcert": certifi.where(),
    }


def conectar_azure(banco: str | None = None) -> psycopg.Connection:
    """Abre a conexão com o servidor do Azure; `banco` troca o banco do arquivo.

    A senha vem da variável AZURE_PGPASSWORD ou é pedida no terminal, sem aparecer
    na tela. Ela não é lida do arquivo, para não ficar gravada no disco.
    """
    parametros = parametros_azure()
    if banco:
        parametros["dbname"] = banco
    if not os.environ.get("AZURE_PGPASSWORD"):
        os.environ["AZURE_PGPASSWORD"] = getpass.getpass(f"Senha de {parametros['user']} no Azure: ")
    return psycopg.connect(
        **parametros,
        password=os.environ["AZURE_PGPASSWORD"],
        connect_timeout=15,
        autocommit=True,
        client_encoding="UTF8",
    )
