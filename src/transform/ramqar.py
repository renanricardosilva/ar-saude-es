"""Leitor da RAMQAr: planilhas anuais da rede automática (bronze) para a tabela
longa de medições horárias (silver).

Cobre a família de formatos com coluna "Flag" (2001 a junho de 2025) e o formato
"Multi-Estação – Série Horária" (desde julho de 2025), reconhecido pelo título.

Regras: ADR 0002 (validade), ADR 0003 (contrato e horário) e ADR 0008 (unidades).
"""

import argparse
import csv
import logging
import re
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

import openpyxl
import pandas as pd
import xlrd
from openpyxl.utils.datetime import from_excel

from src.nuvem.bronze_azure import substituidos
from src.nuvem.copia_local import BronzeIncompleta, exigir_completa

log = logging.getLogger(__name__)

REFERENCIA = Path("data/referencia")
BRONZE_RGV = Path("data/bronze/ramqar/rgv")
SILVER = Path("data/silver/medicao_horaria")

FUSO_LOCAL = timezone(timedelta(hours=-3))  # UTC-3 fixo (ADR 0003)
SENTINELAS = [99999.0, -9999.0]
TITULO_MULTIESTACAO = "Multi-Estação"
# 1 ppm de CO a 25 °C e 760 mmHg, as condições de referência da Conama 506/2024 (ADR 0008)
FATORES = {("CO", "µg/m³", "ppm"): 1 / 1145.6}
CATEGORIAS_EXCLUIDAS = {"Controle Operacional"}
FLAGS_CENSURADAS = {"VA", "VO"}
UNIDADES_MULTIESTACAO = {"ug/m3": "µg/m³", "C°": "°C", "%RH": "%", "mb": "mbar", "watt/m2": "W/m²",
                         "graus": "°", "Y/N": "°"}
LINHAS_DE_BUSCA = 30  # o cabeçalho é procurado nas primeiras linhas
COLUNAS_SILVER = [
    "fonte", "origem", "id_estacao", "parametro", "unidade",
    "hora_inicio_utc", "data_local", "valor_bruto", "flag", "classe_flag",
    "valor_validado", "censurado", "arquivo_origem", "carregado_em",
]


class FormatoDesconhecido(Exception):
    """A planilha não segue nenhum dos formatos conhecidos."""


# ---------------------------------------------------------------- leitura

def ler_grade(caminho: Path) -> list[list]:
    """Lê a primeira aba inteira como lista de linhas.

    Em .xls, células de data viram datetime. Em .xlsx, ignora a dimensão
    declarada no arquivo, que pode estar errada (caso de 2021).
    """
    caminho = Path(caminho)
    if caminho.suffix.lower() == ".xls":
        livro = xlrd.open_workbook(caminho)
        aba = livro.sheet_by_index(0)
        grade = []
        for i in range(aba.nrows):
            tipos = aba.row_types(i)
            valores = aba.row_values(i)
            grade.append([
                xlrd.xldate_as_datetime(v, livro.datemode) if t == xlrd.XL_CELL_DATE else v
                for v, t in zip(valores, tipos)
            ])
        return grade
    livro = openpyxl.load_workbook(caminho, read_only=True, data_only=True)
    aba = livro.worksheets[0]
    aba.reset_dimensions()
    grade = [list(linha) for linha in aba.iter_rows(values_only=True)]
    livro.close()
    return grade


def _texto(valor) -> str:
    if valor is None:
        return ""
    t = unicodedata.normalize("NFKC", str(valor)).replace("\u03bc", "\u00b5")  # NFKC troca o µ pelo grego
    return " ".join(t.split())


def localizar_cabecalho(grade: list[list]) -> int:
    """Índice da linha de unidades: a primeira que contém uma célula "Flag"."""
    for i, linha in enumerate(grade[:LINHAS_DE_BUSCA]):
        if any(_texto(c) == "Flag" for c in linha):
            if i < 6:
                raise FormatoDesconhecido(f"linha de unidades {i} sem as 6 linhas de cabeçalho acima")
            return i
    raise FormatoDesconhecido("nenhuma célula 'Flag' nas primeiras linhas")


def _preencher(linha: list) -> list:
    """Repete o último valor não vazio para a direita (células mescladas)."""
    saida, ultimo = [], ""
    for c in linha:
        t = _texto(c)
        if t:
            ultimo = t
        saida.append(ultimo)
    return saida


def montar_colunas(grade: list[list], linha_unidades: int) -> list[dict]:
    """Descreve cada par (valor, flag) a partir das 7 linhas de cabeçalho."""
    largura = max(len(l) for l in grade[linha_unidades - 6: linha_unidades + 1])
    def linha(k):
        l = list(grade[linha_unidades + k])
        return l + [None] * (largura - len(l))
    estacao, categoria, _, parametro = (_preencher(linha(k)) for k in (-6, -5, -4, -3))
    unidades = [_texto(c) for c in linha(0)]
    colunas = []
    for i, u in enumerate(unidades):
        if not u.startswith("Valor"):
            continue
        if i + 1 >= largura or unidades[i + 1] != "Flag":
            raise FormatoDesconhecido(f"coluna {i}: '{u}' sem coluna Flag ao lado")
        colunas.append({
            "col_valor": i, "col_flag": i + 1,
            "estacao_original": estacao[i], "categoria": categoria[i],
            "parametro_original": parametro[i], "unidade": normalizar_unidade(u),
        })
    if not colunas:
        raise FormatoDesconhecido("nenhuma coluna 'Valor'")
    return colunas


def normalizar_unidade(rotulo: str) -> str:
    """'Valor [µg/m3]' -> 'µg/m³'."""
    m = re.search(r"\[(.*)\]", rotulo)
    u = m.group(1).strip() if m else ""
    return u.replace("m3", "m³").replace("m2", "m²")


def codigo_estacao(nome: str) -> str:
    """'RAMQAr 1 - Laranjeiras', 'Estação 1 - ...' e 'EMQAr - RGV1 (...)' -> 'RGV1'."""
    t = _texto(nome)
    m = re.search(r"\bRGV\s*(\d+)", t) or re.match(r"(?:RAMQAr|Estação)\s*(\d+)\b", t)
    if not m:
        raise FormatoDesconhecido(f"estação não reconhecida: '{t}'")
    return f"RGV{int(m.group(1))}"


def converter_data(valor) -> datetime | None:
    """Carimbo local, sem fuso, arredondado ao minuto."""
    if valor is None or valor == "":
        return None
    if isinstance(valor, datetime):
        dt = valor
    elif isinstance(valor, (int, float)):
        dt = from_excel(valor)
    else:
        t = _texto(valor)
        for formato in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M"):
            try:
                dt = datetime.strptime(t, formato)
                break
            except ValueError:
                continue
        else:
            return None
    return (dt + timedelta(seconds=30)).replace(second=0, microsecond=0)


# ------------------------------------------------------------ referências

def carregar_classes_flag(pasta: Path = REFERENCIA) -> dict[str, str]:
    with open(pasta / "flags_ramqar.csv", encoding="utf-8") as f:
        return {l["id_flag"].strip(): l["validacao"].strip() for l in csv.DictReader(f)}


def carregar_nomes_parametro(pasta: Path = REFERENCIA) -> dict[str, str | None]:
    """Nome normalizado (sem acento, minúsculo) -> código; None = ignorar."""
    nomes: dict[str, str | None] = {}
    with open(pasta / "parametros.csv", encoding="utf-8") as f:
        for l in csv.DictReader(f):
            nomes[_chave(l["nome_ramqar"])] = l["parametro"]
    with open(pasta / "parametros_nomes.csv", encoding="utf-8") as f:
        for l in csv.DictReader(f):
            nomes[_chave(l["nome_original"])] = l["parametro"] or None
    return nomes


def carregar_unidades(pasta: Path = REFERENCIA, coluna: str = "unidade_ramqar") -> dict[str, str]:
    """Código do parâmetro -> unidade nas planilhas com Flag (ou a do projeto, coluna="unidade")."""
    with open(pasta / "parametros.csv", encoding="utf-8") as f:
        return {l["parametro"]: normalizar_unidade(f"[{_texto(l[coluna])}]") for l in csv.DictReader(f)}


def carregar_nomes_multiestacao(pasta: Path = REFERENCIA) -> dict[tuple[str, str], str | None]:
    """(nome, unidade) no formato Multi-Estação -> código; None = ignorar a coluna."""
    with open(pasta / "parametros_multiestacao.csv", encoding="utf-8") as f:
        return {(_texto(l["nome_original"]), _texto(l["unidade_original"])): l["parametro"] or None
                for l in csv.DictReader(f)}


def _chave(nome: str) -> str:
    t = unicodedata.normalize("NFKD", _texto(nome))
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", "", t).casefold()


# ------------------------------------------------------------- regras

def aplicar_regras(df: pd.DataFrame, classes: dict[str, str]) -> pd.DataFrame:
    """ADR 0002: classe da flag, valor validado e censura."""
    flag = df["flag"].fillna("").astype(str).str.strip()
    classe = flag.map(classes)
    classe = classe.where(flag != "", "V")
    desconhecidas = sorted(set(flag[classe.isna() & (flag != "")]))
    if desconhecidas:
        log.warning("flags fora da legenda, tratadas como inválidas: %s", desconhecidas)
    valor = pd.to_numeric(df["valor_bruto"], errors="coerce")
    valido = (classe == "V") & valor.notna() & ~valor.isin(SENTINELAS)
    df = df.assign(
        flag=flag.where(flag != "", None),
        classe_flag=classe,
        valor_bruto=valor,
        valor_validado=valor.where(valido),
        censurado=flag.isin(FLAGS_CENSURADAS),
    )
    return df


def converter_unidades(df: pd.DataFrame, referencia: dict[str, str]) -> pd.DataFrame:
    """ADR 0008: leva cada parâmetro à unidade do projeto; as sentinelas ficam como vieram."""
    destino = df["parametro"].map(referencia)
    df = df.copy()
    for (parametro, de, para), fator in FATORES.items():
        linhas = (df["parametro"] == parametro) & (df["unidade"] == de) & (destino == para)
        medidas = linhas & ~df["valor_bruto"].isin(SENTINELAS)
        df.loc[medidas, ["valor_bruto", "valor_validado"]] *= fator
        df.loc[linhas, "unidade"] = para
    erradas = df.loc[df["unidade"] != destino, ["parametro", "unidade"]].drop_duplicates()
    if len(erradas):
        raise FormatoDesconhecido(f"unidades sem conversão definida: {erradas.values.tolist()}")
    return df


def converter_horario(carimbos: pd.Series, minuto: int = 30) -> tuple[pd.Series, pd.Series]:
    """ADR 0003: carimbo local (UTC-3) -> início da hora em UTC.

    O carimbo :30 (planilhas com Flag) marca o meio da hora; o :00 (Multi-Estação), o início.
    """
    if not (carimbos.dt.minute == minuto).all():
        raise FormatoDesconhecido(f"carimbos fora do minuto :{minuto:02d}")
    inicio = (carimbos - pd.Timedelta(minutes=minuto)).dt.tz_localize(FUSO_LOCAL).dt.tz_convert("UTC")
    data_local = inicio.dt.tz_convert(FUSO_LOCAL).dt.date
    return inicio, data_local


# ------------------------------------------------------------- principal

def ler_ramqar(caminho: Path, grade: list[list] | None = None,
               classes: dict | None = None, nomes: dict | None = None,
               unidades: dict | None = None) -> pd.DataFrame:
    """Planilha da RAMQAr -> DataFrame no contrato da silver (ADR 0003)."""
    caminho = Path(caminho)
    grade = ler_grade(caminho) if grade is None else grade
    classes = carregar_classes_flag() if classes is None else classes
    if grade and grade[0] and _texto(grade[0][0]).startswith(TITULO_MULTIESTACAO):
        return _finalizar(_ler_multiestacao(grade), classes, minuto=0, arquivo=caminho.name)
    nomes = carregar_nomes_parametro() if nomes is None else nomes
    unidades = carregar_unidades() if unidades is None else unidades

    u = localizar_cabecalho(grade)
    colunas = montar_colunas(grade, u)
    dados = [l for l in grade[u + 1:] if l and any(c not in (None, "") for c in l)]
    col_data = next((j for j, c in enumerate(dados[0]) if converter_data(c)), None)
    if col_data is None:
        raise FormatoDesconhecido("coluna de data não encontrada")
    carimbos = pd.Series([converter_data(l[col_data]) if col_data < len(l) else None for l in dados])

    partes, desconhecidos = {}, set()
    for c in colunas:
        if c["categoria"] in CATEGORIAS_EXCLUIDAS:
            continue
        chave = _chave(c["parametro_original"])
        if chave not in nomes:
            desconhecidos.add(c["parametro_original"])
            continue
        parametro = nomes[chave]
        if parametro is None:  # nome marcado para ignorar (ex.: índice calculado)
            continue
        estacao = codigo_estacao(c["estacao_original"])
        parte = pd.DataFrame({
            "id_estacao": estacao,
            "parametro": parametro,
            "unidade": c["unidade"],
            "carimbo": carimbos,
            "valor_bruto": [l[c["col_valor"]] if c["col_valor"] < len(l) else None for l in dados],
            "flag": [l[c["col_flag"]] if c["col_flag"] < len(l) else None for l in dados],
        })
        partes.setdefault((estacao, parametro), []).append(parte)
    if desconhecidos:
        raise FormatoDesconhecido(f"parâmetros sem código em data/referencia: {sorted(desconhecidos)}")

    escolhidas = [_escolher_coluna(k, ps, unidades) for k, ps in partes.items()]
    escolhidas = [p for p in escolhidas if not p["valor_bruto"].isna().all() or not p["flag"].isna().all()]
    return _finalizar(pd.concat(escolhidas, ignore_index=True), classes, minuto=30, arquivo=caminho.name)


def _finalizar(df: pd.DataFrame, classes: dict, minuto: int, arquivo: str) -> pd.DataFrame:
    """Passos comuns aos dois formatos: vazios, validade, unidade e horário."""
    df = df[df["carimbo"].notna()]
    vazio_valor = df["valor_bruto"].isna() | (df["valor_bruto"].astype(str).str.strip() == "")
    vazio_flag = df["flag"].isna() | (df["flag"].astype(str).str.strip() == "")
    df = df[~(vazio_valor & vazio_flag)].copy()  # célula sem valor e sem flag não informa nada
    df["carimbo"] = pd.to_datetime(df["carimbo"])

    df = aplicar_regras(df, classes)
    df = converter_unidades(df, carregar_unidades(coluna="unidade"))
    df["hora_inicio_utc"], df["data_local"] = converter_horario(df["carimbo"], minuto)
    df["fonte"], df["origem"] = "ramqar", "validado"
    df["arquivo_origem"] = arquivo
    df["carregado_em"] = pd.Timestamp.now(tz="UTC")
    return df[COLUNAS_SILVER].reset_index(drop=True)


def _ler_multiestacao(grade: list[list], nomes: dict | None = None) -> pd.DataFrame:
    """Formato novo: título; estação; "parâmetro (unidade)" e "Status parâmetro"; dados."""
    nomes = carregar_nomes_multiestacao() if nomes is None else nomes
    if len(grade) < 4:
        raise FormatoDesconhecido("planilha Multi-Estação sem dados")
    largura = max(len(l) for l in grade[1:3])
    estacoes = _preencher(list(grade[1]) + [None] * (largura - len(grade[1])))
    rotulos = [_texto(c) for c in grade[2]] + [""] * (largura - len(grade[2]) + 1)
    dados = [l for l in grade[3:] if l and any(c not in (None, "") for c in l)]
    carimbos = pd.Series([converter_data(l[0]) for l in dados])
    fora = carimbos.notna() & (pd.to_datetime(carimbos).dt.minute != 0)
    if fora.any():
        log.warning("linhas fora da hora cheia, descartadas: %s", carimbos[fora].astype(str).tolist())
        carimbos = carimbos.where(~fora)

    def coluna(j):  # "-" é o vazio deste formato
        valores = (l[j] if j < len(l) else None for l in dados)
        return [None if _texto(v) == "-" else v for v in valores]

    partes, desconhecidos, vistos = [], set(), set()
    for j in range(1, largura):
        if not rotulos[j] or rotulos[j].startswith("Status"):
            continue
        m = re.fullmatch(r"(.+?) \((.+)\)", rotulos[j])
        if not m or not rotulos[j + 1].startswith("Status"):
            raise FormatoDesconhecido(f"coluna {j}: '{rotulos[j]}' sem unidade ou sem Status ao lado")
        if m.groups() not in nomes:
            desconhecidos.add(rotulos[j])
            continue
        parametro = nomes[m.groups()]
        if parametro is None:
            continue
        estacao = codigo_estacao(estacoes[j])
        if (estacao, parametro) in vistos:
            raise FormatoDesconhecido(f"{estacao}, {parametro}: mais de uma coluna")
        vistos.add((estacao, parametro))
        partes.append(pd.DataFrame({
            "id_estacao": estacao, "parametro": parametro,
            "unidade": UNIDADES_MULTIESTACAO.get(m.group(2), m.group(2)),
            "carimbo": carimbos, "valor_bruto": coluna(j), "flag": coluna(j + 1),
        }))
    if desconhecidos:
        raise FormatoDesconhecido(f"colunas sem código em data/referencia: {sorted(desconhecidos)}")
    return pd.concat(partes, ignore_index=True)


def _escolher_coluna(chave: tuple, partes: list[pd.DataFrame], unidades: dict) -> pd.DataFrame:
    """Uma coluna por estação e parâmetro.

    - Mantém a coluna na unidade original das planilhas (CO em µg/m³, e não a cópia
      em ppm do 1º semestre de 2025, que é calculada e perde as flags inválidas).
    - Colunas repetidas com conteúdo idêntico (blocos copiados em 2017) viram uma só.
    - Qualquer outra repetição é erro: exige decisão.
    """
    referencia = unidades.get(chave[1])
    na_unidade = [p for p in partes if p["unidade"].iloc[0] == referencia]
    if not na_unidade:
        raise FormatoDesconhecido(f"{chave}: unidade {partes[0]['unidade'].iloc[0]} diferente da referência {referencia}")
    if len(na_unidade) < len(partes):
        log.info("%s: colunas em outra unidade descartadas", chave)
    primeira = na_unidade[0]
    for outra in na_unidade[1:]:
        if not (primeira[["valor_bruto", "flag"]].equals(outra[["valor_bruto", "flag"]])):
            raise FormatoDesconhecido(f"{chave}: colunas repetidas com conteúdo diferente")
        log.info("%s: coluna repetida idêntica descartada", chave)
    return primeira


def diagnosticar(df: pd.DataFrame) -> dict:
    """Resumo para conferência: período, horas repetidas e buracos."""
    horas = df.drop_duplicates(["hora_inicio_utc"])["hora_inicio_utc"].sort_values()
    chave = ["id_estacao", "parametro", "hora_inicio_utc"]
    passos = horas.diff().dropna()
    return {
        "linhas": len(df),
        "inicio_utc": horas.min(), "fim_utc": horas.max(),
        "horas": len(horas),
        "repetidas": int(df.duplicated(chave).sum()),
        "buracos": int((passos > pd.Timedelta(hours=1)).sum()),
        "validas": int(df["valor_validado"].notna().sum()),
    }


def nome_da_parte(arquivo: str) -> str:
    """Nome, sem extensão, das partes da silver que vêm de uma planilha."""
    return re.sub(r"[^\w.-]+", "_", Path(arquivo).stem)


def retirar_substituidas(nomes: set[str], base: Path = SILVER) -> int:
    """Apaga da silver as partes de planilhas que o IEMA trocou por outra de nome diferente."""
    partes = [p for n in nomes for p in (base / "fonte=ramqar").glob(f"ano=*/{nome_da_parte(n)}.parquet")]
    for parte in partes:
        parte.unlink()
    return len(partes)


def salvar_silver(df: pd.DataFrame, base: Path = SILVER) -> list[Path]:
    """Grava em Parquet, particionado por fonte e ano; sobrescreve o arquivo do mesmo bronze."""
    nome = nome_da_parte(df["arquivo_origem"].iloc[0])
    gravados = []
    for ano, parte in df.groupby(df["hora_inicio_utc"].dt.year):
        pasta = base / "fonte=ramqar" / f"ano={ano}"
        pasta.mkdir(parents=True, exist_ok=True)
        destino = pasta / f"{nome}.parquet"
        parte.to_parquet(destino, index=False)
        gravados.append(destino)
    return gravados


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pasta", nargs="?", type=Path, help="outra pasta de planilhas, sem conferir o manifesto")
    parser.add_argument("--parcial", action="store_true",
                        help="lê só as planilhas presentes; a silver das demais fica como está")
    args = parser.parse_args(argv)
    if args.pasta is None and not args.parcial:
        try:
            exigir_completa("ramqar/rgv/")
        except BronzeIncompleta as erro:
            log.error("silver mantida como estava: %s Para ler só as presentes, use --parcial.", erro)
            return 1
    pasta = args.pasta or BRONZE_RGV
    classes, nomes, unidades = carregar_classes_flag(), carregar_nomes_parametro(), carregar_unidades()
    lidos, recusados = 0, 0
    antigas = set() if args.pasta else {Path(c).name for c in substituidos("ramqar/rgv/")}
    for arquivo in sorted(pasta.glob("*.xls*")):
        if arquivo.name in antigas:
            log.info("%s: pulada, o IEMA a trocou por outra planilha", arquivo.name)
            continue
        try:
            df = ler_ramqar(arquivo, classes=classes, nomes=nomes, unidades=unidades)
        except FormatoDesconhecido as erro:
            log.warning("%s: recusado (%s)", arquivo.name, erro)
            recusados += 1
            continue
        lidos += 1
        salvar_silver(df)
        d = diagnosticar(df)
        log.info("%s: %s linhas, %s horas (%s a %s), %s válidas, %s repetidas, %s buracos",
                 arquivo.name, d["linhas"], d["horas"], d["inicio_utc"], d["fim_utc"],
                 d["validas"], d["repetidas"], d["buracos"])
    if lidos and (retiradas := retirar_substituidas(antigas)):
        log.info("%s partes de planilhas substituídas saíram da silver", retiradas)
    log.info("%s arquivos lidos, %s recusados", lidos, recusados)
    return 0 if lidos else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
