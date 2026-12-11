"""Red/green check for issue 156, point 5: the quality gate's absolute-promise line names phrases of the
"绝不…" / "不会出错" kind and suggests a softer wording, with no new check section.

Run: python skills/builtin/skill-quality-gate/absolute-promise.test.py   (exit 0 = pass). tests/test_multi_product_post_lessons.py
runs this file, which is how CI collects it.
"""
import sys
from pathlib import Path

RULES = Path(__file__).resolve().parent / "references" / "general-rules.md"
# the sections the file had before issue 156; the build adds none
SECTIONS = ["绝对化用语", "虚假宣传", "医疗/药品违规", "违禁内容", "版权风险"]
FORBIDDEN = ["帖子 06", "帖子 07", "帖子 08", "新媒体"]

failures = []
text = RULES.read_text(encoding="utf-8")
headings = [line[3:].split("（")[0].strip() for line in text.splitlines() if line.startswith("## ")]
if headings != SECTIONS:
    failures.append(f"general-rules.md sections are {headings}, expected exactly {SECTIONS} (no new check section)")
absolute = text.split("## 绝对化用语", 1)[-1].split("\n## ", 1)[0]
for need in ("绝对承诺词：100%、永远、一定、保证、绝对有效", "绝不", "不会出错", "更省心", "issue 156", "品牌自己的"):
    if need not in absolute:
        failures.append(f"the 绝对化用语 section does not say: {need}")
for word in FORBIDDEN:
    if word in text:
        failures.append(f"general-rules.md names {word!r}: new skill text names no brand, post or teammate")

for line in failures:
    print("FAIL", line)
print("PASS" if not failures else f"{len(failures)} failed")
sys.exit(1 if failures else 0)
