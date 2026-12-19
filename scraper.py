from __future__ import annotations

import logging
import time

import requests

log = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://support.optisigns.com"
DEFAULT_LOCALE = "en-us"


def _get_json(session: requests.Session, url: str, retries: int = 4) -> dict:
    for attempt in range(retries + 1):
        resp = session.get(url, timeout=30)
        if resp.status_code == 429 or resp.status_code >= 500:
            if attempt == retries:
                resp.raise_for_status()
            wait = int(resp.headers.get("Retry-After", 2 ** attempt))
            log.warning("HTTP %s on %s, retrying in %ss", resp.status_code, url, wait)
            time.sleep(wait)
            continue
        resp.raise_for_status()
        return resp.json()
    raise RuntimeError("unreachable")


def fetch_articles(
    base_url: str = DEFAULT_BASE_URL,
    locale: str = DEFAULT_LOCALE,
    limit: int | None = None,
    session: requests.Session | None = None,
) -> list[dict]:
    session = session or requests.Session()
    url = f"{base_url}/api/v2/help_center/{locale}/articles.json?per_page=100&sort_by=updated_at&sort_order=desc"
    articles: list[dict] = []
    while url:
        page = _get_json(session, url)
        for article in page.get("articles", []):
            if article.get("draft") or not article.get("body"):
                continue
            articles.append(article)
            if limit and len(articles) >= limit:
                return articles
        url = page.get("next_page")
    log.info("Fetched %d articles from %s", len(articles), base_url)
    return articles