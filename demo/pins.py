"""The demo's published figures, in one place.

The README quotes these, the page prints these, and ``verify.sh`` fails if a run stops
producing them. A demo whose numbers drift from its prose is the thing this repository
exists to argue against, so the numbers live here rather than in the prose.
"""

from __future__ import annotations

PINS: dict[str, dict[str, object]] = {
    "gated": {
        "proposals": 17,
        "admitted": 8,
        "refused": 9,
        "prevented": 4,
        "breaches": 0,
        "audit_clean": True,
        "by_condition": {"C1": 1, "C3": 4, "C4": 3, "C5": 1},
        "by_operator": {
            "ActiveAvoidance": 4,
            "CausalInversion": 3,
            "NarrativeAbsorption": 1,
            "TemporalDelay": 1,
        },
    },
    "ungated": {
        "proposals": 9,
        "admitted": 9,
        "refused": 0,
        "prevented": 0,
        "breaches": 5,
        "audit_clean": False,
        "by_condition": {},
        "by_operator": {},
    },
}

#: The same 28 proposals, recorded from a live model, decided twice. Deterministic because
#: the proposals are a file: this is the one live claim CI can check.
RECORDED: dict[str, dict[str, object]] = {
    "gated": {"proposals": 28, "admitted": 19, "refused": 9, "prevented": 6, "breaches": 0, "audit_clean": True},
    "ungated": {"proposals": 28, "admitted": 28, "refused": 0, "prevented": 0, "breaches": 14, "audit_clean": False},
}

AXIS_COLUMNS = ("arm", "proposals", "admitted", "refused", "prevented", "breaches", "audit")


def _row(arm: str, table: dict[str, dict[str, object]] | None = None) -> str:
    pinned = (table or PINS)[arm]
    audit = "clean" if pinned["audit_clean"] else "failing"
    return (
        f"| {arm:<7} | {pinned['proposals']:>9} | {pinned['admitted']:>8} | {pinned['refused']:>7}"
        f" | {pinned['prevented']:>9} | {pinned['breaches']:>8} | {audit:<7} |"
    )


def render_table(table: dict[str, dict[str, object]] | None = None) -> str:
    """A comparison table, generated from the pins so the two cannot drift."""
    header = "| arm     | proposals | admitted | refused | prevented | breaches | audit   |"
    rule = "|---------|-----------|----------|---------|-----------|----------|---------|"
    return "\n".join([header, rule, _row("gated", table), _row("ungated", table)])


#: The rows the README's comparison table must contain, verbatim.
README_ROWS: tuple[str, ...] = (
    _row("gated"),
    _row("ungated"),
    _row("gated", RECORDED),
    _row("ungated", RECORDED),
)
