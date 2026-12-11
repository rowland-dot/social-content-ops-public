"""Check for the post-references rule (issues 225, 302): each card's plan picks which of a photo-scene post's collected images go into its drawing; the script no longer refuses a drawing that leaves some out.

Run: python skills/builtin/xhs-reference-visual/post-references.test.py   (exit 0 = pass). The cases are in
tests/test_codex_image_post_references.py, which CI collects; this file sits beside the skill because the edit guard
for skill folders wants a check file here, and it runs those cases.

Failing case it guards against: the drawing script forced every collected image into every drawing, so on a post with
many collected images the extra pictures pulled the scene away from what the card's plan asked for.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                       "tests/test_codex_image_post_references.py"],
                      cwd=ROOT, capture_output=True, text=True, timeout=240)
print(proc.stdout + proc.stderr)
sys.exit(proc.returncode)
