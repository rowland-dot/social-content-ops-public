"""Issue 36 on the conversion page: the fold under each main image and detail screen reads plainly. Per line: its plain name, then at most three short parts, each on
its own row (where the words came from, the leader line it was held to and then our reason, the warnings still open); no internal code, file path, grade word or
repeat; the leader list is one counted line per leader. Stand-in data only (tests/tmall_fixture_advice.py)."""
import html as htmllib
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import pytest
import tmall_advice, tmall_plan, tmall_rules
import tmall_page as pg
from tmall_fixture_advice import good_advice, good_sheet, good_evidence, brand_quote, leader_quote, WEB, SITE, WEB_PATH

RULES = tmall_rules.load()
ROWS = ["M1", "M2", "M3", "M4", "M5", "D1", "D2", "D3", "D4", "D5"]
WEB_TITLE = "the brand's website capture"        # the stand-in catalog's "what it is" for the website capture
PLAIN_SOURCE = "知识库里的一份资料"

def part(a, pid): return next(p for p in a["main_images"] + a["detail_screens"] if p["id"] == pid)
def card(a, cid): return next(c for c in a["cards"] if c["id"] == cid)

def build(a, evidence=None, tmp_path=None):
    """The page as the page command builds it: evidence links and titles, then the computed notes."""
    linked = pg.with_links(a, Path(tmp_path or "."), evidence or good_evidence())
    return pg.build_advice(pg.with_notes(linked, tmall_advice.notes(a, good_sheet(), RULES)))

def fold(text, pid):
    start = text.index(f"<div class='part' data-part='{pid}'")
    start = text.index("<details class='more'>", start)
    return text[start:text.index("</details>", start) + len("</details>")]

def visible(markup):
    return htmllib.unescape(re.sub(r"<[^>]+>", "\n", markup))

def line_block(text, pid, lid):
    f = fold(text, pid)
    start = f.index(f"data-fold-line='{lid}'")
    end = f.find("data-fold-line=", start + 10)
    return f[start:end if end != -1 else len(f)]

def offending():
    """A file that used to print every complaint: a red card on a line, an effect line on a card that is not green, a red card placed on an image."""
    a = good_advice()
    part(a, "M1")["copy"][0].update(card="K9", kind="effect")
    part(a, "M4")["copy"][0]["kind"] = "effect"
    card(a, "K9")["placement"] = "M2"
    return a

FORBIDDEN = [re.compile(p) for p in (r"\b(?:green|red|effect|number|card)\b", r"卡\s*K\d", "卖点卖点", "不是 green", r"版面[A-Z]的", r"[（(][A-Za-z]\d+[）)]",
                                     r"\.md\b", r"\b\d\d-[a-z][a-z-]*/", r"KB-[A-Z]")]

# ---- no code, path or grade word in any fold ---------------------------------------------------------------------------------------------------

def test_no_fold_shows_a_slot_id_layout_letter_grade_word_card_code_doubled_word_or_path(tmp_path):
    a = offending()
    part(a, "M3")["copy"][0]["source_quote"] = [brand_quote(WEB_PATH, SITE["K3"])]          # a quote that cites its file by path
    text = build(a, tmp_path=tmp_path)
    for pid in ROWS:
        seen = visible(fold(text, pid)).replace("tmall-rules.md", "")          # the skill's own rules file is the named source of a wording warning (issue 18's tests need it); it is no knowledge-base path
        for pattern in FORBIDDEN:
            assert not pattern.search(seen), (pid, pattern.pattern, pattern.search(seen).group(0))

def test_each_line_is_named_by_its_place_only(tmp_path):
    text = build(good_advice(), tmp_path=tmp_path)
    for pid in ROWS:
        names = re.findall(r"<p class='copyline'>(.*?)</p>", fold(text, pid), re.S)
        assert names and all(re.fullmatch(r"第\d+句", n) or n.startswith("第") and "预留位" in n for n in names), (pid, names)
        assert not re.search(r"必要|多余|标题槽|版面", "".join(names))

# ---- where the words came from -----------------------------------------------------------------------------------------------------------------

def test_a_knowledge_base_quote_is_named_by_the_catalog_title_of_its_file(tmp_path):
    seen = visible(line_block(build(good_advice(), tmp_path=tmp_path), "M3", "M3.1"))
    assert WEB_TITLE in seen and SITE["K3"] in seen and "KB-WEB" not in seen

def test_a_quote_that_cites_its_file_by_path_is_named_by_the_catalog_title_not_the_path(tmp_path):
    a = good_advice(); part(a, "M3")["copy"][0]["source_quote"] = [brand_quote(WEB_PATH, SITE["K3"])]
    seen = visible(line_block(build(a, tmp_path=tmp_path), "M3", "M3.1"))
    assert WEB_TITLE in seen and WEB_PATH not in seen and "05-research" not in seen and ".md" not in seen

def evidence_for(tmp_path, summary, file_text):
    """A catalog with one website file (its summary as given) and the file itself in a stand-in brand folder."""
    (tmp_path / "05-x").mkdir(parents=True, exist_ok=True)
    (tmp_path / "05-x" / "page.md").write_text(file_text, encoding="utf-8")
    row = f"KB-P1 | 05 | demo | web | 2026-11-02 | current | 05-x/page.md | {summary} | \n"
    return {**tmall_advice.load_evidence("", row), "brand_dir": tmp_path}

def one_quote(ref):
    a = good_advice(); part(a, "M3")["copy"][0]["source_quote"] = [brand_quote(ref, SITE["K3"])]
    return a

def test_a_file_with_no_catalog_title_is_named_by_its_first_heading(tmp_path):
    ev = evidence_for(tmp_path, "", "# 官网：产品页\n\nSourced from pasture-fed Australian herds.\n")
    seen = visible(line_block(build(one_quote("05-x/page.md"), ev, tmp_path), "M3", "M3.1"))
    assert "官网：产品页" in seen and "05-x" not in seen and "page.md" not in seen

def test_a_file_with_neither_title_nor_heading_is_named_in_plain_words_never_by_path(tmp_path):
    ev = evidence_for(tmp_path, "", "Sourced from pasture-fed Australian herds.\n")
    for ref in ("05-x/page.md", "KB-P1", "page.md", "05-x/not-in-the-catalog.md"):
        seen = visible(line_block(build(one_quote(ref), ev, tmp_path), "M3", "M3.1"))
        assert PLAIN_SOURCE in seen, ref
        assert not any(bad in seen for bad in ("05-x", "page.md", "KB-P1", ".md")), (ref, seen)

def test_a_catalog_title_loses_the_triple_gaps_the_catalog_uses_between_its_parts(tmp_path):
    ev = evidence_for(tmp_path, "Grass-Fed Bovine Collagen Powder   Peptan   Acme (acme.example, captured 2026-10-29)", "x")
    seen = visible(line_block(build(one_quote("KB-P1"), ev, tmp_path), "M3", "M3.1"))
    assert "Grass-Fed Bovine Collagen Powder | Peptan | Acme (acme.example, captured 2026-10-29)" in seen

def test_several_quotes_from_one_file_are_all_shown_and_the_file_is_named_once(tmp_path):
    a = good_advice()
    part(a, "M3")["copy"][0]["source_quote"] = [brand_quote(WEB, SITE["K3"]), brand_quote(WEB, SITE["K1"]), brand_quote(WEB, SITE["K4"])]
    block = line_block(build(a, tmp_path=tmp_path), "M3", "M3.1")
    seen = visible(block)
    assert all(SITE[k] in seen for k in ("K3", "K1", "K4"))
    assert seen.count(WEB_TITLE) == 1, seen
    assert block.count("data-fpart='source'") == 1

def test_a_second_source_gets_its_own_name_in_the_same_part_and_the_rank_stays(tmp_path):
    block = line_block(build(good_advice(), tmp_path=tmp_path), "M1", "M1.1")
    seen = visible(block)
    assert "来源等级：" in seen and pg.RANK_ZH["competitor"] in seen
    assert "一勺搞定全天营养" in seen and WEB_TITLE in seen and "竞品" in seen
    assert block.count("data-fpart='source'") == 1 and "data-source-rank='competitor'" in block

def test_the_worked_basis_joins_the_source_part_and_the_why_still_favours_text_joins_the_reason(tmp_path):
    a = good_advice(); ln = part(a, "M5")["copy"][0]
    assert ln["worked"]["basis"]
    ln["why_still_favours"] = "数字比领先者小，但每天的价格写得更清楚"
    block = line_block(build(a, tmp_path=tmp_path), "M5", "M5.1")
    source, review = (re.search(rf"<div class='fpart'[^>]*data-fpart='{k}'.*?(?=<div class='fpart'|\Z)", block, re.S).group(0) for k in ("source", "review"))
    assert ln["worked"]["basis"] in visible(source) and "每天的价格写得更清楚" in visible(review)

# ---- the leader line, then our reason, apart ---------------------------------------------------------------------------------------------------

def test_the_leader_line_and_our_reason_are_separate_blocks_in_one_part(tmp_path):
    a = good_advice(); part(a, "M1")["copy"][0]["review"]["theirs_has"] = ["一句话讲清用量"]
    block = line_block(build(a, tmp_path=tmp_path), "M1", "M1.1")
    review = re.search(r"<div class='fpart'[^>]*data-fpart='review'.*?(?=<div class='fpart'|\Z)", block, re.S).group(0)
    assert "data-against='M1.1'" in review
    leader, reason, lacks = (re.search(rf"<(p|div) class='{k}'.*?</\1>", review, re.S) for k in ("against-leader", "against-reason", "theirs-has"))
    assert leader and reason and lacks
    assert review.index(leader.group(0)) < review.index(reason.group(0)) < review.index(lacks.group(0))
    assert part(a, "M1")["copy"][0]["against"]["text"] in visible(leader.group(0))
    assert "不弱于" in visible(reason.group(0)) and "领先者在这一位置写的是泛泛的好处" in visible(reason.group(0))
    assert "对方有、我们没有：一句话讲清用量" in visible(lacks.group(0))
    assert "领先者在这一位置" not in visible(leader.group(0))

def test_in_the_browser_the_reasons_box_starts_below_the_leader_lines_box(tmp_path, chromium):
    from playwright.sync_api import sync_playwright
    (tmp_path / "page.html").write_text(build(good_advice(), tmp_path=tmp_path), encoding="utf-8")
    p = sync_playwright().start()
    try:
        b = p.chromium.launch(args=["--no-sandbox"])
        for width in (1280, 375):
            page = b.new_page(viewport={"width": width, "height": 900}); page.goto((tmp_path / "page.html").as_uri())
            page.evaluate("document.querySelectorAll('details.more').forEach(d => d.open = true)")
            boxes = page.evaluate("""() => [...document.querySelectorAll('[data-against]')].map(a => {
                const l = a.querySelector('.against-leader').getBoundingClientRect(), r = a.querySelector('.against-reason').getBoundingClientRect();
                return {id: a.dataset.against, leaderBottom: l.bottom, reasonTop: r.top}})""")
            assert boxes
            for x in boxes:
                assert x["reasonTop"] >= x["leaderBottom"] - 0.5, (width, x)
            page.close()
        b.close()
    finally:
        p.stop()

# ---- warnings, once and plain ------------------------------------------------------------------------------------------------------------------

def test_a_fold_whose_line_carries_the_same_warning_twice_shows_it_once(tmp_path):
    a = good_advice(); note = part(a, "M2")["copy"][0]["notes"][0]
    part(a, "M2")["copy"][0]["notes"] = [dict(note), dict(note)]
    seen = visible(line_block(build(a, tmp_path=tmp_path), "M2", "M2.1"))
    assert seen.count(note["safer"]) == 1, seen

def test_a_computed_warning_that_repeats_a_written_one_is_shown_once(tmp_path):
    a = offending()
    computed = [n for n in tmall_advice.notes(a, good_sheet(), RULES) if n["kind"] == "red_card"]
    assert computed
    n = computed[0]; part(a, "M1")["copy"][0]["notes"] = [{"rule": n["rule"], "source": n["source"], "safer": n["safer"]}]
    seen = visible(line_block(build(a, tmp_path=tmp_path), "M1", "M1.1"))
    assert seen.count(n["safer"]) == 1, seen

def test_warnings_name_the_card_as_a_selling_point_in_plain_chinese(tmp_path):
    text = build(offending(), tmp_path=tmp_path)
    seen = visible(line_block(text, "M1", "M1.1"))
    assert "卖点「最有效」" in seen and "未证实" in seen and "效果类文案" in seen

def test_the_warnings_part_is_absent_when_a_line_has_no_warning(tmp_path):
    a = good_advice()
    for p in a["main_images"] + a["detail_screens"]:
        for ln in p["copy"]: ln.pop("notes", None)
    block = line_block(pg.build_advice(a), "M3", "M3.1")
    assert "data-fpart='warnings'" not in block

# ---- the note writers: plain Chinese, card id kept ---------------------------------------------------------------------------------------------

PLAIN_ONLY = re.compile(r"\b(?:green|red|yellow|effect|number|scene|fact|price|emotion)\b")

def card_notes():
    a = offending(); s = good_sheet()
    check = [n for n in tmall_advice.notes(a, s, RULES) if n["kind"] in ("red_card", "number_grade", "red_placed")]
    plan = [n for n in tmall_plan.notes(tmall_advice.build_plan(a, s), s, RULES) if n["kind"] in ("red_card", "number_grade", "red_placed")]
    return check, plan

@pytest.mark.parametrize("which", [0, 1])
def test_the_card_notes_from_the_advice_check_and_the_plan_check_are_plain_and_keep_the_card_id(which):
    notes = card_notes()[which]
    assert {n["kind"] for n in notes} == {"red_card", "number_grade", "red_placed"}, [n["kind"] for n in notes]
    for n in notes:
        for field in ("rule", "source", "safer"):
            assert not PLAIN_ONLY.search(n[field]), (n["kind"], field, n[field])
            assert "不是 green" not in n[field] and "卡 K" not in n[field].replace("卖点卡 K", "")
        assert re.search(r"K\d+", n["rule"]), n["rule"]                  # the note tests look for the card id in the rule text
        assert "卖点卡" in n["rule"] or "卖点卡" in n["source"]
    effect = next(n for n in notes if n["kind"] == "number_grade")
    assert "效果类文案" in effect["rule"]

def test_the_check_report_page_shows_the_plain_wording(tmp_path):
    notes = [n for n in card_notes()[1]]
    report = {"complete": True, "passed": True, "failed": [], "missing": [], "results": {"gather": {"verdict": "advice", "notes": notes}}}
    from tmall_checks import CHECKS
    report["results"] = {CHECKS[0]: {"verdict": "advice", "notes": [{k: n[k] for k in ("rule", "source", "safer")} for n in notes]}}
    seen = visible(pg.build_check_report({"M1": report}))
    assert "效果类文案" in seen and not PLAIN_ONLY.search(seen) and "不是 green" not in seen

def test_the_page_naming_leaves_no_selling_point_word_in_front_of_a_selling_points_name():
    names = pg._Names(good_advice())
    plain = names.plain("引用了未证实（红）的卖点卡 K9，卖点卡 K4 的证据等级，卡 K3，卖点 K2")
    assert "卖点卖点" not in plain
    assert plain.count("卖点「") == 4, plain

# ---- the leaders' column of the fold: one counted line per leader -----------------------------------------------------------------------------

def eight_promo(a):
    e = next(e for e in part(a, "M1")["leaders"] if e.get("slots"))
    base = e["slots"][0]
    e["slots"] = [{**base, "id": f"s{n}", "role": "promo", "text": f"优惠{n}"} for n in range(1, 9)]
    e["text"] = " / ".join(s["text"] for s in e["slots"])
    return e

def test_a_leader_whose_slots_repeat_one_role_eight_times_shows_the_role_once_with_its_count(tmp_path):
    a = good_advice(); e = eight_promo(a)
    seen = visible(fold(build(a, tmp_path=tmp_path), "M1"))
    assert seen.count("价格或促销条 ×8") == 1 and "价格或促销条、价格或促销条" not in seen and seen.count("价格或促销条") == 1, seen

def test_a_leaders_line_is_its_brand_its_kind_in_chinese_and_each_role_once_with_a_count(tmp_path):
    a = good_advice(); e = eight_promo(a)
    e["slots"] += [{**e["slots"][0], "id": "s9", "role": "headline", "text": "一勺搞定"}]
    e["kind"] = "price"
    text = build(a, tmp_path=tmp_path)
    items = re.findall(r"<li>(.*?)</li>", re.search(r"<ul class='sources'>.*?</ul>", fold(text, "M1"), re.S).group(0), re.S)
    mine = next(visible(i) for i in items if e["brand"] in i)
    flat = re.sub(r"\s+", "", mine)
    assert e["brand"] in mine and "价格" in mine and "价格或促销条×8" in flat and "大字标题" in mine
    assert "×1" not in flat and "price" not in mine

def test_a_leader_with_no_recorded_slots_keeps_its_evidence_picture(tmp_path):
    a = good_advice(); part(a, "M1")["leaders"].append(
        {"brand": "Acme", "item_id": "333", "ref": "KB-IMG-A2", "text": "not_recorded", "kind": "scene", "screen": 1})
    text = fold(build(a, tmp_path=tmp_path), "M1")
    assert "data-item='333'" in text

# ---- the fold stays closed, small and muted ----------------------------------------------------------------------------------------------------

def test_every_fold_is_closed_when_the_page_opens_and_holds_the_source_grade(tmp_path):
    text = build(good_advice(), tmp_path=tmp_path)
    for pid in ROWS:
        f = fold(text, pid)
        assert f.startswith("<details class='more'>") and "来源等级" in f, pid

def test_no_line_has_more_than_three_parts_below_its_name(tmp_path):
    text = build(offending(), tmp_path=tmp_path)
    for pid in ROWS:
        f = fold(text, pid)
        for chunk in f.split("data-fold-line=")[1:]:
            assert len(re.findall(r"data-fpart='", chunk)) <= 3, (pid, chunk[:80])

def test_the_style_sheet_sets_the_folds_parts_small_muted_and_each_on_its_own_row():
    css = pg.build_advice(good_advice())
    part_rule = re.search(r"(?<![\w-])\.fpart\{([^}]*)\}", css)
    assert part_rule and "display:block" in part_rule.group(1) and "color:var(--muted)" in part_rule.group(1) and "font-size:13px" in part_rule.group(1)
    for k in ("against-leader", "against-reason"):
        assert re.search(rf"\.{k}\{{[^}}]*display:block", css), k

def test_the_fold_holds_no_words_for_the_image(tmp_path):
    a = good_advice()
    text = build(a, tmp_path=tmp_path)
    for pid in ROWS:
        assert "class='line'" not in fold(text, pid), pid
