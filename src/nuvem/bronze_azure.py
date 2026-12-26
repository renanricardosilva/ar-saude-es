"""Envio da bronze para o Azure Blob Storage, com manifesto (ADR 0006).

Cada arquivo de `data/bronze/` vai para o contêiner `bronze` da conta
`stambientales`, no mesmo caminho relativo (por exemplo,
`ramqar/rgv/RAMQAr_Dados_2001.xls`). O manifesto
`data/referencia/manifesto_bronze.csv`, versionado no Git, registra de cada
arquivo: caminho, tamanho, SHA-256, data do arquivo, origem e data do envio.

A autenticação usa a identidade de quem roda o script (`az login` na máquina
do PO; credencial federada no GitHub Actions), sem chave guardada. O envio é
idempotente: um blob que já existe com o mesmo SHA-256 não é enviado de novo.
"""
import argparse
import csv
import hashlib
import logging
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger(__name__)

RAIZ = Path(__file__).resolve().parents[2]
BRONZE = RAIZ / "data" / "bronze"
MANIFESTO = RAIZ / "data" / "referencia" / "manifesto_bronze.csv"
CONTA = "stambientales"
CONTEINER = "bronze"

# Onde cada fonte é obtida (a página de download, não o link do arquivo, que muda)
ORIGEM = {
    "ramqar": "https://iema.es.gov.br/qualidadedoar/dadosdemonitoramento/automatica",
    "rmps": "https://iema.es.gov.br/qualidadedoar/dadosdemonitoramento/manual_grafico",
    "referencia": "planilha de flags enviada pelo IEMA ao PO por e-mail (out/2024)",
    "datasus": "https://datasus.saude.gov.br/transferencia-de-arquivos/",
    "iqar_api": "https://qualidadedoarapi.es.gov.br/api/mapa",
}
CAMPOS = ["caminho", "fonte", "bytes", "sha256", "modificado_em_utc", "origem", "enviado_em_utc"]
IGNORAR = {".gitkeep", "desktop.ini", "Thumbs.db"}


@dataclass
class Arquivo:
    caminho: str          # relativo à bronze, com "/" (é também o nome do blob)
    local: Path
    bytes: int
    sha256: str
    modificado_em_utc: str

    @property
    def fonte(self) -> str:
        return self.caminho.split("/", 1)[0]


def sha256(caminho: Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def listar_bronze(pasta: Path = BRONZE, excluir: tuple[str, ...] = ("iqar_api",)) -> list[Arquivo]:
    """Arquivos da bronze, em ordem, sem os de controle. A coleta da API (iqar_api)
    é enviada pelo próprio workflow da coleta, não por aqui."""
    arquivos = []
    for local in sorted(pasta.rglob("*")):
        if not local.is_file() or local.name in IGNORAR:
            continue
        caminho = local.relative_to(pasta).as_posix()
        if caminho.split("/", 1)[0] in excluir:
            continue
        info = local.stat()
        arquivos.append(Arquivo(
            caminho=caminho, local=local, bytes=info.st_size, sha256=sha256(local),
            modificado_em_utc=datetime.fromtimestamp(info.st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        ))
    return arquivos


def ler_manifesto(caminho: Path = MANIFESTO) -> dict[str, dict]:
    if not caminho.exists():
        return {}
    with open(caminho, encoding="utf-8", newline="") as f:
        return {linha["caminho"]: linha for linha in csv.DictReader(f)}


def gravar_manifesto(linhas: dict[str, dict], caminho: Path = MANIFESTO) -> None:
    with open(caminho, "w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, CAMPOS, lineterminator="\n")
        escritor.writeheader()
        for chave in sorted(linhas):
            escritor.writerow({c: linhas[chave].get(c, "") for c in CAMPOS})


def linha_do_manifesto(arquivo: Arquivo, enviado_em: str) -> dict:
    return {
        "caminho": arquivo.caminho, "fonte": arquivo.fonte, "bytes": arquivo.bytes,
        "sha256": arquivo.sha256, "modificado_em_utc": arquivo.modificado_em_utc,
        "origem": ORIGEM.get(arquivo.fonte, ""), "enviado_em_utc": enviado_em,
    }


def cliente_do_conteiner(conta: str = CONTA, conteiner: str = CONTEINER):
    """Cliente do contêiner autenticado pela identidade do ambiente (sem chave)."""
    from azure.identity import DefaultAzureCredential
    from azure.storage.blob import BlobServiceClient

    # Envio em blocos de 4 MiB, com prazo folgado por bloco: numa conexão doméstica, um
    # PUT único de 20 MB estourava o tempo de escrita (21/12/2026). Cada bloco que falha
    # é repetido sozinho, sem recomeçar o arquivo.
    servico = BlobServiceClient(f"https://{conta}.blob.core.windows.net",
                                credential=DefaultAzureCredential(exclude_interactive_browser_credential=True),
                                max_single_put_size=4 * 1024 * 1024, max_block_size=4 * 1024 * 1024,
                                connection_timeout=30, read_timeout=300)
    return servico.get_container_client(conteiner)


def blob_existente(conteiner, caminho: str) -> tuple[str | None, str]:
    """(SHA-256 dos metadados, data do último envio em UTC) do blob; (None, "") se não existe."""
    from azure.core.exceptions import ResourceNotFoundError

    try:
        props = conteiner.get_blob_client(caminho).get_blob_properties()
    except ResourceNotFoundError:
        return None, ""
    modificado = getattr(props, "last_modified", None)
    quando = modificado.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if modificado else ""
    return props.metadata.get("sha256"), quando


def enviar(arquivos: list[Arquivo], conteiner, manifesto: dict[str, dict]) -> tuple[int, int]:
    """Envia o que falta ou mudou; atualiza o manifesto. Devolve (enviados, iguais)."""
    enviados = iguais = 0
    for arquivo in arquivos:
        sha_remoto, quando_remoto = blob_existente(conteiner, arquivo.caminho)
        if sha_remoto == arquivo.sha256:
            iguais += 1
            # se o manifesto local não tem a data (envio anterior interrompido), usa a do blob
            enviado_em = manifesto.get(arquivo.caminho, {}).get("enviado_em_utc") or quando_remoto
        else:
            with open(arquivo.local, "rb") as f:
                conteiner.upload_blob(arquivo.caminho, f, overwrite=True,
                                      metadata={"sha256": arquivo.sha256}, max_concurrency=2)
            enviados += 1
            enviado_em = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            log.info("enviado: %s (%s bytes)", arquivo.caminho, f"{arquivo.bytes:,}".replace(",", "."))
        anterior = manifesto.get(arquivo.caminho, {})
        manifesto[arquivo.caminho] = linha_do_manifesto(arquivo, enviado_em)
        if anterior.get("sha256") == arquivo.sha256:
            # trazer do Azure muda a data do arquivo local; o conteúdo, não
            manifesto[arquivo.caminho]["modificado_em_utc"] = anterior["modificado_em_utc"]
    return enviados, iguais


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--so-manifesto", action="store_true",
                        help="só calcula os hashes e mostra o que seria enviado, sem acessar o Azure")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    # o SDK do Azure registra cada requisição HTTP em INFO; só os avisos interessam
    logging.getLogger("azure").setLevel(logging.WARNING)

    arquivos = listar_bronze()
    total = sum(a.bytes for a in arquivos)
    log.info("%s arquivos na bronze, %.1f MB", len(arquivos), total / 1e6)
    if args.so_manifesto:
        for a in arquivos:
            print(f"{a.sha256[:12]}  {a.bytes:>12,}  {a.caminho}".replace(",", "."))
        return 0

    manifesto = ler_manifesto()
    try:
        enviados, iguais = enviar(arquivos, cliente_do_conteiner(), manifesto)
    finally:
        # grava o que já subiu mesmo se o envio cair no meio; rodar de novo retoma
        gravar_manifesto(manifesto)
    log.info("%s enviados, %s já estavam no Azure com o mesmo SHA-256; manifesto em %s",
             enviados, iguais, MANIFESTO.relative_to(RAIZ).as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
