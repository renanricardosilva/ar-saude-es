"""Confere o projeto do Power BI sem abri-lo: os gráficos só usam campos que existem no modelo."""
import json
import re
from pathlib import Path

import pytest

PAINEL = Path(__file__).resolve().parents[1] / "powerbi"
TABELAS = sorted((PAINEL / "ar-saude-es.SemanticModel" / "definition" / "tables").glob("*.tmdl"))
VISUAIS = sorted((PAINEL / "ar-saude-es.Report" / "definition" / "pages").glob("*/visuals/*/visual.json"))


def nomes(texto, tipo):
    """Nomes de colunas ou medidas declarados num arquivo do modelo."""
    return {a or b for a, b in re.findall(rf"^\t{tipo} (?:'([^']+)'|([^\s=]+))", texto, re.M)}


@pytest.fixture(scope="module")
def modelo():
    campos = {}
    for arquivo in TABELAS:
        texto = arquivo.read_text(encoding="utf-8")
        tabela = re.search(r"^table (?:'([^']+)'|(\S+))", texto, re.M)
        campos[tabela.group(1) or tabela.group(2)] = nomes(texto, "column") | nomes(texto, "measure")
    return campos


def campos_usados(no):
    """(tabela, campo) de cada coluna ou medida citada num visual."""
    if isinstance(no, dict):
        for tipo in ("Column", "Measure"):
            if tipo in no and "Entity" in no[tipo]["Expression"]["SourceRef"]:
                yield no[tipo]["Expression"]["SourceRef"]["Entity"], no[tipo]["Property"]
        for filho in no.values():
            yield from campos_usados(filho)
    elif isinstance(no, list):
        for filho in no:
            yield from campos_usados(filho)


def test_graficos_usam_campos_que_existem(modelo):
    usados = {c for v in VISUAIS for c in campos_usados(json.loads(v.read_text(encoding="utf-8")))}
    assert len(usados) > 20
    assert not [(t, c) for t, c in usados if c not in modelo.get(t, set())]


def test_endereco_do_banco_fica_num_lugar_so():
    assert not [t.name for t in TABELAS if "localhost" in t.read_text(encoding="utf-8")]


def test_nenhuma_pagina_junta_ar_e_internacoes():
    """O painel não pode sugerir associação antes da análise (ADR 0013 e 0015)."""
    medidas = next(t for t in TABELAS if t.stem == "Medidas").read_text(encoding="utf-8")
    fonte = {}
    for trecho in re.split(r"(?=^\tmeasure )", medidas, flags=re.M)[1:]:
        (nome,) = nomes(trecho, "measure")
        fonte[nome] = {f for f, tabela in (("ar", "'Ar por dia'"), ("saude", "'Internações por dia'")) if tabela in trecho}
    paginas = {}
    for v in VISUAIS:
        usadas = [c for t, c in campos_usados(json.loads(v.read_text(encoding="utf-8"))) if t == "Medidas"]
        paginas.setdefault(v.parents[2].name, set()).update(*(fonte[m] for m in usadas))
    assert sorted(paginas.values(), key=sorted) == [{"ar"}, {"saude"}]
