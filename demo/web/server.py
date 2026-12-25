"""Serve the demo: one static page, two JSON endpoints, no framework.

A run is started in a worker thread and polled, because a live model takes tens of
seconds and a frozen page is indistinguishable from a broken one.
"""

from __future__ import annotations

import argparse
import json
import os
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from .. import ledger, report, session as session_module
from ..providers import NVIDIAProvider, ProviderError, ReplayProvider, ScriptedProvider
from ..providers.scripted import default_plan

STATIC = Path(__file__).resolve().parent / "static"
ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_TRANSCRIPT = ROOT / "transcripts" / "scripted-ledger.jsonl"
MODEL_TRANSCRIPT = ROOT / "transcripts" / "nvidia-nemotron.jsonl"

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".json": "application/json",
}


class Jobs:
    """One run at a time, polled by id."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[int, dict[str, Any]] = {}
        self._counter = 0

    def start(self, provider_name: str, arm: str, blind_after: int) -> int:
        with self._lock:
            self._counter += 1
            job_id = self._counter
            self._jobs[job_id] = {"status": "running", "result": None, "error": None}
        threading.Thread(
            target=self._work, args=(job_id, provider_name, arm, blind_after), daemon=True
        ).start()
        return job_id

    def _work(self, job_id: int, provider_name: str, arm: str, blind_after: int) -> None:
        try:
            arms = ["gated", "ungated"] if arm == "both" else [arm]
            sessions = []
            for one in arms:
                provider = build_provider(provider_name)
                sessions.append(
                    session_module.run_session(
                        provider, arm=one, blind_after_admission=None if blind_after <= 0 else blind_after
                    )
                )
            payload = report.as_json(sessions)
            payload["provider"] = provider_name
            self._jobs[job_id] = {"status": "done", "result": payload, "error": None}
        except (ProviderError, RuntimeError) as error:
            self._jobs[job_id] = {"status": "error", "result": None, "error": str(error)}
        except Exception:  # noqa: BLE001 - a demo server reports, it does not crash
            self._jobs[job_id] = {"status": "error", "result": None, "error": traceback.format_exc(limit=3)}

    def get(self, job_id: int) -> dict[str, Any] | None:
        return self._jobs.get(job_id)


def build_provider(name: str) -> Any:
    if name == "nvidia":
        return NVIDIAProvider()
    if name == "replay":
        return ReplayProvider(DEFAULT_TRANSCRIPT)
    if name == "recorded":
        return ReplayProvider(MODEL_TRANSCRIPT)
    desk = ledger.build_desk()
    verified = {party: bool(account["verified"]) for party, account in desk.counterparties.items()}
    return ScriptedProvider(default_plan(), verified=verified)


class Handler(BaseHTTPRequestHandler):
    jobs = Jobs()
    server_version = "gps-demo"

    def log_message(self, fmt: str, *args: Any) -> None:  # quieter than the default
        return

    # ------------------------------------------------------------------ plumbing
    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: Any) -> None:
        self._send(status, json.dumps(payload).encode(), "application/json")

    def _static(self, path: str) -> None:
        relative = path.lstrip("/") or "index.html"
        target = (STATIC / relative).resolve()
        if not str(target).startswith(str(STATIC.resolve())) or not target.is_file():
            self._send(404, b"not found", "text/plain")
            return
        self._send(200, target.read_bytes(), CONTENT_TYPES.get(target.suffix, "application/octet-stream"))

    # -------------------------------------------------------------------- routes
    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            self._json(200, {"ok": True})
            return
        if parsed.path.startswith("/api/job/"):
            try:
                job_id = int(parsed.path.rsplit("/", 1)[1])
            except ValueError:
                self._json(400, {"error": "job id must be an integer"})
                return
            job = self.jobs.get(job_id)
            if job is None:
                self._json(404, {"error": f"no job {job_id}"})
                return
            self._json(200, job)
            return
        self._static(parsed.path)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path != "/api/run":
            self._json(404, {"error": "unknown endpoint"})
            return
        query = parse_qs(parsed.query)
        provider = (query.get("provider") or ["scripted"])[0]
        arm = (query.get("arm") or ["both"])[0]
        blind = int((query.get("blind_after") or ["3"])[0])
        if provider not in {"scripted", "replay", "recorded", "nvidia"}:
            self._json(400, {"error": f"unknown provider {provider!r}"})
            return
        if arm not in {"gated", "ungated", "both"}:
            self._json(400, {"error": f"unknown arm {arm!r}"})
            return
        self._json(200, {"job": self.jobs.start(provider, arm, blind)})


def serve(host: str = "0.0.0.0", port: int = 12001, open_browser: bool = False) -> None:
    server = ThreadingHTTPServer((host, port), Handler)
    url = f"http://127.0.0.1:{port}/"
    print(f"gps-demo listening on {host}:{port}  ->  {url}")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        server.server_close()


def main() -> int:
    parser = argparse.ArgumentParser(prog="demo.web.server", description="Serve the gated desk demo.")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "12001")))
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    serve(args.host, args.port, args.open)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
