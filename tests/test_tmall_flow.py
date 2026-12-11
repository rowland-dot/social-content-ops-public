import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import pytest
import tmall_flow as fl
import tmall_common as common
from tmall_fixture_advice import good_advice, good_sheet, write_stand_in_kb

@pytest.fixture(autouse=True)
def stand_in_knowledge_base(tmp_path_factory, monkeypatch):
    """The check on a folder finds the brand's knowledge-base folder through TMALL_BRAND_DIR (issue 17); here it is a made-up one."""
    monkeypatch.setenv("TMALL_BRAND_DIR", str(write_stand_in_kb(tmp_path_factory.mktemp("kb"))))

V = lambda lid, d, ok=True: {"listing_id": lid, "direction": d, "image": f"{lid}.png", "checks_passed": ok}
THREE = {"A": V("L1", "close-up"), "B": V("L2", "flat lay"), "C": V("L3", "in use")}
FP = "abc123"          # a stand-in advice-file fingerprint

def approved():
    s = fl.new_state(); fl.approve_text(s, FP, "批准文字", "2026-11-03"); return s

def test_only_the_headline_may_be_made_before_a_pick():
    s = approved(); fl.register_versions(s, THREE)
    assert fl.may_make(s, "M1", FP) and not fl.may_make(s, "M2", FP) and not fl.may_make(s, "D1", FP)
    fl.pick(s, "B")
    assert fl.may_make(s, "M2", FP) and s["headline"]["picked"] == "B"

def test_versions_must_differ_in_listing_and_direction_and_all_pass_the_checks():
    s = fl.new_state()
    with pytest.raises(fl.FlowError, match="listing"):
        fl.register_versions(s, {"A": V("L1", "x"), "B": V("L1", "y"), "C": V("L3", "z")})
    with pytest.raises(fl.FlowError, match="direction"):
        fl.register_versions(s, {"A": V("L1", "x"), "B": V("L2", "x"), "C": V("L3", "z")})
    with pytest.raises(fl.FlowError, match="checks"):
        fl.register_versions(s, {"A": V("L1", "x", False), "B": V("L2", "y"), "C": V("L3", "z")})
    with pytest.raises(fl.FlowError, match="A, B and C"):
        fl.register_versions(s, {"A": V("L1", "x")})

def test_a_ruling_on_the_versions_remakes_them_and_makes_nothing_else():
    s = approved(); fl.register_versions(s, THREE)
    fl.rule_on_versions(s, "make the pack larger")
    assert s["headline"]["versions"] is None and not fl.may_make(s, "M2", FP)
    assert s["style_lock_version"] == 2 and s["headline"]["rulings"] == ["make the pack larger"]

def test_a_pick_is_impossible_before_versions_exist():
    with pytest.raises(fl.FlowError): fl.pick(fl.new_state(), "A")

def test_a_rejection_remakes_only_the_named_images_and_the_rest_stay_byte_identical():
    s = fl.new_state(); fl.register_versions(s, THREE); fl.pick(s, "A")
    todo = fl.reject(s, "image 3 is too dark", affected=["M3"])
    assert todo == ["M3"] and s["images"]["M3"]["status"] == "to_remake"
    before = {"M1": "h1", "M2": "h2", "M3": "h3"}
    assert fl.changed_outside(before, {"M1": "h1", "M2": "h2", "M3": "NEW"}, affected=["M3"]) == []
    assert fl.changed_outside(before, {"M1": "CHANGED", "M2": "h2", "M3": "NEW"}, affected=["M3"]) == ["M1"]

def test_the_approval_page_needs_every_report_complete_and_passed():
    ok = {"complete": True, "passed": True}
    assert fl.may_show_approval({"M1": ok, "M2": ok}, ["M1", "M2"]) is True
    assert fl.may_show_approval({"M1": ok, "M2": {"complete": True, "passed": False}}, ["M1", "M2"]) is False
    assert fl.may_show_approval({"M1": ok}, ["M1", "M2"]) is False

def test_status_command_creates_and_reports_the_flow_file(tmp_path):
    import json, subprocess, sys
    r = subprocess.run([sys.executable, str(SCRIPTS / "tmall_flow.py"), "status", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout) == {"style_lock_version": 1, "versions_ready": False, "picked": None,
                                                         "text_approved": False, "text_approved_on": None}
    assert (tmp_path / "flow.json").is_file()

def test_state_saved_by_a_script_is_what_the_next_script_loads(tmp_path):
    s = fl.load_state(tmp_path); fl.register_versions(s, THREE); fl.pick(s, "C"); fl.save_state(tmp_path, s)
    assert fl.load_state(tmp_path)["headline"]["picked"] == "C" and not list(tmp_path.glob("*.tmp"))

def test_the_picked_version_is_copied_up_beside_the_other_images_byte_for_byte(tmp_path):
    # reviewed-plan audit pass 3: the three versions are composed as M1 in headline/A, B and C (Task 27), and the handover reads every
    # main image from one folder, so a picked M1 left in headline/B stopped it with "No such file ... M1.png" (probed)
    s = fl.new_state(); fl.register_versions(s, THREE)
    with pytest.raises(fl.FlowError, match="picked"):
        fl.promote_pick(tmp_path, s)
    b = tmp_path / "headline" / "B"; (b / "M1.layers").mkdir(parents=True)
    for n in ("M1.png", "M1.base.png", "M1.layout.json", "M1.manifest.json", "M1.layers/scene.png"): (b / n).write_bytes(n.encode())
    (tmp_path / "headline" / "A").mkdir(); (tmp_path / "headline" / "A" / "M1.png").write_bytes(b"A")
    fl.pick(s, "B")
    assert fl.promote_pick(tmp_path, s) == ["M1.base.png", "M1.layers", "M1.layout.json", "M1.manifest.json", "M1.png"]
    assert (tmp_path / "M1.png").read_bytes() == b"M1.png" and (tmp_path / "M1.layers" / "scene.png").read_bytes() == b"M1.layers/scene.png"
    fl.pick(s, "A"); fl.promote_pick(tmp_path, s)          # a later pick replaces the earlier copy, its layer folder included
    assert (tmp_path / "M1.png").read_bytes() == b"A" and not (tmp_path / "M1.layers").exists()
    fl.pick(s, "C")
    with pytest.raises(fl.FlowError, match="no M1.png"):    # a version never composed is named, not copied as nothing
        fl.promote_pick(tmp_path, s)


# ---- the text gate (stage 4): nothing is made before the owner approves the text, and the approval holds only for the text he approved ----

def test_no_image_not_even_the_headline_is_made_before_the_text_is_approved_or_after_it_changed():
    s = fl.new_state()
    assert not fl.may_make(s, "M1", FP)                       # nothing approved yet
    fl.approve_text(s, FP, "批准文字", "2026-11-03")
    assert fl.may_make(s, "M1", FP) and s["text"]["approved"] == {"words": "批准文字", "date": "2026-11-03", "sha256": FP}
    assert not fl.may_make(s, "M1", "another-fingerprint")    # the text changed after approval: the gate closes
    assert not fl.text_approved({"headline": s["headline"]}, FP)            # a flow file from before this change has no approval

def test_an_approval_needs_the_owners_own_words():
    with pytest.raises(fl.FlowError, match="own words"):
        fl.approve_text(fl.new_state(), FP, "  ", "2026-11-03")

def test_the_headline_versions_take_exactly_the_three_directions_named_for_main_image_1():
    fl.register_versions(fl.new_state(), THREE, directions=["close-up", "flat lay", "in use"])
    with pytest.raises(fl.FlowError, match="three directions named for main image 1"):
        fl.register_versions(fl.new_state(), THREE, directions=["close-up", "flat lay", "other"])
    fl.register_versions(fl.new_state(), THREE)                 # no directions handed in: the unchanged rules apply

def product(tmp_path):
    common.write_json(tmp_path / "conversion-advice.json", good_advice()); common.write_json(tmp_path / "fact-sheet.json", good_sheet())
    return tmp_path

def run(*args):
    import subprocess, sys
    return subprocess.run([sys.executable, str(SCRIPTS / "tmall_flow.py"), *map(str, args)], capture_output=True, text=True)

def test_approve_text_records_the_words_the_date_and_the_fingerprint_and_status_reports_it(tmp_path):
    import json
    product(tmp_path)
    r = run("approve-text", tmp_path, "--words", "文字没问题，批准"); assert r.returncode == 0, r.stderr
    approved = fl.load_state(tmp_path)["text"]["approved"]
    assert approved["words"] == "文字没问题，批准" and approved["sha256"] == common.sha256(tmp_path / "conversion-advice.json") and approved["date"]
    status = json.loads(run("status", tmp_path).stdout)
    assert status["text_approved"] is True and status["text_approved_on"] == approved["date"]
    run("begin-ruling", tmp_path); run("compare-ruling", tmp_path); run("approve-text", tmp_path, "--words", "再批准")
    assert not (tmp_path / "ruling-changes.json").exists() and not (tmp_path / "conversion-advice.prev.json").exists()   # approval closes the ruling
    changed = good_advice(); changed["diagnosis"]["sentence"] = "改过的一句话。"; common.write_json(tmp_path / "conversion-advice.json", changed)
    status = json.loads(run("status", tmp_path).stdout)
    assert status["text_approved"] is False and status["text_approved_on"] is None          # a ruling changes the fingerprint, which closes the gate

def test_approve_text_refuses_a_missing_or_failing_advice_file_and_records_nothing(tmp_path):
    r = run("approve-text", tmp_path, "--words", "批准"); assert r.returncode == 2 and "conversion-advice.json" in r.stderr
    bad = good_advice(); bad["fixes"].pop(0); common.write_json(tmp_path / "conversion-advice.json", bad); common.write_json(tmp_path / "fact-sheet.json", good_sheet())
    r = run("approve-text", tmp_path, "--words", "批准"); assert r.returncode == 2 and "P0 has 1 fixes" in r.stderr
    assert fl.load_state(tmp_path)["text"]["approved"] is None

def test_approve_text_with_blank_words_is_refused_by_the_command_and_records_nothing(tmp_path):
    product(tmp_path)
    r = run("approve-text", tmp_path, "--words", "  "); assert r.returncode == 2 and "own words" in r.stderr
    assert fl.load_state(tmp_path)["text"]["approved"] is None

def edit_advice(folder, edit):
    a = common.read_json(folder / "conversion-advice.json"); edit(a); common.write_json(folder / "conversion-advice.json", a)

def test_a_ruling_keeps_the_advice_file_and_lists_only_the_parts_that_changed(tmp_path):
    import json
    product(tmp_path)
    assert run("begin-ruling", tmp_path).returncode == 0
    assert (tmp_path / "conversion-advice.prev.json").read_bytes() == (tmp_path / "conversion-advice.json").read_bytes()
    edit_advice(tmp_path, lambda a: next(m for m in a["main_images"] if m["id"] == "M2")["copy"][0].update(text="第三方检测 报告编号T-002"))
    r = run("compare-ruling", tmp_path, "--parts", "M2"); assert r.returncode == 0, r.stdout + r.stderr
    assert json.loads(r.stdout) == {"named": ["M2"], "changed": ["M2"], "outside": []}
    edit_advice(tmp_path, lambda a: next(d for d in a["detail_screens"] if d["id"] == "D2")["copy"][0].update(text="300克一罐，约吃一个月"))
    r = run("compare-ruling", tmp_path, "--parts", "M2"); assert r.returncode == 1                       # D2 changed and the ruling did not name it
    assert json.loads(r.stdout)["outside"] == ["D2"]

def test_a_ruling_that_names_no_part_may_change_any_part_and_lists_what_changed_for_the_page(tmp_path):
    import json
    product(tmp_path); run("begin-ruling", tmp_path)
    edit_advice(tmp_path, lambda a: (next(m for m in a["main_images"] if m["id"] == "M2")["copy"][0].update(text="第三方检测 报告编号T-002"),
                                     next(c for c in a["cards"] if c["id"] == "K6").update(point="含I型和III型胶原")))
    r = run("compare-ruling", tmp_path); assert r.returncode == 0
    assert json.loads(r.stdout)["changed"] == ["K6", "M2"] and json.loads(r.stdout)["outside"] == []
    assert json.loads((tmp_path / "ruling-changes.json").read_text(encoding="utf-8"))["changed"] == ["K6", "M2"]
    run("begin-ruling", tmp_path); assert not (tmp_path / "ruling-changes.json").exists()                  # a new ruling starts clean

def test_a_part_added_or_removed_by_a_ruling_counts_as_changed(tmp_path):
    import json
    product(tmp_path); run("begin-ruling", tmp_path)
    edit_advice(tmp_path, lambda a: a["fixes"].append(dict(a["fixes"][2], id="X8")))
    assert json.loads(run("compare-ruling", tmp_path, "--parts", "X1").stdout)["outside"] == ["X8"]
    assert not (tmp_path / "ruling-changes.json").exists()                                   # a refused ruling is not recorded
    assert run("begin-ruling", tmp_path).returncode == 2                                     # and its kept copy stays the baseline

def test_a_ruling_not_yet_accepted_blocks_the_approval_and_a_refused_one_drops_an_earlier_record(tmp_path):
    # spec, Contract — ruling: a change outside the named parts goes back to Easel and the page is not reopened, so nothing is approved on it
    product(tmp_path); run("begin-ruling", tmp_path)
    edit_advice(tmp_path, lambda a: next(m for m in a["main_images"] if m["id"] == "M2")["copy"][0].update(text="第三方检测 报告编号T-002"))
    r = run("approve-text", tmp_path, "--words", "批准"); assert r.returncode == 2 and "compare-ruling" in r.stderr     # begun, not yet compared
    assert fl.load_state(tmp_path)["text"]["approved"] is None
    assert run("compare-ruling", tmp_path, "--parts", "M2").returncode == 0 and (tmp_path / "ruling-changes.json").is_file()
    edit_advice(tmp_path, lambda a: next(d for d in a["detail_screens"] if d["id"] == "D2")["copy"][0].update(text="300克一罐，约吃一个月"))
    assert run("compare-ruling", tmp_path, "--parts", "M2").returncode == 1
    assert not (tmp_path / "ruling-changes.json").exists() and fl.ruling_open(tmp_path)      # the earlier accepted record no longer stands for this file
    assert run("approve-text", tmp_path, "--words", "批准").returncode == 2

def test_a_ruling_that_names_a_part_that_does_not_exist_is_refused_by_name_and_changes_nothing(tmp_path):
    # QA: a mistyped part id was treated as "named nothing", so the refusal listed the real changes as outside with no hint the id was wrong
    import json
    product(tmp_path); run("begin-ruling", tmp_path)
    edit_advice(tmp_path, lambda a: next(m for m in a["main_images"] if m["id"] == "M2")["copy"][0].update(text="第三方检测 报告编号T-002"))
    assert run("compare-ruling", tmp_path, "--parts", "M2").returncode == 0
    for typo in ("ZZ9", "m2"):
        r = run("compare-ruling", tmp_path, "--parts", "M2", typo); assert r.returncode == 2 and typo in r.stderr and "no part" in r.stderr, r.stderr
    assert json.loads((tmp_path / "ruling-changes.json").read_text(encoding="utf-8"))["changed"] == ["M2"]     # the accepted record stands
    r = run("compare-ruling", tmp_path, "--parts", "build"); assert r.returncode == 1                           # a section name is a valid name

def test_a_ruling_that_changes_a_whole_section_it_did_not_name_is_caught(tmp_path):
    import json
    product(tmp_path); run("begin-ruling", tmp_path)
    edit_advice(tmp_path, lambda a: a["build"].update(main_size=[1440, 1920]))
    r = run("compare-ruling", tmp_path, "--parts", "M2"); assert r.returncode == 1 and json.loads(r.stdout)["outside"] == ["build"]

def test_begin_ruling_twice_keeps_the_first_copy_and_compare_without_begin_is_named(tmp_path):
    product(tmp_path)
    r = run("compare-ruling", tmp_path, "--parts", "M2"); assert r.returncode == 2 and "begin-ruling" in r.stderr
    run("begin-ruling", tmp_path); kept = (tmp_path / "conversion-advice.prev.json").read_bytes()
    edit_advice(tmp_path, lambda a: a["diagnosis"].update(sentence="改过的一句话。"))
    r = run("begin-ruling", tmp_path); assert r.returncode == 2 and "already in progress" in r.stderr
    assert (tmp_path / "conversion-advice.prev.json").read_bytes() == kept

def test_a_ruling_whose_result_fails_the_check_is_not_accepted(tmp_path):
    product(tmp_path); run("begin-ruling", tmp_path)
    edit_advice(tmp_path, lambda a: a["fixes"].pop(0))
    r = run("compare-ruling", tmp_path, "--parts", "X1"); assert r.returncode == 1 and "P0 has 1 fixes" in r.stderr
    assert run("begin-ruling", tmp_path / "nowhere").returncode == 2


# ---- coverage fill (pipeline Step 7): spec stage 4, "A ruling never touches the approval record" -------------------------------------------

def test_a_ruling_never_touches_the_approval_record_and_the_changed_fingerprint_is_what_closes_the_gate(tmp_path):
    import json
    product(tmp_path)
    assert run("approve-text", tmp_path, "--words", "文字没问题，批准").returncode == 0
    recorded = fl.load_state(tmp_path)["text"]["approved"]
    advice = tmp_path / "conversion-advice.json"
    assert fl.may_make(fl.load_state(tmp_path), "M1", common.sha256(advice))          # approved: image making is possible
    run("begin-ruling", tmp_path)
    assert fl.load_state(tmp_path)["text"]["approved"] == recorded                     # beginning a ruling leaves the record as it was
    edit_advice(tmp_path, lambda a: next(m for m in a["main_images"] if m["id"] == "M2")["copy"][0].update(text="第三方检测 报告编号T-002"))
    assert run("compare-ruling", tmp_path, "--parts", "M2").returncode == 0
    assert fl.load_state(tmp_path)["text"]["approved"] == recorded                     # an accepted ruling leaves it too: same words, date and old fingerprint
    assert recorded["sha256"] != common.sha256(advice)
    assert not fl.may_make(fl.load_state(tmp_path), "M1", common.sha256(advice))        # but the changed fingerprint closes the gate
    status = json.loads(run("status", tmp_path).stdout)
    assert status["text_approved"] is False and status["text_approved_on"] is None
    assert run("approve-text", tmp_path, "--words", "改后的文字也批准").returncode == 0
    assert fl.load_state(tmp_path)["text"]["approved"]["sha256"] == common.sha256(advice) and fl.may_make(fl.load_state(tmp_path), "M1", common.sha256(advice))
