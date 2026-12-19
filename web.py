"""Local chat UI for OptiBot: python web.py, then open http://127.0.0.1:8000"""

from __future__ import annotations

import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from google import genai

import config
from ask import SYSTEM_PROMPT, ask
from uploader import StoreSync

log = logging.getLogger("web")
INDEX = Path(__file__).with_name("static") / "index.html"
MAX_TURNS = 20


class Handler(BaseHTTPRequestHandler):
    client: genai.Client
    store: str
    model: str

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data: dict) -> None:
        self._send(status, json.dumps(data).encode(), "application/json")

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path in ("/", "/index.html"):
            self._send(200, INDEX.read_bytes(), "text/html; charset=utf-8")
        elif path == "/api/info":
            self._json(200, {"model": self.model, "store": self.store, "system_prompt": SYSTEM_PROMPT})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:
        if self.path != "/api/chat":
            self._json(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            history = json.loads(self.rfile.read(length))["history"][-MAX_TURNS:]
            history = [{"role": t["role"], "text": str(t["text"])} for t in history]
            if any(t["role"] not in ("user", "model") for t in history):
                raise ValueError("role must be 'user' or 'model'")
            if not history or history[-1]["role"] != "user":
                raise ValueError("history must end with a user turn")
        except (ValueError, KeyError, TypeError) as exc:
            self._json(400, {"error": f"bad request: {exc}"})
            return
        try:
            text, sources = ask(self.client, self.store, self.model, history)
        except Exception as exc:
            log.exception("chat failed")
            self._json(502, {"error": str(exc)})
            return
        self._json(200, {"text": text, "sources": sources})

    def log_message(self, fmt: str, *args) -> None:
        log.info("%s %s", self.address_string(), fmt % args)


def main() -> None:
    logging.basicConfig(level=config.LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    for name in ("httpx", "httpx2"):
        logging.getLogger(name).setLevel(logging.WARNING)
    Handler.client = genai.Client(api_key=config.require("API_KEY"))
    Handler.model = config.require("GEMINI_MODEL")
    Handler.store = StoreSync(Handler.client, config.FILE_SEARCH_STORE).store
    server = ThreadingHTTPServer((config.WEB_HOST, config.WEB_PORT), Handler)
    log.info("OptiBot UI on http://%s:%d", config.WEB_HOST, config.WEB_PORT)
    server.serve_forever()


if __name__ == "__main__":
    main()
