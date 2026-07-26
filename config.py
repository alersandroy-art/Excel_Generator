"""Общие настройки проекта.

Значения читаются из файла .env (см. .env.example).
"""

from __future__ import annotations

import os
from pathlib import Path

# Корень проекта (папка с этим файлом).
BASE_DIR = Path(__file__).resolve().parent


def _load_dotenv(path: Path) -> None:
    """Простой разбор .env без внешних зависимостей."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        # Не перезаписываем переменные, уже заданные в системе.
        os.environ.setdefault(key, value)


_load_dotenv(BASE_DIR / ".env")

# JSON-ключ сервисного аккаунта Google Cloud.
_credentials_name = os.environ.get(
    "GOOGLE_CREDENTIALS_PATH",
    "service_account.json",
)
CREDENTIALS_FILE = (
    Path(_credentials_name)
    if Path(_credentials_name).is_absolute()
    else BASE_DIR / _credentials_name
)

# ID Google Таблицы из URL (.../d/<ID>/edit).
SPREADSHEET_ID = os.environ.get("GOOGLE_SPREADSHEET_ID", "")
