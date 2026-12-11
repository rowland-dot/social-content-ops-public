"""Issue 30: layout first. Each main image and detail screen is analysed across every leader (`leaders`: one entry per studied listing), gets one to three
layouts (a fixed slot list, each slot taking one leader slot with a word budget), and its words fill exactly that layout's slots. Stand-in data only
(tests/tmall_fixture_advice.py). These replace the issue 20 per-role ceiling tests and the issue 29 floor and layout-element tests."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import tmall_advice as adv, tmall_rules
from tmall_fixture_advice import (good_advice, good_sheet, good_evidence, settle_terms, brand_quote, leaders, layout, absent, box, NOT_RECORDED, WEB, SITE)

RULES = tmall_rules.load()
EVIDENCE = good_evidence()

def problems(edit=None, sheet_edit=None):
    a, s = good_advice(), good_sheet()
    if edit: edit(a)
    if sheet_edit: sheet_edit(s)
    return adv.check(settle_terms(a), s, RULES, EVIDENCE)

def part(a, pid): return next(p for p in a["main_images"] + a["detail_screens"] if p["id"] == pid)
def line(a, pid, n=0): return part(a, pid)["copy"][n]
def leader(a, pid, item): return next(e for e in part(a, pid)["leaders"] if e["item_id"] == item)
def only(found, *words): return [x for x in found if all(w in x for w in words)]

SPARE = [k for k in SITE if k not in ("K1", "K2", "K3", "K4", "K5")]      # issue 21: each extra line quotes its own sentence

def add_line(a, pid, slot, text, layout_id="A", n=None, **extra):
    """One more line on a position, filling `slot` of `layout_id`. Everything else is copied from the position's first line, with its own source sentence (issue 21:
    two lines of a set may not quote one sentence)."""
    m = part(a, pid)
    n = n or len(m["copy"]) + 1
    ln = dict(m["copy"][0], id=f"{pid}.{n}", text=text, layout=layout_id, slot=slot, source_rank="brand", source_quote=[brand_quote(WEB, SITE[SPARE[n % len(SPARE)]])])
    for k in ("against", "review", "highlight"): ln.pop(k, None)
    ln.update(extra)
    m["copy"].append(ln)
    return ln

# ---- seam 1: the analysis covers every studied listing --------------------------------------------------------------------------------------

def test_a_main_image_whose_analysis_lacks_a_studied_listing_fails_naming_the_listing():
    found = problems(lambda a: part(a, "M1")["leaders"].pop())
    assert "M1: analysis lacks a studied listing (222)" in found, found

def test_a_detail_screen_whose_analysis_lacks_a_studied_listing_fails_naming_the_listing():
    found = problems(lambda a: part(a, "D1")["leaders"].pop())
    assert "D1: analysis lacks a studied listing (222)" in found, found

def test_an_entry_with_neither_an_evidence_pointer_nor_a_marker_fails():
    found = problems(lambda a: leader(a, "M1", "111").pop("ref"))
    assert any("M1 leader for listing 111: an evidence pointer lacks its brand, item id or reference" in x for x in found), found
    found = problems(lambda a: leader(a, "D1", "222").update(none_here=" "))
    assert any("D1 leader for listing 222: says the listing has no such image but gives no reason" in x for x in found), found

def test_a_recorded_entry_carries_its_job_slots_goods_and_bads():
    assert only(problems(lambda a: leader(a, "M1", "111").pop("job")), "M1 leader for listing 111: lacks its job")
    assert only(problems(lambda a: leader(a, "M1", "111").pop("slots")), "M1 leader for listing 111: records words but no slots")
    assert only(problems(lambda a: leader(a, "M1", "111")["slots"][0].update(box=[0.5, 0.5, 0.9, 0.9])), "slot 1 needs an id, a role")
    both = lambda a: leader(a, "M1", "111").update(goods=[], bads=[])
    assert only(problems(both), "records neither what works nor what does not")
    assert only(problems(lambda a: leader(a, "M1", "111").update(goods=[{"text": "清楚"}])), "a good or a bad needs its text and its reason")

def test_a_not_recorded_entry_and_a_none_here_entry_need_no_slots():
    assert problems(lambda a: leader(a, "M2", "222")) == []                      # the stand-in already carries both markers
    assert absent("222")["none_here"] and problems(lambda a: part(a, "D1")["leaders"].__setitem__(1, absent("222", "没有这一屏"))) == []

# ---- seam 2: layouts -------------------------------------------------------------------------------------------------------------------------

def test_a_slot_that_takes_a_leader_slot_the_analysis_does_not_record_fails():
    found = problems(lambda a: part(a, "M1")["layouts"][0]["slots"][0].update(takes={"item_id": "222", "slot": "s9"}))
    assert any("M1 layout A slot A1: takes slot s9 of listing 222, which the analysis does not record" in x for x in found), found

def test_a_slot_budget_above_the_characters_of_its_source_slot_fails_and_one_at_it_passes():
    assert only(problems(lambda a: part(a, "M1")["layouts"][0]["slots"][0].update(budget=9)),
                "M1 layout A slot A1: budget 9 is above the 8 characters of the leader slot it takes (listing 222 slot s1)")
    assert problems(lambda a: part(a, "M1")["layouts"][0]["slots"][0].update(budget=8)) == []     # at it: passes

def test_a_slot_with_no_budget_or_no_source_fails_where_leaders_are_recorded():
    assert only(problems(lambda a: part(a, "M1")["layouts"][0]["slots"][0].pop("budget")), "needs its word budget")
    assert only(problems(lambda a: part(a, "M1")["layouts"][0]["slots"][0].pop("takes")), "takes no leader slot")

def many_slots(a, pid, n, role="benefit"):
    """Leader 111's image at `pid` carries `n` benefit slots; layout A of `pid` carries the same n slots, each taking its own and holding one line."""
    m = part(a, pid)
    m["leaders"][0]["slots"] = [{"id": f"s{i}", "role": role, "box": box(i - 1, n), "text": "每天一勺", "sells": "买家得到的好处"} for i in range(1, n + 1)]
    m["leaders"][0]["text"] = " / ".join("每天一勺" for _ in range(n))
    m["layouts"] = [layout("A", *[(role, 4, ("111", f"s{i}")) for i in range(1, n + 1)])]
    m["copy"] = m["copy"][:1]
    m["copy"][0].update(layout="A", slot="A1", text="一勺", against={"item_id": "111", "text": "每天一勺"})

def test_a_layout_with_more_slots_than_the_largest_single_analysed_leader_carries_fails():
    def edit(a):
        many_slots(a, "M3", 3)                                                    # leader 111 carries three slots at image 3, leader 222 one
        a["main_images"][2]["layouts"][0]["slots"].append(layout("A", ("benefit", 4, ("111", "s1")))["slots"][0] | {"id": "A4"})
        add_line(a, "M3", "A4", "好冲泡", against={"item_id": "111", "text": "每天一勺"}, review=line(a, "M3")["review"])
    found = only(problems(edit), "M3 layout A: 4 slots; the largest slot count of any single analysed leader here is 3 (listing 111)")
    assert found and "never carries the sum across leaders" in found[0]

def test_a_split_price_strip_counts_as_one_slot_on_both_sides():
    def edit(a):
        m = part(a, "M5")                                                         # leader 111's strip is seven pieces: the first the price, the rest promotion pieces
        m["leaders"][0]["slots"] = [{"id": f"s{i}", "role": "promo", "box": box(i - 1, 7), "text": "每天约5.8元起" if i == 1 else "买二送一", "point": "price" if i == 1 else "offer", "sells": "买家得到的好处"}
                                    for i in range(1, 8)]
        m["leaders"][0]["text"] = " / ".join(x["text"] for x in m["leaders"][0]["slots"])
        m["layouts"] = [layout("A", ("promo", 8, ("111", "s1")), ("promo", 4, ("111", "s2")), arrangement=("111", "照这家的价格条排"))]
        add_line(a, "M5", "A2", "买二送一", point="offer", against={"item_id": "111", "text": "买二送一"}, review=line(a, "M5")["review"])
    assert problems(edit) == []                                                   # seven pieces are one slot, and so are our two promo slots: two against one
    def too_many(a):                                                              # a badge slot beside the two promo slots (one slot) makes two slots against a leader that carries one
        edit(a)
        part(a, "M5")["layouts"][0]["slots"].append({"id": "A3", "role": "badge", "box": box(5), "reserved": False, "budget": 2, "takes": {"item_id": "111", "slot": "s1"}})
        add_line(a, "M5", "A3", "新品", point="price", against={"item_id": "111", "text": "每天约5.8元起"}, review=line(a, "M5")["review"])
    assert only(problems(too_many), "M5 layout A: 2 slots; the largest slot count of any single analysed leader here is 1")

def test_two_or_three_layouts_each_state_a_trade_off_and_one_layout_needs_none():
    def two(a, trade_offs=("版面A：标题大，字少", "版面B：好处点多，标题小")):
        m = part(a, "M3")
        m["layouts"] = [layout("A", ("benefit", 6, ("111", "s2")), trade_off=trade_offs[0], arrangement=("111", "照这家排"), uses=[("222", "一句话讲清卖点")]),
                        layout("B", ("headline", 4, ("222", "s1")), trade_off=trade_offs[1], arrangement=("222", "照这家排"), uses=[("111", "一句话讲清卖点")])]
        add_line(a, "M3", "B1", "澳洲产", "B", against={"item_id": "222", "text": "澳洲奶源"}, review=line(a, "M3")["review"])
    assert problems(two) == [], problems(two)
    def bare(a):
        two(a, ("", ""))
    found = only(problems(bare), "lacks its trade-off")
    assert len(found) == 2, found
    assert problems() == []                                                       # a single layout with no trade-off passes

def test_four_layouts_fail_and_so_does_a_position_with_no_layout():
    def four(a):
        m = part(a, "M3")
        m["layouts"] = [dict(m["layouts"][0], id=i, trade_off="取舍") for i in "ABCD"]
    assert only(problems(four), "M3: 4 layouts; at most 3")
    assert only(problems(lambda a: part(a, "M3").pop("layouts")), "M3: lacks layouts")

# ---- seam 3: the words fill the slots -------------------------------------------------------------------------------------------------------

def test_a_line_with_no_slot_and_a_line_naming_a_slot_that_does_not_exist_each_fail():
    assert only(problems(lambda a: line(a, "M1").pop("slot")), "M1 line M1.1: no slot")
    assert only(problems(lambda a: line(a, "M1").update(slot="A9")), "M1 line M1.1: no slot")
    assert only(problems(lambda a: line(a, "M1").update(layout="Z")), "M1 line M1.1: no slot")

def test_an_extra_line_and_two_lines_in_one_slot_each_fail():
    found = only(problems(lambda a: add_line(a, "M1", "A1", "好冲泡")), "M1 layout A slot A1: 2 lines (M1.1, M1.2); one line per slot")
    assert found, found
    assert only(problems(lambda a: add_line(a, "M1", "A2", "好冲泡")), "M1 line M1.2: no slot")             # an extra line has no slot to fill

def test_an_empty_slot_fails_unless_it_is_a_reserved_price_or_event_slot():
    def empty(a):
        part(a, "M1")["layouts"][0]["slots"].append(layout("A", ("headline", 4, ("222", "s1")))["slots"][0] | {"id": "A2"})
    assert only(problems(empty), "M1 layout A slot A2: empty; every slot holds one line")
    def reserved(a):
        e = leader(a, "M1", "222")                                                # the leader's image carries a promotion bar too, so the reserved slot is within its count
        e["slots"].append({"id": "s2", "role": "promo", "box": box(5), "text": "买二送一", "point": "offer", "sells": "买家得到的好处"}); e["text"] += " / 买二送一"
        part(a, "M1")["layouts"][0]["slots"].append({"id": "A2", "role": "promo", "box": box(5), "reserved": True})
    assert problems(reserved) == []                                               # the reserved slot holds its place, no budget, no source, no line

def test_a_reserved_slot_with_text_still_fails_and_a_reserved_slot_is_a_promo_bar():
    def filled(a):
        e = leader(a, "M1", "222")
        e["slots"].append({"id": "s2", "role": "promo", "box": box(5), "text": "买二送一", "sells": "买家得到的好处"}); e["text"] += " / 买二送一"
        part(a, "M1")["layouts"][0]["slots"].append({"id": "A2", "role": "promo", "box": box(5), "reserved": True})
        add_line(a, "M1", "A2", "买二送一")
    assert only(problems(filled), "M1 line M1.2: a reserved slot carries no text")
    def wrong(a):
        part(a, "M1")["layouts"][0]["slots"].append({"id": "A2", "role": "headline", "box": box(5), "reserved": True})
    assert only(problems(wrong), "a reserved slot is a price or promotion bar")

def test_a_line_over_its_slot_budget_fails_and_whitespace_is_not_counted():
    assert only(problems(lambda a: line(a, "M1").update(text="每日一勺 约10克哦")), "M1 line M1.1: 9 characters; its slot A1 holds at most 8")
    assert problems(lambda a: line(a, "M1").update(text="每 日 一 勺  约 1 0 克")) == []

def test_against_that_is_not_the_words_of_the_slot_its_slot_takes_fails():
    other = lambda a: line(a, "M1").update(against={"item_id": "111", "text": "每份约5克"})              # a real leader line, but not the slot this slot takes
    assert only(problems(other), "M1 line M1.1: `against` is not the words of the leader slot its slot takes (listing 222 slot s1")
    assert only(problems(lambda a: line(a, "M1").pop("against")), "its slot takes a leader slot", "records no `against`")

def test_the_smaller_number_and_dropped_fact_tests_run_slot_to_slot():
    def smaller(a):
        leader(a, "M1", "222")["slots"][0]["text"] = "每天20000毫克"; leader(a, "M1", "222")["text"] = "每天20000毫克"
        part(a, "M1")["layouts"][0]["slots"][0].update(budget=10)
        line(a, "M1").update(against={"item_id": "222", "text": "每天20000毫克"}, text="每天10克，合10000毫克")
    assert only(problems(smaller), "states 10000 mg", "20000 mg", "`why_still_favours`")
    def dropped(a):
        leader(a, "M1", "222")["slots"][0]["text"] = "0添加、0糖、0脂肪"; leader(a, "M1", "222")["text"] = "0添加、0糖、0脂肪"
        part(a, "M1")["layouts"][0]["slots"][0].update(budget=9)
        line(a, "M1").update(against={"item_id": "222", "text": "0添加、0糖、0脂肪"}, text="0添加 每日一勺")
    found = problems(dropped, lambda s: s["facts"].append({"id": "F10", "kind": "spec", "text": "0糖、0脂肪", "source": "website", "status": "settled"}))
    assert only(found, "drops '0糖'", "approved fact F10 supports"), found

def test_a_line_whose_slot_takes_a_leader_slot_needs_its_review_and_a_no_fails():
    assert only(problems(lambda a: line(a, "M2").pop("review")), "M2 line M2.1: lacks its review")
    assert only(problems(lambda a: line(a, "M3").update(review={"at_least_as_strong": False, "reason": "领先者写了产地"})), "the review says ours does not give as much reason")

# ---- seam 4: the pilot-shaped fixture ----------------------------------------------------------------------------------------------------------

def pilot_m1(a):
    """M1 shaped like the pilot: eight slots (the last a reserved promotion slot) taken from two listings' slots, where listing 111 carries nine slots (a split
    price strip counting as one), so the widest single leader sets the cap at nine."""
    m = part(a, "M1")
    big = [("headline", "一勺搞定全天营养"), ("highlight", "全天营养"), ("benefit", "每天一勺"), ("benefit", "好冲泡"), ("benefit", "易吸收"), ("badge", "新品"),
           ("badge", "检测"), ("product_name", "德国进口"), ("promo", "买二送一"), ("promo", "加赠小样")]
    small = [("headline", "一勺搞定全天营养"), ("benefit", "好冲泡"), ("badge", "检测"), ("product_name", "德国进口")]
    for item, rows in (("111", big), ("222", small)):
        e = leader(a, "M1", item)
        e["slots"] = [{"id": f"s{i}", "role": r, "box": box(i - 1, len(rows)), "text": t, "sells": "买家得到的好处"} for i, (r, t) in enumerate(rows, 1)]
        e["text"] = " / ".join(t for _, t in rows)
    words = lambda item, sid: next(x["text"] for x in leader(a, "M1", item)["slots"] if x["id"] == sid)
    takes = [("headline", 8, ("222", "s1")), ("benefit", 4, ("111", "s3")), ("benefit", 3, ("222", "s2")), ("benefit", 3, ("111", "s5")),
             ("badge", 2, ("111", "s6")), ("badge", 2, ("222", "s3")), ("product_name", 4, ("222", "s4"))]
    m["layouts"] = [layout("A", *takes, ("promo", None, None, True))]
    texts = ["每日一勺 约10克", "每天一勺", "好冲泡", "易吸收", "新品", "检测", "德国进口"]
    first = dict(line(a, "M1"))
    m["copy"] = []
    for n, ((role, b, took), t) in enumerate(zip(takes, texts), 1):
        ln = dict(first, id=f"M1.{n}", text=t, layout="A", slot=f"A{n}", against={"item_id": took[0], "text": words(*took)})
        if n > 1:
            ln.update(card="K1", source_rank="brand", source_quote=[brand_quote(WEB, SITE[SPARE[n % len(SPARE)]])])
        m["copy"].append(ln)

def test_a_pilot_shaped_m1_of_eight_slots_passes_only_when_every_slots_source_and_budget_hold():
    found = problems(pilot_m1)
    assert only(found, "slots; the largest") == [] and only(found, "takes slot") == [] and only(found, "budget") == [], found
    def bad_budget(a):
        pilot_m1(a); part(a, "M1")["layouts"][0]["slots"][1]["budget"] = 5          # the leader slot it takes holds four characters
    assert only(problems(bad_budget), "slot A2: budget 5 is above the 4 characters")
    def bad_source(a):
        pilot_m1(a); part(a, "M1")["layouts"][0]["slots"][2]["takes"] = {"item_id": "333", "slot": "s1"}
    assert only(problems(bad_source), "slot A3: takes slot s1 of listing 333, which the analysis does not record")

def test_a_layout_whose_slots_copy_one_listings_full_layout_is_refused_since_issue_31_and_one_that_mixes_listings_passes():
    def one_listing(a, second_from="222"):                                        # slots taken from the image of listing 222 (four slots) and, in the passing form, one from listing 111
        m = part(a, "M1")
        slots = [("headline", "一勺搞定全天营养", "amount"), ("benefit", "每天一勺", "contents"), ("badge", "新品", "reputation"), ("product_name", "德国进口", "what_it_is")]
        leader(a, "M1", "222")["slots"] = [{"id": f"s{i}", "role": r, "box": box(i - 1, 4), "text": t, "point": pt, "sells": "买家得到的好处"} for i, (r, t, pt) in enumerate(slots, 1)]
        leader(a, "M1", "222")["text"] = "一勺搞定全天营养 / 每天一勺 / 新品 / 德国进口"
        leader(a, "M1", "111")["slots"].append({"id": "s2", "role": "benefit", "box": box(1), "text": "每天一勺", "point": "contents", "sells": "买家得到的好处"})
        taken = [("222", "s1"), (second_from, "s2"), ("222", "s3"), ("222", "s4")]
        m["layouts"] = [layout("A", ("headline", 8, taken[0]), ("benefit", 4, taken[1]), ("badge", 2, taken[2]), ("product_name", 4, taken[3]), arrangement=("222", "照这家排"),
                               uses=[("111", "一句话讲清卖点")])]
        m["copy"] = [dict(line(a, "M1"), against={"item_id": "222", "text": "一勺搞定全天营养"})]
        for n, (slot, t, pt) in enumerate([("A2", "每天一勺", "contents"), ("A3", "新品", "reputation"), ("A4", "德国进口", "what_it_is")], 2):
            word = {"A2": "每天一勺", "A3": "新品", "A4": "德国进口"}[slot]
            m["copy"].append(dict(m["copy"][0], id=f"M1.{n}", text=t, slot=slot, point=pt, card="K1", source_rank="brand", source_quote=[brand_quote(WEB, SITE[SPARE[n % len(SPARE)]])],
                                  against={"item_id": taken[n - 1][0], "text": word}))
    assert only(problems(one_listing), "M1 layout A: every slot that takes a leader slot takes it from listing 222"), problems(one_listing)
    assert problems(lambda a: one_listing(a, "111")) == [], problems(lambda a: one_listing(a, "111"))

def test_a_line_longer_than_the_leader_slot_it_takes_fails():
    def long_line(a):
        pilot_m1(a); line(a, "M1", 6).update(text="德国进口原装")                       # the leader slot it takes holds four characters
    assert only(problems(long_line), "M1 line M1.7: 6 characters; its slot A7 holds at most 4")

# ---- seam 7: roles (issue 25) --------------------------------------------------------------------------------------------------------------

def test_a_main_image_whose_role_disagrees_with_the_most_common_leader_job_fails_and_one_that_agrees_passes():
    assert problems() == []
    found = problems(lambda a: part(a, "M3").update(role="scene"))
    assert only(found, "M3: role scene differs from the job most analysed leaders' images do here (mechanism)"), found

def test_a_role_that_disagrees_passes_when_the_trade_off_lines_carry_its_reason():
    def reasoned(a):
        part(a, "M3").update(role="scene")
        a["calls"].append({"text": "M3 画成场景图：领先者讲成分，但这一款的成分在主图2已经讲过，这里改讲怎么用。"})
    assert only(problems(reasoned), "differs from the job") == []
    assert only(problems(lambda a: (part(a, "M3").update(role="scene"), a["calls"].append({"text": "M30 别的图"}))), "M3: role scene differs")    # M30 is not M3

def test_an_unknown_role_fails_and_close_is_not_a_main_image_role():
    assert only(problems(lambda a: part(a, "M4").update(role="mystery")), "M4: role 'mystery' is not one of the fixed roles")
    found = only(problems(lambda a: part(a, "M5").update(role="close")), "M5: role 'close' is not one of the fixed roles")
    assert found and "close" not in adv.ROLES, found

def test_a_position_with_no_recorded_leader_yields_a_question_for_the_owner_never_a_default():
    def none(a):
        part(a, "M3")["leaders"] = [dict(e, text=NOT_RECORDED, kind="none") for e in part(a, "M3")["leaders"]]
        for k in ("slots", "job", "goods", "bads"):
            for e in part(a, "M3")["leaders"]: e.pop(k, None)
        part(a, "M3")["layouts"] = [layout("A", ("benefit", 6, None))]
    found = problems(none)
    assert only(found, "M3: no leader image is recorded at this position", "put a question to the owner that names M3"), found
    def asked(a):
        none(a); a["questions"].append({"id": "Q2", "text": "M3 没有领先者的图可参照，这一张图讲什么？", "options": ["讲产地", "讲用法"], "recommended": "讲产地", "full_text": "M3 没有领先者的图。"})
    assert only(problems(asked), "no leader image is recorded") == []

# ---- seam 8: detail screens (issue 26) -----------------------------------------------------------------------------------------------------

def test_a_detail_screen_with_leader_entries_passes_and_a_job_must_be_on_the_fixed_list():
    assert problems() == []
    assert only(problems(lambda a: leader(a, "D1", "111").update(job="close")), "D1 leader for listing 111: lacks its job")

def test_a_screen_with_no_leader_equivalent_passes_only_with_its_reason_in_the_trade_off_lines():
    assert problems() == []                                                       # D3: the one no_leader entry, the call naming D3, a slot taking nothing
    def no_call(a): a["calls"] = [c for c in a["calls"] if "D3" not in c["text"]]
    assert only(problems(no_call), "D3: no leader does this screen; it keeps its place only with a line in 我们的取舍")
    assert only(problems(lambda a: part(a, "D3")["leaders"][0].pop("reason")), "D3: its no_leader entry lacks the reason")

def test_a_no_leader_screens_slot_takes_no_leader_slot_and_it_has_one_layout():
    assert only(problems(lambda a: part(a, "D3")["layouts"][0]["slots"][0].update(takes={"item_id": "111", "slot": "s1"})), "takes a leader slot, but no leader image is recorded")
    def two(a):
        m = part(a, "D3"); m["layouts"] = [dict(m["layouts"][0], id=i, trade_off="取舍") for i in "AB"]
    assert only(problems(two), "D3: no leader slot to take from, so it has one layout")

def test_a_detail_screen_line_whose_slot_takes_a_leader_slot_with_no_against_or_review_fails():
    assert only(problems(lambda a: line(a, "D1").pop("against")), "D1 line D1.1: its slot takes a leader slot", "records no `against`")
    assert only(problems(lambda a: line(a, "D2").pop("review")), "D2 line D2.1: lacks its review")
    assert only(problems(lambda a: line(a, "D4").update(review={"at_least_as_strong": False, "reason": "领先者写得更狠"})), "D4 line D4.1: the review says ours does not give")

def test_a_website_sentence_translated_word_for_word_beside_a_leader_line_that_sells_harder_is_caught_on_a_screen():
    def weaker(a):
        leader(a, "D2", "111")["slots"][0]["text"] = "一罐600克，约吃两个月"; leader(a, "D2", "111")["text"] = "一罐600克，约吃两个月"
        part(a, "D2")["layouts"][0]["slots"][0]["budget"] = 12
        line(a, "D2")["against"] = {"item_id": "111", "text": "一罐600克，约吃两个月"}
    assert only(problems(weaker), "D2 line D2.1: states 300000 mg", "600000 mg"), problems(weaker)

def test_a_detail_screens_slot_budget_is_held_like_a_main_images():
    assert only(problems(lambda a: line(a, "D5").update(text="成分表见包装背面和侧面")), "D5 line D5.1: 11 characters; its slot A1 holds at most 9")

# ---- the repeat rule across two layouts of one image -------------------------------------------------------------------------------------

def test_lines_of_two_layouts_of_one_image_do_not_repeat_each_other_but_another_images_line_still_does():
    def variants(a):
        m = part(a, "M3")
        m["layouts"] = [layout("A", ("benefit", 6, ("111", "s2")), trade_off="大字"), layout("B", ("benefit", 6, ("111", "s2")), trade_off="小字")]
        add_line(a, "M3", "B1", "原料来自澳洲", "B", against={"item_id": "111", "text": "澳洲牧场直供"}, review=line(a, "M3")["review"])
    assert only(problems(variants), "repeat") == []
    def clash(a):
        line(a, "M4")["text"] = "原料来自澳洲"
    assert only(problems(clash), "repeat")

# ---- the headline's highlighted phrase (issue 29, kept) -----------------------------------------------------------------------------------

def test_a_highlight_that_is_not_part_of_the_headline_is_refused_and_one_that_is_passes():
    assert problems(lambda a: line(a, "M1").update(highlight="约10克")) == []
    assert only(problems(lambda a: line(a, "M1").update(highlight="不在标题里")), "M1 line M1.1: highlight '不在标题里' is not part of the headline text")

def test_a_highlight_on_a_line_whose_slot_is_not_a_headline_is_refused():
    assert only(problems(lambda a: line(a, "M3").update(highlight="澳洲")), "M3 line M3.1: highlight belongs on a headline slot")
