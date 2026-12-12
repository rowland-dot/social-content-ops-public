"""Issue 317: Google Flow (the owner's Ultra plan) is the third picture engine, IMG_PROVIDER=flow.

Seams (the issue's "Agreed seams", pictures only):
  - seam 2/3: generate_png() in skills/shared/scripts/codex_image.py with the Flow helper (flow_image.draw) and the
    Google helper (google_image.draw) swapped for recorders; nothing real is started;
  - seam 4: the engine table, the IMG_PROVIDER normaliser, the "no engine set" messages, the readiness check and
    what Easel is told each run;
  - the caller side of the Flow helper (flow_image.draw / check), with a fake Windows Python on the path.
Expected values are literals; the codex and google routes keep their own tests (test_google_image_route.py,
test_picture_engine_named_from_setting.py), which are not edited.
"""
from __future__ import annotations

import io
import json
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from easel.harnesses.base import RunRequest
from easel.harnesses.workspace import harness_instructions

REPO = Path(__file__).resolve().parents[1]
SHARED = REPO / "skills/shared/scripts"
AI_IMAGE = SHARED / "ai_image.py"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
LIMIT_REPLY = "You've reached the daily limit for Nano Banana 3. It resets 24 hours after your first generation."


def picture_bytes(width: int, height: int, fmt: str) -> bytes:
    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (width, height), (10, 120, 200)).save(out, format=fmt)
    return out.getvalue()


def png_file(path: Path, width: int = 8, height: int = 8) -> str:
    path.write_bytes(picture_bytes(width, height, "PNG"))
    return str(path)


class Seen:
    """What the two recorders saw, and what each one hands back next."""

    def __init__(self):
        self.flow_calls: list[dict] = []
        self.google_calls: list[dict] = []
        self.flow_next = None
        self.google_next = None


@pytest.fixture
def flow(tmp_path, monkeypatch):
    """codex_image under IMG_PROVIDER=flow, with Flow's and Google's drawing steps swapped for recorders and any
    start of Codex turned into a failure."""
    monkeypatch.syspath_prepend(str(SHARED))
    import codex_image
    import flow_image
    import google_image

    monkeypatch.setenv("IMG_PROVIDER", "flow")
    monkeypatch.setenv("EASEL_AGY_WORKDIR", str(tmp_path / "agy-work"))
    seen = Seen()
    seen.flow_next = flow_image.FlowPicture(picture_bytes(1024, 1024, "WEBP"), "Nano Banana 3", 10050, 10050)
    seen.google_next = picture_bytes(864, 1152, "JPEG")

    def flow_draw(prompt, images, *, timeout=900):
        seen.flow_calls.append({"prompt": prompt, "images": list(images)})
        if isinstance(seen.flow_next, Exception):
            raise seen.flow_next
        return seen.flow_next

    def google_draw(prompt, images, *, ratio=None, timeout=900):
        seen.google_calls.append({"prompt": prompt, "images": list(images), "ratio": ratio})
        if isinstance(seen.google_next, Exception):
            raise seen.google_next
        return seen.google_next

    def no_codex():
        raise AssertionError("Codex was started")

    monkeypatch.setattr(flow_image, "draw", flow_draw)
    monkeypatch.setattr(google_image, "draw", google_draw)
    monkeypatch.setattr(codex_image, "find_codex", no_codex)
    seen.codex_image, seen.flow_image, seen.google_image = codex_image, flow_image, google_image
    return seen


# ---- seam 4: the engine table, the normaliser, the messages --------------------------------------------

def test_flow_is_a_third_value_of_the_setting(flow, monkeypatch):
    codex_image = flow.codex_image
    assert codex_image.PROVIDERS == ("codex", "google", "flow")
    assert codex_image.normalise(" Flow ") == "flow"
    assert codex_image.normalise("openai") is None
    assert codex_image.enabled() is True
    facts = codex_image.engine()
    assert "Google Flow" in facts["name"] and "Nano Banana 3" in facts["name"]
    assert facts["tool"] == "Nano Banana 3"
    assert codex_image.progress_line(2).startswith("[flow] 经 Google Flow")


def test_the_no_engine_message_names_three_values_and_still_no_key(flow):
    text = flow.codex_image.CODEX_ONLY_MESSAGE
    for setting in ("IMG_PROVIDER=codex", "IMG_PROVIDER=google", "IMG_PROVIDER=flow"):
        assert setting in text, text
    for hint in ("IMG_API_KEY", "IMG_BASE_URL", "OPENAI_API_KEY", "apimart"):
        assert hint not in text
    told = flow.codex_image.instruction_sentence(None)
    assert "IMG_PROVIDER=flow" in told and "IMG_PROVIDER=google" in told and "IMG_PROVIDER=codex" in told


def run_check(tmp_path, value):
    """`ai_image.py check` with an empty PATH, so no Windows Python, codex or agy can be found."""
    (tmp_path / "empty-bin").mkdir(exist_ok=True)
    env = {"PATH": str(tmp_path / "empty-bin"), "HOME": str(tmp_path), "IMG_PROVIDER": value}
    return subprocess.run([sys.executable, str(AI_IMAGE), "check"], env=env, cwd=tmp_path,
                          capture_output=True, text=True, timeout=60)


def test_check_with_no_setting_names_all_three_values(tmp_path):
    done = run_check(tmp_path, "")
    assert done.returncode == 2
    for setting in ("IMG_PROVIDER=codex", "IMG_PROVIDER=google", "IMG_PROVIDER=flow"):
        assert setting in done.stdout, done.stdout


def test_check_under_flow_names_the_engine_and_is_not_ready_without_the_windows_helper(tmp_path):
    done = run_check(tmp_path, "flow")
    assert done.returncode == 2, done.stdout + done.stderr
    assert "出图引擎：Nano Banana 3（Google Flow" in done.stdout
    assert "provider = flow" in done.stdout and "[缺失]" in done.stdout


def test_check_under_flow_is_ready_when_the_helper_says_so(flow, monkeypatch, capsys):
    monkeypatch.setattr(flow.flow_image, "check", lambda: (True, "flow = ready"))
    import ai_image

    with pytest.raises(SystemExit) as stopped:
        ai_image.cmd_check(None)
    assert stopped.value.code == 0
    out = capsys.readouterr().out
    assert "[已就绪] flow = ready" in out and "provider = flow" in out


def told(tmp_path, **env) -> str:
    source = tmp_path / "agents" / "workspace"
    source.mkdir(parents=True, exist_ok=True)
    (source / "AGENTS.md").write_text("共享业务规则", encoding="utf-8")
    return harness_instructions(RunRequest("hello", tmp_path, env))


def test_the_run_instructions_name_flow_under_flow(tmp_path):
    text = told(tmp_path, IMG_PROVIDER="flow")
    assert "出图引擎：Nano Banana 3（Google Flow" in text and "同一套图不混用两个引擎" in text
    assert "Codex（ChatGPT" not in text


# ---- seam 2: the same prompt and pictures reach Flow, a full-size picture comes back as PNG -----------------

def test_flow_gets_the_pictures_in_codexs_order_and_the_png_comes_back_the_same_size(flow, tmp_path):
    product, style, identity = (png_file(tmp_path / f"{n}.png") for n in ("product", "style", "identity"))
    png = flow.codex_image.generate_png("make it blue", images=[product, style], identity=identity, ratio="1:1")
    assert png.startswith(PNG_SIGNATURE)
    from PIL import Image

    assert Image.open(io.BytesIO(png)).size == (1024, 1024)
    [call] = flow.flow_calls
    assert call["images"] == [product, style, identity]
    assert call["prompt"].startswith(
        "With Nano Banana 3, make one new image from the attached images: make it blue\n"
        "Attached images, in the order given: "
        "Image 1 is the product: keep its shape, colours and printed label exactly. "
        "Image 2 is a style reference: ")
    assert "Image 3 is the identity reference" in call["prompt"]
    assert call["prompt"].rstrip().endswith("Aspect ratio: 1:1.")
    assert "image_gen" not in call["prompt"] and "generate_image" not in call["prompt"]
    assert flow.google_calls == []


def test_flow_text_only_prompt_has_no_picture_lines(flow):
    flow.codex_image.generate_png("a red circle", ratio="3:4")
    [call] = flow.flow_calls
    assert call["images"] == []
    assert call["prompt"] == "With Nano Banana 3, generate exactly one image: a red circle\nAspect ratio: 3:4."


def test_the_checks_before_drawing_still_run_under_flow(flow, tmp_path):
    pics = [png_file(tmp_path / f"{n}.png") for n in "abcd"]
    with pytest.raises(flow.codex_image.CodexImageError) as stopped:
        flow.codex_image.generate_png("x", images=pics)
    assert "Nano Banana 3 edit takes at most 3 product and style images" in str(stopped.value)
    assert flow.flow_calls == [] and flow.google_calls == []


def test_a_preview_sized_picture_from_flow_is_refused_and_not_returned(flow):
    flow.flow_next = flow.flow_image.FlowPicture(picture_bytes(512, 512, "WEBP"), "Nano Banana 3", 10050, 10050)
    with pytest.raises(flow.codex_image.CodexImageError) as stopped:
        flow.codex_image.generate_png("x")
    assert "512x512" in str(stopped.value) and "preview" in str(stopped.value)
    assert flow.google_calls == []


def test_the_progress_after_a_flow_picture_names_flow_and_the_balance_before_and_after(flow, capsys):
    flow.codex_image.generate_png("x")
    err = capsys.readouterr().err
    assert "[flow] Google Flow（Nano Banana 3）画出了这一张" in err
    assert "10,050" in err


# ---- seam 3: the daily limit moves that one drawing to Google, and nothing else ----------------------------

def test_at_flows_daily_limit_that_one_drawing_goes_to_google_and_the_output_says_so(flow, tmp_path, capsys):
    product = png_file(tmp_path / "product.png")
    flow.flow_next = flow.flow_image.FlowDailyLimit(LIMIT_REPLY, "24 hours after your first generation")
    png = flow.codex_image.generate_png("make it blue", images=[product], ratio="1:1")
    assert png.startswith(PNG_SIGNATURE)
    [call] = flow.google_calls
    assert call["images"] == [product]
    assert call["prompt"].startswith("Use your built-in generate_image tool to edit the attached image: make it blue")
    err = capsys.readouterr().err
    assert "Google AI Pro" in err and "24 hours after your first generation" in err
    assert "Flow" in err


def test_the_next_drawing_tries_flow_first_again(flow):
    flow.flow_next = flow.flow_image.FlowDailyLimit(LIMIT_REPLY, "tomorrow")
    flow.codex_image.generate_png("one")
    flow.flow_next = flow.flow_image.FlowPicture(picture_bytes(1024, 1024, "PNG"), "Nano Banana 3", 10050, 10050)
    flow.codex_image.generate_png("two")
    assert len(flow.flow_calls) == 2 and len(flow.google_calls) == 1


def test_when_both_are_used_up_it_stops_with_both_reset_times_and_never_starts_codex(flow):
    flow.flow_next = flow.flow_image.FlowDailyLimit(LIMIT_REPLY, "24 hours after your first generation")
    flow.google_next = flow.google_image.GoogleImageError("Google 额度用完了，重置时间：1h57m52s 之后 / after 1h57m52s")
    with pytest.raises(flow.codex_image.CodexImageError) as stopped:
        flow.codex_image.generate_png("x")
    text = str(stopped.value)
    assert "24 hours after your first generation" in text and "after 1h57m52s" in text
    assert len(flow.google_calls) == 1  # the fixture turns any start of Codex into a failure


def test_any_other_flow_stop_ends_the_drawing_without_asking_google(flow):
    flow.flow_next = flow.flow_image.FlowError("Flow 出现了人机验证（captcha），已停止。")
    with pytest.raises(flow.codex_image.CodexImageError, match="captcha"):
        flow.codex_image.generate_png("x")
    assert flow.google_calls == []


# ---- the caller side of the helper (flow_image.draw / check) with a fake Windows Python --------------------

FAKE_WINDOWS_PYTHON = r'''#!{python}
import json, sys
job = json.loads(sys.stdin.read())
with open({log!r}, "a", encoding="utf-8") as fh:
    fh.write(json.dumps({{"argv": sys.argv[1:], "job": job}}) + "\n")
print("noise before the answer")
print(json.dumps({reply}))
'''


@pytest.fixture
def windows_python(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(SHARED))
    import flow_image

    log = tmp_path / "helper-calls.jsonl"

    def install(reply: dict):
        exe = tmp_path / "fake-py"
        exe.write_text(FAKE_WINDOWS_PYTHON.format(python=sys.executable, log=str(log), reply=repr(reply)),
                       encoding="utf-8")
        exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
        monkeypatch.setenv("EASEL_FLOW_PYTHON", str(exe))

    install.calls = lambda: [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    install.flow_image = flow_image
    return install


def test_the_caller_sends_one_job_with_the_prompt_and_the_pictures_and_reads_the_answer(windows_python, tmp_path):
    import base64

    product = png_file(tmp_path / "product.png", 4, 4)
    windows_python({"status": "ok", "file_b64": base64.b64encode(b"BYTES").decode(), "model": "Nano Banana 3",
                    "balance_before": 10050, "balance_after": 10050})
    got = windows_python.flow_image.draw("the prompt", [product], timeout=77)
    assert (got.data, got.model, got.balance_before, got.balance_after) == (b"BYTES", "Nano Banana 3", 10050, 10050)
    [call] = windows_python.calls()
    job = call["job"]
    assert job["kind"] == "image" and job["prompt"] == "the prompt" and job["timeout"] == 77
    import hashlib
    digest = hashlib.sha256(Path(product).read_bytes()).hexdigest()[:8]
    assert [i["name"] for i in job["images"]] == [f"1-{digest}-product.png"]
    assert base64.b64decode(job["images"][0]["data_b64"]).startswith(PNG_SIGNATURE)


def test_an_upload_name_carries_the_photos_fingerprint_so_flow_can_reuse_it_only_for_the_same_photo(
        windows_python, tmp_path):
    windows_python({"status": "ok", "file_b64": "", "model": "Nano Banana 3"})
    (tmp_path / "a").mkdir(), (tmp_path / "b").mkdir()
    same_one = png_file(tmp_path / "a" / "pack.png", 4, 4)
    same_two = png_file(tmp_path / "b" / "pack.png", 4, 4)
    different = png_file(tmp_path / "pack.png", 6, 6)
    for photo in (same_one, same_two, different):
        windows_python.flow_image.draw("p", [photo])
    names = [call["job"]["images"][0]["name"] for call in windows_python.calls()]
    assert names[0] == names[1] and names[0] != names[2]


def test_the_caller_turns_the_daily_limit_answer_into_a_daily_limit_with_its_reset(windows_python):
    windows_python({"status": "daily_limit", "message": LIMIT_REPLY, "reset": "in 5 hours"})
    with pytest.raises(windows_python.flow_image.FlowDailyLimit) as limit:
        windows_python.flow_image.draw("p", [])
    assert limit.value.reset == "in 5 hours" and "daily limit" in str(limit.value)


def test_the_caller_turns_a_stop_answer_into_a_plain_flow_error(windows_python):
    windows_python({"status": "stopped", "message": "Flow 要求登录，已停止。"})
    with pytest.raises(windows_python.flow_image.FlowError, match="要求登录"):
        windows_python.flow_image.draw("p", [])


def test_the_caller_says_so_when_the_helper_gives_no_answer(windows_python, monkeypatch, tmp_path):
    exe = tmp_path / "fake-py"
    exe.write_text(f"#!{sys.executable}\nimport sys\nsys.stdin.read()\nprint('boom', file=sys.stderr)\nsys.exit(3)\n",
                   encoding="utf-8")
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("EASEL_FLOW_PYTHON", str(exe))
    with pytest.raises(windows_python.flow_image.FlowError, match="boom"):
        windows_python.flow_image.draw("p", [])


def test_a_crash_written_in_the_windows_encoding_is_still_a_plain_flow_error(windows_python, monkeypatch, tmp_path):
    exe = tmp_path / "fake-py"
    exe.write_text(f"#!{sys.executable}\nimport sys\nsys.stdin.read()\n"
                   "sys.stderr.buffer.write('页面超时 boom'.encode('gbk'))\nsys.exit(1)\n", encoding="utf-8")
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("EASEL_FLOW_PYTHON", str(exe))
    with pytest.raises(windows_python.flow_image.FlowError, match="boom"):
        windows_python.flow_image.draw("p", [])


def test_check_is_not_ready_without_a_windows_python(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(SHARED))
    import flow_image

    monkeypatch.delenv("EASEL_FLOW_PYTHON", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))
    ok, detail = flow_image.check()
    assert ok is False and "Windows" in detail and "Python" in detail
