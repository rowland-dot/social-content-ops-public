"""Issue 37 on the conversion page: a leader with no image or screen at a position is named by position in plain Chinese, never by a capture file name, file pattern
or count of files. Issue 40: every row scrolls with the page; nothing in the row grid sticks or scrolls on its own. Stand-in data only (tests/tmall_fixture_advice.py)."""
import html as htmllib
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS))

import pytest
import tmall_page as pg
from tmall_fixture_advice import good_advice
from test_tmall_page_layout import _advice_page, _close, DESKTOP

MAIN_REASONS = ("这家没有 main_00 文件，只有 main_01 到 main_04 共4张主图", "只有4张主图，没有 main_00")
DETAIL_REASON = "这家在 detail_08 的位置放的是一张价格卡，没有做这一屏"
CAPTURE_WORDS = re.compile(r"(main|detail)_[0-9A-Za-z*]")          # any capture file name or pattern
MAINS, DETAILS = ["M1", "M2", "M3", "M4", "M5"], ["D1", "D2", "D3", "D4", "D5"]
PEOPLE = ("333", "444")

def _part(a, pid):
    return next(p for p in a["main_images"] + a["detail_screens"] if p["id"] == pid)

def _absent(item_id, reason):
    return {"brand": f"Brand{item_id}", "item_id": item_id, "none_here": reason}

def _with_absences():
    """Every main image and detail screen that has leaders gets two leaders with no image at it, their reasons written the way a writer wrote them."""
    a = good_advice()
    for n, pid in enumerate(MAINS):
        _part(a, pid)["leaders"] += [_absent(PEOPLE[0], MAIN_REASONS[n % 2]), _absent(PEOPLE[1], MAIN_REASONS[(n + 1) % 2])]
    for pid in DETAILS:
        if pid != "D3":                             # D3 has one `no_leader` entry and no other
            _part(a, pid)["leaders"] += [_absent(PEOPLE[0], DETAIL_REASON)]
    return a

def _row(text, pid):
    start = text.index(f"<div class='part' data-part='{pid}'")
    return htmllib.unescape(re.sub(r"<[^>]+>", "\n", text[start:text.index("<details class='more'>", start)]))

# ---- what a leader with no image says --------------------------------------------------------------------------------------------------

def test_the_page_carries_no_file_name_file_pattern_or_the_old_words_for_a_missing_leader_image():
    # everything the reader sees (text, alt text, captions) with the evidence links' own targets taken out: those must keep opening the capture file
    text = re.sub(r"\s(?:href|src)='[^']*'", "", pg.build_advice(_with_absences()))
    for word in ("main_00", "main_01", "detail_08", "没有这一张图", "main_04", "共4张主图", "只有4张主图"):
        assert word not in text, word
    assert not CAPTURE_WORDS.search(text)

@pytest.mark.parametrize("n, pid", list(enumerate(MAINS, 1)))
def test_a_main_image_row_says_the_leader_has_no_image_there_by_the_rows_own_number_and_drops_the_reason(n, pid):
    shown = _row(pg.build_advice(_with_absences()), pid)
    assert shown.count(f"这一家没有主图{n}") == 2
    assert "只有" not in shown and "文件" not in shown          # the writer's reason about files and counts is not shown on a main image

@pytest.mark.parametrize("pid", [d for d in DETAILS if d != "D3"])
def test_a_detail_row_says_the_leader_has_no_such_screen_then_gives_the_reason_with_the_capture_named_plainly(pid):
    shown = _row(pg.build_advice(_with_absences()), pid)
    assert "这一家详情里没有这一屏：这家在 详情第9张 的位置放的是一张价格卡，没有做这一屏" in shown
    assert "没有这一张图" not in shown

def test_main_and_detail_capture_names_are_turned_into_the_names_evidence_links_use():
    a = good_advice()
    _part(a, "D1")["leaders"].append(_absent("333", "这家把 main_01 和 detail_00 都放在一起，detail_08.jpg 才是价格卡"))
    shown = _row(pg.build_advice(a), "D1")
    assert "这家把 主图2 和 详情第1张 都放在一起，详情第9张 才是价格卡" in shown

# ---- issue 40: the row scrolls with the page -------------------------------------------------------------------------------------------

def _tall(entries=150):
    """M1's leader column is several screens tall: many leaders that have no image there."""
    a = good_advice()
    _part(a, "M1")["leaders"] += [_absent(f"9{i:03d}", "x") for i in range(entries)]
    return a

SCROLL_TO = "y => window.scrollTo(0, y)"
LOOK_JS = """() => { const r = s => { const b = document.querySelector(s).getBoundingClientRect(); return {top: Math.round(b.top), bottom: Math.round(b.bottom), height: Math.round(b.height)}; };
    return {ours: r("[data-part='M1'] .ours"), label: r("[data-part='M1'] .label"), theirs: r("[data-part='M1'] .theirs"), scrollY: Math.round(window.scrollY), height: window.innerHeight}; }"""
STUCK_OR_OWN_SCROLL = """() => [...document.querySelectorAll('.rows, .rows *')].filter(e => { const s = getComputedStyle(e);
    return s.position === 'sticky' || (/^(auto|scroll)$/.test(s.overflowY) && e.scrollHeight > e.clientHeight); }).map(e => e.className || e.tagName)"""

def test_on_a_wide_screen_our_column_and_label_scroll_away_with_the_page_and_nothing_in_the_rows_sticks_or_scrolls_on_its_own(tmp_path, chromium):
    p, b, page = _advice_page(tmp_path, DESKTOP, advice=_tall(), open_all=False)
    try:
        start = page.evaluate(LOOK_JS)
        assert start["theirs"]["height"] > 3 * start["height"]          # the leader column runs several screens
        odd = page.evaluate(STUCK_OR_OWN_SCROLL)
        page.evaluate(SCROLL_TO, start["scrollY"] + start["theirs"]["top"] + start["theirs"]["height"] // 2 - start["height"] // 2)
        middle = page.evaluate(LOOK_JS)
    finally:
        _close(p, b)
    assert odd == []
    assert middle["theirs"]["top"] < 0 < middle["theirs"]["bottom"]       # really in the middle of the leader column
    assert middle["ours"]["top"] < 0 and middle["label"]["top"] < 0         # our column and the label went up with the page, not held

def test_the_page_has_no_sticky_rule_and_no_script_for_the_rows():
    assert ".rows>.part>.ours{position:sticky" not in pg.ADVICE_CSS and ".rows>.part>.label,.rows>.part>.ours{position:sticky" not in pg.ADVICE_CSS
    assert not hasattr(pg, "STICKY_OURS")

@pytest.mark.parametrize("width", (375, 360))
def test_on_a_phone_the_label_and_our_column_are_not_stuck_and_the_row_still_stacks(tmp_path, chromium, width):
    p, b, page = _advice_page(tmp_path, width, advice=_tall(), open_all=False)
    try:
        got = page.evaluate("""() => { const q = s => document.querySelector("[data-part='M1'] " + s), r = e => e.getBoundingClientRect();
            return {ours: getComputedStyle(q('.ours')).position, label: getComputedStyle(q('.label')).position, stacked: r(q('.theirs')).top >= r(q('.ours')).bottom - 1,
                    scroll: document.documentElement.scrollWidth}; }""")
    finally:
        _close(p, b)
    assert got["ours"] == "static" and got["label"] == "static" and got["stacked"] and got["scroll"] <= width
