from chunking import estimate_chunks
from uploader import RemoteDoc, article_id, plan_delta, sha256


def test_article_id_comes_from_filename():
    assert article_id("360051014713-how-to-use-youtube.md") == "360051014713"


def test_plan_delta_splits_added_updated_skipped_deleted():
    local = {"1-a.md": "same", "2-b.md": "new text", "3-c.md": "brand new"}
    remote = {
        "1": RemoteDoc(name="docs/1", sha=sha256("same")),
        "2": RemoteDoc(name="docs/2", sha=sha256("old text")),
        "9": RemoteDoc(name="docs/9", sha="x"),
    }
    delta = plan_delta(local, remote)
    assert delta.added == ["3-c.md"]
    assert delta.updated == ["2-b.md"]
    assert delta.skipped == ["1-a.md"]
    assert delta.deleted == ["9"]


def test_second_run_skips_everything():
    local = {"1-a.md": "one", "2-b.md": "two"}
    remote = {article_id(f): RemoteDoc(name=f, sha=sha256(md)) for f, md in local.items()}
    delta = plan_delta(local, remote)
    assert delta.skipped == sorted(local) and not (delta.added or delta.updated or delta.deleted)


def test_limited_run_does_not_delete():
    delta = plan_delta({"1-a.md": "x"}, {"9": RemoteDoc(name="docs/9", sha="y")}, allow_delete=False)
    assert delta.deleted == []


def test_estimate_chunks():
    assert estimate_chunks("") == 0
    assert estimate_chunks("word " * 400) == 1
    assert estimate_chunks("word " * 401) == 2
    assert estimate_chunks("word " * 760) == 2
    assert estimate_chunks("word " * 761) == 3
