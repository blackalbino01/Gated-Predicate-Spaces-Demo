import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("FRAMEWORK", str(ROOT.parent / "gated-predicate-spaces"))

import demo.framework  # noqa: E402,F401  - puts the framework on sys.path
