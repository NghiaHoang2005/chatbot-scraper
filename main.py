from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from google import genai

import config
from converter import article_to_markdown, filename_for
from scraper import fetch_articles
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
    logging.basicConfig(
        level=config.LOG_LEVEL,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    for name in ("httpx", "httpx2"):
        logging.getLogger(name).setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(description="Scrape help-center articles, convert to Markdown, sync the delta.")
    parser.add_argument("--scrape-only", action="store_true", help="write Markdown, skip upload")
    parser.add_argument("--limit", type=int, default=config.ARTICLE_LIMIT)
    parser.add_argument("--out-dir", default=config.OUT_DIR)
    args = parser.parse_args(argv)

    articles = fetch_articles(config.HELP_CENTER_URL, limit=args.limit)
    docs = write_markdown(articles, Path(args.out_dir))
    log.info("Wrote %d Markdown files to %s/", len(docs), args.out_dir)

    if args.scrape_only:
        return 0

    sync = StoreSync(genai.Client(api_key=config.require("API_KEY")), config.FILE_SEARCH_STORE)
    summary = sync.sync(docs, Path(args.out_dir), allow_delete=args.limit is None)
    summary["articles_scraped"] = len(docs)
    log.info("Run summary: %s", json.dumps(summary))
    Path(config.LAST_RUN_FILE).write_text(json.dumps(summary, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
