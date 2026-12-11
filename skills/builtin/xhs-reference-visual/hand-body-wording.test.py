"""Check for the hand and body rules: the prompt describes the scene only, the prompt check command, and the full-size
check of the drawn picture (issues 146 and 148).

Run: python skills/builtin/xhs-reference-visual/hand-body-wording.test.py   (exit 0 = pass). The cases are in
tests/test_photo_scene_hand_body_wording.py, which CI collects; this file sits beside the skill because the edit guard
for skill folders wants a check file here, and it runs those cases.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                       "tests/test_photo_scene_hand_body_wording.py"],
                      cwd=ROOT, capture_output=True, text=True, timeout=240)
print(proc.stdout + proc.stderr)
sys.exit(proc.returncode)
