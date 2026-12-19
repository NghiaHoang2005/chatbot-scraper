"""Daily job: scrape help-center articles, convert to Markdown, sync the delta.

Usage:
    python main.py                # scrape + upload changes to the vector store
    python main.py --scrape-only  # just write Markdown files to ./articles
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from converter import article_to_markdown, filename_for
from scraper import DEFAULT_BASE_URL, fetch_articles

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
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--scrape-only", action="store_true", help="write Markdown, skip upload")
    parser.add_argument("--limit", type=int, default=int(os.getenv("ARTICLE_LIMIT", "0")) or None)
    parser.add_argument("--out-dir", default=os.getenv("OUT_DIR", "articles"))
    args = parser.parse_args(argv)

    articles = fetch_articles(os.getenv("HELP_CENTER_URL", DEFAULT_BASE_URL), limit=args.limit)
    docs = write_markdown(articles, Path(args.out_dir))
    log.info("Wrote %d Markdown files to %s/", len(docs), args.out_dir)

    if args.scrape_only:
        return 0
    log.error("Upload step not implemented yet")
    return 1


if __name__ == "__main__":
    sys.exit(main())
