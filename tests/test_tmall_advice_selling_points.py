"""Issue 31, gap 7: every line is a selling point, never paperwork. Every leader slot in the analysis records `sells` (what it sells the buyer) and every copy line
records `sells` the same way; a line whose words are a credential, a maker's or supplier's name, a partnership, a process or traceability statement or a count of studies
(the fixed PAPERWORK list) is refused unless it records `supports`, the slot id of another selling line of the layout that it backs up; a headline slot is refused when its
line is paperwork whatever it supports; and a layout in which every line is paperwork is refused. Stand-in data only (tests/tmall_fixture_advice.py); the names in the
example lines are made-up stand-ins. Each test opens with the refusal it pins, so each fails on the code before the change."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_tmall_advice_several_leaders import problems, part, line, leader, slot, only, two_slots   # the stand-in helpers of the gap 1 to 6 tests (they set the import paths)
import tmall_advice as adv

HEADLINE_REFUSAL = "a headline slot carries a paperwork line"
UNSUPPORTED = "its words are paperwork"

# ---- every leader slot and every copy line records what it sells ------------------------------------------------------------------------------------

def test_a_leader_slot_with_no_sells_or_a_blank_one_fails_naming_the_slot():
    found = problems(lambda a: leader(a, "M1", "222")["slots"][0].pop("sells"))
    assert only(found, "M1 leader for listing 222: slot s1 lacks its sells (what that slot sells the buyer, in a few words)"), found
    assert only(problems(lambda a: leader(a, "M1", "222")["slots"][0].update(sells="  ")), "M1 leader for listing 222: slot s1 lacks its sells")
    assert only(problems(lambda a: leader(a, "D2", "111")["slots"][0].pop("sells")), "D2 leader for listing 111: slot s1 lacks its sells"), "detail screens too"
    assert problems() == []

def test_a_copy_line_with_no_sells_or_a_blank_one_fails_naming_the_line_on_a_main_image_and_a_detail_screen():
    found = problems(lambda a: line(a, "M1").pop("sells"))
    assert only(found, "M1 line M1.1: lacks its sells (what it sells the buyer, in the buyer's terms)"), found
    assert only(problems(lambda a: line(a, "M1").update(sells="")), "M1 line M1.1: lacks its sells")
    assert only(problems(lambda a: line(a, "D3").pop("sells")), "D3 line D3.1: lacks its sells"), "a detail screen line that takes no leader slot still sells"

def test_a_reserved_slot_carries_no_line_so_it_needs_no_sells():
    def reserve(a):
        part(a, "M5")["layouts"][0]["slots"].append({"id": "A2", "role": "promo", "box": [0.05, 0.9, 0.9, 0.08], "reserved": True})
    assert problems(reserve) == []

# ---- paperwork is not a selling point -------------------------------------------------------------------------------------------------------------

def say(text, **extra):
    """Main image 1's one line says `text` in its headline slot. The leader slot it takes says `text` too (so the slot's budget, the `against` words and the leader quote
    stay true to the analysis), and the budget is the leader slot's: the length of `text` is never the refusal under test."""
    def edit(a):
        e, ln = leader(a, "M1", "222"), line(a, "M1")
        e["slots"][0]["text"] = e["text"] = text
        slot(a, "M1", "A1")["budget"] = len("".join(text.split()))
        ln["against"]["text"] = text
        ln["source_quote"][0]["text"] = text
        ln.update(text=text, **extra)
    return edit

def test_the_example_paperwork_lines_fail_as_a_headline_even_when_they_name_a_line_they_support():
    for text in ("Acme® 澳洲合作伙伴", "原料商 Foo", "生产的每一步都可追溯", "原料有50+项临床研究"):
        found = problems(say(text))
        assert only(found, "M1 line M1.1", HEADLINE_REFUSAL), (text, found)
        assert only(problems(say(text, supports="A1")), "M1 line M1.1", HEADLINE_REFUSAL), "naming a line to support does not make a headline of paperwork"

def test_each_marker_of_the_fixed_list_makes_a_line_paperwork_in_either_language_and_any_case():
    markers = ("认证", "证书", "合作伙伴", "原料商", "供应商", "工厂", "可追溯", "追溯", "临床研究", "项研究", "certificate", "certified", "partner", "supplier",
               "manufacturer", "traceable", "studies")
    assert set(markers) <= set(getattr(adv, "PAPERWORK", ())), "the fixed list holds every marker the issue names"
    for m in markers:
        assert only(problems(say(f"Great {m.upper()}" if m.isascii() else f"好{m}")), "M1 line M1.1", HEADLINE_REFUSAL), m

def test_a_line_with_no_marker_is_not_paperwork():
    assert problems(say("一勺搞定全天营养")) == []
    assert only(problems(say("每天一勺，状态在线")), HEADLINE_REFUSAL) == []

def paperwork_second_line(text="好冲泡有认证", **extra):
    """Main image 1 as a two-slot layout: headline A1 sells (the stand-in line), benefit A2 holds `text`."""
    def edit(a):
        two_slots(a)
        slot(a, "M1", "A2")["budget"] = 6
        line(a, "M1", 1).update(text=text, **extra)
    return edit

def test_a_paperwork_line_in_a_benefit_slot_passes_only_when_it_supports_the_selling_line_of_its_layout():
    assert problems(paperwork_second_line(supports="A1")) == []
    found = problems(paperwork_second_line())
    assert only(found, "M1 line M1.2", UNSUPPORTED, "`supports`"), found

def test_supports_must_name_another_slot_of_the_same_layout_whose_line_carries_no_paperwork():
    own = problems(paperwork_second_line(supports="A2"))
    assert only(own, "M1 line M1.2: `supports` names its own slot A2"), own
    nowhere = problems(paperwork_second_line(supports="Z9"))
    assert only(nowhere, "M1 line M1.2: `supports` names slot Z9, which is not another slot of its layout"), nowhere

    def both(a):
        paperwork_second_line(supports="A1")(a)
        slot(a, "M1", "A1")["role"] = "benefit"       # the line it backs is paperwork too
        line(a, "M1").update(text="有认证的好冲泡")
    found = problems(both)
    assert only(found, "M1 line M1.2: `supports` names slot A1, whose line is paperwork too; it backs up a line that sells"), found

def test_a_layout_in_which_every_line_is_paperwork_fails_naming_the_layout():
    def all_paperwork(a):
        paperwork_second_line(supports="A1")(a)
        slot(a, "M1", "A1")["role"] = "benefit"
        line(a, "M1").update(text="供应商直供")
    found = problems(all_paperwork)
    assert only(found, "M1 layout A: every line is paperwork; a layout sells the buyer something"), found
    assert only(problems(paperwork_second_line(supports="A1")), "every line is paperwork") == []

def test_a_credential_fact_may_stand_as_support_inside_a_line_that_sells():
    assert problems(say("一勺约10克，实验室有检测")) == [], "a fact inside a line that sells is not a marker of the list"
