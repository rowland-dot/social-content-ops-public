"""Issue 29: stage 5 builds main image 1 as a designed layout. Colour fields, icons, seals and the brand mark are each a named layer (ASCII ids, so the
layered PSD still works); colours come from the style lock's palette; a seal over the pack fails; the pack is scaled and moved only. Stand-in data only."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import json
from PIL import Image, ImageDraw, PsdImagePlugin
import pytest
import tmall_checks as ck, tmall_compose as comp, tmall_fonts, tmall_layers as ly, tmall_psd

LOCK = {"palette": ["#FFFFFF", "#1E3A5F"], "font": "Noto Sans CJK SC", "layout": "grid"}
PACK = {"height": 400, "cx": 620, "bottom": 720}                    # the pack stands on the right: x from 520 to 720, y from 320 to 720

@pytest.fixture
def parts(tmp_path):
    Image.linear_gradient("L").resize((800, 800)).convert("RGB").save(tmp_path / "scene.png")
    pack = Image.new("RGBA", (200, 400), (0, 0, 0, 0))
    ImageDraw.Draw(pack).rounded_rectangle((10, 10, 190, 390), 20, fill=(30, 80, 160, 255)); pack.save(tmp_path / "pack.png")
    return tmp_path

HEADLINE = {"id": "headline", "text": "每日一勺", "tier": "headline", "x": 40, "y": 190, "w": 700, "px": 64, "color": "#ffffff", "font": "Noto Sans CJK SC", "weight": 700}
LABEL = {"text": "检测", "px": 36, "color": "#ffffff", "font": "Noto Sans CJK SC", "claims": ["C1"]}

def elements():
    return [{"id": "band", "kind": "field", "box": [0, 0, 800, 170], "color": "#1E3A5F"},
            {"id": "tick1", "kind": "icon", "shape": "tick", "box": [40, 330, 56, 56], "color": "#1E3A5F", "line": "#FFFFFF"},
            {"id": "seal1", "kind": "seal", "shape": "circle", "box": [60, 520, 170, 170], "color": "#1E3A5F", "line": "#FFFFFF", "label": LABEL},
            {"id": "brand", "kind": "mark", "shape": "plate", "box": [560, 24, 200, 100], "color": "#FFFFFF",
             "label": {"text": "Acme", "px": 40, "color": "#1E3A5F", "font": "Noto Sans CJK SC"}}]

def make(parts, els=None, name="m1", out="out"):
    return comp.compose(parts / out, name, scene=parts / "scene.png", size=(800, 800), texts=[HEADLINE], elements=elements() if els is None else els,
                        pack={"file": parts / "pack.png", **PACK})

# ---- the layers ---------------------------------------------------------------------------------------------------------------------------

def test_compose_writes_colour_field_icon_seal_and_mark_layers_into_the_manifest_in_stacking_order(parts, chromium):
    m = make(parts)
    assert m["layer_names"] == ["scene", "field_band", "pack_shadow", "pack", "icon_tick1", "seal_seal1", "mark_brand",
                                "text_headline", "text_seal1_label", "text_brand_label"]
    assert [(e["id"], e["kind"], e["box"]) for e in m["elements"]] == [("band", "field", [0, 0, 800, 170]), ("tick1", "icon", [40, 330, 96, 386]),
                                                                       ("seal1", "seal", [60, 520, 230, 690]), ("brand", "mark", [560, 24, 760, 124])]
    for e in m["elements"]:
        assert (parts / "out" / e["layer"]).is_file(), e
        assert Image.open(parts / "out" / e["layer"]).size == (e["box"][2] - e["box"][0], e["box"][3] - e["box"][1])
    assert [t["id"] for t in m["texts"]] == ["headline", "seal1_label", "brand_label"] and all(t.get("box") for t in m["texts"])   # a seal's words are typeset text, in the manifest like any text
    assert (parts / "out" / "m1.png").is_file() and json.loads((parts / "out" / "m1.manifest.json").read_text(encoding="utf-8"))["elements"]

def test_the_layered_psd_carries_each_new_layer_by_name_under_or_over_the_pack_as_stacked(parts, chromium):
    m = make(parts)
    psd = tmall_psd.psd_from_manifest(parts / "out", m)
    assert [n for n, *_ in PsdImagePlugin.PsdImageFile(psd).layers] == m["layer_names"]

def test_the_pack_is_still_only_scaled_and_moved_with_the_new_layers_in_place(parts, chromium):
    m = make(parts)
    assert ly.pack_problem(parts / "out", m) == "" and m["pack"]["rotation"] == 0
    assert m["pack"]["box"] == [520, 320, 720, 720]

def test_a_field_sits_behind_the_pack_and_an_icon_seal_or_mark_sits_over_it(parts, chromium):
    import numpy as np
    els = [{"id": "panel", "kind": "field", "box": [500, 300, 240, 440], "color": "#FFFFFF"}]
    m = make(parts, els)
    final = np.asarray(Image.open(parts / "out" / "m1.png").convert("RGB"))
    assert tuple(final[500, 620]) == (30, 80, 160)                     # the pack's own pixels show through the field laid under it
    assert tuple(final[310, 505]) == (255, 255, 255)                   # the field shows where the pack is not

def test_a_mark_that_is_a_file_is_scaled_and_moved_only_and_its_source_is_recorded(parts, chromium):
    mark = Image.new("RGBA", (300, 150), (0, 0, 0, 0)); ImageDraw.Draw(mark).rectangle((10, 10, 290, 140), fill=(200, 30, 30, 255)); mark.save(parts / "mark.png")
    m = make(parts, [{"id": "brand", "kind": "mark", "box": [560, 24, 200, 100], "file": parts / "mark.png"}])
    e = m["elements"][0]
    assert e["source_sha256"] and Image.open(parts / "out" / e["layer"]).size == (200, 100)
    assert (parts / "out" / e["layer"]).is_file()

# ---- what compose refuses ---------------------------------------------------------------------------------------------------------------

def test_an_element_id_must_be_ascii_unique_and_of_a_known_kind_and_shape(parts):
    base = {"kind": "seal", "box": [60, 520, 170, 170], "color": "#1E3A5F"}
    for bad, match in (({**base, "id": "印章"}, "ASCII"), ({**base, "id": "a", "kind": "banner"}, "kind"), ({**base, "id": "a", "shape": "star"}, "shape"),
                       ({**base, "id": "a", "kind": "icon", "shape": "tick"}, "line")):          # a tick needs the colour it is drawn in
        with pytest.raises(ValueError, match=match):
            comp.compose(parts / "bad", "m", scene=parts / "scene.png", size=(800, 800), texts=[], elements=[bad])
    with pytest.raises(ValueError, match="twice"):
        comp.compose(parts / "bad", "m", scene=parts / "scene.png", size=(800, 800), texts=[], elements=[{**base, "id": "a"}, {**base, "id": "a"}])

def test_an_icon_file_needs_an_open_licence_recorded_like_a_font(parts):
    Image.new("RGBA", (20, 20), (1, 2, 3, 255)).save(parts / "tick.png")
    with pytest.raises(comp.IconNotLicensed, match="tick.png"):
        comp.compose(parts / "bad", "m", scene=parts / "scene.png", size=(800, 800), texts=[],
                     elements=[{"id": "t", "kind": "icon", "box": [10, 10, 40, 40], "file": parts / "tick.png"}])

def test_a_seal_label_in_an_unlicensed_font_is_refused_like_any_text(parts):
    els = [{"id": "s", "kind": "seal", "box": [60, 520, 170, 170], "color": "#1E3A5F", "label": {**LABEL, "font": "Comic Sans"}}]
    with pytest.raises(tmall_fonts.FontNotLicensed, match="Comic Sans"):
        comp.compose(parts / "bad", "m", scene=parts / "scene.png", size=(800, 800), texts=[], elements=els)

# ---- the stage 6 checks cover the new layers --------------------------------------------------------------------------------------------

def manifest_elements():
    return [{"id": "band", "kind": "field", "box": [0, 0, 800, 170], "color": "#1E3A5F"},
            {"id": "seal1", "kind": "seal", "box": [60, 520, 230, 690], "color": "#1E3A5F", "line": "#FFFFFF"}]

def test_a_seal_overlapping_the_pack_fails_the_overlap_check_and_a_field_behind_the_pack_does_not():
    pack_box = [520, 320, 720, 720]
    assert ly.elements_problems(manifest_elements(), pack_box, (800, 800)) == []
    over = manifest_elements() + [{"id": "s2", "kind": "seal", "box": [650, 500, 780, 630], "color": "#1E3A5F"}]
    assert ly.elements_problems(over, pack_box, (800, 800)) == ["seal 's2' overlaps the pack"]
    assert ly.elements_problems([{"id": "p", "kind": "field", "box": [500, 300, 740, 740], "color": "#FFFFFF"}], pack_box, (800, 800)) == []
    for kind in ("icon", "mark"):
        assert ly.elements_problems([{"id": "x", "kind": kind, "box": [600, 400, 640, 440]}], pack_box, (800, 800)) == [f"{kind} 'x' overlaps the pack"]

def test_a_layer_that_runs_off_the_frame_fails_the_overlap_check():
    assert ly.elements_problems([{"id": "s", "kind": "seal", "box": [700, 700, 900, 900]}], [0, 0, 10, 10], (800, 800)) == ["seal 's' runs off the frame"]

def test_a_non_palette_colour_on_a_new_layer_fails_the_style_lock_and_a_file_layer_is_not_judged_by_colour():
    assert ck.element_style_problems(manifest_elements(), LOCK) == []
    bad = manifest_elements() + [{"id": "s3", "kind": "seal", "box": [0, 0, 10, 10], "color": "#C9A227", "line": "#FFFFFF"}]
    assert ck.element_style_problems(bad, LOCK) == ["s3: colour #C9A227 is not in the style lock's palette"]
    ringed = [{"id": "s4", "kind": "seal", "box": [0, 0, 10, 10], "color": "#1E3A5F", "line": "#123456"}]
    assert ck.element_style_problems(ringed, LOCK) == ["s4: colour #123456 is not in the style lock's palette"]
    assert ck.element_style_problems([{"id": "m", "kind": "mark", "box": [0, 0, 10, 10], "source": "brand.png"}], LOCK) == []

def test_the_60_percent_product_height_floor_is_unchanged_by_the_designed_layout():
    import tmall_rules
    assert tmall_rules.value(tmall_rules.load(), "diagnosis.product_height_min") == 0.6        # issue 29 leaves the 60% figure until the leaders' first images are measured
    tall, short = {"size": [800, 800], "pack": {"box": [0, 0, 100, 480], "rotation": 0}}, {"size": [800, 800], "pack": {"box": [0, 0, 100, 400], "rotation": 0}}
    assert ly.frame_problem(tall, 0.6) == "" and ly.frame_problem(short, 0.6) == "pack is 50% of the frame height, below 60%"
