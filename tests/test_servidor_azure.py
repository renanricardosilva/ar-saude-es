"""Conexão com o PostgreSQL do Azure: endereço, criptografia e preparo do banco (ADR 0012)."""
import os

import psycopg
import pytest

from src.database import conexao, servidor_azure

BANCO = os.environ.get("AR_TESTE_PGDATABASE")


@pytest.fixture
def arquivo(tmp_path):
    def escrever(host="psql-x.postgres.database.azure.com", extra=""):
        caminho = tmp_path / ".env.azure"
        caminho.write_text(f"PGHOST={host}\nPGUSER=admin_x\n{extra}", encoding="utf-8")
        return str(caminho)
    return escrever


def test_exige_criptografia_e_confere_o_certificado(arquivo):
    parametros = conexao.parametros_azure(arquivo(extra="PGSSLMODE=disable\n"))
    assert parametros["sslmode"] == "verify-full"
    assert os.path.exists(parametros["sslrootcert"])


def test_nao_mistura_com_o_banco_local(arquivo, monkeypatch):
    monkeypatch.setenv("PGHOST", "localhost")
    monkeypatch.setenv("PGUSER", "postgres")
    parametros = conexao.parametros_azure(arquivo())
    assert (parametros["host"], parametros["user"]) == ("psql-x.postgres.database.azure.com", "admin_x")


@pytest.mark.parametrize("host", ["localhost", "", "psql-x.postgres.database.azure.com.exemplo.net"])
def test_recusa_endereco_que_nao_e_do_azure(arquivo, host):
    with pytest.raises(SystemExit):
        conexao.parametros_azure(arquivo(host=host))


def test_sem_o_arquivo_explica_o_que_falta(tmp_path):
    with pytest.raises(SystemExit, match="PGHOST"):
        conexao.parametros_azure(str(tmp_path / "nao_existe"))


def test_senha_no_arquivo_nao_e_usada(arquivo):
    assert "password" not in conexao.parametros_azure(arquivo(extra="PGPASSWORD=segredo\n"))


@pytest.mark.skipif(not BANCO, reason="precisa de um banco de teste (AR_TESTE_PGDATABASE)")
def test_preparo_do_banco_e_idempotente():
    nome = "ar_teste_servidor"
    with psycopg.connect(dbname=BANCO, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {nome}")
        try:
            assert servidor_azure.criar_banco(conn, nome) is True
            assert servidor_azure.criar_banco(conn, nome) is False
            with psycopg.connect(dbname=nome, autocommit=True) as novo:
                assert servidor_azure.conferir(novo)["PostGIS"] == "AUSENTE"
                servidor_azure.habilitar_postgis(novo)
                servidor_azure.habilitar_postgis(novo)
                resultado = servidor_azure.conferir(novo)
            assert resultado["PostGIS"] != "AUSENTE"
            assert resultado["codificação"] == "UTF8"
        finally:
            conn.execute(f"DROP DATABASE IF EXISTS {nome}")
