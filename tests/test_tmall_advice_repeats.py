"""Issue 21: the five main images are written and checked as one set. The advice check refuses two main-image lines, on one image or on two, that say
the same thing: the same wording once the product's own names are set aside, or the same source sentence. Stand-in data only (tests/tmall_fixture_advice.py)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import tmall_advice as adv, tmall_rules
from tmall_fixture_advice import good_advice, good_sheet, good_evidence, settle_terms, brand_quote, WEB

RULES = tmall_rules.load()
EVIDENCE = good_evidence()

def problems(edit=None):
    a = good_advice()
    if edit: edit(a)
    return adv.check(settle_terms(a), good_sheet(), RULES, EVIDENCE)

def part(a, key, pid): return next(p for p in a[key] if p["id"] == pid)

def add_line(a, pid, text):
    """One more line on a main image, copied from the image's first line (so its card, kind and tier are valid) with a quote of its own, so that only
    the wording being tested can make it a repeat."""
    m = part(a, "main_images", pid)
    n = len(m["copy"]) + 1
    m["copy"].append(dict(m["copy"][0], id=f"{pid}.{n}", text=text, source_quote=[brand_quote(WEB, f"A source sentence of its own, number {pid}.{n}.")]))

def repeats(found): return [x for x in found if " repeat " in x or "same source" in x]

# ---- the same wording on two different main images -----------------------------------------------------------------------------------------------

def test_two_lines_on_different_main_images_with_the_same_wording_are_refused_naming_both_lines_both_images_and_the_shared_run():
    found = repeats(problems(lambda a: add_line(a, "M1", "检测报告编号可查")))              # image 2's line is 第三方检测 报告编号T-001: they share 检测报告编号
    assert any("M1 line M1.2 and M2 line M2.1 repeat 检测报告编号" in x for x in found), found

# ---- the same wording twice on one main image ----------------------------------------------------------------------------------------------------

def test_two_lines_on_one_main_image_that_share_five_characters_are_refused():
    found = repeats(problems(lambda a: add_line(a, "M3", "原料来自澳洲牧场")))              # image 3's line is 原料来自澳洲
    assert any("M3 line M3.1 and M3 line M3.2 repeat 原料来自澳洲" in x for x in found), found

# ---- the product's own names are set aside ---------------------------------------------------------------------------------------------------------

def with_own_names(a, *names): a["build"]["own_names"] = list(names)

def test_a_product_name_line_and_an_ingredient_line_that_share_only_an_own_name_pass_with_no_repeat():
    def edit(a):
        add_line(a, "M1", "demo-powder 每日一杯")                 # the product name
        add_line(a, "M5", "demo-powder 的配料 只有胶原蛋白肽")       # shares demo-powder with it, and nothing else once that name is set aside
        add_line(a, "M4", "胶原蛋白肽 轻松喝")                       # the ingredient name, shared with M5's line
        with_own_names(a, "demo-powder", "胶原蛋白肽")
    assert repeats(problems(edit)) == []
    def without(a): edit(a); a["build"].pop("own_names")
    assert repeats(problems(without)) != []                       # the same lines with nothing set aside are refused: the names are what is excused

def test_lines_sharing_four_characters_pass_and_an_own_name_in_the_middle_does_not_join_its_two_sides_into_a_run():
    def four(a): add_line(a, "M1", "检测报告好"); add_line(a, "M2", "检测报告差")      # 检测报告 is four characters
    assert repeats(problems(four)) == []
    def split_by_name(a):
        add_line(a, "M1", "每日一勺胶原蛋白肽轻松冲泡")                 # 每日一勺 + name + 轻松冲泡: four characters on each side of the name
        add_line(a, "M4", "每日一勺轻松冲泡")                          # the same eight characters in a row, with no name between them
        with_own_names(a, "胶原蛋白肽")
    assert repeats(problems(split_by_name)) == []

# ---- an own name must really be the product's own -------------------------------------------------------------------------------------------------

def own(found): return [x for x in found if "own_names" in x]

def test_an_own_name_found_in_the_fact_sheet_passes_and_one_that_is_not_there_is_refused():
    assert own(problems(lambda a: with_own_names(a, "demo-powder", "胶原 蛋白肽", "DEMO-powder"))) == []         # product name, an ingredient in a settled fact, case and spaces ignored
    found = own(problems(lambda a: with_own_names(a, "demo-powder", "早晨冲一杯")))                            # a line of ours, not a name in any settled fact
    assert any("早晨冲一杯" in x and "not in the fact sheet" in x for x in found), found
    waiting = own(problems(lambda a: with_own_names(a, "保质期待确认")))                                       # a fact that is not settled does not vouch for a name
    assert any("保质期待确认" in x and "not in the fact sheet" in x for x in waiting), waiting

def test_an_own_name_that_holds_a_digit_is_refused_so_a_repeated_number_cannot_hide_inside_it():
    found = own(problems(lambda a: (a["main_images"][0]["copy"][0].update(text="demo-powder 50 项临床研究"), with_own_names(a, "demo-powder 50"))))
    assert any("demo-powder 50" in x and "digit" in x for x in found), found

def test_an_own_name_that_is_empty_or_the_list_not_a_list_is_refused_and_a_missing_or_empty_list_sets_nothing_aside_and_passes():
    assert own(problems(lambda a: with_own_names(a, "demo-powder", "  "))) != []
    assert own(problems(lambda a: a["build"].update(own_names="demo-powder"))) != []
    assert own(problems(lambda a: a["build"].pop("own_names", None))) == [] and own(problems(lambda a: with_own_names(a))) == []

# ---- the same source sentence on two main-image lines ----------------------------------------------------------------------------------------------

SENTENCE = "Each 300 g tub is about thirty daily servings."        # the stand-in site's sentence that main image 5 does not quote

def quote_same(a, pid, n, text=SENTENCE):
    """Line `n` of main image `pid` (add_line made it) quotes `text`, the way a second line on that image would."""
    next(ln for ln in part(a, "main_images", pid)["copy"] if ln["id"] == f"{pid}.{n}")["source_quote"] = [brand_quote(WEB, text)]

def test_two_lines_on_different_main_images_that_quote_the_same_source_sentence_are_refused_naming_both_lines_and_images():
    def edit(a):
        add_line(a, "M1", "全新口味上市"); add_line(a, "M4", "办公室里也能冲")
        quote_same(a, "M1", 2); quote_same(a, "M4", 2)
    found = repeats(problems(edit))
    assert any("M1 line M1.2 and M4 line M4.2 quote the same source sentence" in x and SENTENCE in x for x in found), found

def test_two_lines_on_one_main_image_that_quote_the_same_source_sentence_are_refused():
    def edit(a):
        add_line(a, "M5", "整罐约三十天"); add_line(a, "M5", "一罐喝一个月")
        quote_same(a, "M5", 2); quote_same(a, "M5", 3)
    found = repeats(problems(edit))
    assert any("M5 line M5.2 and M5 line M5.3 quote the same source sentence" in x for x in found), found

def test_a_line_that_names_the_other_as_the_line_it_proves_passes_in_either_direction():
    def headline_and_proof(a, proving_line_is_second):
        add_line(a, "M2", "实验室验过每一批"); add_line(a, "M2", "报告号可查")
        quote_same(a, "M2", 2); quote_same(a, "M2", 3)
        part(a, "main_images", "M2")["copy"][2 if proving_line_is_second else 1]["proves"] = "M2.2" if proving_line_is_second else "M2.3"
    assert repeats(problems(lambda a: headline_and_proof(a, True))) == []
    assert repeats(problems(lambda a: headline_and_proof(a, False))) == []
    def names_a_third_line(a):                                  # proving some other line is not an excuse for repeating this one
        headline_and_proof(a, True); part(a, "main_images", "M2")["copy"][2]["proves"] = "M2.1"
    assert any("quote the same source sentence" in x for x in repeats(problems(names_a_third_line)))

# ---- the stand-in file, the example and the page ----------------------------------------------------------------------------------------------------

def test_the_stand_in_file_lists_own_names_that_pass_and_the_whole_file_still_passes():
    assert good_advice()["build"]["own_names"] and problems() == []

def test_the_conversion_page_lists_the_own_names_set_aside():
    import tmall_page as pg
    a = good_advice(); text = pg.build_advice(a)
    assert "不算重复的自家名称" in text and all(n in text for n in a["build"]["own_names"])
    a["build"].pop("own_names")
    assert "不算重复的自家名称" not in pg.build_advice(a)                       # nothing set aside: nothing listed
