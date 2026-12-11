"""Issue 34: every line whose slot takes a leader slot is held to that leader line's wording: no longer than it (unless `longer_because` says what more it sells), no filler word
(or doubled form) the leader line lacks, two parallel halves where the leader line is two, the leader's terms recorded in the review (`terms`) and held word for word or to a term a
studied listing's own words use, and no wording concession in a review marked true. Stand-in data only (tests/tmall_fixture_advice.py); the three pairs of the issue are here word for word."""
import copy, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import pytest
import tmall_advice as adv, tmall_rules
from tmall_fixture_advice import good_advice, good_sheet, good_evidence, layout, leaders, absent

RULES = tmall_rules.load()
EVIDENCE = good_evidence()
POINTER = "(issue 34)"

def problems(edit=None):
    a = good_advice()
    if edit: edit(a)
    return adv.check(a, good_sheet(), RULES, EVIDENCE)

def wording(found): return [x for x in found if x.endswith(POINTER)]
def of_line(found, n): return [x for x in found if x.startswith(f"D5 line D5.{n}:")]
def saying(found, *words): return [x for x in found if all(w in x for w in words)]

def wording_screen(a, rows, line_extra=None):
    """Detail screen 5 becomes a screen of one slot per row, each taking the matching slot of listing 111's image. A row is (our slot role, the leader slot's words, our words, our point,
    terms): terms are (theirs, ours) pairs, or None for a review with no `terms`. The leader slot is budgeted at its own length, as the check requires."""
    d = next(d for d in a["detail_screens"] if d["id"] == "D5")
    template = d["copy"][0]
    d["leaders"] = leaders(("111", [(role, theirs, point) for role, theirs, _, point, _ in rows], "fact", "mechanism")) + [absent("222")]
    for e in d["leaders"]:
        if "ref" in e: e["screen"] = 8
    d["layouts"] = [layout("A", *[(role, adv._chars(theirs), ("111", f"s{n}")) for n, (role, theirs, _, _, _) in enumerate(rows, 1)], arrangement=("111", "照这家的排法"), pack=False)]
    d["copy"] = []
    for n, (role, theirs, ours, point, terms) in enumerate(rows, 1):
        ln = copy.deepcopy(template)
        ln.update(id=f"D5.{n}", text=ours, slot=f"A{n}", point=point, against={"item_id": "111", "text": theirs}, **(line_extra or {}))
        ln["review"] = {"at_least_as_strong": True, "theirs_has": [], "reason": "领先者写得更泛，我们的句子不弱于它",
                        **({"terms": [{"theirs": t, "ours": o} for t, o in terms]} if terms is not None else {})}
        d["copy"].append(ln)

def one(role, theirs, ours, terms, point="what_it_is"):
    return [(role, theirs, ours, point, terms)]

# ---- the three pairs of the issue, word for word -----------------------------------------------------------------------------------------

LEADER_ROWS = [("headline", "适用人群", "what_it_is"), ("benefit", "加班熬夜追剧 肤色暗沉无光", "result:肤色"), ("benefit", "轻运动爱好者 骨骼关节酸痛", "result:关节")]
LOOSE = [("headline", "适用人群", "适合谁喝", "what_it_is", [("适用人群", "适合谁喝")]),
         ("benefit", "加班熬夜追剧 肤色暗沉无光", "常加班熬夜 脸色总是暗暗的", "result:肤色", [("肤色暗沉", "脸色")]),
         ("benefit", "轻运动爱好者 骨骼关节酸痛", "常运动爱走路 想护关节", "result:关节", [("关节酸痛", "护关节")])]
HELD = [("headline", "适用人群", "适用人群", "what_it_is", [("适用人群", "适用人群")]),
        ("benefit", "加班熬夜追剧 肤色暗沉无光", "常加班熬夜 肤色暗沉", "result:肤色", [("肤色暗沉", "肤色暗沉")]),
        ("benefit", "轻运动爱好者 骨骼关节酸痛", "常爱走路 关节酸痛", "result:关节", [("关节酸痛", "关节酸痛")])]

def test_the_three_loose_pairs_are_each_refused_for_what_is_looser_than_the_leader_line():
    found = wording(problems(lambda a: wording_screen(a, LOOSE)))
    first, second, third = of_line(found, 1), of_line(found, 2), of_line(found, 3)
    assert len(first) == 1 and saying(first, "适合谁喝", "适用人群"), first                              # terms only: 适合谁喝 is not a term any studied listing uses
    assert len(second) == 3, second
    assert saying(second, "filler", "总是", "暗暗的"), second
    assert saying(second, "5+7", "6+6"), second
    assert saying(second, "脸色", "肤色暗沉"), second
    assert len(third) == 2, third
    assert saying(third, "6+4", "6+6"), third
    assert saying(third, "护关节", "关节酸痛"), third

def test_rewrites_held_to_the_leader_lines_pass_with_no_problems():
    assert problems(lambda a: wording_screen(a, HELD)) == []

# ---- length ----------------------------------------------------------------------------------------------------------------------------

def longer(extra=None):
    return problems(lambda a: wording_screen(a, one("headline", "适用人群", "适用人群们", [("适用人群", "适用人群")]), extra))

def test_a_line_one_character_longer_than_its_leader_line_fails_unless_it_records_what_more_it_sells():
    assert saying(wording(longer()), "5 characters", "4"), longer()
    assert saying(wording(longer({"longer_because": "多讲了一类买家"})), "5 characters") == []
    for empty in ("", "  ", None):
        assert saying(wording(longer({"longer_because": empty})), "longer_because"), empty

def test_the_slot_budget_is_still_held_when_a_longer_line_records_why_it_is_longer():
    assert any("its slot A1 holds at most 4" in x for x in longer({"longer_because": "多讲了一类买家"}))

def test_a_line_as_long_as_its_leader_line_needs_no_longer_because_and_whitespace_is_not_counted():
    assert wording(problems(lambda a: wording_screen(a, one("headline", "适用人群", "适 用 人 群", [("适用人群", "适用人群")])))) == []

# ---- filler ----------------------------------------------------------------------------------------------------------------------------

def filler(theirs, ours):
    return saying(wording(problems(lambda a: wording_screen(a, one("headline", theirs, ours, [("保持", "保持")])))), "filler")

def test_a_filler_word_the_leader_line_also_carries_passes_and_one_it_lacks_fails():
    assert filler("一直保持好状态", "一直保持好心情") == []
    found = filler("时刻保持好状态", "一直保持好心情")
    assert len(found) == 1 and "一直" in found[0], found

@pytest.mark.parametrize("word", ["总是", "一直", "真的", "超级", "特别", "非常", "其实", "简直", "好像", "有点"])
def test_every_word_of_the_fixed_filler_list_is_refused_when_the_leader_line_lacks_it(word):
    found = filler("时刻保持好状态", f"{word}保持好心情")
    assert len(found) == 1 and word in found[0], found

def test_a_doubled_character_before_de_is_filler_unless_the_leader_line_has_a_doubled_form_too():
    found = filler("保持脸色透亮", "保持脸色暗暗的")
    assert len(found) == 1 and "暗暗的" in found[0], found
    assert filler("保持脸色亮亮的", "保持脸色暗暗的") == []                       # a doubled form for a doubled form
    assert saying(filler("保持脸色透亮", "保持慢慢地变好"), "慢慢地"), "a doubled character before 地 counts too"

def test_a_sentence_final_particle_counts_at_the_end_of_a_half_and_not_in_the_middle():
    assert filler("保持好了还想保持", "保持好吧还想保持") == []                     # 吧 is mid-half
    found = filler("保持好了 再保持", "保持好了吧 再保持")
    assert len(found) == 1 and "吧" in found[0], found                          # 吧 ends the first half
    assert len(filler("保持好状态", "保持好状态哦")) == 1                         # 哦 ends the line
    assert filler("保持好状态哦", "保持好状态哦") == []                           # the leader line ends with it too

# ---- two halves ------------------------------------------------------------------------------------------------------------------------

def halves(theirs, ours):
    return saying(wording(problems(lambda a: wording_screen(a, one("headline", theirs, ours, [("保持", "保持")])))), "halves")

def test_where_the_leader_line_is_two_parallel_halves_ours_must_be_two_halves_differing_by_at_most_one():
    assert halves("保持好状态 保持好心情", "保持好状态 保持好心情") == []
    assert halves("保持好状态 保持好心情", "保持好状态 保持好心") == []                 # 5+4 against 5+5: one apart
    found = halves("保持好状态 保持好心情", "保持好状态保持好心情")
    assert len(found) == 1 and "5+5" in found[0] and "ours 10" in found[0], found

def test_a_line_with_three_halves_or_halves_two_apart_is_refused_against_parallel_halves():
    assert halves("保持好状态 保持好心情", "保持 好状态 保持好心") != []
    assert halves("保持好状态 保持好心情", "保持好 保持好心情") != []

def test_halves_split_at_whitespace_and_at_the_separators():
    for sep in ("、", "，", ",", "/", "|", "｜", "·", " "):
        assert halves(f"保持好状态{sep}保持好心情", f"保持好状态{sep}保持好心情") == [], sep

def test_a_leader_line_whose_halves_differ_by_more_than_one_puts_no_shape_rule_on_ours():
    assert halves("保持 好状态保持好", "保持好状态保持好") == []
    assert halves("保持 好状态保持好", "保持 好状 态保持好") == []

# ---- terms -----------------------------------------------------------------------------------------------------------------------------

def terms_problems(rows):
    return saying(wording(problems(lambda a: wording_screen(a, rows))), "terms")

def test_a_review_on_a_headline_or_benefit_slot_with_no_terms_or_an_empty_list_fails():
    for role in ("headline", "benefit"):
        assert terms_problems(one(role, "保持好状态", "保持好心情", None)), role
        assert terms_problems(one(role, "保持好状态", "保持好心情", [])), role

def test_terms_are_optional_on_a_badge_and_a_product_name_slot_and_still_checked_when_given():
    for role in ("badge", "product_name"):
        assert terms_problems(one(role, "保持好状态", "保持好心情", None)) == [], role
        assert terms_problems(one(role, "保持好状态", "保持好心情", [("保持", "保持")])) == [], role
        assert terms_problems(one(role, "保持好状态", "保持好心情", [("状态", "心情")])) != [], role

def test_a_theirs_that_is_not_in_the_leader_words_and_an_ours_that_is_not_in_our_words_fail():
    found = terms_problems(one("headline", "保持好状态", "保持好心情", [("坚持", "保持")]))
    assert len(found) == 1 and "坚持" in found[0], found
    found = terms_problems(one("headline", "保持好状态", "保持好心情", [("保持", "坚持")]))
    assert len(found) == 1 and "坚持" in found[0], found

def test_a_term_needs_at_least_two_letters_or_chinese_characters_and_a_well_formed_entry():
    assert terms_problems(one("headline", "保持好状态", "保持好心情", [("保", "保")]))
    assert terms_problems(one("headline", "保持5好状态", "保持5好心情", [("5", "5")]))
    for bad in ([{"theirs": "保持"}], ["保持"], "保持"):
        a = good_advice(); wording_screen(a, one("headline", "保持好状态", "保持好心情", [("保持", "保持")]))
        next(d for d in a["detail_screens"] if d["id"] == "D5")["copy"][0]["review"]["terms"] = bad
        assert saying(wording(adv.check(a, good_sheet(), RULES, EVIDENCE)), "terms"), bad

def test_ours_may_differ_from_theirs_only_when_a_studied_listing_uses_it_in_its_own_recorded_words():
    assert terms_problems(one("headline", "保持好状态", "早晨保持好心情", [("保持", "保持")])) == []
    found = terms_problems(one("headline", "保持好状态", "早晨保持好心情", [("状态", "心情")]))
    assert len(found) == 1 and "心情" in found[0] and "状态" in found[0], found
    assert terms_problems(one("headline", "保持好状态", "早晨保持好心情", [("状态", "早晨")])) == [], "早晨 is in listing 111's recorded words on screen M4"

# ---- the review compares wording -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("phrase", ["换成口语", "改成口语", "更口语", "没有它工整", "不如它紧凑", "不如它规范", "more colloquial", "less standard", "looser"])
def test_a_review_marked_true_whose_reason_concedes_on_wording_fails(phrase):
    def concede(a): next(p for p in a["main_images"] if p["id"] == "M1")["copy"][0]["review"]["reason"] = f"我们这句{phrase}，但事实更多"
    found = problems(concede)
    assert any("concedes the leader line" in x and phrase.lower() in x for x in found), found

def test_the_issue_18_to_33_conceding_phrases_still_hold():
    assert all(p in adv.CONCEDING for p in ("it is stronger", "不如它", "它更强", "我们没有"))

# ---- what the rules do not touch -----------------------------------------------------------------------------------------------------

def test_a_line_whose_slot_takes_no_leader_slot_is_held_to_no_wording():
    from test_tmall_advice_follow import free_position
    def loose(a):
        free_position(a, "M3")
        ln = next(p for p in a["main_images"] if p["id"] == "M3")["copy"][0]
        ln.pop("against"); ln.pop("review"); ln["text"] = "总是暗暗的一直真的好啦"
        ln["source_quote"] = [{"ref": "KB-WEB", "text": "Sourced from pasture-fed Australian herds."}]
    assert wording(problems(loose)) == []

def test_longer_because_and_terms_stay_in_the_advice_file_and_out_of_the_plan():
    a = good_advice()
    next(p for p in a["main_images"] if p["id"] == "M1")["copy"][0]["longer_because"] = "多讲了一类买家"
    plan = json.dumps(adv.build_plan(a, good_sheet()), ensure_ascii=False)
    assert "longer_because" not in plan and "terms" not in plan and "多讲了一类买家" not in plan
