from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from google import genai

from converter import article_to_markdown, filename_for
from scraper import DEFAULT_BASE_URL, fetch_articles
from uploader import StoreSync

log = logging.getLogger("main")


def write_markdown(articles: list[dict], out_dir: Path) -> dict[str, str]:
    """Write one .md per article; return {filename: markdown}."""
    out_dir.mkdir(parents=True, exist_ok=True)
    docs: dict[str, str] = {}
    for article in articles:
        name = filename_for(article)
        markdown = article_to_markdown(article)
        (out_dir / name).write_text(markdown, encoding="utf-8")
        docs[name] = markdown
    return docs


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    for name in ("httpx", "httpx2"):
        logging.getLogger(name).setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(description="Scrape help-center articles, convert to Markdown, sync the delta.")
    parser.add_argument("--scrape-only", action="store_true", help="write Markdown, skip upload")
    parser.add_argument("--limit", type=int, default=int(os.getenv("ARTICLE_LIMIT") or 0) or None)
    parser.add_argument("--out-dir", default=os.getenv("OUT_DIR", "articles"))
    args = parser.parse_args(argv)

    articles = fetch_articles(os.getenv("HELP_CENTER_URL", DEFAULT_BASE_URL), limit=args.limit)
    docs = write_markdown(articles, Path(args.out_dir))
    log.info("Wrote %d Markdown files to %s/", len(docs), args.out_dir)

    if args.scrape_only:
        return 0

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        log.error("GEMINI_API_KEY is not set")
        return 1
    sync = StoreSync(genai.Client(api_key=api_key), os.getenv("FILE_SEARCH_STORE") or "optibot-kb")
    summary = sync.sync(docs, Path(args.out_dir), allow_delete=args.limit is None)
    summary["articles_scraped"] = len(docs)
    log.info("Run summary: %s", json.dumps(summary))
    Path(os.getenv("LAST_RUN_FILE", "last_run.json")).write_text(json.dumps(summary, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
