"""The engine's door to the one output-folder resolver (issue 137).

The resolver lives with the skill scripts (`skills/shared/scripts/private_work.py`) so scripts and engine
ask the same code. This module only makes that file importable from the engine.
"""
from __future__ import annotations

import sys
from pathlib import Path

_SHARED_SCRIPTS = str(Path(__file__).resolve().parents[1] / "skills" / "shared" / "scripts")
if _SHARED_SCRIPTS not in sys.path:
    sys.path.append(_SHARED_SCRIPTS)

from private_work import outputs_dir  # noqa: E402,F401
