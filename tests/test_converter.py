from converter import article_to_markdown, filename_for, slugify

PAGE = "https://support.example.com/hc/en-us/articles/123-Add-a-Video"


def make_article(body: str, title: str = "Add a Video") -> dict:
    return {"id": 123, "title": title, "html_url": PAGE, "updated_at": "2026-12-01T00:00:00Z", "body": body}


def convert(body: str) -> str:
    return article_to_markdown(make_article(body))


def test_header_has_title_and_article_url():
    md = convert("<p>Hello</p>")
    assert md.startswith("# Add a Video\n\nArticle URL: " + PAGE)


def test_headings_and_lists_are_kept():
    md = convert("<h2>Steps</h2><ol><li>Open</li><li>Save</li></ol>")
    assert "## Steps" in md
    assert "1. Open" in md and "2. Save" in md


def test_relative_and_anchor_links_become_absolute():
    md = convert('<p><a href="/hc/en-us/articles/9">Other</a> and <a href="#Setup">Setup</a></p>')
    assert "[Other](https://support.example.com/hc/en-us/articles/9)" in md
    assert f"[Setup]({PAGE}#Setup)" in md


def test_noise_is_removed():
    md = convert('<p><a name="Top"></a></p><hr><p><span style="color: red;" id="x">Plain</span></p>')
    assert "Plain" in md
    assert "span" not in md and "style" not in md and "---" not in md and "[]" not in md


def test_code_block_is_fenced_with_language():
    md = convert('<pre><code class="language-bash">echo hi\nls</code></pre>')
    assert "```bash\necho hi\nls\n```" in md


def test_callout_table_becomes_blockquote():
    md = convert(
        "<figure><table><tbody><tr><td><strong>TIP</strong></td></tr>"
        "<tr><td>Restart the player.</td></tr></tbody></table></figure>"
    )
    assert "> **TIP:** Restart the player." in md
    assert "|" not in md


def test_data_table_uses_first_row_as_header():
    md = convert(
        "<table><tbody><tr><td>Device</td><td>Path</td></tr>"
        "<tr><td>USB</td><td>/mnt/usb_1</td></tr></tbody></table>"
    )
    assert "| Device | Path |\n| --- | --- |\n| USB | /mnt/usb_1 |" in md


def test_youtube_iframe_becomes_link():
    md = convert('<p><iframe src="//www.youtube-nocookie.com/embed/AbC_123"></iframe></p>')
    assert "[Watch the video](https://www.youtube.com/watch?v=AbC_123)" in md


def test_images_keep_absolute_src_and_alt():
    md = convert('<p><img src="/hc/article_attachments/5" alt="Menu"></p>')
    assert "![Menu](https://support.example.com/hc/article_attachments/5)" in md


def test_slug_and_filename():
    assert slugify("What’s New? Café & More!") == "whats-new-cafe-more"
    assert filename_for(make_article("", title="How to Add a YouTube Video")) == "123-how-to-add-a-youtube-video.md"
