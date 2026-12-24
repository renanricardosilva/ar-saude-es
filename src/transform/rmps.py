"""Rede manual de poeira sedimentável (RMPS) da Grande Vitória: planilha do IEMA para a silver.

A planilha traz a deposição mensal por ponto, e a situação de cada medição está na COR da
célula, conforme a aba "Legenda de Cores". A aba "Ocorrências" explica o motivo em texto.
Regras e contrato: ADR 0010.

Uso: python -m src.transform.rmps
"""
from __future__ import annotations

import csv
import logging
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import openpyxl
import pandas as pd

from src.nuvem.copia_local import BronzeIncompleta, exigir_completa

log = logging.getLogger(__name__)

RAIZ = Path(__file__).resolve().parents[2]
PLANILHA = RAIZ / "data" / "bronze" / "rmps" / "rmps_rgv_consolidado.xlsx"
SILVER = RAIZ / "data" / "silver" / "deposicao_mensal" / "rmps.parquet"
PONTOS = RAIZ / "data" / "referencia" / "pontos_rmps.csv"
UNIDADE = "g/m²/30 dias"

# Texto da legenda -> marca. As cores são lidas da própria aba, não fixadas aqui.
LEGENDA = {
    "Presença de obras próximo à estação": "obras",
    "Abaixo do limite de quantificação": "abaixo_lq",
    "Área não pavimentada/Proximidade a estradas não pavimentadas": "area_nao_pavimentada",
    'Outros (ver descrição na aba "Ocorrências")': "outros",
}
# Segundo amarelo, fora da legenda: nas 40 células, a ocorrência do mês é de obras (ADR 0010)
CORES_EXTRAS = {"FFF2F808": "obras"}
CORES_DE_FUNDO = {None, "FFE5F4F7", "FFBDE1E9"}   # listras da tabela, sem significado
COLUNAS_SILVER = ["fonte", "id_ponto", "mes", "valor", "unidade", "marca", "censurado", "obras",
                  "area_nao_pavimentada", "ocorrencia", "arquivo_origem", "carregado_em"]


class PlanilhaDesconhecida(ValueError):
    """A planilha mudou de um jeito que o leitor não reconhece."""


def cor(celula) -> str | None:
    """Cor de preenchimento: o RGB, ou o tema com a tonalidade (as duas formas aparecem)."""
    if celula.fill.fill_type is None:
        return None
    c = celula.fill.fgColor
    return f"tema{c.theme}{c.tint:+.2f}" if c.type == "theme" else str(c.rgb)


def ler_legenda(aba) -> dict[str, str]:
    """Cor -> marca, pela aba da legenda: a cor fica na célula à esquerda do texto."""
    marcas = {}
    for linha in aba.iter_rows():
        for amostra, texto in zip(linha, linha[1:]):
            if texto.value is None:
                continue
            if str(texto.value).strip() not in LEGENDA:
                raise PlanilhaDesconhecida(f"legenda nova: {texto.value!r}")
            marcas[cor(amostra)] = LEGENDA[str(texto.value).strip()]
    if set(marcas.values()) != set(LEGENDA.values()):
        raise PlanilhaDesconhecida(f"legenda incompleta: {marcas}")
    return marcas | CORES_EXTRAS


def carregar_pontos(caminho: Path = PONTOS) -> list[dict]:
    with open(caminho, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _mes(valor) -> pd.Timestamp:
    """Primeiro dia do mês. Nas ocorrências, parte das datas "escorrega" (02/01/2015, 11/05/2021)."""
    if not isinstance(valor, datetime):
        raise PlanilhaDesconhecida(f"mês que não é data: {valor!r}")
    return pd.Timestamp(valor.year, valor.month, 1)


def ler_serie(aba, marcas: dict[str, str], pontos: list[dict]) -> pd.DataFrame:
    """Uma linha por ponto e mês, com o valor e a marca da cor."""
    por_rotulo = {p["rotulo_serie"]: p["id_ponto"] for p in pontos}
    if str(aba["A1"].value).strip() != "Pontos":
        raise PlanilhaDesconhecida("a série não começa por 'Pontos'")
    colunas = {}
    for celula in aba[1][1:]:
        if celula.value is None:
            break
        if str(celula.value) not in por_rotulo:
            raise PlanilhaDesconhecida(f"ponto novo na série: {celula.value!r}")
        colunas[celula.column] = por_rotulo[str(celula.value)]
    primeira = next((i for i in range(2, aba.max_row + 1) if isinstance(aba.cell(i, 1).value, datetime)), None)
    if primeira is None:
        raise PlanilhaDesconhecida("nenhum mês na coluna A")

    linhas = []
    for i in range(primeira, aba.max_row + 1):
        if aba.cell(i, 1).value is None:
            continue
        mes = _mes(aba.cell(i, 1).value)
        for j, ponto in colunas.items():
            c = aba.cell(i, j)
            tom = cor(c)
            if tom not in marcas and tom not in CORES_DE_FUNDO:
                raise PlanilhaDesconhecida(f"cor fora da legenda em {c.coordinate}: {tom}")
            if c.value is not None and not isinstance(c.value, (int, float)):
                raise PlanilhaDesconhecida(f"valor que não é número em {c.coordinate}: {c.value!r}")
            linhas.append((ponto, mes, c.value, marcas.get(tom)))
    df = pd.DataFrame(linhas, columns=["id_ponto", "mes", "valor", "marca"])
    df["valor"] = df["valor"].astype("float64")
    return df


def ler_ocorrencias(aba, pontos: list[dict]) -> pd.DataFrame:
    """Texto da ocorrência por ponto e mês (só as preenchidas)."""
    por_rotulo = {p["rotulo_ocorrencias"]: p["id_ponto"] for p in pontos}
    inicio = next((i for i in range(1, aba.max_row + 1) if aba.cell(i, 1).value == "Mês da Coleta"), None)
    if inicio is None:
        raise PlanilhaDesconhecida("cabeçalho 'Mês da Coleta' não encontrado nas ocorrências")
    linhas = []
    for mes, rotulo, _nome, _bairro, texto in aba.iter_rows(min_row=inicio + 1, max_col=5, values_only=True):
        if mes is None and rotulo is None:
            continue
        if rotulo not in por_rotulo:
            raise PlanilhaDesconhecida(f"ponto novo nas ocorrências: {rotulo!r}")
        if texto is not None and str(texto).strip():
            linhas.append((por_rotulo[rotulo], _mes(mes), re.sub(r"\s+", " ", str(texto)).strip()))
    return pd.DataFrame(linhas, columns=["id_ponto", "mes", "ocorrencia"])


def juntar(serie: pd.DataFrame, ocorrencias: pd.DataFrame, arquivo: str) -> pd.DataFrame:
    """Liga a ocorrência à medição e guarda os meses com valor, marca ou ocorrência."""
    for nome, tabela in (("série", serie), ("ocorrências", ocorrencias)):
        if tabela.duplicated(["id_ponto", "mes"]).any():
            raise PlanilhaDesconhecida(f"{nome}: ponto e mês repetidos")
    df = serie.merge(ocorrencias, on=["id_ponto", "mes"], how="outer", indicator=True)
    soltas = df[df["_merge"] == "right_only"]
    if len(soltas):
        raise PlanilhaDesconhecida(f"{len(soltas)} ocorrências sem mês correspondente na série")
    df = df[df[["valor", "marca", "ocorrencia"]].notna().any(axis=1)].copy()
    texto = df["ocorrencia"].fillna("").str.lower()
    # a cor e o texto se completam: há 8 ocorrências de interferência em células sem cor
    df["obras"] = df["marca"].eq("obras") | texto.str.contains(r"\bobras?\b")
    df["area_nao_pavimentada"] = (df["marca"].eq("area_nao_pavimentada")
                                  | texto.str.contains("não pavimentada|sem pavimentação"))
    df["censurado"] = df["marca"].eq("abaixo_lq")
    df["fonte"], df["unidade"], df["arquivo_origem"] = "rmps", UNIDADE, arquivo
    df["carregado_em"] = datetime.now(timezone.utc)
    return df[COLUNAS_SILVER].sort_values(["id_ponto", "mes"]).reset_index(drop=True)


def ler_rmps(caminho: Path = PLANILHA, pontos: list[dict] | None = None) -> pd.DataFrame:
    pontos = carregar_pontos() if pontos is None else pontos
    livro = openpyxl.load_workbook(caminho, data_only=True)
    marcas = ler_legenda(livro["Legenda de Cores"])
    return juntar(ler_serie(livro["Série Histórica"], marcas, pontos),
                  ler_ocorrencias(livro["Ocorrências"], pontos), Path(caminho).name)


def conferir_fim(df: pd.DataFrame, pontos: list[dict]) -> list[str]:
    """Pontos em que o último mês com valor não bate com o `fim` da referência."""
    ultimo = df[df["valor"].notna()].groupby("id_ponto")["mes"].max()
    return [f"{p['id_ponto']}: fim {p['fim']} na referência, último valor em {ultimo[p['id_ponto']]:%Y-%m}"
            for p in pontos if p["fim"] and f"{ultimo[p['id_ponto']]:%Y-%m}" != p["fim"]]


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    caminho = Path(argv[0]) if argv else PLANILHA
    if not argv:
        try:
            exigir_completa("rmps/")
        except BronzeIncompleta as erro:
            log.error("silver mantida como estava: %s", erro)
            return 1
    df = ler_rmps(caminho)
    for aviso in conferir_fim(df, carregar_pontos()):
        log.warning("conferir a desativação de %s", aviso)
    SILVER.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(SILVER, index=False)
    com_valor = df[df["valor"].notna()]
    log.info("%s linhas na silver, %s medições em %s pontos, de %s a %s", len(df), len(com_valor),
             com_valor["id_ponto"].nunique(), f"{com_valor['mes'].min():%Y-%m}", f"{com_valor['mes'].max():%Y-%m}")
    log.info("marcas pela cor: %s; com ocorrência: %s; sem valor, com motivo: %s",
             df["marca"].value_counts().to_dict(), int(df["ocorrencia"].notna().sum()), int(df["valor"].isna().sum()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
