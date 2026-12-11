import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import json, subprocess
import pytest
import tmall_advice as adv, tmall_flow, tmall_plan, tmall_rules
import tmall_common as common
from tmall_fixture_advice import good_advice, good_sheet, good_note, good_catalog, good_evidence, write_stand_in_kb, pointer, settle_terms, NOTE_ID

RULES = tmall_rules.load()
EVIDENCE = good_evidence()          # the stand-in note, catalog and brand folder: the real knowledge base is never read by a test

@pytest.fixture(autouse=True)
def stand_in_knowledge_base(tmp_path_factory, monkeypatch):
    """The check on a folder finds the brand's knowledge-base folder through TMALL_BRAND_DIR (issue 17); here it is a made-up one."""
    monkeypatch.setenv("TMALL_BRAND_DIR", str(write_stand_in_kb(tmp_path_factory.mktemp("kb"))))

def problems(edit=None, sheet_edit=None, evidence=EVIDENCE):
    a, s = good_advice(), good_sheet()
    if edit: edit(a)
    if sheet_edit: sheet_edit(s)
    return adv.check(settle_terms(a), s, RULES, evidence)

def notes_of(edit=None, sheet_edit=None):
    a, s = good_advice(), good_sheet()
    if edit: edit(a)
    if sheet_edit: sheet_edit(s)
    return adv.notes(a, s, RULES)

def card(a, cid): return next(c for c in a["cards"] if c["id"] == cid)
def part(a, key, pid): return next(p for p in a[key] if p["id"] == pid)
def line(a, key, pid): return part(a, key, pid)["copy"][0]

def test_a_good_advice_file_passes_the_check_and_its_plan_passes_the_plan_check():
    assert problems() == []
    assert tmall_plan.validate(adv.build_plan(good_advice(), good_sheet()), good_sheet(), RULES) == []

def _share_benefit(a, ids, benefit):
    for cid in ids: card(a, cid)["benefit_id"] = benefit

BREAKS = [
    # the diagnosis
    (lambda a: a["diagnosis"].update(sentence=""), "needs the one-sentence diagnosis"),
    (lambda a: a["diagnosis"].update(top_dropoffs=["一", "二"]), "exactly three top drop-off points"),
    (lambda a: a.pop("page_read"), "which current page it read"),
    (lambda a: a["page_read"].update(label=""), "which current page it read"),
    (lambda a: a["attribution"].update(main_cause=""), "names no main cause"),
    (lambda a: a.pop("strategy_card"), "strategy_card: lacks"),
    (lambda a: a["chain"].pop(), "chain: needs exactly the five stages"),
    (lambda a: a["chain"][0].pop("grade"), "chain first_screen: lacks a grade"),
    (lambda a: a["chain"][1].update(confidence="sure"), "chain need: lacks a confidence"),
    # the current page's screens
    (lambda a: a["current_screens"][0].update(verdict="polish"), "verdict 'polish' is not one of"),
    (lambda a: part(a, "detail_screens", "D1").update(mark="kept"), "S2 is marked redo but no rewritten screen"),
    (lambda a: part(a, "detail_screens", "D5").update(from_screen="S3"), "S3 is marked delete but D5 comes from it"),
    (lambda a: a["deleted_screens"].clear(), "S3 is marked delete but is not listed once with its reason"),
    (lambda a: part(a, "detail_screens", "D2").update(from_screen=None), "D2: marked kept but names no current-page screen"),
    (lambda a: part(a, "detail_screens", "D1").update(old_text=""), "D1: a rewritten screen must show the old text"),
    (lambda a: part(a, "detail_screens", "D3").update(reason=""), "D3: a new screen must say why it is added"),
    (lambda a: part(a, "detail_screens", "D1").update(mark="redone"), "D1: mark 'redone'"),
    (lambda a: [part(a, "detail_screens", i).update(mark="kept", from_screen="S1") for i in ("D1", "D3", "D4")],
     "no rewritten screen and no new screen"),
    # part ids and cards
    (lambda a: part(a, "detail_screens", "D2").update(id="D1"), "part id D1 is used twice"),
    (lambda a: a["fixes"][0].pop("id"), "fixes: an entry has no part id"),
    (lambda a: card(a, "K1").pop("quadrant"), "card K1: lacks its quadrant"),
    (lambda a: card(a, "K1").update(placement=""), "card K1: lacks its placement"),
    (lambda a: card(a, "K1").update(question="why"), "card K1: lacks its question"),
    (lambda a: card(a, "K1").update(fact_ids=["F9"]), "card K1: a green card must name a settled fact-sheet id"),
    (lambda a: card(a, "K1").update(fact_ids=["F1", "F9"]), "card K1: a green card rests on F9, which is not a settled fact"),     # QA: one settled id is not enough
    (lambda a: card(a, "K6").update(fact_ids=["F6", "F99"]), "card K6: a green card rests on F99, which is not a settled fact"),
    (lambda a: card(a, "K4").update(headline=True), "more than 3 cards are marked as headline points"),
    # fixes
    (lambda a: a["fixes"].pop(0), "P0 has 1 fixes; it needs 2 to 3"),
    (lambda a: a["fixes"].extend([dict(a["fixes"][2], id=f"X{n}") for n in (8, 9, 10)]), "P1 has 6 fixes"),
    (lambda a: a["fixes"][0].update(sample_copy=" "), "fix X1: lacks sample_copy"),
    (lambda a: a["fixes"][0].update(level="P3"), "level 'P3' is not P0, P1 or P2"),
    (lambda a: a["fixes"][0].update(chain_stage="vibes"), "chain_stage 'vibes'"),
    (lambda a: a["fixes"][0].update(from_screen="S1"), "fix X1: lists an item the diagnosis marks keep"),
    # blockers, calls and questions
    (lambda a: a["blockers"].extend([dict(a["blockers"][0], id=f"R{n}") for n in range(4, 12)]), "blockers: 11 lines; at most 10"),
    (lambda a: a["blockers"][0].update(safer=""), "blocker R1: has no safer wording"),
    (lambda a: a["blockers"][0].update(kind="style"), "blocker R1: kind 'style'"),
    (lambda a: a["blockers"][0].pop("law_article"), "blocker R1: an advertising-law line names no law article"),
    (lambda a: a["blockers"][1].pop("rule_entry"), "blocker R2: a platform line names no rules-file entry"),
    (lambda a: a["blockers"][1].update(rule_entry="words.banned_unlisted"), "words.banned_unlisted is not a confirmed rule"),
    (lambda a: a["blockers"][2].update(from_screen="S1"), "blocker R3: lists an item the diagnosis marks keep"),
    (lambda a: a["questions"].extend([dict(a["questions"][0], id=f"Q{n}") for n in (2, 3, 4)]), "4 questions for the owner; at most 3"),
    (lambda a: a["questions"][0].update(recommended=""), "question Q1: has no recommended answer"),
    (lambda a: a["questions"][0].update(full_text=""), "question Q1: lacks the full text"),
    # copy lines
    (lambda a: line(a, "main_images", "M1").update(card=None), "M1 line M1.1: cites no selling-point card"),
    (lambda a: line(a, "main_images", "M1").update(card="K2"), "cites card K2, which is placed on M2"),
    (lambda a: line(a, "main_images", "M1").pop("source"), "a number line has no source line"),
    (lambda a: line(a, "main_images", "M1").pop("kind"), "lacks its kind"),
    (lambda a: line(a, "detail_screens", "D2").pop("tier"), "D2 line D2.1: lacks its tier"),
    # what the conversion page shows (spec 3c, 3e, 3f, 3g): a file that passes the check never breaks the page (autoplan CEO spec review)
    (lambda a: a["gaps"].clear(), "gaps: the competitor gaps are missing"),
    (lambda a: a["gaps"][0].update(kind="copy"), "kind 'copy' is not one of"),
    (lambda a: a["gaps"][0].update(answered_by=None), "names no image or screen of the rewrite that answers it"),
    (lambda a: a["gaps"][2].update(answered_by="D9"), "names no image or screen of the rewrite that answers it"),
    (lambda a: a["gaps"][1].update(left_out_because=""), "does not say what the rewrite leaves out and why"),
    (lambda a: part(a, "main_images", "M1")["brief"].pop("claim"), "M1: lacks claim"),
    (lambda a: part(a, "detail_screens", "D1")["assets"][0].update(status="maybe"), "D1: an asset needs"),
    (lambda a: a["blockers"][0].pop("where"), "blocker R1: lacks where"),
    (lambda a: a["questions"][0].update(options=["放"]), "question Q1: needs its question and at least two options"),
    (lambda a: a["deleted_screens"].append({"from_screen": "S9", "reason": ""}), "deleted screen S9: needs the current screen it removes and its reason"),
    (lambda a: a["deleted_screens"].append({"from_screen": "", "reason": "重复"}), "needs the current screen it removes"),
    (lambda a: a["calls"].append({"text": " "}), "call 3: lacks its text"),
    (lambda a: card(a, "K1").update(point=""), "card K1: lacks its point"),
    # what the plan this advice becomes must satisfy (the plan check's own wording)
    (lambda a: _share_benefit(a, ["K1", "K2", "K3"], "B1"), "benefit B1 appears in 3 main images (M1, M2, M3)"),
    (lambda a: _share_benefit(a, ["K7", "K8", "K11"], "B7"), "benefit B7 appears in 3 detail screens"),
    (lambda a: part(a, "main_images", "M2").update(doubt=part(a, "main_images", "M1")["doubt"]), "M2: same buyer question as M1"),
    (lambda a: part(a, "main_images", "M1").update(pack_angle="top"), "M1: pack angle top is not in the picture inventory"),
    (lambda a: a["build"].update(main_size=[700, 700]), "main_size: 700×700 is not one of the sizes"),
    (lambda a: part(a, "main_images", "M2").update(role="click"), "no role used twice"),
]

@pytest.mark.parametrize("edit,expect", BREAKS, ids=[str(i) for i in range(len(BREAKS))])
def test_each_rule_of_the_check_is_enforced(edit, expect):
    found = problems(edit)
    assert any(expect in x for x in found), found

def test_a_fix_on_a_screen_that_is_not_kept_is_fine_and_a_cited_card_cannot_be_unplaced():
    assert problems(lambda a: a["fixes"][0].update(from_screen="S2")) == []
    assert problems(lambda a: card(a, "K4").update(placement="unplaced")) != []     # still cited by M4's line: the line names where the card is placed

def test_a_hand_written_file_with_parts_missing_is_named_not_a_crash():
    # a hand-written file with parts missing must be named, never a traceback
    assert adv.check({}, good_sheet(), RULES) != []

def test_parts_are_keyed_by_part_id():
    ids = set(adv.parts(good_advice()))
    assert {"M1", "M5", "D1", "D5", "X1", "X7", "K1", "K11", "R1", "Q1"} <= ids and "S1" not in ids
    assert {"diagnosis", "build", "gaps", "current_screens", "calls"} <= ids              # whole sections are parts too: every byte belongs to one
    assert set(good_advice()) <= ids | set(adv.PART_LISTS)                                  # no top-level key is left outside every part

EXAMPLE = ROOT / "skills" / "builtin" / "tmall-product-content" / "references" / "conversion-advice.example.json"

def test_the_shipped_example_advice_file_is_the_stand_in_data_and_passes_the_check():
    # the example the stage 3 page tells Easel to copy the structure from must stay in step with the check: it is the stand-in data, field for field
    example = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    assert example == good_advice(), ("the shipped example is out of step with tests/tmall_fixture_advice.py: rewrite it with "
                                      "json.dumps(good_advice(), ensure_ascii=False, indent=1) plus a final newline")
    assert adv.check(example, good_sheet(), RULES) == []

# ---- the method packs --------------------------------------------------------------------------------------------------------------

def make_packs(root, skip=()):
    for name in adv.PACKS:
        if name in skip: continue
        inner = root / "work" / "team-packages" / "xiaobai-ecommerce" / f"{name}-v1.0" / f"pack-{name}"
        (inner / "references").mkdir(parents=True)
        (inner / "SKILL.md").write_text("# s", encoding="utf-8")
        for n in ("a.md", "b.json", "c.html", *adv.NOT_READ): (inner / "references" / n).write_text("x", encoding="utf-8")
    return root

def test_packs_prints_each_pack_file_stage_3_reads_and_exits_zero(tmp_path, capsys):
    assert adv.main(["packs"], root=make_packs(tmp_path)) == 0
    out = capsys.readouterr().out.splitlines()
    assert len(out) == 8 * 3 and any(l.endswith("SKILL.md") for l in out) and any(l.endswith("b.json") for l in out)
    assert not any(l.endswith("c.html") for l in out)                      # HTML templates are not read
    assert not any(l.endswith(n) for l in out for n in ("export-guide.md", "screenshot-guide.md", "output-templates.md", "algorithm-mapping.md"))   # nor the files the design does not apply
    assert any("detail-page-optimizer" in l for l in out) and any("review-analyzer" in l for l in out)

def test_packs_names_a_missing_pack_and_exits_two(tmp_path, capsys):
    assert adv.main(["packs"], root=make_packs(tmp_path, skip=("main-image-analysis",))) == 2
    err = capsys.readouterr().err
    assert "main-image-analysis" in err and "xiaobai-ecommerce" in err and "<name>-v<version>/<folder>/SKILL.md" in err     # where it looked and the layout it expects

def test_packs_without_the_private_folder_or_without_packs_says_so_and_exits_two(tmp_path, capsys):
    assert adv.main(["packs"], root=tmp_path) == 2
    assert "not on this machine" in capsys.readouterr().err
    (tmp_path / "work").mkdir()
    assert adv.main(["packs"], root=tmp_path) == 2
    err = capsys.readouterr().err
    assert "not on this machine" in err and all(n in err for n in adv.PACKS)

# ---- the commands ------------------------------------------------------------------------------------------------------------------

def product(tmp_path):
    common.write_json(tmp_path / "conversion-advice.json", good_advice())
    common.write_json(tmp_path / "fact-sheet.json", good_sheet())
    return tmp_path

def run(*args):
    return subprocess.run([sys.executable, str(SCRIPTS / "tmall_advice.py"), *map(str, args)], capture_output=True, text=True)

def test_check_command_exits_two_naming_the_missing_file_one_with_the_problems_and_zero_when_clean(tmp_path):
    r = run("check", tmp_path); assert r.returncode == 2 and "conversion-advice.json" in r.stderr
    product(tmp_path)
    r = run("check", tmp_path); assert r.returncode == 0 and "OK" in r.stdout
    bad = good_advice(); bad["fixes"].pop(0); common.write_json(tmp_path / "conversion-advice.json", bad)
    r = run("check", tmp_path); assert r.returncode == 1 and "P0 has 1 fixes" in r.stdout

def approve(folder):
    state = tmall_flow.load_state(folder)
    tmall_flow.approve_text(state, common.sha256(Path(folder) / "conversion-advice.json"), "批准文字", "2026-11-03")
    tmall_flow.save_state(folder, state)

def test_plan_command_writes_the_plan_only_for_approved_text_that_has_not_changed(tmp_path):
    product(tmp_path)
    r = run("plan", tmp_path); assert r.returncode == 2 and not (tmp_path / "plan.json").exists()          # no approval recorded
    assert "has not been approved" in r.stderr and "approve-text" in r.stderr
    approve(tmp_path)
    r = run("plan", tmp_path); assert r.returncode == 0 and (tmp_path / "plan.json").is_file()
    check = subprocess.run([sys.executable, str(SCRIPTS / "tmall_plan.py"), "check", str(tmp_path)], capture_output=True, text=True)
    assert check.returncode == 0, check.stdout
    plan = json.loads((tmp_path / "plan.json").read_text(encoding="utf-8"))
    assert plan["main_size"] == [750, 1000] and len(plan["main_images"]) == 5 and "K9" not in {c["id"] for c in plan["claims"]}
    assert plan["selling_point_map"]["K2"] == "M2" and plan["main_images"][1]["role"] == "trust_proof"
    (tmp_path / "plan.json").unlink()
    changed = good_advice(); changed["diagnosis"]["sentence"] = "改过的一句话。"; common.write_json(tmp_path / "conversion-advice.json", changed)
    r = run("plan", tmp_path); assert r.returncode == 2 and not (tmp_path / "plan.json").exists()          # the text changed after its approval
    assert "changed after the owner's approval of 2026-11-03" in r.stderr

def test_check_command_names_a_file_that_is_not_json_or_has_a_part_of_the_wrong_shape(tmp_path):
    # autoplan DX review: an agent reads the message, never a traceback
    common.write_json(tmp_path / "fact-sheet.json", good_sheet())
    (tmp_path / "conversion-advice.json").write_text("{not json", encoding="utf-8")
    r = run("check", tmp_path); assert r.returncode == 1 and "not valid JSON" in r.stdout and "Traceback" not in r.stderr
    bad = good_advice(); bad["cards"] = {"K1": "x"}; common.write_json(tmp_path / "conversion-advice.json", bad)
    r = run("check", tmp_path); assert r.returncode == 1 and "Traceback" not in r.stderr and r.stdout.strip()
    common.write_json(tmp_path / "conversion-advice.json", good_advice()); (tmp_path / "fact-sheet.json").write_text("{not json", encoding="utf-8")
    r = run("check", tmp_path); assert r.returncode == 1 and "fact-sheet.json is not valid JSON" in r.stdout and "Traceback" not in r.stderr   # eng review: a broken fact sheet is named too

def test_a_fact_sheet_of_the_wrong_shape_is_blamed_on_the_fact_sheet_not_the_advice_file(tmp_path):
    # QA: a sheet with no facts list was reported as "conversion-advice.json has a part of the wrong shape", sending the agent to the wrong file
    common.write_json(tmp_path / "conversion-advice.json", good_advice())
    for bad in ({}, [1], {"facts": [{"id": "F1"}]}):
        common.write_json(tmp_path / "fact-sheet.json", bad)
        r = run("check", tmp_path)
        assert r.returncode == 1 and "fact-sheet.json" in r.stdout and "conversion-advice.json has" not in r.stdout and "Traceback" not in r.stderr, (bad, r.stdout)

def test_plan_command_refuses_an_approved_file_that_fails_its_check(tmp_path):
    bad = good_advice(); bad["fixes"].pop(0); common.write_json(tmp_path / "conversion-advice.json", bad); common.write_json(tmp_path / "fact-sheet.json", good_sheet())
    approve(tmp_path)
    r = run("plan", tmp_path); assert r.returncode == 1 and not (tmp_path / "plan.json").exists()


# ---- coverage fill (pipeline Step 7): spec 3h rules and contracts no test broke on purpose -----------------------------------------------

def _count_fixes(level, n):
    """Edit that leaves exactly n fixes at one level (extra ones copy the first fix of that level; fewer drop from the end)."""
    def edit(a):
        same = [f for f in a["fixes"] if f["level"] == level]
        a["fixes"] = [f for f in a["fixes"] if f["level"] != level] + [dict(same[0], id=f"{level}-{i}") for i in range(n)]
    return edit

@pytest.mark.parametrize("level,n,fails", [("P0", 1, True), ("P0", 2, False), ("P0", 3, False), ("P0", 4, True),
                                           ("P1", 2, True), ("P1", 3, False), ("P1", 5, False), ("P1", 6, True),
                                           ("P2", 1, True), ("P2", 2, False), ("P2", 3, False), ("P2", 4, True)])
def test_the_fix_counts_per_level_are_two_to_three_three_to_five_and_two_to_three(level, n, fails):
    found = [x for x in problems(_count_fixes(level, n)) if x.startswith("fixes:")]
    assert bool(found) == fails, found
    if fails:
        assert f"{level} has {n} fixes" in found[0]

@pytest.mark.parametrize("field", ["location", "current", "change_to", "sample_copy", "picture_advice", "reason", "chain_stage", "measure"])      # spec 3d: the eight fields
def test_a_fix_needs_each_of_its_eight_fields_and_a_blank_one_counts_as_missing(field):
    assert any(f"fix X1: lacks {field}" in x for x in problems(lambda a: a["fixes"][0].update({field: "  "})))
    assert any(f"fix X1: lacks {field}" in x for x in problems(lambda a: a["fixes"][0].pop(field)))

@pytest.mark.parametrize("field,label", [("point", "point"), ("question", "question"), ("grade", "grade"), ("source", "source"), ("quadrant", "quadrant"),
                                         ("placement", "placement"), ("benefit_id", "benefit id")])
def test_a_card_needs_each_of_its_parts_named_by_the_spec(field, label):
    assert any(f"card K2: lacks its {label}" in x for x in problems(lambda a: card(a, "K2").pop(field)))

def test_a_kept_screen_keeps_the_card_structure_and_its_grade_rules_are_notes():
    # spec 3e and the calls: a kept screen needs a card; a number or effect claim on a card that is not green is a note beside the line (issue 18)
    def weak_card(a):
        line(a, "detail_screens", "D2").update(kind="effect"); card(a, "K7").update(grade="yellow")
    assert problems(weak_card) == []
    assert any(n["kind"] == "number_grade" and n["part"] == "D2" and "K7" in n["rule"] for n in notes_of(weak_card))
    assert any("D2 line D2.1: cites no selling-point card" in x for x in problems(lambda a: line(a, "detail_screens", "D2").update(card=None)))
    assert not any("K9" in x for x in problems(lambda a: line(a, "detail_screens", "D2").update(card="K9")))          # a red card on a line is a note, not a problem

@pytest.mark.parametrize("path,kind", [("words.banned", "banned"), ("words.banned_unlisted", "banned"), ("words.after_state", "after_state"),
                                       ("bonded.must_not", "bonded"), ("bonded.must_not_unlisted", "bonded"), ("words.internal", "internal")])
def test_every_word_of_every_rules_file_list_gives_a_note_beside_the_line_and_never_a_problem(path, kind):
    # spec 3h, now advice (issue 18): the advice check reads the same rules-file lists as stage 6's wording check, the confirmed and the proposal lists alike
    words = tmall_rules.value(RULES, path)
    assert words, path
    edit = lambda a, w: line(a, "detail_screens", "D2").update(text=f"每日{w}")
    refused = [w for w in words if [x for x in problems(lambda a, w=w: edit(a, w)) if w in x]]
    missed = [w for w in words if not any(n["kind"] == kind and n.get("word") == w and n["source"].endswith(path) and n["part"] == "D2" and n["line"] == "D2.1"
                                          for n in notes_of(lambda a, w=w: edit(a, w)))]
    assert refused == [] and missed == []

def test_the_check_command_names_a_missing_fact_sheet_the_same_way_as_a_missing_advice_file(tmp_path):
    common.write_json(tmp_path / "conversion-advice.json", good_advice())
    r = run("check", tmp_path); assert r.returncode == 2 and r.stderr.split("missing ", 1)[1].strip() == "fact-sheet.json"

@pytest.mark.parametrize("missing", ["detail-page-optimizer", "selling-point-brainstorm", "competitor-analyzer", "main-image-analysis", "main-image-optimizer",
                                     "main-image-design-brief", "detail-page-image-generator", "review-analyzer"])      # spec: all eight, not the constant under test
def test_packs_requires_all_eight_packs_and_names_whichever_one_is_missing(tmp_path, capsys, missing):
    # spec, Contract — missing method: stage 3 applies six of the packs and stage 2's gaps section the other two, and `packs` needs every one
    assert adv.main(["packs"], root=make_packs(tmp_path, skip=(missing,))) == 2
    err = capsys.readouterr().err
    assert err.split("missing ", 1)[1].split(" under ")[0] == missing                  # exactly the pack that is absent is named
    assert missing in adv.PACKS and len(adv.PACKS) == 8

def narrowed(lines):
    """Issue 33: a plan line carries only its words and what places and traces them (the notes about it stay in the advice file)."""
    return [{k: ln[k] for k in adv.PLAN_LINE_FIELDS if k in ln} for ln in lines]

def test_the_plan_written_from_the_rewrite_carries_every_part_of_each_image_screen_and_card_the_image_stages_read():
    advice, sheet = good_advice(), good_sheet()
    card(advice, "K8")["headline"] = True; card(advice, "K3")["headline"] = False         # a headline card nobody cites still becomes a claim
    card(advice, "K11")["placement"] = "D5"
    advice["cards"].append(dict(card(advice, "K11"), id="K12", benefit_id="B12", headline=True, placement="D5"))
    plan = adv.build_plan(advice, sheet)
    assert plan["main_size"] == [750, 1000] and plan["style_lock"] == advice["build"]["style_lock"] and plan["angle_note"] == advice["build"]["angle_note"]
    for src, item in zip(advice["main_images"], plan["main_images"]):
        assert item["id"] == src["id"] and item["question"] == src["doubt"] and item["copy"] == narrowed(src["copy"]) and item["role"] == src["role"]
        assert item["card_ids"] == [src["copy"][0]["card"]] and item["brief"] == src["brief"] and item["pack_angle"] == src["pack_angle"]
        assert item["scene"] == src["scene"] and item["click_reason"] == src["click_reason"] and item["checks"] == src["checks"]
    assert plan["main_images"][0]["directions"] == ["卖点方向", "场景方向", "突破方向"] and "directions" not in plan["main_images"][1]
    assert plan["main_images"][4]["comparison"] == advice["main_images"][4]["comparison"] and plan["main_images"][2]["varies"] == "放大包装并裁切"
    for src, item in zip(advice["detail_screens"], plan["detail_screens"]):
        assert item["question"] == src["doubt"] and item["copy"] == narrowed(src["copy"]) and item["mark"] == src["mark"] and item["assets"] == src["assets"]
        assert all(item[k] == src[k] for k in ("module", "goal", "headline", "body_points", "picture", "design_note"))
    claims = {c["id"]: c for c in plan["claims"]}
    assert "K9" not in claims and {"K1", "K2", "K8", "K12"} <= set(claims) and "K3" in claims          # cited cards and headline cards; K9 is red and cited by nobody
    k1 = claims["K1"]
    assert k1 == {"id": "K1", "text": "每天一勺，约10克", "grade": "green", "fact_ids": ["F1"], "benefit_id": "B1", "headline": True}
    assert plan["selling_point_map"]["K1"] == "M1" and plan["selling_point_map"]["K12"] == "D5" and "K9" not in plan["selling_point_map"]
    assert all(plan["selling_point_map"][c["id"]] == c["placement"] for c in advice["cards"] if c["id"] in plan["selling_point_map"])


def test_the_diagnosis_must_carry_its_data_line_whether_or_not_back_office_figures_exist():
    # spec 3a: without back-office data one line says the diagnosis rests on page structure and visible material only; with the per-product
    # sheet or screenshots the line gives the figures used and the period. Either way the line is there.
    assert problems() == []                                                             # the fixture's line says it rests on page structure only
    for edit in (lambda a: a.pop("data_line"), lambda a: a.update(data_line=""), lambda a: a.update(data_line="  "), lambda a: a.update(data_line=None)):
        assert any("data_line: the diagnosis must carry its data line" in x for x in problems(edit)), edit
    assert problems(lambda a: a.update(data_line="后台数据：2026-10-01 至 2026-10-31，详情页跳出率 62%，首屏停留 3 秒。")) == []      # the other form is accepted too


# ---- issue 17: the head-to-head comparison and the evidence behind every statement about a competitor ----------------------------------------

def rows(a): return a["comparison"]["rows"]
def cell(a, n, item): return next(c for c in rows(a)[n]["cells"] if c["item_id"] == item)
def gap(a, kind): return next(g for g in a["gaps"] if g["kind"] == kind)

COMPARISON_BREAKS = [
    # the comparison part itself
    (lambda a: a.pop("comparison"), "comparison: the head-to-head comparison is missing"),
    (lambda a: a["comparison"].pop("note_id"), "comparison: lacks the pattern note's knowledge-base id"),
    (lambda a: a["comparison"].update(listings=[]), "comparison: lists no studied listing"),
    (lambda a: a["comparison"]["listings"][0].pop("captured"), "comparison listing 1: lacks its brand, item id or capture date"),
    (lambda a: a["comparison"]["listings"][0].update(item_id="999"), "comparison listing 999: not a listing in the pattern note"),
    (lambda a: a["comparison"].update(rows=[]), "comparison: has no rows"),
    (lambda a: a["comparison"].pop("coverage"), "comparison: lacks its coverage statement"),
    (lambda a: a["comparison"]["coverage"].update(listings=9), "comparison coverage: says 9 listings but the comparison studies 2"),
    (lambda a: a["comparison"]["coverage"].update(images=3), "comparison: lacks its coverage statement"),
    # the rows
    (lambda a: rows(a)[0]["cells"].pop(), "comparison row 1 ('每份剂量'): lacks a cell for listing 222"),
    (lambda a: rows(a)[0].pop("ours"), "comparison row 1 ('每份剂量'): lacks our cell"),
    (lambda a: rows(a)[0].update(verdict="draw"), "comparison row 1 ('每份剂量'): verdict 'draw' is not one of win, level, lose"),
    (lambda a: rows(a)[0].update(answered_by=None), "comparison row 1 ('每份剂量'): names no image or screen of the rewrite that answers it"),
    (lambda a: rows(a)[0].update(answered_by="M9"), "comparison row 1 ('每份剂量'): names no image or screen of the rewrite that answers it"),
    (lambda a: rows(a)[0]["cells"].__setitem__(0, {"item_id": "111"}), "cell for listing 111 has neither its text with evidence nor a not-recorded mark"),
    (lambda a: rows(a)[1]["cells"][1].pop("not_recorded"), "cell for listing 222 has neither its text with evidence nor a not-recorded mark"),
    # our cells
    (lambda a: rows(a)[0]["ours"].update(fact_ids=[]), "comparison row 1 ('每份剂量') our cell: names no settled fact id"),
    (lambda a: rows(a)[0]["ours"].update(fact_ids=["F1", "F9"]), "our cell: rests on F9, which is not a settled fact"),
    # a statement about a competitor carries its evidence
    (lambda a: gap(a, "learn").pop("evidence"), "gap (learn) '领先者把检测证明放得更靠前': carries no evidence pointer"),
    (lambda a: gap(a, "test").update(evidence=[]), "gap (test) '主图1试场景图和卖点图哪个点击高': carries no evidence pointer"),
    (lambda a: cell(a, 0, "111").pop("evidence"), "comparison row 1 ('每份剂量') cell for listing 111: carries no evidence pointer"),
    (lambda a: a["fixes"][1].pop("evidence"), "fix X2: names a studied competitor or says what the leaders do, but carries no evidence pointer"),
    (lambda a: a["fixes"][0].update(sample_copy="BrandA 的写法：每天一勺"), "fix X1: names a studied competitor or says what the leaders do, but carries no evidence pointer"),
    (lambda a: a["calls"].append({"text": "头部商品都不在主图放价格，我们也不放。"}), "call 3: names a studied competitor or says what the leaders do, but carries no evidence pointer"),
    # a pointer must lead somewhere real
    (lambda a: gap(a, "learn")["evidence"][0].pop("ref"), "gap (learn) '领先者把检测证明放得更靠前': an evidence pointer lacks its brand, item id or reference"),
    (lambda a: gap(a, "learn")["evidence"][0].update(item_id="999"), "evidence names item 999, which is not a listing in the pattern note"),
    (lambda a: cell(a, 0, "111")["evidence"][0].update(ref="KB-NOPE"), "evidence KB-NOPE is not in the knowledge-base catalog and is not a capture file that exists"),
    (lambda a: a["fixes"][1]["evidence"][0].update(ref="111_detail_99.jpg"), "fix X2: evidence 111_detail_99.jpg is not in the knowledge-base catalog"),
    # a count lists what it counts
    (lambda a: gap(a, "learn").update(claim_count={"n": 3, "of": 2}), "gap (learn) '领先者把检测证明放得更靠前': claims 3 of 2 but its evidence lists 2 listings"),
    (lambda a: gap(a, "learn").update(claim_count={"n": 2, "of": 9}), "claims 2 of 9 but the comparison studies 2 listings"),
    (lambda a: gap(a, "learn").update(evidence=[pointer("111", "KB-IMG-A1"), pointer("111", "KB-IMG-A2")]), "claims 2 of 2 but its evidence lists 1 listings"),
    # competitor names stay off the product page
]

@pytest.mark.parametrize("edit,expect", COMPARISON_BREAKS, ids=[str(i) for i in range(len(COMPARISON_BREAKS))])
def test_each_rule_of_the_comparison_and_the_evidence_is_enforced(edit, expect):
    found = problems(edit)
    assert any(expect in x for x in found), found

def test_a_file_with_the_comparison_and_every_pointer_passes_and_a_not_recorded_cell_needs_no_evidence():
    assert problems() == []
    assert cell(good_advice(), 1, "222") == {"item_id": "222", "not_recorded": True}              # the read does not hold it: said, never guessed

def test_the_comparison_is_a_whole_section_a_ruling_can_name_and_the_verdicts_are_the_three():
    assert "comparison" in adv.parts(good_advice()) and adv.parts(good_advice())["comparison"] == good_advice()["comparison"]
    assert adv.COMPARE_VERDICTS == ("win", "level", "lose")

def test_a_pointer_to_a_capture_file_that_exists_passes_even_when_the_catalog_does_not_list_it(tmp_path):
    (tmp_path / "capture-111.jpg").write_bytes(b"x")
    ev = {**adv.load_evidence(good_note(), good_catalog(), folder=tmp_path), "brand_dir": EVIDENCE["brand_dir"]}
    edit = lambda a: gap(a, "test").update(evidence=[pointer("111", "capture-111.jpg")])
    assert problems(edit, evidence=ev) == []
    assert any("capture-111.jpg is not in the knowledge-base catalog" in x for x in problems(edit))     # without the folder it is nothing

def test_a_pattern_claim_of_seven_of_nine_lists_seven_listings_of_nine():
    items = ["111", "222"] + [str(i) for i in range(3, 10)]            # nine studied listings; the other gaps' pointers name 111 and 222
    seven = [{"brand": f"Brand{i}", "item_id": i, "ref": "KB-IMG-A1"} for i in items[:7]]
    def nine(a):
        a["comparison"]["listings"] = [{"brand": f"Brand{i}", "item_id": i, "captured": "2026-11-02", "screens": {"main": {"set_apart": [], "content": 5}, "detail": {"set_apart": [1], "content": 10}}}
                                       for i in items]
        a["comparison"]["coverage"]["listings"] = 9
        for r in rows(a):
            r["cells"] = [{"item_id": i, "not_recorded": True} for i in items]
        for m in a["main_images"] + a["detail_screens"]:                         # issue 30: every position's analysis covers every studied listing; the seven new ones have no such image
            if not any(e.get("no_leader") for e in m["leaders"]):
                m["leaders"] += [{"brand": f"Brand{i}", "item_id": i, "none_here": "这家没有这张图"} for i in items[2:]]
        gap(a, "learn").update(claim_count={"n": 7, "of": 9}, evidence=seven)
    ev = {**adv.load_evidence("".join(f"## Listing {i}\n" for i in items), good_catalog()), "brand_dir": EVIDENCE["brand_dir"]}
    assert problems(nine, evidence=ev) == []
    def eight(a):
        nine(a); gap(a, "learn")["evidence"] = seven + [{"brand": "Brand8", "item_id": "8", "ref": "KB-IMG-A1"}]
    assert any("claims 7 of 9 but its evidence lists 8 listings" in x for x in problems(eight, evidence=ev))

# ---- the check on a folder: it finds the note and the catalog, and stops with exit 2 when it cannot ----------------------------------------------

def test_the_catalog_and_the_note_are_read_the_way_the_knowledge_base_writes_them():
    ev = adv.load_evidence(good_note(), good_catalog())
    assert ev["listings"] == {"111", "222"}
    assert {"KB-IMG-A1", "111_main_00.jpg", NOTE_ID} <= set(ev["paths"])          # an id and a capture file name both resolve
    assert ev["paths"]["KB-IMG-A1"] == "05-research/111_main_00.jpg" and ev["paths"]["111_main_00.jpg"] == "05-research/111_main_00.jpg"

def test_the_brand_folder_is_found_through_the_profile_mapping_or_the_setting(tmp_path, monkeypatch):
    kb = tmp_path / "kb" / "acme"; (kb / "profile").mkdir(parents=True)
    product_dir = tmp_path / "outputs" / "Acme" / "天猫商品内容" / "demo-powder"; product_dir.mkdir(parents=True)
    monkeypatch.delenv("TMALL_BRAND_DIR")
    assert adv.find_brand_dir(product_dir, settings={"EASEL_PROFILE_DIRS": f"acme={kb / 'profile'}"}) == kb          # the output folder's brand, matched without regard to case
    assert adv.find_brand_dir(product_dir, settings={"EASEL_PROFILE_DIRS": ""}) is None
    monkeypatch.setenv("TMALL_BRAND_DIR", str(kb))
    assert adv.find_brand_dir(product_dir, settings={"EASEL_PROFILE_DIRS": ""}) == kb

def test_a_folder_check_with_every_source_reachable_passes_and_the_command_prints_ok(tmp_path):
    product(tmp_path)
    assert adv.check_folder(tmp_path) == (0, [])
    r = run("check", tmp_path); assert r.returncode == 0 and "OK" in r.stdout

def test_the_folder_check_exits_two_naming_what_it_cannot_reach_and_never_skips_the_evidence_rules(tmp_path, monkeypatch):
    product(tmp_path)
    monkeypatch.setenv("TMALL_BRAND_DIR", str(tmp_path / "no-such-folder"))                    # the brand's folder is not there
    code, found = adv.check_folder(tmp_path)
    assert code == 2 and "knowledge-base folder" in found[0] and "no-such-folder" in found[0]
    r = run("check", tmp_path); assert r.returncode == 2 and "knowledge-base folder" in r.stderr
    kb = write_stand_in_kb(tmp_path / "kb"); (kb / "CATALOG.md").unlink()                      # the catalog is not there
    monkeypatch.setenv("TMALL_BRAND_DIR", str(kb))
    code, found = adv.check_folder(tmp_path); assert code == 2 and "CATALOG.md" in found[0]
    (kb / "CATALOG.md").write_text(good_catalog().replace(NOTE_ID, "KB-OTHER"), encoding="utf-8")      # the note is not in it
    code, found = adv.check_folder(tmp_path); assert code == 2 and f"pattern note {NOTE_ID}" in found[0]
    (kb / "CATALOG.md").write_text(good_catalog(), encoding="utf-8"); (kb / "05-research" / "pattern-note.md").unlink()   # listed but the file is gone
    code, found = adv.check_folder(tmp_path); assert code == 2 and "pattern-note.md" in found[0]

def test_an_unreachable_knowledge_base_does_not_hide_a_missing_comparison(tmp_path, monkeypatch):
    bad = good_advice(); bad.pop("comparison"); common.write_json(tmp_path / "conversion-advice.json", bad); common.write_json(tmp_path / "fact-sheet.json", good_sheet())
    monkeypatch.setenv("TMALL_BRAND_DIR", str(tmp_path / "no-such-folder"))
    code, found = adv.check_folder(tmp_path)
    assert code == 1 and any("the head-to-head comparison is missing" in x for x in found)
