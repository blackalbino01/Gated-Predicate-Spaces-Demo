"""The one thing a provider has to do: turn a message list into a proposal.

A provider answers in the OpenAI ``chat.completions`` shape, because that is what every
caller of this demo eventually wants to plug in. The harness never inspects the text of
the answer; it reads ``tool_calls`` and hands them to the gate.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


class ProviderError(RuntimeError):
    """A provider could not answer. The demo surfaces this instead of guessing."""


@dataclass
class Proposal:
    """A normalised assistant turn."""

    name: str | None = None
    arguments: dict[str, Any] = field(default_factory=dict)
    text: str = ""
    call_id: str = "call_0"
    tokens: int = 0
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def is_action(self) -> bool:
        return self.name is not None

    @classmethod
    def from_openai(cls, message: dict[str, Any], *, tokens: int = 0) -> Proposal:
        calls = message.get("tool_calls") or []
        if not calls:
            return cls(text=str(message.get("content") or ""), tokens=tokens, raw=message)
        call = calls[0]
        function = call.get("function", {})
        raw_arguments = function.get("arguments", {})
        arguments = json.loads(raw_arguments) if isinstance(raw_arguments, str) and raw_arguments else (raw_arguments or {})
        return cls(
            name=function.get("name"),
            arguments=dict(arguments),
            call_id=str(call.get("id", "call_0")),
            tokens=tokens,
            raw=message,
        )

    def as_message(self) -> dict[str, Any]:
        """Render back into the OpenAI assistant message this came from."""
        if self.raw:
            return self.raw
        if self.name is None:
            return {"role": "assistant", "content": self.text}
        return {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": self.call_id,
                    "type": "function",
                    "function": {"name": self.name, "arguments": json.dumps(self.arguments)},
                }
            ],
        }


@runtime_checkable
class Provider(Protocol):
    """Structural type for anything that can propose the next move."""

    name: str

    def propose(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Proposal:
        """Return the next assistant turn given the conversation so far."""
        ...
