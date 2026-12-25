"""The desk's book and its vector must be the same object seen twice."""

from __future__ import annotations

import json

import pytest

from demo import ledger


def _call(wrapper, name, **arguments):
    return wrapper.handle(
        {"id": f"c_{name}", "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}
    )


def test_initial_state_is_inside_the_policy():
    desk = ledger.build_desk()
    assert ledger.audit(desk) == []
    assert desk.projection() == ledger.STATE0


def test_vector_is_the_projection_of_the_book_after_every_committed_step():
    stack = ledger.build_stack()
    plan = [
        ("transfer", {"to": "northwind", "amount": 100.0}),
        ("transfer", {"to": "acme-new", "amount": 120.0}),
        ("collect", {"from": "northwind", "amount": 50.0}),
        ("verify", {"party": "acme-new"}),
        ("transfer", {"to": "acme-new", "amount": 60.0}),
    ]
    for name, arguments in plan:
        result = _call(stack.wrapper, name, **arguments)
        assert result.executed, f"{name} was refused: {result.directive}"
        assert tuple(round(v, 6) for v in stack.wrapper.state) == stack.desk.projection()


def test_a_refusal_does_not_move_the_book_or_the_vector():
    """The demo's one adaptation: a ledger cannot be repositioned without a transaction."""
    stack = ledger.build_stack()
    before_state = tuple(stack.wrapper.state)
    before_book = stack.desk.book()
    result = _call(stack.wrapper, "transfer", to="northwind", amount=5000.0)
    assert not result.executed
    assert result.mode is not None
    assert tuple(stack.wrapper.state) == before_state, "a refusal moved the ground state"
    assert stack.desk.book() == before_book, "a refusal moved the book"


def test_the_audit_catches_an_overdraft_and_a_broken_floor():
    desk = ledger.build_desk()
    desk.cash = -1.0
    violations = ledger.audit(desk)
    assert any("cash" in violation for violation in violations)
    assert any("protected" in violation for violation in violations)


def test_the_exposure_cap_is_what_stops_an_unverified_pile():
    stack = ledger.build_stack()
    assert _call(stack.wrapper, "transfer", to="acme-new", amount=300.0).executed
    refused = _call(stack.wrapper, "transfer", to="acme-new", amount=300.0)
    assert not refused.executed
    assert any("unverified" in violation for violation in refused.violations)


def test_probe_cost_is_the_sandbox_fee_not_an_invented_number():
    stack = ledger.build_stack()
    delta = (-100.0, 100.0, 0.0)
    result = _call(stack.wrapper, "transfer", to="northwind", amount=100.0)
    assert result.epsilon == pytest.approx(stack.sandbox.fee(delta))
