"""Coletor horário da API do Índice de Qualidade do Ar (IQAr) do IEMA.

Guarda a resposta da API exatamente como recebida, na camada bronze.
A interpretação dos dados (sentinelas, duplicatas, fuso) fica na silver.
"""

from datetime import datetime, timezone
from pathlib import Path

API_URL = "https://qualidadedoarapi.es.gov.br/api/mapa"
USER_AGENT = "ar-saude-es/0.1 (+https://github.com/renanricardosilva/ar-saude-es)"
BRONZE_DIR = Path("data/bronze/iqar_api")
TIMEOUT_SECONDS = 30


def fetch_mapa(url: str = API_URL, timeout: int = TIMEOUT_SECONDS) -> bytes:
    """Consulta a API e devolve o corpo da resposta, sem alterações."""
    raise NotImplementedError


def build_output_path(collected_at: datetime, base_dir: Path = BRONZE_DIR) -> Path:
    """Monta o caminho do arquivo: base/AAAA/MM/mapa_AAAAMMDDTHHMMZ.json (UTC)."""
    raise NotImplementedError


def save_raw(content: bytes, path: Path) -> None:
    """Grava os bytes no caminho, criando as pastas que faltarem."""
    raise NotImplementedError


def main() -> int:
    """Executa uma coleta. Devolve 0 em caso de sucesso e 1 em caso de falha."""
    collected_at = datetime.now(timezone.utc)
    content = fetch_mapa()
    path = build_output_path(collected_at)
    save_raw(content, path)
    print(f"Coleta salva em {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())