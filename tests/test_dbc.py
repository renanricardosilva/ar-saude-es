"""Testes do leitor de .dbc do DATASUS, sem rede."""
import pytest

from src.ingestion.dbc import DbcInvalido, dbc_para_dbf, explodir

# exemplo público do formato, citado no blast.c
FLUXO = bytes.fromhex("00048224258f807f")
TEXTO = b"AIAIAIAIAIAIA"


def montar_dbc(registros: int, largura: int) -> bytes:
    cabecalho = bytearray(33)
    cabecalho[0] = 3
    cabecalho[4:8] = registros.to_bytes(4, "little")
    cabecalho[8:10] = (33).to_bytes(2, "little")
    cabecalho[10:12] = largura.to_bytes(2, "little")
    cabecalho[32] = 0x0D
    return bytes(cabecalho) + b"\x00\x00\x00\x00" + FLUXO


def test_descomprime_o_exemplo_do_formato():
    assert explodir(FLUXO) == TEXTO


def test_dbc_vira_dbf_com_o_cabecalho_intacto():
    dbc = montar_dbc(registros=1, largura=13)
    assert dbc_para_dbf(dbc) == dbc[:33] + TEXTO


def test_recusa_arquivo_com_menos_registros_que_o_cabecalho_promete():
    with pytest.raises(DbcInvalido, match="esperava 26 bytes"):
        dbc_para_dbf(montar_dbc(registros=2, largura=13))


@pytest.mark.parametrize("ruim", [b"", b"\x05\x04\x00", FLUXO[:4]])
def test_recusa_fluxo_invalido_ou_truncado(ruim):
    with pytest.raises(DbcInvalido):
        explodir(ruim)
