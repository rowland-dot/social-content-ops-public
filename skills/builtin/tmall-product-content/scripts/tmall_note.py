"""The competitor pattern note: every captured listing needs its four parts, and the note closes with a gaps section of seven parts."""
from __future__ import annotations
import argparse, re, sys
from pathlib import Path

PARTS = ["主图分工 Main-image jobs", "详情页屏序 Screen order", "主打卖点 Headline claims", "证明方式 Proof style"]   # Chinese first: the team reads the note (新媒体同事 reads Chinese only)

GAPS = "差距 Gaps"
GAPS_PARTS = ["借鉴 Learn", "反击 Counter", "回避 Avoid", "试验 Test", "证明套路 Proof kit", "主图共性 Main-image common factors", "买家声音 Buyer voice"]   # the skill's own headings

def gaps_problems(text: str) -> list[str]:
    m = re.search(rf"\n## {re.escape(GAPS)}\n(.*?)(?=\n## |\Z)", "\n" + text, re.S)
    if not m:
        return [f"missing the '## {GAPS}' section"]
    out = []
    for part in GAPS_PARTS:
        body = re.search(rf"(?m)^### {re.escape(part)}[ \t]*\n(.*?)(?=\n#{{1,3}} |\Z)", m.group(1), re.S)      # a part ends at the next heading, never at a hashtag line
        if not body: out.append(f"gaps: missing '{part}'")
        elif not body.group(1).strip(): out.append(f"gaps: '{part}' is empty")
    return out

def check(text: str, item_ids: list[str]) -> list[str]:
    problems = []
    for iid in item_ids:
        m = re.search(rf"## Listing {iid}\n(.*?)(?=\n## |\Z)", text, re.S)
        if not m:
            problems.append(f"listing {iid}: not in the note"); continue
        problems += [f"listing {iid}: missing '{p}'" for p in PARTS if not re.search(rf"(?m)^### {re.escape(p)}", m.group(1))]
    return problems + gaps_problems(text)

def competitor_strings(text: str) -> list[str]:
    """What our copy must not repeat (the no-copying check): the lines under each listing's 'Headline claims', and under an
    optional 'Names and badges' part for brand names and badge wording. Read from the note at run time, never committed."""
    out = []
    for part in ("主打卖点 Headline claims", "品牌名与徽标 Names and badges"):
        for m in re.finditer(rf"(?m)^### {part}[ \t]*\n(.*?)(?=\n#{{1,3}} |\Z)", text, re.S):
            out += [line.lstrip("-* ").strip() for line in m.group(1).splitlines() if line.strip()]
    return [s for s in dict.fromkeys(out) if len(s) >= 2]

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check"); c.add_argument("note"); c.add_argument("ids", nargs="+")
    a = ap.parse_args(argv)
    problems = check(Path(a.note).read_text(encoding="utf-8"), a.ids)
    print("\n".join(problems) or "OK")
    return 1 if problems else 0

if __name__ == "__main__":
    sys.exit(main())
