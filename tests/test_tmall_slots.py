"""Issue 30, stages 4 to 6: a screen with a chosen layout is not tier-dropped, compose places each text in its slot box (scaled to the main size or the 790-wide
slice) and draws the layout's fields, icons and seals in their slot boxes, and a stage 6 check fails a text outside its slot box or with no slot."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

from PIL import Image, ImageDraw
import pytest
import tmall_checks as ck, tmall_compose as comp, tmall_copy as cp

FONT = "Noto Sans CJK SC"
LAYOUT = {"id": "A", "slots": [{"id": "A1", "role": "headline", "box": [0.05, 0.05, 0.9, 0.12], "budget": 8},
                               {"id": "A2", "role": "benefit", "box": [0.05, 0.60, 0.4, 0.08], "budget": 6},
                               {"id": "A3", "role": "badge", "box": [0.70, 0.30, 0.2, 0.15], "budget": 2}]}

def text(tid, words, slot, px=40, **extra):
    return {"id": tid, "text": words, "tier": "headline", "slot": slot, "x": 0, "y": 0, "w": 10, "px": px, "color": "#ffffff", "font": FONT, "weight": 700, "claims": [], **extra}

@pytest.fixture
def parts(tmp_path):
    Image.linear_gradient("L").resize((750, 1000)).convert("RGB").save(tmp_path / "scene.png")
    Image.linear_gradient("L").resize((790, 1200)).convert("RGB").save(tmp_path / "slice.png")
    return tmp_path

# ---- tmall_copy.fit_screen is bypassed for a slotted screen --------------------------------------------------------------------------------------

def blk(i, tier, slot, words): return {"id": i, "tier": tier, "slot": slot, "text": words}

def test_a_slotted_screen_is_never_tier_dropped_or_moved_and_a_line_over_its_budget_is_named_for_rewriting_shorter():
    blocks = [blk("h", "headline", "A1", "每天一勺"), blk("n", "needed", "A2", "x" * 10), blk("e", "extra", "A3", "y" * 10)]
    plain = cp.fit_screen(blocks, capacity=8)
    assert plain["dropped_extras"] and plain["moved"]                                  # the unslotted route still drops extras and moves needed lines
    slotted = cp.fit_screen(blocks, capacity=8, slots={"A1": 8, "A2": 12, "A3": 12})
    assert [b["id"] for b in slotted["kept"]] == ["h", "n", "e"] and slotted["dropped_extras"] == [] and slotted["moved"] == [] and slotted["too_long"] == []
    over = cp.fit_screen(blocks, capacity=8, slots={"A1": 8, "A2": 6, "A3": 12})
    assert [b["id"] for b in over["too_long"]] == ["n"] and over["overflow"] is True and [b["id"] for b in over["kept"]] == ["h", "n", "e"]    # named, never shrunk or dropped

# ---- compose places each text in its slot box ------------------------------------------------------------------------------------------------------

def test_compose_places_each_text_in_its_slot_box_scaled_to_the_main_size(parts, chromium):
    m = comp.compose(parts / "out", "M1", scene=parts / "scene.png", size=(750, 1000), texts=[text("headline", "每天一勺", "A1"), text("benefit", "好冲泡", "A2")], layout=LAYOUT)
    assert m["layout"] == {"id": "A", "slots": {"A1": [38, 50, 675, 120], "A2": [38, 600, 300, 80], "A3": [525, 300, 150, 150]}}
    for t in m["texts"]:
        x0, y0, w, h = m["layout"]["slots"][t["slot"]]
        assert t["x"] == x0 and t["y"] == y0 and t["w"] == w                                           # the slot sets where and how wide
        assert x0 - 1 <= t["box"][0] and y0 - 1 <= t["box"][1] and t["box"][2] <= x0 + w + 1 and t["box"][3] <= y0 + h + 1, t
    assert ck.slot_problems(m) == []

def test_compose_scales_the_same_layout_to_the_790_wide_slice(parts, chromium):
    m = comp.compose(parts / "out", "D1", scene=parts / "slice.png", size=(790, 1200), texts=[text("headline", "每天一勺", "A1")], layout=LAYOUT)
    assert m["layout"]["slots"]["A1"] == [40, 60, 711, 144] and ck.slot_problems(m) == []

def test_a_text_naming_a_slot_the_layout_does_not_have_is_refused_by_compose(parts):
    with pytest.raises(ValueError, match="slot Z9"):
        comp.compose(parts / "bad", "M1", scene=parts / "scene.png", size=(750, 1000), texts=[text("headline", "每天一勺", "Z9")], layout=LAYOUT)

def test_a_field_icon_or_seal_with_a_slot_is_drawn_in_that_slots_box(parts, chromium):
    els = [{"id": "seal1", "kind": "seal", "shape": "circle", "slot": "A3", "color": "#1e3a5f", "line": "#ffffff", "box": [0, 0, 1, 1],
            "label": {"text": "检测", "px": 36, "color": "#ffffff", "font": FONT}}]
    m = comp.compose(parts / "out", "M1", scene=parts / "scene.png", size=(750, 1000), texts=[], elements=els, layout=LAYOUT)
    assert m["elements"][0]["box"] == [525, 300, 675, 450]
    label = next(t for t in m["texts"] if t["id"] == "seal1_label")
    assert label["slot"] == "A3" and ck.slot_problems(m) == []                                         # the seal's words sit in the same slot

# ---- the stage 6 check -----------------------------------------------------------------------------------------------------------------------------

def manifest(texts, slots=None):
    return {"layout": {"id": "A", "slots": slots} if slots is not None else None, "texts": texts}

def test_a_text_with_no_slot_fails_the_check_and_so_does_an_image_made_with_no_layout():
    found = ck.slot_problems(manifest([{"id": "headline", "box": [10, 10, 50, 50]}], {"A1": [0, 0, 100, 100]}))
    assert found == ["headline: text with no slot (every text sits in a slot of the picked layout)"]
    assert ck.slot_problems(manifest([{"id": "headline", "slot": "A1", "box": [10, 10, 50, 50]}], None))      # no layout: no slot to sit in

def test_a_text_outside_its_slot_box_fails_and_one_inside_passes():
    slots = {"A1": [100, 100, 200, 50]}
    inside = {"id": "h", "slot": "A1", "box": [100, 100, 300, 150]}
    assert ck.slot_problems(manifest([inside], slots)) == []
    assert ck.slot_problems(manifest([dict(inside, box=[100, 100, 303, 150])], slots))[0].startswith("h: outside its slot box A1")           # to the right
    assert ck.slot_problems(manifest([dict(inside, box=[100, 100, 300, 190])], slots))                                                         # runs below the slot
    assert ck.slot_problems(manifest([dict(inside, slot="A9")], slots)) == ["h: slot A9 is not a slot of the layout this image was made with"]

def test_the_new_check_is_one_of_the_stage_6_checks_for_every_image():
    assert "text_slots" in ck.CHECKS and "text_slots" in ck.required_checks("M1") and "text_slots" in ck.required_checks("D3")

def test_gather_fails_a_text_layer_with_no_slot_and_passes_one_composed_into_its_slot(parts, chromium):
    sheet = {"claims": [], "forbidden": [], "inventory": []}
    kw = dict(rules=__import__("tmall_rules").load(), sheet=sheet, selling_points={}, plan_problems=[], allowed_prices=set(), bundle_rows=[], competitor_strings=[],
              style_lock={"palette": ["#ffffff"], "font": FONT, "layout": "grid"})
    free = {k: v for k, v in text("headline", "每天一勺", None).items() if k != "slot"} | {"x": 40, "y": 40, "w": 600}
    m = comp.compose(parts / "free", "M1", scene=parts / "scene.png", size=(750, 1000), texts=[free], layout=LAYOUT)
    r = ck.gather(parts / "free", manifest=m, **kw)["results"]["text_slots"]
    assert r["verdict"] == "fail" and "headline: text with no slot" in r["note"]
    m = comp.compose(parts / "slotted", "M1", scene=parts / "scene.png", size=(750, 1000), texts=[text("headline", "每天一勺", "A1")], layout=LAYOUT)
    assert ck.gather(parts / "slotted", manifest=m, **kw)["results"]["text_slots"]["verdict"] == "pass"
