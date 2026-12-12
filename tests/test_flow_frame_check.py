"""The frame check on a Flow draft (plan .scratch/flow-video-skill, issue 12).

Seam: the command line of skills/shared/scripts/flow_frame_check.py (run in process so the fake Flow helper can be put in
place and every program it starts can be recorded). The clip is made here with ffmpeg, the tool the composer already uses;
the product photo and the approved still are solid-colour pictures, so the contact sheet's content can be told apart.
The Flow helper's job interface (flow_video.submit and flow_video.balance) and the video script's generators are replaced
by recorders: a draft marked failed must never reach them. The check compares the pack's look only; it never reads, quotes
or reports wording printed on a pack (project rule of 2026-10-23), so nothing here has any pack wording to read.
Expected counts are literals worked out from the clip's length. The product is made up.
"""
from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SHARED = ROOT / "skills/shared/scripts"
SCRIPT = SHARED / "flow_frame_check.py"
PRODUCT_COLOUR = (211, 29, 157)  # the real product photo: one colour no frame of the test clip has
STILL_COLOUR = (17, 201, 133)  # the approved still: another


@pytest.fixture
def check(monkeypatch, tmp_path):
    """flow_frame_check.main() in process, with the programs it starts recorded and the Flow route replaced by recorders."""
    monkeypatch.syspath_prepend(str(SHARED))
    import ai_video
    import flow_frame_check
    import flow_video

    seen = type("Seen", (), {})()
    seen.module, seen.programs, seen.flow_calls = flow_frame_check, [], []
    seen.folder = tmp_path / "outputs" / "brand" / "month" / "video"
    seen.folder.mkdir(parents=True)
    seen.photo, seen.still = tmp_path / "product.png", tmp_path / "still.png"
    Image.new("RGB", (120, 160), PRODUCT_COLOUR).save(seen.photo)
    Image.new("RGB", (90, 160), STILL_COLOUR).save(seen.still)

    real_run = subprocess.run

    def recording_run(command, *a, **kw):
        seen.programs.append(Path(command[0]).stem)
        return real_run(command, *a, **kw)

    monkeypatch.setattr(subprocess, "run", recording_run)
    for owner, name in ((flow_video, "submit"), (flow_video, "balance"), (ai_video, "generate_flow")):
        monkeypatch.setattr(owner, name, lambda *a, _name=name, **kw: seen.flow_calls.append(_name))
    for name in list(ai_video.GENERATORS):
        monkeypatch.setitem(ai_video.GENERATORS, name, lambda *a, _name=name: seen.flow_calls.append(_name))

    def clip(seconds: int, name: str = "shot-01.mp4") -> Path:
        """A real clip of a known length: `seconds` s at 24 frames a second, made with ffmpeg."""
        out = seen.folder / name
        real_run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=duration={seconds}:size=160x288:rate=24",
                  "-pix_fmt", "yuv420p", str(out)], check=True)
        return out

    def run(path: Path, *extra: str):
        monkeypatch.setattr(sys, "argv", ["flow_frame_check.py", str(path), "--product-photo", str(seen.photo),
                                          "--still", str(seen.still), *extra])
        try:
            return seen.module.main()
        except SystemExit as stopped:
            return stopped.code

    seen.clip, seen.run = clip, run
    return seen


def test_a_clip_of_3_seconds_gets_8_frames_a_second_and_one_contact_sheet_with_the_photo_and_the_still_beside_them(
        check, capsys):
    path = check.clip(3)
    assert check.run(path) == 0
    frames = sorted(p.name for p in (check.folder / "frames" / "shot-01").iterdir())
    assert frames == [f"frame-{n:04d}.png" for n in range(1, 25)]  # 3 s x 8 frames a second = 24 frames
    sheets = sorted(p.name for p in check.folder.glob("*.png"))
    assert sheets == ["shot-01-contact-sheet.png"]
    sheet = Image.open(check.folder / sheets[0]).convert("RGB")
    colours = {colour for _, colour in sheet.getcolors(maxcolors=sheet.width * sheet.height)}
    assert PRODUCT_COLOUR in colours and STILL_COLOUR in colours
    assert str(check.folder / "shot-01-contact-sheet.png") in capsys.readouterr().out


def test_a_draft_marked_failed_is_reported_with_its_frames_and_the_reason_and_no_credit_is_spent_or_generation_started(
        check, capsys):
    path = check.clip(2)
    reason = "the cap drifts to the left from the second 1"
    assert check.run(path, "--failed", "--reason", reason) == 0
    report = (check.folder / "shot-01-failed.md").read_text(encoding="utf-8")
    assert reason in report
    assert all(f"frames/shot-01/frame-{n:04d}.png" in report for n in range(1, 17))  # 2 s x 8 frames a second = 16 frames
    assert "shot-01-contact-sheet.png" in report
    assert "shot-01.mp4" in report and "re-render" in report  # the owner is told the three choices
    assert report.strip() in capsys.readouterr().out  # the owner is shown it
    assert check.flow_calls == []  # no helper call, no balance read, no generator started
    assert set(check.programs) == {"ffmpeg"}
    assert [p.name for p in check.folder.glob("*.mp4")] == ["shot-01.mp4"]  # nothing re-rendered, nothing deleted


def test_a_draft_marked_failed_without_a_reason_is_refused(check, capsys):
    assert check.run(check.clip(1), "--failed") == 2
    assert "--reason" in capsys.readouterr().err
    assert not (check.folder / "shot-01-failed.md").exists()


def imported_modules() -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(SCRIPT.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            found.add((node.module or "").split(".")[0])
    return found


def test_nothing_in_the_check_reads_a_picture_for_wording_it_starts_only_ffmpeg_and_imports_no_text_reader(check):
    assert check.run(check.clip(1)) == 0
    assert set(check.programs) == {"ffmpeg"}  # no text-recognition program is ever started
    source = SCRIPT.read_text(encoding="utf-8").lower()
    for reader in ("ocr", "tesseract", "easyocr", "paddle", "pytesseract"):
        assert reader not in source.replace("flow_frame_check", "")
    assert not imported_modules() & {"cv2", "pytesseract", "easyocr", "paddleocr", "rapidocr_onnxruntime"}


def test_frame_extraction_needs_no_new_dependency_only_the_standard_library_and_pillow_which_easel_already_requires():
    assert imported_modules() <= set(sys.stdlib_module_names) | {"PIL"}
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert '"Pillow>=10' in pyproject


def test_a_clip_that_is_not_there_is_refused_and_nothing_is_written(check, capsys):
    assert check.run(check.folder / "shot-09.mp4") == 2
    assert capsys.readouterr().err.strip()
    assert not (check.folder / "frames").exists() and check.programs == []
