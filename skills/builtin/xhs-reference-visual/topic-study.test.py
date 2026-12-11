"""Check for the study page's list of pack lines it overrides: the missing `case/` folder line names the start-up step
it falls back to.

Run: python skills/builtin/xhs-reference-visual/topic-study.test.py   (exit 0 = pass). The case is in
tests/test_photo_scene_study_case_pointer.py, which CI collects; this file sits beside the skill because the edit guard
for skill folders wants a check file here, and it runs that case.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                       "tests/test_photo_scene_study_case_pointer.py"],
                      cwd=ROOT, capture_output=True, text=True, timeout=240)
print(proc.stdout + proc.stderr)
sys.exit(proc.returncode)
