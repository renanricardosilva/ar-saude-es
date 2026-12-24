"""Testes do leitor da RMPS (ADR 0010), com uma planilha pequena montada aqui."""
from datetime import datetime

import openpyxl
import pandas as pd
import pytest
from openpyxl.styles import Color, PatternFill

from src.transform import rmps

AMARELO, AMARELO_2, SALMAO = "FFFFFF00", "FFF2F808", "FFF98073"
LQ, TERRA = Color(theme=5, tint=0.7999), Color(theme=9, tint=-0.2499)
PONTOS = [{"id_ponto": "PMPS1", "rotulo_serie": "1", "rotulo_ocorrencias": "PMPS - RGV1", "fim": ""},
          {"id_ponto": "PMPS11", "rotulo_serie": "11 (2)", "rotulo_ocorrencias": "PMPS - RGV11", "fim": "2024-02"}]


def pintar(celula, tom):
    celula.fill = PatternFill("solid", fgColor=tom)


def planilha(tmp_path, mudar=None):
    livro = openpyxl.Workbook()
    serie = livro.active
    serie.title = "Série Histórica"
    for linha in (["Pontos", "1", "11 (2)"], ["Id", "PMPS - RGV  1", "PMPS - RGV  11"], ["Início", 2000, 2020],
                  [datetime(2024, 1, 1), 5.5, 1], [datetime(2024, 2, 1), None, 8], [datetime(2024, 3, 1), 11, None],
                  [datetime(2024, 4, 1), None, None]):
        serie.append(linha)
    pintar(serie["B4"], AMARELO)
    pintar(serie["C4"], LQ)
    pintar(serie["B5"], SALMAO)
    pintar(serie["C5"], TERRA)
    pintar(serie["B6"], AMARELO_2)
    pintar(serie["C6"], "FFE5F4F7")   # listra da tabela
    oc = livro.create_sheet("Ocorrências")
    for linha in (["Relatório"], ["Mês da Coleta", "Id", "Nome da estação", "Bairro", "Ocorrências"],
                  [datetime(2024, 1, 1), "PMPS - RGV1", "", "", "Presença de  obras."],
                  [datetime(2024, 1, 1), "PMPS - RGV11", "", "", None],
                  [datetime(2024, 2, 5), "PMPS - RGV1", "", "", "Perda das amostras."],   # data que escorregou
                  [datetime(2024, 3, 6), "PMPS - RGV11", "", "", "Área não pavimentada nos entornos."]):
        oc.append(linha)
    legenda = livro.create_sheet("Legenda de Cores")
    for i, (texto, tom) in enumerate(zip(rmps.LEGENDA, (AMARELO, LQ, TERRA, SALMAO)), 3):
        pintar(legenda.cell(i, 2), tom)
        legenda.cell(i, 3, texto)
    if mudar:
        mudar(livro)
    livro.save(tmp_path / "rmps.xlsx")
    return tmp_path / "rmps.xlsx"


@pytest.fixture
def silver(tmp_path):
    return rmps.ler_rmps(planilha(tmp_path), PONTOS).set_index(["id_ponto", "mes"])


def linha(df, ponto, mes):
    return df.loc[(ponto, pd.Timestamp(mes))]


def test_cor_vira_marca(silver):
    marcas = {(p, f"{m:%m}"): v for (p, m), v in silver["marca"].items() if isinstance(v, str)}
    assert marcas == {("PMPS1", "01"): "obras", ("PMPS11", "01"): "abaixo_lq", ("PMPS1", "02"): "outros",
                      ("PMPS11", "02"): "area_nao_pavimentada", ("PMPS1", "03"): "obras"}


def test_ocorrencia_casa_pelo_mes_mesmo_com_a_data_escorregada(silver):
    perdida = linha(silver, "PMPS1", "2024-02-01")
    assert perdida["ocorrencia"] == "Perda das amostras." and pd.isna(perdida["valor"])
    assert linha(silver, "PMPS1", "2024-01-01")["ocorrencia"] == "Presença de obras."


def test_interferencia_vem_da_cor_ou_do_texto(silver):
    assert linha(silver, "PMPS1", "2024-03-01")["obras"]                         # só a cor
    assert linha(silver, "PMPS11", "2024-03-01")["area_nao_pavimentada"]         # só o texto
    assert not linha(silver, "PMPS1", "2024-02-01")["obras"]


def test_abaixo_do_limite_de_quantificacao_e_censurado(silver):
    assert silver["censurado"].sum() == 1 and linha(silver, "PMPS11", "2024-01-01")["valor"] == 1.0


def test_mes_sem_informacao_nao_vira_linha(silver):
    assert len(silver) == 6 and pd.Timestamp("2024-04-01") not in silver.index.get_level_values("mes")


def test_fim_que_nao_bate_com_a_serie_e_avisado(tmp_path):
    df = rmps.ler_rmps(planilha(tmp_path), PONTOS)
    assert rmps.conferir_fim(df, PONTOS) == []
    assert "PMPS11" in rmps.conferir_fim(df, [dict(PONTOS[1], fim="2024-01")])[0]


@pytest.mark.parametrize("mudar, mensagem", [
    (lambda l: pintar(l["Série Histórica"]["B7"], "FF00FF00"), "cor fora da legenda em B7"),
    (lambda l: l["Série Histórica"].cell(1, 4, "15"), "ponto novo na série"),
    (lambda l: l["Série Histórica"].cell(4, 2, "<1"), "não é número em B4"),
    (lambda l: l["Legenda de Cores"].cell(7, 3, "Chuva"), "legenda nova"),
    (lambda l: l["Ocorrências"].append([datetime(2025, 1, 1), "PMPS - RGV1", "", "", "Obra"]), "sem mês"),
])
def test_mudanca_na_planilha_para_a_leitura(tmp_path, mudar, mensagem):
    with pytest.raises(rmps.PlanilhaDesconhecida, match=mensagem):
        rmps.ler_rmps(planilha(tmp_path, mudar), PONTOS)


def test_pontos_da_referencia():
    pontos = rmps.carregar_pontos()
    assert len(pontos) == 15 and len({p["id_ponto"] for p in pontos}) == 15
    assert {p["id_ponto"]: p["fim"] for p in pontos if p["fim"]} == {
        "PMPS7": "2022-10", "PMPS12": "2022-03", "PMPS13": "2025-03", "PMPS14": "2025-05", "PMPS_BC": "2013-01"}
