# kb-sync: help-center → Gemini File Search, daily

**Demo video (7 min):** https://drive.google.com/file/d/1LuhpT1hI6bXKkfHJJDnDTaY1-nGqVJfW/view

Scrapes every public article from the OptiSigns help center (Zendesk API), converts it to clean Markdown, and keeps a **Gemini File Search** store in sync. Each day it uploads only what changed. `ask.py` answers questions from that store using the assignment's system prompt.

```
scraper.py → converter.py → articles/*.md → uploader.py (delta) → File Search store ← ask.py ← web.py
```

## Setup

```bash
cp .env.sample .env            # put your key from aistudio.google.com in API_KEY
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
```

## Run locally

```bash
python main.py --scrape-only        # write Markdown to ./articles only
python main.py                      # scrape + sync delta to the store, writes last_run.json
python main.py --limit 5            # quick run on 5 articles (never deletes)
python ask.py "How do I add a YouTube video?"
python web.py                       # chat UI on http://127.0.0.1:8000
pytest -q                           # 16 tests, no network
```

With Docker (runs once, exits 0):

```bash
docker build -t kb-sync .
docker run --rm -e API_KEY=... kb-sync
```

All settings are read in `config.py`. Only `API_KEY` is required for the job (`GEMINI_MODEL` too for `ask.py` and `web.py`); see `.env.sample`.

## How it works

- **Scrape:** `GET /api/v2/help_center/en-us/articles.json`, following `next_page` and retrying on 429/5xx. Drafts and empty articles are skipped (399 articles today).
- **Clean:** BeautifulSoup strips scripts, styles, empty anchors and presentational tags/attributes. Links and images are made absolute, YouTube iframes become links, one-column "TIP/NOTE" tables become blockquotes, and code blocks are fenced with their language. Each file is `<id>-<slug>.md` and starts with `# Title` plus an `Article URL:` line so answers can cite it.
- **Delta:** every document in the store carries `custom_metadata` `{article_id, sha256}`. Each run lists the store and compares hashes. New articles are **added**; articles whose hash changed are **updated** (old document deleted, new one uploaded); unchanged ones are **skipped**; articles gone from the site are **deleted**. The state lives in the store itself, so the job needs no database or disk.
- **Chunking:** whitespace chunker, **400 tokens per chunk with 40 tokens overlap**. The articles are how-tos (median 663 words) split into `##` sections, 90% of which are under 250 words. A 400-token window therefore usually holds a whole section, so a retrieved chunk is a complete step list rather than half of one. The overlap keeps sentences that cross a boundary readable. `chunking.py` estimates chunks from word count for the log, because the API does not report it.

First full run: 396 added + 3 skipped, about 1,117 chunks. Second run: `0 added, 0 updated, 399 skipped`.

## Daily job

GitHub Actions (`.github/workflows/daily.yml`) runs every day at 02:00 UTC and can also be triggered by hand. It runs the tests, builds the Docker image and runs it with the `API_KEY` repository secret. The run page shows the `added / updated / skipped / deleted` counts, and `last_run.json` is kept as an artifact.

**Job logs:** https://github.com/NghiaHoang2005/chatbot-scraper/actions/workflows/daily.yml
(example run: [#2](https://github.com/NghiaHoang2005/chatbot-scraper/actions/runs/50511403403), `0 added, 0 updated, 399 skipped`)

## Assistant

Google AI Studio's playground cannot attach a File Search store (its only tools are Google Search, URL context, code execution, function calling and structured outputs). So the assistant is `ask.py`: `gemini-2.5-flash` with the verbatim system prompt and the File Search tool. It also prints which store documents were retrieved.

Since the playground could not be used for the sanity check, `web.py` provides its replacement: a small playground-style chat UI on top of the same `ask()` function, with no extra dependencies (standard-library HTTP server, one HTML file). The settings panel shows the model, the verbatim system prompt and the File Search store, so one screen shows the whole setup. The UI keeps the conversation history and lists the retrieved store documents under each answer. Opening `/?q=<question>` asks right away.

Sample question "How do I add a YouTube video?": five steps, a link to the source article, and the retrieved document `360051014713-how-to-use-youtube-with-optisigns.md`.

![OptiBot UI answering "How do I add a YouTube video?" with its source article](docs/screenshot.png)

## What I'd do with more time

- Section-aware chunking (split on `##` headings) and a small eval set of support questions to tune it.
- Also detect deleted or renamed articles via Zendesk's incremental export API instead of a full re-scrape.
