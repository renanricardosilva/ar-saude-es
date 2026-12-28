"""Coletas da API do IQAr (bronze) para a silver de medições horárias (ADRs 0002 e 0003).

A API traz só a hora corrente e um poluente por estação, sem validação: `origem` é
`preliminar`, e a RAMQAr validada prevalece quando sai. As coletas são lidas direto da
branch `dados-iqar`, sem gravar os JSON no computador.

Uso: python -m src.transform.iqar                  (lê a branch origin/dados-iqar)
     python -m src.transform.iqar --pasta PASTA    (lê os mapa_*.json de uma pasta)
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import logging
import re
import subprocess
import sys
import tarfile
from collections.abc import Iterable, Iterator
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

log = logging.getLogger(__name__)

RAIZ = Path(__file__).resolve().parents[2]
REFERENCIA = RAIZ / "data" / "referencia"
SILVER = RAIZ / "data" / "silver" / "medicao_horaria" / "fonte=iqar_api"
BRANCH = "origin/dados-iqar"
CAMINHO_NA_BRANCH = "data/bronze/iqar_api"
SEM_MEDICAO = "0001-01-01"
SENTINELAS = {99999.0, -9999.0}
FUSO = pd.Timedelta(hours=3)          # UTC-3 fixo
CHAVE = ["id_estacao", "parametro", "hora_inicio_utc"]
COLUNAS = ["fonte", "origem", "id_estacao", "parametro", "unidade", "hora_inicio_utc", "data_local",
           "valor_bruto", "flag", "classe_flag", "valor_validado", "censurado", "arquivo_origem", "carregado_em"]


class RespostaDesconhecida(ValueError):
    """Estação ou poluente que não está nas tabelas de referência."""


def _referencia(arquivo: str, chave: str) -> dict[str, dict]:
    with open(REFERENCIA / arquivo, encoding="utf-8", newline="") as f:
        return {linha[chave]: linha for linha in csv.DictReader(f) if linha[chave]}


def hora_da_coleta(nome: str) -> datetime:
    """Horário da coleta (UTC), que está no nome do arquivo."""
    achado = re.search(r"mapa_(\d{8}T\d{6})Z\.json$", nome)
    if not achado:
        raise ValueError(f"nome de coleta fora do padrão: {nome}")
    return datetime.strptime(achado[1], "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)


def da_pasta(pasta: Path) -> Iterator[tuple[str, bytes]]:
    for arquivo in sorted(pasta.rglob("mapa_*.json")):
        if "_rejeitados" not in arquivo.parts:
            yield arquivo.name, arquivo.read_bytes()


def da_branch(branch: str = BRANCH) -> Iterator[tuple[str, bytes]]:
    """Lê as coletas de dentro do Git, sem trocar de branch nem gravar arquivos."""
    pacote = subprocess.run(["git", "archive", branch, CAMINHO_NA_BRANCH], cwd=RAIZ, capture_output=True, check=True)
    with tarfile.open(fileobj=io.BytesIO(pacote.stdout)) as tar:
        for membro in sorted(tar.getmembers(), key=lambda m: m.name):
            nome = Path(membro.name).name
            if membro.isfile() and nome.startswith("mapa_") and "_rejeitados" not in membro.name:
                yield nome, tar.extractfile(membro).read()


def transformar(coletas: Iterable[tuple[str, bytes]]) -> pd.DataFrame:
    """Uma linha por estação, poluente e hora; na repetição, fica a coleta mais recente."""
    estacoes, poluentes = _referencia("estacoes.csv", "id_api"), _referencia("parametros.csv", "nome_api")
    linhas, sem_medicao = [], 0
    for nome, conteudo in coletas:
        coletado_em = hora_da_coleta(nome)
        for r in json.loads(conteudo):
            if r["DataHora"].startswith(SEM_MEDICAO):
                sem_medicao += 1
                continue
            estacao, poluente = estacoes.get(str(r["IdEstacao"])), poluentes.get(r["Poluente"])
            if estacao is None or poluente is None:
                raise RespostaDesconhecida(f"{nome}: estação {r['IdEstacao']}, poluente {r['Poluente']!r}")
            linhas.append((estacao["id_estacao"], poluente["parametro"], poluente["unidade"],
                           r["DataHora"], r["Valor"], nome, coletado_em))
    if not linhas:
        raise ValueError("nenhuma medição nas coletas")
    df = pd.DataFrame(linhas, columns=["id_estacao", "parametro", "unidade", "carimbo", "valor_bruto",
                                       "arquivo_origem", "coletado_em"])
    lidas = len(df)
    # O carimbo é local e marca o fim da hora (hipótese do ADR 0003, a confirmar na #35)
    inicio_local = pd.to_datetime(df["carimbo"]) - pd.Timedelta(hours=1)
    df["hora_inicio_utc"] = (inicio_local + FUSO).dt.tz_localize("UTC")
    df["data_local"] = inicio_local.dt.date
    df["valor_bruto"] = df["valor_bruto"].astype(float)
    df["valor_validado"] = df["valor_bruto"].where((df["valor_bruto"] >= 0) & ~df["valor_bruto"].isin(SENTINELAS))
    df = (df.sort_values(["coletado_em", *CHAVE], kind="stable").drop_duplicates(CHAVE, keep="last")
          .sort_values(CHAVE).reset_index(drop=True))
    df = df.assign(fonte="iqar_api", origem="preliminar", flag=None, classe_flag=None, censurado=False,
                   carregado_em=pd.Timestamp.now(tz="UTC"))
    log.info("%s registros com medição e %s sem; %s repetidos em outra coleta; %s negativos ou sentinelas",
             lidas, sem_medicao, lidas - len(df), int(df["valor_validado"].isna().sum()))
    return df[COLUNAS]


def horas_sem_coleta(nomes: Iterable[str]) -> list[pd.Timestamp]:
    """Horas (UTC) entre a primeira e a última coleta em que nenhuma foi feita."""
    horas = {pd.Timestamp(hora_da_coleta(n)).floor("h") for n in nomes}
    return [h for h in pd.date_range(min(horas), max(horas), freq="h") if h not in horas]


def salvar_silver(df: pd.DataFrame, base: Path = SILVER) -> list[Path]:
    """Refaz a silver do IQAr inteira, um Parquet por ano (UTC)."""
    gravados = []
    for ano, parte in df.groupby(df["hora_inicio_utc"].dt.year):
        destino = base / f"ano={ano}" / "iqar.parquet"
        destino.parent.mkdir(parents=True, exist_ok=True)
        provisorio = destino.with_suffix(".parcial")
        parte.to_parquet(provisorio, index=False)
        provisorio.replace(destino)
        gravados.append(destino)
    return gravados


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pasta", type=Path, help="lê desta pasta, em vez da branch de dados")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        coletas = list(da_pasta(args.pasta) if args.pasta else da_branch())
    except subprocess.CalledProcessError as erro:
        log.error("não consegui ler a branch %s (rode antes: git fetch origin dados-iqar): %s",
                  BRANCH, erro.stderr.decode(errors="replace").strip())
        return 1
    if not coletas:
        log.error("nenhuma coleta encontrada")
        return 1
    df = transformar(coletas)
    salvar_silver(df)
    faltam = horas_sem_coleta(n for n, _ in coletas)
    log.info("%s coletas; %s medições na silver, %s estações, de %s a %s (UTC)", len(coletas), len(df),
             df["id_estacao"].nunique(), df["hora_inicio_utc"].min(), df["hora_inicio_utc"].max())
    log.info("horas sem coleta: %s%s", len(faltam),
             f" (de {faltam[0]:%d/%m %Hh} a {faltam[-1]:%d/%m %Hh} UTC)" if faltam else "")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
