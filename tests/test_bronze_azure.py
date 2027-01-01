"""Testes do envio da bronze ao Azure (ADR 0006), com um contêiner falso: sem rede."""
import hashlib
import os

import pytest

from src.nuvem import bronze_azure as nuvem


class ConteinerFalso:
    """Imita o ContainerClient: guarda blobs e metadados em memória."""

    def __init__(self):
        self.blobs = {}

    def upload_blob(self, nome, dados, overwrite, metadata, max_concurrency=1):
        assert overwrite
        self.blobs[nome] = (dados.read(), metadata)

    def download_blob(self, nome):
        dados = self.blobs[nome][0]

        class Download:
            def readall(self):
                return dados
        return Download()

    def get_blob_client(self, nome):
        conteiner = self

        class Blob:
            def get_blob_properties(self):
                from azure.core.exceptions import ResourceNotFoundError
                if nome not in conteiner.blobs:
                    raise ResourceNotFoundError("não existe")

                class Propriedades:
                    metadata = conteiner.blobs[nome][1]
                return Propriedades()
        return Blob()


def criar_bronze(tmp_path):
    (tmp_path / "ramqar" / "rgv").mkdir(parents=True)
    (tmp_path / "ramqar" / "rgv" / "RAMQAr 2023.xlsx").write_bytes(b"planilha 2023")
    (tmp_path / "referencia").mkdir()
    (tmp_path / "referencia" / "flags.xlsx").write_bytes(b"flags")
    (tmp_path / "iqar_api").mkdir()
    (tmp_path / "iqar_api" / "coleta.json").write_bytes(b"{}")
    (tmp_path / "ramqar" / ".gitkeep").write_bytes(b"")
    return tmp_path


def test_lista_a_bronze_com_caminhos_de_blob_e_hash(tmp_path):
    arquivos = nuvem.listar_bronze(criar_bronze(tmp_path))
    assert [a.caminho for a in arquivos] == ["ramqar/rgv/RAMQAr 2023.xlsx", "referencia/flags.xlsx"]
    assert arquivos[0].sha256 == hashlib.sha256(b"planilha 2023").hexdigest()
    assert arquivos[0].fonte == "ramqar" and arquivos[0].bytes == 13


def test_envio_e_idempotente_e_reenvia_o_que_mudou(tmp_path):
    bronze = criar_bronze(tmp_path / "bronze")
    conteiner, manifesto = ConteinerFalso(), {}

    assert nuvem.enviar(nuvem.listar_bronze(bronze), conteiner, manifesto) == (2, 0)
    assert conteiner.blobs["referencia/flags.xlsx"] == (b"flags", {"sha256": hashlib.sha256(b"flags").hexdigest()})
    primeiro_envio = manifesto["referencia/flags.xlsx"]["enviado_em_utc"]

    # de novo, sem mudança: nada é enviado e a data do envio é mantida
    assert nuvem.enviar(nuvem.listar_bronze(bronze), conteiner, manifesto) == (0, 2)
    assert manifesto["referencia/flags.xlsx"]["enviado_em_utc"] == primeiro_envio

    # trazer do Azure muda a data do arquivo local, não o conteúdo: a data original fica
    original = manifesto["referencia/flags.xlsx"]["modificado_em_utc"]
    os.utime(bronze / "referencia" / "flags.xlsx", (0, 0))
    nuvem.enviar(nuvem.listar_bronze(bronze), conteiner, manifesto)
    assert manifesto["referencia/flags.xlsx"]["modificado_em_utc"] == original

    # o IEMA republica um arquivo: ele é reenviado, e o manifesto muda de hash
    (bronze / "referencia" / "flags.xlsx").write_bytes(b"flags corrigidas")
    assert nuvem.enviar(nuvem.listar_bronze(bronze), conteiner, manifesto) == (1, 1)
    assert manifesto["referencia/flags.xlsx"]["sha256"] == hashlib.sha256(b"flags corrigidas").hexdigest()

    # a versão antiga continua guardada, no Azure e no manifesto
    antiga = nuvem.caminho_anterior("referencia/flags.xlsx", hashlib.sha256(b"flags").hexdigest())
    assert conteiner.blobs[antiga][0] == b"flags"
    assert manifesto[antiga]["enviado_em_utc"] == primeiro_envio and manifesto[antiga]["bytes"] == 5
    assert nuvem.original_de(antiga) == "referencia/flags.xlsx"

    # quem ainda tem a versão antiga no computador não a manda por cima da nova
    (bronze / "referencia" / "flags.xlsx").write_bytes(b"flags")
    assert nuvem.enviar(nuvem.listar_bronze(bronze), conteiner, manifesto) == (0, 1)
    assert conteiner.blobs["referencia/flags.xlsx"][0] == b"flags corrigidas"


def test_se_a_copia_da_versao_antiga_falha_nada_e_sobrescrito(tmp_path):
    bronze = criar_bronze(tmp_path / "bronze")
    conteiner, manifesto = ConteinerFalso(), {}
    nuvem.enviar(nuvem.listar_bronze(bronze), conteiner, manifesto)
    conteiner.blobs["referencia/flags.xlsx"] = (b"corrompido", conteiner.blobs["referencia/flags.xlsx"][1])
    (bronze / "referencia" / "flags.xlsx").write_bytes(b"flags corrigidas")
    with pytest.raises(OSError, match="não é a versão antiga"):
        nuvem.enviar(nuvem.listar_bronze(bronze), conteiner, manifesto)
    assert conteiner.blobs["referencia/flags.xlsx"][0] == b"corrompido"


def test_planilha_trocada_por_outra_de_nome_diferente_vai_para_os_anteriores(tmp_path):
    bronze = criar_bronze(tmp_path / "bronze")
    conteiner, manifesto = ConteinerFalso(), {}
    nuvem.enviar(nuvem.listar_bronze(bronze), conteiner, manifesto)
    antiga = nuvem.aposentar(manifesto, "ramqar/rgv/RAMQAr 2023.xlsx")
    assert nuvem.substituidos("ramqar/rgv/", manifesto) == {"ramqar/rgv/RAMQAr 2023.xlsx"}
    assert nuvem.guardar_anteriores(conteiner, manifesto) == 1 and conteiner.blobs[antiga][0] == b"planilha 2023"
    assert nuvem.guardar_anteriores(conteiner, manifesto) == 0


def test_o_pr_de_uma_fonte_nao_desfaz_o_que_a_outra_levou_a_main():
    def linha(caminho, fonte, sha):
        return {caminho: {"caminho": caminho, "fonte": fonte, "sha256": sha}}
    main = linha("datasus/a", "datasus", "novo") | linha("ramqar/x", "ramqar", "1")
    do_pr = linha("datasus/a", "datasus", "velho") | linha("ramqar/y", "ramqar", "2") | linha("anteriores/1/ramqar/x", "ramqar", "1")
    juntos = nuvem.juntar_manifestos(main, do_pr, {"ramqar", "rmps"})
    assert sorted(juntos) == ["anteriores/1/ramqar/x", "datasus/a", "ramqar/y"]
    assert juntos["datasus/a"]["sha256"] == "novo"


def test_manifesto_ida_e_volta(tmp_path):
    bronze = criar_bronze(tmp_path / "bronze")
    manifesto = {}
    nuvem.enviar(nuvem.listar_bronze(bronze), ConteinerFalso(), manifesto)
    arquivo = tmp_path / "manifesto.csv"
    nuvem.gravar_manifesto(manifesto, arquivo)

    lido = nuvem.ler_manifesto(arquivo)
    assert list(lido) == ["ramqar/rgv/RAMQAr 2023.xlsx", "referencia/flags.xlsx"]
    assert lido["ramqar/rgv/RAMQAr 2023.xlsx"]["origem"].startswith("https://iema.es.gov.br/")
    assert arquivo.read_text(encoding="utf-8").splitlines()[0] == ",".join(nuvem.CAMPOS)
