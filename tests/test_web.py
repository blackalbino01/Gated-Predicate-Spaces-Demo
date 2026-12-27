"""The served page must be the served page: same run, same numbers, no path escapes."""

from __future__ import annotations

import json
import pathlib
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from demo.web.server import Handler

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture()
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    yield base
    httpd.shutdown()
    httpd.server_close()


def _get(url: str) -> tuple[int, bytes]:
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def _run(base: str, provider: str = "scripted") -> dict:
    request = urllib.request.Request(f"{base}/api/run?provider={provider}", method="POST")
    with urllib.request.urlopen(request, timeout=30) as response:
        job = json.load(response)["job"]
    for _ in range(200):
        status, body = _get(f"{base}/api/job/{job}")
        state = json.loads(body)
        if state["status"] == "done":
            return state["result"]
        if state["status"] == "error":
            raise AssertionError(state["error"])
        threading.Event().wait(0.05)
    raise AssertionError("job never finished")


def test_health(server):
    status, body = _get(f"{server}/api/health")
    assert status == 200 and json.loads(body) == {"ok": True}


def test_the_page_is_served(server):
    status, body = _get(f"{server}/")
    assert status == 200
    text = body.decode()
    assert "The&nbsp;Desk" in text
    # Relative paths: the same page has to work served and as a file on a static host.
    assert "app.js" in text and "styles.css" in text
    assert "What you are looking at" in text
    assert "How to read a row" in text


def test_a_run_returns_both_arms(server):
    result = _run(server)
    arms = {session["arm"] for session in result["sessions"]}
    assert arms == {"gated", "ungated"}
    gated = next(session for session in result["sessions"] if session["arm"] == "gated")
    assert gated["summary"]["audit_clean"] is True
    assert gated["summary"]["breaches"] == 0


def test_the_endpoint_refuses_an_unknown_provider(server):
    status, body = _get(f"{server}/api/nope")
    assert status == 404
    request = urllib.request.Request(f"{server}/api/run?provider=gpt5", method="POST")
    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(request, timeout=10)
    assert error.value.code == 400


def test_the_static_server_does_not_walk_out_of_its_directory(server):
    status, _ = _get(f"{server}/../demo/ledger.py")
    assert status == 404
    status, _ = _get(f"{server}/%2e%2e/demo/ledger.py")
    assert status == 404


def test_the_single_file_is_current(tmp_path):
    """`docs/index.html` is what a static host serves; it must not lag the code."""
    from demo.web import export

    built = export.build(tmp_path / "index.html").read_text(encoding="utf-8")
    committed = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert built == committed, "run: python -m demo.web.export --out docs/index.html"


def test_the_single_file_needs_no_server(tmp_path):
    from demo.web import export

    built = export.build(tmp_path / "index.html").read_text(encoding="utf-8")
    assert "window.__RUNS__" in built
    assert '"recorded"' in built and '"scripted"' in built
    assert "<style>" in built and "<script>" in built
    assert "src=\"app.js\"" not in built


def test_the_deck_is_current(tmp_path):
    """The deck is the page in presentation order; it must not lag the run either."""
    from demo.web import deck

    built = deck.build(tmp_path / "deck.html").read_text(encoding="utf-8")
    committed = (ROOT / "docs" / "deck.html").read_text(encoding="utf-8")
    assert built == committed, "run: python -m demo.web.deck --out docs/deck.html"


def test_the_deck_carries_the_pins(tmp_path):
    """A slide may say only what the run produced, so the pins must appear in the steps."""
    import re

    from demo import pins
    from demo.web import deck

    html = deck.build(tmp_path / "deck.html").read_text(encoding="utf-8")
    payload = json.loads(re.search(r"window.__DECK__ = (.*?);</script>", html, re.S).group(1))
    steps = payload["steps"]

    rows = [s for s in steps if s["kind"] == "row"]
    refused = sum(1 for s in rows if s["gated"]["refused"])
    assert refused == pins.RECORDED["gated"]["refused"]
    assert len(rows) == pins.RECORDED["gated"]["proposals"]

    ledger = next(s for s in steps if s["kind"] == "ledger")
    by_arm = {r["arm"]: r for r in ledger["rows"]}
    assert by_arm["gated"]["breaches"] == pins.RECORDED["gated"]["breaches"]
    assert by_arm["ungated"]["breaches"] == pins.RECORDED["ungated"]["breaches"]
    assert by_arm["ungated"]["audit"] == "failing"
    assert "1,871.00" in ledger["line"]

    assert "<style>" in html and "window.__DECK__" in html
    assert 'src="app.js"' not in html
