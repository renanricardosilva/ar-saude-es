"""Baixa as internações do SIH/SUS (arquivos RD, AIH reduzida) do FTP do DATASUS.

Um arquivo por UF e mês: RD + UF + aamm + .dbc. Grava em data/bronze/datasus/sih/
exatamente como recebido. Idempotente: pula o que já tem o mesmo tamanho do servidor,
na pasta ou no Azure (pelo manifesto), e baixa de novo o que o DATASUS republicou com outro
tamanho.

Uso: python -m src.ingestion.sih            (todos os meses do ES)
     python -m src.ingestion.sih --listar   (só compara, sem baixar)
     python -m src.ingestion.sih --filtro 2401
"""
from __future__ import annotations

import argparse
import ftplib
import logging
import re
import sys
import time
from pathlib import Path

from src.ingestion.dbc import dbc_para_dbf
from src.nuvem.bronze_azure import ler_manifesto

log = logging.getLogger(__name__)

RAIZ = Path(__file__).resolve().parents[2]
DESTINO = RAIZ / "data" / "bronze" / "datasus" / "sih"
SERVIDOR = "ftp.datasus.gov.br"
PASTA = "/dissemin/publicos/SIHSUS/200801_/Dados"
UF = "ES"
TENTATIVAS = 3


def conectar() -> ftplib.FTP:
    ftp = ftplib.FTP(SERVIDOR, timeout=60)
    ftp.login()
    ftp.cwd(PASTA)
    ftp.voidcmd("TYPE I")
    return ftp


def arquivos_da_uf(nomes: list[str], uf: str = UF) -> list[str]:
    """Nomes dos arquivos RD da UF, em ordem de competência (aamm)."""
    padrao = re.compile(rf"^RD{uf}\d{{4}}\.dbc$", re.IGNORECASE)
    return sorted((n for n in nomes if padrao.match(n)), key=lambda n: n[4:8])


def meses_faltando(nomes: list[str]) -> list[str]:
    """Competências (aamm) ausentes entre o primeiro e o último arquivo."""
    meses = {int(n[4:6]) * 12 + int(n[6:8]) - 1 for n in nomes}
    if not meses:
        return []
    return [f"{m // 12:02d}{m % 12 + 1:02d}" for m in range(min(meses), max(meses)) if m not in meses]


def baixar(ftp, nome: str, tamanho: int, destino: Path) -> None:
    """Baixa, confere o tamanho e a descompressão, e só então grava o arquivo."""
    partes: list[bytes] = []
    ftp.retrbinary(f"RETR {nome}", partes.append)
    dados = b"".join(partes)
    if len(dados) != tamanho:
        raise OSError(f"{nome}: esperava {tamanho} bytes, vieram {len(dados)}")
    dbc_para_dbf(dados)
    destino.mkdir(parents=True, exist_ok=True)
    provisorio = destino / f"{nome}.parcial"
    provisorio.write_bytes(dados)
    provisorio.replace(destino / nome)


def sincronizar(nomes: list[str], destino: Path = DESTINO, so_listar: bool = False,
                abrir=conectar, espera: float = 5, na_nuvem: dict[str, int] | None = None) -> tuple[int, int, list[str]]:
    """Traz o que falta ou mudou. Devolve (baixados ou a baixar, iguais, falhas)."""
    novos = iguais = 0
    falhas: list[str] = []
    ftp = abrir()
    for nome in nomes:
        for tentativa in range(1, TENTATIVAS + 1):
            try:
                if ftp is None:
                    ftp = abrir()
                tamanho = ftp.size(nome)
                local = destino / nome
                conhecido = local.stat().st_size if local.exists() else (na_nuvem or {}).get(nome)
                if conhecido == tamanho:
                    iguais += 1
                    break
                if not so_listar:
                    baixar(ftp, nome, tamanho, destino)
                    log.info("baixado: %s (%s bytes)", nome, f"{tamanho:,}".replace(",", "."))
                novos += 1
                break
            except (*ftplib.all_errors, ValueError) as erro:
                log.warning("%s, tentativa %s de %s: %s", nome, tentativa, TENTATIVAS, erro)
                if ftp is not None:
                    ftp.close()
                ftp = None
                if tentativa == TENTATIVAS:
                    falhas.append(nome)
                else:
                    time.sleep(espera)
    if ftp is not None:
        ftp.close()
    return novos, iguais, falhas


def tamanhos_na_nuvem() -> dict[str, int]:
    """Tamanho de cada arquivo do SIH já guardado no Azure, pelo manifesto."""
    return {Path(c).name: int(l["bytes"]) for c, l in ler_manifesto().items() if c.startswith("datasus/sih/")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--listar", action="store_true", help="só compara com o servidor, sem baixar")
    parser.add_argument("--filtro", default="", help="só os arquivos com este texto no nome (ex.: 2401)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    ftp = conectar()
    nomes = arquivos_da_uf(ftp.nlst())
    ftp.close()
    log.info("%s arquivos no DATASUS; meses faltando na série: %s", len(nomes),
             ", ".join(meses_faltando(nomes)) or "nenhum")
    nomes = [n for n in nomes if args.filtro.upper() in n.upper()]
    novos, iguais, falhas = sincronizar(nomes, so_listar=args.listar, na_nuvem=tamanhos_na_nuvem())
    total = sum(f.stat().st_size for f in DESTINO.glob("*.dbc")) / 1e6
    log.info("%s %s, %s já estavam iguais, %s falharam; %.1f MB na pasta", novos,
             "a baixar" if args.listar else "baixados", iguais, len(falhas), total)
    if falhas:
        log.error("falharam: %s. Rode de novo para retomar.", ", ".join(falhas))
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
