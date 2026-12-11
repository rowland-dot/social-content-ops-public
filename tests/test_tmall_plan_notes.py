"""Issue 33 on the page plan: a plan line carries only the words that go on the image and what places and traces them, and a plan slot only what the image step
reads. The notes about a line stay in the advice file. The rule is an allow-list, so a note field added later stays out by default. Stand-in data only."""
import copy, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import pytest
import tmall_advice as adv, tmall_plan, tmall_rules
from tmall_fixture_advice import good_advice, good_sheet

LINE_NOTES = ("point", "sells", "gets", "against", "review", "notes")
SLOT_NOTES = ("point", "sells", "no_leader_has")
KEPT_ON_A_LINE = ("id", "text", "card", "kind", "tier", "layout", "slot")
KEPT_ON_A_SLOT = ("id", "role", "box", "budget", "reserved", "takes")

def parts(a): return a["main_images"] + a["detail_screens"]

def noted_advice():
    """The shared advice fixture with every note field on every line and every layout slot, plus one made-up field the code has never heard of."""
    a = good_advice()
    for p in parts(a):
        for ln in p["copy"]:
            ln.update(point="amount", sells="让买家一眼看懂", gets=ln["text"][-2:], against={"item_id": "111", "text": "领先者的字"},
                      review={"at_least_as_strong": True, "theirs_has": [], "reason": "理由"}, notes=[{"rule": "r", "source": "s", "safer": "x"}], made_up_note="never heard of")
        for lay in p["layouts"]:
            for slot in lay["slots"]:
                slot.update(point="amount", sells="让买家一眼看懂", no_leader_has="没有领先者讲这一点", made_up_note="never heard of")
    return a

def plan_of(a): return adv.build_plan(a, good_sheet())

def test_no_plan_line_carries_a_note_and_no_plan_slot_carries_a_slot_note():
    plan = plan_of(noted_advice())
    items = plan["main_images"] + plan["detail_screens"]
    assert items and all(it["copy"] for it in items)
    for it in items:
        for ln in it["copy"]:
            assert not set(LINE_NOTES) & set(ln), (it["id"], sorted(ln))
        for slot in it["layout"]["slots"]:
            assert not set(SLOT_NOTES) & set(slot), (it["id"], sorted(slot))

def test_each_line_keeps_the_words_and_what_places_and_traces_them():
    src, plan = noted_advice(), plan_of(noted_advice())
    for s, it in zip(parts(src), plan["main_images"] + plan["detail_screens"]):
        for a, b in zip(s["copy"], it["copy"]):
            assert {k: b[k] for k in KEPT_ON_A_LINE} == {k: a[k] for k in KEPT_ON_A_LINE}

def test_each_slot_keeps_what_the_image_step_reads():
    src, plan = noted_advice(), plan_of(noted_advice())
    for s, it in zip(parts(src), plan["main_images"] + plan["detail_screens"]):
        for a, b in zip(s["layouts"][0]["slots"], it["layout"]["slots"]):
            assert {k: b[k] for k in KEPT_ON_A_SLOT if k in a} == {k: a[k] for k in KEPT_ON_A_SLOT if k in a}
            assert "box" in b and "role" in b and "id" in b

def test_the_layouts_own_notes_stay_in_the_plan():
    src, plan = noted_advice(), plan_of(noted_advice())
    lay_src, lay = src["main_images"][0]["layouts"][0], plan["main_images"][0]["layout"]
    for k in ("arrangement", "uses", "pack"):
        assert lay.get(k) == lay_src.get(k)
    assert any(k in lay for k in ("arrangement", "uses"))

def test_a_note_field_added_later_stays_out_of_the_plan_by_default():
    plan = plan_of(noted_advice())
    for it in plan["main_images"] + plan["detail_screens"]:
        assert all("made_up_note" not in ln for ln in it["copy"])
        assert all("made_up_note" not in slot for slot in it["layout"]["slots"])

def test_building_the_plan_leaves_the_advice_file_as_it_was():
    a = noted_advice(); before = copy.deepcopy(a)
    plan_of(a)
    assert a == before

def test_the_plan_check_passes_on_the_narrowed_plan():
    assert tmall_plan.validate(plan_of(noted_advice()), good_sheet(), tmall_rules.load()) == []

def test_a_headlines_key_phrase_is_part_of_its_words_and_stays():
    a = good_advice(); ln = a["main_images"][0]["copy"][0]; ln["highlight"] = ln["text"][:2]
    assert plan_of(a)["main_images"][0]["copy"][0]["highlight"] == ln["text"][:2]
