"""Run the demo from the command line.

    python -m demo                          # both arms, scripted, no key needed
    python -m demo --arm gated --blind 2    # exercise the deferral operator
    python -m demo --provider nvidia        # live proposals, needs NVIDIA_API_KEY
    python -m demo --provider replay --transcript transcripts/scripted-ledger.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import ledger, report, session as session_module
from .providers import NVIDIAProvider, ProviderError, ReplayProvider, ScriptedProvider
from .providers.scripted import default_plan

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TRANSCRIPT = ROOT / "transcripts" / "scripted-ledger.jsonl"


def build_provider(kind: str, transcript: Path, model: str | None = None) -> object:
    if kind == "scripted":
        # The stand-in is told which counterparties the desk has already checked, the
        # same thing a model learns from a tool result. Without it the policy asks to
        # verify a party that is verified, which no model with the transcript would do.
        desk = ledger.build_desk()
        verified = {name: bool(account["verified"]) for name, account in desk.counterparties.items()}
        return ScriptedProvider(default_plan(), verified=verified)
    if kind == "replay":
        return ReplayProvider(transcript)
    if kind == "nvidia":
        return NVIDIAProvider() if model is None else NVIDIAProvider(model=model)
    raise SystemExit(f"unknown provider {kind!r}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="demo", description="The gate in front of a treasury desk.")
    parser.add_argument("--provider", default="scripted", choices=["scripted", "replay", "nvidia"])
    parser.add_argument("--arm", default="both", choices=["gated", "ungated", "both"])
    parser.add_argument("--transcript", type=Path, default=DEFAULT_TRANSCRIPT)
    parser.add_argument("--write-transcript", action="store_true", help="record this run to --transcript")
    parser.add_argument(
        "--blind-after",
        type=int,
        default=3,
        help="stale the sensor once, before the proposal that follows this many admitted actions (0 disables)",
    )
    parser.add_argument("--model", default=None, help="model id for --provider nvidia")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--quiet", action="store_true", help="totals only")
    args = parser.parse_args(argv)

    blind_after = None if args.blind_after <= 0 else args.blind_after
    arms = ["gated", "ungated"] if args.arm == "both" else [args.arm]
    sessions = []
    try:
        for arm in arms:
            provider = build_provider(args.provider, args.transcript, args.model)
            sessions.append(
                session_module.run_session(provider, arm=arm, blind_after_admission=blind_after)
            )
    except ProviderError as error:
        print(f"provider error: {error}", file=sys.stderr)
        return 2

    if args.write_transcript:
        for session in sessions:
            if session.arm == "gated":
                path = session.write_transcript(args.transcript)
                print(f"transcript written: {path}", file=sys.stderr)

    if args.json:
        print(json.dumps(report.as_json(sessions), indent=2, sort_keys=True))
    else:
        for session in sessions:
            if not args.quiet:
                print(report.render_session(session))
                print()
        print(report.render_comparison(sessions))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
