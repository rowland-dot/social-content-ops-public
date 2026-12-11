"""Stage 3 page-plan validator. The plan is written from the approved advice file (`tmall_advice.py plan`): its five main-image roles come from the
plan, every item names the selling-point cards it carries, and a card's grade decides what it may rest on. What the grade and the wording rules say
about where a card may appear and what a line may say is advice (issue 18): `notes` returns it beside the item and `validate` never refuses for it."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tmall_common as common, tmall_rules

NUMBER_OR_EFFECT = {"number", "effect"}
BENEFIT_LIMIT = 2          # a benefit is stated once and proved once: at most two detail screens, and at most two main images

def _item_problems(it: dict, claims: dict, settled: set) -> list[str]:
    out, cards = [], it.get("card_ids", [])
    if not cards:
        out.append(f"{it['id']}: cites no selling-point card")
    for cid in cards:
        c = claims.get(cid)
        if c is None:
            out.append(f"{it['id']}: card {cid} is not among the plan's claims"); continue
        if c["grade"] == "green":
            if not c.get("fact_ids"): out.append(f"{it['id']}: green card {cid} rests on no fact")
            out += [f"{it['id']}: green card {cid} rests on {f}, which is not a settled fact" for f in c.get("fact_ids", []) if f not in settled]
    return out

def _item_notes(it: dict, claims: dict) -> list[dict]:
    out = []
    for cid in it.get("card_ids", []):
        c = claims.get(cid)
        if c is not None and c["grade"] == "red":
            out.append(tmall_rules.note(it["id"], "red_card", f"带了未证实（红）的卖点卡 {cid}", f"卖点卡 {cid} 的证据等级为未证实",
                                        "先补上这张卡需要的证明再写成确定的说法，或改写成场景句或已证实的说法"))
    for line in it.get("copy", []):
        c = claims.get(line.get("card"))
        if line.get("kind") in NUMBER_OR_EFFECT and not (c and c["grade"] == "green"):
            out.append(tmall_rules.note(it["id"], "number_grade", f"{common.KIND_ZH.get(line['kind'], line['kind'])}类文案引用了证据等级不是“已证实”的卖点卡 {line.get('card')}",
                                        f"卖点卡 {line.get('card')} 的证据等级", "补上这张卡的证明，或把这句改写成场景或事实类的写法"))
    return out

def _benefit_problems(items: list[dict], claims: dict, label: str) -> list[str]:
    where: dict[str, set] = {}
    for it in items:
        for cid in it.get("card_ids", []):
            b = claims.get(cid, {}).get("benefit_id")
            if b: where.setdefault(b, set()).add(it["id"])
    return [f"benefit {b} appears in {len(ids)} {label} ({', '.join(sorted(ids))}); at most {BENEFIT_LIMIT}"
            for b, ids in sorted(where.items()) if len(ids) > BENEFIT_LIMIT]

def _placement_problems(plan: dict, claims: dict, ids: dict) -> list[str]:
    out, placed = [], plan.get("selling_point_map", {})
    for cid, c in claims.items():
        target = placed.get(cid)
        if target is None:
            if c.get("headline") and c["grade"] != "red": out.append(f"{cid}: headline card is not placed on any image or screen")
        elif target not in ids: out.append(f"{cid}: placed on {target}, which is not an image or screen of the plan")
        elif cid not in ids[target].get("card_ids", []): out.append(f"{cid}: {target} does not carry it")
    return out

def _placement_notes(plan: dict, claims: dict) -> list[dict]:
    placed = plan.get("selling_point_map", {})
    return [tmall_rules.note(placed[cid], "red_placed", f"未证实（红）的卖点卡 {cid} 放在了 {placed[cid]}", f"卖点卡 {cid} 的证据等级为未证实",
                             "先补上证明再放上页面，或改写成已证实的说法") for cid, c in claims.items() if c["grade"] == "red" and placed.get(cid) is not None]

def validate(plan: dict, sheet: dict, rules: dict) -> list[str]:
    out = []
    mains, details = plan.get("main_images", []), plan.get("detail_screens", [])
    roles = [m.get("role") for m in mains]
    if len(mains) != 5 or not all(roles) or len(set(roles)) != 5:
        out.append("need five main images, each with a role, and no role used twice")
    allowed = tmall_rules.allowed_main_sizes(rules)
    size = plan.get("main_size")
    if size is None:
        out.append("main_size: the plan must choose the main-image size (stage 3: the competitor cases decide, the Tmall rules file's sizes are the fallback)")
    elif list(size) not in allowed:
        out.append(f"main_size: {size[0]}×{size[1]} is not one of the sizes the Tmall rules file allows ({', '.join(f'{w}×{h}' for w, h in allowed)})")
    items = mains + details
    settled = {f["id"] for f in sheet["facts"] if f["status"] == "settled"}
    claims = {c["id"]: c for c in plan.get("claims", [])}
    seen_q: dict[str, str] = {}
    for it in items:
        q = (it.get("question") or "").strip()
        if not q: out.append(f"{it['id']}: needs the buyer question it answers")
        elif q in seen_q: out.append(f"{it['id']}: same buyer question as {seen_q[q]}")
        else: seen_q[q] = it["id"]
        out += _item_problems(it, claims, settled)
    out += _benefit_problems(mains, claims, "main images") + _benefit_problems(details, claims, "detail screens")
    out += _placement_problems(plan, claims, {it["id"]: it for it in items})
    usable = {i["angle"] for i in sheet["inventory"] if i["use"] != "reference only"}
    seen_a = set()
    for m in mains:
        a = m.get("pack_angle")
        if a and a not in usable: out.append(f"{m['id']}: pack angle {a} is not in the picture inventory")
        if a in seen_a and not m.get("varies"): out.append(f"{m['id']}: repeats an angle without varying scale, crop or scene")
        if a: seen_a.add(a)
    if len(seen_a) < len(mains) and not plan.get("angle_note"):
        out.append("repeated angles need an angle_note saying how the set is varied")
    for k in ("palette", "font", "layout"):
        if not plan.get("style_lock", {}).get(k): out.append(f"style lock lacks {k}")
    return out

def notes(plan: dict, sheet: dict, rules: dict) -> list[dict]:
    """The advice beside each item of the plan (issue 18): a red card carried or placed, a number or effect line on a card that is not green, a
    scene that implies a result, and a comparison that names a competitor without verified facts or prints a number with no settled fact behind it.
    Each note is `{where, kind, rule, source, safer}`; none of them is a reason the plan fails."""
    settled = {f["id"] for f in sheet["facts"] if f["status"] == "settled"}
    claims = {c["id"]: c for c in plan.get("claims", [])}
    out = _placement_notes(plan, claims)
    for it in plan.get("main_images", []) + plan.get("detail_screens", []):
        out += _item_notes(it, claims)
    for m in plan.get("main_images", []):
        for w in tmall_rules.after_state_hits(m.get("scene", ""), rules):
            out.append(tmall_rules.note(m["id"], "scene", f"场景暗示了使用后的结果：{w}", "tmall-rules.md words.after_state", "场景写使用的时刻和环境，不写用后的变化"))
        cmp_ = m.get("comparison")
        if not cmp_:
            continue
        safer = "只写事实表里已定的事实编号，或不点名竞品"
        if cmp_.get("competitor") and not cmp_.get("verified_fact_ids"):
            out.append(tmall_rules.note(m["id"], "comparison", f"对比里点名了竞品 {cmp_['competitor']}，但没有已核实的事实", "广告法第十三条（贬低他人）和事实表", safer))
        out += [tmall_rules.note(m["id"], "comparison", f"竞品事实 {fid} 不是事实表里已定的事实", "事实表", safer) for fid in cmp_.get("verified_fact_ids", []) if fid not in settled]
        for n in cmp_.get("numbers", []):
            if not n.get("fact_id"):
                out.append(tmall_rules.note(m["id"], "comparison", f"数字 {n.get('value')} 后面没有事实编号", "事实表", safer))
            elif n["fact_id"] not in settled:
                out.append(tmall_rules.note(m["id"], "comparison", f"数字 {n.get('value')} 依据的 {n['fact_id']} 不是事实表里已定的事实", "事实表", safer))
    return out

def main(argv=None) -> int:
    """`check <product_dir>`: reads plan.json and fact-sheet.json there and the shipped Tmall rules file."""
    import argparse, json
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check").add_argument("product_dir")
    a = ap.parse_args(argv)
    folder = Path(a.product_dir)
    missing = [n for n in ("plan.json", "fact-sheet.json") if not (folder / n).is_file()]
    if missing:
        print(f"{folder}: missing {', '.join(missing)}", file=sys.stderr); return 2
    read = lambda n: json.loads((folder / n).read_text(encoding="utf-8"))
    plan, sheet, rules = read("plan.json"), read("fact-sheet.json"), tmall_rules.load()
    problems = validate(plan, sheet, rules)
    print("\n".join(problems) or "OK")
    for n in notes(plan, sheet, rules):          # advice: printed, never a reason for exit 1 (issue 18)
        print(f"note {n['where']}: {n['rule']}（来源：{n['source']}）　更稳的写法：{n['safer']}")
    return 1 if problems else 0

if __name__ == "__main__":
    sys.exit(main())
