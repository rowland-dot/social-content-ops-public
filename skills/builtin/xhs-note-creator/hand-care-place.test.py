"""Issue 200: a hand-care post (hand cream, hand lotion, hand balm), every brand, never puts the product in a kitchen
or ties it to housework, in any of its words. The pictures' side is in xhs-reference-visual's setting reference.

Run: python skills/builtin/xhs-note-creator/hand-care-place.test.py   (exit 0 = pass).
Reads SKILL.md only. The new rule names no brand, no person and no quote.
"""
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
skill = (here / "SKILL.md").read_text(encoding="utf-8")
MARK = "**护手产品的帖子**（issue 200）"
QUOTE = "厨房里这样用"

failures = []


def check(name, ok):
    if not ok:
        failures.append(name)


check("SKILL.md has the hand-care copy rule", MARK in skill)
rule = MARK + skill.split(MARK, 1)[1].split("\n", 1)[0] if MARK in skill else ""
for need in ("hand cream", "hand lotion", "hand balm", "不分品牌", "标题", "caption", "每张卡的标题和正文",
             "每个分镜的口播和屏幕字", "话题标签", "不把商品放进厨房", "家务", "washing dishes", "cooking",
             "photo-scene-setting.md", "issue 200"):
    check(f"the rule says: {need}", need in rule)
for need in ("可以吃的商品", "洗手液", "沐浴露", "浴盐"):
    check(f"the rule leaves out: {need}", need in rule)
check("the rule carries no quote", QUOTE not in rule)

kb_names = []
for base in (Path.home() / "OneDrive" / "Client KB", Path.home() / "Claude Cowork" / "Client KB"):
    if (base / "brands").is_dir():
        kb_names = [p.name for p in (base / "brands").iterdir() if p.is_dir()]
        break
for brand in kb_names:
    check(f"the rule names no brand: {brand}", brand.lower() not in rule.lower())

check("SKILL.md stays within 200 lines", len(skill.splitlines()) <= 200)

for line in failures:
    print("FAIL", line)
print("PASS" if not failures else f"{len(failures)} failed")
sys.exit(1 if failures else 0)
