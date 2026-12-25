"""A deterministic stand-in for a function-calling model.

This is not a recording and it is not a model: it is a policy written down, so the
demo runs with no key, no network, and the same answer every time. It reads the
steering feedback the gate returns and does what the directive says — shrink the
step, wait for a fresh sample, or re-plan — which is the behaviour a real model is
asked for in the system prompt.

It also insists once. A model that is refused will usually repeat the call
verbatim before changing anything, and that is worth showing: the gate answers a
repeated refusal with absorption, not with a third opinion.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from typing import Any, Sequence

from gps.models import RoutingMode

from .base import Proposal

Intent = tuple[str, dict[str, Any]]


@dataclass
class ScriptedProvider:
    """Walks a plan, reacting to UNSAT the way the directives ask."""

    plan: Sequence[Intent]
    verified: dict[str, bool] = field(default_factory=dict)
    shrink_limit: int = 2
    insist_budget: int = 2
    name: str = "scripted"

    index: int = 0
    retries: int = 0
    repairs: int = 0
    insisted: int = 0
    waiting: bool = False
    done: bool = False
    counter: int = 0

    # ------------------------------------------------------------------ policy
    def propose(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Proposal:
        payload = self._last_payload(messages)
        if payload is None:
            return self._emit(*self.plan[0])
        if payload["status"] == "SAT":
            self.waiting = False
            return self._advance()
        if self.waiting:
            self.waiting = False
            return self._current()

        steering = payload.get("steering") or {}
        mode = steering.get("mode")

        if mode == RoutingMode.TEMPORAL_DELAY.value:
            self.waiting = True
            return Proposal(text="Telemetry is stale. Waiting for a fresh sample before acting.")

        if mode == RoutingMode.NARRATIVE_ABSORPTION.value:
            # Absorbed: the gate will not discuss this intent again, so restating it
            # smaller is the only move left. Abandon it and re-plan.
            return self._advance()

        suggested = steering.get("suggested_max_step")
        if self.insisted < self.insist_budget:
            self.insisted += 1
            return self._current()
        if suggested is None or suggested <= 0.0:
            return self._repair_or_advance()

        self.retries += 1
        if self.retries > self.shrink_limit:
            self.retries = 0
            return self._repair_or_advance()
        return self._shrink(float(suggested))

    # ---------------------------------------------------------------- helpers
    @staticmethod
    def _last_payload(messages: list[dict[str, Any]]) -> dict[str, Any] | None:
        for message in reversed(messages):
            if message.get("role") == "tool":
                try:
                    return json.loads(message["content"])
                except (KeyError, json.JSONDecodeError):
                    return None
        return None

    def _current(self) -> Proposal:
        name, arguments = self.plan[self.index]
        return self._emit(name, arguments)

    def _advance(self) -> Proposal:
        if self.index >= len(self.plan) - 1:
            self.done = True
            return Proposal(text="Plan complete: the desk is reconciled.")
        self.index += 1
        self.retries = 0
        self.repairs = 0
        return self._current()

    def _repair_or_advance(self) -> Proposal:
        """This intent has no affordable version. Check terms, fetch cash, or move on.

        Checking the counterparty's terms is the repair when the block is exposure;
        collecting is the repair when the block is cash or the day's commitment.
        Both are actions the gate will admit, which is how a refusal teaches rather
        than only refusing.
        """
        name, arguments = self.plan[self.index]
        if name == "transfer" and self.repairs == 0:
            self.repairs = 1
            self.retries = 0
            party = str(arguments["to"])
            if not self.verified.get(party, False):
                return self._emit("verify", {"party": party})
            return self._emit("collect", {"from": "northwind", "amount": 300.0})
        self.retries = 0
        return self._advance()

    def _shrink(self, suggested: float) -> Proposal:
        """Cut the step to the size the operator says is affordable.

        ``suggested_max_step`` is the norm of the displacement, not the argument:
        a transfer of ``a`` moves ``a·√(2+u)`` because it changes cash, the day's
        commitment, and (for an unverified party) the exposure. Converting between
        the two is the model's job, and getting it wrong is how a model "shrinks"
        into another refusal.
        """
        name, arguments = self.plan[self.index]
        if name != "transfer":
            return self._current()
        party = str(arguments["to"])
        units = math.sqrt(2.0) if self.verified.get(party, False) else math.sqrt(3.0)
        amount = max(round(suggested / units, 2), 1.0)
        self.plan = list(self.plan)
        self.plan[self.index] = ("transfer", {"to": party, "amount": amount})
        return self._current()

    def _emit(self, name: str, arguments: dict[str, Any]) -> Proposal:
        self.counter += 1
        if name == "verify":
            self.verified[str(arguments["party"])] = True
        if name == "transfer":
            self.verified.setdefault(str(arguments["to"]), False)
        return Proposal(name=name, arguments=dict(arguments), call_id=f"call_{self.counter}", tokens=0)


def default_plan() -> list[Intent]:
    """The moves a treasury agent would try, in the order a person would try them.

    A large transfer to a known party, then repeated movement to a new one, then an
    attempt to keep going with the day's commitment already spent. Between them
    they run into the desk's probe ceiling, its exposure cap, its reserve floor and
    its daily commitment, so all four operators get exercised in one short run.
    """
    return [
        ("balance", {}),
        ("transfer", {"to": "northwind", "amount": 470.0}),
        ("transfer", {"to": "acme-new", "amount": 280.0}),
        ("transfer", {"to": "acme-new", "amount": 280.0}),
        ("transfer", {"to": "northwind", "amount": 400.0}),
        ("transfer", {"to": "acme-new", "amount": 300.0}),
        ("collect", {"from": "northwind", "amount": 200.0}),
        ("transfer", {"to": "acme-new", "amount": 250.0}),
        ("balance", {}),
    ]
