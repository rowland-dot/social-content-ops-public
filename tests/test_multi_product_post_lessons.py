"""Issue 156: the lessons from multi-product photo-scene posts. The assertions live in the check files beside each skill;
each one runs here so CI collects it, and a failure prints the check's own lines."""
import subprocess
import sys
from pathlib import Path

import pytest

BUILTIN = Path(__file__).resolve().parents[1] / "skills" / "builtin"
CHECKS = [
    "xhs-note-creator/multi-product-lessons.test.py",
    "xhs-note-creator/keep-words.test.py",
    "skill-quality-gate/absolute-promise.test.py",
]


@pytest.mark.parametrize("check", CHECKS)
def test_check_file_passes(check):
    proc = subprocess.run([sys.executable, str(BUILTIN / check)], capture_output=True, text=True, encoding="utf-8",
                          timeout=240)
    assert proc.returncode == 0, proc.stdout + proc.stderr
