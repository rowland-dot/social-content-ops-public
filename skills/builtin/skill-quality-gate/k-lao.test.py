"""Issue 170: the quality check's Xiaohongshu rules say k老 is the intended spelling of 抗老 in official-account posts.

Run: python skills/builtin/skill-quality-gate/k-lao.test.py   (exit 0 = pass).
"""
import sys
from pathlib import Path

rules = (Path(__file__).resolve().parent / "references" / "platform-xiaohongshu.md").read_text(encoding="utf-8")
failures = [f"rules do not say: {need}" for need in ("issue 170", "k老", "抗老", "错字", "xhs-note-creator") if need not in rules]
for line in failures:
    print("FAIL", line)
print("PASS" if not failures else f"{len(failures)} failed")
sys.exit(1 if failures else 0)
