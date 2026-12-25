"""Locate the framework package.

The demo is a third repository. It imports the gate rather than reimplementing it, so
it has to be told where the framework lives: ``FRAMEWORK`` in the environment, or the
sibling checkout that the published layout uses.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def ensure() -> Path:
    """Put the framework on ``sys.path`` and return the directory used."""
    candidates = []
    if os.environ.get("FRAMEWORK"):
        candidates.append(Path(os.environ["FRAMEWORK"]))
    here = Path(__file__).resolve().parent.parent
    candidates.append(here.parent / "gated-predicate-spaces")
    for candidate in candidates:
        if (candidate / "gps" / "__init__.py").is_file():
            resolved = str(candidate.resolve())
            if resolved not in sys.path:
                sys.path.insert(0, resolved)
            return candidate.resolve()
    raise RuntimeError(
        "framework not found: set FRAMEWORK=<path to gated-predicate-spaces>, or check the "
        "repositories out side by side"
    )


ensure()
