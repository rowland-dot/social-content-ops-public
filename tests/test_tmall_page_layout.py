"""The conversion page as the browser lays it out, at 1440, 375 and 360 px. Issue 27 replaced issue 16's centred column: the rows to approve use
the full width and everything else is folded, so the tests that read folded parts open every fold first. Stand-in data only (the advice fixture
the other page tests use). The content tests stay in test_tmall_page.py; the row and fold rules themselves are in test_tmall_page_approval.py."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS))

import pytest
import tmall_page as pg
from tmall_fixture_advice import good_advice
import tmall_layers as ly

DESKTOP = 1440
WIDTHS = (360, 375)
BOXES_JS = """sels => Object.fromEntries(sels.map(s => { const x = document.querySelector(s); if (!x) return [s, null];
    const b = x.getBoundingClientRect(); return [s, {top: Math.round(b.top), left: Math.round(b.left), right: Math.round(b.right), bottom: Math.round(b.bottom), width: Math.round(b.width)}]; }))"""
OPEN_ALL = "() => document.querySelectorAll('details').forEach(d => d.open = true)"

def _advice_page(tmp_path, width, changed=None, advice=None, open_all=True):
    from playwright.sync_api import sync_playwright
    (tmp_path / "advice.html").write_text(pg.build_advice(advice or good_advice(), changed), encoding="utf-8")
    p = sync_playwright().start()
    b = p.chromium.launch(args=["--no-sandbox"]); page = b.new_page(viewport={"width": width, "height": 800})
    page.goto((tmp_path / "advice.html").as_uri())
    if open_all:
        page.evaluate(OPEN_ALL)
    return p, b, page

def _close(p, b):
    b.close(); p.stop()

def test_the_page_uses_the_full_width_at_1440_and_prose_in_the_folds_stays_readable(tmp_path, chromium):
    p, b, page = _advice_page(tmp_path, DESKTOP)
    try:
        box = page.evaluate(BOXES_JS, ["main"])["main"]
        ratios = page.evaluate("""() => [...document.querySelectorAll('.fold-body p, .fold-body dd, .fold-body li')].map(e =>
            e.getBoundingClientRect().width / parseFloat(getComputedStyle(e).fontSize))""")
    finally:
        _close(p, b)
    assert box is not None and box["width"] >= DESKTOP - 2 and box["left"] <= 1
    assert ratios and max(ratios) <= 45.5                  # no prose line in a fold wider than about 45 Chinese characters

def test_the_diagnosis_follows_the_rows_and_the_header_carries_only_the_name_and_the_questions_link(tmp_path, chromium):
    # issue 28: the summary that repeated the diagnosis, the counts and the questions is gone, and so is the banner of changed parts
    p, b, page = _advice_page(tmp_path, DESKTOP, ["M2"])
    try:
        got = page.evaluate("""() => { const d = document.querySelector('section#diagnosis');
            const follows = (a, b) => !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
            return {afterRows: follows(document.querySelector('#details'), d), text: d.innerText, header: document.querySelector('header').innerText,
                    link: !!document.querySelector("header a[href='#questions']"), summary: !!document.querySelector('.summary, #overview')}; }""")
    finally:
        _close(p, b)
    assert got["afterRows"] and got["link"] and not got["summary"]
    for words in ("页面先讲成分，买家看不到凭什么信，所以不下单。", "首屏没有一句话讲清是什么", "信任证明排在第4屏", "没有每天多少钱的算法"):
        assert words in got["text"], words
    lines = [l for l in got["header"].splitlines() if l.strip()]
    assert lines == ["demo-powder　转化与改写方案", "1 个问题待负责人定：批准文字而不回答，就按推荐答案。"]

def test_the_section_bar_looks_like_navigation_and_stays_in_view(tmp_path, chromium):
    p, b, page = _advice_page(tmp_path, DESKTOP)
    try:
        bar = page.evaluate("""() => { const n = document.querySelector('nav'), a = n && n.querySelector('a'); if (!a) return null;
            const ns = getComputedStyle(n), as = getComputedStyle(a);
            return {position: ns.position, line: as.textDecorationLine, bg: as.backgroundColor, pad: parseFloat(as.paddingLeft)}; }""")
    finally:
        _close(p, b)
    assert bar is not None and bar["position"] == "sticky" and bar["line"] == "none" and bar["pad"] >= 6 and bar["bg"] != "rgba(0, 0, 0, 0)"

def test_fixes_are_grouped_by_level_and_each_level_is_marked(tmp_path, chromium):
    p, b, page = _advice_page(tmp_path, DESKTOP)
    try:
        groups = page.evaluate("""() => Object.fromEntries([...document.querySelectorAll("section#fixes [data-level]")].map(g =>
            [g.getAttribute('data-level'), [[...g.querySelectorAll('[data-part]')].map(e => e.getAttribute('data-part')), (g.querySelector('.lv') || {}).textContent]]))""")
    finally:
        _close(p, b)
    assert groups == {"P0": [["X1", "X2"], "P0"], "P1": [["X3", "X4", "X5"], "P1"], "P2": [["X6", "X7"], "P2"]}

@pytest.mark.parametrize("width", (DESKTOP,) + WIDTHS)
def test_a_rewritten_screens_old_text_opens_from_its_fold_and_nothing_scrolls_sideways_with_every_fold_open(tmp_path, chromium, width):
    p, b, page = _advice_page(tmp_path, width)
    try:
        old = page.inner_text("[data-part='D1'] details")
        line = page.inner_text("[data-part='D1'] .ours")
        scroll = page.evaluate("document.documentElement.scrollWidth")
    finally:
        _close(p, b)
    assert "胶原蛋白很好" in old and "含I型和III型" in line and scroll <= width

def test_kept_rewritten_and_new_screens_carry_a_mark_in_their_own_colour_and_deleted_screens_are_listed_apart(tmp_path, chromium):
    p, b, page = _advice_page(tmp_path, DESKTOP)
    try:
        got = page.evaluate("""() => { const m = id => document.querySelector(`[data-part='${id}'] .mark`);
            const one = id => m(id) && [m(id).innerText, getComputedStyle(m(id)).backgroundColor];
            const del = document.querySelector("[data-part='删除']");
            return {kept: one('D2'), rewritten: one('D1'), added: one('D3'), reason: (document.querySelector("[data-part='D3'] details") || {}).innerText,
                    deletedApart: !!(del && del.closest('.deleted') && !del.closest('.rows'))}; }""")
    finally:
        _close(p, b)
    assert got["kept"][0] == "保留" and got["rewritten"][0] == "改写" and got["added"][0] == "新增"
    assert len({got["kept"][1], got["rewritten"][1], got["added"][1]}) == 3 and "买家常问上班怎么喝" in got["reason"]      # a new screen gives its reason in its fold
    assert got["deletedApart"]

@pytest.mark.parametrize("width", (DESKTOP,) + WIDTHS)
def test_the_five_main_images_are_five_rows_in_tmall_order_each_leading_with_its_copy(tmp_path, chromium, width):
    p, b, page = _advice_page(tmp_path, width)
    try:
        rows = page.evaluate("""() => [...document.querySelectorAll("section#mains .rows > [data-part^='M']")].map(e => { const r = e.getBoundingClientRect(), t = e.innerText;
            return {id: e.getAttribute('data-part'), top: Math.round(r.top), left: Math.round(r.left), t}; })""")
        scroll = page.evaluate("document.documentElement.scrollWidth")
    finally:
        _close(p, b)
    assert [c["id"] for c in rows] == ["M1", "M2", "M3", "M4", "M5"] and scroll <= width
    assert all(f"主图{i}" in c["t"] for i, c in enumerate(rows, 1))
    for c, copy in zip(rows, ("每日一勺 约10克", "第三方检测 报告编号T-001", "原料来自澳洲", "早晨冲一杯", "每天约6.63元")):
        assert c["t"].index(copy) < c["t"].index("点击理由") < c["t"].index("任务")      # copy lines, then (in the fold) click reason and doubt, then production notes
    assert len({c["left"] for c in rows}) == 1 and [c["top"] for c in rows] == sorted(c["top"] for c in rows)      # one row each, top to bottom

@pytest.mark.parametrize("section", ("blockers", "questions"))
def test_the_compliance_advice_and_the_questions_are_set_apart_from_the_other_folds(tmp_path, chromium, section):
    p, b, page = _advice_page(tmp_path, DESKTOP, open_all=False)
    try:
        look = page.evaluate("""() => Object.fromEntries(['fixes', 'calls', 'blockers', 'questions'].map(k =>
            [k, getComputedStyle(document.querySelector(`section#${k} > details > summary`)).backgroundColor]))""")
    finally:
        _close(p, b)
    others = {look["fixes"], look["calls"]}
    assert look[section] not in others and look["blockers"] != look["questions"]

@pytest.mark.parametrize("width", (DESKTOP, 375))
def test_every_text_colour_pair_on_the_conversion_page_meets_the_4_5_contrast_floor(tmp_path, chromium, width):
    p, b, page = _advice_page(tmp_path, width, ["M2"])
    try:
        pairs = page.evaluate("""() => [...document.querySelectorAll('body *')].filter(e => e.tagName !== 'SCRIPT' && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())).map(e => {
            const parse = c => (c.match(/[0-9.]+/g) || []).map(Number);
            let bg = null, n = e;
            while (n && !bg) { const c = parse(getComputedStyle(n).backgroundColor); if (c.length >= 3 && (c.length === 3 || c[3] > 0)) bg = c; n = n.parentElement; }
            return [e.className, parse(getComputedStyle(e).color).slice(0, 3), (bg || [255, 255, 255]).slice(0, 3)]; })""")
    finally:
        _close(p, b)
    seen = " ".join(cls for cls, _, _ in pairs)
    assert all(word in seen for word in ("mark", "lv", "rec", "line", "said", "who", "name", "verdict", "internal", "coverage", "asks"))     # the marks and blocks are among the pairs checked
    low = sorted({(cls, round(ly.contrast_ratio(fg, bg), 2)) for cls, fg, bg in pairs if ly.contrast_ratio(fg, bg) < 4.5})
    assert low == []


# ---- issue 17: the comparison table scrolls inside its own box, never the page --------------------------------------------------------------

LONG_UNBROKEN = "https://example.com/" + "ZhenNiuGuJiaoYuanDanBaiTaiFen2026" * 5

@pytest.mark.parametrize("width", WIDTHS)
def test_the_comparison_table_scrolls_inside_its_own_box_and_the_page_does_not_scroll_sideways(tmp_path, chromium, width):
    p, b, page = _advice_page(tmp_path, width)
    try:
        got = page.evaluate("""() => { const box = document.querySelector('#comparison .scrollbox'), t = box && box.querySelector('table');
            if (!t) return null;
            return {boxWidth: Math.round(box.getBoundingClientRect().width), boxScroll: box.scrollWidth, boxClient: box.clientWidth, tableWidth: Math.round(t.getBoundingClientRect().width),
                    overflow: getComputedStyle(box).overflowX, page: document.documentElement.scrollWidth}; }""")
    finally:
        _close(p, b)
    assert got is not None and got["page"] <= width and got["boxWidth"] <= width
    assert got["overflow"] in ("auto", "scroll") and got["tableWidth"] > got["boxWidth"] and got["boxScroll"] > got["boxClient"]      # the table is wider than the phone and scrolls in its box

@pytest.mark.parametrize("width", WIDTHS)
def test_long_unbroken_text_in_the_comparison_does_not_push_the_page_sideways(tmp_path, chromium, width):
    a = good_advice()
    a["comparison"]["rows"][0]["cells"][0]["text"] = LONG_UNBROKEN
    a["comparison"]["rows"][0]["ours"]["text"] = LONG_UNBROKEN
    a["gaps"][0]["evidence"][0]["ref"] = "KB-" + LONG_UNBROKEN
    p, b, page = _advice_page(tmp_path, width, advice=a)
    try:
        scroll = page.evaluate("document.documentElement.scrollWidth")
        shown = page.inner_text("#comparison").replace("\n", "")
    finally:
        _close(p, b)
    assert scroll <= width and shown.count(LONG_UNBROKEN) >= 2          # every character of the long text is on the page, none trimmed

def test_the_comparison_reads_as_a_table_at_1440_with_every_column_in_view_and_the_verdict_beside_its_point(tmp_path, chromium):
    p, b, page = _advice_page(tmp_path, DESKTOP)
    try:
        got = page.evaluate("""() => { const box = document.querySelector('#comparison .scrollbox'), r = e => e.getBoundingClientRect();
            const heads = [...box.querySelectorAll('thead th')].map(h => Math.round(r(h).right));
            const first = box.querySelector("tr[data-row] th"), v = first.querySelector('.verdict');
            return {fits: box.scrollWidth <= box.clientWidth + 1, heads, verdictInFirstColumn: r(v).left >= r(first).left && r(v).right <= r(first).right + 1,
                    thumbs: [...box.querySelectorAll('img.thumb')].map(i => Math.round(r(i).width))}; }""")
    finally:
        _close(p, b)
    assert got["fits"] and got["heads"] == sorted(got["heads"]) and got["verdictInFirstColumn"] and got["thumbs"] and max(got["thumbs"]) <= 96     # thumbnails stay small


@pytest.mark.parametrize("width", (DESKTOP,) + WIDTHS)
def test_each_main_image_shows_ours_beside_the_leaders_on_desktop_and_above_them_on_a_phone(tmp_path, chromium, width):
    # issues 18 and 27: our lines and the leaders' own words side by side where there is room, ours first; stacked where there is not; nothing sideways
    p, b, page = _advice_page(tmp_path, width, open_all=False)
    try:
        boxes = page.evaluate(BOXES_JS, ["[data-part='M1'] .ours", "[data-part='M1'] .theirs"])
        scroll = page.evaluate("document.documentElement.scrollWidth")
    finally:
        _close(p, b)
    ours, theirs = boxes["[data-part='M1'] .ours"], boxes["[data-part='M1'] .theirs"]
    assert ours is not None and theirs is not None and scroll <= width
    if width == DESKTOP:
        assert abs(ours["top"] - theirs["top"]) <= 1 and ours["right"] <= theirs["left"] + 1
    else:
        assert theirs["top"] >= ours["bottom"] - 1 and abs(ours["left"] - theirs["left"]) <= 1
