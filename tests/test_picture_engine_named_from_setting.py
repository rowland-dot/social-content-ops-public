"""Issue 309: changing IMG_PROVIDER alone changes everything Easel reads or is told about the picture engine.

Seams (the issue's "Agreed seams"):
  - the engine facts beside provider() in skills/shared/scripts/codex_image.py (count, size and edit-limit messages);
  - `ai_image.py check` and the [engine] lines of skills/shared/scripts/ai_image.py;
  - harness_instructions() in easel/harnesses/workspace.py (what Easel is told each run);
  - a scan of every skill page and reference (skills/**/*.md).
Each test changes only the setting. The codex expectations are literals copied from the messages as they were
before this issue (they must not change); nothing here starts a real `codex` or `agy`.
"""
from __future__ import annotations

import io
import subprocess
import sys
from pathlib import Path

import pytest

from easel.harnesses.base import RunRequest
from easel.harnesses.workspace import harness_instructions

REPO = Path(__file__).resolve().parents[1]
SHARED = REPO / "skills/shared/scripts"
AI_IMAGE = SHARED / "ai_image.py"


@pytest.fixture
def engine(monkeypatch):
    """codex_image with IMG_PROVIDER set by the test: call engine("google"), engine("codex") or engine(None)."""
    monkeypatch.syspath_prepend(str(SHARED))
    import codex_image

    def choose(value):
        if value is None:
            monkeypatch.delenv("IMG_PROVIDER", raising=False)
        else:
            monkeypatch.setenv("IMG_PROVIDER", value)
        return codex_image

    return choose


def message(call) -> str:
    with pytest.raises(Exception) as caught:
        call()
    return str(caught.value)


# ---- the messages every route runs ---------------------------------------------------------------------

@pytest.mark.parametrize("value", [None, "codex"])
def test_codex_count_error_reads_exactly_as_before(engine, value):
    module = engine(value)
    assert message(lambda: module.require_count(5)) == (
        "Codex 订阅路线一次最多生成 4 张（每张要几分钟、几万 token 额度），收到 5。请分批。")


def test_google_count_error_names_nano_banana_and_gives_both_limits(engine):
    text = message(lambda: engine("google").require_count(5))
    assert "Nano Banana 3" in text and "一次最多生成 4 张" in text and "最多带 3 张图" in text and "收到 5" in text
    assert "Codex" not in text


@pytest.mark.parametrize("value", [None, "codex"])
def test_codex_edit_limit_errors_read_exactly_as_before(engine, value):
    module = engine(value)
    assert message(lambda: module.single_identity(["a", "b"])) == (
        "身份参考图最多 1 张，收到 2 张。 Codex edit takes at most 1 identity image.")
    assert message(lambda: module.single_base(["a", "b"])) == (
        "底图最多 1 张，收到 2 张。 Codex edit takes at most 1 base image.")
    assert message(lambda: module.single_start(["a", "b"])) == (
        "起点图最多 1 张，收到 2 张。 Codex edit takes at most 1 starting image.")
    assert message(lambda: module.single_states(["a", "b", "c"])) == (
        "状态参考图最多 2 张，收到 3 张。 Codex edit takes at most 2 state images.")
    assert message(lambda: module.single_hands(["a", "b", "c"])) == (
        "手参考图最多 2 张，收到 3 张。 Codex edit takes at most 2 hand images.")


def test_google_edit_limit_errors_name_nano_banana_not_codex(engine):
    module = engine("google")
    calls = [lambda: module.single_identity(["a", "b"]), lambda: module.single_base(["a", "b"]),
             lambda: module.single_start(["a", "b"]), lambda: module.single_states(["a", "b", "c"]),
             lambda: module.single_hands(["a", "b", "c"])]
    for call in calls:
        text = message(call)
        assert "Nano Banana 3 edit takes at most" in text and "Codex" not in text, text


def test_too_many_pictures_for_one_edit_names_the_engine_from_the_setting(engine):
    codex = message(lambda: engine("codex").generate_png("x", images=["a", "b", "c", "d"]))
    assert codex.endswith(" Codex edit takes at most 3 product and style images, at most 4 with an identity image, "
                          "at most 5 with a base image as well.")
    google = message(lambda: engine("google").generate_png("x", images=["a", "b", "c", "d"]))
    assert "Nano Banana 3 edit takes at most 3 product and style images" in google and "Codex" not in google


def _png(width: int, height: int) -> bytes:
    from PIL import Image
    out = io.BytesIO()
    Image.new("RGB", (width, height), "white").save(out, format="PNG")
    return out.getvalue()


def test_size_error_names_the_engine_that_drew_the_picture(engine):
    pytest.importorskip("PIL")
    codex = message(lambda: engine("codex").fit_to_size(_png(100, 100), 200, 100))
    assert codex == ("Codex 返回的图是 100x100，和要求的 200x100 比例差太多，"
                     "硬裁会丢内容，没有保存。请重新生成，或把 --size 改成比例（如 9:16）。")
    google = message(lambda: engine("google").fit_to_size(_png(100, 100), 200, 100))
    assert google.startswith("Nano Banana 3 返回的图是 100x100，和要求的 200x100 比例差太多") and "Codex" not in google


def test_progress_line_reads_as_before_for_both_settings(engine):
    assert engine("codex").progress_line(2) == "[codex] 经 Codex 订阅出图，共 2 张（每张约 1~3 分钟）..."
    assert engine("google").progress_line(2) == (
        "[google] 经 Google AI Pro 订阅（Nano Banana 3）出图，共 2 张（每张约 40 秒）...")


# ---- ai_image.py check ---------------------------------------------------------------------------------

def run_check(tmp_path, value):
    """`ai_image.py check` with an empty PATH, so neither codex nor agy can be found or started."""
    env = {"PATH": str(tmp_path / "empty-bin"), "HOME": str(tmp_path), "IMG_PROVIDER": value}
    (tmp_path / "empty-bin").mkdir(exist_ok=True)
    return subprocess.run([sys.executable, str(AI_IMAGE), "check"], env=env, cwd=tmp_path,
                          capture_output=True, text=True, timeout=60)


def test_check_prints_the_engine_name_and_limits_from_the_setting_alone(tmp_path):
    codex = run_check(tmp_path, "codex").stdout
    google = run_check(tmp_path, "google").stdout
    assert "出图引擎：Codex（ChatGPT 订阅）" in codex and "Nano Banana" not in codex
    assert "一次最多出 4 张" in codex and "商品图加风格参考共最多 3 张（带帖子自己的图时不限）" in codex
    assert "状态参考、手参考各最多 2 张" in codex
    assert "出图引擎：Nano Banana 3（Google AI Pro 订阅）" in google and "Codex（ChatGPT" not in google
    assert "一次最多出 4 张" in google and "最多带 3 张图" in google
    assert "  provider = codex（ChatGPT 订阅；不需要 IMG_API_KEY，不按次计费）" in codex
    assert "  provider = google（Google AI Pro 订阅，Nano Banana 3；不需要 key，不按次计费）" in google


@pytest.mark.parametrize("value", ["codex", "google"])
def test_the_post_picture_lines_are_tagged_with_the_engine_from_the_setting(engine, monkeypatch, tmp_path, capsys, value):
    module = engine(value)
    import ai_image
    monkeypatch.setattr(module, "generate_png", lambda *a, **k: b"png")
    args = ai_image.parse_args(["text2img", "--prompt", "x", "--output", str(tmp_path / "a.png"),
                                "--post-image", f"{tmp_path / 'ref.png'}::take the light"])
    ai_image._codex_generate(args, "x", None)
    lines = [l for l in capsys.readouterr().err.splitlines() if "帖子参考图 1" in l]
    assert len(lines) == 1 and lines[0].startswith(f"[{value}] 帖子参考图 1")


# ---- what Easel is told on every run -------------------------------------------------------------------

def told(tmp_path, **env) -> str:
    source = tmp_path / "agents" / "workspace"
    source.mkdir(parents=True, exist_ok=True)
    (source / "AGENTS.md").write_text("共享业务规则", encoding="utf-8")
    return harness_instructions(RunRequest("hello", tmp_path, env))


def test_the_run_instructions_name_codex_under_codex(tmp_path):
    text = told(tmp_path, IMG_PROVIDER="codex")
    assert "出图引擎：Codex（ChatGPT 订阅）" in text and "一次最多出 4 张" in text and "同一套图不混用两个引擎" in text
    assert "Nano Banana" not in text


def test_the_run_instructions_name_nano_banana_under_google(tmp_path):
    text = told(tmp_path, IMG_PROVIDER="google")
    assert "出图引擎：Nano Banana 3（Google AI Pro 订阅）" in text and "最多带 3 张图" in text
    assert "同一套图不混用两个引擎" in text and "Codex（ChatGPT" not in text


@pytest.mark.parametrize("env", [{}, {"IMG_PROVIDER": ""}, {"IMG_PROVIDER": "openai"}])
def test_the_run_instructions_say_pictures_are_off_without_a_valid_setting(tmp_path, env):
    text = told(tmp_path, **env)
    assert "出图引擎：项目设置里没有 IMG_PROVIDER，所以这次不出图" in text
    assert "Nano Banana" not in text and "Codex（ChatGPT" not in text


def test_only_the_engine_sentence_differs_between_settings(tmp_path):
    a, b = told(tmp_path, IMG_PROVIDER="codex"), told(tmp_path, IMG_PROVIDER="google")
    assert a != b
    start = a.index("出图引擎：")
    assert a[:start] == b[:start]


# ---- the skill pages ----------------------------------------------------------------------------------

PAGES = sorted(p for p in (REPO / "skills").rglob("*.md") if "archive" not in p.parts)
ONLY_THIS_ENGINE = ["只走 Codex", "只通过 Codex", "只用 Codex", "要有 `IMG_PROVIDER=codex`", "Codex 订阅路线"]
SETTING_VALUES = ("IMG_PROVIDER=codex", "IMG_PROVIDER=google")


def line_problems(line: str) -> list[str]:
    problems = []
    if sum(value in line for value in SETTING_VALUES) == 1:
        problems.append("names one value of the setting without the other")
    problems += [f"says {phrase!r}: the picture engine comes from the setting"
                 for phrase in ONLY_THIS_ENGINE if phrase in line]
    if "出图引擎（issue 306）" in line:
        problems.append("still carries the issue 306 note")
    return problems


def test_no_skill_page_names_one_engine_as_the_only_route_or_one_value_of_the_setting():
    problems = [f"{path.relative_to(REPO).as_posix()}:{number} {problem}"
                for path in PAGES
                for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
                for problem in line_problems(line)]
    assert not problems, "\n".join(problems)


def test_the_guard_catches_the_old_wording():
    assert any("one value" in p for p in line_problems("项目根 `.env` 里要有 `IMG_PROVIDER=codex`"))
    for phrase in ("只走 Codex", "只通过 Codex", "要有 `IMG_PROVIDER=codex`"):
        assert any(phrase in p for p in line_problems(f"出图{phrase}（ChatGPT 订阅）")), phrase
    assert line_problems("`IMG_PROVIDER=codex` 或 `IMG_PROVIDER=google`") == []


# ---- the other scripts that name the engine --------------------------------------------------------------

ECOM = REPO / "skills/builtin/ecom-details-image/scripts/generate_image.py"


@pytest.mark.parametrize(("value", "expected"), [
    ("codex", "Codex 订阅路线只产出 PNG，请去掉 --format 或用 --format png。"),
    ("google", "Google AI Pro 订阅路线（Nano Banana 3）只产出 PNG，请去掉 --format 或用 --format png。"),
])
def test_the_product_detail_script_names_the_engine_when_a_format_other_than_png_is_asked(tmp_path, value, expected):
    env = {"PATH": str(tmp_path), "HOME": str(tmp_path), "IMG_PROVIDER": value}
    done = subprocess.run([sys.executable, str(ECOM), "--prompt", "x", "--format", "jpeg",
                           "--output-dir", str(tmp_path / "out")], env=env, cwd=tmp_path,
                          capture_output=True, text=True, timeout=60)
    assert expected in done.stderr, done.stderr
