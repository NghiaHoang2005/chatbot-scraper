from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()


def _get(name: str, default: str) -> str:
    # An empty value in .env (e.g. `OUT_DIR=`) means "use the default".
    return os.getenv(name) or default


def require(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise SystemExit(f"{name} is not set (see .env.sample)")
    return value


HELP_CENTER_URL = _get("HELP_CENTER_URL", "https://support.optisigns.com")
FILE_SEARCH_STORE = _get("FILE_SEARCH_STORE", "optibot-kb")
OUT_DIR = _get("OUT_DIR", "articles")
LAST_RUN_FILE = _get("LAST_RUN_FILE", "last_run.json")
LOG_LEVEL = _get("LOG_LEVEL", "INFO")
ARTICLE_LIMIT = int(_get("ARTICLE_LIMIT", "0")) or None
# localhost only by default: every chat request spends API quota.
WEB_HOST = _get("WEB_HOST", "127.0.0.1")
WEB_PORT = int(_get("WEB_PORT", "8000"))
