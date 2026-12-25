"""Where proposals come from: a scripted stand-in, a recording, or a live model."""

from .base import Proposal, Provider, ProviderError
from .nvidia import NVIDIAProvider
from .replay import ReplayProvider
from .scripted import ScriptedProvider

__all__ = ["Proposal", "Provider", "ProviderError", "NVIDIAProvider", "ReplayProvider", "ScriptedProvider"]
