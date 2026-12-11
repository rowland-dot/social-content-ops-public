"""Issue 29 addendum, slot to slot since issue 30: every line whose slot takes a leader slot records that slot's words (`against`); a smaller number in the same
unit, or a fact the leader line carries that our approved facts also support and the line drops, is a failure; and every such line carries a looked review
(`review`) of whether ours gives at least as much reason to click as the leader line, any "no" failing the advice check. Stand-in data only
(tests/tmall_fixture_advice.py)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import tmall_advice as adv, tmall_page as pg, tmall_rules
from tmall_fixture_advice import good_advice, good_sheet, good_evidence, layout, box, NOT_RECORDED

RULES = tmall_rules.load()
EVIDENCE = good_evidence()

def problems(edit=None, sheet_edit=None):
    a, s = good_advice(), good_sheet()
    if edit: edit(a)
    if sheet_edit: sheet_edit(s)
    return adv.check(a, s, RULES, EVIDENCE)

def part(a, pid): return next(p for p in a["main_images"] if p["id"] == pid)
def line(a, pid="M1", n=0): return part(a, pid)["copy"][n]
def leader(a, pid, item): return next(e for e in part(a, pid)["leaders"] if e["item_id"] == item)
def follow(found): return [x for x in found if "leader line" in x]

def with_second_block(a, words, term="每天"):
    """Listing 222's first image also carries `words` as a second slot (its first slot, quoted by M1's line, stays); M1's slot takes that slot and M1's line is
    measured against it. Issue 34: the review records `term`, a word of those words that our new text also carries."""
    e = leader(a, "M1", "222")
    e["slots"].append({"id": "s2", "role": "headline", "box": box(1), "text": words, "sells": "买家得到的好处"}); e["text"] += f" / {words}"
    part(a, "M1")["layouts"][0]["slots"][0].update(takes={"item_id": "222", "slot": "s2"}, budget=len("".join(words.split())) + 4)
    line(a)["against"] = {"item_id": "222", "text": words}
    line(a)["text"] = line(a)["text"][:len("".join(words.split())) + 4]
    line(a)["review"]["terms"] = [{"theirs": term, "ours": term}]

def free_position(a, pid):
    """A position where no leader image is recorded: a question names it, its layout's slots take no leader slot."""
    m = part(a, pid)
    m["leaders"] = [{k: v for k, v in e.items() if k in ("brand", "item_id", "ref")} | {"text": NOT_RECORDED, "kind": "none"} for e in m["leaders"]]
    m["layouts"] = [layout("A", ("benefit", 6, None))]
    a["questions"].append({"id": "Q2", "text": f"{pid} 没有领先者的图可参照，这一张图讲什么？", "options": ["讲产地", "讲用法"], "recommended": "讲产地", "full_text": f"{pid} 没有领先者的图。"})

# ---- the stand-in file records what each line is measured against, and passes -----------------------------------------------------------------

def test_the_stand_in_file_passes_with_the_leader_line_each_line_follows_recorded():
    assert problems() == []
    assert line(good_advice())["against"] == {"item_id": "222", "text": "一勺搞定全天营养"}

def test_a_line_whose_slot_takes_a_leader_slot_but_records_none_it_is_measured_against_is_refused():
    found = problems(lambda a: line(a).pop("against"))
    assert any("M1 line M1.1: its slot takes a leader slot (listing 222 slot s1) but the line records no `against` (that slot's words)" in x for x in found), found
    found = follow(problems(lambda a: (free_position(a, "M3"), line(a, "M3").update(source_rank="competitor", source_quote=[{"leader": "111", "text": "澳洲牧场直供"}]), line(a, "M3").pop("against"))))
    assert any("M3 line M3.1: cites a leader line but records no `against`" in x for x in found), found

def test_the_leader_line_a_line_is_measured_against_must_be_the_words_of_the_slot_its_slot_takes():
    found = problems(lambda a: line(a).update(against={"item_id": "111", "text": "每份约5克"}))
    assert any("M1 line M1.1: `against` is not the words of the leader slot its slot takes (listing 222 slot s1" in x for x in found), found
    found = problems(lambda a: line(a).update(against={"item_id": "222"}))
    assert any("M1 line M1.1: `against` is not the words of the leader slot its slot takes" in x for x in found), found

def test_where_no_slot_is_taken_the_leader_line_a_line_names_must_still_be_a_studied_listings_recorded_words():
    def free(a, against):
        free_position(a, "M3"); line(a, "M3").update(against=against)
    found = problems(lambda a: free(a, {"item_id": "333", "text": "澳洲牧场直供"}))
    assert any("M3 line M3.1: measured against listing 333, which is not a studied listing" in x for x in found), found
    found = problems(lambda a: free(a, {"item_id": "111", "text": "没有这句话的领先者"}))
    assert any("M3 line M3.1: the leader line it is measured against is not in the recorded words of listing 111" in x for x in found), found
    found = problems(lambda a: free(a, {"item_id": "222"}))
    assert any("M3 line M3.1: `against` needs the listing and the leader line's words" in x for x in found), found

# ---- a smaller number in the same unit -------------------------------------------------------------------------------------------------

def smaller(a):
    with_second_block(a, "每天20000毫克")
    line(a)["text"] = "每天10克"                                    # 10 g is 10000 mg: the same unit once converted, and smaller than the leader's 20000 mg

def test_a_line_that_states_a_smaller_number_in_the_same_unit_than_the_leader_line_it_follows_is_refused():
    found = follow(problems(smaller))
    assert any("M1 line M1.1: states 10000 mg" in x and "20000 mg" in x and "`why_still_favours`" in x for x in found), found

def test_the_smaller_number_passes_when_the_advice_records_why_the_comparison_still_favours_us():
    def why(a):
        smaller(a); line(a)["why_still_favours"] = "每份含量按官网的每日一勺写，领先者的数是两勺的量，不是同一份"
    assert follow(problems(why)) == []

def test_an_equal_or_larger_number_and_a_number_in_another_unit_are_not_compared():
    def equal(a):
        with_second_block(a, "每天10000毫克"); line(a)["text"] = "每天10克"
    assert follow(problems(equal)) == []
    def other(a):
        with_second_block(a, "每天20000毫克"); line(a)["text"] = "每天约6.63元"
    assert follow(problems(other)) == []

# ---- a fact the leader line carries, that our approved facts support, dropped ------------------------------------------------------------

def test_a_line_that_drops_a_fact_the_leader_line_carries_and_an_approved_fact_supports_is_refused_naming_the_fact():
    def dropped(a):
        with_second_block(a, "0添加、0糖、0脂肪", "添加")
        line(a)["text"] = "0添加 每日一勺"
    def sheet(s):
        s["facts"].append({"id": "F10", "kind": "spec", "text": "0糖、0脂肪", "source": "website", "status": "settled"})
    found = follow(problems(dropped, sheet))
    assert any("M1 line M1.1: drops '0糖', which the leader line carries and approved fact F10 supports" in x for x in found), found
    assert any("drops '0脂肪'" in x for x in found) and not any("drops '0添加'" in x for x in found)

def test_a_dropped_fact_no_approved_fact_supports_is_not_a_failure_and_a_kept_fact_is_not_dropped():
    def unsupported(a):
        with_second_block(a, "0添加、0糖、0脂肪", "添加"); line(a)["text"] = "0添加 每日一勺"
    assert follow(problems(unsupported)) == []                                                      # no approved fact says 0糖 or 0脂肪
    def kept(a):
        with_second_block(a, "0添加、0糖、0脂肪", "添加"); line(a)["text"] = "0添加、0糖、0脂肪"
    def sheet(s): s["facts"].append({"id": "F10", "kind": "spec", "text": "0糖、0脂肪", "source": "website", "status": "settled"})
    assert follow(problems(kept, sheet)) == []

# ---- the looked review: at least as much reason to click as the leader line -----------------------------------------------------------

def review(found): return [x for x in found if "review" in x]

def test_every_main_image_line_carries_a_review_and_a_missing_one_is_refused():
    found = review(problems(lambda a: line(a, "M2").pop("review")))
    assert any("M2 line M2.1: lacks its review (whether ours gives at least as much reason to click as the leader line, with the reason)" in x for x in found), found

def test_a_review_that_says_no_fails_the_advice_check_with_its_reason():
    found = review(problems(lambda a: line(a, "M3").update(review={"at_least_as_strong": False, "reason": "领先者写了产地，我们只写了澳洲"})))
    assert any("M3 line M3.1: the review says ours does not give as much reason to click as the leader line: 领先者写了产地，我们只写了澳洲" in x for x in found), found

def test_a_review_needs_a_yes_or_no_and_a_reason():
    for bad in ({"reason": "写了"}, {"at_least_as_strong": "yes", "reason": "写了"}, {"at_least_as_strong": True, "reason": " "}, "yes"):
        found = review(problems(lambda a: line(a, "M4").update(review=bad)))
        assert any("M4 line M4.1: its review needs at_least_as_strong (true or false) and the reason" in x for x in found), (bad, found)

def test_a_reserved_slot_and_a_line_whose_slot_takes_no_leader_slot_need_no_review():
    def slot(a):
        part(a, "M1")["layouts"][0]["slots"].append({"id": "A2", "role": "promo", "box": box(5), "reserved": True})
    assert review(problems(slot)) == []
    assert review(problems(lambda a: (free_position(a, "M3"), line(a, "M3").pop("against"), line(a, "M3").pop("review")))) == []

def test_a_detail_screen_line_whose_slot_takes_a_leader_slot_carries_its_review_like_a_main_image_line():
    assert "review" in next(d for d in good_advice()["detail_screens"] if d["id"] == "D1")["copy"][0]
    assert any("D1 line D1.1: lacks its review" in x for x in review(problems(lambda a: next(d for d in a["detail_screens"] if d["id"] == "D1")["copy"][0].pop("review"))))

# ---- the page shows the two side by side on the row --------------------------------------------------------------------------------------

def test_the_conversion_page_shows_the_leader_line_a_line_is_measured_against_beside_it_on_the_row():
    page = pg.build_advice(good_advice())
    assert "data-against='M1.1'" in page and "一勺搞定全天营养" in page.split("data-against='M1.1'", 1)[1][:400]
    assert "不弱于" in page
