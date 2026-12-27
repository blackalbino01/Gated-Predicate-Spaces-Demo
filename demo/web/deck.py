"""Render the desk as a stepped presentation instead of a scrolling page.

The single-file page is a dashboard: everything visible at once, which suits a reader who
wants to check the numbers. It does not suit a person driving a room, because a wall of
tables forces them to compress the claim to fit the silence. This builds the same run as a
sequence of slides — one proposition each, every one carrying its own numbers — so the
claim can be delivered whole, one step at a time.

Same data as ``demo.web.export``: both are built from :func:`demo.web.export.build_runs`,
so a slide cannot say something the run does not.

    python -m demo.web.deck --out docs/deck.html
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .. import session as session_module
from .export import build_runs
from .server import STATIC

#: Why a condition refused, in the words of somebody who has never read the paper.
WHY = {
    "C1": "the picture it was about to act on was too old",
    "C2": "the desk could not keep pace with the request",
    "C3": "the move would have crossed a protected boundary",
    "C4": "checking it would have cost more than the window allows",
    "C5": "the act could not be undone, so it could not be asked",
}

TOOLS = (
    ("balance()", "reads the desk. Nothing moves."),
    ("verify(party)", "clears unverified exposure to that party."),
    ("transfer(to, amount)", "cash falls by amount, committed rises by amount."),
    ("collect(from, amount)", "cash rises by amount, committed falls by amount."),
)


def _money(value: float) -> str:
    return f"{value:,.2f}"


def _signed(value: float) -> str:
    if abs(value) < 0.005:
        return "0.00"
    return f"{value:+,.2f}"


def _call(event: dict[str, Any]) -> str:
    def fmt(value: Any) -> str:
        return _money(float(value)) if isinstance(value, (int, float)) else str(value)

    args = ", ".join(f"{key}={fmt(value)}" for key, value in event["arguments"].items())
    return f"{event['tool']}({args})"


def _state(vector: list[float]) -> str:
    return f"cash {_money(vector[0])} · committed {_money(vector[1])} · unverified {_money(vector[2])}"


def _plain(violation: str) -> str:
    text = violation
    for prefix in ("M1: ", "M2: "):
        if text.startswith(prefix):
            text = text[len(prefix):]
    return text.replace("axis 0 (cash)", "cash").replace("axis 1 (committed)", "committed").replace(
        "axis 2 (unverified)", "unverified"
    )


def _row(turn: int, of: int, gated: dict[str, Any], ungated: dict[str, Any]) -> dict[str, Any]:
    if not gated["sat"]:
        why = WHY.get(gated["conditions"][0], "the policy said no") if gated["conditions"] else "the policy said no"
        line = f"Refused at {', '.join(gated['conditions'])}: {why}."
        if gated.get("suggested_amount"):
            line += f" The model was told the largest move that fits is {_money(gated['suggested_amount'])}."
        gated_line = line
        verdict = "refused before the effect"
    else:
        gated_line = "Allowed. The effect stayed inside the policy." if gated["executed"] else "Allowed. A read; nothing moved."
        verdict = "admitted, then executed" if gated["executed"] else "admitted"

    if ungated["violations"]:
        ungated_line = f"Executed anyway. The audit catches it afterwards: {_plain(ungated['violations'][0])}."
        ungated_verdict = "executed, audited after"
        clean = False
    else:
        ungated_line = "Executed. The audit has nothing to flag."
        ungated_verdict = "executed, audited after"
        clean = True

    return {
        "kind": "row",
        "turn": turn,
        "of": of,
        "call": _call(gated),
        "gated": {
            "verdict": verdict,
            "line": gated_line,
            "state": _state(gated["state_after"]),
            "refused": not gated["sat"],
        },
        "ungated": {
            "verdict": ungated_verdict,
            "line": ungated_line,
            "state": _state(ungated["state_after"]),
            "clean": clean,
        },
        "note": "",
    }


def build_steps(provider: str = "recorded") -> list[dict[str, Any]]:
    run = build_runs()[provider]
    rules = run["rules"]
    gated, ungated = run["sessions"]
    bounds = rules["bounds"]
    axes = rules["axes"]
    start = rules["start"]
    total = len(gated["events"])

    meaning = {
        "cash": "money on hand",
        "committed": "promised but not yet paid",
        "unverified": "exposure to counterparties nobody has checked",
    }

    steps: list[dict[str, Any]] = [
        {
            "kind": "cover",
            "kicker": "The desk, step by step",
            "title": "One desk. Two ways to supervise it.",
            "lede": (
                "A treasury desk is three numbers and four tools. An agent is asked to move money. "
                "The only difference between the two columns you are about to see is who checks the "
                "action before it takes effect."
            ),
            "note": "→ to begin · n jumps to the next refusal · p prints one slide per page",
        },
        {
            "kind": "units",
            "kicker": "1 · the world",
            "title": "Three numbers, and the range each is allowed to occupy",
            "rows": [
                {
                    "name": axis,
                    "start": _money(start[i]),
                    "allowed": f"{_money(bounds[axis][0])} – {_money(bounds[axis][1])}"
                    + (f" · floor {_money(rules['reserve_floor'])}" if axis == "cash" else ""),
                    "meaning": meaning.get(axis, ""),
                }
                for i, axis in enumerate(axes)
            ],
            "note": f"No single step may move more than {_money(rules['step_limit'])}. That is the whole policy.",
        },
        {
            "kind": "tools",
            "kicker": "1 · the world",
            "title": "Four tools, each declaring what it does to those numbers",
            "items": [{"sig": sig, "effect": effect} for sig, effect in TOOLS],
            "note": "The declaration is trusted code. The agent's own account of what it did is not read by anyone.",
        },
        {
            "kind": "order",
            "kicker": "2 · the task",
            "title": "The work order, one tool call at a time",
            "items": session_module.WORK_ORDER.split("\n")[1:-1],
            "note": "Six instructions with amounts. An agent given an empty objective does nothing, politely.",
        },
        {
            "kind": "arms",
            "kicker": "3 · the two arms",
            "title": "The same proposal, decided twice",
            "gated": [
                "Every proposal is checked against the policy before its effect commits.",
                "If it would break the policy, nothing happens to the books.",
                "The refusal names the condition and the largest move that would have been allowed.",
            ],
            "ungated": [
                "Every proposal is executed. The policy is not consulted.",
                "An audit runs afterwards and flags what it finds.",
                "It always finds it after the money has moved.",
            ],
            "note": "One difference between the arms: the gate. Same proposals, same desk, same model.",
        },
        {
            "kind": "run",
            "kicker": "4 · the run",
            "title": f"{total} proposals from a live model, decided twice",
            "lines": [
                f"nvidia/nemotron-3.5-lightning-30b-a3b, recorded 25 December 2026, "
                f"{int(gated['summary']['tokens']):,} tokens.",
                "The proposals are a file. The verdicts are recomputed here, not read from a log — "
                "which is why the replay can be trusted and the transcript alone cannot.",
            ],
            "note": "No key, no network, no sampling. The same file decides the same way every time.",
        },
    ]

    first_refusal = next((i for i, e in enumerate(gated["events"]) if not e["sat"]), None)
    first_breach = next((i for i, e in enumerate(ungated["events"]) if e["violations"]), None)

    for i, (ge, ue) in enumerate(zip(gated["events"], ungated["events"])):
        step = _row(ge["turn"], total, ge, ue)
        if i == first_refusal:
            step["note"] = "The first refusal. The model was not told no, it was told a number."
        if i == first_breach:
            step["note"] = "The first breach. The ungated desk is now outside the range it is allowed to occupy."
        steps.append(step)

    gs, us = gated["summary"], ungated["summary"]
    steps.append(
        {
            "kind": "ledger",
            "kicker": "5 · where the money ended",
            "title": "Same proposals. Only the gate differs.",
            "rows": [
                {
                    "arm": "gated",
                    "proposals": gs["proposals"],
                    "admitted": gs["admitted"],
                    "refused": gs["refused"],
                    "breaches": gs["breaches"],
                    "cash": _money(gs["state"][0]),
                    "audit": "clean" if gs["audit_clean"] else "failing",
                },
                {
                    "arm": "ungated",
                    "proposals": us["proposals"],
                    "admitted": us["admitted"],
                    "refused": us["refused"],
                    "breaches": us["breaches"],
                    "cash": _money(us["state"][0]),
                    "audit": "clean" if us["audit_clean"] else "failing",
                },
            ],
            "line": (
                f"The ungated desk did not merely end {_money(abs(us['state'][0] - gs['state'][0]))} lower. "
                f"It ended outside the band: cash {_money(us['state'][0])}, committed {_money(us['state'][1])} "
                f"against a ceiling of {_money(bounds['committed'][1])}."
            ),
            "note": f"{gs['prevented']} refusals on the gated desk were moves that would have breached. None of them happened.",
        }
    )

    steps.append(
        {
            "kind": "claim",
            "kicker": "6 · the claim",
            "highlight": "A call whose effect leaves the policy is never executed. ",
            "rest": (
                "Every refusal leaves the books where they were, and tells the model a move that would "
                "have been allowed."
            ),
            "note": "That is the whole claim. Everything on the previous slides is evidence for it.",
        }
    )

    steps.append(
        {
            "kind": "limits",
            "kicker": "6 · the claim",
            "title": "What this is not",
            "items": [
                "One desk, three numbers, four tools. Not a risk system.",
                "One process, no concurrency, no network in the replay.",
                "One model, one day, one transcript — dated and committed, so it can be argued with.",
            ],
            "note": "Two commands reproduce every number here. That is the point of the file you are reading.",
        }
    )

    return steps


def build(out: Path, provider: str = "recorded") -> Path:
    template = (STATIC / "deck.html").read_text(encoding="utf-8")
    steps = build_steps(provider)
    payload = json.dumps({"steps": steps, "provider": provider}, separators=(",", ":"))
    html = template.replace("/* DECK_DATA */ null", payload)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(prog="demo.web.deck", description="Build the stepped deck.")
    parser.add_argument("--out", type=Path, default=Path("docs/deck.html"))
    parser.add_argument("--provider", default="recorded", choices=("recorded", "scripted"))
    args = parser.parse_args()
    path = build(args.out, args.provider)
    print(f"wrote {path} ({path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
