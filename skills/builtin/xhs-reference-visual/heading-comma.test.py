"""Check for issue 199: a heading drawn on a card carries no comma; where it pauses it holds one full-width space, set as a gap
of 7% of the card's width.

Run: python skills/builtin/xhs-reference-visual/heading-comma.test.py   (exit 0 = pass). The cases are in
tests/test_xhs_plan_page.py (the plan-page command stops on a comma in a heading row) and, for the setter and the post check, skills/builtin/xhs-note-creator/
typed-text.test.py and title-copy.test.py. This file sits beside the skill because the edit guard for skill folders wants a
check file here.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
proc = subprocess.run([sys.executable, "-X", "utf8", "-m", "pytest", "-q", "-p", "no:cacheprovider",
                       "tests/test_xhs_plan_page.py",
                       "-k", "comma or dash"],
                      cwd=ROOT, capture_output=True, text=True, timeout=240)
print(proc.stdout + proc.stderr)
sys.exit(proc.returncode)
