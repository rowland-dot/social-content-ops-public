"""Check for issue 305: a card's plan row goes to Codex word for word, and the plan's judgement never does.

Run: python skills/builtin/xhs-reference-visual/draw-card.test.py   (exit 0 = pass). The cases are in
tests/test_photo_scene_draw_card.py, which CI collects; this file sits beside the skill because the edit guard for skill
folders wants a check file here, and it runs those cases.

Failing case it guards against: the plan a person approved was rewritten into a long request on its way to Codex, so the
picture no longer showed what the plan said.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/test_photo_scene_draw_card.py"],
                      cwd=ROOT, capture_output=True, text=True, timeout=240)
print(proc.stdout + proc.stderr)
sys.exit(proc.returncode)
