"""Issue 35: a count written in the advice file's text matches the entry's own record, and a current screen that two or more studied leaders do is not deleted over a worry."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import pytest
import tmall_advice as adv, tmall_rules
from tmall_fixture_advice import good_advice, good_sheet, good_catalog, good_evidence, pointer, settle_terms

RULES = tmall_rules.load()
ITEMS = ["111", "222"] + [str(i) for i in range(3, 10)]            # nine studied listings; the stand-in knowledge base knows 111 and 222, the rest are added here
EVIDENCE = {**adv.load_evidence("".join(f"## Listing {i}\n" for i in ITEMS), good_catalog()), "brand_dir": good_evidence()["brand_dir"]}

def ref(item_id): return {"brand": f"Brand{item_id}", "item_id": item_id, "ref": "KB-IMG-A1"}

def nine(a):
    """The stand-in advice file with nine studied listings (as the knowledge base's real comparisons have): the seven new ones have no image at any position."""
    a["comparison"]["listings"] = [{"brand": f"Brand{i}", "item_id": i, "captured": "2026-11-02", "screens": {"main": {"set_apart": [], "content": 5}, "detail": {"set_apart": [1], "content": 10}}}
                                   for i in ITEMS]
    a["comparison"]["coverage"]["listings"] = 9
    next(g for g in a["gaps"] if g["kind"] == "learn")["claim_count"] = {"n": 2, "of": 9}
    for r in a["comparison"]["rows"]:
        r["cells"] = [{"item_id": i, "not_recorded": True} for i in ITEMS]
    for m in a["main_images"] + a["detail_screens"]:
        if not any(e.get("no_leader") for e in m["leaders"]):
            m["leaders"] += [{"brand": f"Brand{i}", "item_id": i, "none_here": "这家没有这张图"} for i in ITEMS[2:]]

def problems(edit=None, many=True):
    a = good_advice()
    if many: nine(a)
    if edit: edit(a)
    return adv.check(settle_terms(a), good_sheet(), RULES, EVIDENCE if many else good_evidence())

def add_call(a, text, **extra): a["calls"].append({"text": text, **extra})

THREE = [ref("111"), ref("222"), ref("3")]

def test_the_nine_listing_stand_in_passes_the_check():
    assert problems() == []

def test_a_call_that_writes_zero_of_nine_beside_a_record_of_three_of_nine_is_refused_naming_both_numbers():
    found = problems(lambda a: add_call(a, "读过的九款领先者没有一款放（0／9）", claim_count={"n": 3, "of": 9}, evidence=THREE))
    assert any("call 3" in x and "0" in x and "3 of 9" in x for x in found), found

def test_the_same_call_with_the_count_corrected_to_three_of_nine_passes_the_count_rule():
    assert problems(lambda a: add_call(a, "读过的九款领先者有三款放（3／9）", claim_count={"n": 3, "of": 9}, evidence=THREE)) == []
    found = problems(lambda a: add_call(a, "读过的九款领先者里 3／8 款放", claim_count={"n": 3, "of": 9}, evidence=THREE))
    assert any("call 3" in x and "a total of 8" in x and "3 of 9" in x for x in found), found      # the denominator is held to the record too

def test_a_text_with_no_claim_count_is_held_to_its_evidence_listings_and_the_studied_count():
    one = [ref("111")]
    assert problems(lambda a: add_call(a, "领先者里 1／9 放了检测报告", evidence=one)) == []
    found = problems(lambda a: add_call(a, "领先者里 2／9 放了检测报告", evidence=one))
    assert any("call 3" in x and "writes 2" in x and "1 of 9" in x for x in found), found
    found = problems(lambda a: add_call(a, "领先者里 1／8 放了检测报告", evidence=one))
    assert any("a total of 8" in x and "1 of 9" in x for x in found), found
    found = problems(lambda a: add_call(a, "读过的九款领先者没有一款放检测报告", evidence=one))      # none written, one listed
    assert any("writes 0" in x and "1 of 9" in x for x in found), found

def gap(a, kind): return next(g for g in a["gaps"] if g["kind"] == kind)

def test_a_gap_and_a_fix_are_held_to_their_own_record_too():
    found = problems(lambda a: gap(a, "learn").update(text="领先者把检测证明放得更靠前（0／9）", claim_count={"n": 3, "of": 9}, evidence=THREE))
    assert any(x.startswith("gap (learn)") and "writes 0" in x and "3 of 9" in x for x in found), found
    found = problems(lambda a: gap(a, "avoid").update(text="九款里没有一款用了绝对化用语"))              # no claim count; its one evidence listing says 1 of 9
    assert any(x.startswith("gap (avoid)") and "writes 0" in x and "1 of 9" in x for x in found), found
    found = problems(lambda a: a["fixes"][1].update(reason="领先者里 1／7 把检测证明放在前两屏"))
    assert any(x.startswith("fix X2") and "a total of 7" in x and "1 of 9" in x for x in found), found
    found = problems(lambda a: a["fixes"][0].update(sample_copy="每天一勺，约10克", picture_advice="领先者 0／9 放了这张图", evidence=[ref("111")], claim_count={"n": 1, "of": 9}))
    assert any(x.startswith("fix X1") and "writes 0" in x and "1 of 9" in x for x in found), found      # any field of the fix is read

# every form of a written count, wrong and right, under a record of 3 of 9 (the call carries three evidence listings and `claim_count` 3 of 9)
FORMS = [
    ("领先者 0/9 放了前后对比", "领先者 3/9 放了前后对比"),
    ("领先者里 0 of 9 放了前后对比", "领先者里 3 of 9 放了前后对比"),
    ("0 out of 9 leaders show it", "3 out of 9 leaders show it"),
    ("九款里有两款放了前后对比", "九款里有三款放了前后对比"),
    ("9 款中有 5 款放了前后对比", "9 款中有 3 款放了前后对比"),
    ("读过的领先者没有一款放前后对比", "读过的领先者有三款放前后对比"),
    ("前后对比领先者一款都没有", "前后对比领先者三款放了"),
    ("前后对比九款都没有", "前后对比九款里有三款"),
    ("九款里没有一款放前后对比", "九款里有三款放前后对比"),
    ("none of the leaders show it", "three of the leaders show it"),
    ("none of the nine leaders show it", "3 of the nine leaders show it"),
    ("no leader shows it", "leaders show it"),
    ("领先者 零／九", "领先者 三／九"),
    ("领先者 十二／九", "领先者 三／九"),
]

@pytest.mark.parametrize("wrong,right", FORMS, ids=[str(i) for i in range(len(FORMS))])
def test_every_recognised_form_of_a_written_count_is_checked_against_the_record(wrong, right):
    record = dict(claim_count={"n": 3, "of": 9}, evidence=THREE)
    found = problems(lambda a: add_call(a, wrong, **record))
    assert any(x.startswith("call 3") and "3 of 9" in x for x in found), found
    assert not any(x.startswith("call 3") and "3 of 9" in x for x in problems(lambda a: add_call(a, right, **record)))

def test_a_partial_tally_with_no_denominator_is_not_a_count_of_the_studied_listings():
    text = "3 家放证书、2 家放功效数字，一款放赠品"
    assert not any(x.startswith("call 3") for x in problems(lambda a: add_call(a, text, claim_count={"n": 3, "of": 9}, evidence=THREE)))

def test_a_fraction_or_a_date_inside_a_line_is_not_read_as_a_count():
    for text in ("每次1/2勺，早晚各一次", "2026/11/13 抓取", "每天 0.5/1 勺", "10 g/day"):
        assert not any(x.startswith("call 3") for x in problems(lambda a: add_call(a, text, claim_count={"n": 3, "of": 9}, evidence=THREE))), text

# ---- a screen the leaders use is not deleted over a worry (the fixture's current screen S3 is deleted; F9 is a fact still waiting on the owner) ----------

def deleted(a): return a["deleted_screens"][0]
def delete(**fields): return lambda a: deleted(a).update(fields)
def do_job(a, job, *ids):
    """Make the listings `ids` record a leader image that does `job` at M4 (the position's role follows, so no other rule fires)."""
    m = part(a, "M4")
    m["role"] = job
    for e in m["leaders"]:
        if e["item_id"] in ids: e["job"] = job
def part(a, pid): return next(p for p in a["main_images"] + a["detail_screens"] if p["id"] == pid)
def screen_problems(found): return [x for x in found if x.startswith("deleted screen S3")]

def test_a_deleted_screen_records_a_job_from_the_roles_list():
    assert any("lacks its job" in x for x in screen_problems(problems(lambda a: deleted(a).pop("job", None))))
    found = problems(delete(job="brand_story"))
    assert any("job 'brand_story' is not one of" in x for x in screen_problems(found)), found
    assert problems(delete(job="ingredient_source")) == []

def test_a_screen_whose_job_two_studied_leaders_do_is_deleted_only_with_a_confirmed_reason():
    two = lambda a: do_job(a, "effect_results", "111", "222")
    refused = problems(lambda a: (two(a), delete(job="effect_results")(a)))
    assert any("111" in x and "222" in x and "effect_results" in x and "because" in x for x in screen_problems(refused)), refused
    assert problems(lambda a: (two(a), delete(job="effect_results", because={"kind": "fact", "ref": "F5"})(a))) == []                                   # a settled fact
    assert problems(lambda a: (two(a), delete(job="effect_results", because={"kind": "ruling", "ref": "2026-11-13: 删掉这一屏，品牌不让用"})(a))) == []   # his words and the date
    assert problems(lambda a: (two(a), delete(job="effect_results", because={"kind": "rule", "ref": "stage-3-conversion-advice.md，issue 35"})(a))) == []  # a rule the skill states

def test_a_reason_that_is_an_open_question_is_refused_and_says_so():
    def open_question(a):
        do_job(a, "effect_results", "111", "222")
        delete(job="effect_results", reason="授权没有记录（F9）", because={"kind": "fact", "ref": "F9"})(a)
    found = screen_problems(problems(open_question))
    assert any("F9" in x and "open question" in x and "things to get from the brand" in x and "keep the screen" in x for x in found), found
    def unknown_fact(a):
        do_job(a, "effect_results", "111", "222"); delete(job="effect_results", because={"kind": "fact", "ref": "F99"})(a)
    assert any("F99" in x and "open question" in x for x in screen_problems(problems(unknown_fact)))

@pytest.mark.parametrize("because,expect", [
    ({"kind": "worry", "ref": "F5"}, "kind 'worry' is not one of fact, ruling, rule"),
    ({"kind": "fact", "ref": ""}, "names no fact"),
    ({"kind": "ruling", "ref": "删掉这一屏"}, "date"),
    ({"kind": "rule", "ref": ""}, "names no rule"),
    ("授权没有记录", "because"),
])
def test_a_because_that_is_not_a_fact_a_ruling_with_its_date_or_a_rule_is_refused(because, expect):
    def edit(a):
        do_job(a, "effect_results", "111", "222"); delete(job="effect_results", because=because)(a)
    found = screen_problems(problems(edit))
    assert any(expect in x for x in found), found

def test_a_screen_whose_job_one_listing_or_none_does_needs_no_because():
    assert problems(delete(job="ingredient_source")) == []                                  # no recorded leader does it
    assert problems(lambda a: (do_job(a, "effect_results", "111"), delete(job="effect_results")(a))) == []        # one listing does

def test_the_deletions_own_evidence_adds_the_listings_that_do_its_job():
    one = lambda a: (do_job(a, "effect_results", "111"), delete(job="effect_results", evidence=[ref("222")])(a))       # 111 in the analysis, 222 in the deletion's evidence
    assert any("because" in x for x in screen_problems(problems(one)))
    assert problems(lambda a: (one(a), deleted(a).update(because={"kind": "fact", "ref": "F5"}))) == []

def test_the_real_deletion_this_issue_came_from_is_refused_twice():
    """A deletion over unrecorded photo rights, written as "0／9" beside three studied leaders that do the job."""
    def real(a):
        do_job(a, "effect_results", "111", "222")
        delete(job="effect_results", reason="九款领先者没有一款放客户前后对比图（0／9），授权没有记录（F9）",
               because={"kind": "fact", "ref": "F9"}, claim_count={"n": 3, "of": 9}, evidence=THREE)(a)
    found = screen_problems(problems(real))
    assert any("writes 0" in x and "3 of 9" in x for x in found), found
    assert any("open question" in x for x in found), found

def test_the_conversion_page_still_builds_with_the_new_deletion_fields():
    import tmall_page
    a = good_advice()
    deleted(a).update(job="effect_results", because={"kind": "ruling", "ref": "2026-11-13: 保留"}, evidence=[pointer_for("111")], claim_count={"n": 1, "of": 2})
    text = tmall_page.build_advice(a)
    assert "品牌故事不回答任何买家疑问" in text

def pointer_for(item_id): return pointer(item_id, "KB-IMG-A1")
