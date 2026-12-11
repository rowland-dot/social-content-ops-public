"""Issue 30: where a position offers two or three layouts, the owner's pick is recorded per position in the flow state; `plan` refuses a position with more than one
layout and no pick, and writes only the picked layout (and the lines that fill it) into plan.json. Stand-in data only."""
import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import pytest
import tmall_advice as adv, tmall_common as common, tmall_flow as fl, tmall_plan
from tmall_fixture_advice import good_advice, good_sheet, layout, write_stand_in_kb

@pytest.fixture(autouse=True)
def stand_in_knowledge_base(tmp_path_factory, monkeypatch):
    monkeypatch.setenv("TMALL_BRAND_DIR", str(write_stand_in_kb(tmp_path_factory.mktemp("kb"))))

def two_layouts(a):
    """M3 offers two layouts, each with its own fitted line."""
    m = next(p for p in a["main_images"] if p["id"] == "M3")
    m["layouts"] = [layout("A", ("benefit", 6, ("111", "s2")), trade_off="大字少字", arrangement=("111", "照这家排"), uses=[("222", "一句话讲清卖点")]),
                    layout("B", ("headline", 4, ("222", "s1")), trade_off="更短的标题", arrangement=("222", "照这家排"), uses=[("111", "一句话讲清卖点")])]
    m["copy"].append(dict(m["copy"][0], id="M3.2", text="澳洲产", layout="B", slot="B1", against={"item_id": "222", "text": "澳洲奶源"}, source_quote=[dict(m["copy"][0]["source_quote"][0])]))
    return a

def product(tmp_path, advice):
    common.write_json(tmp_path / "conversion-advice.json", advice)
    common.write_json(tmp_path / "fact-sheet.json", good_sheet())
    return tmp_path

def approve(folder):
    state = fl.load_state(folder)
    fl.approve_text(state, common.sha256(Path(folder) / "conversion-advice.json"), "批准文字", "2026-11-12")
    fl.save_state(folder, state)

def run_plan(folder):
    return subprocess.run([sys.executable, str(SCRIPTS / "tmall_advice.py"), "plan", str(folder)], capture_output=True, text=True)

def run_flow(*args):
    return subprocess.run([sys.executable, str(SCRIPTS / "tmall_flow.py"), *map(str, args)], capture_output=True, text=True)

def test_the_two_layout_advice_file_passes_its_check():
    from tmall_fixture_advice import good_evidence
    assert adv.check(two_layouts(good_advice()), good_sheet(), __import__("tmall_rules").load(), good_evidence()) == []

def test_plan_refuses_a_position_with_two_layouts_and_no_recorded_pick(tmp_path):
    product(tmp_path, two_layouts(good_advice())); approve(tmp_path)
    r = run_plan(tmp_path)
    assert r.returncode == 2 and not (tmp_path / "plan.json").exists()
    assert "M3 offers 2 layouts (A, B) and the owner's pick is not recorded" in r.stderr and "pick-layout" in r.stderr

def test_plan_refuses_a_pick_that_names_no_layout_of_the_position(tmp_path):
    product(tmp_path, two_layouts(good_advice())); approve(tmp_path)
    state = fl.load_state(tmp_path); state["layouts"] = {"M3": "Z"}; fl.save_state(tmp_path, state)
    r = run_plan(tmp_path)
    assert r.returncode == 2 and not (tmp_path / "plan.json").exists() and "M3 offers 2 layouts" in r.stderr

def test_plan_writes_only_the_picked_layout_and_the_lines_that_fill_it(tmp_path):
    product(tmp_path, two_layouts(good_advice())); approve(tmp_path)
    r = run_flow("pick-layout", tmp_path, "M3", "B")
    assert r.returncode == 0, r.stderr
    assert fl.load_state(tmp_path)["layouts"] == {"M3": "B"}
    r = run_plan(tmp_path)
    assert r.returncode == 0, r.stderr
    plan = json.loads((tmp_path / "plan.json").read_text(encoding="utf-8"))
    m3 = next(m for m in plan["main_images"] if m["id"] == "M3")
    assert m3["layout"]["id"] == "B" and [s["id"] for s in m3["layout"]["slots"]] == ["B1"] and "layouts" not in m3
    assert [ln["id"] for ln in m3["copy"]] == ["M3.2"] and m3["card_ids"] == ["K3"]
    m1 = next(m for m in plan["main_images"] if m["id"] == "M1")
    assert m1["layout"]["id"] == "A" and len(m1["copy"]) == 1                                  # a position with one layout needs no pick
    d3 = next(d for d in plan["detail_screens"] if d["id"] == "D3")
    assert d3["layout"]["slots"][0].get("takes") is None                                       # the no_leader screen's one layout takes no leader slot
    assert tmall_plan.validate(plan, good_sheet(), __import__("tmall_rules").load()) == []

def test_a_position_with_one_layout_needs_no_recorded_pick(tmp_path):
    product(tmp_path, good_advice()); approve(tmp_path)
    r = run_plan(tmp_path)
    assert r.returncode == 0 and (tmp_path / "plan.json").is_file() and fl.load_state(tmp_path)["layouts"] == {}

def test_pick_layout_records_one_pick_per_position_and_refuses_an_unknown_position_or_layout(tmp_path):
    product(tmp_path, two_layouts(good_advice()))
    assert run_flow("pick-layout", tmp_path, "M3", "A").returncode == 0
    assert run_flow("pick-layout", tmp_path, "M3", "B").returncode == 0 and fl.load_state(tmp_path)["layouts"] == {"M3": "B"}      # the owner changes his pick
    for part, lay in (("M9", "A"), ("M3", "Z"), ("M1", "B")):
        r = run_flow("pick-layout", tmp_path, part, lay)
        assert r.returncode == 2 and "no layout" in r.stderr, (part, lay, r.stderr)
    assert fl.load_state(tmp_path)["layouts"] == {"M3": "B"}

def test_the_flow_state_starts_with_no_layout_picks_and_an_old_state_without_the_key_is_read_as_none():
    assert fl.new_state()["layouts"] == {}
    state = fl.new_state(); state.pop("layouts")
    fl.pick_layout(state, "M3", "A")
    assert state["layouts"] == {"M3": "A"}
