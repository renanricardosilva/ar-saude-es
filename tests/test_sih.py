"""Testes da ingestão do SIH/SUS com um FTP falso, sem rede."""
from src.ingestion import sih
from tests.test_dbc import montar_dbc

DBC = montar_dbc(registros=1, largura=13)


class FtpFalso:
    def __init__(self, arquivos, quedas=0):
        self.arquivos, self.quedas, self.baixados = arquivos, quedas, []

    def size(self, nome):
        return len(self.arquivos[nome])

    def retrbinary(self, comando, receber):
        if self.quedas:
            self.quedas -= 1
            raise TimeoutError("caiu")
        nome = comando.removeprefix("RETR ")
        self.baixados.append(nome)
        receber(self.arquivos[nome])

    def close(self):
        pass


def test_filtra_so_os_rd_do_es_em_ordem():
    nomes = ["RDSP0801.dbc", "RDES2610.dbc", "SPES0801.dbc", "RDES0801.dbc", "RDES0801.txt"]
    assert sih.arquivos_da_uf(nomes) == ["RDES0801.dbc", "RDES2610.dbc"]


def test_pasta_antiga_so_de_2001_a_2007():
    nomes = ["RDES9212.dbc", "RDES0012.dbc", "RDES0101.dbc", "RDES0712.dbc"]
    assert sih.arquivos_da_uf(nomes, fim="0712") == ["RDES0101.dbc", "RDES0712.dbc"]


def test_junta_as_duas_pastas_e_baixa_cada_arquivo_da_sua(tmp_path, monkeypatch):
    antiga, nova = sih.PASTAS
    ftps = {antiga: FtpFalso({"RDES9912.dbc": DBC, "RDES0711.dbc": DBC, "RDES0712.dbc": DBC}),
            nova: FtpFalso({"RDES0801.dbc": DBC})}
    for ftp in ftps.values():
        ftp.nlst = lambda f=ftp: list(f.arquivos)
    monkeypatch.setattr(sih, "conectar", ftps.get)
    monkeypatch.setattr(sih, "DESTINO", tmp_path)
    monkeypatch.setattr(sih.sincronizar, "__defaults__", (tmp_path, *sih.sincronizar.__defaults__[1:]))
    monkeypatch.setattr(sih, "tamanhos_na_nuvem", dict)
    assert sih.main([]) == 0
    assert ftps[antiga].baixados == ["RDES0711.dbc", "RDES0712.dbc"] and ftps[nova].baixados == ["RDES0801.dbc"]


def test_sem_acesso_ao_azure_baixa_tudo_do_datasus(tmp_path, monkeypatch):
    antiga, nova = sih.PASTAS
    ftps = {antiga: FtpFalso({"RDES0712.dbc": DBC}), nova: FtpFalso({"RDES0801.dbc": DBC})}
    for ftp in ftps.values():
        ftp.nlst = lambda f=ftp: list(f.arquivos)
    monkeypatch.setattr(sih, "conectar", ftps.get)
    monkeypatch.setattr(sih, "DESTINO", tmp_path)
    monkeypatch.setattr(sih.sincronizar, "__defaults__", (tmp_path, *sih.sincronizar.__defaults__[1:]))
    monkeypatch.setattr(sih, "tamanhos_na_nuvem", lambda: {"RDES0712.dbc": len(DBC), "RDES0801.dbc": len(DBC)})
    assert sih.main([]) == 0 and not list(tmp_path.glob("*.dbc"))
    assert sih.main(["--baixar-tudo"]) == 0 and len(list(tmp_path.glob("*.dbc"))) == 2


def test_aponta_meses_faltando():
    assert sih.meses_faltando(["RDES0811.dbc", "RDES0902.dbc"]) == ["0812", "0901"]
    assert sih.meses_faltando(["RDES0812.dbc", "RDES0901.dbc"]) == []


def test_baixa_pula_iguais_e_rebaixa_o_republicado(tmp_path):
    ftp = FtpFalso({"RDES0801.dbc": DBC})
    trazer = lambda **k: sih.sincronizar(["RDES0801.dbc"], tmp_path, abrir=lambda: ftp, espera=0, **k)
    assert trazer(so_listar=True) == (1, 0, []) and not list(tmp_path.iterdir())
    assert trazer() == (1, 0, [])
    assert (tmp_path / "RDES0801.dbc").read_bytes() == DBC
    assert trazer() == (0, 1, [])
    ftp.arquivos["RDES0801.dbc"] = DBC + b"\x00"
    assert trazer() == (1, 0, [])


def test_reconecta_depois_de_uma_queda(tmp_path):
    ftp = FtpFalso({"RDES0801.dbc": DBC}, quedas=1)
    assert sih.sincronizar(["RDES0801.dbc"], tmp_path, abrir=lambda: ftp, espera=0) == (1, 0, [])


def test_arquivo_corrompido_nao_e_gravado(tmp_path):
    ftp = FtpFalso({"RDES0801.dbc": DBC[:-4]})
    assert sih.sincronizar(["RDES0801.dbc"], tmp_path, abrir=lambda: ftp, espera=0) == (0, 0, ["RDES0801.dbc"])
    assert not list(tmp_path.iterdir())
