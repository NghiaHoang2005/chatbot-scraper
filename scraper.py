from __future__ import annotations

import logging
import time

import requests

log = logging.getLogger(__name__)

DEFAULT_LOCALE = "en-us"


def _get_json(session: requests.Session, url: str, retries: int = 4) -> dict:
    for attempt in range(retries + 1):
        try:
            resp = session.get(url, timeout=30)
        except (requests.ConnectionError, requests.Timeout) as exc:
            if attempt == retries:
                raise
            log.warning("%s on %s, retrying in %ss", type(exc).__name__, url, 2 ** attempt)
            time.sleep(2 ** attempt)
            continue
        if resp.status_code == 429 or resp.status_code >= 500:
            if attempt == retries:
                resp.raise_for_status()
            retry_after = resp.headers.get("Retry-After", "")
            wait = int(retry_after) if retry_after.isdigit() else 2 ** attempt
            log.warning("HTTP %s on %s, retrying in %ss", resp.status_code, url, wait)
            time.sleep(wait)
            continue
        resp.raise_for_status()
        return resp.json()
    raise RuntimeError("unreachable")


def fetch_articles(
    base_url: str,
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