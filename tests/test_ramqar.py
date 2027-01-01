import json
from datetime import date, datetime
from pathlib import Path

import openpyxl
import pandas as pd
import pytest

from src.transform import ramqar
from src.transform.ramqar import FormatoDesconhecido

FIXTURES = Path(__file__).parent / "fixtures"


def carregar_trecho(nome):
    """Trecho de uma planilha real, com as datas restauradas como datetime."""
    dados = json.loads((FIXTURES / nome).read_text(encoding="utf-8"))
    def cel(v):
        if isinstance(v, dict) and "datetime" in v:
            return datetime.strptime(v["datetime"], "%Y-%m-%d %H:%M:%S")
        return v
    return dados["origem"], [[cel(v) for v in linha] for linha in dados["grade"]]


# --- trechos reais de anos com formatos diferentes -------------------------

CASOS = [
    # arquivo, linha "Flag", estações, parâmetros, primeira hora (UTC)
    ("ramqar_2001.json", 7, {"RGV1"}, {"MP10", "PTS"}, "2001-01-01 03:00"),
    ("ramqar_2017.json", 12, {"RGV1"}, {"PTS", "NOX"}, "2017-01-01 03:00"),
    ("ramqar_2021.json", 7, {"RGV1"}, {"NO2"}, "2021-01-01 03:00"),
    ("ramqar_2024.json", 7, {"RGV1"}, {"O3", "NO2"}, "2024-01-01 13:00"),
]


@pytest.mark.parametrize("fixture, linha_flag, _e, _p, _h", CASOS)
def test_cabecalho_localizado_pelo_conteudo(fixture, linha_flag, _e, _p, _h):
    _, grade = carregar_trecho(fixture)
    assert ramqar.localizar_cabecalho(grade) == linha_flag


@pytest.mark.parametrize("fixture, _l, estacoes, parametros, primeira_hora", CASOS)
def test_formatos_de_anos_diferentes_viram_a_mesma_tabela(fixture, _l, estacoes, parametros, primeira_hora):
    origem, grade = carregar_trecho(fixture)
    df = ramqar.ler_ramqar(Path(origem), grade=grade)
    assert list(df.columns) == ramqar.COLUNAS_SILVER
    assert set(df["id_estacao"]) == estacoes
    assert set(df["parametro"]) == parametros
    assert df["hora_inicio_utc"].min() == pd.Timestamp(primeira_hora, tz="UTC")
    assert not df.duplicated(["id_estacao", "parametro", "hora_inicio_utc"]).any()
    assert (df["fonte"] == "ramqar").all() and (df["origem"] == "validado").all()


def test_carimbo_do_meio_da_hora_vira_inicio_em_utc():
    origem, grade = carregar_trecho("ramqar_2001.json")
    df = ramqar.ler_ramqar(Path(origem), grade=grade)
    linha = df.sort_values("hora_inicio_utc").iloc[0]
    # 01/01/2001 00:30 local (UTC-3) = hora das 00h às 01h = 03:00 UTC
    assert linha["hora_inicio_utc"] == pd.Timestamp("2001-01-01 03:00", tz="UTC")
    assert linha["data_local"] == date(2001, 1, 1)


def test_controle_operacional_fica_de_fora():
    origem, grade = carregar_trecho("ramqar_2024.json")
    df = ramqar.ler_ramqar(Path(origem), grade=grade)
    assert "Temperatura Interna" not in set(df["parametro"])
    assert set(df["parametro"]) == {"O3", "NO2"}


def test_flag_invalida_preserva_bruto_e_esvazia_validado():
    origem, grade = carregar_trecho("ramqar_2024.json")
    df = ramqar.ler_ramqar(Path(origem), grade=grade)
    invalidas = df[df["flag"] == "IF"]
    assert len(invalidas) > 0
    assert invalidas["valor_bruto"].notna().all()
    assert invalidas["valor_validado"].isna().all()
    assert (invalidas["classe_flag"] == "I").all()


def test_celula_sem_valor_e_sem_flag_nao_vira_linha():
    origem, grade = carregar_trecho("ramqar_2017.json")
    df = ramqar.ler_ramqar(Path(origem), grade=grade)
    # 01/01/2017 01:30 está vazia nas duas colunas do trecho
    assert pd.Timestamp("2017-01-01 04:00", tz="UTC") not in set(df["hora_inicio_utc"])


# --- regras do ADR 0002 ---------------------------------------------------

def test_regras_de_validade():
    classes = ramqar.carregar_classes_flag()
    df = pd.DataFrame({
        "flag": ["", " ", "VU", "VA", "IF", "?S", "ZZ", ""],
        "valor_bruto": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 99999.0],
    })
    r = ramqar.aplicar_regras(df, classes)
    assert r["classe_flag"].tolist()[:6] == ["V", "V", "V", "V", "I", "?"]
    assert pd.isna(r["classe_flag"].iloc[6])  # flag fora da legenda
    assert r["valor_validado"].tolist()[:4] == [1.0, 2.0, 3.0, 4.0]
    assert r["valor_validado"].iloc[4:].isna().all()  # inválida, suspeita, desconhecida e 99999
    assert r["valor_bruto"].tolist() == df["valor_bruto"].tolist()
    assert r["censurado"].tolist() == [False, False, False, True, False, False, False, False]


# --- normalizações --------------------------------------------------------

@pytest.mark.parametrize("nome, codigo", [
    ("RAMQAr 1 - Laranjeiras", "RGV1"),
    ("Estação 8 - Cariacica", "RGV8"),
    ("EMQAr - RGV10 (Ponta Formosa)", "RGV10"),
])
def test_codigo_da_estacao(nome, codigo):
    assert ramqar.codigo_estacao(nome) == codigo


def test_estacao_desconhecida():
    with pytest.raises(FormatoDesconhecido):
        ramqar.codigo_estacao("Estação sem número")


@pytest.mark.parametrize("nome, codigo", [
    ("Partículas Inaláveis (<10µm)", "MP10"),
    ("Partículas Inaláveis (< 2.5µm)", "MP2_5"),  # rótulo errado de 2001 a 2016
    ("Partículas Respiráveis (< 2,5µm)", "MP2_5"),
    ("Hidrocarbonetos Não-Metano", "HCNM"),
    ("Indíce de Qualidade do Ar", None),  # índice calculado: ignorado
])
def test_nomes_de_parametro(nome, codigo):
    nomes = ramqar.carregar_nomes_parametro()
    assert nomes[ramqar._chave(nome)] == codigo


@pytest.mark.parametrize("rotulo, unidade", [
    ("Valor [µg/m3]", "µg/m³"),
    ("Valor [µg/m³]", "µg/m³"),
    ("Valor [W/m2]", "W/m²"),
])
def test_unidade(rotulo, unidade):
    assert ramqar.normalizar_unidade(ramqar._texto(rotulo)) == unidade


@pytest.mark.parametrize("valor, esperado", [
    (datetime(2024, 1, 1, 10, 29, 59, 900000), datetime(2024, 1, 1, 10, 30)),
    ("2020-01-01 00:30:00", datetime(2020, 1, 1, 0, 30)),
    ("31/12/2019 23:30", datetime(2019, 12, 31, 23, 30)),
    (36892.020833333336, datetime(2001, 1, 1, 0, 30)),
    (None, None),
    ("Data", None),
])
def test_converter_data(valor, esperado):
    assert ramqar.converter_data(valor) == esperado


# --- o que o leitor recusa ------------------------------------------------

GRADE_NOVA = [  # recorte do formato das planilhas de 2025 e 2026
    ["Multi-Estação – Série Horária"],
    ["Data/Hora", "EMQAr - RGV1 - Laranjeiras", None, None, None, None, None, None, None,
     "EMQAr - RGV9 - Cidade Continental"],
    ["Data/Hora", "DirVento (Y/N)", "Status DirVento", "CO (µg/m³)", "Status CO", "CO_ppm (ppm)", "Status CO_ppm",
     "O3 (ug/m3)", "Status O3", "SO2 (ppb)", "Status SO2", "SO2_ug/m3 (ug/m3)", "Status SO2_ug/m3"],
    ["2026-01-01 00:00:00", 119.6, None, 3600.0, None, 0.31, None, 17.5, None, 1.0, None, 2.62, "VU"],
    ["2026-01-01 01:00:00", 114.4, None, 250.0, None, 0.22, "IT", -9999, "VI", 1.1, None, 2.88, "7"],
    ["2026-01-01 01:37:00", 114.4, None, 250.0, None, 0.22, None, 18.0, None, 1.1, None, 2.88, None],
    ["2026-01-01 02:00:00", "-", "-", "-", "-", "-", "-", "-", "-", None, None, None, "!"],
]


@pytest.fixture(scope="module")
def nova():
    return ramqar.ler_ramqar("nova.xlsx", grade=GRADE_NOVA).set_index(["id_estacao", "parametro", "hora_inicio_utc"])


def _celula(df, estacao, parametro, hora_utc):
    return df.loc[(estacao, parametro, pd.Timestamp(hora_utc, tz="UTC"))]


def test_multiestacao_mesmo_contrato_e_colunas_certas(nova):
    assert set(nova.reset_index().columns) == set(ramqar.COLUNAS_SILVER)
    assert set(nova.index.droplevel(2)) == {("RGV1", "DV_ESC"), ("RGV1", "CO"), ("RGV1", "O3"), ("RGV9", "SO2")}
    assert nova["unidade"].groupby("parametro").first().to_dict() == {
        "DV_ESC": "°", "CO": "ppm", "O3": "µg/m³", "SO2": "µg/m³"}


def test_multiestacao_carimbo_marca_o_inicio_da_hora(nova):
    assert _celula(nova, "RGV1", "O3", "2026-01-01T03:00")["valor_validado"] == 17.5


def test_multiestacao_usa_o_co_em_ppm_e_o_so2_em_micrograma(nova):
    assert _celula(nova, "RGV1", "CO", "2026-01-01T03:00")["valor_validado"] == 0.31
    assert _celula(nova, "RGV9", "SO2", "2026-01-01T03:00")["valor_validado"] == 2.62


def test_multiestacao_invalidos(nova):
    for estacao, parametro in [("RGV1", "CO"), ("RGV1", "O3"), ("RGV9", "SO2")]:  # IT, -9999 e status 7
        assert pd.isna(_celula(nova, estacao, parametro, "2026-01-01T04:00")["valor_validado"])


def test_multiestacao_descarta_vazios_e_linha_fora_da_hora(nova):
    assert len(nova) == 9  # 4 séries × 2 horas + o "!" do SO2; nada de 01:37 nem dos "-"
    assert _celula(nova, "RGV9", "SO2", "2026-01-01T05:00")["flag"] == "!"


def test_multiestacao_coluna_desconhecida_e_erro():
    grade = [GRADE_NOVA[0], ["Data/Hora", "EMQAr - RGV1 - Laranjeiras"],
             ["Data/Hora", "Xileno (ug/m3)", "Status Xileno"], ["2026-01-01 00:00:00", 1.0, None]]
    with pytest.raises(FormatoDesconhecido, match="Xileno"):
        ramqar.ler_ramqar("nova.xlsx", grade=grade)


def test_co_antigo_vira_ppm_e_a_sentinela_nao_muda():
    df = pd.DataFrame({"parametro": ["CO", "CO", "SO2"], "unidade": "µg/m³",
                       "valor_bruto": [1145.6, 99999.0, 5.0], "valor_validado": [1145.6, None, 5.0]})
    saida = ramqar.converter_unidades(df, ramqar.carregar_unidades(coluna="unidade"))
    assert saida["valor_bruto"].tolist() == [1.0, 99999.0, 5.0]
    assert saida["unidade"].tolist() == ["ppm", "ppm", "µg/m³"]


def test_unidade_sem_conversao_e_erro():
    df = pd.DataFrame({"parametro": ["SO2"], "unidade": ["ppb"], "valor_bruto": [1.0], "valor_validado": [1.0]})
    with pytest.raises(FormatoDesconhecido, match="ppb"):
        ramqar.converter_unidades(df, ramqar.carregar_unidades(coluna="unidade"))


def test_carimbo_fora_do_minuto_30_e_recusado():
    carimbos = pd.Series(pd.to_datetime(["2026-01-01 00:00", "2026-01-01 01:00"]))
    with pytest.raises(FormatoDesconhecido):
        ramqar.converter_horario(carimbos)


# --- colunas repetidas ----------------------------------------------------

def _parte(unidade, valores, flags=None):
    return pd.DataFrame({"unidade": unidade, "valor_bruto": valores,
                         "flag": flags or [None] * len(valores)})


def test_co_em_duas_unidades_fica_a_de_referencia():
    unidades = ramqar.carregar_unidades()
    ug, ppm = _parte("µg/m³", [1150.0]), _parte("ppm", [1.0], ["VC"])
    assert ramqar._escolher_coluna(("RGV1", "CO"), [ug, ppm], unidades) is ug


def test_coluna_repetida_identica_vira_uma():
    unidades = ramqar.carregar_unidades()
    a, b = _parte("µg/m³", [10.0, 20.0]), _parte("µg/m³", [10.0, 20.0])
    assert ramqar._escolher_coluna(("RGV6", "MP10"), [a, b], unidades) is a


def test_coluna_repetida_diferente_e_erro():
    unidades = ramqar.carregar_unidades()
    a, b = _parte("µg/m³", [10.0, 20.0]), _parte("µg/m³", [10.0, 21.0])
    with pytest.raises(FormatoDesconhecido):
        ramqar._escolher_coluna(("RGV6", "MP10"), [a, b], unidades)


# --- leitura de arquivo ---------------------------------------------------

def test_ler_grade_xlsx(tmp_path):
    caminho = tmp_path / "pequeno.xlsx"
    livro = openpyxl.Workbook()
    aba = livro.active
    aba.append(["Data e Hora", "IEMA"])
    aba.append([datetime(2024, 1, 1, 0, 30), 1.5])
    livro.save(caminho)
    grade = ramqar.ler_grade(caminho)
    assert grade[0][0] == "Data e Hora"
    assert grade[1] == [datetime(2024, 1, 1, 0, 30), 1.5]


def test_planilha_substituida_sai_da_silver(tmp_path):
    for ano, nome in (("2025", "medicoes-rgv-a-31-10-2026"), ("2026", "medicoes-rgv-a-31-10-2026"), ("2026", "medicoes-rgv-a-30-11-2026")):
        pasta = tmp_path / "fonte=ramqar" / f"ano={ano}"
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / f"{nome}.parquet").write_bytes(b"")
    assert ramqar.retirar_substituidas({"medicoes-rgv-a-31-10-2026.xlsx"}, tmp_path) == 2
    assert [p.stem for p in tmp_path.rglob("*.parquet")] == ["medicoes-rgv-a-30-11-2026"]
