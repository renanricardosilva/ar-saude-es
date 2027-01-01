"""Libera a cópia local da bronze e a traz de volta do Azure (ADR 0006).

    python -m src.nuvem.copia_local liberar               ensaio: mostra o que sairia do computador
    python -m src.nuvem.copia_local liberar --confirmar   confere cada blob e apaga a cópia local
    python -m src.nuvem.copia_local trazer --fonte ramqar baixa do Azure o que falta aqui

`liberar` só apaga um arquivo depois de baixar o blob inteiro e recalcular o SHA-256: o
hash guardado nos metadados diz o que foi enviado, não o que está armazenado. Na dúvida,
o arquivo fica. Nada é apagado no Azure.
"""
from __future__ import annotations

import argparse
import hashlib
import logging
import sys
from pathlib import Path

from src.nuvem.bronze_azure import (
    ANTERIORES, BRONZE, caminho_anterior, cliente_do_conteiner, ler_manifesto, listar_bronze, original_de, sha256)

log = logging.getLogger(__name__)


class BronzeIncompleta(Exception):
    """Faltam no computador arquivos que estão no manifesto."""


def faltando(prefixo: str, bronze: Path = BRONZE, manifesto: dict | None = None) -> list[str]:
    """Caminhos do manifesto que começam com o prefixo e não estão na pasta local, ou estão numa versão antiga."""
    manifesto = ler_manifesto() if manifesto is None else manifesto
    com_antiga = {original_de(c) for c in manifesto if c.startswith(ANTERIORES)}

    def falta(c: str) -> bool:
        local = bronze / c
        return not local.exists() or (c in com_antiga and caminho_anterior(c, sha256(local)) in manifesto)
    return [c for c in sorted(manifesto) if c.startswith(prefixo) and falta(c)]


def exigir_completa(prefixo: str, bronze: Path = BRONZE, manifesto: dict | None = None) -> None:
    ausentes = faltando(prefixo, bronze, manifesto)
    if ausentes:
        raise BronzeIncompleta(
            f"faltam {len(ausentes)} arquivos de {prefixo} que estão no manifesto (o primeiro: {ausentes[0]}). "
            f"Traga-os antes: python -m src.nuvem.copia_local trazer --fonte {prefixo.split('/')[0]} "
            f"(sem acesso ao Azure, baixe da fonte oficial: veja o README)")


def sha_do_blob(conteiner, caminho: str) -> str | None:
    """SHA-256 do conteúdo armazenado, ou None se o blob não existe."""
    from azure.core.exceptions import ResourceNotFoundError

    h = hashlib.sha256()
    try:
        for bloco in conteiner.download_blob(caminho).chunks():
            h.update(bloco)
    except ResourceNotFoundError:
        return None
    return h.hexdigest()


def liberar(conteiner, bronze: Path = BRONZE, manifesto: dict | None = None,
            fonte: str = "", confirmar: bool = False) -> tuple[int, int, list[str]]:
    """Devolve (arquivos liberados ou a liberar, bytes, arquivos mantidos por segurança)."""
    manifesto = ler_manifesto() if manifesto is None else manifesto
    liberados = total = 0
    mantidos: list[str] = []
    for a in listar_bronze(bronze):
        if fonte and a.fonte != fonte:
            continue
        if manifesto.get(a.caminho, {}).get("sha256") != a.sha256:
            log.warning("mantido, diferente do manifesto ou fora dele: %s", a.caminho)
            mantidos.append(a.caminho)
            continue
        if confirmar:
            if sha_do_blob(conteiner, a.caminho) != a.sha256:
                log.warning("mantido, o blob não existe ou tem outro conteúdo: %s", a.caminho)
                mantidos.append(a.caminho)
                continue
            a.local.unlink()
            log.info("conferido no Azure e liberado: %s", a.caminho)
        liberados += 1
        total += a.bytes
    return liberados, total, mantidos


def trazer(conteiner, prefixo: str, bronze: Path = BRONZE, manifesto: dict | None = None) -> int:
    """Baixa o que falta, conferindo o SHA-256 do manifesto antes de gravar."""
    manifesto = ler_manifesto() if manifesto is None else manifesto
    ausentes = faltando(prefixo, bronze, manifesto)
    for caminho in ausentes:
        destino = bronze / caminho
        destino.parent.mkdir(parents=True, exist_ok=True)
        provisorio = destino.with_name(destino.name + ".parcial")
        try:
            with open(provisorio, "wb") as f:
                for bloco in conteiner.download_blob(caminho).chunks():
                    f.write(bloco)
            if sha256(provisorio) != manifesto[caminho]["sha256"]:
                raise OSError(f"{caminho}: o conteúdo baixado não confere com o manifesto")
            provisorio.replace(destino)
        finally:
            provisorio.unlink(missing_ok=True)
        log.info("baixado: %s", caminho)
    return len(ausentes)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    acoes = parser.add_subparsers(dest="acao", required=True)
    p = acoes.add_parser("liberar", help="apaga a cópia local do que está conferido no Azure")
    p.add_argument("--fonte", default="", help="só uma fonte: ramqar, datasus, rmps ou referencia")
    p.add_argument("--confirmar", action="store_true", help="sem isto, só mostra o que seria apagado")
    p = acoes.add_parser("trazer", help="baixa do Azure o que está no manifesto e falta aqui")
    p.add_argument("--fonte", required=True, help="ramqar, datasus, rmps ou referencia")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("azure").setLevel(logging.WARNING)

    if args.acao == "trazer":
        prefixo = args.fonte.rstrip("/") + "/"
        if not any(c.startswith(prefixo) for c in ler_manifesto()):
            log.error("nenhum arquivo da fonte '%s' no manifesto", args.fonte)
            return 1
        log.info("%s arquivos baixados do Azure", trazer(cliente_do_conteiner(), prefixo))
        return 0

    n, total, mantidos = liberar(cliente_do_conteiner() if args.confirmar else None,
                                 fonte=args.fonte, confirmar=args.confirmar)
    log.info("%s arquivos %s, %.1f MB; %s mantidos por segurança", n,
             "liberados" if args.confirmar else "seriam liberados", total / 1e6, len(mantidos))
    if not args.confirmar:
        log.info("ensaio: nada foi apagado. Para liberar, rode de novo com --confirmar")
    return 1 if mantidos else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
