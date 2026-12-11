"""Check for issue 308: the directions page shows each studied post's own text, details, top comments and every original
picture once, opening large in a viewer on the same page (previous and next, arrow keys, swipe); `plan_page.py pdf --originals`
keeps the original pixels; the picked-direction page says so.

Run: python skills/builtin/xhs-reference-visual/directions-page.test.py   (exit 0 = pass). The cases are in
tests/test_directions_page_post_details.py, which CI collects; this file sits beside the skill because the edit guard for skill
folders wants a check file here, and it runs those cases.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                       "tests/test_directions_page_post_details.py"],
                      cwd=ROOT, capture_output=True, text=True, timeout=400)
print(proc.stdout + proc.stderr)
sys.exit(proc.returncode)
