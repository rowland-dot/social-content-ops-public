"""Issue 33 on the conversion page: our line in a slot pair holds only the words that go on the image, and every per-line note (what it says, what it sells, what the
buyer gets) sits in its own small, muted note after the line, opened by the label that says it does not go on the image. Stand-in data only (tests/tmall_fixture_advice.py)."""
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import pytest
import tmall_page as pg
from tmall_fixture_advice import good_advice

LABEL = "备注，不上图"

def row(text, pid):
    start = text.index(f"<div class='part' data-part='{pid}'")
    end = text.find("<div class='part'", start + 10)
    return text[start:end if end != -1 else len(text)]

def part(a, pid): return next(p for p in a["main_images"] + a["detail_screens"] if p["id"] == pid)

def pair(a, pid, slot="A1"):
    m = re.search(rf"<li data-slot='{slot}'>(.*?)</li>", row(pg.build_advice(a), pid), re.S)
    assert m, f"{pid} has no slot pair {slot}"
    return m.group(1)

def our_line(html):
    m = re.search(r"<span class='line'>(.*?)</span>", html, re.S)
    assert m, "the pair has no line element"
    return m.group(1)

def our_note(html):
    m = re.search(r"<(?:span|div|p) class='linenote'[^>]*>(.*)", html, re.S)
    assert m, "the pair has no note element"
    return m.group(1)

def noted(pid):
    a = good_advice()
    ln = part(a, pid)["copy"][0]
    ln["sells"] = "让买家一眼知道用量"; ln["gets"] = ln["text"][-3:]
    return a, ln

@pytest.mark.parametrize("pid", ["M1", "D1"])
def test_our_line_element_holds_exactly_the_words_that_go_on_the_image(pid):
    a, ln = noted(pid)
    assert our_line(pair(a, pid)) == ln["text"]

@pytest.mark.parametrize("pid", ["M1", "D1"])
def test_point_sells_and_gets_sit_in_one_note_after_the_line_that_opens_with_the_not_on_the_image_label(pid):
    a, ln = noted(pid)
    html = pair(a, pid)
    note = our_note(html)
    assert html.index("class='line'") < html.index("class='linenote'"), "the note comes after the line"
    assert note.index(LABEL) < note.index("说的是") < note.index("卖给买家") < note.index("买家得到"), note
    assert "让买家一眼知道用量" in note and ln["gets"] in note
    assert note.count(LABEL) == 1

def test_a_line_with_no_point_sells_or_gets_has_no_note_element():
    a = good_advice(); ln = part(a, "M1")["copy"][0]
    for k in ("point", "sells", "gets"): ln.pop(k, None)
    assert "linenote" not in pair(a, "M1")

def test_gets_is_left_out_of_the_note_when_the_line_records_none():
    a, ln = noted("M1"); del ln["gets"]
    assert "买家得到" not in our_note(pair(a, "M1"))

def test_the_style_sheet_sets_the_note_small_muted_and_not_bold():
    css = re.search(r"(?<![\w-])\.linenote\{([^}]*)\}", pg.build_advice(good_advice()))
    assert css, "the style sheet has no rule for the note"
    rule = css.group(1)
    assert "font-size:13px" in rule and "color:var(--muted)" in rule and "font-weight:normal" in rule, rule
