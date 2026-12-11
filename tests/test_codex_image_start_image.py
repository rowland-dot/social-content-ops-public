"""An earlier picture as the starting picture of a later card on the Codex subscription route (issue 301).

The owner's ruling of 2026-12-09: an object that shows in several pictures is carried over through the base image.
Seams (the issue's "Agreed seams"): the command line `ai_image.py img2img` with its own `--start-image` option, and
behind it the prompt and the `codex` arguments. Only the outside world is faked: a `codex` program on PATH that records
its arguments and the prompt on standard input (the `listening` fixture of test_codex_image_roles.py). Expected values
are literals. The realistic route's own cases are in test_codex_image_realistic_route.py.
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "codex_image_roles_helpers_for_start", Path(__file__).with_name("test_codex_image_roles.py"))
_roles = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_roles)
AI_IMAGE, run = _roles.AI_IMAGE, _roles.run
world = _roles.world  # fixtures, used by name
listening = _roles.listening

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="fake codex is a POSIX script")

NEW_ANGLE = "the same kitchen from the sink side, a blender jug stands on the bench"
PRODUCT_LINE = "Image 1 is the product: keep its shape, colours and printed label exactly."
START_LINE = ("Image 2 is the starting picture: keep its place (corner, benchtop, background) and the objects in it "
              "exactly as drawn, and draw the camera position and subject that the prompt gives.")
BASE_LINE = ("Image 2 is the base image: keep this image's drawing as it is (hand, background, props, "
             "composition, colour) and change only what the prompt names.")
STYLE_LOOK = ("take only its look (light, scene, composition, lettering style), none of its products, "
              "people, hands or words.")


@pytest.fixture
def pictures(listening):
    for name in ("product.png", "earlier.png", "approved.png", "model.png"):
        (listening.tmp / name).write_bytes((listening.tmp / "pack.png").read_bytes())
    return listening


def _img2img(w, *extra: str):
    return run(w, AI_IMAGE, "img2img", "--prompt", NEW_ANGLE, "--size", "3:4",
               "--output", str(w.root / "outputs/post/out.png"),
               "--image", str(w.tmp / "product.png"), *extra)


def _image_arguments(argv: list[str]) -> list[str]:
    return [argv[i + 1] for i, token in enumerate(argv) if token == "-i"]


def test_a_starting_picture_follows_the_product_and_is_told_to_keep_place_and_objects_not_composition(pictures):
    proc = _img2img(pictures, "--start-image", str(pictures.tmp / "earlier.png"))
    assert proc.returncode == 0, proc.stderr
    (call,) = pictures.calls()
    assert _image_arguments(call["argv"]) == [str(pictures.tmp / "product.png"), str(pictures.tmp / "earlier.png")]
    prompt = call["prompt"]
    assert PRODUCT_LINE in prompt and START_LINE in prompt
    assert "composition" not in START_LINE and "everything else" not in prompt
    assert BASE_LINE not in prompt and "keep this image's drawing as it is" not in prompt
    assert "style reference" not in prompt


def test_the_approved_card_base_image_is_still_told_to_keep_its_whole_drawing(pictures):
    proc = _img2img(pictures, "--base-image", str(pictures.tmp / "approved.png"))
    assert proc.returncode == 0, proc.stderr
    (call,) = pictures.calls()
    assert BASE_LINE in call["prompt"] and "starting picture" not in call["prompt"]


def test_a_starting_picture_sits_before_the_style_reference_and_the_identity_picture(pictures):
    (pictures.tmp / "style-main.png").write_bytes((pictures.tmp / "pack.png").read_bytes())
    proc = _img2img(pictures, "--image", str(pictures.tmp / "style-main.png"),
                    "--start-image", str(pictures.tmp / "earlier.png"),
                    "--identity-image", str(pictures.tmp / "model.png"))
    assert proc.returncode == 0, proc.stderr
    (call,) = pictures.calls()
    assert _image_arguments(call["argv"]) == [str(pictures.tmp / n) for n in
                                              ("product.png", "earlier.png", "style-main.png", "model.png")]
    prompt = call["prompt"]
    assert START_LINE in prompt
    assert f"Image 3 is a style reference: {STYLE_LOOK}" in prompt
    assert "Image 4 is the identity reference" in prompt


def test_a_starting_picture_and_an_approved_card_together_are_refused_before_codex(pictures):
    proc = _img2img(pictures, "--start-image", str(pictures.tmp / "earlier.png"),
                    "--base-image", str(pictures.tmp / "approved.png"))
    assert proc.returncode == 1 and "只能给一张" in proc.stderr and "one starting or base image" in proc.stderr
    assert pictures.calls() == []


def test_a_second_starting_picture_is_refused_before_codex(pictures):
    proc = _img2img(pictures, "--start-image", str(pictures.tmp / "earlier.png"),
                    "--start-image", str(pictures.tmp / "approved.png"))
    assert proc.returncode == 1 and "at most 1 starting image" in proc.stderr
    assert pictures.calls() == []


def test_a_starting_picture_with_no_product_image_is_refused_before_codex(pictures):
    proc = run(pictures, AI_IMAGE, "img2img", "--prompt", NEW_ANGLE, "--size", "3:4",
               "--output", str(pictures.root / "outputs/post/out.png"),
               "--start-image", str(pictures.tmp / "earlier.png"), "--identity-image", str(pictures.tmp / "model.png"))
    assert proc.returncode == 1 and "product image" in proc.stderr
    assert pictures.calls() == []


def test_the_image_help_text_describes_the_starting_picture():
    done = subprocess.run([sys.executable, str(AI_IMAGE), "img2img", "--help"], capture_output=True,
                          text=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    flat = " ".join(done.stdout.split())
    assert "--start-image" in flat and "起点图" in flat and "不要求批准" in flat
