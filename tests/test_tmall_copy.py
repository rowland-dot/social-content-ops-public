import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

from decimal import Decimal as D
import tmall_copy as cp

def blk(i, tier, text, **kw): return {"id": i, "tier": tier, "text": text, **kw}

def test_extras_go_first_then_needed_facts_move_to_the_next_screen():
    blocks = [blk("h", "headline", "每天一勺"), blk("n1", "needed", "x" * 10), blk("n2", "needed", "y" * 10),
              blk("e1", "extra", "z" * 10), blk("e2", "extra", "w" * 10)]
    out = cp.fit_screen(blocks, capacity=32)
    assert [b["id"] for b in out["kept"]] == ["h", "n1", "n2"]
    assert [b["id"] for b in out["dropped_extras"]] == ["e1", "e2"] and out["moved"] == []
    out = cp.fit_screen(blocks, capacity=18)
    assert [b["id"] for b in out["kept"]] == ["h", "n1"] and [b["id"] for b in out["moved"]] == ["n2"]

def test_the_headline_is_never_moved_or_cut():
    out = cp.fit_screen([blk("h", "headline", "x" * 40)], capacity=10)
    assert [b["id"] for b in out["kept"]] == ["h"] and out["overflow"] is True

def test_a_closing_screen_cannot_be_left_half_empty():
    assert cp.closing_problem([blk("h", "headline", "x" * 5)], capacity=40, min_fill=0.6) != ""
    assert cp.closing_problem([blk("h", "headline", "x" * 30)], capacity=40, min_fill=0.6) == ""

SHEET = {"claims": [{"id": "C1", "text": "每天一勺"}], "forbidden": [{"text": "治疗", "source": "s"}]}

def kinds(notes): return {n["kind"] for n in notes}

def test_an_unknown_claim_is_a_problem_and_a_forbidden_phrase_and_a_wrong_price_are_notes():
    ok = [blk("a", "headline", "每天一勺，约¥3.98", claims=["C1"])]
    assert cp.trace(ok, SHEET, {D("3.98")}, bundle_rows=[]) == ([], [])
    bad = [blk("a", "headline", "能治疗", claims=["C9"]), blk("b", "needed", "只要¥4.00", claims=[])]
    problems, notes = cp.trace(bad, SHEET, {D("3.98")}, bundle_rows=[])
    assert any("C9" in x for x in problems) and not any("治疗" in x or "4.00" in x for x in problems)         # a claim the sheet lacks is still named: an evidence pointer
    assert any(n["kind"] == "forbidden" and "治疗" in n["rule"] and n["where"] == "a" for n in notes)
    assert any(n["kind"] == "price" and "4.00" in n["rule"] and "3.98" in n["safer"] for n in notes)          # the safer wording is the settled price

def test_a_block_with_no_claim_and_no_price_gets_a_note_that_it_has_no_claim_behind_it():
    problems, notes = cp.trace([blk("a", "needed", "天然萃取", claims=[])], SHEET, set(), bundle_rows=[])
    assert problems == [] and "no_claim" in kinds(notes)

def test_a_bundle_offer_needs_a_price_list_row_and_a_wrong_price_shows_its_basis():          # checklist P3.4 and P3.5, now notes
    offer = [blk("a", "headline", "买2送1套装", claims=["C1"])]
    problems, notes = cp.trace(offer, SHEET, set(), bundle_rows=[])
    assert problems == [] and "bundle" in kinds(notes)
    assert cp.trace(offer, SHEET, set(), bundle_rows=[{"sku": "B1"}]) == ([], [])
    basis = {D("3.98"): "¥199.00 ÷ (500 g ÷ 10 g per day)"}
    problems, notes = cp.trace([blk("a", "headline", "每天约3.99元", claims=["C1"])], SHEET, basis, bundle_rows=[])
    assert problems == [] and any("3.99" in n["rule"] and "¥199.00 ÷ (500 g ÷ 10 g per day)" in n["safer"] for n in notes), notes
