"""Internações do SIH/SUS: arquivos RD do DATASUS (bronze) para a silver.

Fica uma linha por internação de causa respiratória (CID-10 J00-J99) ou circulatória
(I00-I99), com a data de internação, o município de residência e a faixa etária.
Regras e contrato: ADR 0007.

Uso: python -m src.transform.sih
"""
from __future__ import annotations

import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.ingestion.dbc import DbcInvalido, dbc_para_dbf
from src.nuvem.copia_local import BronzeIncompleta, exigir_completa

log = logging.getLogger(__name__)

BRONZE_SIH = Path("data/bronze/datasus/sih")
SILVER = Path("data/silver/internacao")

CAMPOS = ["N_AIH", "IDENT", "ANO_CMPT", "MES_CMPT", "DT_INTER", "DT_SAIDA", "MUNIC_RES", "MUNIC_MOV",
          "CNES", "DIAG_PRINC", "COD_IDADE", "IDADE", "SEXO", "MORTE", "CAR_INT"]
OPCIONAIS = {"CNES"}   # não existe nos arquivos mais antigos
ELETIVAS = ["01", "11"]  # 11 = eletiva em hospital-dia, só antes de 2008; os de urgência mudaram em 2008
GRUPOS = {"J": "respiratoria", "I": "circulatoria"}
SEXOS = {"1": "M", "2": "F", "3": "F"}
FAIXAS = ["<1", "1-4", "5-9", "10-19", "20-39", "40-59", "60-69", "70-79", "80+"]
INICIOS = [0, 1, 5, 10, 20, 40, 60, 70, 80, 200]
MESES_ATE_FECHAR = 3   # 98,6% das internações aparecem até 3 meses depois (ADR 0007)
COLUNAS_SILVER = [
    "fonte", "n_aih", "data_internacao", "data_saida", "municipio_residencia", "municipio_internacao",
    "cnes", "cid", "grupo", "idade_anos", "faixa_etaria", "sexo", "obito", "eletiva",
    "competencia", "mes_incompleto", "arquivo_origem", "carregado_em",
]


def ler_dbf(dbf: bytes, campos: list[str]) -> pd.DataFrame:
    """Lê como texto as colunas pedidas de um .dbf, sem os registros apagados."""
    registros = int.from_bytes(dbf[4:8], "little")
    inicio = int.from_bytes(dbf[8:10], "little")
    largura = int.from_bytes(dbf[10:12], "little")
    posicoes, deslocamento, p = {}, 1, 32
    while p + 32 <= inicio and dbf[p] != 0x0D:
        nome = dbf[p:p + 11].split(b"\0")[0].decode("ascii")
        posicoes[nome] = (deslocamento, deslocamento + dbf[p + 16])
        deslocamento += dbf[p + 16]
        p += 32
    ausentes = [c for c in campos if c not in posicoes and c not in OPCIONAIS]
    if ausentes:
        raise DbcInvalido(f"colunas ausentes: {', '.join(ausentes)}")
    linhas = [dbf[i:i + largura] for i in range(inicio, inicio + registros * largura, largura)]
    linhas = [linha for linha in linhas if linha[:1] != b"*"]
    df = pd.DataFrame({c: [linha[slice(*posicoes[c])].decode("latin-1").strip() for linha in linhas]
                       for c in campos if c in posicoes}, dtype="str")
    return df.reindex(columns=campos)


def idade_em_anos(codigo: pd.Series, idade: pd.Series) -> pd.Series:
    """Converte a idade: código 2 = dias, 3 = meses, 4 = anos, 5 = anos acima de 100."""
    n = pd.to_numeric(idade, errors="coerce").astype("Int64")
    anos = pd.Series(pd.NA, index=n.index, dtype="Int64")
    return (anos.mask(codigo.isin(["2", "3"]) & n.notna(), 0)
                .mask(codigo.eq("4"), n)
                .mask(codigo.eq("5"), n + 100))


def transformar(bruto: pd.DataFrame, arquivo: str) -> pd.DataFrame:
    """Aplica o recorte e as regras a um arquivo mensal."""
    grupo = bruto["DIAG_PRINC"].str[:1].map(GRUPOS)
    # IDENT 5 é a continuação de uma internação de longa permanência, já contada
    b = bruto[grupo.notna() & bruto["IDENT"].eq("1")]
    anos = idade_em_anos(b["COD_IDADE"], b["IDADE"])
    return pd.DataFrame({
        "fonte": "sih",
        "n_aih": b["N_AIH"],
        "data_internacao": pd.to_datetime(b["DT_INTER"], format="%Y%m%d", errors="coerce"),
        "data_saida": pd.to_datetime(b["DT_SAIDA"], format="%Y%m%d", errors="coerce"),
        "municipio_residencia": b["MUNIC_RES"],
        "municipio_internacao": b["MUNIC_MOV"],
        "cnes": b["CNES"].replace("", None),
        "cid": b["DIAG_PRINC"],
        "grupo": grupo[b.index],
        "idade_anos": anos,
        "faixa_etaria": pd.cut(anos.astype("Float64").astype("float64"), INICIOS, right=False,
                               labels=FAIXAS).astype("str").where(anos.notna()),
        "sexo": b["SEXO"].map(SEXOS),
        "obito": b["MORTE"].eq("1"),
        "eletiva": b["CAR_INT"].isin(ELETIVAS),
        "competencia": b["ANO_CMPT"] + "-" + b["MES_CMPT"].str.zfill(2),
        "arquivo_origem": arquivo,
    })


def consolidar(partes: list[pd.DataFrame]) -> pd.DataFrame:
    """Junta os meses, tira repetições e marca os meses de internação incompletos."""
    df = pd.concat(partes, ignore_index=True)
    sem_data = int(df["data_internacao"].isna().sum())
    if sem_data:
        log.warning("%s internações sem data válida foram descartadas", sem_data)
        df = df[df["data_internacao"].notna()]
    antes = len(df)
    df = df.sort_values(["competencia", "n_aih"], kind="stable")
    # o número sozinho não basta: em 2006, 4 números foram reaproveitados em outra pessoa
    df = df.drop_duplicates(["n_aih", "data_internacao"], keep="last")
    if len(df) < antes:
        log.warning("%s repetições de AIH descartadas (fica a competência mais recente)", antes - len(df))
    competencias = pd.PeriodIndex(df["competencia"], freq="M")
    mes = df["data_internacao"].dt.to_period("M")
    df["mes_incompleto"] = (mes < competencias.min()) | (mes > competencias.max() - MESES_ATE_FECHAR)
    df["carregado_em"] = datetime.now(timezone.utc)
    return df[COLUNAS_SILVER].sort_values(["data_internacao", "n_aih"]).reset_index(drop=True)


def salvar_silver(df: pd.DataFrame, base: Path = SILVER) -> list[Path]:
    """Um Parquet por ano de internação; remove os anos que deixaram de existir."""
    base.mkdir(parents=True, exist_ok=True)
    gravados = []
    for ano, parte in df.groupby(df["data_internacao"].dt.year):
        destino = base / f"ano={ano}" / "internacoes.parquet"
        destino.parent.mkdir(exist_ok=True)
        parte.to_parquet(destino, index=False)
        gravados.append(destino)
    for velho in set(base.glob("ano=*/internacoes.parquet")) - set(gravados):
        velho.unlink()
    return gravados


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    pasta = Path(argv[0]) if argv else BRONZE_SIH
    if not argv:  # a silver é refeita por inteiro: com meses faltando, eles se perderiam
        try:
            exigir_completa("datasus/sih/")
        except BronzeIncompleta as erro:
            log.error("silver mantida como estava: %s", erro)
            return 1
    arquivos = sorted(pasta.glob("*.dbc"))
    if not arquivos:
        log.error("nenhum .dbc em %s; rode antes: python -m src.ingestion.sih", pasta)
        return 1
    partes, registros = [], 0
    for i, arquivo in enumerate(arquivos, 1):
        bruto = ler_dbf(dbc_para_dbf(arquivo.read_bytes()), CAMPOS)
        registros += len(bruto)
        partes.append(transformar(bruto, arquivo.name))
        if i % 24 == 0:
            log.info("%s de %s arquivos lidos", i, len(arquivos))
    df = consolidar(partes)
    gravados = salvar_silver(df)
    completos = df.loc[~df["mes_incompleto"], "data_internacao"]
    log.info("%s arquivos, %s registros lidos, %s internações na silver (%s anos)",
             len(arquivos), registros, len(df), len(gravados))
    log.info("por grupo: %s; eletivas: %s; em meses incompletos: %s; sem idade: %s",
             df["grupo"].value_counts().to_dict(), int(df["eletiva"].sum()),
             int(df["mes_incompleto"].sum()), int(df["idade_anos"].isna().sum()))
    if len(completos):
        log.info("meses completos: %s a %s", f"{completos.min():%Y-%m}", f"{completos.max():%Y-%m}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
