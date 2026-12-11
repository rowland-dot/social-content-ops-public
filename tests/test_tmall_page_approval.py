"""Issue 27 and 30: the conversion page opens with the words to approve. One full-width row per main image and per detail screen, our layout and lines beside what
the leaders' images at the same position do (their pictures with what works and what does not); source quotes, file paths, rule notes and production notes fold under each row, closed by default; every
other section comes after, folded the same way. Stand-in data only (the advice fixture the other page tests use)."""
import re
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS))

import pytest
import tmall_page as pg
from tmall_fixture_advice import good_advice

ROWS = ["M1", "M2", "M3", "M4", "M5", "D1", "D2", "D3", "D4", "D5"]
FOLDED = ["questions", "blockers", "diagnosis", "dropoff", "cards", "comparison", "gaps", "fixes", "calls"]


def with_detail_leaders():
    """The stand-in file: every detail screen carries its analysis of the leaders' screens (issue 26 and 30)."""
    return good_advice()


def _row(text, pid):
    start = text.index(f"data-part='{pid}'")
    nxt = text.find("data-part='", start + 10)
    return text[start:nxt if nxt != -1 else len(text)]


def _above_the_fold(row):
    """The part of a row the owner sees without a click: everything before its folded notes."""
    return row[:row.index("<details")]


def test_the_rows_to_approve_come_first_and_every_other_section_follows_folded():
    text = pg.build_advice(good_advice())
    assert re.findall(r"<section id='(\w+)'", text) == ["mains", "details"] + FOLDED
    assert [m for m in re.findall(r"data-part='([MD]\d+)'", text) if m in ROWS] == ROWS        # Tmall order: main images 1 to 5, then the screens
    main = text[text.index("<main>"):]
    assert main.index("data-part='M1'") < main.index("<section id='questions'>")               # nothing comes before the first row
    for sid in FOLDED:
        section = text[text.index(f"<section id='{sid}'"):]
        assert section.index("<details") < section.index("</section>") and "<details open" not in section[:section.index("</section>")], sid


def test_each_row_shows_our_layout_first_then_what_the_leaders_images_do_there():
    text = pg.build_advice(good_advice())
    m1 = _above_the_fold(_row(text, "M1"))
    assert m1.index("每日一勺 约10克") < m1.index("data-leaders='M1'") < m1.index("一句话讲清卖点") < m1.index("字太满")
    assert "主图1" in m1 and "data-leaders='M1'" in m1
    m2 = _above_the_fold(_row(text, "M2"))
    assert "data-leader-text='not_recorded'" in m2 and "BrandB" in m2                           # a leader whose words were not recorded is named, not dropped


def test_a_detail_screen_shows_its_leaders_beside_ours_in_the_row_not_inside_the_notes():
    # the page used to print a screen's leaders at the bottom of its notes list, under the production notes
    text = pg.build_advice(with_detail_leaders())
    d1 = _row(text, "D1")
    seen = _above_the_fold(d1)
    assert seen.index("含I型和III型") < seen.index("data-leaders='D1'") < seen.index("一句话讲清卖点")
    assert "data-leaders" not in d1[d1.index("<details"):]


def test_quotes_paths_rule_notes_and_production_notes_sit_folded_under_the_row():
    a = good_advice()
    text = pg.build_advice(a)
    for pid in ("M1", "M2", "D1"):
        row = _row(text, pid)
        seen, folded = _above_the_fold(row), row[row.index("<details"):]
        assert "<details open" not in row and "<summary" in folded
        for hidden in ("data-quotes=", "来源等级", "KB-WEB", "任务", "设计说明", "来源：", "块："):
            assert hidden not in seen, (pid, hidden)
    m2 = _row(text, "M2")
    assert "写出报告编号T-001" in m2[m2.index("<details"):]                                    # the writer's own note, folded under its row
    assert "data-against='M1.1'" in _row(text, "M1")[_row(text, "M1").index("<details"):]            # the leader line a line is measured against, folded under the row
    assert "胶原蛋白很好" in _row(text, "D1")[_row(text, "D1").index("<details"):]              # the old text of a rewritten screen moves into the fold


def test_the_build_settings_and_the_deleted_screens_are_folded_too():
    text = pg.build_advice(good_advice())
    build = _row(text, "build")
    assert "<details" in build and build.index("<details") < build.index("750×1000")
    deleted = text[text.index("class='deleted'"):]
    assert deleted.index("<details") < deleted.index("品牌故事不回答任何买家疑问")


# ---- what the browser lays out ---------------------------------------------------------------------------------------------------------------

DESKTOP, PHONE = 1440, 390


def _open(tmp_path, width, advice=None):
    from playwright.sync_api import sync_playwright
    (tmp_path / "advice.html").write_text(pg.build_advice(advice or with_detail_leaders()), encoding="utf-8")
    p = sync_playwright().start()
    b = p.chromium.launch(args=["--no-sandbox"]); page = b.new_page(viewport={"width": width, "height": 900})
    page.goto((tmp_path / "advice.html").as_uri())
    return p, b, page


def _close(p, b):
    b.close(); p.stop()


ROW_JS = """id => { const r = document.querySelector(`[data-part='${id}']`), ours = r.querySelector('.ours'), theirs = r.querySelector('.theirs');
    const box = e => { const b = e.getBoundingClientRect(); return {top: Math.round(b.top), left: Math.round(b.left), right: Math.round(b.right), bottom: Math.round(b.bottom), width: Math.round(b.width)}; };
    const line = ours.querySelector('.line'), said = theirs.querySelector('.judged li, .said, p');
    return {row: box(r), ours: box(ours), theirs: box(theirs), ourSize: parseFloat(getComputedStyle(line).fontSize), theirSize: parseFloat(getComputedStyle(said).fontSize),
            foldShown: [...r.querySelectorAll('details > :not(summary)')].some(e => e.checkVisibility())}; }"""


def test_at_desktop_width_each_row_spans_the_screen_with_ours_and_the_leaders_side_by_side_at_a_readable_size(tmp_path, chromium):
    p, b, page = _open(tmp_path, DESKTOP)
    try:
        rows = [page.evaluate(ROW_JS, pid) for pid in ("M1", "D1")]
        scroll = page.evaluate("document.documentElement.scrollWidth")
    finally:
        _close(p, b)
    for r in rows:
        assert r["row"]["width"] >= DESKTOP - 2 * 48                                               # the full width, not a narrow centre column
        assert abs(r["ours"]["top"] - r["theirs"]["top"]) <= 1 and r["ours"]["right"] <= r["theirs"]["left"]      # ours on the left, theirs beside it
        assert r["ourSize"] >= 18 and r["theirSize"] >= 15 and not r["foldShown"]
    assert scroll <= DESKTOP


def test_on_a_phone_each_row_stacks_ours_above_the_leaders_and_nothing_scrolls_sideways(tmp_path, chromium):
    p, b, page = _open(tmp_path, PHONE)
    try:
        r = page.evaluate(ROW_JS, "M1")
        scroll = page.evaluate("document.documentElement.scrollWidth")
    finally:
        _close(p, b)
    assert r["theirs"]["top"] >= r["ours"]["bottom"] - 1 and abs(r["ours"]["left"] - r["theirs"]["left"]) <= 1
    assert r["ourSize"] >= 17 and scroll <= PHONE and not r["foldShown"]


def test_every_fold_is_closed_when_the_page_opens_and_one_click_opens_it(tmp_path, chromium):
    p, b, page = _open(tmp_path, DESKTOP)
    try:
        closed = page.evaluate("[...document.querySelectorAll('details')].every(d => !d.open)")
        count = page.evaluate("document.querySelectorAll('details').length")
        page.click("[data-part='M1'] details > summary")
        opened = page.evaluate("document.querySelector(\"[data-part='M1'] details\").open")
        shown = page.inner_text("[data-part='M1'] details")
    finally:
        _close(p, b)
    assert closed and count >= len(ROWS) + len(FOLDED) and opened and "来源等级" in shown


def test_the_link_to_the_questions_opens_their_fold(tmp_path, chromium):
    p, b, page = _open(tmp_path, DESKTOP)
    try:
        page.click("header a[href='#questions']")
        opened = page.evaluate("document.querySelector('#questions details').open")
    finally:
        _close(p, b)
    assert opened
