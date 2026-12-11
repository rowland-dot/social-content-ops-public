"""Gates between the stages: the text approval, headline A/B/C, pick or ruling, the owner's layout pick per position (issue 30), affected-only re-make, and who may reach the approval page."""
from __future__ import annotations

class FlowError(RuntimeError):
    pass

def new_state() -> dict:
    return {"style_lock_version": 1, "text": {"approved": None}, "headline": {"versions": None, "picked": None, "rulings": []}, "images": {}, "layouts": {}}

def approve_text(state: dict, advice_sha256: str, words: str, today: str) -> None:
    """Records the owner's approval of the text: his words, the date and the fingerprint of the advice file approved. A ruling never touches it;
    the changed fingerprint is what closes the gate."""
    if not words.strip():
        raise FlowError("the approval needs the owner's own words")
    state["text"] = {"approved": {"words": words, "date": today, "sha256": advice_sha256}}

def text_approved(state: dict, advice_sha256: str) -> bool:
    approved = (state.get("text") or {}).get("approved")
    return bool(approved) and approved["sha256"] == advice_sha256

def pick_layout(state: dict, part_id: str, layout_id: str) -> None:
    """Issue 30: the owner's pick among the layouts a position offers, recorded per position (his pick and his approval of that layout's words are one step).
    `plan` reads it; a state written before the key existed gets it here."""
    state.setdefault("layouts", {})[part_id] = layout_id

def register_versions(state: dict, versions: dict, directions=None) -> None:
    """`directions`, when given, is the three directions the approved advice file names for main image 1: the versions must take exactly those."""
    if sorted(versions) != ["A", "B", "C"]:
        raise FlowError("the headline needs versions A, B and C")
    if len({v["listing_id"] for v in versions.values()}) != 3:
        raise FlowError("each version must follow a different leading listing")
    if len({v["direction"] for v in versions.values()}) != 3:
        raise FlowError("each version must differ in direction")
    if not all(v["checks_passed"] for v in versions.values()):
        raise FlowError("all three versions must pass the checks before the owner sees them")
    if directions is not None and {v["direction"] for v in versions.values()} != set(directions):
        raise FlowError("the versions must take the three directions named for main image 1 in the approved advice file, one each")
    state["headline"]["versions"], state["headline"]["picked"] = versions, None

def pick(state: dict, key: str) -> None:
    if not state["headline"]["versions"] or key not in state["headline"]["versions"]:
        raise FlowError("no such headline version to pick")
    state["headline"]["picked"] = key

def rule_on_versions(state: dict, ruling: str) -> None:
    h = state["headline"]
    h["rulings"].append(ruling); h["versions"], h["picked"] = None, None
    state["style_lock_version"] += 1          # a ruling changes the style lock before anything else is made

def may_make(state: dict, image_id: str, advice_sha256: str) -> bool:
    """No image, the headline included, before the text is approved and still as approved; then M1 first, the rest after the owner's pick."""
    return text_approved(state, advice_sha256) and (image_id == "M1" or state["headline"]["picked"] is not None)

def reject(state: dict, ruling: str, affected: list[str]) -> list[str]:
    if state["headline"]["picked"] is None:
        raise FlowError("nothing is approved yet to reject")
    for i in affected:
        state["images"][i] = {"status": "to_remake", "ruling": ruling}
    return sorted(affected)

def changed_outside(before: dict, after: dict, affected: list[str]) -> list[str]:
    return sorted(k for k in before if k not in affected and after.get(k) != before[k])

def may_show_approval(reports: dict, image_ids: list[str]) -> bool:
    return all(i in reports and reports[i]["complete"] and reports[i]["passed"] for i in image_ids)

import shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tmall_common as common

def promote_pick(product_dir, state: dict) -> list[str]:
    """Copy the picked headline version's files (composed as M1 in headline/<key>/, Task 27) up into the product folder, byte for byte,
    so the handover finds M1 beside M2 to M5 and the version's stage 6 report still matches its image (reviewed-plan audit pass 3)."""
    key = state["headline"]["picked"]
    if key is None:
        raise FlowError("no headline version picked yet")
    product_dir = Path(product_dir); src = product_dir / "headline" / key
    if not (src / "M1.png").is_file():
        raise FlowError(f"{src} has no M1.png; compose version {key} there first")
    for old in product_dir.glob("M1.*"):          # an earlier pick's copy goes first, so no layer of another version is left behind
        shutil.rmtree(old) if old.is_dir() else old.unlink()
    for p in src.glob("M1.*"):
        (shutil.copytree if p.is_dir() else shutil.copy2)(p, product_dir / p.name)
    return sorted(p.name for p in src.glob("M1.*"))

def load_state(product_dir) -> dict:
    """The one way to read flow.json; the agent's short scripts call this and save_state, never their own JSON code."""
    f = Path(product_dir) / "flow.json"
    return common.read_json(f) if f.is_file() else new_state()

def save_state(product_dir, state: dict) -> None:
    common.write_json(Path(product_dir) / "flow.json", state)          # atomic: an interrupted save leaves the old file whole

ADVICE_FILE, PREV_FILE, CHANGES_FILE = "conversion-advice.json", "conversion-advice.prev.json", "ruling-changes.json"

RULING_OPEN = "a ruling is in progress (the advice file differs from its kept copy and compare-ruling has not accepted it): run tmall_flow.py compare-ruling first"

def ruling_open(product_dir) -> bool:
    """A ruling begun and not accepted: until compare-ruling accepts it, the page is not reopened and no approval is recorded (spec, Contract — ruling)."""
    folder = Path(product_dir); prev, advice = folder / PREV_FILE, folder / ADVICE_FILE
    return prev.is_file() and advice.is_file() and not (folder / CHANGES_FILE).is_file() and prev.read_bytes() != advice.read_bytes()

def begin_ruling(product_dir) -> Path:
    """Keeps the advice file as it stands, beside it, before Easel applies a ruling to it."""
    folder = Path(product_dir)
    if not (folder / ADVICE_FILE).is_file():
        raise FlowError(f"{folder / ADVICE_FILE} is missing; there is nothing to rule on")
    prev = folder / PREV_FILE                      # a ruling begun and not yet compared: its kept copy is the only record of the text before it
    if ruling_open(folder):
        raise FlowError("a ruling is already in progress (the advice file differs from its kept copy): run tmall_flow.py compare-ruling first")
    shutil.copy2(folder / ADVICE_FILE, prev)
    (folder / CHANGES_FILE).unlink(missing_ok=True)
    return folder / PREV_FILE

def compare_ruling(product_dir, named: list[str]) -> dict:
    """Which parts (M1 to M5, D1 onwards, each fix, each card) differ between the kept copy and the advice file now, and which of them the
    ruling did not name. A ruling that names no part may change any part: nothing is outside, and the changed ids are shown on the reopened page."""
    import tmall_advice
    folder = Path(product_dir)
    before, after = (tmall_advice.parts(common.read_json(folder / n)) for n in (PREV_FILE, ADVICE_FILE))
    keys = set(before) | set(after)
    unknown = sorted(n for n in named if n not in keys)
    if unknown:                                # a mistyped id would name nothing and show the real changes as outside, with no hint the id was wrong
        raise FlowError(f"no part {', '.join(unknown)} in the advice file or its kept copy; name parts by their ids (M1, D1, X1, K1, R1, Q1) or a section name")
    b, a =({k: x.get(k) for k in keys} for x in (before, after))
    changed = sorted(k for k in keys if b[k] != a[k])
    result = {"named": sorted(named), "changed": changed, "outside": changed_outside(b, a, named) if named else []}
    if not result["outside"]:                  # only an accepted ruling is recorded: a refused one keeps its kept copy as the baseline (autoplan eng review)
        common.write_json(folder / CHANGES_FILE, result)
    else:                                      # and an earlier accepted record no longer describes this file, so the ruling stays open
        (folder / CHANGES_FILE).unlink(missing_ok=True)
    return result

def main(argv=None) -> int:
    import argparse, datetime, json
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("status", "approve-text", "begin-ruling", "compare-ruling", "pick-layout"):
        p = sub.add_parser(name); p.add_argument("product_dir")
        if name == "pick-layout": p.add_argument("part", help="the position's id (M1 to M5, D1 onwards)"); p.add_argument("layout", help="the layout the owner picked")
        if name == "approve-text": p.add_argument("--words", required=True, help="the owner's own words approving the text")
        if name == "compare-ruling": p.add_argument("--parts", nargs="*", default=[], help="the part ids the ruling names; none for a ruling on the whole page")
    a = ap.parse_args(argv)
    folder = Path(a.product_dir)
    advice = folder / ADVICE_FILE
    if a.cmd == "pick-layout":
        import tmall_advice
        try:
            advice_file = common.read_json(advice)
            layouts = {p.get("id"): [l.get("id") for l in p.get("layouts") or []] for p in tmall_advice._copy_parts(advice_file)}
        except (OSError, ValueError, AttributeError, TypeError):
            print(f"{advice} is missing or unreadable; there is no layout to pick", file=sys.stderr); return 2
        if a.part not in layouts:
            print(f"no position {a.part} in the advice file, so it has no layout to pick", file=sys.stderr); return 2
        if a.layout not in layouts[a.part]:
            print(f"{a.part} has no layout {a.layout} (its layouts: {', '.join(map(str, layouts[a.part]))})", file=sys.stderr); return 2
        state = load_state(folder); pick_layout(state, a.part, a.layout); save_state(folder, state)
        print(f"{a.part}: layout {a.layout} picked"); return 0
    if a.cmd == "begin-ruling":
        try:
            print(begin_ruling(folder)); return 0
        except FlowError as e:
            print(e, file=sys.stderr); return 2
    if a.cmd == "compare-ruling" and not (folder / PREV_FILE).is_file():
        print("no ruling in progress: run tmall_flow.py begin-ruling before Easel changes the advice file", file=sys.stderr); return 2
    if a.cmd in ("approve-text", "compare-ruling"):
        import tmall_advice
        code, problems = tmall_advice.check_folder(folder)
        if code:
            print("\n".join(problems), file=sys.stderr); return 2 if a.cmd == "approve-text" else code
        if a.cmd == "compare-ruling":
            try:
                result = compare_ruling(folder, a.parts)
            except FlowError as e:
                print(e, file=sys.stderr); return 2
            print(json.dumps(result, ensure_ascii=False)); return 1 if result["outside"] else 0
        if ruling_open(folder):                   # the owner has not seen this text: the page is not reopened until the ruling is accepted
            print(RULING_OPEN, file=sys.stderr); return 2
        state = load_state(folder)
        try:
            approve_text(state, common.sha256(advice), a.words, datetime.date.today().isoformat())
        except FlowError as e:                   # blank words: named and refused, not a traceback
            print(e, file=sys.stderr); return 2
        save_state(folder, state)
        for done in (CHANGES_FILE, PREV_FILE):        # an approval closes any ruling: its banner and kept copy go (autoplan eng review)
            (folder / done).unlink(missing_ok=True)
        print(f"text approved on {state['text']['approved']['date']}"); return 0
    state = load_state(folder)
    save_state(folder, state)
    h, approved = state["headline"], (state.get("text") or {}).get("approved")
    current = advice.is_file() and text_approved(state, common.sha256(advice))
    print(json.dumps({"style_lock_version": state["style_lock_version"], "versions_ready": h["versions"] is not None, "picked": h["picked"],
                      "text_approved": current, "text_approved_on": approved["date"] if current else None}))
    return 0

if __name__ == "__main__":
    sys.exit(main())
