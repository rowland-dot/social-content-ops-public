"""Hand-reference images on the Codex subscription route (issue 201).

In a hand-care image that shows hands, the hands follow the team's hand reference photos. The photos go in as
images (never as words: issue 148 keeps the prompt at "一只女人的手"), so the image call needs a role that takes only
how the hands and nails look. Seam: `ai_image.py img2img --hand-image` (fake `codex` on PATH, as in
test_codex_image_state_image.py). Expected values are literals. No real image is drawn, and no real hand photo is used.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "codex_image_identity_helpers", Path(__file__).with_name("test_codex_image_identity.py"))
_ident = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ident)
AI_IMAGE, run = _ident.AI_IMAGE, _ident.run
world, listening = _ident.world, _ident.listening  # fixtures, by name

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="fake codex is a POSIX script")

HAND_ROLE = ("is a hand reference: it shows how the hands and nails should look (skin tone and smoothness, how "
             "slim the hands and fingers are, nail shape, colour and decoration). Take only that look; do not "
             "take its pose, grip, scene, light, props, background or person.")
STATE_ROLE_START = "is a state reference"


@pytest.fixture
def pictures(listening):
    for name in ("hand-1.png", "hand-2.png", "hand-3.png", "state-1.png", "model.png", "base.png"):
        (listening.tmp / name).write_bytes((listening.tmp / "pack.png").read_bytes())
    return listening


def _draw(w, *, images=("pack.png",), hands=(), states=(), identity=(), base=(), env_extra=None):
    args = ["img2img", "--prompt", "一只女人的手拿着一支护手霜", "--size", "3:4",
            "--output", str(w.root / "outputs/post/out.png")]
    for flag, names in (("--image", images), ("--state-image", states), ("--hand-image", hands),
                        ("--identity-image", identity), ("--base-image", base)):
        for n in names:
            args += [flag, str(w.tmp / n)]
    return run(w, AI_IMAGE, *args, env_extra=env_extra)


def _imgs(argv):
    return [argv[i + 1] for i, t in enumerate(argv) if t == "-i"]


def test_hand_image_follows_the_product_and_is_labelled_a_hand_reference_taking_only_the_hands_look(pictures):
    proc = _draw(pictures, hands=["hand-1.png"])
    assert proc.returncode == 0, proc.stderr
    (call,) = pictures.calls()
    assert _imgs(call["argv"]) == [str(pictures.tmp / "pack.png"), str(pictures.tmp / "hand-1.png")]
    assert "Image 1 is the product: keep its shape, colours and printed label exactly." in call["prompt"]
    assert f"Image 2 {HAND_ROLE}" in call["prompt"]
    assert "style reference" not in call["prompt"]


def test_two_hand_images_are_the_most_allowed_and_both_are_labelled(pictures):
    proc = _draw(pictures, hands=["hand-1.png", "hand-2.png"])
    assert proc.returncode == 0, proc.stderr
    (call,) = pictures.calls()
    assert _imgs(call["argv"]) == [str(pictures.tmp / n) for n in ("pack.png", "hand-1.png", "hand-2.png")]
    assert f"Image 2 {HAND_ROLE}" in call["prompt"]
    assert f"Image 3 {HAND_ROLE}" in call["prompt"]


def test_numbering_follows_attachment_order_product_style_state_hand_identity(pictures):
    proc = _draw(pictures, images=["pack.png", "style-main.png"], states=["state-1.png"],
                 hands=["hand-1.png"], identity=["model.png"])
    assert proc.returncode == 0, proc.stderr
    (call,) = pictures.calls()
    assert _imgs(call["argv"]) == [str(pictures.tmp / n) for n in
                                   ("pack.png", "style-main.png", "state-1.png", "hand-1.png", "model.png")]
    prompt = call["prompt"]
    assert "Image 2 is a style reference" in prompt
    assert f"Image 3 {STATE_ROLE_START}" in prompt
    assert f"Image 4 {HAND_ROLE}" in prompt
    assert "Image 5 is the identity reference" in prompt


def test_base_image_stays_second_and_the_hand_image_comes_after_the_styles(pictures):
    proc = _draw(pictures, images=["pack.png", "style-main.png"], hands=["hand-1.png"], base=["base.png"])
    assert proc.returncode == 0, proc.stderr
    (call,) = pictures.calls()
    assert _imgs(call["argv"]) == [str(pictures.tmp / n) for n in
                                   ("pack.png", "base.png", "style-main.png", "hand-1.png")]
    assert "Image 2 is the base image" in call["prompt"]
    assert "Image 3 is a style reference" in call["prompt"]
    assert f"Image 4 {HAND_ROLE}" in call["prompt"]


def test_a_third_hand_image_is_refused_before_codex_starts_naming_the_limit(pictures):
    proc = _draw(pictures, hands=["hand-1.png", "hand-2.png", "hand-3.png"])
    assert proc.returncode == 1
    assert "at most 2" in proc.stderr
    assert pictures.calls() == []


def test_hand_image_without_a_product_image_is_refused_before_codex_starts(pictures):
    proc = _draw(pictures, images=(), hands=["hand-1.png"], identity=["model.png"])
    assert proc.returncode == 1
    assert "--hand-image" in proc.stderr
    assert pictures.calls() == []


def test_hand_image_needs_the_codex_route(pictures):
    proc = _draw(pictures, hands=["hand-1.png"], env_extra={"IMG_PROVIDER": ""})
    assert proc.returncode == 1
    assert "IMG_PROVIDER=codex" in proc.stderr
    assert pictures.calls() == []


def test_calls_without_a_hand_image_are_unchanged(pictures):
    proc = _draw(pictures, images=["pack.png", "style-main.png"], states=["state-1.png"])
    assert proc.returncode == 0, proc.stderr
    (call,) = pictures.calls()
    assert "hand reference" not in call["prompt"]
    assert "Image 3 is a state reference" in call["prompt"]
