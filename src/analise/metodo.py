"""O método da análise entre poluição e internações (ADR 0013), em funções.

As contas são as do notebook 02, que mediu o que os dados conseguem detectar. Aqui ficam
separadas dos dados para serem testadas com efeitos conhecidos. Quem as aplica às internações
reais é o notebook 03.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd
from scipy.interpolate import BSpline

INICIO, FIM, VOLTA, FIM_2 = (pd.Timestamp(d) for d in ("2001-01-01", "2020-03-01", "2023-01-01", "2025-07-01"))
Z = 1.96  # intervalo de 95%


# --- calendário -----------------------------------------------------------------------------

def pascoa(ano: int) -> pd.Timestamp:
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes, dia = divmod(h + l - 7 * m + 114, 31)
    return pd.Timestamp(date(ano, mes, dia + 1))


def feriados(anos) -> set[pd.Timestamp]:
    """Fixos nacionais; Carnaval (segunda e terça), Sexta-feira Santa, N. S. da Penha e Corpus Christi.

    1º de janeiro e 1º de maio não entram: o dia 1º já fica fora da análise diária.
    """
    fixos = {pd.Timestamp(a, m, d) for a in anos for m, d in ((4, 21), (9, 7), (10, 12), (11, 2), (11, 15), (12, 25))}
    return fixos | {pascoa(a) + pd.Timedelta(days=n) for a in anos for n in (-48, -47, -2, 8, 60)}


def no_periodo(dias: pd.DatetimeIndex, inicio=INICIO, fim=FIM_2, com_pandemia=False) -> np.ndarray:
    """Dias do período, sem março de 2020 a dezembro de 2022 (a não ser no teste que os inclui)."""
    dentro = (dias >= pd.Timestamp(inicio)) & (dias < pd.Timestamp(fim))
    return dentro if com_pandemia else dentro & ~((dias >= FIM) & (dias < VOLTA))


# --- exposição ------------------------------------------------------------------------------

def desvio_regional(ar: pd.DataFrame, parametro: str, dias: pd.DatetimeIndex, bruta=False) -> pd.Series:
    """Média das estações, cada uma descontada da própria média no ano (com pelo menos 180 dias).

    bruta=True dá a média regional simples, sem corrigir a entrada e a saída de estações.
    """
    e = ar[ar["parametro"] == parametro]
    if bruta:
        return e.groupby("data")["valor"].mean().reindex(dias)
    g = e.groupby(["estacao", e["data"].dt.year])["valor"]
    e = e.assign(desvio=e["valor"] - g.transform("mean"))[g.transform("size") >= 180]
    return e.groupby("data")["desvio"].mean().reindex(dias)


def media_movel(serie: pd.Series, dias=6) -> pd.Series:
    """Média do dia e dos anteriores; admite um valor faltando."""
    return serie.rolling(dias, min_periods=max(1, dias - 1)).mean()


def curva(x, graus=3) -> np.ndarray:
    """Spline cúbica natural, com nós nos quantis, padronizada."""
    x = np.asarray(x, float)
    nos = np.quantile(x, np.linspace(0, 1, graus + 1))
    fim = nos[-1]

    def d(j):
        return (np.maximum(x - nos[j], 0) ** 3 - np.maximum(x - fim, 0) ** 3) / (fim - nos[j])

    colunas = np.column_stack([x] + [d(j) - d(graus - 1) for j in range(graus - 1)])
    return (colunas - colunas.mean(axis=0)) / colunas.std(axis=0)


# --- análise diária -------------------------------------------------------------------------

@dataclass
class Resultado:
    b: float          # log da razão de taxas por unidade da exposição
    erro: float
    oscilacao: float  # distância entre os quartis da exposição
    n: int            # dias ou meses
    internacoes: int
    dispersao: float
    autocorrelacao: float = np.nan
    residuos: pd.Series | None = None

    def efeito(self, tamanho=1.0) -> tuple[float, float, float]:
        """Variação percentual e intervalo de 95% para um aumento de `tamanho` na exposição."""
        return tuple(np.expm1((self.b + k * self.erro) * tamanho) * 100 for k in (0, -Z, Z))


def montar(exposicao, contagens, temperatura, umidade, periodo, extras=None, sem_dia_1=True, graus_temperatura=3):
    """Tabela dos dias comparáveis, matriz do modelo (a exposição é a 1ª coluna) e estrato de cada dia.

    A exposição entra em dezenas de unidades: o coeficiente já é por +10 µg/m³.
    extras: outras séries na mesma conta (outro poluente, o dia seguinte).
    """
    dias = contagens.index
    d = pd.DataFrame({"x": exposicao / 10, "y": contagens, "t": temperatura, "u": umidade,
                      "feriado": dias.isin(list(feriados(range(dias[0].year, dias[-1].year + 1)))).astype(float),
                      "estrato": dias.year * 1000 + dias.month * 10 + dias.day_of_week}, index=dias)
    nomes = list(extras or {})
    for nome in nomes:
        d[nome] = extras[nome]
    d = d[periodo & ((dias.day != 1) | (not sem_dia_1))].dropna()
    g = d.groupby("estrato")["y"]
    d = d[(g.transform("size") >= 2) & (g.transform("sum") > 0)]
    A = np.column_stack([d["x"]] + [d[n] for n in nomes] + [curva(d["t"], graus_temperatura), curva(d["u"]), d["feriado"]])
    return d, A.astype(float), pd.factorize(d["estrato"])[0]


def poisson_condicional(y, A, ids):
    """Coeficientes, matriz de informação, dispersão e média esperada; o nível de cada estrato sai da conta."""
    G = ids.max() + 1

    def soma(v):
        return np.bincount(ids, v, G)

    b = np.zeros(A.shape[1])
    for _ in range(50):
        e = np.exp(A @ b)
        m = e * (soma(y) / soma(e))[ids]
        w = np.where(m > 0, m, 1e-12)
        total = soma(w)
        centrada = A - np.column_stack([soma(A[:, j] * w) / total for j in range(A.shape[1])])[ids]
        H = (centrada * w[:, None]).T @ centrada
        passo = np.linalg.solve(H, centrada.T @ (y - m))
        b = b + passo
        if abs(passo).max() < 1e-9:
            break
    phi = ((y - m) ** 2 / w).sum() / (len(y) - (soma(y) > 0).sum() - A.shape[1])
    return b, H, phi, m


def resultado(d, b, covariancia, phi, m, coluna=0, serie=None) -> Resultado:
    x = d["x"] if serie is None else d[serie]
    residuo = pd.Series((d["y"] - m) / np.sqrt(m * phi), index=d.index)
    vespera = residuo.shift(1, freq="D").reindex(residuo.index)
    return Resultado(b[coluna], np.sqrt(covariancia[coluna, coluna]), np.subtract(*np.percentile(x, [75, 25])), len(d),
                     int(d["y"].sum()), phi, residuo.corr(vespera), residuo)


def ajustar(d, A, ids, coluna=0, serie=None) -> Resultado:
    """O modelo principal: cada dia contra os outros do mesmo ano, mês e dia da semana."""
    b, H, phi, m = poisson_condicional(d["y"].to_numpy(float), A, ids)
    return resultado(d, b, phi * np.linalg.inv(H), phi, m, coluna, serie)


def ajustar_com_vespera(d, A, ids) -> Resultado:
    """O mesmo modelo, com o resíduo da véspera (zero quando a véspera não está na conta)."""
    r = ajustar(d, A, ids).residuos
    vespera = r.shift(1, freq="D").reindex(r.index).fillna(0).to_numpy()
    return ajustar(d, np.column_stack([A, vespera]), ids)


def curva_de_tempo(dias: pd.DatetimeIndex, por_ano=7) -> np.ndarray:
    """B-splines cúbicas, com `por_ano` graus de liberdade por ano; cada trecho do período tem a sua curva."""
    blocos = []
    for dentro in (dias < FIM, dias >= FIM):
        if not dentro.any():
            continue
        t = (dias[dentro] - dias[dentro][0]).days.to_numpy(float)
        graus = max(4, round(por_ano * (t[-1] + 1) / 365.25))
        nos = np.concatenate([[0.0] * 3, np.linspace(0, t[-1], graus - 2), [t[-1]] * 3])
        bloco = np.zeros((len(dias), graus))
        bloco[dentro] = BSpline.design_matrix(t, nos, 3).toarray()
        blocos.append(bloco)
    return np.hstack(blocos)


def ajustar_curva_de_tempo(d, A) -> Resultado:
    """Teste: curva suave de tempo e dia da semana no lugar do estrato."""
    semana = pd.get_dummies(d.index.day_of_week).to_numpy(float)[:, 1:]
    X = np.column_stack([A, semana, curva_de_tempo(d.index)])
    y = d["y"].to_numpy(float)
    b, m = poisson(y, X, np.ones(len(y)))
    phi = ((y - m) ** 2 / m).sum() / (len(y) - np.linalg.matrix_rank(X))
    return resultado(d, b, phi * np.linalg.pinv((X * m[:, None]).T @ X), phi, m)


# --- análise mensal -------------------------------------------------------------------------

def mes_de(datas) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(datas).to_period("M").to_timestamp()


def internacoes_do_mes(contagens: pd.Series, regra="mês anterior") -> pd.DataFrame:
    """Total e número de dias por mês. O dia 1º conta no mês anterior (decisão do PO), no próprio, ou fica fora."""
    d = contagens.index
    t = pd.DataFrame({"mes": mes_de(d - pd.Timedelta(days=1)) if regra == "mês anterior" else mes_de(d),
                      "y": contagens.to_numpy(), "dia": d.day})
    t = t[t["dia"] != 1] if regra == "fora" else t
    return t.groupby("mes")["y"].agg(y="sum", dias="size")


def razao_a_media(tabela: pd.DataFrame, minimo=1) -> pd.Series:
    """Cada ponto dividido pela própria média; o valor do mês é a média dos pontos."""
    g = tabela.assign(r=tabela["valor"] / tabela.groupby("ponto")["valor"].transform("mean")).groupby("mes")["r"]
    return g.mean()[g.size() >= minimo]


def calendario(indice) -> np.ndarray:
    return np.column_stack([pd.get_dummies(indice.month).to_numpy(), pd.get_dummies(indice.year).to_numpy()[:, 1:]]).astype(float)


def montar_mes(exposicao, internacoes, temperatura, umidade, extra=None):
    d = pd.DataFrame({"x": exposicao, "y": internacoes["y"], "dias": internacoes["dias"], "t": temperatura, "u": umidade})
    if extra is not None:
        d["extra"] = extra
    d = d.dropna()
    controles = [calendario(d.index)] + [((d[c] - d[c].mean()) / d[c].std()).to_numpy() for c in d.columns.drop(["x", "y", "dias"])]
    return d, np.column_stack(controles)


def poisson(y, X, dias):
    """Poisson com nível proporcional aos dias; devolve os coeficientes e a média esperada."""
    mu = np.maximum(y, 1.0)
    eta = np.log(mu)
    for _ in range(50):
        w = np.sqrt(mu)
        b = np.linalg.lstsq(X * w[:, None], (eta - np.log(dias) + (y - mu) / mu) * w, rcond=None)[0]
        nova = X @ b + np.log(dias)
        parou = abs(nova - eta).max() < 1e-10
        eta = nova
        mu = np.exp(eta)
        if parou:
            break
    return b, mu


def erro_calibrado(d, X, sorteios=1000, rho=0.45, semente=61) -> tuple[float, float]:
    """Dispersão e erro do efeito, medido em séries simuladas sem efeito, com a dispersão e a autocorrelação entre meses."""
    y, dias, x = d["y"].to_numpy(float), d["dias"].to_numpy(float), d["x"].to_numpy() - 1
    _, mu = poisson(y, X, dias)
    phi = ((y - mu) ** 2 / mu).sum() / (len(y) - np.linalg.matrix_rank(X))
    s = np.sqrt(np.log1p(max(phi - 1, 0) / mu.mean()))
    passo = rho ** np.diff(d.index.year * 12 + d.index.month)  # meses distantes, como os da pandemia, quase não se ligam
    sorteio = np.random.default_rng(semente)
    completo = np.column_stack([x, X])
    estimativas = []
    for _ in range(sorteios):
        z = np.zeros(len(mu))
        z[0] = sorteio.normal()
        for i in range(1, len(mu)):
            z[i] = passo[i - 1] * z[i - 1] + np.sqrt(1 - passo[i - 1] ** 2) * sorteio.normal()
        falso = sorteio.poisson(mu * np.exp(z * s - s * s / 2)).astype(float)
        estimativas.append(poisson(falso, completo, dias)[0][0])
    return phi, float(np.std(estimativas))


def ajustar_mes(d, X, sorteios=1000) -> Resultado:
    """Efeito da exposição do mês, com o intervalo calibrado por simulação."""
    b, mu = poisson(d["y"].to_numpy(float), np.column_stack([d["x"] - 1, X]), d["dias"].to_numpy(float))
    phi, erro = erro_calibrado(d, X, sorteios)
    residuo = pd.Series((d["y"] - mu) / np.sqrt(mu * phi), index=d.index)
    anterior = residuo.shift(1, freq="MS").reindex(residuo.index)
    return Resultado(b[0], erro, np.subtract(*np.percentile(d["x"], [75, 25])), len(d), int(d["y"].sum()), phi,
                     residuo.corr(anterior), residuo)


# --- a regra da ADR 0013 --------------------------------------------------------------------

def classificar(principal: Resultado, sensibilidade: dict[str, Resultado], controles: dict[str, Resultado]) -> tuple[str, list[str]]:
    """Como o resultado principal se escreve, e o que falhou."""
    _, baixo, alto = principal.efeito()
    if alto < 0:
        return "Intervalo todo negativo", []
    if baixo <= 0:
        return "Inconclusivo", []
    falhas = [f"o sinal virou em: {n}" for n, r in sensibilidade.items() if r.b <= 0]
    for n, r in controles.items():
        _, b, a = r.efeito()
        if not b <= 0 <= a:
            falhas.append(f"o controle negativo mostrou efeito: {n}")
    return ("Indício, sem confirmação", falhas) if falhas else ("Associação", [])
