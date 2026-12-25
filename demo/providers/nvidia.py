"""Live proposals from an NVIDIA-hosted model.

NVIDIA's catalogue speaks the OpenAI chat-completions shape, so this is a thin
transport: build the request, send it, hand back the message. Nothing about the
gate changes when the proposals come from here rather than from the scripted
stand-in, which is the point — the demo is checking the gate, not the model.
"""

from __future__ import annotations

import json
import os
from dataclasses import field
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from .base import Proposal, ProviderError

DEFAULT_BASE_URL = "https://integrate.api.nvidia.com/v1"
DEFAULT_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"


@dataclass
class NVIDIAProvider:
    # A deployment names the model in the environment so the code needs no edit.
    model: str = field(default_factory=lambda: os.environ.get("NVIDIA_MODEL", DEFAULT_MODEL))
    base_url: str = DEFAULT_BASE_URL
    temperature: float = 0.0
    max_tokens: int = 1024
    timeout: float = 90.0
    retries: int = 2
    api_key: str = ""
    name: str = "nvidia"
    tokens: int = field(default=0)

    def __post_init__(self) -> None:
        if not self.api_key:
            self.api_key = os.environ.get("NVIDIA_API_KEY", "")
        if not self.api_key:
            raise ProviderError("NVIDIA_API_KEY is not set: export it, or run with --provider scripted")
        self.base_url = self.base_url.rstrip("/")

    # ------------------------------------------------------------------ transport
    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        body = json.dumps(payload).encode()
        request = urllib.request.Request(f"{self.base_url}/chat/completions", data=body, method="POST")
        request.add_header("Authorization", f"Bearer {self.api_key}")
        request.add_header("Content-Type", "application/json")
        request.add_header("Accept", "application/json")
        last: str = ""
        for attempt in range(self.retries + 1):
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    return json.load(response)
            except urllib.error.HTTPError as error:
                detail = error.read().decode(errors="replace")[:300]
                last = f"HTTP {error.code} from {self.base_url}: {detail}"
                if error.code < 500 and error.code != 429:
                    break
            except urllib.error.URLError as error:
                last = f"cannot reach {self.base_url}: {error.reason}"
            time.sleep(1.5 * (attempt + 1))
        raise ProviderError(last)

    # ------------------------------------------------------------------- propose
    def propose(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Proposal:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        answer = self._post(payload)
        usage = answer.get("usage") or {}
        tokens = int(usage.get("total_tokens") or 0)
        self.tokens += tokens
        choices = answer.get("choices") or []
        if not choices:
            raise ProviderError(f"empty completion: {json.dumps(answer)[:200]}")
        return Proposal.from_openai(choices[0].get("message") or {}, tokens=tokens)
