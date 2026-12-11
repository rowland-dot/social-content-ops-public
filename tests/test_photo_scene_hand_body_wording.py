"""Issues 146 and 147: the full-size check of what Codex draws, and a prompt that never tells Codex how to draw a person.

Issue 146 added the five full-size checks (perspective, finger count, finger length, limb length, body proportion).
Issue 148 reversed 146's prompt side: a prompt describes the scene only, and `prompt_check.py` refuses measurements,
ratios and build words for a hand or body instead of asking for real sizes. A picture that fails goes back as a redraw
with the fault in plain words.

Seam: the `prompt_check.py` command line of skills/builtin/xhs-reference-visual/scripts (run on prompt files like the
ones the skill saves).
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "builtin" / "xhs-reference-visual"
SCRIPT = SKILL / "scripts" / "prompt_check.py"
PART_2 = "\n## Part 2 — added by Easel (not the users' words).\n"


def check(tmp_path: Path, easel_part: str, users_part: str = "- a teammate: \"fine\"") -> subprocess.CompletedProcess:
    prompt = tmp_path / "card_4-v1.md"
    prompt.write_text(f"# card_4 v1\n\n## Part 1 — the users' own words\n{users_part}\n{PART_2}{easel_part}\n", encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPT), str(prompt)], capture_output=True, text=True, timeout=60)


SCENE = ("A woman sits on a pale wooden bench by the window in a small bathroom, a white towel around her. Her hand holds "
         "the white 100 ml bath-oil bottle with the blue round label. Camera at eye level on a phone, soft window light "
         "from the left, portrait 3:4, 1086x1448.")


def test_a_scene_only_prompt_passes(tmp_path):
    proc = check(tmp_path, SCENE)
    assert proc.returncode == 0, proc.stdout + proc.stderr


@pytest.mark.parametrize("wording", [
    "The palm is about 10 cm from the wrist crease to the base of the middle finger and about 8 cm wide.",
    "The arm is about 90 px wide at the deltoid.",
    "The middle finger is about as long as the palm.",
    "HAND PROPORTIONS: follow these numbers.",
    "The index finger is 90% of the middle finger.",
    "The thumb tip reaches the first joint of the index finger.",
    "Long thin fingers with slightly tapered tips.",
    "Her SLENDER FEMININE hand.",
    "NOT a man's hand.",
    "A narrow palm and small fine knuckles.",
    "Short clean nails.",
    "Delicate fingers.",
    "A thick wrist.",
    "A pale arm.",
    "A slim woman sits on the bench.",
    "Short fingers, a narrow palm.",
    "The fingers are long.",
    "Elongated fingers.",
    "Four fingers lying side by side, FANNED OUT clearly.",
    "Fingers splayed wide.",
    "The forearm is twice the length of the hand.",
    "修长的手指。",
    "细长的手。",
    "手掌约 8 厘米宽。",
    "手指和手掌的比例要对。",
])
def test_measurements_ratios_and_build_words_for_a_hand_or_body_are_refused(tmp_path, wording):
    proc = check(tmp_path, f"{SCENE} {wording}")
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "FAIL:" in proc.stdout and "card_4-v1.md" in proc.stdout  # the hit is named with its file
    assert "issue 148" in proc.stdout


@pytest.mark.parametrize("wording", [
    "A long pale wooden bench runs along the wall.",
    "A thin even layer of oil on the shoulder catches the light.",
    "Long exposure light from the window.",
    "The bottle is about 215 px tall, its top at y 405.",
    "Aspect ratio 3:4.",
    "Her hand rests on the towel.",
    "A woman's hand holds the bottle, her other arm resting on her leg.",
    "Her bare left shoulder is lit from the window.",
    "She is sitting sideways, short hair, a long sleeve over her wrist.",
])
def test_ordinary_scene_wording_is_not_refused(tmp_path, wording):
    proc = check(tmp_path, f"{SCENE} {wording}")
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_the_users_own_words_are_not_checked_only_what_the_skill_adds(tmp_path):
    proc = check(tmp_path, SCENE, users_part='- a teammate: "the fingers are long, about 8 cm"')
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_a_prompt_file_with_no_part_2_heading_is_checked_whole(tmp_path):
    prompt = tmp_path / "plain.md"
    prompt.write_text("long thin fingers", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(SCRIPT), str(prompt)], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 1, proc.stdout + proc.stderr


def test_a_missing_file_exits_2(tmp_path):
    proc = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path / "nowhere.md")], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 2, proc.stdout + proc.stderr
