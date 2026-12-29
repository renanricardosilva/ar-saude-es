"""Testes da silver no Azure, com um contêiner falso."""
import io
import json

import pandas as pd
import pytest

azure_exc = pytest.importorskip("azure.core.exceptions")
from src.nuvem import silver_azure as silver  # noqa: E402


class Falso:
    def __init__(self, falhar_em=None, corromper=None):
        self.blobs, self.falhar_em, self.corromper = {}, falhar_em, corromper

    def upload_blob(self, nome, conteudo, overwrite=False):
        if self.falhar_em and self.falhar_em in nome:
            raise ConnectionError("caiu")
        assert overwrite or nome not in self.blobs
        self.blobs[nome] = b"lixo" if self.corromper and self.corromper in nome else conteudo

    def download_blob(self, nome):
        if nome not in self.blobs:
            raise azure_exc.ResourceNotFoundError(nome)
        return type("B", (), {"readall": lambda _s, c=self.blobs[nome]: c})()


def parquet(ano, n=2, carga="2026-12-25"):
    b = io.BytesIO()
    pd.DataFrame({"n_aih": [f"{ano}{i}" for i in range(n)], "data_internacao": pd.to_datetime([f"{ano}-05-01"] * n),
                  "mes_incompleto": [False] * n, "carregado_em": pd.Timestamp(carga, tz="UTC")}).to_parquet(b, index=False)
    return b.getvalue()


def test_publica_e_le_de_volta():
    c = Falso()
    atual, novo = silver.publicar(c, {"ano=2001/x.parquet": parquet(2001), "ano=2002/x.parquet": parquet(2002, 3)}, "teste")
    df, lido = silver.ler_atual(c, ["n_aih"])
    assert novo and lido == atual and len(df) == 5 == atual["linhas"]
    assert atual["meses_completos"] == ["2001-05", "2002-05"]


def test_mesmo_conteudo_com_outra_hora_de_carga_nao_publica_de_novo():
    c = Falso()
    primeira, _ = silver.publicar(c, {"ano=2001/x.parquet": parquet(2001)}, "a")
    antes = dict(c.blobs)
    segunda, novo = silver.publicar(c, {"ano=2001/x.parquet": parquet(2001, carga="2026-12-29")}, "b")
    assert not novo and segunda == primeira and c.blobs == antes


@pytest.mark.parametrize("defeito", ["falhar_em", "corromper"])
def test_falha_no_meio_mantem_a_versao_anterior(defeito):
    c = Falso()
    boa, _ = silver.publicar(c, {"ano=2001/x.parquet": parquet(2001)}, "a")
    boa_no_blob = json.loads(c.blobs["internacao/atual.json"])
    setattr(c, defeito, "ano=2002")
    with pytest.raises((ConnectionError, silver.SilverInvalida)):
        silver.publicar(c, {"ano=2001/x.parquet": parquet(2001, 9), "ano=2002/x.parquet": parquet(2002)}, "b")
    assert json.loads(c.blobs["internacao/atual.json"]) == boa_no_blob == boa
    assert len(silver.ler_atual(c)[0]) == 2


def test_recusa_arquivo_trocado_e_silver_inexistente():
    c = Falso()
    with pytest.raises(silver.SilverInvalida):
        silver.ler_atual(c)
    atual, _ = silver.publicar(c, {"ano=2001/x.parquet": parquet(2001)}, "a")
    c.blobs[f"internacao/{atual['versao']}/ano=2001/x.parquet"] = parquet(2001, 7)
    with pytest.raises(silver.SilverInvalida):
        silver.ler_atual(c)


def test_nada_para_publicar():
    with pytest.raises(silver.SilverInvalida):
        silver.publicar(Falso(), {}, "a")
