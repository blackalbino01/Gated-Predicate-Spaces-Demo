"""The numbers in the prose are the numbers the code produces."""

from __future__ import annotations

from pathlib import Path

from demo import ledger, pins, session as session_module
from demo.providers import ScriptedProvider
from demo.providers.scripted import default_plan

README = Path(__file__).resolve().parent.parent / "README.md"


def _run(arm: str):
    desk = ledger.build_desk()
    provider = ScriptedProvider(
        default_plan(), verified={name: bool(acc["verified"]) for name, acc in desk.counterparties.items()}
    )
    return session_module.run_session(provider, arm=arm).summary


def test_the_runs_still_produce_the_pinned_figures():
    for arm, expected in pins.PINS.items():
        summary = _run(arm)
        actual = {
            "proposals": summary.proposals,
            "admitted": summary.admitted,
            "refused": summary.refused,
            "prevented": summary.prevented,
            "breaches": summary.breaches,
            "audit_clean": summary.audit_clean,
            "by_condition": summary.by_condition,
            "by_operator": summary.by_operator,
        }
        assert actual == expected, f"{arm} drifted from pins.py"


def test_the_readme_quotes_the_pinned_table():
    text = README.read_text(encoding="utf-8")
    for row in pins.README_ROWS:
        assert row in text, f"README.md is missing the pinned row: {row}"
