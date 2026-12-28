"""Testes da silver do IQAr."""
import json

import pandas as pd
import pytest

from src.transform import iqar

MP25 = "Partículas Respiráveis (<2,5µm)"


def coleta(nome, *registros):
    return f"mapa_{nome}Z.json", json.dumps(
        [{"IdEstacao": e, "DataHora": d, "Poluente": p, "Valor": v} for e, d, p, v in registros]).encode()


def test_contrato_unidade_e_horario():
    # carimbo 10:00 local = hora das 9h às 10h = início às 12h UTC
    df = iqar.transformar([coleta("20261228T131541", (1, "2026-12-28T10:00:00", MP25, 9.8),
                                  (8, "2026-12-28T10:00:00", "Monóxido de Carbono(PPM)", 0.8),
                                  (11, "2026-12-28T09:30:00", "Ozônio", 20.0))])
    assert list(df.columns) == iqar.COLUNAS
    linhas = df.set_index("id_estacao")
    assert linhas.loc["RGV1", "hora_inicio_utc"] == pd.Timestamp("2026-12-28 12:00", tz="UTC")
    assert linhas.loc["SUL1", "hora_inicio_utc"] == pd.Timestamp("2026-12-28 11:30", tz="UTC")
    assert linhas.loc["RGV8", ["parametro", "unidade"]].tolist() == ["CO", "ppm"]
    assert set(df["origem"]) == {"preliminar"} and df["flag"].isna().all()


def test_virada_do_dia_usa_a_data_local_do_inicio_da_hora():
    df = iqar.transformar([coleta("20270101T031500", (1, "2027-01-01T00:00:00", MP25, 5.0))])
    assert str(df.loc[0, "data_local"]) == "2026-12-31"
    assert df.loc[0, "hora_inicio_utc"] == pd.Timestamp("2027-01-01 02:00", tz="UTC")


@pytest.mark.parametrize("valor", [-0.99, 99999.0, -9999.0])
def test_negativo_e_sentinela_ficam_so_no_bruto(valor):
    df = iqar.transformar([coleta("20261228T131541", (1, "2026-12-28T10:00:00", MP25, valor))])
    assert df.loc[0, "valor_bruto"] == valor and pd.isna(df.loc[0, "valor_validado"])


def test_sem_medicao_nao_gera_linha_e_repeticao_fica_com_a_mais_recente():
    df = iqar.transformar([
        coleta("20261228T141500", (1, "2026-12-28T10:00:00", MP25, 7.0)),
        coleta("20261228T131500", (1, "2026-12-28T10:00:00", MP25, 9.0), (2, "0001-01-01T00:00:00", None, 0.0))])
    assert len(df) == 1 and df.loc[0, "valor_validado"] == 7.0


def test_estacao_ou_poluente_novo_para_em_vez_de_passar_em_branco():
    for e, p in [(99, MP25), (1, "Benzeno")]:
        with pytest.raises(iqar.RespostaDesconhecida):
            iqar.transformar([coleta("20261228T131500", (e, "2026-12-28T10:00:00", p, 1.0))])


def test_lista_as_horas_sem_coleta():
    faltam = iqar.horas_sem_coleta(["mapa_20261213T102900Z.json", "mapa_20261213T131500Z.json"])
    assert [h.hour for h in faltam] == [11, 12]


def test_pasta_ignora_rejeitados(tmp_path):
    for sub in ("2026/12", "_rejeitados"):
        (tmp_path / sub).mkdir(parents=True)
        nome, conteudo = coleta("20261228T131500", (1, "2026-12-28T10:00:00", MP25, 1.0))
        (tmp_path / sub / nome).write_bytes(conteudo)
    assert len(list(iqar.da_pasta(tmp_path))) == 1
