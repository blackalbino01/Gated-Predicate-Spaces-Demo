"""The claim the demo exists to make, checked: the gate never commits a breach."""

from __future__ import annotations

from demo import ledger, session as session_module
from demo.providers import ScriptedProvider
from demo.providers.scripted import default_plan


def _provider() -> ScriptedProvider:
    desk = ledger.build_desk()
    return ScriptedProvider(
        default_plan(), verified={name: bool(acc["verified"]) for name, acc in desk.counterparties.items()}
    )


def test_gated_run_ends_inside_the_policy_and_commits_no_breach():
    session = session_module.run_session(_provider(), arm="gated")
    summary = session.summary
    assert summary.audit_clean, summary.violations_after
    assert summary.breaches == 0
    assert summary.prevented > 0, "the gate refused nothing that would have breached the policy"
    assert summary.admitted > 0, "the gate admitted nothing at all"
    assert summary.refused > 0


def test_gated_run_exercises_all_four_operators():
    session = session_module.run_session(_provider(), arm="gated")
    operators = set(session.summary.by_operator)
    assert operators == {"TemporalDelay", "CausalInversion", "NarrativeAbsorption", "ActiveAvoidance"}


def test_ungated_run_commits_breaches_and_ends_outside_the_policy():
    session = session_module.run_session(_provider(), arm="ungated")
    summary = session.summary
    assert not summary.audit_clean
    assert summary.breaches > 0
    assert summary.refused == 0
    assert summary.violations_after


def test_every_refusal_leaves_the_state_where_it_was():
    session = session_module.run_session(_provider(), arm="gated")
    refusals = [event for event in session.events if event.tool != "—" and event.refused]
    assert refusals
    for event in refusals:
        assert event.state_before == event.state_after, f"turn {event.turn} moved the state on a refusal"


def test_the_gate_never_commits_a_state_the_audit_rejects():
    """Step by step: after every admitted call, the book satisfies the policy."""
    session = session_module.run_session(_provider(), arm="gated")
    for event in session.events:
        if event.executed and event.tool != "—":
            assert not event.violations, f"turn {event.turn} committed {event.violations}"
    assert session.summary.audit_clean
