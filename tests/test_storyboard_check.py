"""storyboard_check.py: the storyboard check that runs before the owner's approval question (issue 10).

Seam: the command line of skills/shared/scripts/storyboard_check.py on a storyboard JSON file, written here in the
key names storyboard_page.py writes (issue 09). Exit 0 = passes (a warning goes to stderr), exit 2 = refused, with a
message that names the shot. The check reads only the prompt text Easel wrote; it never reads or compares wording
printed on a product pack (project rule of 2026-10-23), so no test here has any pack wording to compare.

Expected values are literals written below. The product is made up.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "shared" / "scripts" / "storyboard_check.py"

PRODUCT = "white tub with a green cap"
MOVES = ["slow push-in", "partial orbit", "turntable", "lateral track", "macro glide", "crane up"]
NO_TEXT = "No on-screen text or subtitles."


def prompt(move: str = "slow push-in", *, start: str = NO_TEXT, end: str = NO_TEXT, product: str = PRODUCT,
           unbroken: str = "Single unbroken shot.",
           orientation: str = "The tub's orientation stays fixed and unchanged, the cap at the top in every frame.",
           action: str = "the tub rests on a pale oak table",
           frame: str = "from the start frame") -> str:
    """One motion prompt in the skill's fixed shape: no-text clause, camera move, the exact product from the start
    frame, action, setting, light, sound cue, single unbroken shot, orientation, no-text clause."""
    return (f"{start} {move.capitalize()} on the exact {product} {frame}; {action}, soft window light from the left, "
            f"a faint room tone. {unbroken} {orientation} {end}").strip()


def shot(number: str = "01", *, seconds: int = 6, move: str = "slow push-in", motion: str | None = None,
         still: str | None = "shot01.png", **extra) -> dict:
    return {"option": None, "number": number, "time": f"0.00–{seconds}.00s", "seconds": seconds, "voice_over": "你好。",
            "scene": "产品放在桌上", "source": "Flow", "still": still, "note": "", "shot_size": "近景",
            "camera_move": move, "motion_prompt": prompt(move) if motion is None else motion, "sound_cue": "room tone",
            "still_prompt": "a white tub on a table", "on_screen_text": "", "model": "omni-1.2-flash",
            "credits": {"draft": seconds, "final": 0}, **extra}


def check(tmp: Path, shots: list[dict], product: str = PRODUCT):
    board = tmp / "storyboard.json"
    board.write_text(json.dumps({"do_not_edit": "test", "shots": shots}, ensure_ascii=False), encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPT), str(board), "--product-description", product], cwd=tmp,
                          capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})


def three_good_shots() -> list[dict]:
    return [shot("01", still="a.png"), shot("02", still="b.png", move="partial orbit"),
            shot("03", still="c.png", move="crane up")]


def test_a_storyboard_whose_every_shot_has_the_full_shape_and_one_listed_move_passes(tmp_path):
    result = check(tmp_path, three_good_shots())
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize("move", MOVES)
def test_each_of_the_six_listed_camera_moves_passes(move, tmp_path):
    result = check(tmp_path, [shot("01", move=move)])
    assert result.returncode == 0, (move, result.stdout, result.stderr)


def refused(result, *must_name):
    assert result.returncode == 2, (result.returncode, result.stdout, result.stderr)
    for name in must_name:
        assert name in result.stderr, (name, result.stderr)
    assert "Traceback" not in result.stderr


def test_a_shot_without_single_unbroken_shot_is_refused_naming_the_shot(tmp_path):
    bad = shot("02", still="b.png", motion=prompt(unbroken=""))
    refused(check(tmp_path, [shot("01", still="a.png"), bad]), "镜 02", "single unbroken shot")


def test_a_shot_without_the_orientation_clause_is_refused_naming_the_shot(tmp_path):
    bad = shot("03", motion=prompt(orientation=""))
    refused(check(tmp_path, [shot("01", still="a.png"), shot("02", still="b.png"), bad]), "镜 03", "orientation")


def test_a_shot_that_does_not_say_the_exact_product_from_the_start_frame_is_refused(tmp_path):
    bad = shot("01", motion=prompt(frame="in the scene"))
    refused(check(tmp_path, [bad]), "镜 01", "the exact", "from the start frame")


def test_a_shot_with_no_no_text_clause_at_the_start_is_refused_naming_the_shot(tmp_path):
    bad = shot("02", still="b.png", motion=prompt(start=""))
    refused(check(tmp_path, [shot("01", still="a.png"), bad]), "镜 02", "start")


def test_a_shot_with_no_no_text_clause_at_the_end_is_refused_naming_the_shot(tmp_path):
    bad = shot("02", still="b.png", motion=prompt(end=""))
    refused(check(tmp_path, [shot("01", still="a.png"), bad]), "镜 02", "end")


def test_a_shot_that_asks_for_two_camera_moves_is_refused_naming_the_shot(tmp_path):
    two = prompt("slow push-in", action="the tub rests on a pale oak table while the camera makes a partial orbit")
    refused(check(tmp_path, [shot("04", motion=two)]), "镜 04", "one camera move")


@pytest.mark.parametrize("unlisted", ["dolly zoom", "handheld pan", "whip tilt", "crane down"])
def test_a_camera_move_that_is_not_on_the_list_is_refused_naming_the_shot(unlisted, tmp_path):
    refused(check(tmp_path, [shot("05", move=unlisted)]), "镜 05", "slow push-in", "crane up")


def test_a_shot_whose_prompt_makes_a_different_move_from_its_camera_move_cell_is_refused(tmp_path):
    bad = shot("06", move="turntable", motion=prompt("lateral track"))
    refused(check(tmp_path, [bad]), "镜 06", "turntable", "lateral track")


def test_a_shot_whose_prompt_has_no_camera_move_is_refused(tmp_path):
    bad = shot("07", motion=prompt("it is calm"))
    refused(check(tmp_path, [bad]), "镜 07", "camera move")


FORBIDDEN = [  # (the action written into the prompt, what the refusal calls it)
    ("the tub flips over on the table", "flip"),
    ("the tub turns upside down", "flip"),
    ("the tub tumbles end over end", "end-over-end"),
    ("a hand lifts the tub", "hands"),
    ("fingers twist the cap open", "hands"),
    ("a woman holding the tub smiles", "hands"),
    ("milk pours through the clear window of the tub", "pour"),
    ("a chef tosses the tub into the air", "thrown"),
    ("she catches the tub", "thrown"),
]


@pytest.mark.parametrize("action,kind", FORBIDDEN)
def test_a_known_failure_motion_is_refused_naming_the_shot_and_the_motion(action, kind, tmp_path):
    bad = shot("08", motion=prompt(action=action))
    refused(check(tmp_path, [shot("01", still="a.png"), bad]), "镜 08", kind)


def test_a_shot_that_leaves_out_the_fixed_product_description_is_refused_naming_the_shot(tmp_path):
    other = shot("02", still="b.png", motion=prompt(product="white jar"))
    refused(check(tmp_path, [shot("01", still="a.png"), other]), "镜 02", PRODUCT)


def test_a_shot_that_changes_one_word_of_the_fixed_product_description_is_refused(tmp_path):
    changed = shot("03", still="c.png", motion=prompt(product="white tub with a green lid"))
    refused(check(tmp_path, [shot("01", still="a.png"), shot("02", still="b.png"), changed]), "镜 03", PRODUCT)


def test_a_shot_with_no_approved_still_is_refused_naming_the_shot(tmp_path):
    refused(check(tmp_path, [shot("01", still="a.png"), shot("02", still=None)]), "镜 02", "still")


def test_two_shots_built_from_the_same_still_are_refused_naming_both(tmp_path):
    refused(check(tmp_path, [shot("01", still="a.png"), shot("02", still="b.png"), shot("03", still="a.png")]),
            "镜 03", "镜 01", "a.png")


PERSON_PHOTO = [
    "a young woman drawn from the uploaded photo walks past the tub",
    "the model from the reference photo walks past the tub",
    "a man who looks like the real photo of our host walks past the tub",
    "a selfie of the presenter is the face of the person who walks past the tub",
]


@pytest.mark.parametrize("action", PERSON_PHOTO)
def test_a_person_tied_to_an_uploaded_photo_is_refused_naming_the_shot(action, tmp_path):
    refused(check(tmp_path, [shot("09", motion=prompt(action=action))]), "镜 09", "photo")


def test_a_person_described_in_words_passes(tmp_path):
    described = prompt(action="a young woman with short dark hair in a linen shirt walks past the tub")
    result = check(tmp_path, [shot("01", motion=described)])
    assert result.returncode == 0, (result.stdout, result.stderr)


TEXT_IN_PROMPT = [
    ('the label reads "FRESH" in green', "text"),
    ("the tub with a caption at the bottom", "text"),
    ("subtitles appear under the tub", "text"),
    ("the lid says new in white letters", "text"),
]


@pytest.mark.parametrize("action,kind", TEXT_IN_PROMPT)
def test_caption_or_label_text_placed_in_the_flow_prompt_is_refused_naming_the_shot(action, kind, tmp_path):
    refused(check(tmp_path, [shot("10", motion=prompt(action=action))]), "镜 10", kind)


def test_the_shots_own_on_screen_text_copied_into_its_prompt_is_refused(tmp_path):
    copied = shot("11", motion=prompt(action="the tub rests on a pale oak table beside a note, 新品上市"),
                  on_screen_text="新品上市")
    refused(check(tmp_path, [copied]), "镜 11", "新品上市")


@pytest.mark.parametrize("seconds", [9, 10])
def test_a_shot_between_8_and_10_seconds_passes_with_a_warning_naming_the_shot(seconds, tmp_path):
    result = check(tmp_path, [shot("01", still="a.png"), shot("02", still="b.png", seconds=seconds)])
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert "WARNING" in result.stderr and "镜 02" in result.stderr and str(seconds) in result.stderr
    assert "镜 01" not in result.stderr


def test_a_shot_of_8_seconds_or_less_passes_with_no_warning(tmp_path):
    result = check(tmp_path, [shot("01", still="a.png", seconds=5), shot("02", still="b.png", seconds=8)])
    assert result.returncode == 0 and "WARNING" not in result.stderr


def test_a_shot_over_10_seconds_is_refused_naming_the_shot(tmp_path):
    refused(check(tmp_path, [shot("01", still="a.png"), shot("02", still="b.png", seconds=11)]), "镜 02", "10")


# --- Seam 4: the check reads only the prompt text Easel wrote (project rule of 2026-10-23) ----------------------

def test_the_check_opens_no_picture_and_compares_no_printed_wording(tmp_path):
    """The stills named in the storyboard do not exist anywhere, and the folder holds nothing but the JSON: the check
    still passes, so it reads the JSON and nothing else. Pack wording is not an input the command line has."""
    result = check(tmp_path, [shot("01", still="never-made-a.png"), shot("02", still="never-made-b.png")])
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["storyboard.json"]
    help_text = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True,
                               encoding="utf-8").stdout.lower()
    assert "--product-description" in help_text and "label" not in help_text and "pack" not in help_text


def test_the_script_imports_nothing_that_could_read_a_picture():
    source = SCRIPT.read_text(encoding="utf-8")
    imports = {line.split()[1].split(".")[0] for line in source.splitlines() if line.startswith(("import ", "from "))}
    assert imports <= {"__future__", "argparse", "json", "re", "sys", "pathlib"}, imports


def test_a_file_that_is_not_a_storyboard_is_refused_without_a_traceback(tmp_path):
    missing = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path / "none.json"), "--product-description", PRODUCT],
                             capture_output=True, text=True, encoding="utf-8")
    refused(missing, "none.json")
    cut = shot("04")
    del cut["motion_prompt"]
    refused(check(tmp_path, [cut]), "镜 04", "motion_prompt")
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    broken = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path / "bad.json"), "--product-description", PRODUCT],
                            capture_output=True, text=True, encoding="utf-8")
    refused(broken, "bad.json")
