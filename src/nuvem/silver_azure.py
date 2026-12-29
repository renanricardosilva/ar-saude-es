"""Guarda a silver no contêiner `silver` do Azure e a lê de lá (ADR 0011).

Cada publicação vai para uma pasta própria, `<tabela>/versao=<data e hora>-<impressão>/`, e só depois de
tudo enviado e conferido o ponteiro `<tabela>/atual.json` passa a apontar para ela. Se algo
falhar no meio, quem lê continua na versão anterior.

    python -m src.nuvem.silver_azure publicar     envia a silver de internações desta máquina
    python -m src.nuvem.silver_azure mostrar      mostra a versão publicada
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.nuvem.bronze_azure import RAIZ, cliente_do_conteiner

log = logging.getLogger(__name__)

CONTEINER = "silver"
TABELA = "internacao"
LOCAL = RAIZ / "data" / "silver" / TABELA


class SilverInvalida(Exception):
    """A silver publicada não existe ou não confere com o ponteiro."""


def impressao(df: pd.DataFrame) -> str:
    """SHA-256 do conteúdo, sem a hora da carga: duas silvers iguais têm a mesma impressão."""
    texto = df.drop(columns="carregado_em", errors="ignore").to_csv(index=False, lineterminator="\n")
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def ler_local(pasta: Path = LOCAL) -> dict[str, bytes]:
    """Os Parquet da tabela, pelo caminho relativo (`ano=2001/internacoes.parquet`)."""
    return {p.relative_to(pasta).as_posix(): p.read_bytes() for p in sorted(pasta.glob("ano=*/*.parquet"))}


def juntar(arquivos: dict[str, bytes], colunas: list[str] | None = None) -> pd.DataFrame:
    return pd.concat([pd.read_parquet(io.BytesIO(arquivos[nome]), columns=colunas) for nome in sorted(arquivos)],
                     ignore_index=True)


def ponteiro(conteiner, tabela: str = TABELA) -> dict | None:
    """O `atual.json` da tabela, ou None se nada foi publicado."""
    from azure.core.exceptions import ResourceNotFoundError

    try:
        return json.loads(conteiner.download_blob(f"{tabela}/atual.json").readall())
    except ResourceNotFoundError:
        return None


def baixar(conteiner, atual: dict, tabela: str = TABELA) -> dict[str, bytes]:
    """Baixa para a memória os arquivos de uma versão, conferindo o SHA-256 de cada um."""
    arquivos = {}
    for nome, sha in atual["arquivos"].items():
        conteudo = conteiner.download_blob(f"{tabela}/{atual['versao']}/{nome}").readall()
        if hashlib.sha256(conteudo).hexdigest() != sha:
            raise SilverInvalida(f"{tabela}/{atual['versao']}/{nome}: o conteúdo não confere com o ponteiro")
        arquivos[nome] = conteudo
    return arquivos


def ler_atual(conteiner, colunas: list[str] | None = None, tabela: str = TABELA) -> tuple[pd.DataFrame, dict]:
    """A silver publicada e o seu ponteiro."""
    atual = ponteiro(conteiner, tabela)
    if atual is None:
        raise SilverInvalida(f"nenhuma silver de {tabela} publicada no Azure")
    return juntar(baixar(conteiner, atual, tabela), colunas), atual


def publicar(conteiner, arquivos: dict[str, bytes], origem: str, tabela: str = TABELA) -> tuple[dict, bool]:
    """Envia uma versão nova e só no fim troca o ponteiro. Devolve (ponteiro, se publicou)."""
    if not arquivos:
        raise SilverInvalida(f"nenhum Parquet de {tabela} para publicar")
    df = juntar(arquivos)
    digital = impressao(df)
    anterior = ponteiro(conteiner, tabela)
    if anterior and anterior["impressao"] == digital:
        return anterior, False
    completas = df.loc[~df["mes_incompleto"], "data_internacao"]
    atual = {
        "versao": f"versao={datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{digital[:8]}",
        "origem": origem, "linhas": len(df), "impressao": digital,
        "meses_completos": [f"{completas.min():%Y-%m}", f"{completas.max():%Y-%m}"],
        "arquivos": {nome: hashlib.sha256(conteudo).hexdigest() for nome, conteudo in sorted(arquivos.items())},
    }
    for nome, conteudo in arquivos.items():
        # versão nova, pasta nova: nunca sobrescreve
        conteiner.upload_blob(f"{tabela}/{atual['versao']}/{nome}", conteudo, overwrite=False)
    baixar(conteiner, atual, tabela)   # confere o que ficou armazenado antes de apontar para lá
    conteiner.upload_blob(f"{tabela}/atual.json", json.dumps(atual, indent=1).encode("utf-8"), overwrite=True)
    return atual, True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("acao", choices=["publicar", "mostrar"])
    parser.add_argument("--origem", default="computador", help="quem gerou a silver (ex.: endereço da execução)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("azure").setLevel(logging.WARNING)
    conteiner = cliente_do_conteiner(conteiner=CONTEINER)

    if args.acao == "publicar":
        atual, novo = publicar(conteiner, ler_local(), args.origem)
        log.info("silver publicada" if novo else "nada a publicar: a silver no Azure já é igual a esta")
    elif (atual := ponteiro(conteiner)) is None:
        log.error("nenhuma silver publicada")
        return 1
    log.info("%s: %s internações, %s arquivos, meses completos de %s a %s", atual["versao"], atual["linhas"],
             len(atual["arquivos"]), *atual["meses_completos"])
    log.info("impressão digital: %s; origem: %s", atual["impressao"][:16], atual["origem"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
