"""Issue 32: a proof word is allowed in a line that also says what the buyer gets. A copy line with a paperwork marker is tied to a result when its point is a selling kind
(a result, how to use, price or offer) and it records `gets`: the words of its own text, word for word, that say what the buyer gets (no marker, no overlap with a marker, at least two
letters or Chinese characters). A tied line is accepted in a headline slot, needs no `supports`, may be named by another line's `supports`, and does not count toward "every
line is paperwork". Proof on its own is refused as before. Stand-in data only (tests/tmall_fixture_advice.py). Each test opens with the behaviour it pins, so each fails on the
code before the change."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_tmall_advice_selling_points import say, paperwork_second_line, problems, line, leader, slot, only, HEADLINE_REFUSAL, UNSUPPORTED    # the issue 31 helpers
import tmall_advice as adv

TIED = "50+项临床研究证实 肌肤更光滑"
GETS = "肌肤更光滑"
PROOF_ONLY = "50+项临床研究"
RESULT = "result:皮肤状态"

def tied_headline(text=TIED, gets=GETS, point=RESULT, **extra):
    """Main image 1's headline line says `text` with the point given on the line and on the leader slot it takes (the point-equality rule holds it to that slot)."""
    def edit(a):
        say(text, point=point, **({"gets": gets} if gets is not None else {}), **extra)(a)
        leader(a, "M1", "222")["slots"][0]["point"] = point
    return edit

# ---- the owner's two lines, word for word -------------------------------------------------------------------------------------------------------------

def test_a_study_count_tied_to_a_result_passes_as_a_headline():
    assert problems(tied_headline()) == [], problems(tied_headline())

def test_a_study_count_alone_is_still_refused_as_a_headline_with_and_without_a_gets():
    assert only(problems(say(PROOF_ONLY)), "M1 line M1.1", HEADLINE_REFUSAL)
    assert only(problems(tied_headline(PROOF_ONLY, gets=None)), "M1 line M1.1", HEADLINE_REFUSAL)
    assert only(problems(tied_headline(PROOF_ONLY, gets="临床研究")), "M1 line M1.1", HEADLINE_REFUSAL), "a gets that is the proof itself is no result"
    assert only(problems(tied_headline(PROOF_ONLY, gets="50+")), "M1 line M1.1", HEADLINE_REFUSAL)

# ---- what makes a line tied ----------------------------------------------------------------------------------------------------------------------------

def test_a_tied_line_without_a_gets_or_with_a_gets_that_fails_is_refused_as_a_headline():
    for gets in (None, "肌肤更光亮", "50+", "!!", "好", "临床研究证实", "研究证实", "50+项临床研究证实 肌肤更光滑"):
        assert only(problems(tied_headline(gets=gets)), "M1 line M1.1", HEADLINE_REFUSAL), gets

def test_a_gets_that_overlaps_a_marker_inside_the_text_is_refused_though_each_word_is_in_the_text():
    assert only(problems(tied_headline("原料有50+项临床研究 肌肤更光滑", gets="项临床研究")), HEADLINE_REFUSAL)
    assert only(problems(tied_headline("原料有50+项临床研究 肌肤更光滑", gets="项临床研")), HEADLINE_REFUSAL), "it sits inside the marker's words"
    assert problems(tied_headline("原料有50+项临床研究 肌肤更光滑", gets="肌肤更光滑")) == []

def test_a_tied_line_whose_point_is_not_a_selling_kind_is_refused_as_a_headline():
    for point in ("proof", "reputation", "origin", "contents", "amount", "what_it_is", "left_out"):
        assert only(problems(tied_headline(point=point)), "M1 line M1.1", HEADLINE_REFUSAL), point

def test_the_other_selling_kinds_tie_a_line_too():
    for point in ("result:睡眠", "how_to_use", "price", "offer"):
        assert problems(tied_headline(point=point)) == [], point

# ---- what a tied line may do elsewhere -----------------------------------------------------------------------------------------------------------------

def tied_benefit(text=TIED, gets=GETS, point=RESULT, **extra):
    def edit(a):
        paperwork_second_line(text=text, point=point, **({"gets": gets} if gets is not None else {}), **extra)(a)
        slot(a, "M1", "A2")["budget"] = len("".join(text.split()))
        e = leader(a, "M1", "111")
        e["slots"][1].update(point=point, text=text)
        e["text"] = f"{e['text'].split(' / ')[0]} / {text}"
        ln = line(a, "M1", 1)
        ln["against"]["text"] = text
    return edit

def test_a_tied_line_in_a_benefit_slot_needs_no_supports_and_an_untied_one_still_does():
    assert problems(tied_benefit()) == [], problems(tied_benefit())
    assert only(problems(tied_benefit(gets=None)), "M1 line M1.2", UNSUPPORTED, "`supports`")
    assert only(problems(tied_benefit(point="proof")), "M1 line M1.2", UNSUPPORTED, "`supports`")
    assert problems(tied_benefit(gets=None, supports="A1")) == []

def test_an_untied_paperwork_line_may_name_a_tied_lines_slot_in_supports():
    def edit(a):
        paperwork_second_line(supports="A1")(a)
        leader(a, "M1", "222")["slots"][0]["point"] = RESULT
        leader(a, "M1", "222")["slots"][0]["text"] = TIED
        leader(a, "M1", "222")["text"] = TIED + " / 好冲泡"
        slot(a, "M1", "A1")["budget"] = len("".join(TIED.split()))
        ln = line(a, "M1")
        ln["against"]["text"] = TIED
        ln["source_quote"][0]["text"] = TIED
        ln.update(text=TIED, point=RESULT, gets=GETS)
    assert problems(edit) == [], problems(edit)

def test_a_layout_of_one_tied_line_is_not_every_line_paperwork_and_a_layout_of_untied_lines_still_is():
    def benefit_only(a):
        tied_headline()(a)
        slot(a, "M1", "A1")["role"] = "benefit"
        leader(a, "M1", "222")["slots"][0]["role"] = "benefit"
    assert only(problems(benefit_only), "every line is paperwork") == [], problems(benefit_only)
    def untied(a):
        benefit_only(a)
        line(a, "M1").pop("gets")
    assert only(problems(untied), "M1 layout A: every line is paperwork"), problems(untied)

# ---- gets is a check on the line --------------------------------------------------------------------------------------------------------------------

def test_a_gets_on_a_line_with_no_marker_is_checked_the_same_way_word_for_word_and_without_a_marker():
    ok = problems(say("一勺搞定全天营养", point="amount", gets="全天营养"))
    assert ok == [], ok
    found = problems(say("一勺搞定全天营养", point="amount", gets="整天营养"))
    assert only(found, "M1 line M1.1", "`gets`", "not word for word"), found
    assert only(problems(say("一勺搞定全天营养", point="amount", gets="搞定")), "`gets`") == [], "a line with no marker may record a gets within its text"

def test_a_refused_headline_with_a_gets_says_which_part_fails():
    wrong_point = problems(tied_headline(point="proof"))
    assert only(wrong_point, HEADLINE_REFUSAL, "its point", "proof"), wrong_point
    bad_words = problems(tied_headline(gets="肌肤更光亮"))
    assert only(bad_words, HEADLINE_REFUSAL, "`gets`", "not word for word"), bad_words
    marker = problems(tied_headline(gets="临床研究证实"))
    assert only(marker, HEADLINE_REFUSAL, "`gets`", "paperwork"), marker
    short = problems(tied_headline(gets="好"))
    assert only(short, HEADLINE_REFUSAL, "`gets`", "two letters"), short

def test_the_selling_kinds_and_the_marker_list_are_fixed_and_generic():
    assert set(getattr(adv, "SELLING_POINTS", ())) == {"result", "how_to_use", "price", "offer"}
    assert set(adv.SELLING_POINTS) <= set(adv.POINTS)
    assert "临床研究" in adv.PAPERWORK and len(adv.PAPERWORK) == 17, "no marker is added or removed"
