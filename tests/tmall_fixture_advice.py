"""Stand-in data for the Tmall advice tests: a made-up product (brand Acme, product demo-powder), a fact sheet and an advice file that
passes `tmall_advice.check`. Tests take a deep copy through `good_advice()` and break one thing at a time. Not a test file."""
from __future__ import annotations

# ---- the stand-in knowledge base (issue 17): the pattern note and the catalog the evidence pointers resolve against ----------------------------
NOTE_ID = "KB-NOTE"
NOTE_PATH = "05-research/pattern-note.md"
BRANDS = {"111": "BrandA", "222": "BrandB"}

def good_note() -> str:
    return "# Pattern note\n" + "".join(f"## Listing {i}\n### 主打卖点 Headline claims\nx\n" for i in BRANDS)

def good_catalog() -> str:
    """One line per file, as the knowledge base's CATALOG.md has it: id | category | product | type | date | status | path | summary | other copies."""
    row = lambda i, kind, path, what: f"{i} | 05 | demo | {kind} | 2026-11-02 | current | {path} | {what} | "
    return "\n".join([row(NOTE_ID, "note", NOTE_PATH, "competitor pattern note"),
                      row("KB-IMG-A1", "image", "05-research/111_main_00.jpg", "listing 111 first main image"),
                      row("KB-IMG-A2", "image", "05-research/111_detail_03.jpg", "listing 111 detail screen"),
                      row("KB-IMG-B1", "image", "05-research/222_main_00.jpg", "listing 222 first main image"),
                      row("KB-REV-A", "reviews", "05-research/111_reviews.json", "listing 111 reviews and buyer questions"),
                      row(WEB, "web", WEB_PATH, "the brand's website capture"),
                      row(LAB, "document", LAB_PATH, "the lab report (a PDF)"),
                      row(WEB_ZH, "web", WEB_ZH_PATH, "the team's Chinese translation of the site")]) + "\n"

# ---- the stand-in sources the copy lines quote (issue 22): an English website capture, a document that is not text (its words are in the
# knowledge base's `_text/` copy), a Chinese translation of the site, and a plain file in the brand's folder -----------------------------------------
WEB, LAB, WEB_ZH, PREFS = "KB-WEB", "KB-LAB", "KB-WEB-ZH", "profile/preferences.md"
WEB_PATH, LAB_PATH, WEB_ZH_PATH = "05-research/acme-site-capture.md", "05-research/lab-report.pdf", "05-research/acme-site-capture-zh.md"
SITE = {"K1": "One scoop a day gives you 10 grams of collagen peptides.", "K3": "Sourced from pasture-fed Australian herds.",
        "K4": "Stir one scoop into your morning coffee or tea.", "K5": "A 300 g tub lasts about thirty days.",
        "K6": "Contains both type I and type III collagen.", "K7": "Each 300 g tub is about thirty daily servings.",
        "K9": "Trusted by thousands of customers every day.", "K10": "Third-party test report T-001 is available on request.",
        "K11": "Ingredients: collagen peptides. Nothing else."}
LAB_TEXT = "Every batch is tested by an independent laboratory, report T-001."
PREFS_TEXT = "Buyers often mix a scoop at their office desks."
SITE_ZH = "配料表只有一行，不含人工甜味剂。"

def site_capture() -> str:
    """The English capture: every sentence on its own line, the last one wrapped in markdown bold as the real captures do."""
    lines = [t if k != "K11" else t.replace("Nothing else.", "**Nothing else.**") for k, t in SITE.items()]
    return "# Acme demo-powder (stand-in capture)\n\n" + "\n\n".join(lines) + "\n"

def write_stand_in_kb(folder):
    """A made-up brand folder with its CATALOG.md, the pattern note and the sources the lines quote, for the tests that run the check on a folder
    (TMALL_BRAND_DIR points at it)."""
    from pathlib import Path
    folder = Path(folder)
    (folder / "05-research").mkdir(parents=True, exist_ok=True)
    (folder / "_text" / "05-research").mkdir(parents=True, exist_ok=True)
    (folder / "profile").mkdir(exist_ok=True)
    (folder / "CATALOG.md").write_text(good_catalog(), encoding="utf-8")
    (folder / NOTE_PATH).write_text(good_note(), encoding="utf-8")
    (folder / WEB_PATH).write_text(site_capture(), encoding="utf-8")
    (folder / WEB_ZH_PATH).write_text(SITE_ZH + "\n", encoding="utf-8")
    (folder / LAB_PATH).write_bytes(b"%PDF-1.4\n\xff\xfe\x00 not text")            # a document whose own bytes are not text: its words are in the _text copy
    (folder / "_text" / f"{LAB_PATH}.md").write_text(LAB_TEXT + "\n", encoding="utf-8")
    (folder / PREFS).write_text("# Preferences\n\n" + PREFS_TEXT + "\n", encoding="utf-8")
    return folder

_KB = None

def good_evidence() -> dict:
    """What `check` resolves evidence against, as the folder command builds it: the stand-in pattern note and catalog, and the stand-in brand folder."""
    global _KB
    import tempfile
    from pathlib import Path
    import tmall_advice
    if _KB is None:
        _KB = tempfile.TemporaryDirectory(prefix="tmall-stand-in-kb-")
        write_stand_in_kb(_KB.name)
    return {**tmall_advice.load_evidence(good_note(), good_catalog()), "brand_dir": Path(_KB.name)}

def brand_quote(ref: str, text: str) -> dict:
    return {"ref": ref, "text": text}

def leader_quote(item_id: str, text: str) -> dict:
    return {"leader": item_id, "text": text}

def pointer(item_id: str, ref: str) -> dict:
    """One evidence pointer: the listing (brand and item id) and a reference the owner can open (a knowledge-base id or a capture file name)."""
    return {"brand": BRANDS[item_id], "item_id": item_id, "ref": ref}

NOT_RECORDED = "not_recorded"
LEADER_REFS = {"111": "KB-IMG-A1", "222": "KB-IMG-B1"}
SLOT_ROWS = 6                              # a leader slot's stand-in box: one row of a six-row image, as wide as the image

def box(n: int, rows: int = SLOT_ROWS) -> list:
    """The n-th row (0-based) of an image cut into `rows` rows, as fractions of the width and height: [x, y, w, h]."""
    return [0.05, round(n / rows, 3), 0.9, round(1 / rows - 0.02, 3)]

def leaders(*spec) -> list:
    """The analysis of the leaders' image at one position (issue 30): (item id, its slots as [(role, text, point), ...] or NOT_RECORDED, the kind of line it is,
    the job the image does). Slots are s1, s2 ... in order, each in its own row. `text` is the slots joined with " / ", as the capture records it. A slot's point
    (issue 31, the kind of thing it says) defaults to what_it_is, and its `sells` (what it sells the buyer, issue 31 gap 7) is derived from its words; every entry carries its screen number in the leader's own sequence (1 until the position sets it)."""
    out = []
    for i, slots, kind, *job in spec:
        if slots == NOT_RECORDED:
            out.append({**pointer(i, LEADER_REFS[i]), "text": NOT_RECORDED, "kind": kind, "screen": 1})
        else:
            slots = [(s + ("what_it_is",))[:3] for s in slots]
            out.append({**pointer(i, LEADER_REFS[i]), "text": " / ".join(t for _, t, _ in slots), "kind": kind, "job": job[0] if job else "click", "screen": 1,
                        "slots": [{"id": f"s{n}", "role": r, "box": box(n - 1), "text": t, "point": pt, "sells": f"让买家一眼知道：{t}"} for n, (r, t, pt) in enumerate(slots, 1)],
                        "goods": [{"text": "一句话讲清卖点", "reason": "买家在缩略图上一眼看懂"}],
                        "bads": [{"text": "字太满", "reason": "缩略图上读不清"}]})
    return out

def absent(item_id: str, reason: str = "这家没有做这一屏") -> dict:
    """The analysis entry for a listing that has no image or screen at this position."""
    return {"brand": BRANDS[item_id], "item_id": item_id, "none_here": reason}

PACK_BOX = [0.25, 0.52, 0.5, 0.28]          # issue 31: the pack's box in a stand-in layout, in the band between the slot rows (top half) and the free bottom third

def layout_box(n: int, rows: int) -> list:
    """The n-th row (0-based) of the top half of the image cut into `rows` rows: where a stand-in layout puts slot n + 1, clear of the pack's box and of every other slot."""
    return [0.05, round(0.5 * n / rows, 3), 0.9, round(0.5 / rows - 0.01, 3)]

def layout(lid: str, *slots, trade_off=None, arrangement=None, uses=None, pack=True) -> dict:
    """One layout (issue 30): slots as (role, budget, takes) where takes is (item id, slot id) or None; ids are <layout id>1, <layout id>2 ... A reserved
    slot is written ("promo", None, None, True). Issue 31: the layout carries the pack's box (`pack`, the stand-in box unless `pack` is False or a box),
    the leader whose arrangement it follows (`arrangement`: (item id, how)) and the strengths it takes from other leaders (`uses`: [(item id, text), ...])."""
    out = []
    for n, (role, budget, takes, *reserved) in enumerate(slots, 1):
        s = {"id": f"{lid}{n}", "role": role, "box": layout_box(n - 1, max(len(slots), 1)), **({"budget": budget} if budget is not None else {})}
        if takes: s["takes"] = {"item_id": takes[0], "slot": takes[1]}
        if reserved and reserved[0]: s["reserved"] = True
        out.append(s)
    return {"id": lid, **({"trade_off": trade_off} if trade_off else {}), "slots": out, **({"pack": list(PACK_BOX) if pack is True else list(pack)} if pack else {}),
            **({"arrangement": {"item_id": arrangement[0], "how": arrangement[1]}} if arrangement else {}),
            **({"uses": [{"item_id": i, "text": t} for i, t in uses]} if uses else {})}

def good_comparison() -> dict:
    cell = lambda item, text, *refs: {"item_id": item, "text": text, "evidence": [pointer(item, r) for r in refs]}
    absent = lambda item: {"item_id": item, "not_recorded": True}
    worked = {"kind": "per_day", "from_fact": "F3", "pack_g": 300, "daily_g": 10, "basis": "¥199.00 ÷ (300 g ÷ 10 g per day)"}
    return {"note_id": NOTE_ID,
            # issue 31: each studied listing's own sequence: the banners and promotions set apart (their numbers in the raw image order) and how many content screens remain
            "listings": [{"brand": b, "item_id": i, "captured": "2026-11-02", "screens": {"main": {"set_apart": [], "content": 5}, "detail": {"set_apart": [1], "content": 10}}}
                         for i, b in BRANDS.items()],
            "coverage": {"listings": 2, "images": 2, "reviews_and_questions": 1},
            "rows": [{"point": "每份剂量", "ours": {"text": "每日一勺约10克", "fact_ids": ["F1"]},
                      "cells": [cell("111", "每份约5克", "KB-IMG-A1"), cell("222", "每份约8克", "222_main_00.jpg")], "verdict": "win", "answered_by": "M1"},
                     {"point": "第三方检测", "ours": {"text": "第三方检测报告编号T-001", "fact_ids": ["F5"]},
                      "cells": [cell("111", "详情页有检测报告图", "111_detail_03.jpg"), absent("222")], "verdict": "level", "answered_by": "M2", "wording": True},
                     {"point": "每天多少钱", "ours": {"text": "每天约6.63元", "fact_ids": ["F3"], "worked": worked},
                      "cells": [cell("111", "详情页写每天约5.8元（2026-11-02 抓取）", "KB-IMG-A2"), absent("222")], "verdict": "lose", "answered_by": "M5"}]}

def good_sheet() -> dict:
    fact = lambda i, kind, text, status="settled": {"id": i, "kind": kind, "text": text, "source": "website", "status": status}
    return {"product": "demo-powder",
            "facts": [fact("F1", "dose", "每日一勺约10克"), fact("F2", "spec", "300克一罐"), fact("F3", "price", "199.00"),
                      fact("F4", "origin", "原料来自澳洲"), fact("F5", "certification", "第三方检测报告编号T-001"),
                      fact("F6", "type", "含I型和III型"), fact("F7", "spec", "配料：胶原蛋白肽"),
                      fact("F9", "shelf_life", "保质期待确认", "waiting_on_ro")],
            "claims": [], "forbidden": [{"text": "治疗", "source": "brand profile"}],
            "shipping": {"route": "bonded warehouse in China", "source": "the owner"},
            "inventory": [{"file": "front.png", "angle": "front", "use": "use as is"},
                          {"file": "back.png", "angle": "back", "use": "crop"},
                          {"file": "top.png", "angle": "top", "use": "reference only"}]}

def _line(part, n, text, card, kind, tier, **extra):
    return {"id": f"{part}.{n}", "text": text, "card": card, "kind": kind, "tier": tier, "sells": "让买家一眼看懂这一点", **extra}

def _card(cid, question, point, grade, facts, benefit, placement, quadrant="common", headline=False):
    return {"id": cid, "question": question, "point": point, "grade": grade, "source": "官网", "fact_ids": facts, "quadrant": quadrant,
            "benefit_id": benefit, "placement": placement, "proof_needed": "官网页面截图", "headline": headline}

def _fix(n, level, stage, location, change_to, sample_copy, **extra):
    # each fix names its own concrete move and its own ready-to-use copy (spec 3d), as the shipped example teaches
    return {"id": f"X{n}", "level": level, "location": location, "current": "现状一句话", "change_to": change_to,
            "sample_copy": sample_copy, "picture_advice": "配图说明一句话", "reason": "买家先要信任再要卖点",
            "chain_stage": stage, "measure": "详情页跳出率", **extra}

def good_advice() -> dict:
    mains = []
    spec = [("M1", "click", "一眼看懂是什么", "K1", "number", "每日一勺 约10克", "front", None),
            ("M2", "trust_proof", "凭什么信", "K2", "number", "第三方检测 报告编号T-001", "back", None),
            ("M3", "mechanism", "为什么选它", "K3", "fact", "原料来自澳洲", "front", "放大包装并裁切"),
            ("M4", "scene", "我什么时候喝", "K4", "scene", "早晨冲一杯", "back", "换成桌面场景"),
            ("M5", "price_offer", "值不值得买", "K5", "price", "每天约6.63元", "front", "缩小包装加赠品位")]
    # issue 30: each position is analysed first (the leaders' image at it: its slots, its job, what works and what does not), then one layout is formed
    # from the analysis (a fixed slot list, each slot taking one leader slot), then our line fills each slot. Our line is at or under the leader slot it takes
    # (M1, M2, M3 and M5 exactly at it, so one more character would be over).
    heard = {"M1": leaders(("111", [("headline", "每份约5克", "amount")], "number", "click"), ("222", [("headline", "一勺搞定全天营养", "amount")], "scene", "click")),
             "M2": leaders(("111", [("headline", "第三方检测 报告编号可查可验证", "proof")], "fact", "trust_proof"), ("222", NOT_RECORDED, "none")),
             "M3": leaders(("111", [("headline", "进口原料", "origin"), ("benefit", "澳洲牧场直供", "origin")], "fact", "mechanism"), ("222", [("headline", "澳洲奶源", "origin")], "fact", "mechanism")),
             "M4": leaders(("111", [("headline", "早晨一杯", "how_to_use")], "scene", "scene"), ("222", [("headline", "办公室也能喝", "how_to_use")], "scene", "scene")),
             "M5": leaders(("111", [("promo", "每天约5.8元起", "price")], "price", "price_offer"), ("222", NOT_RECORDED, "none"))}
    point_of = {"M1": "amount", "M2": "proof", "M3": "origin", "M4": "how_to_use", "M5": "price"}      # issue 31: the kind of thing each of our lines says
    # the slot each of our lines fills: (slot role, the leader slot it takes, the leader line it is measured against)
    slot_of = {"M1": ("headline", ("222", "s1"), "一勺搞定全天营养"), "M2": ("headline", ("111", "s1"), "第三方检测 报告编号可查可验证"),
               "M3": ("benefit", ("111", "s2"), "澳洲牧场直供"), "M4": ("headline", ("222", "s1"), "办公室也能喝"), "M5": ("promo", ("111", "s1"), "每天约5.8元起")}
    for pid, role, doubt, card, kind, text, angle, varies in spec:
        slot_role, takes, said = slot_of[pid]
        ln = _line(pid, 1, text, card, kind, "headline", layout="A", slot="A1", against={"item_id": takes[0], "text": said},
                   point=point_of[pid], **({"source": "官网：每日10克"} if kind == "number" else {}))
        if kind == "price":
            ln["worked"] = {"kind": "per_day", "from_fact": "F3", "pack_g": 300, "daily_g": 10, "basis": "¥199.00 ÷ (300 g ÷ 10 g per day)"}
        mains.append({"id": pid, "role": role, "click_reason": "一个点击理由", "doubt": doubt,
                      "brief": {"task": "任务", "claim": "主张", "structure": "包装居中", "stress": "包装", "weaken": "背景", "leave_out": "道具"},
                      "pack_angle": angle, "varies": varies, "scene": "干净的厨房台面，清晨", "comparison": None,
                      "checks": ["缩略图上标题看得清"], "leaders": heard[pid], "layouts": [layout("A", (slot_role, len("".join(said.split())), takes))], "copy": [ln]})
    mains[1]["copy"][0]["notes"] = [{"rule": "检测报告类的说法要对得上报告编号", "source": "tmall-rules.md supplement_wording", "safer": "写出报告编号T-001"}]
    mains[0]["directions"] = ["卖点方向", "场景方向", "突破方向"]
    mains[4]["comparison"] = {"competitor": None, "verified_fact_ids": [], "numbers": [{"value": "300克", "fact_id": "F2"}]}     # an unnamed comparison; its number is what fact F2 states
    # issue 30: a detail screen is analysed and laid out the same way. D3 has no leader screen (the one `no_leader` route): its slot takes none, and a
    # line in 我们的取舍 (the calls) says why it stays. The others follow listing 111's screen; listing 222 has none at that position.
    screen = lambda pid, mark, src, doubt, card, text, point, **extra: {
        "id": pid, "mark": mark, "from_screen": src, "old_text": None, "reason": None, "module": "模块", "goal": "目标", "headline": text,
        "body_points": ["要点"], "picture": "实拍图", "assets": [{"need": "包装正面", "status": "ready"}], "doubt": doubt, "design_note": "留白",
        "copy": [_line(pid, 1, text, card, "fact", "needed", layout="A", slot="A1", point=point)], **extra}
    followed = lambda pid, kind, said, point, role="headline": dict(
        leaders=leaders(("111", [(role, said, point)], kind, "mechanism")) + [absent("222")], layouts=[layout("A", (role, len("".join(said.split())), ("111", "s1")))])
    details = [screen("D1", "rewritten", "S2", "含什么类型", "K6", "含I型和III型", "contents", old_text="胶原蛋白很好", **followed("D1", "fact", "I型和III型都有，口感好", "contents")),
               screen("D2", "kept", "S1", "一罐吃多久", "K7", "300克一罐，约吃30天", "amount", **followed("D2", "number", "一罐300克，约吃一个月", "amount")),
               screen("D3", "new", None, "办公室能喝吗", "K8", "办公室也能冲", "how_to_use", reason="买家常问上班怎么喝，原页没有这一屏",
                      leaders=[{"no_leader": True, "reason": "九款里没有一款做上班冲饮这一屏"}], layouts=[layout("A", ("headline", 7, None))]),
               screen("D4", "rewritten", "S4", "检测靠谱吗", "K10", "检测报告编号T-001，可查", "proof", old_text="全球最有效", **followed("D4", "number", "检测报告编号T-001，可查可验证", "proof")),
               screen("D5", "kept", "S5", "成分是什么", "K11", "成分表见包装背面", "contents", **followed("D5", "fact", "配料表见包装背面哦", "contents"))]
    for d in details:                       # every detail line whose slot takes a leader slot carries the leader line it is measured against (issue 30)
        ln, took = d["copy"][0], d["layouts"][0]["slots"][0].get("takes")
        if took:
            ln["against"] = {"item_id": took["item_id"], "text": d["leaders"][0]["slots"][0]["text"]}
    # issue 31: where each position sits in the leaders' own sequences (their screen numbers, content screens only), the leader whose arrangement each layout follows,
    # and the recorded strength it takes from a leader other than the one most of its slots take from
    place = {"M1": 1, "M2": 2, "M3": 3, "M4": 4, "M5": 5, "D1": 2, "D2": 3, "D3": 5, "D4": 6, "D5": 8}
    # the positions are laid out differently (their one slot in another cell of a three by three grid), so no three share one template
    corner = {"M2": [0.0, 0.0, 0.45, 0.3], "M3": [0.55, 0.0, 0.4, 0.3], "M4": [0.0, 0.3, 0.4, 0.2], "M5": [0.55, 0.3, 0.4, 0.2], "D2": [0.0, 0.0, 0.45, 0.3], "D4": [0.55, 0.0, 0.4, 0.3], "D5": [0.0, 0.3, 0.4, 0.2]}
    for p in mains + details:
        if p["id"] in corner: p["layouts"][0]["slots"][0]["box"] = corner[p["id"]]
        for e in p["leaders"]:
            if "ref" in e: e["screen"] = place[p["id"]]
        recorded = [e for e in p["leaders"] if e.get("slots")]
        for lay in p["layouts"]:
            if not recorded: continue
            lay["arrangement"] = {"item_id": recorded[0]["item_id"], "how": "照这家图上的版面排：标题在上，包装在中间"}
            main = lay["slots"][0]["takes"]["item_id"]
            other = next((e for e in recorded if e["item_id"] != main), None)
            if len(recorded) >= 2 and other: lay["uses"] = [{"item_id": other["item_id"], "text": other["goods"][0]["text"]}]
    cards = [_card("K1", "what_is_it", "每天一勺，约10克", "green", ["F1"], "B1", "M1", headline=True),
             _card("K2", "is_it_true", "第三方检测，有报告编号", "green", ["F5"], "B2", "M2", headline=True),     # common: leaders show test proof too (spec Stage 2)
             _card("K3", "why_you", "原料来自澳洲", "green", ["F4"], "B3", "M3", headline=True),
             _card("K4", "whats_it_to_me", "早晨冲一杯", "yellow", [], "B4", "M4", quadrant="blank"),
             _card("K5", "what_after", "每天约6.63元", "green", ["F3", "F1", "F2"], "B5", "M5", quadrant="blank"),
             _card("K6", "is_it_true", "含I型和III型", "green", ["F6"], "B6", "D1"),
             _card("K7", "what_is_it", "300克一罐，约吃30天", "green", ["F2", "F1"], "B7", "D2"),
             _card("K8", "whats_it_to_me", "办公室也能冲", "yellow", [], "B8", "D3", quadrant="blank"),
             _card("K9", "is_it_true", "最有效", "red", [], "B9", "unplaced", quadrant="weakness"),
             _card("K10", "is_it_true", "检测报告编号可查", "green", ["F5"], "B2", "D4"),      # the same benefit as K2: stated on M2, proved on D4
             _card("K11", "what_is_it", "配料只有胶原蛋白肽", "green", ["F7"], "B11", "D5")]
    # issue 22: every card and every line carries the source's own words and the rank of its source. A line quotes what its card does, except M1's
    # line, which takes the winning leader's selling form (rank competitor: the leader's words plus the brand's own fact).
    own = {"K2": (LAB, LAB_TEXT), "K8": (PREFS, PREFS_TEXT), **{k: (WEB, t) for k, t in SITE.items()}}
    for c in cards:
        c["source_rank"], c["source_quote"] = "brand", [brand_quote(*own[c["id"]])]
    by_card = {c["id"]: c for c in cards}
    for p in mains + details:
        for ln in p["copy"]:
            ln["source_rank"], ln["source_quote"] = "brand", [dict(q) for q in by_card[ln["card"]]["source_quote"]]
    mains[0]["copy"][0].update(source_rank="competitor", source_quote=[leader_quote("222", "一勺搞定全天营养"), *mains[0]["copy"][0]["source_quote"]])
    # issue 29 addendum: M1's line follows the winning leader's line and records it; every main-image line carries its looked review against the leader line it follows
    # issue 34: the review also records the leader's terms the line was held to (`terms`: each {theirs, ours}, word for word in the leader's words and in ours; ours is theirs
    # or a term a studied listing's own recorded words use)
    held_to = {"M1": ("一勺", "一勺"), "M2": ("第三方检测", "第三方检测"), "M3": ("澳洲", "澳洲"), "M4": ("办公室", "早晨"), "M5": ("每天约", "每天约"),
               "D1": ("I型和III型", "I型和III型"), "D2": ("约吃", "约吃"), "D4": ("检测报告编号", "检测报告编号"), "D5": ("包装背面", "包装背面")}
    for m in mains + details:
        for ln in m["copy"]:
            if "against" in ln:
                ln["review"] = {"at_least_as_strong": True, "theirs_has": [], "terms": [dict(zip(("theirs", "ours"), held_to[m["id"]]))],
                                "reason": "领先者在这一位置写的是泛泛的好处，我们的句子带着已定的事实，给出的点击理由不弱于它"}
    fixes = [_fix(1, "P0", "first_screen", "主图1", "首屏一句话讲清每天一勺", "每天一勺，约10克"),
             _fix(2, "P0", "trust", "详情第4屏", "把检测证明从第4屏提到第2屏", "第三方检测，报告编号T-001", from_screen="S4",
                  reason="领先者把检测证明放在前两屏，买家先要信任再要卖点", evidence=[pointer("111", "111_detail_03.jpg")]),
             _fix(3, "P1", "need", "详情第2屏", "功效描述改成早晨冲一杯的场景", "早晨冲一杯", from_screen="S2"),
             _fix(4, "P1", "selling_point", "主图3", "原料产地放进主图3", "原料来自澳洲"),
             _fix(5, "P1", "close", "主图5", "加上每天多少钱的算法", "每天约6.63元"),
             _fix(6, "P2", "trust", "详情第4屏", "绝对化说法换成检测报告编号", "检测报告编号T-001，可查"),
             _fix(7, "P2", "close", "详情第5屏", "收尾屏补上一罐吃多久", "300克一罐，约吃30天")]
    return {
        "product": "demo-powder",
        "page_read": {"source": "live", "label": "2026-11-02 抓取"},
        "diagnosis": {"sentence": "页面先讲成分，买家看不到凭什么信，所以不下单。", "top_dropoffs": ["首屏没有一句话讲清是什么", "信任证明排在第4屏", "没有每天多少钱的算法"]},
        "attribution": {"main_cause": "页面说服力", "secondary": ["价格"], "unknowns": ["流量质量"]},
        "strategy_card": {"type": "semi-standard", "surface_need": "补充蛋白", "real_need": "让皮肤状态看起来更好", "if_not_buy": "继续用旧习惯",
                          "main_resistance": "不信功效", "opening_strategy": "先给证明再讲卖点"},
        "chain": [{"stage": s, "grade": "good", "confidence": "medium", "core_problem": "一句话问题"}
                  for s in ("first_screen", "need", "selling_point", "trust", "close")],
        "current_screens": [{"id": "S1", "summary": "规格", "verdict": "keep"}, {"id": "S2", "summary": "功效描述", "verdict": "redo"},
                            {"id": "S3", "summary": "品牌故事", "verdict": "delete"}, {"id": "S4", "summary": "检测", "verdict": "redo"},
                            {"id": "S5", "summary": "成分表", "verdict": "move_up"}],
        "data_line": "没有后台数据：诊断只依据页面结构和可见素材。",
        "cards": cards,
        "comparison": good_comparison(),
        "gaps": [{"kind": "learn", "text": "领先者把检测证明放得更靠前", "answered_by": "M2", "left_out_because": None,
                  "claim_count": {"n": 2, "of": 2}, "evidence": [pointer("111", "KB-IMG-A1"), pointer("222", "KB-IMG-B1")]},
                 {"kind": "avoid", "text": "领先者使用绝对化用语", "answered_by": None, "left_out_because": "违反广告法",
                  "evidence": [pointer("222", "222_main_00.jpg")]},
                 {"kind": "counter", "text": "领先者的数字没有来源，我们的检测有报告编号", "answered_by": "D4", "left_out_because": None,
                  "evidence": [pointer("111", "111_detail_03.jpg")]},
                 {"kind": "test", "text": "主图1试场景图和卖点图哪个点击高", "answered_by": "M1", "left_out_because": None,
                  "evidence": [pointer("111", "KB-REV-A")]}],
        "fixes": fixes,
        "build": {"main_size": [750, 1000], "style_lock": {"palette": ["#ffffff", "#1e3a5f"], "font": "Noto Sans CJK SC", "layout": "grid"},
                  "angle_note": "只有正面和背面两个角度，第3、4、5张改变大小或裁切",
                  # issue 21: the brand, product and ingredient names set aside when two main-image lines are compared; each is in the fact sheet and holds no digit
                  "own_names": ["demo-powder", "胶原蛋白肽"]},
        "main_images": mains, "detail_screens": details,
        "deleted_screens": [{"from_screen": "S3", "job": "trust_proof", "reason": "品牌故事不回答任何买家疑问"}],      # issue 35: its job; one listing does it (M2), so no `because` is needed
        "blockers": [{"id": "R1", "kind": "ad_law", "where": "详情第2屏", "wrong": "写了“最有效”", "why": "绝对化用语",
                      "safer": "有第三方检测报告", "law_article": "广告法第九条第三项"},
                     {"id": "R2", "kind": "platform_rule", "where": "详情第4屏", "wrong": "写了“国内现货”", "why": "保税仓文案规则",
                      "safer": "从中国保税仓发货", "rule_entry": "bonded.must_not"},
                     {"id": "R3", "kind": "wrong_fact", "where": "详情第1屏", "wrong": "写成每天20克", "why": "官网是每天10克", "safer": "每日一勺约10克"}],
        "calls": [{"text": "官网的退款承诺放在详情页末尾，主图只写每日用量。"},
                  {"text": "D3 办公室冲饮这一屏读过的商品里没有一款做，保留它是因为买家常问上班怎么喝，原页没有回答。"}],
        "questions": [{"id": "Q1", "text": "主图1要不要放大促价？", "options": ["放", "不放"], "recommended": "不放",
                       "full_text": "大促期间主图1是否写到手价。领先商品有的放价格或优惠，有的放赠品，案例不一致。"}],      # invented: no figure from any real capture
    }

def settle_terms(advice: dict) -> dict:
    """Issue 34: the older tests change a line's words, or the leader line's, and want the rules they are not about to stay quiet. This re-records each review's `terms` as the longest run of
    letters or characters that the line's words and the leader line's words share (the same word on both sides, so it is a term by the first test), leaving a review alone when they share
    none. Tests of the wording rules themselves (tests/test_tmall_advice_wording.py) never call it. Returns the advice file it was given."""
    import difflib
    for part in advice["main_images"] + advice["detail_screens"]:
        for ln in part["copy"]:
            rv, ag = ln.get("review"), ln.get("against")
            if not (isinstance(rv, dict) and isinstance(ag, dict) and isinstance(rv.get("terms"), list)):
                continue
            ours, theirs = "".join(str(ln.get("text") or "").split()), "".join(str(ag.get("text") or "").split())
            m = difflib.SequenceMatcher(None, ours, theirs, autojunk=False).find_longest_match(0, len(ours), 0, len(theirs))
            word = ours[m.a:m.a + m.size]
            if sum(c.isalpha() for c in word) >= 2:
                ln["review"] = {**rv, "terms": [{"theirs": word, "ours": word}]}          # its own review, never the one dict two lines share
    return advice
