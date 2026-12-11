"""Issue 28: the conversion page takes its colours from the brand's own profile, shows no internal codes or long numbers, says each fact in one
place, and opens a picture in the page instead of sending the browser away. Stand-in data only (the advice fixture and a made-up palette)."""
import json
import re
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS))

import pytest
import tmall_page as pg
import tmall_layers as ly
from tmall_fixture_advice import good_advice

# a made-up brand: white ground, a blue that may take up to a fifth of the surface, near-black text, an orange accent only, and one secondary colour
STYLE = """# 内容风格
## 视觉风格
- **品牌色**：
  - 主色：白 #FFFFFF（约 50%）、蓝 #1D4E89（≤20%）、墨 #222831（约 20%）、橙 #F2A541（仅点缀，≤10%）
  - 辅色：绿 #2E7D5B
"""
PALE = "## 视觉风格\n- 主色：白 #FFFFFF、粉 #F7B6C8、黑 #111111\n"
CODE = re.compile(r"(?<![A-Za-z0-9])[MDKXRQSF]\d+(?![0-9])|\d{9,}|CX-[0-9a-f]{4,}")
FIELDS = ("calls", "comparison", "strategy_card", "deleted_screens", "gaps")


def visible(text: str) -> str:
    """The words a reader sees: no style, no script, no tags, no attributes."""
    text = re.sub(r"<(style|script)>.*?</\1>", "", text, flags=re.S)
    return re.sub(r"<[^>]+>", " ", text)


def hex_rgb(c: str):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def long_ids(a: dict) -> dict:
    """The stand-in file with real-length listing numbers, and a line of prose that names parts, cards, facts, a question and a file by code."""
    a = json.loads(json.dumps(a, ensure_ascii=False).replace("111", "714345084318").replace("222", "643730270234"))
    a["calls"].append({"text": "评价写进 D3，卡 K6–K7 先不放（F2），问题 Q1 等负责人，修改 X2 和合规提示 R1 照做，知识库 CX-7216d38 是旧稿，见 714345084318 第一张"})
    return a


# ---- colours from the brand's profile ----------------------------------------------------------------------------------------------------------

def test_the_colours_come_from_the_profile_by_role():
    c = pg.brand_colours(STYLE)
    assert (c["ground"], c["ink"], c["brand"], c["accent"]) == ("#ffffff", "#222831", "#1d4e89", "#f2a541")


def test_a_profile_without_colours_gets_the_quiet_neutral_set():
    assert pg.brand_colours("# 内容风格\n## 视觉风格\n极简\n") == pg.NEUTRAL_COLOURS
    assert pg.brand_colours("") == pg.NEUTRAL_COLOURS


def test_a_pale_brand_colour_is_darkened_until_text_set_in_it_reads():
    c = pg.brand_colours(PALE)
    assert ly.contrast_ratio(hex_rgb(c["brand"]), (255, 255, 255)) >= 4.5 and c["brand"] != "#f7b6c8"


def test_the_page_is_painted_with_the_brand_colours_and_none_built_in():
    text = pg.build_advice(good_advice(), colours=pg.brand_colours(STYLE))
    assert "--brand:#1d4e89" in text and "--accent:#f2a541" in text and "--ink:#222831" in text
    plain = pg.build_advice(good_advice())
    assert "#1d4e89" not in plain and "#1f4a3b" not in plain                     # the old built-in green is gone; no colours, the neutral set


def test_the_advice_command_reads_the_colours_from_the_brands_profile(tmp_path, monkeypatch):
    import os, subprocess
    import tmall_common as common
    from tmall_fixture_advice import good_sheet, write_stand_in_kb
    kb = write_stand_in_kb(tmp_path / "kb")
    (kb / "profile" / "style.md").write_text(STYLE, encoding="utf-8")
    folder = tmp_path / "product"; folder.mkdir()
    common.write_json(folder / "fact-sheet.json", good_sheet()); common.write_json(folder / "conversion-advice.json", good_advice())
    r = subprocess.run([sys.executable, str(SCRIPTS / "tmall_page.py"), "advice", str(folder)], capture_output=True, text=True,
                       env={**os.environ, "TMALL_BRAND_DIR": str(kb)})
    assert r.returncode == 0, r.stderr
    assert "--brand:#1d4e89" in (folder / pg.ADVICE_PAGE).read_text(encoding="utf-8")


@pytest.mark.parametrize("style", (STYLE, PALE, ""), ids=("brand", "pale", "none"))
@pytest.mark.parametrize("width", (1440, 390))
def test_every_text_colour_pair_meets_the_4_5_floor_whatever_the_brand(tmp_path, chromium, style, width):
    from playwright.sync_api import sync_playwright
    (tmp_path / "a.html").write_text(pg.build_advice(good_advice(), ["M2", "K6", "X1"], colours=pg.brand_colours(style)), encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"]); page = b.new_page(viewport={"width": width, "height": 900})
        page.goto((tmp_path / "a.html").as_uri())
        page.evaluate("() => document.querySelectorAll('details').forEach(d => d.open = true)")
        pairs = page.evaluate("""() => [...document.querySelectorAll('body *')].filter(e => !['SCRIPT', 'STYLE'].includes(e.tagName) && e.checkVisibility()
                && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())).map(e => {
            const parse = c => (c.match(/[0-9.]+/g) || []).map(Number);
            let bg = null, n = e;
            while (n && !bg) { const c = parse(getComputedStyle(n).backgroundColor); if (c.length >= 3 && (c.length === 3 || c[3] > 0)) bg = c; n = n.parentElement; }
            return [e.className || e.tagName, parse(getComputedStyle(e).color).slice(0, 3), (bg || [255, 255, 255]).slice(0, 3)]; })""")
        marks = page.evaluate("""() => [...document.querySelectorAll('.part.changed')].map(e => { const m = e.querySelector('.name, h3');
            const s = getComputedStyle(m, '::after'); return [s.content, s.color, s.backgroundColor]; })""")
        b.close()
    low = sorted({(cls, round(ly.contrast_ratio(fg, bg), 2)) for cls, fg, bg in pairs if ly.contrast_ratio(fg, bg) < 4.5})
    assert pairs and low == []
    parse = lambda c: [float(x) for x in re.findall(r"[0-9.]+", c)][:3]
    assert marks and all(ly.contrast_ratio(parse(fg), parse(bg)) >= 4.5 for _, fg, bg in marks)       # the small changed mark reads too


# ---- no banner of codes, no codes anywhere ----------------------------------------------------------------------------------------------------

def test_the_changed_parts_banner_is_gone_and_a_changed_row_keeps_one_small_plain_mark():
    text = pg.build_advice(good_advice(), ["M2", "K6", "calls", "strategy_card"])
    seen = visible(text)
    assert "本次改动" not in seen and not any(f in seen for f in FIELDS)
    assert "<div class='part changed' data-part='M2'>" in text and "<div class='part changed' data-part='M1'>" not in text
    assert "本轮改过" in text                                                       # the one plain word the mark carries


def test_no_internal_code_or_long_number_is_shown_and_parts_are_named_in_plain_chinese():
    seen = visible(pg.build_advice(long_ids(good_advice()), ["M2"]))
    assert CODE.findall(seen) == []
    assert not any(f in seen for f in FIELDS)
    for plain in ("主图1", "详情第3屏", "卖点「含I型和III型」", "BrandA", "BrandB"):
        assert plain in seen, plain


def test_a_brand_with_two_listings_is_told_apart_plainly_and_never_by_its_number():
    a = good_advice()
    a["main_images"][0]["leaders"].append({"brand": "BrandA", "item_id": "999999999999", "ref": "999999999999_main_00.jpg", "text": "另一款的字",
                                           "kind": "fact", "blocks": [{"role": "hook", "text": "另一款的字"}]})
    seen = visible(pg.build_advice(a))
    assert "999999999999" not in seen and "第1款" in seen and "第2款" in seen


# ---- one fact, one place ------------------------------------------------------------------------------------------------------------------------

def test_each_fact_is_said_in_one_place():
    a = good_advice()
    seen = visible(pg.build_advice(a))
    once = [a["diagnosis"]["sentence"], *a["diagnosis"]["top_dropoffs"], "批准文字而不回答", "评价和问大家", "我们的文案", a["questions"][0]["text"]]
    assert {w: seen.count(w) for w in once} == {w: 1 for w in once}
    assert "id='overview'" not in pg.build_advice(a) and "摘要" not in seen          # the summary only repeated the sections under it
    for line in ("每日一勺 约10克", "含I型和III型"):                                      # our line is shown in its row and not again in its own fold
        assert seen.count(line) <= 2, line                                              # (once more only where a fix or a card states the same words)


def test_folds_carry_no_boxed_colour_and_no_coloured_dots(tmp_path, chromium):
    from playwright.sync_api import sync_playwright
    text = pg.build_advice(good_advice())
    assert not any(dot in text for dot in "🟢🟡🔴")
    (tmp_path / "a.html").write_text(text, encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"]); page = b.new_page(viewport={"width": 1440, "height": 900})
        page.goto((tmp_path / "a.html").as_uri())
        page.evaluate("() => document.querySelectorAll('details').forEach(d => d.open = true)")
        fills = page.evaluate("() => [...document.querySelectorAll('.quotes, ul.lnotes')].map(e => getComputedStyle(e).backgroundColor)")
        b.close()
    assert fills and set(fills) == {"rgba(0, 0, 0, 0)"}


# ---- a picture opens in the page ----------------------------------------------------------------------------------------------------------------

def test_an_image_link_opens_in_a_window_on_the_page_and_closes_by_button_escape_or_outside_click(tmp_path, chromium):
    from playwright.sync_api import sync_playwright
    from PIL import Image
    Image.new("RGB", (400, 400), "white").save(tmp_path / "222_main_00.jpg")
    (tmp_path / "a.html").write_text(pg.build_advice(good_advice()), encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"]); page = b.new_page(viewport={"width": 1440, "height": 900})
        page.goto((tmp_path / "a.html").as_uri())
        start = page.url
        link = "#comparison a.ev[href='222_main_00.jpg']"
        is_open = "() => !!document.querySelector('dialog[open]')"
        page.click("#comparison > details > summary")
        page.click(link)
        opened = page.evaluate(is_open)
        shown = page.evaluate("() => document.querySelector('dialog[open] img').getAttribute('src')")
        page.keyboard.press("Escape"); by_escape = not page.evaluate(is_open)
        page.focus(link); page.keyboard.press("Enter"); by_keyboard = page.evaluate(is_open)
        page.click("dialog[open] button"); by_button = not page.evaluate(is_open)
        page.click(link); page.mouse.click(5, 5); by_outside = not page.evaluate(is_open)
        stayed = page.url == start
        b.close()
    assert opened and shown == "222_main_00.jpg" and by_escape and by_keyboard and by_button and by_outside and stayed
