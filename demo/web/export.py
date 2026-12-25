"""Build the demo as one HTML file that needs nothing behind it.

The served page asks a Python process to run the desk. A reader who follows a link from a
README has no such process, and a hosted static page has no Python either. Both runs the
page can show are already deterministic — a scripted stand-in and a recorded model — so the
whole thing can be shipped as a file with its runs inside it.

    python -m demo.web.export --out docs/index.html
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .. import report, session as session_module
from .server import STATIC
from .server import build_provider

ARMS = ("gated", "ungated")
#: Only these two are portable: both are deterministic, with no key and no network.
EXPORTED = ("scripted", "recorded")


def build_runs() -> dict[str, Any]:
    runs: dict[str, Any] = {}
    for name in EXPORTED:
        sessions = [
            session_module.run_session(build_provider(name), arm=arm)
            for arm in ARMS
        ]
        payload = report.as_json(sessions)
        payload["provider"] = name
        runs[name] = payload
    return runs


def build(out: Path) -> Path:
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    css = (STATIC / "styles.css").read_text(encoding="utf-8")
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    runs = build_runs()

    html = html.replace('<link rel="stylesheet" href="styles.css">', f"<style>\n{css}\n</style>")
    html = html.replace(
        '<script src="app.js"></script>',
        "<script>window.__RUNS__ = " + json.dumps(runs, separators=(",", ":")) + ";</script>\n"
        f"<script>\n{js}\n</script>",
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(prog="demo.web.export", description="Build the single-file demo.")
    parser.add_argument("--out", type=Path, default=Path("docs/index.html"))
    args = parser.parse_args()
    path = build(args.out)
    print(f"wrote {path} ({path.stat().st_size // 1024} KiB, runs: {', '.join(EXPORTED)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
