"""Testes do coletor da API do IQAr."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests

from src.ingestion import iqar
from src.ingestion.iqar import build_output_path, is_valid_payload, save_raw

FIXTURES = Path(__file__).resolve().parent / "fixtures"
VALID_RESPONSE = (FIXTURES / "mapa_valido_com_sentinelas.json").read_bytes()


# --- validação --------------------------------------------------------------

def test_resposta_real_com_sentinelas_e_horarios_atrasados_e_aceita():
    # A fixture tem estações com DataHora 0001-01-01 e horários defasados (SUL6).
    # A bronze aceita como veio; tratar isso é trabalho da silver.
    assert is_valid_payload(VALID_RESPONSE)


@pytest.mark.parametrize(
    "content",
    [b"<html>manutencao</html>", b"[]", b'{"Iqa": 10}', b'[{"Iqa": 10}]', b"\xff\xfe"],
    ids=["html", "lista-vazia", "objeto-em-vez-de-lista", "item-sem-chaves", "bytes-invalidos"],
)
def test_resposta_fora_do_padrao_e_rejeitada(content):
    assert not is_valid_payload(content)


# --- caminho do arquivo -----------------------------------------------------

def test_caminho_converte_horario_de_vitoria_para_utc(tmp_path):
    vitoria = timezone(timedelta(hours=-3))
    collected_at = datetime(2026, 12, 10, 22, 28, 9, tzinfo=vitoria)
    path = build_output_path(collected_at, base_dir=tmp_path)
    assert path == tmp_path / "2026" / "12" / "mapa_20261211T012809Z.json"


def test_caminho_de_rejeitados(tmp_path):
    collected_at = datetime(2026, 12, 11, 1, 28, 9, tzinfo=timezone.utc)
    path = build_output_path(collected_at, base_dir=tmp_path, rejected=True)
    assert path == tmp_path / "_rejeitados" / "mapa_20261211T012809Z.json"


def test_horario_sem_fuso_e_recusado():
    with pytest.raises(ValueError):
        build_output_path(datetime(2026, 12, 11, 1, 28, 9))


# --- gravação ---------------------------------------------------------------

def test_gravacao_cria_pastas_e_preserva_os_bytes(tmp_path):
    path = tmp_path / "2026" / "12" / "mapa.json"
    save_raw(VALID_RESPONSE, path)
    assert path.read_bytes() == VALID_RESPONSE


def test_gravacao_recusa_sobrescrever(tmp_path):
    path = tmp_path / "mapa.json"
    save_raw(b"[]", path)
    with pytest.raises(FileExistsError):
        save_raw(b"[1]", path)


# --- execução completa (main), sem chamar a API de verdade ---------------------

def test_main_grava_resposta_valida_na_bronze(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(iqar, "fetch_mapa", lambda: VALID_RESPONSE)
    assert iqar.main() == 0
    saved = list(tmp_path.glob("data/bronze/iqar_api/*/*/mapa_*Z.json"))
    assert len(saved) == 1
    assert saved[0].read_bytes() == VALID_RESPONSE


def test_main_poe_resposta_estranha_em_quarentena(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(iqar, "fetch_mapa", lambda: b"<html>manutencao</html>")
    assert iqar.main() == 1
    assert len(list(tmp_path.glob("data/bronze/iqar_api/_rejeitados/*.json"))) == 1


def test_main_falha_de_rede_nao_grava_nada(tmp_path, monkeypatch):
    def sem_rede():
        raise requests.ConnectionError("sem rede")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(iqar, "fetch_mapa", sem_rede)
    assert iqar.main() == 1
    assert not (tmp_path / "data").exists()