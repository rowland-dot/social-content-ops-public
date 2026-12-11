"""Each Easel run is given, and told about, only its own brand's mapped profile folder (issue 229).

``EASEL_PROFILE_DIRS`` maps profile names to folders outside Easel. Two made-up brands,
``northwind`` and ``contoso``, are mapped to temporary folders; a run chooses one of them.
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "web"))

from easel.harnesses.base import RunRequest  # noqa: E402
from easel.harnesses.workspace import harness_instructions  # noqa: E402


@pytest.fixture
def brands(tmp_path):
    """Both brands mapped, their folders existing; returns (root, northwind folder, contoso folder, env)."""
    root = tmp_path / "project"
    (root / "agents" / "workspace").mkdir(parents=True)
    (root / "agents" / "workspace" / "AGENTS.md").write_text("共享业务规则", encoding="utf-8")
    northwind, contoso = tmp_path / "kb-northwind", tmp_path / "kb-contoso"
    northwind.mkdir()
    contoso.mkdir()
    env = {"EASEL_PROFILE_DIRS": f"northwind={northwind};contoso={contoso}"}
    return root, northwind, contoso, env


def test_instructions_name_only_the_chosen_brand_and_its_folder(brands):
    root, northwind, contoso, env = brands
    text = harness_instructions(RunRequest("hello", root, env, profile="northwind"))
    assert str(northwind) in text
    assert "contoso" not in text
    assert str(contoso) not in text


def test_instructions_name_no_mapped_folder_without_a_chosen_brand(brands):
    root, northwind, contoso, env = brands
    for profile in ("", "elsewhere", "../northwind"):
        text = harness_instructions(RunRequest("hello", root, env, profile=profile))
        assert "northwind" not in text and "contoso" not in text
        assert "profiles/<画像>/" not in text


def test_instructions_name_nothing_when_the_chosen_brands_folder_is_missing(brands):
    root, northwind, contoso, env = brands
    northwind.rmdir()
    text = harness_instructions(RunRequest("hello", root, env, profile="northwind"))
    assert "northwind" not in text and "contoso" not in text


# --- automatic approval of Codex file changes ----------------------------------------------

from easel.harnesses.permissions import can_auto_approve  # noqa: E402

FILE_CHANGE = "item/fileChange/requestApproval"


def test_auto_approval_accepts_the_chosen_brands_folder_and_refuses_the_other(brands):
    root, northwind, contoso, env = brands
    request = RunRequest("", root, env, codex_auto_approve=True, profile="northwind")
    assert can_auto_approve(FILE_CHANGE, {"grantRoot": str(northwind / "memory.md")}, request)
    assert not can_auto_approve(FILE_CHANGE, {"grantRoot": str(contoso)}, request)
    assert not can_auto_approve(FILE_CHANGE, {"grantRoot": str(contoso / "memory.md")}, request)


def test_auto_approval_accepts_no_mapped_folder_without_a_chosen_brand(brands):
    root, northwind, contoso, env = brands
    for profile in ("", "elsewhere"):
        request = RunRequest("", root, env, codex_auto_approve=True, profile=profile)
        assert not can_auto_approve(FILE_CHANGE, {"grantRoot": str(northwind)}, request)
        assert can_auto_approve(FILE_CHANGE, {"grantRoot": str(root / "outputs")}, request)


# --- Codex writable roots ------------------------------------------------------------------

import asyncio  # noqa: E402

from easel.harnesses.codex import CodexAdapter  # noqa: E402


def codex_roots(request, monkeypatch):
    sent: list[tuple[str, dict]] = []

    class FakeRpc:
        initialized = True
        native_id = "thread-1"
        notify = None

        async def call(self, method, params, timeout=None):
            sent.append((method, params))
            if method == "turn/start":
                raise RuntimeError("stop after turn/start")
            return {"thread": {"id": "thread-1"}}

        async def send(self, message):
            pass

    class FakeConnection:
        async def __aenter__(self):
            return FakeRpc()

        async def __aexit__(self, *exc):
            return False

    import easel.harnesses.codex as codex_module
    monkeypatch.setattr(codex_module, "connection", lambda *a, **k: FakeConnection())
    with pytest.raises(RuntimeError, match="stop after turn/start"):
        asyncio.run(CodexAdapter().run(request, lambda *a: None, None, lambda identifier: None))
    return next(params for method, params in sent if method == "turn/start")["sandboxPolicy"]["writableRoots"]


def test_codex_writable_roots_are_the_project_root_and_the_chosen_brands_folder(brands, monkeypatch):
    root, northwind, contoso, env = brands
    request = RunRequest("hello", root, env, sandbox="workspace-write",
                         command=(sys.executable, "-c", "pass"), profile="northwind")
    assert codex_roots(request, monkeypatch) == [str(root), str(northwind)]


def test_codex_writable_roots_hold_no_mapped_folder_without_a_chosen_brand(brands, monkeypatch):
    root, northwind, contoso, env = brands
    request = RunRequest("hello", root, env, sandbox="workspace-write",
                         command=(sys.executable, "-c", "pass"))
    assert codex_roots(request, monkeypatch) == [str(root)]


# --- Claude Code: added directories and the write allowance --------------------------------

import json  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
from test_claude_harness import claude_request, control_response, launch, run_claude  # noqa: E402


async def deny(questions):
    return {questions[0]["questionId"]: ["拒绝"]}


def test_claude_adds_only_the_chosen_brands_folder_and_allows_writes_only_there(brands, tmp_path):
    root, northwind, contoso, env = brands
    for target, folder in (("own", northwind), ("other", contoso)):
        work = tmp_path / target
        work.mkdir()
        request = replace(
            claude_request(work, "write", sandbox="workspace-write", **env,
                           FAKE_CLAUDE_PATH=str(folder / "memory.md")),
            profile="northwind", claude_auto_approve=False)
        run_claude(request, deny)
        argv = launch(work)["argv"]
        added = argv[argv.index("--add-dir") + 1:] if "--add-dir" in argv else []
        assert str(northwind) in added and str(contoso) not in added
        assert control_response(work)["behavior"] == ("allow" if target == "own" else "deny")


def test_claude_adds_no_mapped_folder_without_a_chosen_brand(brands, tmp_path):
    root, northwind, contoso, env = brands
    run_claude(claude_request(tmp_path, "write", sandbox="workspace-write", **env,
                              FAKE_CLAUDE_PATH=str(northwind / "memory.md")))
    assert "--add-dir" not in launch(tmp_path)["argv"]


# --- the profile chosen for a run reaches the run request ----------------------------------

from fastapi.testclient import TestClient  # noqa: E402

import web.app as web  # noqa: E402
from easel import harnesses  # noqa: E402
from easel.harnesses import store  # noqa: E402


@pytest.fixture
def web_runs(brands, tmp_path, monkeypatch):
    """The web app on a temporary project with both brands mapped; a fake engine records each RunRequest."""
    root, northwind, contoso, env = brands
    monkeypatch.setenv("EASEL_PROFILE_DIRS", env["EASEL_PROFILE_DIRS"])
    monkeypatch.delenv("EASEL_AGENT_RUNTIME", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("", encoding="utf-8")
    monkeypatch.setattr(web, "ENV_FILE", env_file)
    monkeypatch.setattr(web, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(web, "SESSIONS_DIR", tmp_path / "sessions")
    monkeypatch.setattr(web, "OUTPUTS_DIR", tmp_path / "outputs")
    for name in ("_session_locks", "_RUNNING_CHAT", "_HARNESS_QUESTIONS"):
        monkeypatch.setattr(web, name, {})
    for name in ("_BG_TASKS", "_DIRECT_CHAT_TASKS", "_HARNESS_TASKS", "_STOPPED_CHAT"):
        monkeypatch.setattr(web, name, set())
    monkeypatch.setattr(web.harnesses, "describe", lambda runtime: {
        "id": runtime, "label": runtime, "protocol": "test", "install_hint": "install", "installed": True})
    store.write_json(web.OUTPUTS_DIR / "_harness" / "config.json",
                     {"runtime": "claude", "models": {}, "sandbox": "read-only"})
    monkeypatch.setattr(web, "find_skill", lambda name: "demo-skill")
    requests = []

    class Fake:
        async def run(self, request, emit, ask, bind):
            requests.append(request)
            emit("token", "ok")

    monkeypatch.setattr(web.harnesses, "adapter", lambda runtime: Fake())
    local = "http://127.0.0.1:7860"
    with TestClient(web.app, base_url=local, headers={"Origin": local}) as client:
        yield client, requests


def test_a_skill_run_with_a_mapped_profile_gives_the_run_that_profile(web_runs):
    client, requests = web_runs
    response = client.post("/api/skill", json={"skill": "demo-skill", "input": "x", "persona": "northwind"})
    assert response.status_code == 200
    assert [request.profile for request in requests] == ["northwind"]


def test_a_skill_run_without_a_profile_gives_the_run_none(web_runs):
    client, requests = web_runs
    assert client.post("/api/skill", json={"skill": "demo-skill", "input": "x"}).status_code == 200
    assert [request.profile for request in requests] == [""]


def test_a_streamed_chat_turn_gives_the_run_the_turns_profile(web_runs):
    client, requests = web_runs
    for turn, persona in (("t1", "northwind"), ("t2", "contoso")):
        response = client.post("/api/chat/stream", json={
            "message": "hello", "sessionId": "same", "turnId": turn, "persona": persona})
        assert response.status_code == 200
    assert [request.profile for request in requests] == ["northwind", "contoso"]


def test_a_non_streamed_chat_turn_gives_the_run_the_turns_profile(web_runs):
    client, requests = web_runs
    response = client.post("/api/chat", json={"message": "hello", "sessionId": "plain", "persona": "contoso"})
    assert response.status_code == 200
    assert [request.profile for request in requests] == ["contoso"]


def test_the_cli_chat_turn_gives_the_run_the_chosen_profile(brands, monkeypatch):
    root, northwind, contoso, env = brands
    requests = []

    class Fake:
        async def run(self, request, emit, ask, bind):
            requests.append(request)

    monkeypatch.setattr(harnesses, "adapter", lambda runtime: Fake())
    monkeypatch.setattr(harnesses, "settings", lambda outputs, env: {
        "runtime": "claude", "models": {}, "sandbox": "read-only",
        "codex_auto_approve": False, "claude_auto_approve": True})
    asyncio.run(harnesses.console_turn("hi", root, env, profile="northwind"))
    asyncio.run(harnesses.console_turn("hi", root, env))
    assert [request.profile for request in requests] == ["northwind", ""]
