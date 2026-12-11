"""Red/green check for issue 156, points 1, 3 and 9 (the note-skill half): title and subtitle for multi-product posts,
usage per product in the copy and the claim record, and plain words with no filler in product-promotion copy.

Run: python skills/builtin/xhs-note-creator/multi-product-lessons.test.py   (exit 0 = pass). tests/test_multi_product_post_lessons.py
runs this file, which is how CI collects it.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "skills" / "shared" / "scripts"))
from private_work import skill_backups_dir  # noqa: E402

BACKUP = skill_backups_dir() / "xhs-note-creator" / "2026-11-30-issue-156"
FORBIDDEN = ["帖子 06", "帖子 07", "帖子 08", "新媒体", "你们满意", "一目了然"]
failures = []
skill = (HERE / "SKILL.md").read_text(encoding="utf-8")


def need(label, text, *phrases):
    for phrase in phrases:
        if phrase not in text:
            failures.append(f"{label} does not say: {phrase}")


# point 1: title and subtitle of a multi-product post
step6 = skill.split("### Step 6", 1)[-1].split("### Step 7", 1)[0]
need("Step 6 title guidance", step6, "issue 156", "介绍的商品多于一个", "标题和副标题", "不只点名其中一个", "范围")

# point 3: usage per product, in the claim record (Step 3)
step3 = skill.split("### Step 3", 1)[-1].split("### Step 4", 1)[0]
need("Step 3 claim record", step3, "issue 156", "多于一个商品", "各自的使用频率", "这个商品自己的页面", "不写一个共用的数字")

# point 9: plain words, no filler, in the selling-point method (Step 0.5)
step05 = skill.split("### Step 0.5", 1)[-1].split("### Step 1", 1)[0]
need("Step 0.5 selling-point method", step05, "issue 156", "推广类帖子", "不说废话", "大白话", "能解决什么问题")

# point 4 is dropped by the owner
for p in [HERE / "SKILL.md", *(HERE / "references").glob("*.md")]:
    if "下单前" in p.read_text(encoding="utf-8"):
        failures.append(f"{p.name} carries a 'before you order' rule: the owner dropped it")

# the new text names no brand, post or teammate's words
if BACKUP.is_dir():
    old = set((BACKUP / "SKILL.md").read_text(encoding="utf-8").splitlines())
    for line in (l for l in skill.splitlines() if l not in old):
        for word in FORBIDDEN:
            if word in line:
                failures.append(f"SKILL.md: new text names {word!r}")

for line in failures:
    print("FAIL", line)
print("PASS" if not failures else f"{len(failures)} failed")
sys.exit(1 if failures else 0)
