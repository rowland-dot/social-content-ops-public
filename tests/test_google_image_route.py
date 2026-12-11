"""Image generation through the owner's Google AI Pro plan (Nano Banana 3, via the official `agy` tool),
as the other engine beside Codex. Issue 306.

Seams (the issue's "Agreed seams"): the command lines of
  - skills/shared/scripts/ai_image.py            (text2img, img2img, check)
  - skills/builtin/ecom-details-image/scripts/generate_image.py
  - the WeChat publisher's baoyu_image_gen_core.ts
  - skills/builtin/tmall-product-content/scripts/tmall_scene.py (generate_scene)
under IMG_PROVIDER=google, and the same commands under IMG_PROVIDER=codex (must not change).
The only things faked are the two outside programs on PATH: `codex` and `agy` (the real ones cost
minutes and plan allowance per picture). Expected values are literals.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
AI_IMAGE = REPO / "skills/shared/scripts/ai_image.py"
ECOM = REPO / "skills/builtin/ecom-details-image/scripts/generate_image.py"
WECHAT_CORE = REPO / "skills/builtin/skill-wechat-publisher/scripts/baoyu_image_gen_core.ts"
TMALL_SCRIPTS = REPO / "skills/builtin/tmall-product-content/scripts"

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="fake codex and agy are POSIX scripts")

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# the drawing tool's reply on 2026-12-12 while `agy usage` still showed 92% of the five-hour limit (issue 311)
TOOL_QUOTA = ("image generation quota exceeded, try again later: transport error (ResourceExhausted, HTTP 429): "
              "You have exhausted your capacity on this model. Your quota will reset after 1h57m52s.")

# Records every call (arguments and standard input), then behaves like the real Codex stream:
# the first event names the thread, the picture lands in $CODEX_HOME/generated_images/<thread>/.
FAKE_CODEX = r'''#!{python}
import json, os, sys, uuid
from pathlib import Path

home = Path(os.environ["CODEX_HOME"])
with open(home / "calls.jsonl", "a", encoding="utf-8") as fh:
    fh.write(json.dumps({{"argv": sys.argv[1:], "stdin": sys.stdin.read()}}) + "\n")
thread = str(uuid.uuid4())
print(json.dumps({{"type": "thread.started", "thread_id": thread}}))
out = home / "generated_images" / thread
out.mkdir(parents=True)
(out / ("exec-" + str(uuid.uuid4()) + ".png")).write_bytes(bytes.fromhex("{png_hex}"))
print(json.dumps({{"type": "item.completed", "item": {{"type": "agent_message", "text": "DONE"}}}}))
'''

# Shape seen on the trial run of 2026-12-12: `agy -p ... --output-format json` prints one JSON object whose
# "response" holds the absolute path of the picture, stored under .../brain/<conversation_id>/ as a JPEG.
# `agy usage` prints tab-separated lines: model group, limit name, percent remaining, reset time.
FAKE_AGY = r'''#!{python}
import json, os, re, shutil, sys
from pathlib import Path

argv = sys.argv[1:]
found = re.search(r"ImagePaths=(\[.*?\])", argv[argv.index("-p") + 1]) if "-p" in argv else None
given = json.loads(found.group(1)) if found else []
sizes = []
if len(given) <= 3:
    from PIL import Image
    sizes = [list(Image.open(p).size) for p in given]  # the pictures as they are while agy runs
with open(os.environ["FAKE_AGY_LOG"], "a", encoding="utf-8") as fh:
    fh.write(json.dumps({{
        "argv": argv, "cwd": os.getcwd(), "sizes": sizes,
        "keys_seen": {{k: v for k, v in os.environ.items()
                       if k.upper().startswith(("GEMINI", "GOOGLE", "OPENAI", "IMG_API"))}},
    }}) + "\n")
mode = os.environ.get("FAKE_AGY_MODE", "ok")
# issue 307: the real tool takes at most 3 pictures per drawing and refuses a call with more, before drawing
if len(given) > 3:
    print(json.dumps({{"status": "ERROR", "response": "generate_image_call image_paths accepts at most 3 images, got "
                      + str(len(given))}}))
    sys.exit(1)
if argv[:1] == ["usage"]:
    if mode == "signed-out":
        print("Not signed in. Run agy and sign in with Google.", file=sys.stderr)
        sys.exit(1)
    five = "0%" if mode == "quota" else "99%"
    print("Gemini Models\tWeekly Limit Remaining\t100%\t2026-12-18T18:45:18Z")
    print("Gemini Models\tFive Hour Limit Remaining\t" + five + "\t2026-12-12T23:45:18Z")
    print("Claude and GPT models\tWeekly Limit Remaining\t100%\t")
    sys.exit(0)
if mode == "quota":
    print(json.dumps({{"status": "ERROR", "response": "429 QUOTA_EXHAUSTED: image generation limit reached"}}))
    sys.exit(1)
# issue 311: the drawing tool's own limit, which `agy usage` does not show (its lines still have room)
if mode == "tool-quota":
    print(json.dumps({{"status": "ERROR", "response": "{tool_quota}"}}))
    sys.exit(1)
if mode == "crash":
    print("boom", file=sys.stderr)
    sys.exit(7)
brain = Path(os.environ["FAKE_AGY_BRAIN"])
# an unrelated conversation's newer picture must never be picked up
(brain / "other-conversation").mkdir(parents=True, exist_ok=True)
(brain / "other-conversation" / "newer.jpg").write_bytes(b"NOT-OURS")
conversation = "conv-1234"
(brain / conversation).mkdir(parents=True, exist_ok=True)
drawn = brain / conversation / "drawn_1797014737224.jpg"
shutil.copy(os.environ["FAKE_AGY_IMAGE"], drawn)
print(json.dumps({{"conversation_id": conversation, "status": "SUCCESS",
                  "response": "Generating image...\n" + str(drawn) + "\n", "num_turns": 1}}))
'''


def make_jpeg(path: Path, width: int = 864, height: int = 1152) -> Path:
    """A real JPEG of the size agy gave on the trial: a black picture with a white square in the middle."""
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (width, height), (0, 0, 0))
    left, top = (width - 400) // 2, (height - 400) // 2
    ImageDraw.Draw(img).rectangle([left, top, left + 399, top + 399], fill=(255, 255, 255))
    img.save(path, format="JPEG", quality=95)
    return path


def make_png(path: Path, width: int = 8, height: int = 8) -> Path:
    from PIL import Image

    Image.new("RGB", (width, height), (200, 30, 30)).save(path, format="PNG")
    return path


@pytest.fixture
def world(tmp_path):
    """An isolated outside world: Easel root, CODEX_HOME, a bin dir holding a fake codex and a fake agy."""
    root = tmp_path / "easel"
    (root / "outputs").mkdir(parents=True)
    home = tmp_path / "codex-home"
    home.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    codex_png = make_png(tmp_path / "codex-drawn.png")
    for name, body in (("codex", FAKE_CODEX.format(python=sys.executable, png_hex=codex_png.read_bytes().hex())),
                       ("agy", FAKE_AGY.format(python=sys.executable, tool_quota=TOOL_QUOTA))):
        exe = bin_dir / name
        exe.write_text(body, encoding="utf-8")
        exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    jpeg = make_jpeg(tmp_path / "agy-drawn.jpg")
    brain = tmp_path / "brain"
    brain.mkdir()

    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("IMG_", "OPENAI_", "FAKE_", "CODEX_", "GEMINI", "GOOGLE", "EASEL_"))}
    env.update({
        "EASEL_ROOT": str(root),
        "CODEX_HOME": str(home),
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(tmp_path),
        "FAKE_AGY_LOG": str(tmp_path / "agy-calls.jsonl"),
        "FAKE_AGY_BRAIN": str(brain),
        "FAKE_AGY_IMAGE": str(jpeg),
    })

    class World:
        pass

    w = World()
    w.root, w.home, w.bin, w.env, w.tmp, w.codex_png = root, home, bin_dir, env, tmp_path, codex_png
    w.codex_calls = lambda: [json.loads(line) for line in
                             (home / "calls.jsonl").read_text(encoding="utf-8").splitlines()] \
        if (home / "calls.jsonl").exists() else []
    w.agy_calls = lambda: [json.loads(line) for line in
                           (tmp_path / "agy-calls.jsonl").read_text(encoding="utf-8").splitlines()] \
        if (tmp_path / "agy-calls.jsonl").exists() else []
    w.draw_calls = lambda: [c for c in w.agy_calls() if c["argv"][:1] != ["usage"]]
    return w


def with_provider(w, provider: str | None, **extra) -> dict:
    env = {k: v for k, v in w.env.items() if k != "IMG_PROVIDER"}
    if provider is not None:
        env["IMG_PROVIDER"] = provider
    env.update(extra)
    return env


def run(w, script: Path, *args: str, provider: str | None = "google", env_extra: dict | None = None,
        timeout: int = 120):
    env = with_provider(w, provider, **(env_extra or {}))
    return subprocess.run([sys.executable, str(script), *args], env=env, cwd=w.tmp,
                          capture_output=True, text=True, timeout=timeout)


def image_paths_given_to_agy(call: dict) -> list[str]:
    """The list after ImagePaths= in the instruction sent to agy (empty when no picture was attached)."""
    instruction = call["argv"][call["argv"].index("-p") + 1]
    found = re.search(r"ImagePaths=(\[.*?\])", instruction)
    return json.loads(found.group(1)) if found else []


def png_size(path: Path) -> tuple[int, int]:
    from PIL import Image

    with Image.open(path) as img:
        assert img.format == "PNG"
        return img.size


# ---- Seam 1: with IMG_PROVIDER=codex nothing sent to Codex changes ---------------------------------

CODEX_RULES = (
    "Rules: use only the built-in image_gen tool. Do not call the OpenAI API, do not use or ask for an API key, "
    "do not run image_gen.py or any CLI fallback, do not write scripts. If the built-in image_gen tool is not "
    "available, reply exactly CODEX_IMAGE_TOOL_MISSING and stop. When the image has been created, reply DONE."
)
CODEX_BASE_ARGV = ["exec", "--json", "--skip-git-repo-check", "-s", "read-only", "--ephemeral"]
LOOK = ("take only its look (light, scene, composition, lettering style), "
        "none of its products, people, hands or words.")


def test_codex_text_call_sends_exactly_the_same_command_and_prompt(world):
    out = world.root / "outputs/咖啡新品/cover.png"
    r = run(world, AI_IMAGE, "text2img", "--prompt", "a red circle", "--output", str(out), provider="codex")
    assert r.returncode == 0, r.stdout + r.stderr
    [call] = world.codex_calls()
    assert call["argv"] == CODEX_BASE_ARGV
    assert call["stdin"] == ("Use your built-in image_gen tool to generate exactly one image: a red circle\n"
                             "Aspect ratio: 1:1.\n" + CODEX_RULES)
    assert world.draw_calls() == []


def test_codex_call_with_several_pictures_sends_exactly_the_same_command_and_prompt(world):
    product, style1, style2 = (make_png(world.tmp / f"{n}.png") for n in ("product", "style1", "style2"))
    out = world.root / "outputs/咖啡新品/edited.png"
    r = run(world, AI_IMAGE, "img2img", "--prompt", "make it blue", "--image", str(product),
            "--image", str(style1), "--image", str(style2), "--output", str(out), provider="codex")
    assert r.returncode == 0, r.stdout + r.stderr
    [call] = world.codex_calls()
    assert call["argv"] == [*CODEX_BASE_ARGV, "-i", str(product), "-i", str(style1), "-i", str(style2)]
    assert call["stdin"] == (
        "Use your built-in image_gen tool to make one new image from the attached images: make it blue\n"
        "Attached images, in the order given: "
        "Image 1 is the product: keep its shape, colours and printed label exactly. "
        f"Image 2 is the main style reference: {LOOK} "
        f"Image 3 is the supporting style reference: {LOOK}\n"
        "Aspect ratio: 1:1.\n" + CODEX_RULES)


def test_codex_realistic_route_call_sends_exactly_the_same_command_and_prompt(world):
    product = make_png(world.tmp / "product.png")
    out = world.root / "outputs/咖啡新品/real.png"
    r = run(world, AI_IMAGE, "img2img", "--prompt", "on a kitchen bench", "--image", str(product),
            "--route", "realistic", "--output", str(out), provider="codex")
    assert r.returncode == 0, r.stdout + r.stderr
    [call] = world.codex_calls()
    assert call["argv"] == [*CODEX_BASE_ARGV, "-i", str(product)]
    assert call["stdin"] == ("Use your built-in image_gen tool to edit the attached image: on a kitchen bench "
                             "A real phone photo, natural daylight. No text. "
                             "去AI感执行：柔和漫反射、克制色彩、真实材质、无重复伪纹理；保留品牌色。\n"  # issue 314
                             "Aspect ratio: 1:1.\n" + CODEX_RULES)


# ---- Seam 5: neither value set, or another value: every command stops before any request -----------

BOTH_SETTINGS = ("IMG_PROVIDER=codex", "IMG_PROVIDER=google")
PAID_HINTS = ("IMG_API_KEY", "IMG_BASE_URL", "OPENAI_API_KEY", "apimart", "API key")


def assert_stopped_naming_both(r, world, text: str) -> None:
    for setting in BOTH_SETTINGS:
        assert setting in text, f"the message does not name {setting}: {text}"
    for hint in PAID_HINTS:
        assert hint not in text, f"the message points at a paid route ({hint}): {text}"
    assert world.codex_calls() == [] and world.agy_calls() == [], "a picture program was started"


@pytest.mark.parametrize("provider", [None, "openai", "gemini"])
def test_text2img_with_no_valid_setting_stops_and_names_both_settings(world, provider):
    out = world.root / "outputs/咖啡新品/cover.png"
    r = run(world, AI_IMAGE, "text2img", "--prompt", "x", "--output", str(out), provider=provider)
    assert r.returncode != 0
    assert_stopped_naming_both(r, world, r.stderr)
    assert not out.exists()


def test_check_with_no_setting_is_not_ready_and_names_both_settings(world):
    r = run(world, AI_IMAGE, "check", provider=None)
    assert r.returncode == 2, r.stdout + r.stderr
    assert_stopped_naming_both(r, world, r.stdout)


def test_ecom_with_no_setting_stops_and_names_both_settings(world):
    outdir = world.tmp / "o"
    r = run(world, ECOM, "--prompt", "x", "--output-dir", str(outdir), provider=None)
    assert r.returncode != 0
    assert_stopped_naming_both(r, world, r.stderr)
    assert not outdir.exists()


# ---- Seam 2: under IMG_PROVIDER=google every entry point reaches the Google helper ----------------

def test_text2img_under_google_saves_agys_picture_as_a_png_of_the_same_size(world):
    out = world.root / "outputs/咖啡新品/cover.png"
    r = run(world, AI_IMAGE, "text2img", "--prompt", "a red circle", "--output", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    assert out.read_bytes().startswith(PNG_SIGNATURE)
    assert png_size(out) == (864, 1152)
    assert str(out) in r.stdout
    assert len(world.draw_calls()) == 1
    assert world.codex_calls() == []


def test_img2img_under_google_gives_agy_the_pictures_in_the_order_codex_would_get_them(world):
    product, style, state = (make_png(world.tmp / f"{n}.png") for n in ("product", "style", "state"))  # issue 307: three, the most Google takes
    args = ("img2img", "--prompt", "make it blue", "--image", str(product), "--image", str(style),
            "--state-image", str(state))
    codex = run(world, AI_IMAGE, *args, "--output", str(world.root / "outputs/咖啡新品/by-codex.png"),
                provider="codex")
    assert codex.returncode == 0, codex.stdout + codex.stderr
    codex_order = [a for a in world.codex_calls()[0]["argv"] if a.endswith(".png")]
    out = world.root / "outputs/咖啡新品/by-google.png"
    r = run(world, AI_IMAGE, *args, "--output", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    [call] = world.draw_calls()
    given = image_paths_given_to_agy(call)
    assert given == [str(product), str(style), str(state)]
    assert given == codex_order
    assert png_size(out) == (864, 1152)


def test_the_google_prompt_keeps_codexs_role_sentences_and_names_only_the_google_tool(world):
    product, style = (make_png(world.tmp / f"{n}.png") for n in ("product", "style"))
    out = world.root / "outputs/咖啡新品/by-google.png"
    r = run(world, AI_IMAGE, "img2img", "--prompt", "make it blue", "--image", str(product),
            "--image", str(style), "--output", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    instruction = world.draw_calls()[0]["argv"][world.draw_calls()[0]["argv"].index("-p") + 1]
    assert "Use your built-in generate_image tool to make one new image from the attached images: make it blue" \
        in instruction
    assert ("Image 1 is the product: keep its shape, colours and printed label exactly. "
            f"Image 2 is a style reference: {LOOK}") in instruction
    assert "Aspect ratio: 1:1." in instruction and "image_gen" not in instruction


def test_ecom_under_google_saves_the_png_and_attaches_the_product_photo(world):
    src = make_png(world.tmp / "product.png")
    outdir = world.tmp / "ecom-out"
    r = run(world, ECOM, "--prompt", "product on white", "--image", str(src), "--output-dir", str(outdir))
    assert r.returncode == 0, r.stdout + r.stderr
    [saved] = list(outdir.glob("image-*.png"))
    assert png_size(saved) == (864, 1152)
    assert image_paths_given_to_agy(world.draw_calls()[0]) == [str(src)]
    assert world.codex_calls() == []


def test_tmall_scene_under_google_draws_through_agy_at_the_exact_size(world):
    sys.path.insert(0, str(TMALL_SCRIPTS))
    sys.path.insert(0, str(REPO / "skills/shared/scripts"))
    import tmall_scene

    released = world.tmp / "held.json"
    released.write_text(json.dumps({"ai-image-gen": {"held": False, "until": "x"}}), encoding="utf-8")
    out = world.root / "outputs/天猫场景/scene.png"
    tmall_scene.generate_scene("clean counter, soft morning light", out, size=(864, 1152),
                               env=with_provider(world, "google"), held_file=released)
    assert png_size(out) == (864, 1152)
    assert len(world.draw_calls()) == 1 and world.codex_calls() == []


def test_tmall_scene_with_no_valid_setting_stops_naming_both_settings(world):
    sys.path.insert(0, str(TMALL_SCRIPTS))
    sys.path.insert(0, str(REPO / "skills/shared/scripts"))
    import tmall_scene

    released = world.tmp / "held.json"
    released.write_text(json.dumps({"ai-image-gen": {"held": False, "until": "x"}}), encoding="utf-8")
    ran = []
    for value in (None, "openai"):
        with pytest.raises(tmall_scene.PaidRouteRefused) as stopped:
            tmall_scene.generate_scene("p", world.tmp / "s.png", size=(800, 800), env=with_provider(world, value),
                                       runner=lambda *a, **k: ran.append(1), held_file=released)
        for setting in BOTH_SETTINGS:
            assert setting in str(stopped.value)
    assert ran == []


def test_check_under_google_is_ready_when_agy_is_installed_and_signed_in(world):
    r = run(world, AI_IMAGE, "check")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "google" in r.stdout.lower() and "agy" in r.stdout
    assert world.draw_calls() == [], "check must not draw"


def test_check_under_google_is_not_ready_when_agy_is_missing(world):
    (world.bin / "agy").unlink()
    r = run(world, AI_IMAGE, "check", env_extra={"PATH": "/usr/bin:/bin"})
    assert r.returncode == 2
    assert "agy" in r.stdout


def test_check_under_google_is_not_ready_when_agy_is_not_signed_in(world):
    r = run(world, AI_IMAGE, "check", env_extra={"FAKE_AGY_MODE": "signed-out"})
    assert r.returncode == 2
    assert "没有登录" in r.stdout and "agy" in r.stdout


# ---- Seam 3: no key can reach agy, and no paid credits -----------------------------------------------

KEYS_IN_THE_PARENT = {"GEMINI_API_KEY": "k1", "GOOGLE_API_KEY": "k2", "GOOGLE_GENAI_API_KEY": "k3",
                      "GOOGLE_APPLICATION_CREDENTIALS": "/tmp/creds.json", "GEMINI_PROXY_API_KEY": "k4",
                      "OPENAI_API_KEY": "k5", "IMG_API_KEY": "k6"}


def test_agy_sees_no_gemini_or_google_key_even_when_the_parent_has_them_and_is_told_no_paid_credits(world):
    out = world.root / "outputs/咖啡新品/cover.png"
    r = run(world, AI_IMAGE, "text2img", "--prompt", "x", "--output", str(out), env_extra=KEYS_IN_THE_PARENT)
    assert r.returncode == 0, r.stdout + r.stderr
    [call] = world.draw_calls()
    assert call["keys_seen"] == {}, call["keys_seen"]
    argv = call["argv"]
    assert json.loads(argv[argv.index("--settings") + 1]) == {"useG1Credits": False}
    for flag in ("--sandbox", "--disable-slash-commands"):
        assert flag in argv
    assert argv[argv.index("--output-format") + 1] == "json"
    assert call["cwd"] == str(world.tmp / "agy-image-work"), "agy must run in the fixed empty folder"


def test_agy_not_installed_says_so_and_never_starts_codex(world):
    (world.bin / "agy").unlink()
    out = world.root / "outputs/咖啡新品/cover.png"
    r = run(world, AI_IMAGE, "text2img", "--prompt", "x", "--output", str(out), env_extra={"PATH": f"{world.bin}:/usr/bin:/bin"})
    assert r.returncode != 0
    assert "agy" in r.stderr
    assert not out.exists()
    assert world.codex_calls() == []


def test_agy_crashing_is_an_error_that_shows_its_message(world):
    out = world.root / "outputs/咖啡新品/cover.png"
    r = run(world, AI_IMAGE, "text2img", "--prompt", "x", "--output", str(out), env_extra={"FAKE_AGY_MODE": "crash"})
    assert r.returncode != 0
    assert "boom" in r.stderr
    assert not out.exists()
    assert world.codex_calls() == []


# ---- Seam 4: at Google's limit Easel stops, tells when it resets, and never switches engine ---------

def test_at_googles_limit_the_command_stops_with_the_reset_time_and_never_starts_codex(world):
    out = world.root / "outputs/咖啡新品/cover.png"
    r = run(world, AI_IMAGE, "text2img", "--prompt", "x", "--output", str(out), env_extra={"FAKE_AGY_MODE": "quota"})
    assert r.returncode != 0
    assert "2026-12-12T23:45:18Z" in r.stderr, r.stderr
    assert "额度" in r.stderr
    assert not out.exists()
    assert world.codex_calls() == []
    for hint in PAID_HINTS:
        assert hint not in r.stderr, f"the stop message points at a paid route ({hint}): {r.stderr}"


def test_at_googles_limit_the_drawing_is_not_tried_again(world):
    out = world.root / "outputs/咖啡新品/cover.png"
    run(world, AI_IMAGE, "text2img", "--prompt", "x", "--output", str(out), env_extra={"FAKE_AGY_MODE": "quota"})
    assert len(world.draw_calls()) == 1


def test_the_drawing_tools_own_limit_stops_with_agys_words_and_its_reset_time_not_one_from_usage(world):
    """issue 311: `agy usage` shows other limits, still with room; their reset times are not this one's."""
    out = world.root / "outputs/咖啡新品/cover.png"
    r = run(world, AI_IMAGE, "text2img", "--prompt", "x", "--output", str(out), env_extra={"FAKE_AGY_MODE": "tool-quota"})
    assert r.returncode != 0
    assert "You have exhausted your capacity on this model. Your quota will reset after 1h57m52s." in r.stderr, r.stderr
    assert "after 1h57m52s" in r.stderr.split("agy said")[0], r.stderr
    assert "2026-12-12T23:45:18Z" not in r.stderr and "2026-12-18T18:45:18Z" not in r.stderr, r.stderr
    assert len(world.draw_calls()) == 1 and world.codex_calls() == []
    assert not out.exists()


def test_at_googles_limit_a_batch_saves_none_of_the_files(world):
    outdir = world.root / "outputs/咖啡新品/many"
    r = run(world, AI_IMAGE, "text2img", "--prompt", "x", "--n", "2", "--output", str(outdir),
            env_extra={"FAKE_AGY_MODE": "quota"})
    assert r.returncode != 0
    assert not outdir.exists() or list(outdir.iterdir()) == []
    assert world.codex_calls() == []


# ---- Seam 6: JPEG from agy comes back as a PNG; an exact --size still goes through fit_to_size -------

def test_a_ratio_keeps_the_picture_as_drawn_in_the_same_pixel_size(world):
    out = world.root / "outputs/咖啡新品/cover.png"
    r = run(world, AI_IMAGE, "text2img", "--prompt", "x", "--size", "3:4", "--output", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    assert png_size(out) == (864, 1152)
    assert "AspectRatio 3:4" in world.draw_calls()[0]["argv"][world.draw_calls()[0]["argv"].index("-p") + 1]


def test_an_exact_pixel_size_goes_through_fit_to_size(world):
    out = world.root / "outputs/咖啡新品/cover.png"
    r = run(world, AI_IMAGE, "text2img", "--prompt", "x", "--size", "1080x1440", "--output", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    assert png_size(out) == (1080, 1440)  # 864x1152 is 3:4; scaled to cover, nothing to crop


def test_an_exact_pixel_size_at_the_wrong_ratio_is_refused_and_nothing_is_saved(world):
    out = world.root / "outputs/咖啡新品/cover.png"
    r = run(world, AI_IMAGE, "text2img", "--prompt", "x", "--size", "1080x1920", "--output", str(out))
    assert r.returncode != 0
    assert "864x1152" in r.stderr and "1080x1920" in r.stderr, r.stderr
    assert not out.exists()


# ---- WeChat publisher core (needs node) -----------------------------------------------------------

NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not on PATH")


def _node_eval(world, body: str, provider: str | None = "google", env_extra: dict | None = None):
    """A few lines of JS that import the real core module (types stripped by node). The helper it starts is
    `python3`, which on a bare machine has no Pillow, so the test lends it this venv's packages."""
    import site

    script = world.tmp / "harness.mjs"
    script.write_text(f'import * as core from "{WECHAT_CORE.as_posix()}";\n{body}\n', encoding="utf-8")
    env = with_provider(world, provider, PYTHONPATH=site.getsitepackages()[0], **(env_extra or {}))
    return subprocess.run([NODE, str(script)], env=env, cwd=world.tmp, capture_output=True, text=True, timeout=120)


@needs_node
def test_wechat_core_chooses_google_from_the_setting(world):
    r = _node_eval(world, 'console.log(core.detectProvider({provider: null}));')
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.strip() == "google"


@needs_node
def test_wechat_core_chooses_google_from_the_command_line_flag(world):
    r = _node_eval(world, 'console.log(core.detectProvider({provider: "google"}));', provider=None)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.strip() == "google"


@needs_node
def test_wechat_core_generates_the_google_png_through_the_helper(world):
    r = _node_eval(world, (
        'const b = await core.generateImage("google", "m", "a red circle", '
        '{aspectRatio: "3:4", size: null, quality: "normal", referenceImages: [], n: 1});\n'
        'console.log(Buffer.from(b).toString("base64"));'))
    assert r.returncode == 0, r.stdout + r.stderr
    import base64
    import io
    from PIL import Image

    data = base64.b64decode(r.stdout.strip())
    assert data.startswith(PNG_SIGNATURE)
    assert Image.open(io.BytesIO(data)).size == (864, 1152)
    assert len(world.draw_calls()) == 1 and world.codex_calls() == []


@needs_node
def test_wechat_core_with_the_google_flag_draws_through_agy_even_when_the_setting_says_codex(world):
    r = _node_eval(world, (
        'const b = await core.generateImage("google", "m", "x", '
        '{aspectRatio: null, size: null, quality: "normal", referenceImages: [], n: 1});\n'
        'console.log(Buffer.from(b).length > 0);'), provider="codex")
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(world.draw_calls()) == 1 and world.codex_calls() == []


@needs_node
@pytest.mark.parametrize("provider", [None, "openai"])
def test_wechat_core_with_no_valid_setting_stops_naming_both_settings(world, provider):
    r = _node_eval(world, (
        'try { console.log(core.detectProvider({provider: null})); } '
        'catch (e) { console.log("ERR:" + e.message); }'), provider=provider)
    assert "ERR:" in r.stdout, r.stdout + r.stderr
    for setting in BOTH_SETTINGS:
        assert setting in r.stdout, r.stdout
    assert world.codex_calls() == [] and world.agy_calls() == []


def test_google_without_pillow_prints_the_install_hint_and_never_asks_agy_to_draw(world):
    """agy hands back a JPEG, so a missing Pillow is found before the allowance is spent, not after."""
    blocker = world.tmp / "no-pillow"
    (blocker / "PIL").mkdir(parents=True)
    (blocker / "PIL/__init__.py").write_text('raise ImportError("hidden for this test")\n', encoding="utf-8")
    out = world.root / "outputs/咖啡新品/cover.png"
    r = run(world, AI_IMAGE, "text2img", "--prompt", "x", "--output", str(out),
            env_extra={"PYTHONPATH": str(blocker)})
    assert r.returncode == 3, r.stdout + r.stderr
    assert "Pillow" in r.stderr and "pip install" in r.stderr
    assert world.draw_calls() == []
    assert not out.exists()


# ---- Issue 307: Google's drawing tool takes at most 3 pictures; style pictures are joined into one ----

SHARED = REPO / "skills/shared/scripts"
THREE_PICTURE_LIMIT_ERROR = "generate_image_call image_paths accepts at most 3 images"


class Drawn:
    """What google_image.draw() saw: the paths, the prompt, and each picture's size and presence at call time."""

    def __init__(self):
        self.calls: list[dict] = []
        self.fail = False


@pytest.fixture
def google_draw(tmp_path, monkeypatch):
    """codex_image.generate_png() under IMG_PROVIDER=google with the Google helper's draw() swapped for a recorder."""
    monkeypatch.syspath_prepend(str(SHARED))
    import codex_image
    import google_image
    from PIL import Image

    monkeypatch.setenv("IMG_PROVIDER", "google")
    monkeypatch.setenv("EASEL_AGY_WORKDIR", str(tmp_path / "agy-work"))
    jpeg = make_jpeg(tmp_path / "drawn.jpg").read_bytes()
    seen = Drawn()

    def draw(prompt, images, *, ratio=None, timeout=900):
        seen.calls.append({"prompt": prompt, "images": list(images),
                           "sizes": [Image.open(p).size for p in images]})
        if seen.fail:
            raise google_image.GoogleImageError("agy exploded")
        return jpeg

    monkeypatch.setattr(google_image, "draw", draw)
    seen.codex_image, seen.workdir = codex_image, tmp_path / "agy-work"
    return seen


def leftovers(seen) -> list[Path]:
    return list(seen.workdir.iterdir()) if seen.workdir.exists() else []


def pic(tmp: Path, name: str, width: int = 100, height: int = 200) -> str:
    return str(make_png(tmp / f"{name}.png", width, height))


def test_google_joins_two_style_pictures_into_one_so_the_tool_gets_three(google_draw, tmp_path):
    """The trial's shape (issue 306): product, a study-set photo, a team style photo, the hand identity picture."""
    product, style1, style2, identity = (pic(tmp_path, "product", 300, 400), pic(tmp_path, "style1", 100, 200),
                                         pic(tmp_path, "style2", 200, 200), pic(tmp_path, "identity", 50, 50))
    png = google_draw.codex_image.generate_png("redraw the cover", images=[product, style1, style2],
                                               identity=identity, ratio="3:4")
    assert png.startswith(PNG_SIGNATURE)
    [call] = google_draw.calls
    given = call["images"]
    assert len(given) == 3
    assert given[0] == product and given[2] == identity and given[1] not in (style1, style2)
    width, height = call["sizes"][1]
    assert height == 200  # one common height
    assert 300 <= width <= 330  # 100 + 200 side by side, plus a thin gap
    assert call["sizes"][0] == (300, 400) and call["sizes"][2] == (50, 50)  # the others go in as they are


def test_google_joined_picture_is_gone_after_the_call_and_never_in_a_post_folder(google_draw, tmp_path):
    post = tmp_path / "post"
    (post / "photo-scene/assets").mkdir(parents=True)
    (post / "photo-scene/research-sets").mkdir(parents=True)
    team = pic(post / "photo-scene/assets", "ref-01", 100, 200)
    research = pic(post / "photo-scene/research-sets", "r1", 100, 200)
    product, identity = pic(tmp_path, "product"), pic(tmp_path, "identity")
    posts = google_draw.codex_image.rank_post_images([(team, "the light"), (research, "the table")], None)
    google_draw.codex_image.generate_png("p", images=[product], posts=posts, identity=identity)
    joined = google_draw.calls[0]["images"][1]
    assert post not in Path(joined).resolve().parents
    assert not Path(joined).exists()
    assert leftovers(google_draw) == []
    for folder in post.rglob("*"):
        assert folder.is_dir() or folder.name in ("ref-01.png", "r1.png"), f"a stray file in the post folder: {folder}"


def test_google_joined_picture_is_gone_after_a_failed_call_too(google_draw, tmp_path):
    product, style1, style2, identity = (pic(tmp_path, n) for n in ("product", "style1", "style2", "identity"))
    google_draw.fail = True
    with pytest.raises(google_draw.codex_image.CodexImageError, match="agy exploded"):
        google_draw.codex_image.generate_png("p", images=[product, style1, style2], identity=identity)
    assert not Path(google_draw.calls[0]["images"][1]).exists()
    assert leftovers(google_draw) == []


def test_google_prompt_has_one_line_for_the_joined_picture_naming_each_piece_left_to_right(google_draw, tmp_path):
    post = tmp_path / "post"
    (post / "photo-scene/assets").mkdir(parents=True)
    (post / "photo-scene/research-sets").mkdir(parents=True)
    team = pic(post / "photo-scene/assets", "ref-01")
    research = pic(post / "photo-scene/research-sets", "r1")
    Path(team + ".team-words.txt").write_text("warm, like a 7am kitchen", encoding="utf-8")
    product, identity = pic(tmp_path, "product"), pic(tmp_path, "identity")
    posts = google_draw.codex_image.rank_post_images(
        [(research, "take the tidy table"), (team, "take the warm light")], None)
    google_draw.codex_image.generate_png("p", images=[product], posts=posts, identity=identity)
    prompt = google_draw.calls[0]["prompt"]
    assert "Image 1 is the product: keep its shape, colours and printed label exactly." in prompt
    assert "Image 2 is one picture holding 2 style pictures side by side, left to right." in prompt
    assert "Image 3 is the identity reference" in prompt
    assert "Image 4" not in prompt and "Image 3 is team reference" not in prompt
    assert "team reference 1 of 1" in prompt and "a supporting research reference" in prompt
    assert prompt.index("take the warm light") < prompt.index("take the tidy table")  # team first, left to right
    assert "The team's words about it: warm, like a 7am kitchen" in prompt
    assert "Each one is only a look to borrow" in prompt


def test_google_prompt_for_joined_extra_style_pictures_keeps_their_main_and_supporting_wording(google_draw, tmp_path):
    product, style1, style2, identity = (pic(tmp_path, n) for n in ("product", "style1", "style2", "identity"))
    google_draw.codex_image.generate_png("p", images=[product, style1, style2], identity=identity)
    prompt = google_draw.calls[0]["prompt"]
    assert "Image 2 is one picture holding 2 style pictures side by side, left to right." in prompt
    assert prompt.index("the main style reference") < prompt.index("the supporting style reference")
    assert "Image 3 is the identity reference" in prompt and "Image 4" not in prompt
    assert "Image 2 is the main style reference" not in prompt


def test_google_with_three_or_fewer_pictures_sends_the_same_pictures_and_prompt_as_before(google_draw, tmp_path):
    product, style1, style2 = (pic(tmp_path, n) for n in ("product", "style1", "style2"))
    google_draw.codex_image.generate_png("make it blue", images=[product, style1, style2], ratio="1:1")
    [call] = google_draw.calls
    assert call["images"] == [product, style1, style2]
    assert call["prompt"].startswith(
        "Use your built-in generate_image tool to make one new image from the attached images: make it blue\n"
        "Attached images, in the order given: "
        "Image 1 is the product: keep its shape, colours and printed label exactly. "
        f"Image 2 is the main style reference: {LOOK} "
        f"Image 3 is the supporting style reference: {LOOK}\n"
        "Aspect ratio: 1:1.\nRules: use only the built-in generate_image tool, exactly once.")
    assert leftovers(google_draw) == []


def test_google_stops_before_the_tool_when_joining_still_leaves_four(google_draw, tmp_path):
    product, style, base, hand = (pic(tmp_path, n) for n in ("product", "style", "base", "hand"))
    research = pic(tmp_path, "research")
    posts = google_draw.codex_image.rank_post_images([(research, "the table")], None)
    with pytest.raises(google_draw.codex_image.CodexImageError) as stopped:
        google_draw.codex_image.generate_png("p", images=[product, style], base=base, posts=posts, hands=[hand])
    message = str(stopped.value)
    assert "最多 3 张" in message and "at most 3 pictures" in message
    for kept in (product, base, hand):
        assert kept in message, f"the message does not name {kept}: {message}"
    assert style not in message and research not in message  # those would have been joined
    assert google_draw.calls == [] and leftovers(google_draw) == []


def test_google_stops_before_the_tool_when_four_separate_pictures_have_nothing_to_join(google_draw, tmp_path):
    product, base, hand, identity = (pic(tmp_path, n) for n in ("product", "base", "hand", "identity"))
    with pytest.raises(google_draw.codex_image.CodexImageError) as stopped:
        google_draw.codex_image.generate_png("p", images=[product], base=base, hands=[hand], identity=identity)
    message = str(stopped.value)
    assert "最多 3 张" in message and "at most 3 pictures" in message
    for kept in (product, base, hand, identity):
        assert kept in message, f"the message does not name {kept}: {message}"
    assert google_draw.calls == [] and leftovers(google_draw) == []


def test_codex_route_still_attaches_every_picture_unjoined(world, monkeypatch):
    """IMG_PROVIDER=codex: four pictures go to Codex as four -i arguments, no joined picture."""
    pics = [make_png(world.tmp / f"{n}.png") for n in ("product", "style1", "style2", "model")]
    r = run(world, AI_IMAGE, "img2img", "--prompt", "x", "--image", str(pics[0]), "--image", str(pics[1]),
            "--image", str(pics[2]), "--identity-image", str(pics[3]),
            "--output", str(world.root / "outputs/咖啡新品/c.png"), provider="codex")
    assert r.returncode == 0, r.stdout + r.stderr
    [call] = world.codex_calls()
    assert [a for a in call["argv"] if a.endswith(".png")] == [str(p) for p in pics]


def test_trial_shape_through_the_command_line_draws_with_three_pictures(world):
    """End to end under Google with the fake agy that, like the real one, refuses more than three pictures."""
    product = make_png(world.tmp / "product.png", 300, 400)
    style1, style2 = make_png(world.tmp / "style1.png", 100, 200), make_png(world.tmp / "style2.png", 200, 200)
    identity = make_png(world.tmp / "model.png", 50, 50)
    out = world.root / "outputs/咖啡新品/by-google.png"
    r = run(world, AI_IMAGE, "img2img", "--prompt", "redraw the cover", "--image", str(product),
            "--image", str(style1), "--image", str(style2), "--identity-image", str(identity), "--output", str(out))
    assert THREE_PICTURE_LIMIT_ERROR not in r.stdout + r.stderr, r.stdout + r.stderr
    assert r.returncode == 0, r.stdout + r.stderr
    [call] = world.draw_calls()
    given = image_paths_given_to_agy(call)
    assert len(given) == 3 and given[0] == str(product) and given[2] == str(identity)
    assert call["sizes"][1][1] == 200 and 300 <= call["sizes"][1][0] <= 330
    assert list((world.tmp / "agy-image-work").iterdir()) == []
