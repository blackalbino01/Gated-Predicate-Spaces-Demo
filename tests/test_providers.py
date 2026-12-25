"""Proposals come from three places; only one of them is a model."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from demo import ledger, session as session_module
from demo.providers import NVIDIAProvider, ProviderError, ReplayProvider, ScriptedProvider
from demo.providers.scripted import default_plan

TRANSCRIPT = Path(__file__).resolve().parent.parent / "transcripts" / "scripted-ledger.jsonl"


def _provider() -> ScriptedProvider:
    desk = ledger.build_desk()
    return ScriptedProvider(
        default_plan(), verified={name: bool(acc["verified"]) for name, acc in desk.counterparties.items()}
    )


# --------------------------------------------------------------------- scripted
def test_the_stand_in_is_deterministic():
    first = session_module.run_session(_provider(), arm="gated")
    second = session_module.run_session(_provider(), arm="gated")
    assert [event.__dict__ for event in first.events] == [event.__dict__ for event in second.events]


def test_the_stand_in_speaks_only_to_wait_or_to_stop():
    session = session_module.run_session(_provider(), arm="gated")
    for event in session.events:
        if event.tool == "—":
            text = event.directive.lower()
            assert "stale" in text or "plan complete" in text, event.directive


# ----------------------------------------------------------------------- replay
def test_the_committed_transcript_is_not_stale():
    """A recording that no longer matches the code is worse than no recording."""
    live = session_module.run_session(_provider(), arm="gated")
    replay = session_module.run_session(ReplayProvider(TRANSCRIPT), arm="gated")
    assert [event.__dict__ for event in live.events] == [event.__dict__ for event in replay.events]


def test_replay_recomputes_the_gate_instead_of_replaying_its_verdicts():
    replay = session_module.run_session(ReplayProvider(TRANSCRIPT), arm="gated")
    refused = [event for event in replay.events if event.tool != "—" and event.refused]
    assert refused, "a gated replay with no refusals is not replaying a gated run"
    assert all(event.mode for event in refused), "refusals must carry the operator that produced them"


# ----------------------------------------------------------------------- nvidia
class _Stub(BaseHTTPRequestHandler):
    status = 200
    body: dict = {}

    def log_message(self, *args):  # noqa: D102
        return

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        self.rfile.read(length)
        payload = json.dumps(self.body).encode()
        self.send_response(self.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


@pytest.fixture
def stub_server():
    servers = []

    def start(status: int, body: dict) -> str:
        handler = type("Handler", (_Stub,), {"status": status, "body": body})
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return f"http://127.0.0.1:{server.server_address[1]}/v1"

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def test_the_nvidia_adapter_reads_a_tool_call(stub_server):
    base_url = stub_server(
        200,
        {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_9",
                                "type": "function",
                                "function": {"name": "transfer", "arguments": '{"to": "northwind", "amount": 42.5}'},
                            }
                        ],
                    }
                }
            ],
            "usage": {"total_tokens": 123},
        },
    )
    provider = NVIDIAProvider(base_url=base_url, api_key="test-key", retries=0)
    proposal = provider.propose([{"role": "user", "content": "move it"}], [])
    assert proposal.name == "transfer"
    assert proposal.arguments == {"to": "northwind", "amount": 42.5}
    assert proposal.tokens == 123
    assert provider.tokens == 123


def test_the_nvidia_adapter_reports_an_authorisation_failure_rather_than_guessing(stub_server):
    base_url = stub_server(403, {"status": 403, "title": "Forbidden", "detail": "Authorization failed"})
    provider = NVIDIAProvider(base_url=base_url, api_key="bad-key", retries=0)
    with pytest.raises(ProviderError) as error:
        provider.propose([{"role": "user", "content": "anything"}], [])
    assert "403" in str(error.value)
    assert "Authorization failed" in str(error.value)


def test_the_nvidia_adapter_refuses_to_run_without_a_key(monkeypatch):
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    with pytest.raises(ProviderError) as error:
        NVIDIAProvider()
    assert "NVIDIA_API_KEY" in str(error.value)
