"""Cópia do banco para o Azure: a conferência precisa pegar diferenças, não só aprovar (#60)."""
import os
from decimal import Decimal

import psycopg
import pytest

from src.database import copia_azure

BANCO = os.environ.get("AR_TESTE_PGDATABASE")
com_banco = pytest.mark.skipif(not BANCO, reason="precisa de um banco de teste (AR_TESTE_PGDATABASE)")


def resumo(linhas=10, impressao=Decimal(5), **somas):
    return {"linhas": linhas, "impressao": impressao, "somas": {c: Decimal(v) for c, v in somas.items()}}


def test_resumos_iguais_nao_tem_diferenca():
    assert copia_azure.diferencas(resumo(valor="1.5"), resumo(valor="1.5"), "r") == []


@pytest.mark.parametrize("outro", [resumo(linhas=9, valor="1.5"), resumo(impressao=Decimal(6), valor="1.5"),
                                   resumo(valor="1.50000000001"), resumo(outra="1.5")])
def test_qualquer_diferenca_na_tabela_reprova(outro):
    assert copia_azure.diferencas(resumo(valor="1.5"), outro, "r")


def test_visao_recalculada_tolera_so_a_ultima_casa():
    base = resumo(impressao=None, media="1000000")
    assert copia_azure.diferencas(base, resumo(impressao=None, media="1000000.00001"), "m") == []
    assert copia_azure.diferencas(base, resumo(impressao=None, media="1000001"), "m")


@pytest.fixture
def bancos():
    """Duas conexões com o mesmo banco; o que o teste muda na segunda é desfeito no fim."""
    with psycopg.connect(dbname=BANCO, autocommit=True) as local, psycopg.connect(dbname=BANCO) as azure:
        yield local, azure
        azure.rollback()


@com_banco
def test_conferencia_aprova_o_mesmo_conteudo(bancos):
    assert copia_azure.conferir(*bancos) == 0


@com_banco
@pytest.mark.parametrize("mudanca", [
    "INSERT INTO public.dim_fonte (sigla, nome) VALUES ('X', 'Fonte a mais')",
    "CREATE TABLE ar.tabela_a_mais (id integer)",
    "CREATE INDEX indice_a_mais ON ar.dim_estacao_ar (rede)",
])
def test_conferencia_pega_a_diferenca(bancos, mudanca):
    local, azure = bancos
    azure.execute(mudanca)
    assert copia_azure.conferir(local, azure) > 0


@com_banco
def test_copia_recusa_destino_com_tabelas(bancos):
    with pytest.raises(SystemExit, match="refazer"):
        copia_azure.copiar(*bancos, tls={})


@com_banco
def test_banco_vazio_nao_e_aprovado(bancos, monkeypatch):
    monkeypatch.setattr(copia_azure, "relacoes", lambda conn: {})
    with pytest.raises(SystemExit, match="não tem tabelas"):
        copia_azure.conferir(*bancos)
