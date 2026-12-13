"""Coletor horário da API do Índice de Qualidade do Ar (IQAr) do IEMA.

Guarda a resposta da API exatamente como recebida, na camada bronze.
A interpretação dos dados (sentinelas, duplicatas, fuso) fica na silver.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

API_URL = "https://qualidadedoarapi.es.gov.br/api/mapa"
USER_AGENT = "ar-saude-es/0.1 (+https://github.com/renanricardosilva/ar-saude-es)"
BRONZE_DIR = Path("data/bronze/iqar_api")
TIMEOUT_SECONDS = 30
REQUIRED_KEYS = {"IdEstacao", "DataHora"}


def fetch_mapa(url: str = API_URL, timeout: int = TIMEOUT_SECONDS) -> bytes:
    """Consulta a API e devolve o corpo da resposta, sem alterações.

    Levanta requests.RequestException em falha de rede, tempo esgotado
    ou status HTTP de erro (4xx/5xx).
    """
    response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
    response.raise_for_status()
    return response.content


def is_valid_payload(content: bytes) -> bool:
    """Confere a forma mínima da resposta: lista não vazia de objetos com IdEstacao e DataHora.

    Não julga os valores (sentinelas, duplicatas): isso é trabalho da silver.
    """
    try:
        data = json.loads(content)
    except ValueError:
        return False
    if not isinstance(data, list) or not data:
        return False
    return all(isinstance(item, dict) and REQUIRED_KEYS <= item.keys() for item in data)


def build_output_path(
    collected_at: datetime, base_dir: Path = BRONZE_DIR, rejected: bool = False
) -> Path:
    """Monta o caminho do arquivo a partir do horário da coleta, em UTC.

    Aceita: base/AAAA/MM/mapa_AAAAMMDDTHHMMSSZ.json
    Rejeitada: base/_rejeitados/mapa_AAAAMMDDTHHMMSSZ.json
    """
    if collected_at.tzinfo is None:
        raise ValueError("collected_at precisa ter fuso horário (use timezone.utc)")
    stamp = collected_at.astimezone(timezone.utc)
    folder = base_dir / "_rejeitados" if rejected else base_dir / f"{stamp:%Y}" / f"{stamp:%m}"
    return folder / f"mapa_{stamp:%Y%m%dT%H%M%SZ}.json"


def save_raw(content: bytes, path: Path) -> None:
    """Grava os bytes num arquivo novo, criando as pastas que faltarem.

    Recusa sobrescrever: a bronze é imutável.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as file:
        file.write(content)


def main() -> int:
    """Executa uma coleta. Devolve 0 em caso de sucesso e 1 em caso de falha."""
    collected_at = datetime.now(timezone.utc)
    try:
        content = fetch_mapa()
    except requests.RequestException as error:
        print(f"Falha ao consultar a API: {error}", file=sys.stderr)
        return 1

    if is_valid_payload(content):
        path = build_output_path(collected_at)
        save_raw(content, path)
        print(f"Coleta salva em {path}")
        return 0

    path = build_output_path(collected_at, rejected=True)
    save_raw(content, path)
    print(f"Resposta fora do padrão, guardada em {path}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())