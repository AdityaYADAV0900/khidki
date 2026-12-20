# -*- coding: utf-8 -*-
"""Production-grade local ThreadingHTTPServer + persistent SQLite single-table store."""
from __future__ import annotations

import argparse
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from ..scripts.seed import seed_store
from .households import create_household
from .neural_voice import synthesize_neural_speech
from .responses import warm_ai_pipeline
from .router import dispatch
from .storage import InMemoryKhidkiStore, SQLiteKhidkiStore
from .ui import DASHBOARD_HTML


def create_app_store(db_path: str | None = None) -> InMemoryKhidkiStore:
    if db_path:
        st: InMemoryKhidkiStore = SQLiteKhidkiStore(db_path)
        os.environ["KHIDKI_STORAGE_MODE"] = f"sqlite:{os.path.basename(db_path)}"
    else:
        st = InMemoryKhidkiStore()
        os.environ["KHIDKI_STORAGE_MODE"] = "local_in_memory"
    if not st.query_prefix("HOUSEHOLD#", sk_exact="META"):
        seed_store(st)
    if st.get_item("HOUSEHOLD#USER-9450094921", "META") is None:
        create_household(
            st,
            {
                "household_id": "USER-9450094921",
                "ward_id": "WARD-DEMO-1",
                "display_name": "Aditya (Sample Mobile)",
                "phone": "+91-94500-94921",
                "consent": {"call": True, "neighbour": True, "asha": True},
            },
            actor="local_seed",
        )
    return st


def make_handler(store: InMemoryKhidkiStore):
    class _Handler(BaseHTTPRequestHandler):
        def _handle(self, method: str) -> None:
            t0 = time.perf_counter()
            parsed = urlparse(self.path)
            if method == "GET" and parsed.path in ("/", "/index.html"):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(DASHBOARD_HTML.encode("utf-8"))
                return

            qs = {k: v[0] for k, v in parse_qs(parsed.query).items()}
            length = int(self.headers.get("Content-Length", "0") or "0")
            body = self.rfile.read(min(length, 4 * 1024 * 1024)).decode("utf-8") if length > 0 else ""
            event = {
                "requestContext": {"http": {"method": method, "path": parsed.path}},
                "queryStringParameters": qs,
                "headers": dict(self.headers.items()),
                "body": body,
            }
            resp = dispatch(event, store=store)
            self.send_response(resp["statusCode"])
            for k, v in (resp.get("headers") or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(resp["body"].encode("utf-8"))
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            print(json.dumps({"method": method, "path": parsed.path, "status": resp["statusCode"], "ms": ms}), flush=True)

        def do_GET(self): self._handle("GET")
        def do_POST(self): self._handle("POST")
        def do_OPTIONS(self): self._handle("OPTIONS")
        def log_message(self, fmt, *args): pass

    return _Handler


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default=os.getenv("HOST", "0.0.0.0"))
    ap.add_argument("--port", type=int, default=int(os.getenv("PORT", "8000")))
    ap.add_argument("--db", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tmp", "khidki_local.db"))
    args = ap.parse_args()
    st = create_app_store(args.db)
    warm_ai_pipeline()
    if os.getenv("KHIDKI_SKIP_TTS_WARMUP", "0") != "1":
        try:
            synthesize_neural_speech("Hello, how can I help you?", voice="auto")
        except Exception:
            pass
    srv = ThreadingHTTPServer((args.host, args.port), make_handler(st))
    print(f"Khidki backend listening on http://{args.host}:{args.port} (db={args.db})", flush=True)
    srv.serve_forever()
