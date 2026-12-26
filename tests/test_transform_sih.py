"""Testes da silver de internações (ADR 0007), com um .dbf montado em memória."""
import pandas as pd
import pytest

from src.ingestion.dbc import DbcInvalido
from src.transform import sih

BASE = {"N_AIH": "3208100000001", "IDENT": "1", "ANO_CMPT": "2024", "MES_CMPT": "06",
        "DT_INTER": "20240520", "DT_SAIDA": "20240525", "MUNIC_RES": "320530", "MUNIC_MOV": "320530",
        "CNES": "0011800", "DIAG_PRINC": "J180", "COD_IDADE": "4", "IDADE": "72", "SEXO": "3",
        "MORTE": "0", "CAR_INT": "02"}


def bruto(*mudancas):
    return pd.DataFrame([BASE | m for m in mudancas], dtype="str")


def montar_dbf(registros):
    larguras = {c: max(len(r[c]) for r in registros) for c in sih.CAMPOS}
    campos = b"".join(c.encode().ljust(11, b"\0") + b"C" + bytes(4) + bytes([n]) + bytes(15)
                      for c, n in larguras.items())
    inicio = 32 + len(campos) + 1
    cabecalho = (b"\x03" + bytes(3) + len(registros).to_bytes(4, "little") + inicio.to_bytes(2, "little")
                 + (1 + sum(larguras.values())).to_bytes(2, "little") + bytes(20))
    corpo = b"".join(r.get("_marca", b" ") + b"".join(r[c].ljust(n).encode("latin-1") for c, n in larguras.items())
                     for r in registros)
    return cabecalho + campos + b"\r" + corpo


def test_le_o_dbf_e_ignora_os_apagados():
    df = sih.ler_dbf(montar_dbf([BASE, BASE | {"_marca": b"*"}, BASE | {"IDADE": "5"}]), sih.CAMPOS)
    assert list(df["IDADE"]) == ["72", "5"] and df.loc[0, "DIAG_PRINC"] == "J180"


def test_coluna_ausente_e_recusada():
    with pytest.raises(DbcInvalido, match="NAO_EXISTE"):
        sih.ler_dbf(montar_dbf([BASE]), ["N_AIH", "NAO_EXISTE"])


def test_layout_antigo_sem_cnes(monkeypatch):
    antigo = {c: v for c, v in BASE.items() if c != "CNES"}
    monkeypatch.setattr(sih, "CAMPOS", list(antigo))
    dbf = montar_dbf([antigo])
    monkeypatch.undo()
    df = sih.transformar(sih.ler_dbf(dbf, sih.CAMPOS), "RDES0101.dbc")
    assert len(df) == 1 and df["cnes"].isna().all()


@pytest.mark.parametrize("codigo,eletiva", [("01", True), ("11", True), ("02", False), ("05", False), ("20", False)])
def test_carater_da_internacao(codigo, eletiva):
    assert sih.transformar(bruto({"CAR_INT": codigo}), "x.dbc").iloc[0]["eletiva"] == eletiva


def test_recorte_por_cid_e_sem_a_continuacao_de_longa_permanencia():
    df = sih.transformar(bruto({}, {"DIAG_PRINC": "I10"}, {"DIAG_PRINC": "O809"}, {"IDENT": "5"}), "x.dbc")
    assert list(df["grupo"]) == ["respiratoria", "circulatoria"]


@pytest.mark.parametrize("codigo,idade,anos,faixa", [
    ("2", "29", 0, "<1"), ("3", "11", 0, "<1"), ("4", "1", 1, "1-4"), ("4", "4", 4, "1-4"),
    ("4", "5", 5, "5-9"), ("4", "10", 10, "10-19"), ("4", "19", 19, "10-19"), ("4", "20", 20, "20-39"),
    ("4", "59", 59, "40-59"), ("4", "60", 60, "60-69"), ("4", "79", 79, "70-79"), ("4", "80", 80, "80+"),
    ("5", "3", 103, "80+")])
def test_idade_e_faixa(codigo, idade, anos, faixa):
    linha = sih.transformar(bruto({"COD_IDADE": codigo, "IDADE": idade}), "x.dbc").iloc[0]
    assert (linha["idade_anos"], linha["faixa_etaria"]) == (anos, faixa)


def test_idade_ignorada_fica_vazia():
    linha = sih.transformar(bruto({"COD_IDADE": "0", "IDADE": "0"}), "x.dbc").iloc[0]
    assert pd.isna(linha["idade_anos"]) and pd.isna(linha["faixa_etaria"])


def test_marca_meses_incompletos_e_tira_repeticoes():
    partes = [sih.transformar(bruto({"N_AIH": aih, "ANO_CMPT": c[:4], "MES_CMPT": c[4:], "DT_INTER": d}), "x.dbc")
              for aih, c, d in [("1", "202401", "20231230"), ("2", "202401", "20240105"),
                                ("3", "202410", "20240731"), ("4", "202410", "20240801"),
                                ("2", "202402", "20240105")]]
    df = sih.consolidar(partes).set_index("n_aih")
    assert df["mes_incompleto"].to_dict() == {"1": True, "2": False, "3": False, "4": True}
    assert df.loc["2", "competencia"] == "2024-02"


def test_numero_reaproveitado_em_outra_internacao_nao_e_repeticao():
    partes = [sih.transformar(bruto({"N_AIH": "3206100068699", "ANO_CMPT": "2006", "MES_CMPT": m, "DT_INTER": d}), "x.dbc")
              for m, d in [("01", "20051219"), ("04", "20060103"), ("05", "20060103")]]
    df = sih.consolidar(partes)
    assert df["data_internacao"].dt.strftime("%Y%m%d").tolist() == ["20051219", "20060103"]
    assert df["competencia"].tolist() == ["2006-01", "2006-05"]


def test_salva_por_ano_e_remove_ano_antigo(tmp_path):
    velho = tmp_path / "ano=1999" / "internacoes.parquet"
    velho.parent.mkdir()
    velho.write_bytes(b"x")
    df = sih.consolidar([sih.transformar(bruto({}), "x.dbc")])
    assert [p.parent.name for p in sih.salvar_silver(df, tmp_path)] == ["ano=2024"]
    assert not velho.exists()
    assert list(pd.read_parquet(tmp_path / "ano=2024" / "internacoes.parquet").columns) == sih.COLUNAS_SILVER
