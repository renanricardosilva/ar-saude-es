"""Testes de liberar e trazer a cópia local da bronze, com um contêiner falso: sem rede."""
import hashlib

import pytest

from src.database.carga_ramqar import sha_do_original
from src.ingestion import sih as ingestao_sih
from src.nuvem import copia_local
from src.transform import ramqar, sih
from tests.test_sih import DBC, FtpFalso


class ConteinerFalso:
    def __init__(self, blobs):
        self.blobs = blobs

    def download_blob(self, nome):
        from azure.core.exceptions import ResourceNotFoundError
        if nome not in self.blobs:
            raise ResourceNotFoundError("não existe")
        dados = self.blobs[nome]

        class Fluxo:
            def chunks(self):
                return iter([dados[:3], dados[3:]])
        return Fluxo()


ARQUIVOS = {"ramqar/rgv/a.xls": b"planilha a", "ramqar/rgv/b.xls": b"planilha b", "datasus/sih/c.dbc": b"internacoes"}


@pytest.fixture
def bronze(tmp_path):
    for caminho, dados in ARQUIVOS.items():
        (tmp_path / caminho).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / caminho).write_bytes(dados)
    return tmp_path


@pytest.fixture
def manifesto():
    return {c: {"sha256": hashlib.sha256(d).hexdigest(), "bytes": str(len(d))} for c, d in ARQUIVOS.items()}


def presentes(bronze):
    return {c for c in ARQUIVOS if (bronze / c).exists()}


def test_ensaio_nao_apaga_nem_acessa_o_azure(bronze, manifesto):
    assert copia_local.liberar(None, bronze, manifesto) == (3, 31, [])
    assert presentes(bronze) == set(ARQUIVOS)


def test_libera_so_a_fonte_pedida(bronze, manifesto):
    copia_local.liberar(ConteinerFalso(dict(ARQUIVOS)), bronze, manifesto, fonte="datasus", confirmar=True)
    assert presentes(bronze) == {"ramqar/rgv/a.xls", "ramqar/rgv/b.xls"}


def test_na_duvida_o_arquivo_fica(bronze, manifesto):
    blobs = dict(ARQUIVOS)
    del blobs["ramqar/rgv/a.xls"]                                   # não está no Azure
    blobs["ramqar/rgv/b.xls"] = b"corrompido"                       # está, com outro conteúdo
    (bronze / "datasus/sih/c.dbc").write_bytes(b"mudou depois")     # o local difere do manifesto
    (bronze / "ramqar/rgv/novo.xls").write_bytes(b"nunca enviado")  # fora do manifesto
    n, _, mantidos = copia_local.liberar(ConteinerFalso(blobs), bronze, manifesto, confirmar=True)
    assert n == 0 and len(mantidos) == 4
    assert presentes(bronze) == set(ARQUIVOS) and (bronze / "ramqar/rgv/novo.xls").exists()


def test_ida_e_volta(bronze, manifesto):
    conteiner = ConteinerFalso(dict(ARQUIVOS))
    copia_local.liberar(conteiner, bronze, manifesto, confirmar=True)
    assert presentes(bronze) == set()
    assert copia_local.trazer(conteiner, "ramqar/", bronze, manifesto) == 2
    assert (bronze / "ramqar/rgv/a.xls").read_bytes() == b"planilha a"
    assert copia_local.trazer(conteiner, "ramqar/", bronze, manifesto) == 0


def test_conteudo_errado_nao_e_gravado(tmp_path, manifesto):
    blobs = {c: b"errado" for c in ARQUIVOS}
    with pytest.raises(OSError, match="não confere"):
        copia_local.trazer(ConteinerFalso(blobs), "ramqar/", tmp_path, manifesto)
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]


@pytest.mark.parametrize("modulo", [sih, ramqar])
def test_silver_se_recusa_com_bronze_incompleta(modulo, monkeypatch):
    def incompleta(prefixo):
        raise copia_local.BronzeIncompleta("faltam 3")
    monkeypatch.setattr(modulo, "exigir_completa", incompleta)
    monkeypatch.setattr(modulo, "salvar_silver", lambda *a: pytest.fail("não devia gravar"))
    assert modulo.main([]) == 1


def test_exigir_completa_diz_como_trazer(tmp_path, manifesto):
    with pytest.raises(copia_local.BronzeIncompleta, match="trazer --fonte ramqar"):
        copia_local.exigir_completa("ramqar/rgv/", tmp_path, manifesto)


def test_download_do_sih_pula_o_que_esta_no_azure_e_traz_o_republicado(tmp_path):
    ftp = FtpFalso({"RDES0801.dbc": DBC})
    trazer = lambda n: ingestao_sih.sincronizar(["RDES0801.dbc"], tmp_path, abrir=lambda: ftp, espera=0,
                                                na_nuvem={"RDES0801.dbc": n})
    assert trazer(len(DBC)) == (0, 1, []) and not ftp.baixados
    assert trazer(len(DBC) - 1) == (1, 0, [])


def test_carga_reconhece_a_planilha_que_so_esta_no_azure(tmp_path):
    parte = tmp_path / "p.parquet"
    parte.write_bytes(b"silver")
    manifesto = {"ramqar/rgv/a.xls": {"sha256": "abc"}}
    assert sha_do_original("a.xls", [parte], tmp_path / "vazia", manifesto) == ("abc", "bronze")
    assert sha_do_original("outra.xls", [parte], tmp_path / "vazia", manifesto)[1] == "silver"


def test_versao_antiga_no_computador_conta_como_faltando(tmp_path):
    from src.nuvem.bronze_azure import caminho_anterior
    import hashlib
    sha = lambda b: hashlib.sha256(b).hexdigest()
    c = "rmps/rmps_rgv_consolidado.xlsx"
    linhas = {c: {"sha256": sha(b"nova")}, caminho_anterior(c, sha(b"velha")): {"sha256": sha(b"velha")}}
    (tmp_path / "rmps").mkdir()
    (tmp_path / c).write_bytes(b"velha")
    assert copia_local.faltando("rmps/", tmp_path, linhas) == [c]
    (tmp_path / c).write_bytes(b"nova")
    assert copia_local.faltando("rmps/", tmp_path, linhas) == []
