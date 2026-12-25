"""Replay a recorded run.

A demo that only works with a live model and a key is not checkable, so every live
run writes its assistant turns to a JSONL transcript and this provider plays them
back. The gate is not replayed: its verdicts are recomputed against the same
proposals, so a transcript that was recorded against a broken gate will not
replay green.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .base import Proposal, ProviderError


@dataclass
class ReplayProvider:
    path: Path
    name: str = "replay"
    index: int = 0
    turns: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.path = Path(self.path)
        if not self.path.is_file():
            raise ProviderError(f"transcript not found: {self.path}")
        with self.path.open(encoding="utf-8") as handle:
            self.turns = [json.loads(line) for line in handle if line.strip()]
        if not self.turns:
            raise ProviderError(f"transcript is empty: {self.path}")

    @property
    def done(self) -> bool:
        """True once the recording has no turns left, so the harness can stop."""
        return self.index >= len(self.turns)

    @property
    def source(self) -> str:
        return str(self.turns[0].get("provider", "unknown"))

    def propose(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Proposal:
        if self.index >= len(self.turns):
            raise ProviderError(
                f"transcript exhausted after {len(self.turns)} turns: the run asked for a turn "
                "the recording does not contain"
            )
        turn = self.turns[self.index]
        self.index += 1
        return Proposal.from_openai(turn["response"], tokens=int(turn.get("tokens") or 0))
