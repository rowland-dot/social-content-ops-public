import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import importlib.util, re
import pytest
import web.app as web

SKILL = SCRIPTS.parent / "SKILL.md"
def _validator():
    spec = importlib.util.spec_from_file_location("validate_skills", ROOT / "scripts" / "validate_skills.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def text(): return SKILL.read_text(encoding="utf-8")

def test_skill_passes_the_contract_check_and_is_listed_under_produce():
    assert _validator().validate(SKILL) == []
    assert _validator().validate_output_layout_references() == []
    listed = [s for s in web.get_skills() if s["name"] == "tmall-product-content"]
    assert len(listed) == 1 and listed[0]["layer"] == "produce"

def test_description_leads_with_tmall_triggers_and_refuses_the_old_skill():
    d = next(s for s in web.get_skills() if s["name"] == "tmall-product-content")["description"]
    assert "天猫" in d and "主图" in d and "商详页" in d and "ecom-details-image" in d
    assert "转化建议" in d and "改写" in d and d.index("天猫") < d.index("ecom-details-image")      # the conversion-advice triggers lead too

def test_every_script_the_page_names_exists_and_every_stage_is_covered():
    for s in re.findall(r"`(scripts/tmall_[a-z_]+\.py)`", text()):
        assert (SKILL.parent / s).is_file(), s
    for n in range(1, 9):
        assert f"references/stage-{n}-" in text()

def test_the_page_names_the_python_other_skills_use_and_carries_the_error_table_and_the_example():
    t = text()
    assert "python3 " not in t and f"python {SCRIPTS.relative_to(ROOT).as_posix()}/" in t
    for name in ("NEXT_STEP", "HeldError", "PaidRouteRefused", "PackNeedsCutout", "FontNotLicensed"):
        assert name in t, name
    example = (SKILL.parent / "references" / "stage-5-images.md").read_text(encoding="utf-8")
    assert "gather(" in example and "load_state" in example and "save_state" in example and "tmall_page.py report" in example
    assert example.count("style_lock_version") >= 2          # passed to compose and, as the lock's version, to gather
    assert "headline/A/M1.png" in t + example                # where the three headline versions go (reviewed-plan audit pass 2)
    assert "promote_pick" in t + example                     # and how the picked one joins the other images (reviewed-plan audit pass 3)

def test_the_live_steps_are_marked_held_until_the_hold_file_says_otherwise():
    t = text()
    assert "HELD" in t and "references/held.json" in t and "issue 94" in t and "issue 95" in t
    assert "ecom-details-image" in t and "never" in t.lower()

def test_the_page_states_the_rules_that_bind_it():
    t = text()
    for needle in ("包装上印的字不检查", "不付费", "知识库", "先看三个封面", "只通过 Easel 改", "先批准文字", "方法包的文字只留在"):
        assert needle in t, needle

def test_the_page_names_the_conversion_commands_the_stage_files_and_no_replaced_file():
    t = text()
    for needle in ("tmall_advice.py packs", "tmall_advice.py check", "tmall_advice.py plan", "tmall_page.py advice", "转化与改写方案",
                   "tmall_flow.py approve-text", "begin-ruling", "compare-ruling", "tmall_capture.py run --item", "--own"):
        assert needle in t, needle
    assert "references/stage-3-conversion-advice.md" in t and "references/stage-4-text-approval.md" in t
    assert "stage-3-page-design" not in t and "stage-4-copy" not in t and len(t.splitlines()) <= 200
    for name in ("stage-3-page-design.md", "stage-4-copy.md"):
        assert not (SKILL.parent / "references" / name).exists(), name
    assert not re.search(r"(?m)^\s*>", t)                                   # no quote of the owner anywhere on the page

def test_the_stage_pages_cite_spec_sections_that_exist_and_quote_no_option_labels():
    # QA: five stage pages cited section names the rewrite renamed, and one quoted two English labels from an earlier choice of the owner;
    # the skill-text script beside the skill holds the check, so the two copies cannot drift
    spec = importlib.util.spec_from_file_location("skill_text_check", SKILL.parent / "skill-text.test.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    assert [f for f in m.run() if "source line" in f] == []

def test_the_trial_page_is_opened_in_the_owners_browser_by_the_session():
    # the trial-sheet command only writes the page; like the conversion and approval pages, the notes must tell the session to open it
    s2 = (SKILL.parent / "references" / "stage-2-competitor-read.md").read_text(encoding="utf-8")
    line = next(l for l in s2.splitlines() if "trial-sheet" in l)
    assert "在负责人的浏览器里打开" in line and "读工具结果确认真的打开了" in line

def test_the_card_layout_check_is_not_listed_as_a_tmall_check():
    # The text-card layout check is not a Tmall check (rule dated 2026-10-28)
    t = text()
    assert "card_audit" not in t and "不用于天猫" in t

def test_the_worked_example_runs_against_stand_in_inputs_and_its_report_page_command_works(tmp_path, chromium):
    # The skill page promises "one complete, working example"; this runs it, so a renamed function or a changed argument breaks here.
    import json, subprocess
    from PIL import Image, ImageDraw
    code = re.search(r"```python\n(.*?)\n```", (SKILL.parent / "references" / "stage-5-images.md").read_text(encoding="utf-8"), re.S).group(1)
    packs = tmp_path / "packs"; packs.mkdir()
    pack = Image.new("RGBA", (200, 400), (0, 0, 0, 0)); ImageDraw.Draw(pack).rounded_rectangle((10, 10, 190, 390), 20, fill=(30, 80, 160, 255)); pack.save(packs / "pack.png")
    note = tmp_path / "note.md"; note.write_text("## Listing 1\n### 主打卖点 Headline claims\n- 第一品牌\n", encoding="utf-8")
    code = re.sub(r'(?m)^PACK_DIR = .*$', f"PACK_DIR = Path({str(packs)!r})", code)
    code = re.sub(r'(?m)^NOTE = .*$', f"NOTE = Path({str(note)!r})", code)
    code = re.sub(r'(?m)^KB_DIRS = .*$', "KB_DIRS = [Path(" + repr(str(tmp_path)) + "), PRODUCT]", code)      # issue 29: where the leaders' first-image captures are found
    script = tmp_path / "example.py"; script.write_text(code, encoding="utf-8")
    product = tmp_path / "product"; (product / "scenes").mkdir(parents=True)
    for k in "ABC":
        Image.linear_gradient("L").resize((800, 800)).convert("RGB").save(product / "scenes" / f"M1-{k}.png")
    (product / "fact-sheet.json").write_text(json.dumps({"facts": [], "claims": [{"id": "C1", "text": "每天一勺"}], "forbidden": [],
                                                          "inventory": [{"file": "pack.png", "angle": "front", "use": "use as is"}]}), encoding="utf-8")
    Image.new("RGB", (750, 1000), (200, 30, 30)).save(product / "111_main_00.jpg")       # issue 29: the first image of the one studied leader, the capture file its evidence pointer names
    leader = {"brand": "BrandA", "item_id": "111", "ref": "111_main_00.jpg", "text": "每份约5克", "kind": "number", "job": "click",
              "slots": [{"id": "s1", "role": "headline", "box": [0.05, 0.03, 0.5, 0.1], "text": "每份约5克"}]}
    # issue 30: the picked layout (slots as fractions of the image, each taking a leader slot) and the approved lines that fill it; the example sets every text in its slot
    slots = [{"id": "A1", "role": "headline", "box": [0.05, 0.03, 0.5, 0.1], "budget": 8, "takes": {"item_id": "111", "slot": "s1"}},
             {"id": "A2", "role": "benefit", "box": [0.08, 0.36, 0.4, 0.07], "budget": 8},
             {"id": "A3", "role": "benefit", "box": [0.08, 0.45, 0.4, 0.07], "budget": 8},
             {"id": "A4", "role": "badge", "box": [0.8125, 0.3, 0.1667, 0.1667], "budget": 2},
             {"id": "A5", "role": "promo", "box": [0, 0.9, 1, 0.1], "reserved": True},
             {"id": "A6", "role": "product_name", "box": [0.75, 0.03, 0.2, 0.08], "budget": 6}]
    lines = [{"id": f"M1.{n}", "text": t, "card": "C1", "layout": "A", "slot": f"A{n}"} for n, t in enumerate(["每天一勺", "原料来自澳洲", "第三方检测", "检测"], 1)]
    lines.append({"id": "M1.6", "text": "示例牌", "card": "C1", "layout": "A", "slot": "A6"})
    (product / "plan.json").write_text(json.dumps({"style_lock": {"palette": ["#ffffff", "#1e3a5f"], "font": "Noto Sans CJK SC", "layout": "grid"},
                                                    "main_size": [800, 800], "selling_point_map": {"C1": "M1"},
                                                    "main_images": [{"id": "M1", "directions": ["d-A", "d-B", "d-C"], "leaders": [leader],
                                                                     "layout": {"id": "A", "slots": slots}, "copy": lines}],
                                                    "claims": [{"id": "C1", "text": "每天一勺", "grade": "green", "fact_ids": [], "benefit_id": "B1"}]}), encoding="utf-8")
    run = lambda *a: subprocess.run([sys.executable, *map(str, a)], cwd=ROOT, capture_output=True, text=True)
    r = run(script, product)                                     # no approval recorded: the stage 4 gate stops the example before any image
    assert r.returncode != 0 and "not approved" in r.stderr and not (product / "headline").exists()
    import tmall_common, tmall_flow
    (product / "conversion-advice.json").write_text("{}", encoding="utf-8")      # the gate compares fingerprints only
    state = tmall_flow.load_state(product)
    tmall_flow.approve_text(state, tmall_common.sha256(product / "conversion-advice.json"), "approved", "2026-11-03"); tmall_flow.save_state(product, state)
    r = run(script, product)
    assert r.returncode == 0, r.stderr
    reports = json.loads((product / "check-reports.json").read_text(encoding="utf-8"))["reports"]
    assert sorted(reports) == ["M1-A", "M1-B", "M1-C"] and all(r["image_sha256"] for r in reports.values())
    assert all((product / "headline" / k / "M1.png").is_file() for k in "ABC") and json.loads((product / "flow.json").read_text(encoding="utf-8"))["style_lock_version"] == 1
    # issue 29 and 30: the example builds the designed layout in the picked layout's slots (named layers for the fields, icons, seal and mark; every text in its slot), lays the
    # cover beside the leader's first image, and leaves the looked verdict to the person who looks (so the version is not registered and the report names the missing look)
    import tmall_checks
    for k in "ABC":
        manifest = json.loads((product / "headline" / k / "M1.manifest.json").read_text(encoding="utf-8"))
        assert {e["kind"] for e in manifest["elements"]} == {"field", "icon", "seal", "mark"}
        assert {"field_top_band", "field_side_panel", "field_promo4", "icon_tick1", "seal_seal3", "mark_brand", "pack"} <= set(manifest["layer_names"])
        assert manifest["layout"]["id"] == "A" and set(manifest["layout"]["slots"]) == {"A1", "A2", "A3", "A4", "A5", "A6"}
        assert {t["slot"] for t in manifest["texts"]} == {"A1", "A2", "A3", "A4", "A6"} and reports[f"M1-{k}"]["results"]["text_slots"]["verdict"] == "pass"      # every text sits in its slot
        assert (product / "headline" / k / "leaders-side-by-side.png").is_file()
        assert tmall_checks.SIDE_BY_SIDE in reports[f"M1-{k}"]["missing"] and reports[f"M1-{k}"]["complete"] is False
        assert reports[f"M1-{k}"]["results"]["layers_overlap"]["verdict"] == "pass", reports[f"M1-{k}"]["results"]["layers_overlap"]["note"]       # no icon, seal or mark touches the pack
        assert reports[f"M1-{k}"]["results"]["style_lock"]["verdict"] == "pass"           # every colour is from the palette
    page = run(SCRIPTS / "tmall_page.py", "report", product)
    assert page.returncode == 0, page.stderr
    assert (product / "check-report.html").is_file()


def test_the_stage_3_notes_state_the_comparison_the_evidence_pointer_and_the_exit_2_rule():
    # issue 17: the notes Easel reads must carry the rules the check enforces; the script beside the skill holds the needles, so the two copies cannot drift
    spec = importlib.util.spec_from_file_location("skill_text_check_17", SKILL.parent / "skill-text.test.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    assert [f for f in m.run() if "stage 3 notes" in f] == []


# ---- issue 18: wording rules are advice, never a refusal -------------------------------------------------------------------------------------

REFUSAL_PHRASES = ("永远不上页面", "必须是 green", "绝不重用", "只能进", "never reaches the page", "still stops")

def test_no_page_or_script_of_the_skill_refuses_removes_or_leaves_out_wording():
    # issue 18: every former ban (evidence grade, red cards, brand red lines, platform wording, advertising law, before/after, certificate pictures,
    # price, promotions) is a note beside the line with a safer wording; the skill folder carries no refusal wording on words
    hits = []
    for path in sorted(SKILL.parent.rglob("*")):
        if path.is_file() and path.suffix in {".md", ".py", ".json"} and path.name != "skill-text.test.py":
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                hits += [f"{path.relative_to(SKILL.parent).as_posix()}:{n}: {p}" for p in REFUSAL_PHRASES if p in line]
    assert hits == [], hits

def test_the_pages_state_the_leaders_first_rule_the_notes_and_that_a_wording_check_gives_advice():
    spec = importlib.util.spec_from_file_location("skill_text_check_18", SKILL.parent / "skill-text.test.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    found = m.run()
    assert [f for f in found if "issue 18" in f or "leaders" in f or "stage 6 notes" in f or "stage 3 notes" in f or "SKILL.md do not say" in f] == [], found
    t = text()
    assert "上线前合规提示" in t and "上线前必改" not in t and "领先者的原话" in t and "issue 18" in t

def test_the_stage_2_and_3_pages_state_the_main_image_word_budget_with_a_pointer_to_issue_20_and_no_quotes():
    # issue 20: a main image is read at thumbnail size, so its wording budget comes from the leaders' images at that position, block by block
    refs = SKILL.parent / "references"                      # the needles (the rule's words, the four roles, the pointer) are in the check beside the skill
    assert all("issue 20" in (refs / n).read_text(encoding="utf-8") for n in ("stage-2-competitor-read.md", "stage-3-conversion-advice.md"))
    spec = importlib.util.spec_from_file_location("skill_text_check_20", SKILL.parent / "skill-text.test.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    assert [f for f in m.run() if "issue 20" in f] == []

def test_the_stage_3_page_states_the_source_quote_rule_and_the_three_ranks_with_a_pointer_to_issue_22_and_no_quotes():
    # issue 22: the writing rule (carry the source's meaning and force, never describe the document, add no unsupported word, notes never remove words)
    # and the ranks in order; the needles are in the check beside the skill
    body = (SKILL.parent / "references" / "stage-3-conversion-advice.md").read_text(encoding="utf-8")
    assert "issue 22" in body and "不描述文件本身" in body and "从不删字" in body and "来源没有支持的词不加" in body
    assert body.index("第一等") < body.index("第二等") < body.index("第三等")
    spec = importlib.util.spec_from_file_location("skill_text_check_22", SKILL.parent / "skill-text.test.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    assert [f for f in m.run() if "issue 22" in f] == []

def test_the_stage_3_page_states_the_main_images_are_one_set_with_a_pointer_to_issue_21_and_no_quotes():
    # issue 21: the repeat rule (wording run with own names set aside, the same source sentence, `proves`), named for the writer; the needles are in the
    # check beside the skill
    body = (SKILL.parent / "references" / "stage-3-conversion-advice.md").read_text(encoding="utf-8")
    assert "issue 21" in body and "五张主图当作一套" in body and "`own_names`" in body
    spec = importlib.util.spec_from_file_location("skill_text_check_21", SKILL.parent / "skill-text.test.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    assert [f for f in m.run() if "issue 21" in f] == []

def test_the_tmall_rules_file_introduction_says_every_rule_on_wording_is_advice_with_a_safer_wording():
    intro = (SKILL.parent / "references" / "tmall-rules.md").read_text(encoding="utf-8").split("\n## ", 1)[0]
    assert "leaders' own words" in intro and "safer wording" in intro and "issue 18" in intro and "never a reason the line is not written" in intro
    assert "must fix before launch" not in intro

def test_the_stage_6_example_passes_the_plan_notes_to_gather():
    example = (SKILL.parent / "references" / "stage-5-images.md").read_text(encoding="utf-8")
    assert "plan_notes=tmall_plan.notes(plan, sheet, rules)" in example


def test_the_stage_3_page_states_the_source_fold_rules_with_a_pointer_to_issue_36_and_no_quotes():
    # issue 36: a line's name and at most three plain parts, no code, path or repeat, a counted one-line leader list. The needles are in the check beside the skill.
    spec = importlib.util.spec_from_file_location("skill_text_check_36", SKILL.parent / "skill-text.test.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    assert [f for f in m.run() if "issue 36" in f] == []


def test_the_stage_3_5_and_6_notes_state_main_image_one_is_built_to_the_leaders_first_image_standard_with_a_pointer_to_issue_29_and_no_quotes():
    # issue 29: the floor, the reserved slots, the highlight and the layout elements; the designed layout and its worked example; the side-by-side look.
    # The needles are in the check beside the skill.
    spec = importlib.util.spec_from_file_location("skill_text_check_29", SKILL.parent / "skill-text.test.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    assert [f for f in m.run() if "issue 29" in f] == []
