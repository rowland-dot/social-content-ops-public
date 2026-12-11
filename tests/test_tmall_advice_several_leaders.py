"""Issue 31: a layout combines the strengths of several leaders, and each line is measured against a leader line on the same point. Six refusals in the advice check:
a multi-slot layout taken wholly from one listing (and the `uses` it must record), a line paired with a leader slot that says a different kind of thing (`point`),
slot boxes that overlap each other or the pack (and the arrangement it follows, and one template on every position), a review that concedes but says true
(`theirs_has`), a position placed earlier than the leaders place that job (`screen`), and two lines making the same kind of claim on one image. Stand-in data only
(tests/tmall_fixture_advice.py). Each test opens with the refusal it pins, so each fails on the code before the change."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import tmall_advice as adv, tmall_rules
from tmall_fixture_advice import good_advice, good_sheet, good_evidence, settle_terms, brand_quote, layout, box, WEB, SITE

RULES = tmall_rules.load()
EVIDENCE = good_evidence()
GOODS = "一句话讲清卖点"                      # the stand-in text of every leader's recorded good (tests/tmall_fixture_advice.py)
HOW = "照这家图上的版面排：标题在上，包装在中间"

def problems(edit=None, sheet_edit=None):
    a, s = good_advice(), good_sheet()
    if edit: edit(a)
    if sheet_edit: sheet_edit(s)
    return adv.check(settle_terms(a), s, RULES, EVIDENCE)

def part(a, pid): return next(p for p in a["main_images"] + a["detail_screens"] if p["id"] == pid)
def line(a, pid, n=0): return part(a, pid)["copy"][n]
def leader(a, pid, item): return next(e for e in part(a, pid)["leaders"] if e["item_id"] == item)
def slot(a, pid, sid, n=0): return next(x for x in part(a, pid)["layouts"][n]["slots"] if x["id"] == sid)
def only(found, *words): return [x for x in found if all(w in x for w in words)]
def calls(a, text): a["calls"].append({"text": text})

SPARE = [k for k in SITE if k not in ("K1", "K2", "K3", "K4", "K5")]      # issue 21: each extra line quotes its own sentence

def add_line(a, pid, slot_id, text, layout_id="A", n=None, **extra):
    """One more line on a position, filling `slot_id` of `layout_id`; everything else is copied from the position's first line, with its own source sentence."""
    m = part(a, pid)
    n = n or len(m["copy"]) + 1
    ln = dict(m["copy"][0], id=f"{pid}.{n}", text=text, layout=layout_id, slot=slot_id, source_rank="brand", source_quote=[brand_quote(WEB, SITE[SPARE[n % len(SPARE)]])])
    for k in ("against", "review", "highlight"): ln.pop(k, None)
    ln.update(extra)
    m["copy"].append(ln)
    return ln

def two_slots(a, second_from="111", point="contents", second_point=None):
    """Main image 1 as a two-slot layout: slot A1 takes listing 222's headline (as the stand-in), slot A2 takes a benefit slot of `second_from` and holds its own
    line. Both listings carry that benefit slot, so the layout can take it from either. The slot count stays within the widest leader (two)."""
    words = {"111": "好冲泡易吸收", "222": "好冲泡"}
    for item in ("111", "222"):
        e = leader(a, "M1", item)
        e["slots"].append({"id": "s2", "role": "benefit", "box": box(1), "text": words[item], "point": point, "sells": "省事，冲一下就能喝"})
        e["text"] += f" / {words[item]}"
    part(a, "M1")["layouts"] = [layout("A", ("headline", 8, ("222", "s1")), ("benefit", 3, (second_from, "s2")), arrangement=("111", HOW), uses=[("111", GOODS)])]
    add_line(a, "M1", "A2", "好冲泡", point=second_point or point, against={"item_id": second_from, "text": words[second_from]}, review=dict(line(a, "M1")["review"], terms=[{"theirs": "好冲泡", "ours": "好冲泡"}]))

# ---- gap 1: a layout combines the strengths of several leaders ---------------------------------------------------------------------------------

def test_a_layout_with_two_slots_taken_wholly_from_one_listing_fails_naming_it_and_the_same_layout_from_two_listings_passes():
    found = problems(lambda a: two_slots(a, second_from="222"))
    assert only(found, "M1 layout A: every slot that takes a leader slot takes it from listing 222; a layout combines the strengths of several leaders"), found
    assert problems(lambda a: two_slots(a, second_from="111")) == []              # one slot from each listing: several leaders in one layout

def test_a_one_slot_layout_is_exempt_from_the_one_listing_rule():
    assert problems() == []                                                         # M3's one slot takes from listing 111 alone, with two leaders recorded
    assert only(problems(lambda a: part(a, "M3")["layouts"][0].pop("uses")), "M3 layout A: lacks `uses`"), "a one-slot layout still records what it uses of the other leaders"

def test_a_layout_must_record_uses_and_it_must_name_a_listing_other_than_the_one_most_slots_take_from_with_text_from_that_listings_goods():
    assert only(problems(lambda a: part(a, "M1")["layouts"][0].pop("uses")), "M1 layout A: lacks `uses`"), "missing"
    only_main = lambda a: part(a, "M1")["layouts"][0].update(uses=[{"item_id": "222", "text": GOODS}])      # M1's one slot takes from listing 222
    found = only(problems(only_main), "M1 layout A: `uses` names only listing 222, which most of its slots take from; it must use a recorded strength of another leader")
    assert found, found
    unfound = lambda a: part(a, "M1")["layouts"][0].update(uses=[{"item_id": "111", "text": "这家没有写过这句话"}])
    assert only(problems(unfound), "M1 layout A: `uses` cites text that is not among listing 111's recorded goods at this position: '这家没有写过这句话'")
    elsewhere = lambda a: part(a, "M1")["layouts"][0].update(uses=[{"item_id": "333", "text": GOODS}])
    assert only(problems(elsewhere), "`uses` names listing 333, which has no recorded slots at this position")
    assert problems(lambda a: part(a, "M1")["layouts"][0].update(uses=[{"item_id": "111", "text": GOODS}])) == []

def test_uses_is_asked_only_where_two_or_more_leaders_have_slots_recorded_at_the_position():
    assert only(problems(lambda a: part(a, "M2")["layouts"][0].pop("uses", None)), "lacks `uses`") == []           # M2 has one recorded leader and the stand-in carries no uses there
    assert only(problems(lambda a: part(a, "M1")["layouts"][0].pop("uses")), "lacks `uses`"), "M1 has two recorded leaders"

# ---- gap 2: a line meets a leader line on the same point -----------------------------------------------------------------------------------------

def test_a_line_whose_point_differs_from_the_point_of_the_leader_slot_its_slot_takes_fails_naming_both_points():
    found = problems(lambda a: line(a, "M1").update(point="origin"))
    assert only(found, "M1 line M1.1: its point 产地或来源 differs from the point of the leader slot its slot takes (listing 222 slot s1: 用量或规格)"), found
    assert only(problems(lambda a: line(a, "D2").update(point="contents")), "D2 line D2.1: its point 含有什么 differs from the point of the leader slot its slot takes")

def test_a_point_outside_the_fixed_list_fails_and_so_does_a_missing_point_and_a_result_with_no_area():
    assert only(problems(lambda a: line(a, "M1").update(point="mystery")), "M1 line M1.1: point 'mystery' is not one of the fixed points")
    assert only(problems(lambda a: line(a, "M1").pop("point")), "M1 line M1.1: lacks its point")
    assert only(problems(lambda a: leader(a, "M1", "222")["slots"][0].update(point="mystery")), "M1 leader for listing 222: slot s1", "mystery")
    assert only(problems(lambda a: leader(a, "M1", "222")["slots"][0].pop("point")), "M1 leader for listing 222: slot s1 lacks its point")
    assert only(problems(lambda a: line(a, "M1").update(point="result")), "a result point names its area or outcome")

def test_two_result_points_with_different_areas_are_different_points_and_the_same_area_is_the_same_point():
    def results(area_theirs, area_ours):
        def edit(a):
            leader(a, "M1", "222")["slots"][0]["point"] = f"result:{area_theirs}"
            line(a, "M1")["point"] = f"result:{area_ours}"
        return edit
    found = problems(results("hair", "joint"))
    assert only(found, "M1 line M1.1: its point 效果或结果：joint differs from the point of the leader slot its slot takes (listing 222 slot s1: 效果或结果：hair)"), found
    assert problems(results("hair", "hair")) == []

def no_leader_has(a, budget=8, point="how_to_use", call=True):
    """M1's one slot takes no leader slot: no leader at M1 makes the point the line makes (they say amount)."""
    s = slot(a, "M1", "A1"); s.pop("takes"); s.update(budget=budget, no_leader_has="九款里没有一款在这张图上讲怎么用")
    ln = line(a, "M1"); ln.pop("against"); ln.pop("review"); ln.update(point=point, source_rank="brand", source_quote=[brand_quote(WEB, SITE["K1"])])
    if call: calls(a, "M1 留一个怎么用的位置：买家在这张图上最想知道怎么冲，所以这一位值得占。")

def test_a_slot_that_says_no_leader_has_its_point_passes_with_its_reason_and_fails_when_a_leader_does_have_it_or_the_budget_is_too_big():
    assert problems(no_leader_has) == []
    found = problems(lambda a: no_leader_has(a, budget=9))
    assert only(found, "M1 layout A slot A1: budget 9 is above the 8 characters of the longest recorded leader slot of the same role (headline) at this position"), found
    found = problems(lambda a: no_leader_has(a, point="amount"))
    assert only(found, "M1 line M1.1: its slot says no leader has this point, but listing 111 slot s1 makes it (用量或规格)"), found
    assert only(problems(lambda a: (no_leader_has(a), slot(a, "M1", "A1").update(no_leader_has=" "))), "M1 layout A slot A1: `no_leader_has` gives the reason")
    assert only(problems(lambda a: (no_leader_has(a), slot(a, "M1", "A1").update(role="promo"))), "no recorded leader slot of role promo at this position to size its budget from")

def test_a_slot_that_takes_nothing_and_does_not_say_no_leader_has_still_fails_and_one_that_does_both_fails_too():
    def silent(a): no_leader_has(a); slot(a, "M1", "A1").pop("no_leader_has")
    assert only(problems(silent), "M1 layout A slot A1: takes no leader slot; every slot is taken from a leader slot")
    both = lambda a: (no_leader_has(a), slot(a, "M1", "A1").update(takes={"item_id": "222", "slot": "s1"}))
    assert only(problems(both), "M1 layout A slot A1: takes a leader slot and also says no leader has it")

def test_a_main_image_slot_that_says_no_leader_has_its_point_passes_only_with_a_line_in_the_trade_off_lines_naming_the_image():
    found = problems(lambda a: no_leader_has(a, call=False))
    assert only(found, "M1 layout A slot A1: says no leader has this point; on a main image it keeps the slot only with a line in 我们的取舍 (a call) naming M1"), found
    assert only(problems(lambda a: (no_leader_has(a, call=False), calls(a, "M10 讲怎么用"))), "naming M1") , "M10 is not M1"
    assert problems(no_leader_has) == []

def test_a_slot_that_says_no_leader_has_its_point_still_counts_toward_the_slot_cap():
    assert problems(no_leader_has) == []
    def crowded(a):
        no_leader_has(a)
        part(a, "M1")["layouts"][0]["slots"].append({"id": "A2", "role": "benefit", "box": box(5), "budget": 3, "no_leader_has": "没有领先者讲这个"})
        add_line(a, "M1", "A2", "好冲泡", point="contents")
    assert only(problems(crowded), "M1 layout A: 2 slots; the largest slot count of any single analysed leader here is 1")

# ---- gap 3: boxes ---------------------------------------------------------------------------------------------------------------------------

def test_two_slots_whose_boxes_intersect_fail_naming_both_and_a_shared_edge_or_a_sliver_passes():
    def at(y, h=0.02):
        def edit(a):
            two_slots(a)
            slot(a, "M1", "A1").update(box=[0.05, 0.0, 0.9, 0.49]); slot(a, "M1", "A2").update(box=[0.05, y, 0.9, h])
        return edit
    found = problems(at(0.40))
    assert only(found, "M1 layout A: slots A1 and A2 overlap"), found
    assert problems(at(0.49)) == [], problems(at(0.49))                              # a shared edge is not an overlap
    assert problems(at(0.4895)) == []                                                # a sliver under half a percent of the image is not either

def test_a_main_image_layout_records_the_packs_box_and_no_slot_overlaps_it():
    assert only(problems(lambda a: part(a, "M1")["layouts"][0].pop("pack")), "M1 layout A: lacks its pack box")
    assert only(problems(lambda a: part(a, "M1")["layouts"][0].update(pack=[0.25, 0.52, 0.5])), "M1 layout A: its pack box needs [x, y, w, h]")
    over = lambda a: slot(a, "M1", "A1").update(box=[0.05, 0.3, 0.9, 0.4])
    assert only(problems(over), "M1 layout A: slot A1 overlaps the pack box")
    assert problems(lambda a: slot(a, "M1", "A1").update(box=[0.05, 0.0, 0.9, 0.52])) == []          # touching the pack's top edge is not overlapping it

def test_a_detail_screen_layout_needs_no_pack_box_but_one_it_records_is_tested():
    assert only(problems(lambda a: part(a, "D1")["layouts"][0].update(pack=[0.0, 0.0, 0.5, 0.5])), "D1 layout A: slot A1 overlaps the pack box")
    assert problems(lambda a: part(a, "D1")["layouts"][0].pop("pack")) == []

def test_slots_listed_out_of_reading_order_fail_and_boxes_in_one_row_read_left_to_right():
    def reversed_rows(a):
        two_slots(a); slot(a, "M1", "A1").update(box=[0.05, 0.25, 0.9, 0.24]); slot(a, "M1", "A2").update(box=[0.05, 0.0, 0.9, 0.24])
    found = problems(reversed_rows)
    assert only(found, "M1 layout A: the slots are listed out of reading order; top to bottom, then left to right, they come out as A2, A1"), found
    def one_row(a, left_first):
        two_slots(a)
        left, right = [0.05, 0.0, 0.4, 0.4], [0.5, 0.05, 0.4, 0.4]                  # the two spans overlap vertically: one row, so the left one reads first
        slot(a, "M1", "A1").update(box=left if left_first else right); slot(a, "M1", "A2").update(box=right if left_first else left)
    assert only(problems(lambda a: one_row(a, False)), "out of reading order"), "right before left"
    assert problems(lambda a: one_row(a, True)) == []

def test_a_layout_records_the_leader_it_follows_and_that_leader_must_have_slots_recorded_at_the_position():
    assert only(problems(lambda a: part(a, "M1")["layouts"][0].pop("arrangement")), "M1 layout A: lacks `arrangement`")
    assert only(problems(lambda a: part(a, "M1")["layouts"][0].update(arrangement={"item_id": "111"})), "M1 layout A: lacks `arrangement`")
    found = problems(lambda a: part(a, "M1")["layouts"][0].update(arrangement={"item_id": "333", "how": HOW}))
    assert only(found, "M1 layout A: arrangement follows listing 333, which has no slots recorded at this position"), found
    unrecorded = lambda a: part(a, "M2")["layouts"][0].update(arrangement={"item_id": "222", "how": HOW})          # listing 222 has no words recorded at image 2
    assert only(problems(unrecorded), "M2 layout A: arrangement follows listing 222, which has no slots recorded at this position")
    assert only(problems(lambda a: part(a, "D3")["layouts"][0].pop("arrangement", None)), "lacks `arrangement`") == [], "a position no leader has follows no leader"

def one_template(a, pids, leaders_differ=True):
    """The one slot of each position in `pids` sits in the same cell of a three by three grid (and the pack too); the leaders' images at M1 and M3 (and D1) are
    arranged in other cells, or all alike."""
    for pid in pids:
        slot(a, pid, "A1").update(box=[0.05, 0.0, 0.9, 0.49])
    if leaders_differ:
        leader(a, "M1", "111")["slots"][0]["box"] = [0.0, 0.7, 0.3, 0.1]
        leader(a, "M3", "111")["slots"][0]["box"] = [0.7, 0.0, 0.3, 0.1]

def test_three_main_images_sharing_one_layout_template_while_the_leaders_they_follow_differ_are_all_refused():
    assert only(problems(), "share one layout template") == [], "the stand-in lays its positions out differently"
    found = problems(lambda a: one_template(a, ("M1", "M2", "M3")))
    for pid in ("M1", "M2", "M3"):
        assert only(found, f"{pid} layout A: 3 main images share one layout template while the leader images they follow do not"), (pid, found)
    assert only(found, "M4 layout A", "share one layout template") == [] and only(found, "M5 layout A", "share one layout template") == []
    assert only(problems(lambda a: one_template(a, ("M1", "M2", "M3"), False)), "share one layout template") == []      # the leaders share one arrangement too
    assert only(problems(lambda a: one_template(a, ("M1", "M2"))), "share one layout template") == []                      # only two share it

def test_detail_screens_are_judged_for_a_shared_template_apart_from_main_images():
    def shared(a):                                                           # three screens that follow a leader carry one template; the leader of D1 arranges its screen otherwise
        for pid in ("D1", "D2", "D4"):
            slot(a, pid, "A1").update(box=[0.05, 0.0, 0.9, 0.49])
        leader(a, "D1", "111")["slots"][0]["box"] = [0.0, 0.7, 0.3, 0.1]
    found = problems(shared)
    assert only(found, "D1 layout A: 3 detail screens share one layout template while the leader images they follow do not"), found
    assert only(found, "M1 layout A", "share one layout template") == [], "the main images are judged apart"

# ---- gap 4: a review that concedes cannot say true --------------------------------------------------------------------------------------------

def test_a_review_marked_true_while_theirs_has_lists_anything_fails_and_a_review_with_an_empty_list_passes():
    found = problems(lambda a: line(a, "M3")["review"].update(theirs_has=["写了澳洲牧场的名字"]))
    assert only(found, "M3 line M3.1: its review says ours is at least as strong but `theirs_has` lists what the leader line gives that ours does not: 写了澳洲牧场的名字"), found
    assert problems(lambda a: line(a, "M3")["review"].update(theirs_has=[])) == []

def test_a_review_with_no_theirs_has_list_fails():
    assert only(problems(lambda a: line(a, "M3")["review"].pop("theirs_has")), "M3 line M3.1: its review lacks `theirs_has`")
    assert only(problems(lambda a: line(a, "M3")["review"].update(theirs_has="写了产地")), "M3 line M3.1: its review lacks `theirs_has`"), "a list, not a string"
    assert only(problems(lambda a: line(a, "M3")["review"].update(at_least_as_strong=False, reason="领先者写了产地", theirs_has=["产地"])),
                "the review says ours does not give as much reason to click as the leader line")

def test_a_reason_that_concedes_the_leader_line_cannot_carry_true():
    for phrase in ("it is stronger", "not stronger", "we have none", "its information is richer"):
        found = problems(lambda a: line(a, "M2")["review"].update(reason=f"its scene is more vivid, {phrase}"))
        assert only(found, "M2 line M2.1: its review says ours is at least as strong but its reason concedes the leader line", repr(phrase)), (phrase, found)
    for phrase in ("它更强", "我们没有", "它的信息更丰富"):
        found = problems(lambda a: line(a, "D1")["review"].update(reason=f"领先者写得具体，{phrase}"))
        assert only(found, "D1 line D1.1: its review says ours is at least as strong but its reason concedes"), (phrase, found)
    assert problems(lambda a: line(a, "M2")["review"].update(reason="the leader only says the report exists; ours carries its number")) == []

def test_a_concession_does_not_fail_a_review_that_already_says_no_and_never_touches_our_page_copy():
    assert only(problems(lambda a: line(a, "M2")["review"].update(reason="it is stronger")), "concedes"), "a true review is refused for its concession"
    found = problems(lambda a: line(a, "M2")["review"].update(at_least_as_strong=False, reason="it is stronger", theirs_has=["报告"]))
    assert only(found, "the review says ours does not give as much reason to click"), found
    assert only(found, "concedes") == [], "a no is already refused for its own reason"
    assert only(problems(lambda a: line(a, "M2").update(text="we have none of it")), "concedes") == [], "the phrases are matched in a review's reason, never in a line of the page"

# ---- gap 5: the order is the leaders' order --------------------------------------------------------------------------------------------------------

def test_an_entry_with_an_image_and_no_screen_number_fails_and_so_does_a_screen_beyond_the_listings_content_screens():
    assert only(problems(lambda a: leader(a, "M1", "111").pop("screen")), "M1 leader for listing 111: lacks its screen")
    assert only(problems(lambda a: leader(a, "M2", "222").pop("screen")), "M2 leader for listing 222: lacks its screen"), "an image whose words were not recorded still has a number"
    assert only(problems(lambda a: leader(a, "M1", "111").update(screen=6)), "M1 leader for listing 111: screen 6 is beyond the 5 content screens listing 111 records")
    assert only(problems(lambda a: leader(a, "D1", "111").update(screen=0)), "D1 leader for listing 111: lacks its screen")

def test_a_studied_listing_records_its_set_apart_screens_and_its_content_screen_counts():
    def lacks(a): a["comparison"]["listings"][0].pop("screens")
    assert only(problems(lacks), "comparison listing 111: lacks its set-apart screens and content-screen counts")
    assert only(problems(lambda a: a["comparison"]["listings"][1]["screens"]["detail"].update(content=0)), "comparison listing 222: lacks its set-apart screens")
    assert problems(lambda a: a["comparison"]["listings"][1]["screens"]["main"].update(set_apart=[1, 2])) == []

def late_first_screen(a, screen=5):
    """D1 comes ahead of D2 and the leaders put D1's job on their fifth of ten content screens (D2's is their third)."""
    leader(a, "D1", "111")["screen"] = screen

def test_a_detail_screen_the_leaders_place_earlier_than_a_screen_ahead_of_it_fails_unless_a_call_names_it():
    found = problems(late_first_screen)
    assert only(found, "D2: the leaders put this job at 0.30 of their pages, before D1 (ahead of it in ours, at 0.50); take the leaders' order, or give a line in 我们的取舍"), found
    calls_it = lambda a: (late_first_screen(a), calls(a, "D2 排在原料信任屏后面：这一屏回答买家上班怎么喝，原页还没有回答，先放这里。"))
    assert only(problems(calls_it), "the leaders put this job") == []
    assert only(problems(lambda a: (late_first_screen(a), calls(a, "D20 别的屏"))), "D2: the leaders put this job"), "D20 is not D2"
    assert only(problems(lambda a: late_first_screen(a, 4)), "the leaders put this job") == [], "0.40 against 0.30 is within the tolerance"
    assert only(problems(lambda a: late_first_screen(a, 9)), "D4: the leaders put this job"), "a screen after the outlier is judged against the highest place ahead of it"

def test_the_leaders_place_of_a_position_is_the_median_of_its_entries():
    def spread(a):                                                           # M1's two leaders put it on screen 1 and screen 5 of five: the median is 0.60; M2's are 0.40
        leader(a, "M1", "222")["screen"] = 5
    found = problems(spread)
    assert only(found, "M2: the leaders put this job at 0.40 of their pages, before M1 (ahead of it in ours, at 0.60)"), found

def test_main_images_are_ordered_apart_from_detail_screens_and_each_kind_among_itself():
    found = problems(lambda a: (leader(a, "M1", "111").update(screen=5), leader(a, "M1", "222").update(screen=5)))
    assert only(found, "M2: the leaders put this job at 0.40 of their pages, before M1"), found
    assert only(found, "D2: the leaders put this job") == [] and only(found, "D1: the leaders put this job") == []
    assert only(problems(), "the leaders put this job") == [], "main image 5 sits last among the main images and detail screen 1 first among the screens: not compared"

def test_a_position_with_no_leader_screen_takes_no_place_and_is_never_refused_for_it():
    assert only(problems(late_first_screen), "D2: the leaders put this job"), "the order is judged where there are places"
    assert only(problems(late_first_screen), "D3: the leaders put this job") == []        # D3 has no leader screen

# ---- gap 6: two lines of one image do not make the same kind of claim ----------------------------------------------------------------------------

def test_two_lines_of_one_layout_with_the_same_point_fail_naming_both_and_different_points_pass():
    found = problems(lambda a: two_slots(a, point="amount"))
    assert only(found, "M1 layout A: lines M1.1 and M1.2 make the same point (用量或规格)"), found
    assert problems(lambda a: two_slots(a, point="contents")) == []
    assert only(problems(lambda a: two_slots(a, point="result:hair", second_point="result:hair")), "M1 layout A: lines M1.1 and M1.2 make the same point") == [], "M1.1 is an amount line"

def test_two_result_lines_on_different_areas_are_not_the_same_point():
    def two_results(a, area):
        two_slots(a, point=f"result:{area[1]}")
        leader(a, "M1", "222")["slots"][0]["point"] = f"result:{area[0]}"; line(a, "M1")["point"] = f"result:{area[0]}"
    found = problems(lambda a: two_results(a, ("hair", "hair")))
    assert only(found, "M1 layout A: lines M1.1 and M1.2 make the same point (效果或结果：hair)"), found
    assert problems(lambda a: two_results(a, ("hair", "joint"))) == []

def test_the_same_point_on_two_different_layouts_of_one_position_is_not_a_repeat():
    def variants(a):
        m = part(a, "M3")
        m["layouts"] = [layout("A", ("benefit", 6, ("111", "s2")), trade_off="大字", arrangement=("111", HOW), uses=[("222", GOODS)]),
                        layout("B", ("benefit", 6, ("111", "s2")), trade_off="小字", arrangement=("111", HOW), uses=[("222", GOODS)])]
        add_line(a, "M3", "B1", "原料来自澳洲", "B", point="origin", against={"item_id": "111", "text": "澳洲牧场直供"}, review=dict(line(a, "M3")["review"]))
    assert only(problems(variants), "make the same point") == []
    assert only(problems(lambda a: (variants(a), add_line(a, "M3", "A1", "产自澳洲", point="origin"))), "M3 layout A: lines M3.1 and M3.3 make the same point (产地或来源)")
