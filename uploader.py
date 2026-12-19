from __future__ import annotations

import hashlib
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path

from google import genai
from google.genai import errors

from chunking import chunking_config, estimate_chunks

log = logging.getLogger(__name__)

RETRYABLE = {429, 500, 502, 503, 504}


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def article_id(filename: str) -> str:
    return filename.split("-", 1)[0]


@dataclass
class RemoteDoc:
    name: str
    sha: str


@dataclass
class Delta:
    added: list[str] = field(default_factory=list)  # filenames
    updated: list[str] = field(default_factory=list)  # filenames
    skipped: list[str] = field(default_factory=list)  # filenames
    deleted: list[str] = field(default_factory=list)  # article ids


def plan_delta(local: dict[str, str], remote: dict[str, RemoteDoc], allow_delete: bool = True) -> Delta:
    """local: {filename: markdown}; remote: {article_id: RemoteDoc}."""
    delta = Delta()
    seen: set[str] = set()
    for filename, markdown in sorted(local.items()):
        aid = article_id(filename)
        seen.add(aid)
        doc = remote.get(aid)
        if doc is None:
            delta.added.append(filename)
        elif doc.sha != sha256(markdown):
            delta.updated.append(filename)
        else:
            delta.skipped.append(filename)
    if allow_delete:
        delta.deleted = sorted(aid for aid in remote if aid not in seen)
    return delta


def _with_retry(fn, *args, retries: int = 5, **kwargs):
    for attempt in range(retries + 1):
        try:
            return fn(*args, **kwargs)
        except errors.APIError as exc:
            if exc.code not in RETRYABLE or attempt == retries:
                raise
            wait = min(60, 2 ** (attempt + 1))
            log.warning("API error %s, retrying in %ss", exc.code, wait)
            time.sleep(wait)
    raise RuntimeError("unreachable")


class StoreSync:
    def __init__(self, client: genai.Client, store_display_name: str):
        self.client = client
        self.store = self._get_or_create_store(store_display_name)

    def _get_or_create_store(self, display_name: str) -> str:
        stores = self.client.file_search_stores
        if display_name.startswith("fileSearchStores/"):
            return display_name
        for store in _with_retry(stores.list):
            if store.display_name == display_name:
                log.info("Using File Search store %s (%s)", display_name, store.name)
                return store.name
        store = _with_retry(stores.create, config={"display_name": display_name})
        log.info("Created File Search store %s (%s)", display_name, store.name)
        return store.name

    def remote_docs(self) -> dict[str, RemoteDoc]:
        docs: dict[str, RemoteDoc] = {}
        pager = _with_retry(self.client.file_search_stores.documents.list, parent=self.store, config={"page_size": 20})
        for doc in pager:
            meta = {m.key: m.string_value for m in doc.custom_metadata or []}
            if "article_id" in meta:
                docs[meta["article_id"]] = RemoteDoc(name=doc.name, sha=meta.get("sha256", ""))
        return docs

    def upload(self, path: Path, markdown: str) -> None:
        aid = article_id(path.name)
        op = _with_retry(
            self.client.file_search_stores.upload_to_file_search_store,
            file_search_store_name=self.store,
            file=str(path),
            config={
                "display_name": path.name,
                "mime_type": "text/markdown",
                "custom_metadata": [
                    {"key": "article_id", "string_value": aid},
                    {"key": "sha256", "string_value": sha256(markdown)},
                ],
                "chunking_config": chunking_config(),
            },
        )
        while not op.done:
            time.sleep(2)
            op = _with_retry(self.client.operations.get, op)
        if op.error:
            raise RuntimeError(f"Upload of {path.name} failed: {op.error}")

    def delete(self, doc_name: str) -> None:
        _with_retry(self.client.file_search_stores.documents.delete, name=doc_name, config={"force": True})

    def sync(self, local: dict[str, str], out_dir: Path, allow_delete: bool = True) -> dict:
        remote = self.remote_docs()
        delta = plan_delta(local, remote, allow_delete=allow_delete)
        log.info(
            "Delta: %d added, %d updated, %d skipped, %d deleted",
            len(delta.added), len(delta.updated), len(delta.skipped), len(delta.deleted),
        )
        chunks = 0
        for filename in delta.updated:
            self.delete(remote[article_id(filename)].name)
        for filename in delta.added + delta.updated:
            self.upload(out_dir / filename, local[filename])
            chunks += estimate_chunks(local[filename])
            log.info("Uploaded %s", filename)
        for aid in delta.deleted:
            self.delete(remote[aid].name)
            log.info("Deleted article %s from store", aid)
        return {
            "store": self.store,
            "added": len(delta.added),
            "updated": len(delta.updated),
            "skipped": len(delta.skipped),
            "deleted": len(delta.deleted),
            "files_uploaded": len(delta.added) + len(delta.updated),
            "chunks_uploaded_est": chunks,
        }
