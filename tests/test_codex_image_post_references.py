"""Each card's plan picks which of a photo-scene post's collected images go into its drawing (issue 302; issue 225 had required every one).

Seams (the issue's "Agreed seams"): the command line `ai_image.py img2img` (and text2img) and, behind
it, the shared Codex helper that builds the prompt and the `codex` arguments. The only thing faked is
the outside world: a `codex` program on PATH that records its arguments and the prompt on standard
input. Expected values are literals.

A post folder is a folder with a `photo-scene/` folder in it. Its collected images are the research
sets in `photo-scene/research-sets/` and the team's images saved as `photo-scene/assets/ref-*`.
Leaving one out is not refused; a passed image with no guidance line, and a post folder with no research
image (issue 236), still are.
"""
from __future__ import annotations

import importlib.util
import stat
import subprocess
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "codex_image_roles_helpers", Path(__file__).with_name("test_codex_image_roles.py"))
_roles = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_roles)
AI_IMAGE, PNG_BYTES, run = _roles.AI_IMAGE, _roles.PNG_BYTES, _roles.run
listening = _roles.listening  # fixtures, used by name
world = _roles.world

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="fake codex is a POSIX script")

TEAM_1 = "ref-sender-0910-a.jpg"
TEAM_2 = "ref-sender-1530-b.jpg"
RESEARCH_1 = "2026-12-02-topic-1-set.jpg"
RESEARCH_2 = "2026-12-02-topic-2-set.jpg"
RESEARCH_3 = "2026-12-02-topic-3-set.jpg"


@pytest.fixture
def post(listening):
    """A post folder holding a product photo, two team images and three research sets."""
    folder = listening.root / "outputs/Brand/month/post-01/photo-scene"
    (folder / "assets").mkdir(parents=True)
    (folder / "research-sets").mkdir()
    (folder / "images/tries").mkdir(parents=True)
    for name in (TEAM_1, TEAM_2):
        (folder / "assets" / name).write_bytes(PNG_BYTES)
    for name in (RESEARCH_1, RESEARCH_2, RESEARCH_3):
        (folder / "research-sets" / name).write_bytes(PNG_BYTES)
    (folder / "assets/pack.png").write_bytes(PNG_BYTES)  # not collected: the product photo
    (folder / "assets" / (TEAM_1 + ".team-words.txt")).write_text(
        "this is the layout we want", encoding="utf-8")
    listening.post = folder
    return listening


def _ref(w, name: str, line: str, where: str = "research-sets") -> str:
    return f"{w.post / where / name}::{line}"


def _draw(w, *post_refs: str, lead: str | None = None, extra: tuple[str, ...] = ()):
    args = ["img2img", "--prompt", "a card", "--size", "3:4",
            "--output", str(w.post / "images/tries/card-1-try1.png"),
            "--image", str(w.post / "assets/pack.png"), *extra]
    for ref in post_refs:
        args += ["--post-image", ref]
    if lead:
        args += ["--lead-research", str(w.post / "research-sets" / lead)]
    return run(w, AI_IMAGE, *args)


def _everything(w, lead: str = RESEARCH_2):
    return [_ref(w, TEAM_1, "take its layout, not its words", "assets"),
            _ref(w, TEAM_2, "take its light, not its people", "assets"),
            _ref(w, RESEARCH_1, "take its colours, not its product"),
            _ref(w, RESEARCH_2, "take its crop, not its words"),
            _ref(w, RESEARCH_3, "take its spacing, not its people")]


def _image_arguments(argv: list[str]) -> list[str]:
    return [argv[i + 1] for i, token in enumerate(argv) if token == "-i"]


def test_a_drawing_with_no_post_images_is_not_refused_and_sends_only_the_product(post):
    proc = run(post, AI_IMAGE, "img2img", "--prompt", "a card", "--size", "3:4",
               "--output", str(post.post / "images/tries/card-1-try1.png"),
               "--image", str(post.post / "assets/pack.png"))
    assert proc.returncode == 0, proc.stderr
    (call,) = post.calls()
    assert [Path(p).name for p in _image_arguments(call["argv"])] == ["pack.png"]


def test_leaving_a_team_image_out_is_not_refused_and_it_does_not_reach_codex(post):
    refs = [r for r in _everything(post) if TEAM_2 not in r]
    proc = _draw(post, *refs, lead=RESEARCH_2)
    assert proc.returncode == 0, proc.stderr
    (call,) = post.calls()
    sent = [Path(p).name for p in _image_arguments(call["argv"])]
    assert sent == ["pack.png", TEAM_1, RESEARCH_2, RESEARCH_1, RESEARCH_3]


def test_leaving_a_research_image_out_is_not_refused_and_it_does_not_reach_codex(post):
    refs = [r for r in _everything(post) if RESEARCH_3 not in r]
    proc = _draw(post, *refs, lead=RESEARCH_2)
    assert proc.returncode == 0, proc.stderr
    (call,) = post.calls()
    sent = [Path(p).name for p in _image_arguments(call["argv"])]
    assert sent == ["pack.png", TEAM_1, TEAM_2, RESEARCH_2, RESEARCH_1]


def test_text2img_into_a_post_folder_is_not_refused_for_leaving_collected_images_out(post):
    proc = run(post, AI_IMAGE, "text2img", "--prompt", "a card", "--size", "3:4",
               "--output", str(post.post / "images/tries/card-1-try1.png"))
    assert proc.returncode == 0, proc.stderr
    assert len(post.calls()) == 1


def test_all_images_reach_codex_product_first_then_team_then_the_main_research_then_the_rest(post):
    refs = list(reversed(_everything(post)))  # given in the wrong order on purpose
    proc = _draw(post, *refs, lead=RESEARCH_2)
    assert proc.returncode == 0, proc.stderr
    (call,) = post.calls()
    sent = [Path(p).name for p in _image_arguments(call["argv"])]
    assert sent == ["pack.png", TEAM_1, TEAM_2, RESEARCH_2, RESEARCH_1, RESEARCH_3]
    prompt = call["prompt"]
    order = [prompt.index(f"Image {n} is") for n in range(1, 7)]
    assert order == sorted(order)
    assert "Image 1 is the product" in prompt
    assert "Image 2 is team reference 1 of 2" in prompt
    assert "Image 3 is team reference 2 of 2" in prompt
    assert "Image 4 is the main research reference" in prompt
    assert "Image 5 is a supporting research reference" in prompt
    assert "Image 6 is a supporting research reference" in prompt


def test_a_drawing_passing_one_team_and_one_research_picture_sends_exactly_the_product_and_those_two(post):
    refs = [_ref(post, TEAM_1, "take its layout, not its words", "assets"),
            _ref(post, RESEARCH_2, "take its crop, not its words")]
    proc = _draw(post, *refs, lead=RESEARCH_2)
    assert proc.returncode == 0, proc.stderr
    (call,) = post.calls()
    sent = [Path(p).name for p in _image_arguments(call["argv"])]
    assert sent == ["pack.png", TEAM_1, RESEARCH_2]
    prompt = call["prompt"]
    assert "Image 1 is the product" in prompt
    assert "Image 2 is team reference 1 of 1" in prompt
    assert "Image 3 is the main research reference" in prompt
    assert "Image 4 is" not in prompt
    assert "take its layout, not its words" in prompt
    assert "take its crop, not its words" in prompt


def test_every_passed_image_carries_its_own_guidance_and_the_team_images_carry_the_teams_words(post):
    proc = _draw(post, *_everything(post), lead=RESEARCH_2)
    assert proc.returncode == 0, proc.stderr
    (call,) = post.calls()
    prompt = call["prompt"]
    assert "take its layout, not its words" in prompt
    assert "take its light, not its people" in prompt
    assert "take its crop, not its words" in prompt
    assert "take its colours, not its product" in prompt
    assert "take its spacing, not its people" in prompt
    assert "The team's words about it: this is the layout we want" in prompt
    assert prompt.count("The team's words about it:") == 1  # only the image that came with words
    assert "Rank: top priority among the references" in prompt


def test_a_post_image_without_a_guidance_line_is_refused_before_codex(post):
    refs = _everything(post)
    refs[2] = f"{post.post / 'research-sets' / RESEARCH_1}::"
    proc = _draw(post, *refs, lead=RESEARCH_2)
    assert proc.returncode == 1
    assert RESEARCH_1 in proc.stderr
    assert post.calls() == []


def test_the_two_style_reference_cap_does_not_apply_to_a_post_drawing(post):
    extra = (str(post.post / "assets/pack.png"),)  # a legacy extra style reference beside the post's own
    proc = _draw(post, *_everything(post), lead=RESEARCH_2, extra=("--image",) + extra)
    assert proc.returncode == 0, proc.stderr
    (call,) = post.calls()
    assert len(_image_arguments(call["argv"])) == 7


@pytest.fixture
def sets_post(listening):
    """A post laid out with `photo-scene/image-sets/` (no `research-sets/`): one team image, three sheets (issue 235)."""
    folder = listening.root / "outputs/Brand/month/post-02/photo-scene"
    (folder / "assets").mkdir(parents=True)
    (folder / "image-sets").mkdir()
    (folder / "images/tries").mkdir(parents=True)
    (folder / "assets" / TEAM_1).write_bytes(PNG_BYTES)
    (folder / "assets/pack.png").write_bytes(PNG_BYTES)
    for name in (RESEARCH_1, RESEARCH_2, RESEARCH_3):
        (folder / "image-sets" / name).write_bytes(PNG_BYTES)
    listening.post = folder
    return listening


def _sets_everything(w):
    return [_ref(w, TEAM_1, "take its layout, not its words", "assets"),
            _ref(w, RESEARCH_1, "take its colours, not its product", "image-sets"),
            _ref(w, RESEARCH_2, "take its crop, not its words", "image-sets"),
            _ref(w, RESEARCH_3, "take its spacing, not its people", "image-sets")]


def _draw_sets(w, *post_refs: str, lead: str | None = None):
    args = ["img2img", "--prompt", "a card", "--size", "3:4",
            "--output", str(w.post / "images/tries/card-1-try1.png"),
            "--image", str(w.post / "assets/pack.png")]
    for ref in post_refs:
        args += ["--post-image", ref]
    if lead:
        args += ["--lead-research", str(w.post / "image-sets" / lead)]
    return run(w, AI_IMAGE, *args)


def test_an_image_sets_post_leaving_a_sheet_out_is_not_refused_and_it_does_not_reach_codex(sets_post):
    refs = [r for r in _sets_everything(sets_post) if RESEARCH_3 not in r]
    proc = _draw_sets(sets_post, *refs, lead=RESEARCH_2)
    assert proc.returncode == 0, proc.stderr
    (call,) = sets_post.calls()
    sent = [Path(p).name for p in _image_arguments(call["argv"])]
    assert sent == ["pack.png", TEAM_1, RESEARCH_2, RESEARCH_1]


def test_an_image_sets_post_passes_when_every_sheet_is_passed_with_its_guidance_line(sets_post):
    proc = _draw_sets(sets_post, *_sets_everything(sets_post), lead=RESEARCH_2)
    assert proc.returncode == 0, proc.stderr
    (call,) = sets_post.calls()
    assert len(_image_arguments(call["argv"])) == 5
    assert "take its spacing, not its people" in call["prompt"]


def test_an_image_sets_sheet_given_as_lead_research_ranks_as_main_research_after_the_team_image(sets_post):
    proc = _draw_sets(sets_post, *_sets_everything(sets_post), lead=RESEARCH_3)
    assert proc.returncode == 0, proc.stderr
    (call,) = sets_post.calls()
    sent = [Path(p).name for p in _image_arguments(call["argv"])]
    assert sent == ["pack.png", TEAM_1, RESEARCH_3, RESEARCH_1, RESEARCH_2]
    assert "Image 2 is team reference 1 of 1" in call["prompt"]
    assert "Image 3 is the main research reference" in call["prompt"]
    assert "Image 4 is a supporting research reference" in call["prompt"]


def test_the_same_request_outside_a_post_folder_is_not_checked_and_keeps_the_old_cap(listening):
    outside = ["img2img", "--prompt", "x", "--size", "3:4",
               "--output", str(listening.root / "outputs/plain/out.png")]
    pack = str(listening.tmp / "pack.png")
    ok = run(listening, AI_IMAGE, *outside, "--image", pack)
    assert ok.returncode == 0, ok.stderr
    four = run(listening, AI_IMAGE, *outside, *sum((["--image", pack] for _ in range(4)), []))
    assert four.returncode == 1
    assert "at most 3" in four.stderr


@pytest.fixture
def no_research_post(listening):
    """A post folder with `photo-scene/` but no research image anywhere, holding one team image (issue 236)."""
    folder = listening.root / "outputs/Brand/month/post-03/photo-scene"
    (folder / "assets").mkdir(parents=True)
    (folder / "images/tries").mkdir(parents=True)
    (folder / "assets" / TEAM_1).write_bytes(PNG_BYTES)
    (folder / "assets/pack.png").write_bytes(PNG_BYTES)
    listening.post = folder
    return listening


def _assert_refused_for_no_research(proc, w):
    assert proc.returncode == 1
    assert "photo-scene/research-sets/" in proc.stderr
    assert "photo-scene/image-sets/" in proc.stderr
    assert "没有找到研究图" in proc.stderr
    assert "No research image found" in proc.stderr
    assert w.calls() == []


def test_a_post_folder_with_no_research_image_refuses_a_drawing_with_no_post_images(no_research_post):
    (no_research_post.post / "assets" / TEAM_1).unlink()  # an empty post folder: only the product photo
    _assert_refused_for_no_research(_draw(no_research_post), no_research_post)


def test_a_post_folder_with_only_team_images_refuses_even_when_every_team_image_is_passed(no_research_post):
    ref = _ref(no_research_post, TEAM_1, "take its layout, not its words", "assets")
    _assert_refused_for_no_research(_draw(no_research_post, ref), no_research_post)


PAGES = Path(__file__).resolve().parents[1] / "skills/builtin/xhs-reference-visual/references"


def _page(name: str) -> str:
    return (PAGES / name).read_text(encoding="utf-8")


def test_no_skill_page_says_every_collected_picture_goes_in_and_the_plan_is_named_as_the_chooser():
    drawing, approvals, plan = (_page(n) for n in (
        "photo-scene-drawing.md", "photo-scene-approvals.md", "photo-scene-plan-page.md"))
    for text in (drawing, approvals, plan):
        assert "一张不落" not in text
        assert "带全" not in text
    assert "传哪几张收集的图，由这张卡的计划定" in drawing
    assert "「取什么、不取什么」" in drawing  # each picture still carries its guidance line
    assert "传这张卡的计划点名的收集的图" in approvals
    assert "出图只传计划点名的图" in plan


def test_the_post_image_help_text_says_the_plan_chooses_and_nothing_forces_every_picture():
    helptext = subprocess.run([sys.executable, str(AI_IMAGE), "img2img", "--help"],
                              capture_output=True, text=True, encoding="utf-8").stdout
    flat = "".join(helptext.split())
    assert "由这张卡的计划定，不必传全" in flat
    assert "每一张收集的图都要传" not in flat
