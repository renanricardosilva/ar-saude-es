"""A tabela de padrões de qualidade do ar (ADR 0008) precisa ser consistente."""
import pandas as pd
import pytest

from src.transform import ramqar

PADROES = pd.read_csv("data/referencia/padroes_qualidade_ar.csv")


def vigentes(data):
    return PADROES[(PADROES["inicio"] <= data) & (PADROES["fim"].isna() | (PADROES["fim"] >= data))]


@pytest.mark.parametrize("data", ["2024-10-01", "2025-07-01", "2026-12-23", "2033-01-01", "2044-01-01"])
def test_um_unico_valor_vigente_por_norma_parametro_e_media(data):
    v = vigentes(data)
    assert len(v) and not v.duplicated(["norma", "parametro", "media"]).any()


def test_valores_vigentes_hoje():
    v = vigentes("2026-12-23").set_index(["parametro", "media", "norma"])["valor"]
    conama = v.xs("CONAMA 506/2024", level="norma").to_dict()
    assert conama == {("MP10", "24h"): 100, ("MP10", "anual"): 35, ("MP2_5", "24h"): 50, ("MP2_5", "anual"): 17,
                      ("SO2", "24h"): 50, ("SO2", "anual"): 30, ("NO2", "1h"): 240, ("NO2", "anual"): 50,
                      ("O3", "8h"): 130, ("CO", "8h"): 9, ("PTS", "24h"): 240, ("PTS", "anual"): 80}
    estado = v.xs("Decreto ES 6.076-R/2025", level="norma").to_dict()
    assert estado == {("PTS", "24h"): 170, ("PTS", "anual"): 63, ("PS", "30 dias"): 10}


def test_unidade_do_padrao_e_a_da_silver():
    silver = ramqar.carregar_unidades(coluna="unidade")
    for _, p in PADROES[PADROES["parametro"] != "PS"].iterrows():
        assert p["unidade"] == silver[p["parametro"]], p["parametro"]


def test_niveis_criticos_crescem_e_nao_ficam_abaixo_do_padrao_vigente():
    niveis = pd.read_csv("data/referencia/niveis_episodios_criticos.csv")
    tabela = niveis.pivot(index=["parametro", "media"], columns="nivel", values="valor")
    assert len(tabela) == 6 and tabela.notna().all().all()
    assert (tabela["atencao"] < tabela["alerta"]).all() and (tabela["alerta"] < tabela["emergencia"]).all()
    v = vigentes("2026-12-23")
    padrao = v[v["norma"] == "CONAMA 506/2024"].set_index(["parametro", "media"])["valor"]
    assert (tabela["atencao"] >= padrao.reindex(tabela.index)).all()
    silver = ramqar.carregar_unidades(coluna="unidade")
    assert (niveis["unidade"] == niveis["parametro"].map(silver)).all()
