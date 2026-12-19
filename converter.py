from __future__ import annotations

import re
import unicodedata
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag
from markdownify import MarkdownConverter

_YOUTUBE_EMBED = re.compile(r"youtube(?:-nocookie)?\.com/embed/([\w-]+)")
_CALLOUT_LABELS = {"NOTE", "TIP", "WARNING", "IMPORTANT", "CAUTION", "INFO"}


def slugify(text: str, max_len: int = 80) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text[:max_len].rstrip("-") or "article"


def filename_for(article: dict) -> str:
    return f"{article['id']}-{slugify(article['title'])}.md"


def _absolute(url: str, page_url: str) -> str:
    if url.startswith("//"):
        return "https:" + url
    if url.startswith(("mailto:", "tel:")):
        return url
    return urljoin(page_url, url)


def _video_link(src: str) -> str:
    match = _YOUTUBE_EMBED.search(src)
    if match:
        return f"https://www.youtube.com/watch?v={match.group(1)}"
    return src


def _callout_label(table: Tag) -> str | None:
    rows = table.find_all("tr")
    if not rows or any(len(r.find_all(["td", "th"])) != 1 for r in rows):
        return None
    first = rows[0].get_text(" ", strip=True).rstrip(":").upper()
    return first if first in _CALLOUT_LABELS else "NOTE"


def clean_html(html: str, page_url: str) -> BeautifulSoup:
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup.find_all(["script", "style", "hr", "colgroup", "col"]):
        tag.decompose()

    # Empty anchor targets like <a name="Section"></a>.
    for a in soup.find_all("a"):
        if not a.get("href") and not a.get_text(strip=True):
            a.decompose()

    # Embedded videos become links.
    for frame in soup.find_all(["iframe", "video"]):
        src = frame.get("src") or (frame.find("source") or {}).get("src", "")
        if not src:
            frame.decompose()
            continue
        link = soup.new_tag("a", href=_video_link(_absolute(src, page_url)))
        link.string = "Watch the video"
        frame.replace_with(link)

    # One-column callout tables become blockquotes.
    for table in soup.find_all("table"):
        label = _callout_label(table)
        if label is None:
            continue
        rows = table.find_all("tr")
        body_rows = rows[1:] if rows[0].get_text(" ", strip=True).rstrip(":").upper() == label else rows
        quote = soup.new_tag("blockquote")
        strong = soup.new_tag("strong")
        strong.string = f"{label}:"
        quote.append(strong)
        quote.append(" ")
        for row in body_rows:
            cell = row.find(["td", "th"])
            for child in list(cell.children):
                quote.append(child.extract())
            quote.append(" ")
        (table.find_parent("figure") or table).replace_with(quote)

    # Absolute links and image sources.
    for a in soup.find_all("a", href=True):
        a["href"] = _absolute(a["href"].strip(), page_url)
    for img in soup.find_all("img", src=True):
        img["src"] = _absolute(img["src"].strip(), page_url)

    # Presentation wrappers carry no meaning.
    for tag in soup.find_all(["span", "figure", "div", "font", "u"]):
        tag.unwrap()

    # Drop every attribute except the few Markdown needs.
    keep = {"a": {"href"}, "img": {"src", "alt"}, "code": {"class"}, "td": {"colspan"}, "th": {"colspan"}}
    for tag in soup.find_all(True):
        allowed = keep.get(tag.name, set())
        tag.attrs = {k: v for k, v in tag.attrs.items() if k in allowed}

    return soup


class _Converter(MarkdownConverter):
    def convert_pre(self, el, text, *args, **kwargs):
        code = el.get_text().strip("\n")
        lang = ""
        code_tag = el.find("code")
        if code_tag:
            for cls in code_tag.get("class", []):
                if cls.startswith("language-") and cls != "language-auto":
                    lang = cls.removeprefix("language-")
        return f"\n\n```{lang}\n{code}\n```\n\n"


def _tidy(markdown: str) -> str:
    lines = [line.rstrip() for line in markdown.splitlines()]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"\*\*\s*\*\*", "", text) 
    text = re.sub(r"\[\s*\]\([^)]*\)", "", text)
    return text.strip() + "\n"


def article_to_markdown(article: dict) -> str:
    page_url = article["html_url"]
    soup = clean_html(article.get("body") or "", page_url)
    body = _Converter(
        heading_style="ATX",
        bullets="-",
        strong_em_symbol="*",
        table_infer_header=True,
        escape_underscores=False,
        escape_misc=False,
    ).convert_soup(soup)
    header = (
        f"# {article['title'].strip()}\n\n"
        f"Article URL: {page_url}\n"
        f"Last updated: {article.get('updated_at', '')}\n\n"
    )
    return _tidy(header + body)