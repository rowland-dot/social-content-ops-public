import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

from html.parser import HTMLParser
from PIL import Image
import pytest
import tmall_page as pg
from tmall_fixture_advice import good_advice, good_sheet, write_stand_in_kb

@pytest.fixture(autouse=True)
def stand_in_knowledge_base(tmp_path_factory, monkeypatch):
    """The check on a folder finds the brand's knowledge-base folder through TMALL_BRAND_DIR (issue 17); here it is a made-up one."""
    monkeypatch.setenv("TMALL_BRAND_DIR", str(write_stand_in_kb(tmp_path_factory.mktemp("kb"))))

class Collect(HTMLParser):
    def __init__(self): super().__init__(); self.tags = []
    def handle_starttag(self, tag, attrs): self.tags.append((tag, dict(attrs)))

def parse(text): c = Collect(); c.feed(text); return c.tags

import tmall_common as common

def ok(folder, image):
    """A passed report for these exact image bytes, as tmall_checks.gather writes it."""
    import tmall_checks
    results = {c: {"check": c, "verdict": "pass", "method": "measured", "evidence": "crop.png" if c in tmall_checks.LOOKED else None} for c in tmall_checks.CHECKS}
    return {"complete": True, "passed": True, "image_sha256": common.sha256(folder / image), "results": results, "missing": [], "failed": []}

def product(tmp_path, n_main=2, n_detail=2):
    for i in range(1, n_main + 1): Image.new("RGB", (800, 800), "white").save(tmp_path / f"m{i}.png")
    for i in range(1, n_detail + 1): Image.new("RGB", (790, 600), "white").save(tmp_path / f"d{i}.png")
    items = [{"id": f"M{i}", "kind": "main", "image": f"m{i}.png", "copy": f"文案{i}", "sources": [f"fact {i}: website"]} for i in range(1, n_main + 1)]
    items += [{"id": f"D{i}", "kind": "detail", "image": f"d{i}.png", "copy": f"详情{i}", "sources": [f"fact {i}: price list"]} for i in range(1, n_detail + 1)]
    return items

def passed(tmp_path, items):
    return {i["id"]: ok(tmp_path, i["image"]) for i in items}

def test_page_shows_every_image_with_its_copy_and_its_sources_at_phone_width(tmp_path):
    items = product(tmp_path)
    html_text = pg.build_approval(tmp_path, items, passed(tmp_path, items))
    tags = parse(html_text)
    assert sum(1 for t, a in tags if "main-image" in a.get("class", "")) == 2
    assert sum(1 for t, a in tags if "detail-screen" in a.get("class", "")) == 2
    assert "文案1" in html_text and "fact 2: price list" in html_text and "width:375px" in html_text.replace(" ", "")
    for t, a in tags:
        if t == "img":
            assert not a["src"].startswith(("/", "http")) and (tmp_path / a["src"]).is_file()
            assert a["alt"]                                       # the image's words are its text alternative
    assert "lang='zh'" in html_text and "max-width:420px" in html_text
    assert ".phone{width:375px;max-width:100%" in html_text          # a 360 px phone must not scroll sideways (audit pass 3: the page was 375 px wide at a 360 px screen)

ADVICE_NOTE = {"rule": "极限词或绝对化用语：最佳", "source": "tmall-rules.md words.banned", "safer": "写第三方检测报告编号T-001", "where": "M1", "kind": "banned"}

def with_advice(report):
    results = dict(report["results"], compliance_tmall_rules={"check": "compliance_tmall_rules", "verdict": "advice", "method": "measured", "evidence": None,
                                                              "note": ADVICE_NOTE["rule"], "notes": [ADVICE_NOTE]})
    return dict(report, results=results, advice=["compliance_tmall_rules"])

def test_an_image_whose_only_findings_are_wording_advice_counts_as_passed_and_its_notes_show_beside_it(tmp_path):
    # issue 18: the approval page counts verdict advice as a pass, and the note sits beside the image it concerns
    items = product(tmp_path); reports = passed(tmp_path, items); reports["M1"] = with_advice(reports["M1"])
    text = pg.build_approval(tmp_path, items, reports)
    m1 = text[text.index("data-image='M1'"):text.index("data-image='M2'")]
    assert "写第三方检测报告编号T-001" in m1 and "极限词或绝对化用语：最佳" in m1 and "tmall-rules.md words.banned" in m1
    assert "写第三方检测报告编号T-001" not in text[text.index("data-image='M2'"):]
    assert "全部通过检查" in text
    check = pg.build_check_report({"M1": reports["M1"]})
    assert "M1：通过" in check and "写第三方检测报告编号T-001" in check                           # the check report lists the advice too

def test_copy_and_sources_are_escaped_not_run_as_markup(tmp_path):
    items = product(tmp_path); items[0]["sources"] = ["fact 1: <b>site</b> & list"]; items[0]["copy"] = "<i>文案</i>"
    text = pg.build_approval(tmp_path, items, passed(tmp_path, items))
    assert "<b>site</b>" not in text and "<i>文案</i>" not in text and "&lt;b&gt;site&lt;/b&gt; &amp; list" in text

def test_a_page_with_an_unchecked_image_is_refused_and_says_what_is_wrong(tmp_path):
    items = product(tmp_path)
    reports = passed(tmp_path, items); reports["M2"] = {"complete": True, "passed": False, "failed": ["layers_contrast"], "missing": []}
    del reports["D1"]
    with pytest.raises(pg.NotCheckedError, match=r"M2: failed layers_contrast.*D1: no check report"):
        pg.build_approval(tmp_path, items, reports)

def test_a_passed_report_for_another_version_of_the_image_or_a_hand_written_pass_is_refused(tmp_path):
    # Autoplan review: the gate used to trust any "passed" written into the file, so a round-1 report passed a round-2 image.
    items = product(tmp_path); reports = passed(tmp_path, items)
    Image.new("RGB", (800, 800), "black").save(tmp_path / "m1.png")                   # remade after its report was written
    with pytest.raises(pg.NotCheckedError, match="M1.*another version"):
        pg.build_approval(tmp_path, items, reports)
    with pytest.raises(pg.NotCheckedError, match="M1"):
        pg.build_approval(tmp_path, items, {**reports, "M1": {"complete": True, "passed": True}})
    with pytest.raises(pg.NotCheckedError, match="M1"):                                # a hand-written report missing keys is refused, not a KeyError
        pg.build_approval(tmp_path, items, {**reports, "M1": {"passed": True}})

def test_images_carry_the_names_ro_uses_and_unconfirmed_rules_are_shown(tmp_path):
    items = product(tmp_path)
    text = pg.build_approval(tmp_path, items, passed(tmp_path, items), not_confirmed=["main_image.max_kb"])
    assert text.index("主图1") < text.index("主图2") < text.index("详情第1屏") < text.index("详情第2屏")
    assert "main_image.max_kb" in text and "尚未" in text

def versions(tmp_path):
    out = {}
    for i, (k, d) in enumerate(zip("ABC", ("close-up", "flat lay", "in use")), 1):
        Image.new("RGB", (800, 800), "white").save(tmp_path / f"{k}.png")
        out[k] = {"image": f"{k}.png", "direction": d, "listing_id": f"L{i}", "headline": f"标题{k}", "report": ok(tmp_path, f"{k}.png")}
    return out

def test_headline_page_puts_a_b_c_side_by_side_with_their_words_direction_and_listing(tmp_path):
    text = pg.build_headline(tmp_path, versions(tmp_path))
    assert [a["data-version"] for t, a in parse(text) if a.get("class") == "version"] == ["A", "B", "C"]
    assert "close-up" in text and "flat lay" in text and "in use" in text and "标题B" in text and "L3" in text
    assert sum(1 for t, a in parse(text) if a.get("class") == "thumb") == 3        # each also at search-result size
    assert "flex-direction:column" in text            # stacks on a phone-width screen

def test_headline_page_is_refused_unless_all_three_passed_their_checks(tmp_path):
    v = versions(tmp_path)
    with pytest.raises(pg.NotCheckedError, match="B"):
        pg.build_headline(tmp_path, {**v, "B": dict(v["B"], report={"complete": True, "passed": False})})
    with pytest.raises(pg.NotCheckedError, match="C"):
        pg.build_headline(tmp_path, {**v, "C": dict(v["C"], report=None)})

def test_check_report_page_says_in_words_what_failed_and_what_has_not_run(tmp_path):
    reports = {"M1": {"complete": False, "passed": False, "failed": ["layers_contrast"], "missing": ["compliance_quality_gate"],
                      "results": {"layers_contrast": {"note": "headline: contrast 2.1 to 1 is below 4.5"}}}}
    text = pg.build_check_report(reports, not_confirmed=["detail.max_kb"])
    assert "M1：未通过" in text and "contrast 2.1 to 1" in text and "compliance_quality_gate" in text and "detail.max_kb" in text
    assert "还没有检查结果" in pg.build_check_report({})
    # reviewed-plan audit pass 2: a hand-written report without "complete" or "results" crashed the report command with a KeyError
    assert "M1：未完成" in pg.build_check_report({"M1": {"passed": False}})
    assert "M1：未通过" in pg.build_check_report({"M1": {"complete": False, "passed": False, "failed": ["pack"], "missing": []}})

def test_command_line_writes_the_pages_and_refuses_an_unchecked_set(tmp_path):
    import json, subprocess, sys
    items = product(tmp_path)
    write = lambda reports: (tmp_path / "approval-items.json").write_text(json.dumps({"items": items, "reports": reports}), encoding="utf-8")
    run = lambda *a: subprocess.run([sys.executable, str(SCRIPTS / "tmall_page.py"), *a], capture_output=True, text=True)
    write(passed(tmp_path, items))
    assert run("approval", str(tmp_path)).returncode == 0 and (tmp_path / "approval.html").is_file()
    (tmp_path / "approval.html").unlink()
    write({**passed(tmp_path, items), "M2": {"complete": True, "passed": False}})
    r = run("approval", str(tmp_path))
    assert r.returncode == 2 and "M2" in r.stderr and not (tmp_path / "approval.html").exists()
    (tmp_path / "headline-versions.json").write_text(json.dumps(versions(tmp_path)), encoding="utf-8")
    assert run("headline", str(tmp_path)).returncode == 0 and (tmp_path / "headline-versions.html").is_file()
    r = run("report", str(tmp_path)); assert r.returncode == 2 and "check-reports.json" in r.stderr     # missing input is named, not a crash
    (tmp_path / "check-reports.json").write_text("{}", encoding="utf-8")                                # reviewed-plan audit pass 3: a KeyError traceback before
    r = run("report", str(tmp_path)); assert r.returncode == 2 and "'reports'" in r.stderr
    (tmp_path / "check-reports.json").write_text(json.dumps({"reports": {}, "not_confirmed": []}), encoding="utf-8")
    assert run("report", str(tmp_path)).returncode == 0 and (tmp_path / "check-report.html").is_file()


def test_a_hand_written_report_without_every_named_check_passing_is_refused(tmp_path):
    # QA 2026-10-28 (review MEDIUM): a report carrying complete/passed true and the right fingerprint opened the page even with no results at all.
    items = product(tmp_path); reports = passed(tmp_path, items)
    bare = {"complete": True, "passed": True, "image_sha256": common.sha256(tmp_path / "m1.png"), "results": {}}
    with pytest.raises(pg.NotCheckedError, match="M1"):
        pg.build_approval(tmp_path, items, {**reports, "M1": bare})
    lying = dict(reports["M2"], results=dict(reports["M2"]["results"], pack={"check": "pack", "verdict": "fail"}))      # flags say passed, the results say the pack failed
    with pytest.raises(pg.NotCheckedError, match="M2"):
        pg.build_approval(tmp_path, items, {**reports, "M2": lying})
    missing_gate = dict(reports["M2"], results={k: v for k, v in reports["M2"]["results"].items() if k != "compliance_quality_gate"})
    with pytest.raises(pg.NotCheckedError, match="M2"):
        pg.build_approval(tmp_path, items, {**reports, "M2": missing_gate})
    v = versions(tmp_path)
    with pytest.raises(pg.NotCheckedError, match="A"):
        pg.build_headline(tmp_path, {**v, "A": dict(v["A"], report=bare)})

def test_headline_versions_are_full_phone_width_one_under_another(tmp_path, chromium):
    # QA 2026-10-28 (checklist P4.3): the browser's default figure margin (40 px each side) left each version 295 px wide on a 375 px screen.
    from playwright.sync_api import sync_playwright
    (tmp_path / "h.html").write_text(pg.build_headline(tmp_path, versions(tmp_path)), encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"]); page = b.new_page(viewport={"width": 375, "height": 800})
        page.goto((tmp_path / "h.html").as_uri())
        widths = page.eval_on_selector_all("figure.version > img:not(.thumb)", "els => els.map(e => Math.round(e.getBoundingClientRect().width))")
        scroll = page.evaluate("document.documentElement.scrollWidth"); b.close()
    assert widths == [375, 375, 375] and scroll <= 375


# ---- the conversion page (stage 3) ----------------------------------------------------------------------------------------------------

def test_the_conversion_page_shows_every_part_in_the_order_the_owner_reads_it():
    text = pg.build_advice(good_advice())
    order = ["mains", "details", "questions", "blockers", "diagnosis", "dropoff", "cards", "gaps", "fixes", "calls"]      # issue 27: the rows to approve first
    where = [text.index(f"<section id='{i}'>") for i in order]
    assert where == sorted(where) and "lang='zh'" in text
    for needle in ("一句话诊断", "页面先讲成分，买家看不到凭什么信，所以不下单。", "首屏没有一句话讲清是什么", "转化五段", "现有页面逐屏判断", "品类判断",
                   "K1", "K11", "X1", "X7", "P0", "P2", "M1", "M5", "D1", "D5", "删除", "上线前合规提示", "更安全的写法", "有第三方检测报告", "每日一勺 约10克",
                   "我们的取舍", "请负责人定的问题", "不放", "对比数据", "300克", "反击", "打消顾虑", "凭什么选这款"):
        assert needle in text, needle
    for pid, mark, words in (("D2", "保留", "300克一罐"), ("D1", "改写", "含I型和III型"), ("D3", "新增", "办公室也能冲")):       # each screen carries its mark
        assert f">{mark}</span>" in _part_html(text, pid) and words in _part_html(text, pid), pid
    assert "胶原蛋白很好" in text and "买家常问上班怎么喝" in text                                              # the old text of a rewritten screen, the reason for a new one
    assert "算法：¥199.00 ÷ (300 g ÷ 10 g per day)" in text                                                 # a worked-out price shows its basis

def test_the_conversion_page_carries_no_method_branding_or_licence_text_and_escapes_what_it_shows():
    a = good_advice(); a["main_images"][0]["copy"][0]["text"] = "<b>每日一勺</b>"
    text = pg.build_advice(a)
    assert "<b>每日一勺</b>" not in text and "&lt;b&gt;每日一勺&lt;/b&gt;" in text
    for needle in ("xiaobai", "小白", "授权说明", "licence", "license"):
        assert needle not in text.lower(), needle

def test_a_file_without_blockers_calls_questions_or_deleted_screens_passes_the_check_and_still_builds():
    # the four lists are optional in the check (a product may have none of them), so the page never needs them (autoplan CEO spec review)
    import tmall_advice, tmall_rules
    a = good_advice()
    for key in ("blockers", "calls", "questions", "deleted_screens"):
        a.pop(key)
    a["current_screens"] = [s for s in a["current_screens"] if s["verdict"] != "delete"]
    d2, d3 = a["detail_screens"][1], a["detail_screens"][2]                         # issue 30: with no calls, D3 follows a leader screen too (a screen no leader has needs its call)
    d3["leaders"], d3["layouts"] = d2["leaders"], d2["layouts"]; d3["copy"][0].update(text="办公室冲泡 约吃一杯", against=d2["copy"][0]["against"], review=d2["copy"][0]["review"], point=d2["copy"][0]["point"])      # issue 34: two halves like the leader line's, in its term
    assert tmall_advice.check(a, good_sheet(), tmall_rules.load()) == []
    text = pg.build_advice(a)
    assert "<section id='blockers'>" in text and "<section id='questions'>" in text
    assert "没有合规提示" in text and "没有要负责人定的问题" in text and "没有额外的取舍" in text          # an empty section says so, never a bare heading

def test_the_page_speaks_chinese_puts_the_copy_first_and_marks_what_a_ruling_changed():
    # autoplan design review: the team reads Chinese only, the words being approved lead each part, and a changed part is marked where it sits
    import re
    text = pg.build_advice(good_advice(), ["M2"])
    visible = re.sub(r"<[^>]+>", " ", re.sub(r"<(style|script)>.*?</\1>", "", text, flags=re.S))
    for code in ("click", "trust_proof", "mechanism", "exclusive", "common", "blank", "medium", "needed", "headline", "ready", "semi-standard",
                 "front", "back", "unplaced"):
        assert code not in visible, code
    m1 = text[text.index("data-part='M1'"):text.index("data-part='M2'")]
    assert m1.index("每日一勺 约10克") < m1.index("点击理由")
    assert "<div class='part changed' data-part='M2'>" in text and "<div class='part changed' data-part='M1'>" not in text
    assert "demo-powder　转化与改写方案" in text and "1 个问题待负责人定" in text and "已证实" in text and "<a href='#questions'>" in text

def test_the_reopened_page_marks_the_parts_a_ruling_changed_where_they_sit_and_lists_none_of_them():
    # issue 28: no banner naming the changed parts; each changed part carries one small mark
    text = pg.build_advice(good_advice(), ["M2", "K6"])
    assert "本次改动" not in text and "<div class='part changed' data-part='K6'>" in text
    assert "class='part changed'" not in pg.build_advice(good_advice())

def test_advice_command_writes_the_page_refuses_a_failing_file_and_names_a_missing_one(tmp_path):
    import json, subprocess, sys
    run = lambda: subprocess.run([sys.executable, str(SCRIPTS / "tmall_page.py"), "advice", str(tmp_path)], capture_output=True, text=True)
    r = run(); assert r.returncode == 2 and "conversion-advice.json" in r.stderr and not (tmp_path / pg.ADVICE_PAGE).exists()
    common.write_json(tmp_path / "fact-sheet.json", good_sheet()); common.write_json(tmp_path / "conversion-advice.json", good_advice())
    r = run(); assert r.returncode == 0 and (tmp_path / "转化与改写方案.html").is_file() and "转化与改写方案.html" in r.stdout
    (tmp_path / pg.ADVICE_PAGE).unlink()
    bad = good_advice(); bad["fixes"].pop(0); common.write_json(tmp_path / "conversion-advice.json", bad)
    r = run(); assert r.returncode == 2 and "P0 has 1 fixes" in r.stderr and not (tmp_path / pg.ADVICE_PAGE).exists()
    common.write_json(tmp_path / "conversion-advice.json", good_advice())
    common.write_json(tmp_path / "ruling-changes.json", {"named": [], "changed": ["M2"], "outside": []})
    run(); assert "<div class='part changed' data-part='M2'>" in (tmp_path / pg.ADVICE_PAGE).read_text(encoding="utf-8")

def test_advice_command_does_not_reopen_the_page_while_a_ruling_is_not_accepted(tmp_path):
    # spec, Contract — ruling: until compare-ruling accepts the change, the page is not rebuilt (a refused change goes back to Easel)
    import subprocess, sys
    run = lambda: subprocess.run([sys.executable, str(SCRIPTS / "tmall_page.py"), "advice", str(tmp_path)], capture_output=True, text=True)
    common.write_json(tmp_path / "fact-sheet.json", good_sheet()); common.write_json(tmp_path / "conversion-advice.prev.json", good_advice())
    changed = good_advice(); changed["diagnosis"]["sentence"] = "改过的一句话。"; common.write_json(tmp_path / "conversion-advice.json", changed)
    r = run(); assert r.returncode == 2 and "compare-ruling" in r.stderr and not (tmp_path / pg.ADVICE_PAGE).exists()
    common.write_json(tmp_path / "ruling-changes.json", {"named": [], "changed": ["diagnosis"], "outside": []})
    assert run().returncode == 0 and (tmp_path / pg.ADVICE_PAGE).is_file()


# ---- coverage fill (pipeline Step 7): the page shows what the advice file holds, nothing dropped ---------------------------------------------

import html as _html, re
# codes the page shows in Chinese (the page test above checks the translated words); every other text in the file must appear as written
CODED = (".page_read.source", ".strategy_card.type", ".stage", ".grade", ".confidence", ".verdict", ".question", ".quadrant", ".kind", ".tier",
         ".mark", ".role", ".pack_angle", ".status", ".chain_stage", ".level", ".id", ".benefit_id", ".card", ".placement", ".worked.from_fact",
         ".block", ".note_id", ".job", ".layout", ".slot", ".takes.item_id", ".takes.slot", ".point")          # the pattern note's id is kept in an attribute, not shown (issue 28)

def _leaves(x, path=""):
    if isinstance(x, dict):
        for k, v in x.items(): yield from _leaves(v, f"{path}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x): yield from _leaves(v, f"{path}[{i}]")
    elif isinstance(x, str):
        yield path, x

def test_the_conversion_page_shows_every_text_the_advice_file_holds_not_only_some_of_it():
    # spec 3h: the page is built from the advice file with nothing reworded, and 3e puts the build settings (size, palette, font, layout) and the
    # note on how a repeated pack angle is varied into the rewrite the owner approves; the page used to drop them
    # issue 28: the codes inside a text are shown by their plain names, so each text is looked for as the page names it
    a = good_advice(); text = pg.build_advice(a); plain = pg._Names(a).plain
    stripped = lambda p: re.sub(r"\[\d+\]", "", p)
    shown = lambda p, t: t if stripped(p).endswith(".ref") else plain(t)                     # a reference is the link's target, kept as written
    # issue 30: the page shows what each leader's image does with its goods and bads, and the leader words each of our slots takes, not every leader's words
    missing = [(p, t) for p, t in _leaves(a) if not stripped(p).endswith(CODED) and not re.search(r"\.leaders(\.slots)?\.text$|\.leaders\.slots\.sells$", stripped(p)) and _html.escape(shown(p, t)) not in text]
    assert missing == []
    assert "750×1000" in text                                              # the size is a pair of numbers, not text: shown as the size the images will be

def test_the_build_settings_and_the_variation_note_are_shown_as_one_part_a_ruling_can_mark_changed():
    a = good_advice(); text = pg.build_advice(a, ["build"])
    settings = text[text.index("data-part='build'"):text.index("data-part='M1'")]       # before main image 1, inside the main-images section
    for needle in ("750×1000", "#1e3a5f", "Noto Sans CJK SC", "grid", "只有正面和背面两个角度，第3、4、5张改变大小或裁切"):
        assert needle in settings, needle
    assert "<div class='part changed' data-part='build'>" in text
    assert text.index("<section id='mains'>") < text.index("data-part='build'") < text.index("<section id='details'>")
    a["build"].pop("angle_note"); assert "改变大小或裁切" not in pg.build_advice(a)    # an absent optional note leaves no empty line


# ---- issue 17: the head-to-head comparison and the evidence links on the conversion page ------------------------------------------------------

def _section(text, sid):
    start = text.index(f"<section id='{sid}'>")
    return text[start:text.index("</section>", start)]

def test_the_comparison_sits_directly_before_the_gaps_and_the_other_sections_keep_their_order():
    text = pg.build_advice(good_advice())
    assert re.findall(r"<section id='(\w+)'>", text) == ["mains", "details", "questions", "blockers", "diagnosis", "dropoff", "cards", "comparison", "gaps", "fixes", "calls"]
    assert "<a href='#comparison'>" in text                                              # and the section bar leads to it

def test_the_comparison_has_one_column_per_listing_plus_ours_and_one_row_per_point():
    text = pg.build_advice(good_advice())
    tags = parse(_section(text, "comparison"))
    assert [a["data-listing"] for t, a in tags if t == "th" and "data-listing" in a] == ["111", "222"]
    assert [a["data-col"] for t, a in tags if t == "th" and "data-col" in a] == ["ours"]
    assert sum(1 for t, a in tags if t == "tr" and "data-row" in a) == 3
    comparison = _section(text, "comparison")
    for needle in ("BrandA", "BrandB", "2026-11-02", "每份剂量", "第三方检测", "每天多少钱", "每日一勺约10克", "每份约5克", "每份约8克", "详情页写每天约5.8元（2026-11-02 抓取）",
                   "算法：¥199.00 ÷ (300 g ÷ 10 g per day)", "KB-NOTE", "由主图1回答", "由主图2回答", "由主图5回答", "demo-powder"):
        assert needle in comparison, needle

def test_a_cell_the_read_does_not_hold_says_so_instead_of_being_empty():
    comparison = _section(pg.build_advice(good_advice()), "comparison")
    assert comparison.count("未记录") == 2                                                # the two cells of the stand-in rows that carry the not-recorded mark

def test_each_verdict_is_shown_in_words_and_marked_for_the_eye():
    comparison = _section(pg.build_advice(good_advice()), "comparison")
    shown = re.findall(r"<span class='verdict v-(\w+)' data-verdict='(\w+)'>([^<]+)</span>", comparison)
    assert shown == [("win", "win", "我们占优"), ("level", "level", "持平"), ("lose", "lose", "我们落后")]

def test_the_comparison_is_marked_as_advice_for_the_owner_that_does_not_go_on_the_product_page():
    comparison = _section(pg.build_advice(good_advice()), "comparison")
    assert "内部建议，不放进商品页" in comparison

def test_the_coverage_line_and_the_win_level_lose_counts_are_beside_the_comparison_once():
    # issue 28: the summary section that repeated them is gone; they live with the comparison
    text = pg.build_advice(good_advice())
    comparison = _section(text, "comparison")
    assert "图片 2/2" in comparison and "评价和问大家 1/2" in comparison and text.count("图片 2/2") == 1
    assert "3 项：占优 1，持平 1，落后 1" in comparison
    assert "只读了一部分" in _section(text, "comparison")                                  # a pattern resting on part of the set is visible as such
    full = good_advice(); full["comparison"]["coverage"]["reviews_and_questions"] = 2
    assert "只读了一部分" not in _section(pg.build_advice(full), "comparison")

def _links(text):
    return re.findall(r"<a class='ev' href='([^']*)' data-item='(\w+)'(?: data-image='[^']*')?>(<img class='thumb' src='[^']*' alt='[^']+' loading='lazy'>)?<span>([^<]+)</span></a>", text)

def test_every_evidence_pointer_renders_as_a_link_with_a_thumbnail_where_the_evidence_is_an_image():
    a = good_advice(); text = pg.build_advice(a)
    cells = [p for r in a["comparison"]["rows"] for c in r["cells"] for p in c.get("evidence", [])]
    pointers = cells + [p for g in a["gaps"] for p in g["evidence"]] + [p for f in a["fixes"] for p in f.get("evidence", [])]
    pointers += [l for m in a["main_images"] + a["detail_screens"] for l in m["leaders"] if l.get("ref")]       # issue 18 and 30: each leader's image carries its pointer too, on a screen as well
    links = _links(text)
    assert len(pointers) == 24 and len(links) == 24
    by_ref = {href: (item, thumb, label) for href, item, thumb, label in links}
    assert by_ref["KB-IMG-A1"][0] == "111" and by_ref["222_main_00.jpg"][1]                   # a capture file name opens as it is, with its picture
    assert by_ref["111_detail_03.jpg"][1].startswith("<img class='thumb' src='111_detail_03.jpg'")  # a thumbnail where it is an image
    assert not by_ref["KB-REV-A"][1]                                                           # a review file is a link without a picture
    assert by_ref["222_main_00.jpg"][2].endswith("主图1") and by_ref["111_detail_03.jpg"][2].endswith("详情第4张")    # issue 28: the place, not the file name
    assert not any(re.search(r"\d{3}", label) for _, _, _, label in links)                    # no listing number in any label

def test_a_fix_a_gap_and_a_call_show_their_evidence_where_they_sit():
    a = good_advice()
    a["calls"].append({"text": "头部商品都不在主图放价格，我们也不放。", "evidence": [{"brand": "BrandA", "item_id": "111", "ref": "KB-IMG-A2"}]})
    text = pg.build_advice(a)
    assert "KB-IMG-A2" in text[text.index("<p class='call'>头部商品"):]
    assert "111_detail_03.jpg" in text[text.index("data-part='X2'"):text.index("data-part='X3'")]
    gaps = _section(text, "gaps")
    assert gaps.count("<a class='ev'") == 5 and "2/2" in gaps                               # the pattern claim says how many of how many

def test_a_link_the_command_resolves_through_the_catalog_opens_the_file_and_shows_its_picture(tmp_path):
    import subprocess, sys
    common.write_json(tmp_path / "fact-sheet.json", good_sheet()); common.write_json(tmp_path / "conversion-advice.json", good_advice())
    r = subprocess.run([sys.executable, str(SCRIPTS / "tmall_page.py"), "advice", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    links = _links((tmp_path / pg.ADVICE_PAGE).read_text(encoding="utf-8"))
    picture = [(href, thumb, label) for href, _, thumb, label in links if href.endswith("/05-research/111_main_00.jpg")]      # an id: found in the catalog,
    reviews = [(href, thumb) for href, _, thumb, _ in links if href.endswith("/05-research/111_reviews.json")]                  # opened by its path
    assert picture and all(h.startswith("file:///") and t and label.endswith("主图1") for h, t, label in picture)
    assert reviews and all(h.startswith("file:///") and not t for h, t in reviews)

def test_the_command_page_for_a_file_whose_knowledge_base_cannot_be_reached_is_not_written(tmp_path, monkeypatch):
    import subprocess, sys
    common.write_json(tmp_path / "fact-sheet.json", good_sheet()); common.write_json(tmp_path / "conversion-advice.json", good_advice())
    monkeypatch.setenv("TMALL_BRAND_DIR", str(tmp_path / "no-such-folder"))
    r = subprocess.run([sys.executable, str(SCRIPTS / "tmall_page.py"), "advice", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 2 and "knowledge-base folder" in r.stderr and not (tmp_path / pg.ADVICE_PAGE).exists()


# ---- issue 18: the leaders beside ours, the notes beside each line, and the compliance advice heading ------------------------------------------

def _part_html(text, pid):
    start = text.index(f"data-part='{pid}'")
    nxt = [i for i in (text.find("data-part='", start + 10),) if i != -1]
    return text[start:nxt[0] if nxt else len(text)]

def test_the_notes_the_writer_wrote_sit_beside_their_line_and_the_computed_notes_join_them():
    import tmall_advice, tmall_rules
    a = good_advice()
    assert "写出报告编号T-001" in _part_html(pg.build_advice(a), "M2")                          # the writer's own note, with no code run
    a["detail_screens"][1]["copy"][0]["text"] = "全网最佳"
    shown = pg.build_advice(pg.with_notes(a, tmall_advice.notes(a, good_sheet(), tmall_rules.load())))
    d2 = _part_html(shown, "D2")
    assert "极限词或绝对化用语：最佳" in d2 and "tmall-rules.md words.banned" in d2 and "更稳的写法" in d2
    assert d2.index("全网最佳") < d2.index("极限词或绝对化用语：最佳")                            # the note follows the line it concerns
    assert "极限词或绝对化用语：最佳" not in _part_html(shown, "M1")

def test_the_advice_command_writes_the_page_with_the_computed_notes_for_a_file_with_banned_wording(tmp_path):
    import subprocess, sys
    a = good_advice(); a["detail_screens"][1]["copy"][0]["text"] = "全网最佳 约吃一天"; a["main_images"][0]["scene"] = "皮肤焕发光泽的清晨"
    a["cards"][8]["placement"] = "M2"                                                           # a red card placed on the page
    common.write_json(tmp_path / "fact-sheet.json", good_sheet()); common.write_json(tmp_path / "conversion-advice.json", a)
    r = subprocess.run([sys.executable, str(SCRIPTS / "tmall_page.py"), "advice", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    page = (tmp_path / pg.ADVICE_PAGE).read_text(encoding="utf-8")
    assert "极限词或绝对化用语：最佳" in _part_html(page, "D2") and "场景暗示了使用后的结果：焕发光泽" in _part_html(page, "M1")
    assert "未证实（红）的卖点「最有效」 放在了 主图2" in _part_html(page, "M2")           # issue 28: the card and the image by their plain names

def test_the_compliance_section_is_advice_and_does_not_say_a_line_was_removed():
    text = pg.build_advice(good_advice())
    section = _section(text, "blockers")
    assert "上线前合规提示" in section and "必改" not in text and "必须改" not in text and "不上页面" not in text
    assert "<a href='#blockers'>合规提示</a>" in text
    assert "更安全的写法" in section and "有第三方检测报告" in section
    assert "<p>没有合规提示。</p>" in pg.build_advice({**good_advice(), "blockers": []})
