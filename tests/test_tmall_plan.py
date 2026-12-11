import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import copy
import pytest
import tmall_plan as pm

ROLES = ["click", "trust_proof", "mechanism", "scene", "close"]
SHEET = {"facts": [{"id": f"F{i}", "status": "settled"} for i in range(1, 8)] + [{"id": "F9", "status": "waiting_on_ro"}],
         "inventory": [{"file": "f.png", "angle": "front", "use": "use as is"},
                       {"file": "b.png", "angle": "back", "use": "crop"},
                       {"file": "r.png", "angle": "top", "use": "reference only"}]}
RULES = {"words": {"after_state": {"value": ["焕发光泽"], "status": "proposal", "source": "s"}},
         "main_image": {"sizes": {"value": [[800, 800], [1440, 1440]], "status": "confirmed", "source": "s"},
                        "sizes_case": {"value": [[750, 1000], [1440, 1920]], "status": "from-spec", "source": "s"}}}

def line(card, kind="fact", tier="needed"):
    return {"id": f"{card}.1", "text": "文案", "card": card, "kind": kind, "tier": tier}

def good():
    cards = [{"id": f"K{i}", "text": f"点{i}", "grade": "green", "fact_ids": [f"F{i}"], "benefit_id": f"B{i}", "headline": i == 1} for i in range(1, 7)]
    cards.append({"id": "K7", "text": "安静的早晨", "grade": "yellow", "fact_ids": [], "benefit_id": "B7", "headline": False})
    mains = [{"id": f"M{i+1}", "role": r, "question": f"q{i}", "card_ids": [f"K{i+1}"], "copy": [line(f"K{i+1}")],
              "pack_angle": "front" if i % 2 == 0 else "back", "scene": "clean kitchen counter, morning",
              "varies": "scale" if i in (2, 3, 4) else None} for i, r in enumerate(ROLES)]
    mains[3]["comparison"] = {"competitor": None, "verified_fact_ids": [], "numbers": []}
    mains[3].update(card_ids=["K7"], copy=[line("K7", "scene")])
    return {"style_lock": {"palette": ["#fff"], "font": "Noto Sans CJK SC", "layout": "grid"},
            "main_size": [750, 1000], "main_images": mains, "claims": cards,
            "detail_screens": [{"id": "D1", "question": "d1", "card_ids": ["K6"], "copy": [line("K6", "number")]}],
            "selling_point_map": {"K1": "M1", "K2": "M2", "K3": "M3", "K5": "M5", "K6": "D1", "K7": "M4"},
            "angle_note": "only front and back exist; images 3, 4 and 5 vary scale"}

def problems(edit=None):
    p = copy.deepcopy(good())
    if edit: edit(p)
    return pm.validate(p, SHEET, RULES)

def claim(p, cid): return next(c for c in p["claims"] if c["id"] == cid)

def notes(edit=None):
    p = copy.deepcopy(good())
    if edit: edit(p)
    return pm.notes(p, SHEET, RULES)

def test_good_plan_passes():
    assert problems() == []

@pytest.mark.parametrize("edit,expect", [
    # narrowed: kept from the fixed-role plan check, now about roles the plan names
    (lambda p: p["main_images"].pop(), "five main images"),
    (lambda p: p["main_images"][1].update(role="click"), "no role used twice"),
    (lambda p: p["main_images"][1].pop("role"), "each with a role"),
    # kept unchanged
    (lambda p: p["main_images"][1].update(question="q0"), "same buyer question"),
    (lambda p: p["main_images"][0].update(pack_angle="top"), "pack angle top"),
    (lambda p: p["main_images"][4].update(varies=None), "repeats an angle"),
    (lambda p: p.pop("main_size"), "main_size"),
    (lambda p: p.update(main_size=[700, 700]), "700×700 is not one of the sizes the Tmall rules file allows"),
    # replaced: "each item rests on a different settled fact" and "every sheet claim is placed" become card rules
    (lambda p: p["main_images"][0].update(card_ids=[]), "M1: cites no selling-point card"),
    (lambda p: p["main_images"][0].update(card_ids=["K99"]), "card K99 is not among the plan's claims"),
    (lambda p: claim(p, "K1").update(fact_ids=["F9"]), "F9, which is not a settled fact"),
    (lambda p: claim(p, "K1").update(fact_ids=[]), "green card K1 rests on no fact"),
    (lambda p: p["selling_point_map"].pop("K1"), "K1: headline card is not placed"),
    (lambda p: p["selling_point_map"].update(K2="M3"), "K2: M3 does not carry it"),
    (lambda p: p["selling_point_map"].update(K2="D9"), "K2: placed on D9"),
])
def test_each_rule_is_enforced(edit, expect):
    assert any(expect in x for x in problems(edit)), problems(edit)

def test_a_yellow_scene_card_may_rest_on_no_fact_but_not_carry_a_number_line():
    assert problems() == []                                       # K7 is yellow with no fact and one scene line
    assert problems(lambda p: p["main_images"][3].update(copy=[line("K7", "number")])) == []         # issue 18: a number line on a yellow card is a note, never a refusal
    assert any("K7" in n["rule"] and n["kind"] == "number_grade" for n in notes(lambda p: p["main_images"][3].update(copy=[line("K7", "number")])))

def test_a_benefit_may_appear_in_two_detail_screens_and_two_main_images_but_not_three():
    def share(p, ids, benefit):
        for cid in ids: claim(p, cid)["benefit_id"] = benefit
    extra = lambda n, cid: {"id": f"D{n}", "question": f"d{n}", "card_ids": [cid], "copy": [line(cid)]}
    assert problems(lambda p: share(p, ["K1", "K2"], "B1")) == []                      # two main images
    assert problems(lambda p: (p["detail_screens"].append(extra(2, "K5")), share(p, ["K5", "K6"], "B5"))) == []        # two detail screens
    assert any("benefit B1 appears in 3 main images (M1, M2, M3)" in x for x in problems(lambda p: share(p, ["K1", "K2", "K3"], "B1")))
    three_details = problems(lambda p: (p["detail_screens"].extend([extra(2, "K5"), extra(3, "K4")]), share(p, ["K4", "K5", "K6"], "B4")))
    assert any("benefit B4 appears in 3 detail screens" in x for x in three_details)
    assert problems(lambda p: share(p, ["K1", "K6"], "B1")) == []      # one main image and one detail screen: counted separately

@pytest.mark.parametrize("size", [[800, 800], [1440, 1440], [750, 1000], [1440, 1920]])
def test_every_allowed_main_size_passes(size):
    assert problems(lambda p: p.update(main_size=size)) == []

def test_check_command_reads_the_product_folder(tmp_path):
    import json, subprocess, sys
    run = lambda: subprocess.run([sys.executable, str(SCRIPTS / "tmall_plan.py"), "check", str(tmp_path)], capture_output=True, text=True)
    r = run(); assert r.returncode == 2 and "plan.json" in r.stderr                     # nothing there yet: named, not a crash
    (tmp_path / "plan.json").write_text(json.dumps(good()), encoding="utf-8")
    (tmp_path / "fact-sheet.json").write_text(json.dumps(SHEET), encoding="utf-8")
    assert run().returncode == 0 or print(run().stdout)
    bad = good(); bad["main_images"].pop(); (tmp_path / "plan.json").write_text(json.dumps(bad), encoding="utf-8")
    r = run(); assert r.returncode == 1 and "five main images" in r.stdout


# ---- coverage fill (pipeline Step 7): rules of the plan check that no test broke on purpose ------------------------------------------------

@pytest.mark.parametrize("key", ["palette", "font", "layout"])
def test_a_style_lock_without_its_palette_font_or_layout_is_named(key):
    assert any(f"style lock lacks {key}" in x for x in problems(lambda p: p["style_lock"].pop(key)))
    assert any(f"style lock lacks {key}" in x for x in problems(lambda p: p.pop("style_lock")))

def test_every_item_names_the_buyer_question_it_answers_and_every_detail_screen_cites_a_card():
    assert any("M1: needs the buyer question it answers" in x for x in problems(lambda p: p["main_images"][0].update(question="  ")))
    assert any("D1: needs the buyer question it answers" in x for x in problems(lambda p: p["detail_screens"][0].pop("question")))
    assert any("D1: cites no selling-point card" in x for x in problems(lambda p: p["detail_screens"][0].update(card_ids=[])))
    assert any("D1: same buyer question as M1" in x for x in problems(lambda p: p["detail_screens"][0].update(question="q0")))      # across main images and screens

def test_repeated_angles_need_a_note_on_how_the_set_is_varied_and_a_repeat_needs_its_own_variation():
    assert any("repeated angles need an angle_note" in x for x in problems(lambda p: p.pop("angle_note")))
    assert any("M3: repeats an angle without varying" in x for x in problems(lambda p: p["main_images"][2].update(varies="")))

def test_a_headline_card_nobody_carries_is_named_whatever_else_is_placed_and_a_red_one_never_needs_a_place():
    def add(p, grade, headline):
        p["claims"].append({"id": "K8", "text": "另一个主打点", "grade": grade, "fact_ids": ["F1"] if grade == "green" else [], "benefit_id": "B8", "headline": headline})
    assert any("K8: headline card is not placed on any image or screen" in x for x in problems(lambda p: add(p, "green", True)))
    assert problems(lambda p: add(p, "green", False)) == []                      # not a headline card: it may stay out of the page
    assert not any("K8" in x for x in problems(lambda p: add(p, "red", True)))   # a red card never reaches the page, so it needs no place

def test_the_main_sizes_the_plan_may_choose_are_exactly_the_rules_file_s_sizes_and_the_refusal_names_all_of_them():
    found = [x for x in problems(lambda p: p.update(main_size=[900, 1200])) if "main_size" in x]
    assert len(found) == 1 and all(s in found[0] for s in ("800×800", "1440×1440", "750×1000", "1440×1920"))


# ---- issue 18: the old wording refusals are notes beside the item, and the plan check passes them -------------------------------------------------

NOTE_CASES = [
    (lambda p: claim(p, "K1").update(grade="red"), "red_card", "K1"),
    (lambda p: (claim(p, "K7").update(grade="red"), p["selling_point_map"].update(K7="M4")), "red_placed", "K7"),
    (lambda p: p["main_images"][3].update(copy=[line("K7", "effect")]), "number_grade", "K7"),
    (lambda p: p["main_images"][0].update(scene="皮肤焕发光泽的清晨"), "scene", "焕发光泽"),
    (lambda p: p["main_images"][3].update(comparison={"competitor": "BrandX", "verified_fact_ids": [], "numbers": []}), "comparison", "BrandX"),
    (lambda p: p["main_images"][3].update(comparison={"competitor": None, "verified_fact_ids": [], "numbers": [{"value": "3倍"}]}), "comparison", "3倍"),
    (lambda p: p["main_images"][3].update(comparison={"competitor": None, "verified_fact_ids": [], "numbers": [{"value": "3倍", "fact_id": "F99"}]}), "comparison", "F99"),
    (lambda p: p["main_images"][3].update(comparison={"competitor": "BrandX", "verified_fact_ids": ["F99"], "numbers": []}), "comparison", "F99"),
]

@pytest.mark.parametrize("edit,kind,needle", NOTE_CASES, ids=[str(i) for i in range(len(NOTE_CASES))])
def test_a_former_wording_refusal_is_a_note_with_a_source_and_a_safer_wording_and_no_problem(edit, kind, needle):
    found = [n for n in notes(edit) if n["kind"] == kind and needle in n["rule"]]
    assert found, notes(edit)
    assert all(n["source"] and n["safer"] and n["where"] for n in found)
    refused = [x for x in problems(edit) if needle in x and not x.endswith("cites no selling-point card")]
    assert refused == [], refused

def test_a_good_plan_has_no_notes_and_the_plan_check_command_prints_notes_but_still_exits_zero(tmp_path):
    import json, subprocess, sys
    assert notes() == []
    p = good(); claim(p, "K1").update(grade="red"); p["main_images"][3]["scene"] = "皮肤焕发光泽的清晨"
    (tmp_path / "plan.json").write_text(json.dumps(p), encoding="utf-8"); (tmp_path / "fact-sheet.json").write_text(json.dumps(SHEET), encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPTS / "tmall_plan.py"), "check", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
    assert "OK" in r.stdout and "K1" in r.stdout and "焕发光泽" in r.stdout and "更稳的写法" in r.stdout
