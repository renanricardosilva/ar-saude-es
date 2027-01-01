"""Confere o método da análise (ADR 0013) com internações simuladas, de efeito conhecido."""
import numpy as np
import pandas as pd
import pytest

from src.analise import metodo as M

DIAS = pd.date_range("2001-01-01", "2006-12-31")


@pytest.fixture(scope="module")
def series():
    sorteio = np.random.default_rng(1)
    def lenta():
        return pd.Series(sorteio.normal(size=len(DIAS)), index=DIAS).rolling(4, min_periods=1).mean() * 10
    return {"x": lenta(), "t": lenta(), "u": lenta()}


def simular(series, efeito, semente=2):
    """Internações com nível diferente em cada mês e dia da semana, e `efeito` por +10 µg/m³."""
    nivel = 15 + 5 * np.sin(DIAS.month / 12 * 2 * np.pi) + DIAS.day_of_week
    media = nivel * np.exp(np.log1p(efeito) * series["x"].to_numpy() / 10)
    return pd.Series(np.random.default_rng(semente).poisson(media), index=DIAS).astype(float)


def montar(series, y, **opcoes):
    return M.montar(series["x"], y, series["t"], series["u"], M.no_periodo(DIAS), **opcoes)


def test_modelo_diario_recupera_efeito_conhecido(series):
    d, A, ids = montar(series, simular(series, 0.10))
    for r in (M.ajustar(d, A, ids), M.ajustar_curva_de_tempo(d, A)):
        centro, baixo, alto = r.efeito()
        assert baixo < 10 < alto and baixo > 0
        assert r.dispersao == pytest.approx(1, abs=0.1)


def test_modelo_diario_nao_inventa_efeito(series):
    fora = 0
    for semente in range(40):
        _, baixo, alto = M.ajustar(*montar(series, simular(series, 0, semente))).efeito()
        fora += not baixo <= 0 <= alto
    assert fora <= 6  # esperado: 2 em 40


def test_condicional_igual_ao_modelo_com_um_nivel_por_estrato(series):
    d, A, ids = montar(series, simular(series, 0.05))
    d, A, ids = d[:400], A[:400], ids[:400]
    b, _, _, m = M.poisson_condicional(d["y"].to_numpy(), A, ids)
    b2, m2 = M.poisson(d["y"].to_numpy(), np.column_stack([A, np.eye(ids.max() + 1)[ids]]), np.ones(len(d)))
    assert b == pytest.approx(b2[:A.shape[1]], abs=1e-6)
    assert m == pytest.approx(m2, abs=1e-4)


def test_dia_1_fora_e_so_com_os_dias_do_mesmo_mes(series):
    y = simular(series, 0)
    d, _, ids = montar(series, y)
    assert (d.index.day != 1).all()
    assert (montar(series, y, sem_dia_1=False)[0].index.day == 1).any()
    chaves = pd.DataFrame({"id": ids, "chave": d.index.strftime("%Y-%m-%w")}).drop_duplicates()
    assert chaves["id"].is_unique and chaves["chave"].is_unique


def test_periodo_sem_pandemia():
    dias = pd.date_range("2019-01-01", "2025-12-31")
    d = dias[M.no_periodo(dias)]
    assert d[d < "2021"].max() == pd.Timestamp("2020-02-29") and d[d > "2021"].min() == pd.Timestamp("2023-01-01")
    assert d.max() == pd.Timestamp("2025-06-30")
    assert M.no_periodo(dias, com_pandemia=True).sum() > len(d)


def test_estacao_que_entra_nao_cria_salto():
    dias = pd.date_range("2001-01-01", "2001-12-31")
    a = pd.DataFrame({"estacao": "A", "parametro": "MP10", "data": dias, "valor": 20.0})
    b = pd.DataFrame({"estacao": "B", "parametro": "MP10", "data": dias[150:], "valor": 80.0})
    ar = pd.concat([a, b])
    assert M.desvio_regional(ar, "MP10", dias).abs().max() == pytest.approx(0)
    assert M.desvio_regional(ar, "MP10", dias, bruta=True).max() == pytest.approx(50)


def test_media_de_seis_dias_admite_um_faltando():
    s = pd.Series([1.0, 2, 3, np.nan, 5, 6, np.nan, 8], index=pd.date_range("2001-01-01", periods=8))
    m = M.media_movel(s)
    assert m.iloc[5] == pytest.approx(17 / 5) and np.isnan(m.iloc[6])


def test_feriados():
    f = M.feriados([2024])
    assert M.pascoa(2024) == pd.Timestamp("2024-03-31")
    for dia in ("2024-02-12", "2024-02-13", "2024-03-29", "2024-04-08", "2024-05-30", "2024-09-07"):
        assert pd.Timestamp(dia) in f
    assert pd.Timestamp("2024-01-01") not in f


def test_dia_1_conta_no_mes_anterior():
    y = pd.Series(1.0, index=pd.date_range("2001-01-02", "2001-03-01"))
    y["2001-02-01"] = 100
    t = M.internacoes_do_mes(y)
    assert t.loc["2001-01-01"].tolist() == [30 + 100, 31]
    assert M.internacoes_do_mes(y, "fora").loc["2001-02-01"].tolist() == [27, 27]


def test_modelo_mensal_recupera_efeito_conhecido():
    meses = pd.date_range("2009-01-01", "2020-12-01", freq="MS")
    sorteio = np.random.default_rng(5)
    x, t, u = (pd.Series(sorteio.normal(size=len(meses)), index=meses) for _ in range(3))
    x = 1 + 0.3 * x
    media = (14 + 3 * np.sin(meses.month)) * meses.days_in_month * np.exp(np.log(1.5) * (x - 1))
    interna = pd.DataFrame({"y": sorteio.poisson(media), "dias": meses.days_in_month}, index=meses)
    r = M.ajustar_mes(*M.montar_mes(x, interna, t, u), sorteios=200)
    _, baixo, alto = r.efeito()
    assert 0 < baixo < 50 < alto


@pytest.mark.parametrize("b, sinais, controles, esperado", [
    (0.10, [0.1, 0.02], [0.0], "Associação"),
    (0.10, [0.1, -0.01], [0.0], "Indício, sem confirmação"),
    (0.10, [0.1, 0.02], [0.2], "Indício, sem confirmação"),
    (0.03, [0.1, 0.02], [0.0], "Inconclusivo"),
    (-0.10, [0.1], [0.0], "Intervalo todo negativo"),
])
def test_regra_do_que_conta_como_associacao(b, sinais, controles, esperado):
    def r(valor):
        return M.Resultado(valor, 0.02, 1, 100, 100, 1)
    nome, falhas = M.classificar(r(b), {str(i): r(s) for i, s in enumerate(sinais)}, {str(i): r(c) for i, c in enumerate(controles)})
    assert nome == esperado
    assert bool(falhas) == (nome == "Indício, sem confirmação")
