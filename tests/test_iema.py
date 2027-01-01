"""Testes do download das planilhas do IEMA (ADR 0014), com um site falso: sem rede."""
import hashlib

import pytest
import requests

from src.ingestion import iema
from src.nuvem.bronze_azure import substituidos

XLSX, XLS = b"PK\x03\x04", b"\xd0\xcf\x11\xe0"
BASE = "https://iema.es.gov.br/media/CQAI/"


def pagina(*links, titulo="ESTAÇÕES DA REGIÃO DA GRANDE VITÓRIA"):
    """Mesma estrutura da página real (01/01/2027): um título e uma tabela por região."""
    celulas = "".join(f'<td ><span>&nbsp;<a href="{h}">{r}</a></span></td>' for r, h in links)
    return f"""<p><strong>Dados históricos</strong></p><p><span ><strong>{titulo}</strong></span></p>
    <div><table width="217"><tbody><tr ><td colspan="6" ><span>Ano</span></td></tr><tr >{celulas}<td ></td></tr></tbody></table></div>
    <h6>Nota: Dados sujeitos a alteração.</h6><p><strong>ESTAÇÕES DA REGIÃO SUL - ANCHIETA E GUARAPARI*</strong></p>
    <table><tr><td><a href="{BASE}sul.xlsx">2026</a><a href="/media/SUL/x.xlsx"></a></td></tr></table>
    <h3>Rede Automática - Grande Vitória (RAMQAr - RGV)</h3>"""


VELHA, NOVA = BASE + "medicoes-rgv-01-01-2026-a-31-10-2026.xlsx", BASE + "medicoes-rgv-01-01-2026-a-30-11-2026.xlsx"
SEMESTRE = BASE + "Medi%C3%A7%C3%B5es%20RGV%20-%2001.01.2025%20a%2030.06.2025.xlsx"
ANTIGOS = [("2019", "https://iema.es.gov.br/qualidadedoar/dadosdemonitoramento/mensal-2"),
           ("2017", "/media/CQAI/Relatorios_diarios_anuais/RAMQAR_Dados_%202017.xls")]


class Site:
    """Imita requests.Session: um dicionário de endereço para conteúdo."""

    def __init__(self, arquivos):
        self.arquivos, self.pedidos = arquivos, []

    def request(self, metodo, url, **_):
        self.pedidos.append((metodo, url))
        r = requests.Response()
        conteudo = self.arquivos.get(url)
        r.status_code = 404 if conteudo is None else 200
        r._content = b"" if metodo == "HEAD" or conteudo is None else conteudo
        r.headers["Content-Length"] = str(len(conteudo or b""))
        r.url, r.encoding = url, "utf-8"
        return r

    def baixados(self):
        return [u.rsplit("/", 1)[-1] for m, u in self.pedidos if m == "GET" and u != iema.PAGINA_RAMQAR]


def registro(caminho, dados):
    return {caminho: {"caminho": caminho, "fonte": caminho.split("/")[0], "bytes": str(len(dados)),
                      "sha256": hashlib.sha256(dados).hexdigest()}}


@pytest.fixture
def manifesto():
    return (registro("ramqar/rgv/medicoes-rgv-01-01-2026-a-31-10-2026.xlsx", XLSX + b"2026")
            | registro("ramqar/rgv/Medições RGV - 01.01.2025 a 30.06.2025 (1).xlsx", XLSX + b"2025")
            | registro("ramqar/rgv/Janeiro_dezembro_2019_RAMQAr.V3.xls", XLS + b"2019")
            | registro("ramqar/rgv/RAMQAR_Dados_ 2017.xls", XLS + b"2017")
            | registro("datasus/sih/RDES2610.dbc", b"sih")
            | registro("rmps/rmps_rgv_consolidado.xlsx", XLSX + b"poeira"))


def site(*links, **extra):
    links = links or (("2026", VELHA), ("2025", SEMESTRE), *ANTIGOS)
    return Site({iema.PAGINA_RAMQAR: pagina(*links).encode(), VELHA: XLSX + b"2026", SEMESTRE: XLSX + b"2025",
                 "https://iema.es.gov.br/media/CQAI/Relatorios_diarios_anuais/RAMQAR_Dados_%202017.xls": XLS + b"2017",
                 iema.PLANILHA_RMPS: XLSX + b"poeira", **extra})


def test_le_so_a_tabela_da_grande_vitoria_e_reconhece_o_nome_ja_usado(manifesto):
    nomes = {c.rsplit("/", 1)[-1] for c in manifesto}
    planilhas = iema.planilhas_da_pagina(pagina(("2026", VELHA), ("2025", SEMESTRE), *ANTIGOS), nomes)
    assert [(p.ano, p.nome) for p in planilhas] == [
        (2026, "medicoes-rgv-01-01-2026-a-31-10-2026.xlsx"),
        (2025, "Medições RGV - 01.01.2025 a 30.06.2025 (1).xlsx"),   # o navegador do PO acrescentou o (1)
        (2017, "RAMQAR_Dados_ 2017.xls")]


def test_sem_novidade_so_compara_tamanhos(manifesto, tmp_path):
    s, antes = site(), dict(manifesto)
    assert iema.sincronizar(s, manifesto, tmp_path) == ([], [], [])
    assert s.baixados() == ["Resultados_Consolidados_PS.xlsx"]        # a da poeira é pequena e vem sempre
    assert manifesto == antes and not list(tmp_path.rglob("*.xls*"))


def test_baixa_a_alterada_e_a_poeira_pelo_conteudo(manifesto, tmp_path):
    s = site(**{VELHA: XLSX + b"2026 corrigida", iema.PLANILHA_RMPS: XLSX + b"POEIRA"})   # poeira: mesmo tamanho
    mudou, substituidas, problemas = iema.sincronizar(s, manifesto, tmp_path)
    assert mudou == ["ramqar/rgv/medicoes-rgv-01-01-2026-a-31-10-2026.xlsx", "rmps/rmps_rgv_consolidado.xlsx"]
    assert not substituidas and not problemas
    assert (tmp_path / mudou[0]).read_bytes() == XLSX + b"2026 corrigida"


def test_parcial_com_nome_novo_substitui_a_antiga(manifesto, tmp_path):
    s = site(("2026", NOVA), ("2025", SEMESTRE), *ANTIGOS, **{NOVA: XLSX + b"ate novembro"})
    mudou, substituidas, problemas = iema.sincronizar(s, manifesto, tmp_path)
    velha = "ramqar/rgv/medicoes-rgv-01-01-2026-a-31-10-2026.xlsx"
    assert mudou == ["ramqar/rgv/medicoes-rgv-01-01-2026-a-30-11-2026.xlsx"] and substituidas == [velha] and not problemas
    assert velha not in manifesto and substituidos("ramqar/rgv/", manifesto) == {velha}


def test_se_a_nova_nao_baixa_a_antiga_continua_valendo(manifesto, tmp_path):
    s = site(("2026", NOVA), ("2025", SEMESTRE), *ANTIGOS)       # o link novo dá 404
    mudou, substituidas, problemas = iema.sincronizar(s, manifesto, tmp_path)
    assert not mudou and not substituidas and len(problemas) == 1 and "404" in problemas[0]
    assert "ramqar/rgv/medicoes-rgv-01-01-2026-a-31-10-2026.xlsx" in manifesto


def test_planilha_que_some_sem_substituta_e_problema(manifesto, tmp_path):
    _, substituidas, problemas = iema.sincronizar(site(("2026", VELHA), *ANTIGOS), manifesto, tmp_path)
    assert not substituidas and len(problemas) == 1 and "2025" in problemas[0] and "sumiu" in problemas[0]


@pytest.mark.parametrize("html, motivo", [
    (pagina(("2026", VELHA), titulo="DADOS"), "achei 0"),
    (pagina(("2026", "https://iema.es.gov.br/outra-pagina")), "não leva a uma planilha"),
    (pagina(("dados", VELHA)), "sem ano"),
    (pagina(("2026", "https://exemplo.com/medicoes-2026.xlsx")), "fora do site"),
])
def test_pagina_que_mudou_termina_em_erro(html, motivo):
    with pytest.raises(iema.PaginaMudou, match=motivo):
        iema.planilhas_da_pagina(html)


def test_falha_numa_rede_nao_impede_a_outra(manifesto, tmp_path):
    s = Site({iema.PAGINA_RAMQAR: b"<p>Em manutencao</p>", iema.PLANILHA_RMPS: XLSX + b"poeira nova"})
    mudou, substituidas, problemas = iema.sincronizar(s, manifesto, tmp_path)
    assert mudou == ["rmps/rmps_rgv_consolidado.xlsx"] and not substituidas
    assert len(problemas) == 1 and problemas[0].startswith("RAMQAr")


def test_pagina_de_erro_no_lugar_da_planilha_nao_e_gravada(manifesto, tmp_path):
    s = site(**{iema.PLANILHA_RMPS: b"<html>Sessao expirada</html>"})
    mudou, _, problemas = iema.sincronizar(s, manifesto, tmp_path)
    assert not mudou and "não devolveu uma planilha" in problemas[0] and not list(tmp_path.rglob("*"))


def test_recusa_do_site_nao_e_repetida():
    s = Site({})
    with pytest.raises(requests.HTTPError):
        iema.pedir(s, "GET", VELHA)
    assert len(s.pedidos) == 1
