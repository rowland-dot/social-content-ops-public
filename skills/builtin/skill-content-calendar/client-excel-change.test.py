"""Check for issue 159: a later change to a post in a month whose client plan Excel exists reaches that Excel.

Run: python skills/builtin/skill-content-calendar/client-excel-change.test.py   (exit 0 = pass).

Phase 6 (adjustments) must say, for any brand and month with a client plan Excel: the change is prepared for
lrb-monthly-excel and put to the owner with the requester's words; once he rules, the month's Excel is rebuilt with every
earlier approved change plus this one (RESULT OK); until then the overview row and the post's own entry carry a marker
naming the topic the Excel still holds, and a note in the file header does not count; if he rules against it, the calendar
goes back to what the Excel holds. Output step 4 points to Phase 6. Rules only.
"""
from pathlib import Path
import sys

text = (Path(__file__).resolve().parent / "SKILL.md").read_text(encoding="utf-8")
start = text.find("## Phase 6")
end = text.find("\n## ", start + 1)
phase6 = text[start:end] if start != -1 else ""
step4 = text[text.find("### 4."):text.find("### 5.")]

failures = []


def need(where: str, body: str, *needles: str) -> None:
    for needle in needles:
        if needle not in body:
            failures.append(f"{where} does not say: {needle}")


need("Phase 6", phase6, "issue 159", "已有客户 Excel")
need("Phase 6 (prepare and put to the owner)", phase6, "`lrb-monthly-excel`", "`date`", "`column`", "完整原文", "双语", "提出人的原话", "裁定")
need("Phase 6 (rebuild)", phase6, "重排", "每一条已批准的改动再加这一条", "RESULT OK")
need("Phase 6 (marker in both places)", phase6, "总览表", "这条帖子自己的条目", "标记", "客户 Excel 里还是哪个选题", "才去掉标记")
need("Phase 6 (header note does not count)", phase6, "文件开头", "不算")
need("Phase 6 (owner rules against)", phase6, "不同意", "改回客户 Excel")
need("output step 4", step4, "Phase 6")

for line in failures:
    print("FAIL", line)
print("ok" if not failures else f"{len(failures)} failed")
sys.exit(1 if failures else 0)
