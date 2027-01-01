"""Baixa do site do IEMA as planilhas da RAMQAr da Grande Vitória e da poeira sedimentável (RMPS).

RAMQAr: lê a tabela de anos da página e compara o tamanho de cada planilha com o manifesto;
só baixa o que é novo ou mudou. O site não informa a data de alteração (devolve a hora da
consulta), por isso a comparação é pelo tamanho. RMPS: uma planilha pequena de endereço fixo,
o do botão "Download de dados" do painel; é baixada sempre e comparada pelo SHA-256.

Quando uma planilha some da página e outra do mesmo ano entra no lugar (a parcial de 2026
muda de nome a cada publicação), a antiga vai para os anteriores no manifesto: as duas
cobrem as mesmas horas e não podem ser lidas juntas. Uma planilha que some sem substituta,
ou uma página que mudou de formato, termina em erro.

Uso: python -m src.ingestion.iema              (baixa o que é novo ou mudou)
     python -m src.ingestion.iema --listar     (só compara, sem baixar)
     python -m src.ingestion.iema --conferir   (baixa tudo e compara pelo SHA-256)
"""
from __future__ import annotations

import argparse
import hashlib
import logging
import re
import sys
import time
import unicodedata
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

import requests

from src.nuvem.bronze_azure import BRONZE, aposentar, gravar_manifesto, ler_manifesto

log = logging.getLogger(__name__)

PAGINA_RAMQAR = "https://iema.es.gov.br/qualidadedoar/dadosdemonitoramento/automatica"
PLANILHA_RMPS = "https://servicos.iema.es.gov.br/intranet/__FileRepository/CQAI/Resultados_Consolidados_PS.xlsx"
CAMINHO_RMPS = "rmps/rmps_rgv_consolidado.xlsx"
PASTA_RAMQAR = "ramqar/rgv/"
REGIAO = "GRANDE VITÓRIA"
# Na página, 2018 e 2019 apontam para outras páginas, e não para planilhas
ANOS_SEM_PLANILHA = {2018, 2019}
AGENTE = "ar-saude-es/1.0 (+https://github.com/renanricardosilva/ar-saude-es)"
TENTATIVAS = 3
ASSINATURAS = {".xlsx": b"PK\x03\x04", ".xls": b"\xd0\xcf\x11\xe0"}


class PaginaMudou(Exception):
    """A página do IEMA não tem mais a forma esperada; alguém precisa olhar."""


@dataclass(frozen=True)
class Planilha:
    ano: int
    url: str
    caminho: str      # na bronze

    @property
    def nome(self) -> str:
        return self.caminho.rsplit("/", 1)[-1]


class _Tabelas(HTMLParser):
    """Guarda, de cada tabela, o texto que vem antes dela e os links (rótulo, endereço)."""

    def __init__(self):
        super().__init__()
        self.tabelas: list[tuple[str, list[tuple[str, str]]]] = []
        self._antes, self._dentro, self._link = "", False, None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tabelas.append((" ".join(self._antes.split()), []))
            self._dentro = True
        elif tag == "a" and self._dentro:
            self._link = [dict(attrs).get("href") or "", ""]

    def handle_data(self, data):
        if self._link is not None:
            self._link[1] += data
        if not self._dentro:
            self._antes += data

    def handle_endtag(self, tag):
        if tag == "table":
            self._dentro, self._antes = False, ""
        elif tag == "a" and self._link is not None:
            self.tabelas[-1][1].append((" ".join(self._link[1].split()), self._link[0]))
            self._link = None


def _nome_do_link(url: str) -> str:
    return unicodedata.normalize("NFC", unquote(urlsplit(url).path).rsplit("/", 1)[-1])


def _sem_copia(nome: str) -> str:
    """Tira o " (1)" que o navegador acrescenta a um download repetido."""
    return re.sub(r" \(\d+\)(?=\.\w+$)", "", nome)


def ano_do_nome(nome: str) -> int | None:
    anos = re.findall(r"20\d\d", nome)
    return int(anos[-1]) if anos else None


def planilhas_da_pagina(html: str, conhecidos: set[str] = frozenset()) -> list[Planilha]:
    """Planilhas da tabela da Grande Vitória. `conhecidos`: nomes já usados na bronze."""
    leitor = _Tabelas()
    leitor.feed(html)
    links = [l for antes, l in leitor.tabelas if REGIAO in antes.upper()]
    if len(links) != 1:
        raise PaginaMudou(f"esperava uma tabela da Grande Vitória na página, achei {len(links)}")
    ja_usados = {_sem_copia(n): n for n in conhecidos}
    planilhas = []
    for rotulo, href in links[0]:
        url = urljoin(PAGINA_RAMQAR, href)
        nome = _nome_do_link(url)
        ano = re.match(r"20\d\d", rotulo)
        if Path(nome).suffix.lower() not in ASSINATURAS:
            if ano and int(ano.group()) in ANOS_SEM_PLANILHA:
                continue
            raise PaginaMudou(f"o link '{rotulo}' não leva a uma planilha: {url}")
        if not ano:
            raise PaginaMudou(f"link sem ano na tabela da Grande Vitória: '{rotulo}' ({url})")
        if not (urlsplit(url).scheme == "https" and (urlsplit(url).hostname or "").endswith("iema.es.gov.br")):
            raise PaginaMudou(f"a planilha de {rotulo} está fora do site do IEMA: {url}")
        planilhas.append(Planilha(int(ano.group()), url, PASTA_RAMQAR + ja_usados.get(_sem_copia(nome), nome)))
    if len({p.caminho for p in planilhas}) != len(planilhas):
        raise PaginaMudou("duas planilhas da página têm o mesmo nome")
    return planilhas


def fora_da_pagina(planilhas: list[Planilha], manifesto: dict[str, dict]) -> tuple[list[str], list[str]]:
    """Planilhas do manifesto que a página não lista mais: (substituídas, sumidas sem substituta).

    Substituída é a que tem, na página, outra planilha nova do mesmo ano."""
    listadas = {p.caminho for p in planilhas}
    novas = {p.ano for p in planilhas if p.caminho not in manifesto}
    substituidas, sumidas = [], []
    for caminho in sorted(c for c in manifesto if c.startswith(PASTA_RAMQAR) and c not in listadas):
        ano = ano_do_nome(caminho)
        if ano in ANOS_SEM_PLANILHA:
            continue
        (substituidas if ano in novas else sumidas).append(caminho)
    return substituidas, sumidas


def pedir(sessao, metodo: str, url: str, espera: float = 5):
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            resposta = sessao.request(metodo, url, timeout=(30, 300), allow_redirects=True)
            resposta.raise_for_status()
            return resposta
        except requests.RequestException as erro:
            # recusa do site (403, 404...) não se contorna nem se repete
            codigo = getattr(erro.response, "status_code", None)
            if tentativa == TENTATIVAS or (codigo is not None and codigo < 500 and codigo != 429):
                raise
            log.warning("tentativa %s de %s: %s", tentativa, TENTATIVAS, erro)
            time.sleep(espera * tentativa)


def baixar(sessao, url: str, destino: Path, sha_conhecido: str | None) -> bool:
    """Baixa e confere que é uma planilha. Só grava se o conteúdo for diferente do conhecido."""
    resposta = pedir(sessao, "GET", url)
    dados = resposta.content
    tamanho = resposta.headers.get("Content-Length")
    if tamanho and not resposta.headers.get("Content-Encoding") and int(tamanho) != len(dados):
        raise OSError(f"{destino.name}: esperava {tamanho} bytes, vieram {len(dados)}")
    if not dados.startswith(ASSINATURAS[destino.suffix.lower()]):
        raise PaginaMudou(f"{destino.name}: o endereço não devolveu uma planilha ({url})")
    if hashlib.sha256(dados).hexdigest() == sha_conhecido:
        return False
    destino.parent.mkdir(parents=True, exist_ok=True)
    provisorio = destino.with_name(destino.name + ".parcial")
    provisorio.write_bytes(dados)
    provisorio.replace(destino)
    log.info("baixada: %s (%s bytes)", destino.name, f"{len(dados):,}".replace(",", "."))
    return True


def sincronizar(sessao, manifesto: dict[str, dict], bronze: Path = BRONZE, so_listar: bool = False,
                conferir: bool = False) -> tuple[list[str], list[str], list[str]]:
    """Traz o que é novo ou mudou. Devolve (caminhos novos ou alterados, substituídas, problemas).

    Só o manifesto em memória muda: as substituídas passam para os anteriores."""
    mudou, problemas, falhou = [], [], set()

    def trazer(caminho: str, url: str, comparar_tamanho: bool) -> None:
        registro = manifesto.get(caminho, {})
        if comparar_tamanho and registro:
            if (remoto := pedir(sessao, "HEAD", url).headers.get("Content-Length")) is None:
                raise PaginaMudou(f"{caminho}: o site não informou o tamanho")
            if remoto == str(registro["bytes"]):
                return
        if so_listar:
            if comparar_tamanho:
                mudou.append(caminho)
        elif baixar(sessao, url, bronze / caminho, registro.get("sha256")):
            mudou.append(caminho)

    try:
        conhecidos = {c.rsplit("/", 1)[-1] for c in manifesto if c.startswith(PASTA_RAMQAR)}
        planilhas = planilhas_da_pagina(pedir(sessao, "GET", PAGINA_RAMQAR).text, conhecidos)
    except (requests.RequestException, PaginaMudou) as erro:
        planilhas = []
        problemas.append(f"RAMQAr: {erro}")
    for p in planilhas:
        try:
            trazer(p.caminho, p.url, comparar_tamanho=not conferir)
        except (requests.RequestException, OSError, PaginaMudou) as erro:
            falhou.add(p.ano)
            problemas.append(f"{p.nome}: {erro}")
    substituidas, sumidas = fora_da_pagina(planilhas, manifesto) if planilhas else ([], [])
    # sem a planilha nova em mãos, a antiga continua valendo
    substituidas = [c for c in substituidas if ano_do_nome(c) not in falhou]
    problemas += [f"{c}: sumiu da página do IEMA, sem outra do mesmo ano no lugar" for c in sumidas]
    try:
        trazer(CAMINHO_RMPS, PLANILHA_RMPS, comparar_tamanho=so_listar)
    except (requests.RequestException, OSError, PaginaMudou) as erro:
        problemas.append(f"RMPS: {erro}")
    if not so_listar:
        for caminho in substituidas:
            aposentar(manifesto, caminho)
    return mudou, substituidas, problemas


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--listar", action="store_true", help="só compara com o site, sem baixar")
    parser.add_argument("--conferir", action="store_true",
                        help="baixa todas as planilhas e compara o conteúdo, e não só o tamanho (cerca de 420 MB)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    manifesto = ler_manifesto()
    with requests.Session() as sessao:
        sessao.headers["User-Agent"] = AGENTE
        mudou, substituidas, problemas = sincronizar(sessao, manifesto, so_listar=args.listar, conferir=args.conferir)
    for caminho in mudou:
        log.info("%s: %s", "nova ou alterada", caminho)
    for caminho in substituidas:
        log.info("substituída por outra do mesmo ano: %s", caminho)
    if substituidas and not args.listar:
        gravar_manifesto(manifesto)
    log.info("%s novas ou alteradas, %s substituídas, %s problemas", len(mudou), len(substituidas), len(problemas))
    for problema in problemas:
        log.error("%s", problema)
    return 1 if problemas else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
