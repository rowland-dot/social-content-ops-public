"""The realistic route of a photo-scene drawing (issue 280): the product photo and a short request, nothing else.

Seam: the command line `ai_image.py img2img --route realistic`; only the `codex` program is faked.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "codex_image_post_helpers", Path(__file__).with_name("test_codex_image_post_references.py"))
_posts = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_posts)
AI_IMAGE, PNG_BYTES, run = _posts.AI_IMAGE, _posts.PNG_BYTES, _posts.run
world, listening, post = _posts.world, _posts.listening, _posts.post  # fixtures, used by name

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="fake codex is a POSIX script")

ROOT = Path(__file__).resolve().parents[1]
SCENE = ("A woman's hand holds a glass jar of soy drink next to this pack on a desk by an office window. "
         "The drink is the colour of milky tea. Leave plain space at the top.")
PERSON = ("A Chinese woman drinks soy drink from a glass jar at her office desk, this pack beside her laptop. "
          "The drink is the colour of milky tea. Leave plain space at the top.")
TAIL = "A real phone photo, natural daylight. No text."


def draw(w, *extra: str, prompt: str = SCENE, image: str = "assets/pack.png"):
    return run(w, AI_IMAGE, "img2img", "--route", "realistic", "--prompt", prompt, "--size", "3:4",
               "--output", str(w.post / "images/tries/cover-C-try1.png"), "--image", str(w.post / image), *extra)


def attached(w) -> list[str]:
    argv = w.calls()[0]["argv"]
    return [Path(argv[i + 1]).name for i, token in enumerate(argv) if token == "-i"]


def test_a_realistic_drawing_carries_the_product_photo_only_and_the_fixed_sentence(post):
    proc = draw(post)
    assert proc.returncode == 0, proc.stderr
    assert attached(post) == ["pack.png"]
    assert f"{SCENE} {TAIL}" in post.calls()[0]["prompt"]
    assert "reference" not in post.calls()[0]["prompt"]


@pytest.mark.parametrize("flag", ["--hand-image", "--state-image", "--image"])
def test_any_other_picture_is_refused_before_codex(post, flag):
    proc = draw(post, flag, str(post.post / "assets/pack.png"))
    assert proc.returncode == 1 and "product photo only" in proc.stderr
    assert post.calls() == []


def test_a_post_image_is_refused(post):
    proc = draw(post, "--post-image", _posts._ref(post, _posts.RESEARCH_1, "take its light"))
    assert proc.returncode == 1 and "product photo only" in proc.stderr
    assert post.calls() == []


@pytest.mark.parametrize("image", [f"research-sets/{_posts.RESEARCH_1}", f"assets/{_posts.TEAM_1}"])
def test_a_collected_picture_does_not_stand_in_for_the_product_photo(post, image):
    proc = draw(post, image=image)
    assert proc.returncode == 1 and "product photo only" in proc.stderr
    assert post.calls() == []


def test_a_request_over_600_characters_is_refused_and_one_of_600_is_drawn(post):
    proc = draw(post, prompt="a" * 601)
    assert proc.returncode == 1 and "600" in proc.stderr and post.calls() == []
    assert draw(post, prompt="a" * 600).returncode == 0


def test_an_edit_of_an_approved_card_adds_that_card_and_not_the_fixed_sentence(post):
    (post.post / "images/cover-C.png").write_bytes(PNG_BYTES)
    proc = draw(post, "--base-image", str(post.post / "images/cover-C.png"), prompt="Change only the mat to grey.")
    assert proc.returncode == 0, proc.stderr
    assert attached(post) == ["pack.png", "cover-C.png"]
    assert TAIL not in post.calls()[0]["prompt"]


NO_PRODUCT = "No product or packaging in the picture."


def test_a_card_with_no_product_is_drawn_from_words_alone_and_told_to_draw_no_pack(post):
    proc = run(post, AI_IMAGE, "text2img", "--route", "realistic", "--prompt", "Rain on an office window.", "--size", "3:4",
               "--output", str(post.post / "images/tries/card-3-try1.png"))
    assert proc.returncode == 0, proc.stderr
    assert attached(post) == []
    assert f"Rain on an office window. {NO_PRODUCT} {TAIL}" in post.calls()[0]["prompt"]


def test_a_card_with_no_product_may_carry_the_sets_own_cover_as_the_same_person(post):
    assert draw(post).returncode == 0
    assert NO_PRODUCT not in post.calls()[0]["prompt"]
    cover = post.post / "images/tries/cover-C-try1.png"
    proc = run(post, AI_IMAGE, "img2img", "--route", "realistic", "--prompt", "A Chinese woman ties her shoes by the door.",
               "--size", "3:4", "--output", str(post.post / "images/tries/card-3-try1.png"), "--identity-image", str(cover))
    assert proc.returncode == 0, proc.stderr
    call = post.calls()[1]
    assert [Path(call["argv"][i + 1]).name for i, t in enumerate(call["argv"]) if t == "-i"] == [cover.name]
    assert f"{NO_PRODUCT} {TAIL}" in call["prompt"] and "Image 1 is the identity reference" in call["prompt"]


def test_a_card_with_no_product_has_the_same_limit(post):
    proc = run(post, AI_IMAGE, "text2img", "--route", "realistic", "--prompt", "a" * 601, "--size", "3:4",
               "--output", str(post.post / "images/tries/card-3-try1.png"))
    assert proc.returncode == 1 and "600" in proc.stderr and post.calls() == []


def test_a_later_card_takes_this_posts_own_realistic_cover_as_the_same_person(post):
    assert draw(post).returncode == 0
    cover = post.post / "images/cover-C.png"  # the picked cover is a renamed copy of the try
    cover.write_bytes((post.post / "images/tries/cover-C-try1.png").read_bytes())
    proc = draw(post, "--identity-image", str(cover))
    assert proc.returncode == 0, proc.stderr
    call = post.calls()[1]
    assert [Path(call["argv"][i + 1]).name for i, t in enumerate(call["argv"]) if t == "-i"] == ["pack.png", "cover-C.png"]
    assert "Image 2 is the identity reference" in call["prompt"] and TAIL in call["prompt"]


def test_a_later_card_starts_from_this_posts_own_realistic_picture_with_the_same_person_and_the_fixed_sentence(post):
    # issue 301: the product photo, the earlier picture that carries the room, and the identity picture all reach Codex
    assert draw(post).returncode == 0
    room, person = post.post / "images/cover-C.png", post.post / "images/card-2.png"
    for copy in (room, person):  # picked cards are renamed copies of what this route drew
        copy.write_bytes((post.post / "images/tries/cover-C-try1.png").read_bytes())
    proc = draw(post, "--start-image", str(room), "--identity-image", str(person),
                prompt="The same bathroom from the doorway, a Chinese woman dries her hands.")
    assert proc.returncode == 0, proc.stderr
    call = post.calls()[1]
    assert [Path(call["argv"][i + 1]).name for i, t in enumerate(call["argv"]) if t == "-i"] == [
        "pack.png", "cover-C.png", "card-2.png"]
    assert "Image 2 is the starting picture" in call["prompt"] and "Image 3 is the identity reference" in call["prompt"]
    assert "keep this image's drawing as it is" not in call["prompt"]
    assert call["prompt"].count(TAIL) == 1 and TAIL in call["prompt"]


@pytest.mark.parametrize("case", ["not drawn by this route", "outside the post", "changed after drawing", "with a base image"])
def test_a_starting_picture_the_realistic_route_did_not_draw_for_this_post_is_refused_before_codex(post, case):
    drawn = post.post / "images/tries/cover-C-try1.png"
    if case != "not drawn by this route":  # the fake Codex returns the pack's own bytes, so draw nothing first here
        assert draw(post).returncode == 0
    image, extra = drawn, ()
    if case == "not drawn by this route":
        image = post.post / "assets/pack.png"
    elif case == "outside the post":
        image = post.root / "elsewhere.png"
        image.write_bytes(drawn.read_bytes())
    elif case == "changed after drawing":
        image = post.post / "images/card-1.png"
        image.write_bytes(drawn.read_bytes() + b"words")
    else:
        extra = ("--base-image", str(drawn))
    before = len(post.calls())
    proc = draw(post, "--start-image", str(image), *extra)
    assert proc.returncode == 1 and "starting image only if it drew that picture for this post" in proc.stderr
    assert len(post.calls()) == before


@pytest.mark.parametrize("case", ["not drawn by this route", "outside the post", "changed after drawing", "with a base image"])
def test_any_other_identity_image_is_refused(post, case):
    drawn = post.post / "images/tries/cover-C-try1.png"
    if case != "not drawn by this route":
        assert draw(post).returncode == 0
    image, extra = drawn, ()
    if case == "not drawn by this route":
        image = post.post / "assets/pack.png"
    elif case == "outside the post":
        image = post.root / "elsewhere.png"
        image.write_bytes(drawn.read_bytes())
    elif case == "changed after drawing":
        image = post.post / "images/card-1.png"
        image.write_bytes(drawn.read_bytes() + b"words")
    else:
        extra = ("--base-image", str(drawn))
    before = len(post.calls())
    proc = draw(post, "--identity-image", str(image), *extra)
    assert proc.returncode == 1 and "only if it drew that picture for this post" in proc.stderr
    assert len(post.calls()) == before


def test_a_post_with_no_research_is_still_refused(post):
    for f in (post.post / "research-sets").iterdir():
        f.unlink()
    proc = draw(post)
    assert proc.returncode == 1 and "research-sets" in proc.stderr and post.calls() == []


def test_the_sample_request_passes_the_body_wording_check():
    spec = importlib.util.spec_from_file_location(
        "prompt_check", ROOT / "skills/builtin/xhs-reference-visual/scripts/prompt_check.py")
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    for text in (SCENE, PERSON, SCENE.replace("A woman's", "A Chinese woman's"), "A Chinese man reads on a sofa beside this pack.",
                 "A Chinese mother and her baby sit on a play mat beside this tube."):
        assert check.hits(f"{text} {TAIL}") == [], text
