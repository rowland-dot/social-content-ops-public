"""Issue 29: stage 6 lays each main image 1 version beside the leaders' first images at search-result size and a person looks at the sheet. The check is in
`LOOKED`, required on image 1 only; a report without its evidence file is incomplete; a cover visibly thinner than the leaders fails and is remade.
Stand-in data only."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import pytest
from PIL import Image
import tmall_checks as ck, tmall_common as common, tmall_page as pg

SIDE = "leaders_side_by_side_looked"

def res(name, verdict="pass", method="measured", evidence=None): return {"check": name, "verdict": verdict, "method": method, "evidence": evidence}

def full(image_id="M1", **over):
    """Every result the image needs: the measured ones, and a looked result with its evidence for each looked check that image requires."""
    r = {n: res(n) for n in ck.required_checks(image_id)}
    for n in ck.required_looked(image_id): r[n] = res(n, method="looked", evidence="crop.png")
    r.update(over); return r

# ---- the check is a looked check, required on image 1 only --------------------------------------------------------------------------------

def test_the_side_by_side_check_is_listed_with_the_other_looked_checks_and_required_on_image_one_only():
    assert SIDE in ck.LOOKED and SIDE in ck.CHECKS
    assert SIDE in ck.required_checks("M1") and SIDE in ck.required_checks("m1")
    for other in ("M2", "M3", "M4", "M5", "D1", "D12", "M10"):
        assert SIDE not in ck.required_checks(other) and SIDE not in ck.required_looked(other), other
    assert [c for c in ck.LOOKED if c != SIDE] == ["diagnosis_background_looked", "diagnosis_props_looked", "scene_surface_looked"]

def test_an_m1_report_without_the_side_by_side_evidence_file_is_incomplete(tmp_path):
    (tmp_path / "crop.png").write_bytes(b"x")
    report = ck.build_report("M1", full(), folder=tmp_path)
    assert report["complete"] and report["passed"] and report["missing"] == []
    r = full(); r[SIDE] = res(SIDE, method="looked", evidence="leaders-side-by-side.png")           # named, but the file is not there
    assert SIDE in ck.build_report("M1", r, folder=tmp_path)["missing"]
    r.pop(SIDE)                                                                                      # never looked at
    report = ck.build_report("M1", r, folder=tmp_path)
    assert SIDE in report["missing"] and report["complete"] is False and report["passed"] is False
    (tmp_path / "leaders-side-by-side.png").write_bytes(b"x")
    r[SIDE] = res(SIDE, method="looked", evidence="leaders-side-by-side.png")
    assert ck.build_report("M1", r, folder=tmp_path)["missing"] == []

def test_m2_to_m5_reports_are_unaffected(tmp_path):
    (tmp_path / "crop.png").write_bytes(b"x")
    for image in ("M2", "M3", "M4", "M5"):
        r = full(image)
        assert SIDE not in r
        report = ck.build_report(image, r, folder=tmp_path)
        assert report["complete"] and report["passed"] and report["missing"] == [], image

def test_a_side_by_side_fail_triggers_a_remake_through_the_usual_rounds(tmp_path):
    (tmp_path / "crop.png").write_bytes(b"x"); (tmp_path / "sheet.png").write_bytes(b"x")
    made, fixed = [], []
    def make(n): made.append(n); return n
    def evaluate(n):
        verdict = "fail" if n < 2 else "pass"                                                         # round 1: the cover is visibly thinner than the leaders'
        return ck.build_report("M1", full(**{SIDE: res(SIDE, verdict, "looked", "sheet.png")}), folder=tmp_path)
    out = ck.run_rounds(make, fix=fixed.append, max_rounds=3, evaluate=evaluate)
    assert out["status"] == "passed" and out["rounds"] == 2 and made == [1, 2] and fixed == [[SIDE]]

def test_a_side_by_side_fail_is_a_failure_not_a_wait(tmp_path):
    (tmp_path / "crop.png").write_bytes(b"x"); (tmp_path / "sheet.png").write_bytes(b"x")
    report = ck.build_report("M1", full(**{SIDE: res(SIDE, "fail", "looked", "sheet.png")}), folder=tmp_path)
    assert report["failed"] == [SIDE] and report["passed"] is False and report["complete"] is True

def test_the_approval_and_headline_pages_require_the_side_by_side_result_on_image_one_only(tmp_path):
    Image.new("RGB", (800, 800), "white").save(tmp_path / "m1.png"); Image.new("RGB", (800, 800), "white").save(tmp_path / "m2.png")
    def report(image, image_id):
        results = {c: res(c, evidence="crop.png" if c in ck.LOOKED else None) for c in ck.required_checks(image_id)}
        return {"image": image_id, "complete": True, "passed": True, "image_sha256": common.sha256(tmp_path / image), "results": results, "missing": [], "failed": []}
    items = [{"id": "M1", "kind": "main", "image": "m1.png", "copy": "a", "sources": []}, {"id": "M2", "kind": "main", "image": "m2.png", "copy": "b", "sources": []}]
    assert "主图 2 张" in pg.build_approval(tmp_path, items, {"M1": report("m1.png", "M1"), "M2": report("m2.png", "M2")})
    thin = report("m1.png", "M1"); thin["results"].pop(SIDE)
    with pytest.raises(pg.NotCheckedError, match="M1"):
        pg.build_approval(tmp_path, items[:1], {"M1": thin})

# ---- the sheet ----------------------------------------------------------------------------------------------------------------------------

def capture(path, size, colour):
    Image.new("RGB", size, colour).save(path); return path

def test_the_sheet_lays_the_cover_first_then_each_leader_image_at_the_thumbnail_size(tmp_path):
    cover = capture(tmp_path / "cover.png", (750, 1000), "white")
    leaders = [capture(tmp_path / "a.jpg", (800, 800), "red"), capture(tmp_path / "b.jpg", (750, 1000), "blue"), capture(tmp_path / "c.jpg", (1440, 1440), "green")]
    sheet = ck.side_by_side_sheet(cover, leaders, tmp_path / "leaders-side-by-side.png", thumb_px=256)
    assert Path(sheet["path"]).is_file() and [t["name"] for t in sheet["tiles"]] == ["cover", "leader 1", "leader 2", "leader 3"]
    for t in sheet["tiles"]:
        x0, y0, x1, y1 = t["box"]
        assert max(x1 - x0, y1 - y0) == 256                                                             # the longest side of each picture is the thumbnail size
    assert [tuple(t["box"][:2]) for t in sheet["tiles"]] == sorted(tuple(t["box"][:2]) for t in sheet["tiles"])      # left to right
    im = Image.open(sheet["path"])
    assert im.size == tuple(sheet["size"]) and im.size[1] >= 256
    cx, cy = (lambda b: ((b[0] + b[2]) // 2, (b[1] + b[3]) // 2))(sheet["tiles"][1]["box"])
    r, g, b = im.convert("RGB").getpixel((cx, cy))
    assert r >= 250 and g <= 5 and b <= 5                                                               # leader 1's own pixels (red) are in its tile

def test_a_sheet_wraps_after_four_pictures_and_needs_at_least_one_leader_image(tmp_path):
    cover = capture(tmp_path / "cover.png", (750, 1000), "white")
    many = [capture(tmp_path / f"l{i}.png", (800, 800), "red") for i in range(6)]
    sheet = ck.side_by_side_sheet(cover, many, tmp_path / "s.png", thumb_px=128)
    assert len({t["box"][1] for t in sheet["tiles"]}) == 2 and len(sheet["tiles"]) == 7
    with pytest.raises(ValueError, match="no leader"):
        ck.side_by_side_sheet(cover, [], tmp_path / "s2.png", thumb_px=128)

def test_the_leader_images_are_the_capture_files_the_evidence_pointers_name(tmp_path):
    kb, product = tmp_path / "kb", tmp_path / "product"
    (kb / "05-research").mkdir(parents=True); product.mkdir()
    capture(kb / "05-research" / "111_main_00.jpg", (800, 800), "red"); capture(product / "222_main_00.jpg", (800, 800), "blue")
    leaders = [{"item_id": "111", "ref": "KB-IMG-A1"}, {"item_id": "222", "ref": "222_main_00.jpg"}, {"item_id": "333", "ref": "KB-IMG-GONE"}, {"item_id": "444"}]
    found, missing = ck.leader_images(leaders, [kb, product], {"KB-IMG-A1": "05-research/111_main_00.jpg"})
    assert [p.name for p in found] == ["111_main_00.jpg", "222_main_00.jpg"] and missing == ["333", "444"]
