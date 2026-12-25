"""Print a session the way a person reads it: one line per proposal, then the totals."""

from __future__ import annotations

import json
from typing import Any, Sequence

from . import ledger
from .session import Event, Session

RULE = "-" * 96


def _state(vector: Sequence[float]) -> str:
    return "(" + ", ".join(f"{value:7.1f}" for value in vector) + ")"


def render_event(event: Event) -> str:
    args = ", ".join(f"{key}={value}" for key, value in event.arguments.items())
    head = f"{event.turn:3d}  {event.tool}({args})"
    if event.executed:
        verdict = "SAT    "
    elif event.mode:
        verdict = "UNSAT  "
    else:
        verdict = "—      "
    tail = event.mode or ""
    step = event.suggested_amount if event.suggested_amount is not None else event.suggested
    if step is not None:
        tail += " -> no affordable step" if step <= 0 else f" -> try <= {step:.1f}"
    line = f"{head:<62} {verdict} {tail:<28} {_state(event.state_after)}"
    return line.rstrip()


def render_session(session: Session) -> str:
    summary = session.summary
    assert summary is not None
    out = [
        f"arm: {summary.arm}   provider: {summary.provider}"
        + (f"   model: {summary.model}" if summary.model else ""),
        RULE,
        f"{'turn':>4}  {'proposal':<55} {'verdict':<7} {'operator':<28} {'state (cash, committed, unverified)'}",
        RULE,
    ]
    out.extend(render_event(event) for event in session.events)
    out.append(RULE)
    out.append(
        f"proposals {summary.proposals}   admitted {summary.admitted}   refused {summary.refused}"
        f"   probe cost {summary.epsilon:.2f}   tokens {summary.tokens}"
    )
    if summary.by_condition:
        out.append("refused by condition: " + ", ".join(f"{k}={v}" for k, v in summary.by_condition.items()))
    if summary.by_operator:
        out.append("operators:            " + ", ".join(f"{k}={v}" for k, v in summary.by_operator.items()))
    out.append(f"final state:          {_state(summary.state)}")
    out.append(f"book:                 {json.dumps(summary.book)}")
    if summary.audit_clean:
        out.append("audit:                clean — the desk satisfies its policy")
    else:
        out.append("audit:                FAILING")
        out.extend(f"                      {violation}" for violation in summary.violations_after)
    return "\n".join(out)


def render_comparison(sessions: Sequence[Session]) -> str:
    lines = [RULE, f"{'arm':<10} {'proposals':>9} {'admitted':>9} {'refused':>8} {'cost':>8} {'audit':>10}", RULE]
    for session in sessions:
        summary = session.summary
        assert summary is not None
        verdict = "clean" if summary.audit_clean else "FAILING"
        lines.append(
            f"{summary.arm:<10} {summary.proposals:>9} {summary.admitted:>9} {summary.refused:>8} "
            f"{summary.epsilon:>8.2f} {verdict:>10}"
        )
    lines.append(RULE)
    return "\n".join(lines)


def as_json(sessions: Sequence[Session]) -> dict[str, Any]:
    return {
        "rules": ledger.rules(),
        "sessions": [
            {
                "arm": session.arm,
                "summary": session.summary.as_dict() if session.summary else None,
                "events": [
                    {
                        "turn": event.turn,
                        "tool": event.tool,
                        "arguments": event.arguments,
                        "sat": event.sat,
                        "executed": event.executed,
                        "mode": event.mode,
                        "conditions": list(event.conditions),
                        "violations": list(event.violations),
                        "directive": event.directive,
                        "epsilon": event.epsilon,
                        "suggested": event.suggested,
                        "suggested_amount": event.suggested_amount,
                        "state_before": list(event.state_before),
                        "state_after": list(event.state_after),
                        "tokens": event.tokens,
                        "note": event.note,
                    }
                    for event in session.events
                ],
            }
            for session in sessions
        ]
    }
