"""Issue 22: every selling-point card and every copy line carries the source's own words (`source_quote`) and the rank of that source
(`source_rank`), and the advice check refuses a card or line whose quote is missing, is not in the file or listing it cites, or whose source is only
reference. Stand-in data only (tests/tmall_fixture_advice.py and the stand-in knowledge base it writes)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import subprocess
import pytest
import tmall_advice as adv, tmall_page as pg, tmall_rules
import tmall_common as common
from tmall_fixture_advice import (BRANDS, settle_terms, good_advice, good_sheet, good_evidence, write_stand_in_kb, brand_quote, leader_quote,
                                  WEB, WEB_ZH, LAB, LAB_PATH, PREFS, SITE, SITE_ZH, PREFS_TEXT)

RULES = tmall_rules.load()
EVIDENCE = good_evidence()

@pytest.fixture(autouse=True)
def stand_in_knowledge_base(tmp_path_factory, monkeypatch):
    monkeypatch.setenv("TMALL_BRAND_DIR", str(write_stand_in_kb(tmp_path_factory.mktemp("kb"))))

def problems(edit=None, evidence=EVIDENCE):
    a = good_advice()
    if edit: edit(a)
    return adv.check(settle_terms(a), good_sheet(), RULES, evidence)

def card(a, cid): return next(c for c in a["cards"] if c["id"] == cid)
def part(a, key, pid): return next(p for p in a[key] if p["id"] == pid)
def line(a, key, pid): return part(a, key, pid)["copy"][0]
def about(found, *words): return [x for x in found if all(w in x for w in words)]

def test_the_ranks_and_the_minimum_quote_length_are_constants_of_the_advice_module():
    assert adv.SOURCE_RANKS == ("brand", "competitor", "reference") and adv.MIN_QUOTE_CHARS == 8

# ---- a card or a line with no source quote ------------------------------------------------------------------------------------------------------

def test_a_good_file_carries_a_rank_and_quotes_on_every_card_and_line_and_passes():
    a = good_advice()
    assert all(c["source_rank"] in ("brand", "competitor", "reference") and c["source_quote"] for c in a["cards"])
    assert all(ln["source_rank"] in ("brand", "competitor", "reference") and ln["source_quote"] for p in a["main_images"] + a["detail_screens"] for ln in p["copy"])
    assert problems() == []

def test_a_card_with_no_source_quote_is_refused_naming_the_card():
    for edit in (lambda a: card(a, "K3").pop("source_quote"), lambda a: card(a, "K3").update(source_quote=[]), lambda a: card(a, "K3").update(source_quote="One scoop a day")):
        assert about(problems(edit), "card K3", "source_quote"), edit

def test_a_copy_line_with_no_source_quote_is_refused_naming_the_line():
    assert about(problems(lambda a: line(a, "main_images", "M3").pop("source_quote")), "M3 line M3.1", "source_quote")
    assert about(problems(lambda a: line(a, "detail_screens", "D2").pop("source_quote")), "D2 line D2.1", "source_quote")
    def renumbered(a):
        ln = line(a, "main_images", "M5"); ln["id"] = "M5.2"; ln.pop("source_quote")
    assert about(problems(renumbered), "M5 line M5.2", "source_quote")

# ---- the shape of a quote ------------------------------------------------------------------------------------------------------------------------

def test_a_quote_that_names_neither_a_ref_nor_a_leader_is_refused():
    found = problems(lambda a: card(a, "K3").update(source_quote=[{"text": SITE["K3"]}]))
    assert about(found, "card K3", "names neither a ref nor a leader"), found

def test_a_quote_with_no_text_is_refused():
    assert about(problems(lambda a: card(a, "K3").update(source_quote=[{"ref": WEB, "text": " "}])), "card K3", "lacks its text")

def test_a_ref_that_does_not_resolve_is_refused_naming_the_line_and_the_reference():
    found = problems(lambda a: line(a, "main_images", "M3").update(source_quote=[brand_quote("KB-NOPE", SITE["K3"])]))
    assert about(found, "M3 line M3.1", "KB-NOPE", "does not resolve"), found
    found = problems(lambda a: card(a, "K3").update(source_quote=[brand_quote("../outside.md", SITE["K3"])]))
    assert about(found, "card K3", "../outside.md", "does not resolve"), found

def test_a_leader_that_is_not_a_studied_listing_is_refused():
    found = problems(lambda a: line(a, "main_images", "M1").update(source_quote=[leader_quote("999", "一勺搞定全天营养")]))
    assert about(found, "M1 line M1.1", "999", "not a studied listing"), found

def test_a_quote_under_the_minimum_length_is_refused_and_one_at_the_minimum_passes():
    found = problems(lambda a: card(a, "K1").update(source_quote=[brand_quote(WEB, "Results")]))
    assert about(found, "card K1", "shorter than 8"), found
    assert problems(lambda a: card(a, "K1").update(source_quote=[brand_quote(WEB, "One scoop")])) == []            # nine characters with the space left out: eight

# ---- the quote must be in the file or listing it cites -----------------------------------------------------------------------------------------

def test_a_quote_not_found_in_the_cited_capture_is_refused_naming_the_line_and_the_file():
    found = problems(lambda a: line(a, "main_images", "M3").update(source_quote=[brand_quote(WEB, "The ingredient list has only one line.")]))
    assert about(found, "M3 line M3.1", WEB, "not found word for word"), found

def test_a_card_quote_not_found_is_refused_naming_the_card_and_the_file():
    found = problems(lambda a: card(a, "K3").update(source_quote=[brand_quote(WEB, "Sourced from small molecule peptides only.")]))
    assert about(found, "card K3", WEB, "not found word for word"), found

def test_a_quote_found_word_for_word_passes_and_one_word_changed_is_refused():
    assert problems(lambda a: card(a, "K3").update(source_quote=[brand_quote(WEB, SITE["K3"])])) == []
    changed = SITE["K3"].replace("pasture-fed", "grass-fed")
    assert about(problems(lambda a: card(a, "K3").update(source_quote=[brand_quote(WEB, changed)])), "card K3", "not found word for word")

def test_a_quote_found_when_the_source_sentence_is_wrapped_in_markdown_bold_passes():
    capture = (Path(EVIDENCE["brand_dir"]) / "05-research" / "acme-site-capture.md").read_text(encoding="utf-8")
    assert "**Nothing else.**" in capture and "Nothing else.**" in capture and SITE["K11"] not in capture      # the capture has the marks, the quote does not
    assert problems(lambda a: card(a, "K11").update(source_quote=[brand_quote(WEB, SITE["K11"])])) == []
    assert problems(lambda a: card(a, "K11").update(source_quote=[brand_quote(WEB, "Ingredients: collagen peptides. **Nothing else.**")])) == []

def test_whitespace_between_words_does_not_matter_but_case_and_punctuation_do():
    assert problems(lambda a: card(a, "K3").update(source_quote=[brand_quote(WEB, "Sourced  from pasture-fed\nAustralian herds.")])) == []
    assert about(problems(lambda a: card(a, "K3").update(source_quote=[brand_quote(WEB, "sourced from pasture-fed Australian herds.")])), "card K3", "not found")

def test_a_quote_found_only_in_the_text_copy_of_a_document_that_is_not_text_passes():
    brand = Path(EVIDENCE["brand_dir"])
    assert b"independent laboratory" not in (brand / LAB_PATH).read_bytes()                           # the document's own bytes do not hold the words
    assert (brand / "_text" / f"{LAB_PATH}.md").is_file()
    assert card(good_advice(), "K2")["source_quote"][0]["ref"] == LAB and problems() == []
    (brand / "_text" / f"{LAB_PATH}.md").rename(brand / "_text" / f"{LAB_PATH}.gone")
    try:
        assert about(problems(), "card K2", LAB, "not found word for word"), "the text copy is the only place the words are"
    finally:
        (brand / "_text" / f"{LAB_PATH}.gone").rename(brand / "_text" / f"{LAB_PATH}.md")

def test_a_plain_path_inside_the_brand_folder_can_be_cited():
    a = good_advice()
    assert card(a, "K8")["source_quote"] == [brand_quote(PREFS, PREFS_TEXT)] and problems() == []
    assert about(problems(lambda a: card(a, "K8").update(source_quote=[brand_quote(PREFS, "Buyers never ask about the office.")])), "card K8", PREFS, "not found word for word")

def test_a_capture_file_in_the_product_folder_can_be_cited(tmp_path):
    (tmp_path / "capture-site.txt").write_text("Made in small batches every single week.\n", encoding="utf-8")
    ev = {**EVIDENCE, "folder": tmp_path}
    edit = lambda a: card(a, "K3").update(source_quote=[brand_quote("capture-site.txt", "Made in small batches every single week.")])
    assert problems(edit, evidence=ev) == []
    assert about(problems(lambda a: card(a, "K3").update(source_quote=[brand_quote("capture-site.txt", "Made in large batches once a year.")]), evidence=ev), "capture-site.txt", "not found")

def test_a_leader_quote_found_in_that_listings_recorded_words_passes_and_one_not_found_is_refused():
    a = good_advice()
    assert line(a, "main_images", "M1")["source_quote"][0] == leader_quote("222", "一勺搞定全天营养") and problems() == []
    found = problems(lambda a: line(a, "main_images", "M1").update(source_quote=[leader_quote("222", "一勺搞定全天营养素补充"), brand_quote(WEB, SITE["K1"])]))
    assert about(found, "M1 line M1.1", "listing 222", "not found word for word"), found
    other = problems(lambda a: line(a, "main_images", "M1").update(source_quote=[leader_quote("111", "一勺搞定全天营养"), brand_quote(WEB, SITE["K1"])]))
    assert about(other, "M1 line M1.1", "listing 111", "not found word for word"), other                  # that wording is listing 222's, not 111's

def test_a_leader_quote_is_found_in_a_block_of_a_detail_screens_leaders_as_well_as_a_main_images():
    def on_detail(a):
        part(a, "detail_screens", "D2")["leaders"] = [{**e} for e in part(a, "main_images", "M3")["leaders"]]
        part(a, "detail_screens", "D2")["leaders"][0]["slots"][1]["text"] = "澳洲牧场直供新鲜原料"
        line(a, "detail_screens", "D2").update(source_rank="competitor", source_quote=[leader_quote("111", "澳洲牧场直供新鲜")])
    assert not about(problems(on_detail), "D2 line D2.1", "not found word for word")
    def not_there(a):
        on_detail(a); line(a, "detail_screens", "D2").update(source_quote=[leader_quote("111", "澳洲牧场直供新鲜蔬菜")])
    assert about(problems(not_there), "D2 line D2.1", "listing 111", "not found word for word")

# ---- the three ranks -----------------------------------------------------------------------------------------------------------------------------

def test_a_card_or_line_with_no_rank_or_an_unknown_rank_is_refused():
    assert about(problems(lambda a: card(a, "K3").pop("source_rank")), "card K3", "source rank")
    assert about(problems(lambda a: line(a, "main_images", "M3").update(source_rank="website")), "M3 line M3.1", "source rank")

def test_a_line_whose_source_is_reference_only_is_refused():
    found = problems(lambda a: line(a, "main_images", "M3").update(source_rank="reference"))
    assert about(found, "M3 line M3.1", "source_rank: reference"), found
    assert about(problems(lambda a: card(a, "K3").update(source_rank="reference")), "card K3", "source_rank: reference")

def test_a_competitor_ranked_line_with_only_ref_quotes_is_refused_and_one_with_a_leader_quote_passes():
    found = problems(lambda a: line(a, "main_images", "M3").update(source_rank="competitor"))
    assert about(found, "M3 line M3.1", "source_rank: competitor", "leader quote"), found
    assert problems() == [] and line(good_advice(), "main_images", "M1")["source_rank"] == "competitor"

def test_a_brand_ranked_line_needs_a_ref_quote():
    found = problems(lambda a: line(a, "main_images", "M1").update(source_rank="brand", source_quote=[leader_quote("222", "一勺搞定全天营养")]))
    assert about(found, "M1 line M1.1", "source_rank: brand", "ref quote"), found

def test_a_ref_quote_in_chinese_from_the_stand_in_translation_is_refused_and_the_same_point_in_english_passes():
    zh = SITE_ZH.rstrip("。")
    found = problems(lambda a: card(a, "K11").update(source_quote=[brand_quote(WEB_ZH, zh)]))
    assert about(found, "card K11", WEB_ZH, "Chinese"), found
    assert problems(lambda a: card(a, "K11").update(source_quote=[brand_quote(WEB, SITE["K11"])])) == []
    assert about(problems(lambda a: card(a, "K11").update(source_quote=[brand_quote(WEB, SITE["K11"]), brand_quote(WEB_ZH, zh)])), "card K11", "Chinese")

def test_chinese_is_correct_in_a_leader_quote_because_those_are_the_competitors_own_words():
    assert any("一勺搞定全天营养" in q["text"] for q in line(good_advice(), "main_images", "M1")["source_quote"]) and problems() == []

# ---- what the refusal does not do ----------------------------------------------------------------------------------------------------------------

def test_the_refusal_is_about_the_evidence_never_about_a_word_of_our_own_line():
    def americas(a):
        line(a, "main_images", "M3").update(text="原料来自美洲")
        line(a, "main_images", "M3")["review"]["terms"] = [{"theirs": "牧场", "ours": "原料"}]      # issue 34: 原料 is a word listing 111 itself records on this image
    assert problems(americas) == []

def test_without_evidence_only_the_shape_of_the_quotes_is_checked():
    wrong_file = lambda a: card(a, "K3").update(source_quote=[brand_quote("KB-NOPE", "Text that is found nowhere at all.")])
    assert problems(wrong_file, evidence=None) == []
    assert about(problems(lambda a: card(a, "K3").pop("source_quote"), evidence=None), "card K3", "source_quote")
    assert about(problems(lambda a: card(a, "K3").update(source_rank="reference"), evidence=None), "card K3", "source_rank: reference")

def test_the_check_command_exits_one_naming_the_line_and_the_file_when_a_quote_is_not_found(tmp_path):
    a = good_advice()
    line(a, "main_images", "M3").update(source_quote=[brand_quote(WEB, "The ingredient list has only one line.")])
    common.write_json(tmp_path / "conversion-advice.json", a); common.write_json(tmp_path / "fact-sheet.json", good_sheet())
    r = subprocess.run([sys.executable, str(SCRIPTS / "tmall_advice.py"), "check", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 1 and "M3 line M3.1" in r.stdout and WEB in r.stdout and "not found word for word" in r.stdout, r.stdout
    common.write_json(tmp_path / "conversion-advice.json", good_advice())
    r = subprocess.run([sys.executable, str(SCRIPTS / "tmall_advice.py"), "check", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 0 and "OK" in r.stdout, r.stdout

# ---- the conversion page shows each quote and rank beside what it backs ---------------------------------------------------------------------------

def _between(text, start, end):
    i = text.index(start); return text[i:text.index(end, i)]

def test_the_page_shows_each_lines_quoted_words_and_rank_beside_it():
    a = good_advice(); text = pg.build_advice(a)
    for p in a["main_images"] + a["detail_screens"]:
        for ln in p["copy"]:
            shown = _between(text, f"data-quotes='{ln['id']}'", "</div>")
            assert f"data-source-rank='{ln['source_rank']}'" in shown or ln["source_rank"] in shown
            for q in ln["source_quote"]:                                                    # a competitor is named by its brand, never its number (issue 28)
                assert q["text"] in shown and (q.get("ref") or BRANDS[q["leader"]]) in shown
    assert pg.RANK_ZH["brand"] in text and pg.RANK_ZH["competitor"] in text

def test_the_page_shows_each_cards_quoted_words_and_rank_beside_it():
    # issue 28: a quote already shown on the line the card is placed on is not said a second time on the card
    a = good_advice(); text = pg.build_advice(a)
    on_rows = {q["text"] for p in a["main_images"] + a["detail_screens"] for ln in p["copy"] for q in ln["source_quote"]}
    for c in a["cards"]:
        shown = _between(text, f"data-card-quotes='{c['id']}'", "</div>")
        assert pg.RANK_ZH[c["source_rank"]] in shown
        assert all((q["text"] in shown) != (q["text"] in on_rows) for q in c["source_quote"]), c["id"]

def test_the_page_escapes_a_quote_and_still_builds_for_a_file_without_quotes():
    a = good_advice(); a["cards"][2]["source_quote"] = [brand_quote(WEB, "<b>x</b> & more text here")]
    assert "&lt;b&gt;x&lt;/b&gt; &amp; more text here" in pg.build_advice(a)
    b = good_advice()
    for c in b["cards"]: c.pop("source_quote"); c.pop("source_rank")
    for p in b["main_images"] + b["detail_screens"]:
        for ln in p["copy"]: ln.pop("source_quote"); ln.pop("source_rank")
    assert "<!doctype html>" in pg.build_advice(b)
