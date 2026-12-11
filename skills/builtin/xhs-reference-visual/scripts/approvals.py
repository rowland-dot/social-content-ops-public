#!/usr/bin/env python3
"""approvals.py — the photo-scene approval record, one per post (issue 111).

The owner's approvals are kept in `approvals.json` beside the set plan: one entry per approval, never deleted. An entry holds
the card (a plan card, or `set`), the kind, the approved image, the date, the user's words and a fingerprint of each thing
it depended on, the approved image and base image included (issue 196). `check` compares every fingerprint with the files on disk and marks an entry no longer valid when one
differs; a voided entry is never revived (re-approval is a new entry). Fields and the dependency list are written once in
references/photo-scene-approvals.md. Fingerprints are of plan text and files only; nothing reads the words on a pack.

Usage:
    approvals.py record --plan <set-plan.md> --card <card|set> --kind <kind> --file <image> --date <YYYY-MM-DD>
                        --words <text> [--base-file <image>] [--prompt-file <file, relative to the plan's folder>] [--record <approvals.json>]
    approvals.py check  --plan <set-plan.md> [--record <approvals.json>] [--today <YYYY-MM-DD>]
    approvals.py replace --plan <set-plan.md> --entry <old id> --by <new id> [--record <approvals.json>]
A voided entry that a later valid entry stands in for is linked with `replace` (issue 149): it gets `replaced_by: <new id>`,
stays in the record as history, and `check` prints it without counting it.
Exit codes: 0 all entries valid or replaced (or a record written or linked), 1 some entry is not valid and not replaced,
2 bad input (nothing written).
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_page import NO_ICONS, SECTIONS, _die, rows_of, tables  # noqa: E402  (the plan page's table reading, unchanged)

KINDS = ("plan-page", "cover-pick", "lettering-pick", "set-page", "card-change")
TYPED = "typed-styling.json"
SET_TABLES = ("研究的图集", "封面方向", "逐张计划", "颜色和层级", "图标清单")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_tables(plan: Path) -> tuple[str, dict]:
    text = plan.read_text(encoding="utf-8")
    found = tables(text)
    return text, {name: rows_of(name, found) for name in SECTIONS}


def fingerprint(dep: str, plan: Path, text: str, rows: dict) -> str:
    kind, _, name = dep.partition(":")
    if kind == "file":
        path = plan.parent / name
        return sha(path.read_bytes()) if path.is_file() else "missing"
    if kind == "row":
        row = next((r for r in rows["逐张计划"] if r["卡"] == name), None)
        return sha(json.dumps(row, ensure_ascii=False).encode())
    value = rows[name]
    if name == "图标清单" and value is None:
        value = NO_ICONS if NO_ICONS in text else None
    return sha(json.dumps(value, ensure_ascii=False).encode())


def cards_of(rows: dict) -> list[str]:
    if rows["逐张计划"] is None:
        _die("计划里没有「逐张计划」表")
    return [r["卡"] for r in rows["逐张计划"]]


def page_files(plan: Path, rows: dict) -> list[str]:
    """The companion files the plan page shows (issue 123): the icon list, the cover layout plan, each other card's."""
    cards = cards_of(rows)
    names = ["icon-list.md", "layout-plan-card_1-ABC.md", *[f"layout-plan-card_{c}.md" for c in cards[1:]]]
    return [f"file:{n}" for n in names if (plan.parent / n).is_file()]


def dependencies(plan: Path, rows: dict, card: str, entries: list[dict], prompt: Path | None, kind: str = "") -> list[str]:
    deps = [f"table:{n}" for n in SET_TABLES]
    if kind == "plan-page":  # the page shows the whole plan and these files, so any change to them voids it
        deps += [f"file:{plan.name}", *page_files(plan, rows)]
    if card != "set":
        deps = ["table:颜色和层级", "table:图标清单", f"row:{card}"]
        if (plan.parent / f"layout-plan-{card}.md").is_file():
            deps.append(f"file:layout-plan-{card}.md")
        picks = [e for e in entries if e["kind"] == "cover-pick"]
        if picks and card != cards_of(rows)[0]:
            deps.append(f"file:{picks[-1]['file']}")
    if (plan.parent / TYPED).is_file():
        deps.append(f"file:{TYPED}")
    if prompt is not None:
        for line in prompt.read_text(encoding="utf-8").splitlines():
            if line.startswith("image:"):
                deps.append(f"file:{line[6:].strip()}")
    return deps


def load(path: Path) -> dict:
    if not path.is_file():
        _die(f"没有批准记录文件：{path}")
    return json.loads(path.read_text(encoding="utf-8"))


def need_file(plan: Path, rel: str) -> None:
    if not (plan.parent / rel).is_file():
        _die(f"批准的图不在磁盘上：{rel}（找过 {plan.parent}）")


def do_record(a: argparse.Namespace) -> int:
    plan, path = Path(a.plan), Path(a.record or Path(a.plan).parent / "approvals.json")
    text, rows = read_tables(plan)
    if a.card != "set" and a.card not in cards_of(rows):
        _die(f"计划里没有卡 {a.card}")
    if a.card == "set" and a.kind == "set-page":
        _die("整套的 set-page 批准不再记成一条（--card set）：计划里每张卡各记一条 set-page，每条用那张卡交付的图作 --file")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.date):
        _die(f"日期要写成 YYYY-MM-DD：{a.date}")
    for rel in (a.file, a.base_file):
        if rel:
            need_file(plan, rel)
    prompt = plan.parent / a.prompt_file if a.prompt_file else None
    if prompt is not None and not prompt.is_file():
        _die(f"提示词文件不在磁盘上：{prompt}")
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"entries": []}
    deps = dependencies(plan, rows, a.card, data["entries"], prompt, a.kind)
    if a.kind != "plan-page":  # the plan page's own file is the page; its other dependencies already cover what it shows
        deps += [f"file:{rel}" for rel in (a.file, a.base_file) if rel and f"file:{rel}" not in deps]
    for dep in deps:
        if dep.startswith("file:"):
            need_file(plan, dep[5:])
    entry = {"id": len(data["entries"]) + 1, "card": a.card, "kind": a.kind, "file": a.file, "date": a.date,
             "words": a.words, "deps": {d: fingerprint(d, plan, text, rows) for d in deps}, "valid": True, "voided": None}
    if a.base_file:
        entry["base_file"] = a.base_file
    data["entries"].append(entry)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


def do_replace(a: argparse.Namespace) -> int:
    path = Path(a.record or Path(a.plan).parent / "approvals.json")
    data = load(path)
    by_id = {e["id"]: e for e in data["entries"]}
    for n in (a.entry, a.by):
        if n not in by_id:
            _die(f"批准记录里没有条目 {n}")
    old, new = by_id[a.entry], by_id[a.by]
    if old["valid"]:
        _die(f"条目 {a.entry} 还有效，只有已失效的条目才能被取代")
    if old.get("replaced_by"):
        _die(f"条目 {a.entry} 已被取代（被条目 {old['replaced_by']}）")
    if not new["valid"]:
        _die(f"条目 {a.by} 已失效，不能用它取代别的条目")
    if a.by <= a.entry:
        _die(f"条目 {a.by} 不晚于条目 {a.entry}，取代的条目要比被取代的更晚")
    if old["card"] != new["card"]:
        _die(f"条目 {a.entry}（卡 {old['card']}）和条目 {a.by}（卡 {new['card']}）不是同一张卡")
    if old["card"] == "set" and old["kind"] != new["kind"]:
        _die(f"整套的条目种类不同：{old['kind']} 和 {new['kind']}")
    old["replaced_by"] = a.by
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


def do_check(a: argparse.Namespace) -> int:
    plan, path = Path(a.plan), Path(a.record or Path(a.plan).parent / "approvals.json")
    data = load(path)
    text, rows = read_tables(plan)
    cards = cards_of(rows)
    for e in data["entries"]:
        if e["card"] != "set" and e["card"] not in cards:
            _die(f"批准记录里的卡 {e['card']} 不在计划里")
        need_file(plan, e["file"])
        if e.get("replaced_by") not in (None, *(x["id"] for x in data["entries"])):
            _die(f"批准记录里条目 {e['id']} 被条目 {e['replaced_by']} 取代，但记录里没有条目 {e['replaced_by']}")
    bad = 0
    for e in data["entries"]:
        if not e["valid"]:
            bad += 0 if e.get("replaced_by") else 1
            continue
        changed = next((d for d, f in e["deps"].items() if fingerprint(d, plan, text, rows) != f), None)
        if changed:
            e["valid"], e["voided"], bad = False, {"dependency": changed, "found_on": a.today}, bad + 1
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for e in data["entries"]:
        if not e["valid"] and e.get("replaced_by"):
            print(f"已被取代：卡 {e['card']}（{e['kind']}，{e['date']}）被条目 {e['replaced_by']} 取代")
        elif not e["valid"]:
            print(f"不再有效：卡 {e['card']}（{e['kind']}，{e['date']}）改了：{e['voided']['dependency']}（{e['voided']['found_on']}）"
                  f"。重新批准后可以链接：replace --entry {e['id']} --by <新条目>")
    return 1 if bad else 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record")
    r.add_argument("--plan", required=True)
    r.add_argument("--card", required=True)
    r.add_argument("--kind", required=True, choices=KINDS)
    r.add_argument("--file", required=True)
    r.add_argument("--base-file")
    r.add_argument("--date", required=True)
    r.add_argument("--words", required=True)
    r.add_argument("--prompt-file")
    r.add_argument("--record")
    c = sub.add_parser("check")
    c.add_argument("--plan", required=True)
    c.add_argument("--record")
    c.add_argument("--today", default=datetime.date.today().isoformat())
    x = sub.add_parser("replace")
    x.add_argument("--plan", required=True)
    x.add_argument("--entry", required=True, type=int)
    x.add_argument("--by", required=True, type=int)
    x.add_argument("--record")
    a = p.parse_args()
    return {"record": do_record, "check": do_check, "replace": do_replace}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
