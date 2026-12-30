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


class ConexaoFalsa:
    """Guarda os comandos, para ver o que seria executado no servidor."""
    def __init__(self, eventos):
        self.eventos = eventos

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, comando, *_):
        self.eventos.append(comando if isinstance(comando, str) else comando.as_string(None))


@pytest.mark.parametrize("resposta, apaga", [("outro texto", False), ("ambiental_es", True)])
def test_refazer_pede_a_senha_antes_e_so_apaga_com_o_nome_certo(monkeypatch, resposta, apaga):
    eventos = []
    monkeypatch.setattr(copia_azure, "parametros_azure", lambda: {"host": "servidor"})
    monkeypatch.setattr(copia_azure, "conectar_azure", lambda banco=None: eventos.append("senha") or ConexaoFalsa(eventos))
    monkeypatch.setattr(copia_azure, "criar_banco", lambda *_: None)
    monkeypatch.setattr(copia_azure, "habilitar_postgis", lambda *_: None)
    monkeypatch.setattr("builtins.input", lambda _: eventos.append("confirmação") or resposta)
    if apaga:
        copia_azure.refazer("ambiental_es")
    else:
        with pytest.raises(SystemExit, match="nada foi apagado"):
            copia_azure.refazer("ambiental_es")
    assert eventos[:2] == ["senha", "confirmação"]
    assert any("DROP DATABASE" in e for e in eventos) is apaga
