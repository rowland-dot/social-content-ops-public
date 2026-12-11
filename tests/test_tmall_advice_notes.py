"""Issue 18: every former ban in the advice check is a note beside the line, the leaders' own words lead, and a brief leaves out only props,
background and staging. Stand-in data only (tests/tmall_fixture_advice.py)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import subprocess
import pytest
import tmall_advice as adv, tmall_flow, tmall_rules
import tmall_common as common
from tmall_fixture_advice import good_advice, good_sheet, good_note, good_catalog, good_evidence, write_stand_in_kb, settle_terms

RULES = tmall_rules.load()
EVIDENCE = good_evidence()

@pytest.fixture(autouse=True)
def stand_in_knowledge_base(tmp_path_factory, monkeypatch):
    monkeypatch.setenv("TMALL_BRAND_DIR", str(write_stand_in_kb(tmp_path_factory.mktemp("kb"))))

def problems(edit=None):
    a, s = good_advice(), good_sheet()
    if edit: edit(a)
    return adv.check(settle_terms(a), s, RULES, EVIDENCE)

def notes_of(edit=None):
    a, s = good_advice(), good_sheet()
    if edit: edit(a)
    return adv.notes(a, s, RULES)

def card(a, cid): return next(c for c in a["cards"] if c["id"] == cid)
def part(a, key, pid): return next(p for p in a[key] if p["id"] == pid)
def line(a, key, pid): return part(a, key, pid)["copy"][0]
def rows(a): return a["comparison"]["rows"]
def d2(a, **kw): line(a, "detail_screens", "D2").update(**kw)
def leaders_of(a, pid="M1"): return part(a, "main_images", pid)["leaders"]

# ---- every former ban is a note beside the line --------------------------------------------------------------------------------------------

NOTE_BREAKS = [
    # (edit, note kind, a word the note's rule names, the line it sits on or None)
    (lambda a: card(a, "K9").update(placement="M2"), "red_placed", "K9", None),
    (lambda a: line(a, "main_images", "M1").update(card="K9"), "red_card", "K9", "M1.1"),
    (lambda a: line(a, "main_images", "M4").update(kind="effect"), "number_grade", "K4", "M4.1"),
    (lambda a: line(a, "main_images", "M5").update(text="每天约6.64元"), "price", "6.64", "M5.1"),
    (lambda a: line(a, "main_images", "M5")["worked"].pop("basis"), "price", "算法", "M5.1"),
    (lambda a: line(a, "main_images", "M5")["worked"].update(from_fact="F9"), "price", "算法", "M5.1"),
    (lambda a: line(a, "main_images", "M2").update(text="特价188元"), "price", "188.00", "M2.1"),
    (lambda a: d2(a, text="两罐套装更划算"), "bundle", "套装", "D2.1"),
    (lambda a: d2(a, text="全网最佳"), "banned", "最佳", "D2.1"),
    (lambda a: d2(a, text="皮肤焕发光泽"), "after_state", "焕发光泽", "D2.1"),
    (lambda a: d2(a, text="国内现货"), "bonded", "国内现货", "D2.1"),
    (lambda a: d2(a, text="待确认的文案"), "internal", "待确认", "D2.1"),
    (lambda a: line(a, "main_images", "M1").update(text="帮助治疗"), "forbidden", "治疗", "M1.1"),
    (lambda a: d2(a, text="AI生成的场景"), "internal", "AI生成", "D2.1"),
    (lambda a: line(a, "main_images", "M1").update(text="比BrandA每份多一倍"), "competitor", "BrandA", "M1.1"),
    (lambda a: d2(a, text="不输branda的300克"), "competitor", "BrandA", "D2.1"),
    (lambda a: part(a, "main_images", "M1").update(scene="皮肤焕发光泽的清晨"), "scene", "焕发光泽", None),
    (lambda a: part(a, "main_images", "M4").update(comparison={"competitor": "BrandX", "verified_fact_ids": [], "numbers": []}), "comparison", "BrandX", None),
    (lambda a: rows(a)[2]["ours"].update(text="每天约6.64元"), "price", "6.64", None),
    (lambda a: rows(a)[2]["ours"]["worked"].pop("basis"), "price", "算法", None),
    # a line that repeats a leader's line word for word: the note offers the reworded alternative
    (lambda a: line(a, "main_images", "M1").update(text="每份约5克"), "copying", "每份约5克", "M1.1"),
]

@pytest.mark.parametrize("edit,kind,needle,on", NOTE_BREAKS, ids=[str(i) for i in range(len(NOTE_BREAKS))])
def test_a_former_ban_gives_a_note_with_its_source_and_a_safer_wording_and_is_not_a_problem(edit, kind, needle, on):
    found = [n for n in notes_of(edit) if n["kind"] == kind and needle in n["rule"] + n.get("word", "")]
    assert found, (kind, needle, notes_of(edit))
    assert all(n["source"] and n["safer"] and n["where"] and n["origin"] == "check" for n in found)
    if on:
        assert any(n["line"] == on for n in found), [n["where"] for n in found]
    refused = [x for x in problems(edit) if needle in x and "does not carry it" not in x]
    assert refused == [], refused

def test_a_red_card_cited_on_a_line_that_stays_unplaced_is_not_a_placement_problem():
    # issue 18: the red card may be written; the old rule made it leave the page and forced its placement to unplaced
    found = problems(lambda a: line(a, "main_images", "M1").update(card="K9"))
    assert not any("K9" in x for x in found), found

def test_a_good_advice_file_has_only_the_note_the_writer_wrote():
    found = notes_of()
    assert [(n["origin"], n["part"], n["line"]) for n in found] == [("written", "M2", "M2.1")]
    assert found[0]["safer"] == "写出报告编号T-001" and found[0]["source"] == "tmall-rules.md supplement_wording"

@pytest.mark.parametrize("field", ["rule", "source", "safer"])
def test_a_note_the_writer_wrote_needs_its_rule_source_and_safer_wording(field):
    found = problems(lambda a: line(a, "main_images", "M2")["notes"][0].pop(field))
    assert any(f"M2 line M2.1: a note lacks its {field}" in x for x in found), found

def test_the_plan_the_advice_becomes_carries_the_leaders_and_leaves_the_notes_in_the_advice_file():
    plan = adv.build_plan(good_advice(), good_sheet())
    assert [m["leaders"] for m in plan["main_images"]] == [m["leaders"] for m in good_advice()["main_images"]]
    assert "notes" not in plan["main_images"][1]["copy"][0]          # issue 33: a note is about the line, never words for the image; the plan line carries none

# ---- the leaders' own words, per main image ------------------------------------------------------------------------------------------------

LEADER_BREAKS = [
    (lambda a: part(a, "main_images", "M1").pop("leaders"), "M1: lacks leaders"),
    (lambda a: leaders_of(a).pop(), "M1: analysis lacks a studied listing (222)"),
    (lambda a: leaders_of(a)[0].pop("ref"), "M1 leader for listing 111: an evidence pointer lacks its brand, item id or reference"),
    (lambda a: leaders_of(a)[0].update(item_id="999"), "evidence names item 999, which is not a listing in the pattern note"),
    (lambda a: leaders_of(a)[0].update(ref="KB-NOPE"), "evidence KB-NOPE is not in the knowledge-base catalog"),
    (lambda a: leaders_of(a)[0].update(kind="mystery"), "M1 leader for listing 111: kind 'mystery' is not one of"),
    (lambda a: leaders_of(a)[0].update(kind="fact"), "M1 leader for listing 111: its text has a digit, so its kind cannot be fact or none"),
    (lambda a: leaders_of(a)[0].update(kind="none"), "M1 leader for listing 111: its text has a digit, so its kind cannot be fact or none"),
    (lambda a: leaders_of(a)[0].pop("text"), "M1 leader for listing 111: lacks its text (the leader's own words, or not_recorded)"),
    (lambda a: leaders_of(a)[0].update(text=" "), "M1 leader for listing 111: lacks its text"),
    (lambda a: part(a, "detail_screens", "D2").update(leaders=[{"brand": "BrandA", "item_id": "111", "text": "x", "kind": "fact"}]),
     "D2 leader for listing 111: an evidence pointer lacks its brand, item id or reference"),
]

@pytest.mark.parametrize("edit,expect", LEADER_BREAKS, ids=[str(i) for i in range(len(LEADER_BREAKS))])
def test_each_structure_rule_of_the_leaders_is_enforced(edit, expect):
    assert any(expect in x for x in problems(edit)), problems(edit)

def test_a_detail_screen_needs_its_analysis_like_a_main_image():
    assert any("D2: lacks leaders" in x for x in problems(lambda a: part(a, "detail_screens", "D2").pop("leaders")))      # issue 26: no longer optional
    assert problems() == []

def number_led_leaders(a, pid):
    leaders_of(a, pid)[:] = [dict(l, text="每份约5克", kind="number") for l in leaders_of(a, pid)]

def test_a_main_image_with_no_number_or_effect_line_is_refused_when_most_recorded_leaders_have_one():
    assert any("M3: no number or effect line, but 2 of 2 recorded leaders have one" in x for x in problems(lambda a: number_led_leaders(a, "M3")))
    def effect(a):
        leaders_of(a, "M4")[:] = [dict(leaders_of(a, "M4")[0], text="三天见效", kind="effect"), dict(leaders_of(a, "M4")[1], text="一周紧致", kind="effect")]
    assert any("M4: no number or effect line, but 2 of 2 recorded leaders have one" in x for x in problems(effect))

def test_half_of_the_leaders_or_none_recorded_is_not_most_and_a_main_image_with_its_own_number_line_is_not_refused():
    assert problems(lambda a: leaders_of(a, "M3")[0].update(text="每份约5克", kind="number")) == []          # one of two: not more than half
    none_recorded = lambda a: leaders_of(a, "M3").__setitem__(slice(None), [dict(l, text="not_recorded", kind="none") for l in leaders_of(a, "M3")])
    assert not any("number or effect" in x for x in problems(none_recorded))                                   # nothing recorded: nothing to compare with
    assert problems(lambda a: number_led_leaders(a, "M1")) == []                                               # M1 has its own number line

def test_a_wording_row_graded_level_with_our_fact_only_line_against_number_led_leaders_is_refused():
    def edit(a, verdict="level"):
        number_led_leaders(a, "M3")
        rows(a)[1].update(answered_by="M3", wording=True, verdict=verdict)
    found = problems(edit)
    assert any("comparison row 2 ('第三方检测'): wording verdict 'level' is stronger than the leaders' lines allow; our strongest line is fact and most leaders have number" in x
               for x in found), found
    assert not any("wording verdict" in x for x in problems(lambda a: edit(a, "lose")))                         # only lose passes

def test_a_wording_row_of_equal_strength_may_be_level_or_lose_but_not_win():
    def edit(a, verdict):
        number_led_leaders(a, "M1")
        rows(a)[0].update(wording=True, verdict=verdict)
    assert any("wording verdict 'win' is stronger" in x for x in problems(lambda a: edit(a, "win")))
    assert not any("wording verdict" in x for x in problems(lambda a: edit(a, "level")))
    assert not any("wording verdict" in x for x in problems(lambda a: edit(a, "lose")))

def test_a_row_without_wording_true_is_still_self_graded_and_a_stronger_line_may_win():
    def edit(a):
        number_led_leaders(a, "M3")
        rows(a)[1].pop("wording"); rows(a)[1].update(answered_by="M3", verdict="level")
    assert not any("wording verdict" in x for x in problems(edit))
    assert not any("wording verdict" in x for x in problems(lambda a: rows(a)[1].update(wording=True, verdict="win")))      # M2: our number against fact leaders

# ---- what a brief may leave out: props, background and staging only -------------------------------------------------------------------------

@pytest.mark.parametrize("leave_out", ["功效词", "价格", "促销字、价格、功效词、效果图", "折扣和优惠", "before/after pictures", "证书图", "文案", "功效宣称"])
def test_a_leave_out_that_names_wording_price_promotion_effect_or_certificates_is_refused(leave_out):
    found = problems(lambda a: part(a, "main_images", "M1")["brief"].update(leave_out=leave_out))
    assert any("M1: leave_out names wording" in x for x in found), found

@pytest.mark.parametrize("leave_out", ["道具", "背景杂物和桌面道具", "多余的布景"])
def test_a_leave_out_of_props_background_and_staging_passes(leave_out):
    assert problems(lambda a: part(a, "main_images", "M1")["brief"].update(leave_out=leave_out)) == []

# ---- the commands: notes are printed, exit codes are unchanged -------------------------------------------------------------------------------

def run(*args):
    return subprocess.run([sys.executable, str(SCRIPTS / "tmall_advice.py"), *map(str, args)], capture_output=True, text=True)

def test_the_check_command_prints_the_notes_and_still_exits_zero_and_the_plan_command_still_writes_the_plan(tmp_path):
    bad = good_advice(); line(bad, "detail_screens", "D2").update(text="全网最佳 约吃一天"); card(bad, "K9").update(placement="M2")
    common.write_json(tmp_path / "conversion-advice.json", bad); common.write_json(tmp_path / "fact-sheet.json", good_sheet())
    assert adv.check_folder(tmp_path) == (0, [])
    r = run("check", tmp_path)
    assert r.returncode == 0 and "OK" in r.stdout and "note D2 line D2.1" in r.stdout and "最佳" in r.stdout and "更稳的写法" in r.stdout and "note M2 line M2.1" in r.stdout
    state = tmall_flow.load_state(tmp_path)
    tmall_flow.approve_text(state, common.sha256(tmp_path / "conversion-advice.json"), "批准文字", "2026-11-05"); tmall_flow.save_state(tmp_path, state)
    r = run("plan", tmp_path)
    assert r.returncode == 0 and (tmp_path / "plan.json").is_file()
    assert adv.notes_folder(tmp_path) and all(n["safer"] for n in adv.notes_folder(tmp_path))
