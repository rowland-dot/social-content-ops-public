"""Easel's output folder is found in one place (issue 137, phase 1).

Seam: `outputs_dir()` in `skills/shared/scripts/private_work.py`. With the private `work/` folder present the
output folder is `work/outputs`; without it (a public copy) it is `outputs` under the project root. Every
engine, web app and skill-script path that names that folder asks it.

Every test runs against a throwaway project root. None reads or writes this machine's real `outputs/` or
`work/` folder. Expected values are literals built from the throwaway root.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SHARED = REPO / "skills" / "shared" / "scripts"


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(path.parent))
    return module


pw = load("private_work_for_outputs_dir", SHARED / "private_work.py")


@pytest.fixture
def with_work(tmp_path):
    root = tmp_path / "with-work"
    (root / "work").mkdir(parents=True)
    return root


@pytest.fixture
def without_work(tmp_path):
    root = tmp_path / "without-work"
    root.mkdir()
    return root


# ---- the one resolver -------------------------------------------------------------------------

def test_with_the_work_folder_present_outputs_live_in_work_outputs(with_work):
    assert pw.outputs_dir(with_work) == with_work / "work" / "outputs"


def test_without_the_work_folder_outputs_live_under_the_project_root(without_work):
    assert pw.outputs_dir(without_work) == without_work / "outputs"


def test_the_work_folder_decides_even_before_work_outputs_exists(with_work):
    assert not (with_work / "work" / "outputs").exists()
    assert pw.outputs_dir(with_work) == with_work / "work" / "outputs"


def test_asking_for_the_folder_creates_nothing(with_work, without_work):
    pw.outputs_dir(with_work)
    pw.outputs_dir(without_work)
    assert not (with_work / "work" / "outputs").exists()
    assert not (without_work / "outputs").exists()


# ---- engine ----------------------------------------------------------------------------------

@pytest.mark.parametrize("case,expected", [("with_work", "work/outputs"), ("without_work", "outputs")])
def test_first_run_setting_is_saved_in_the_resolved_folder(request, monkeypatch, case, expected):
    from easel import installation

    monkeypatch.delenv("EASEL_AGENT_RUNTIME", raising=False)
    root = request.getfixturevalue(case)
    assert installation.initialize_runtime(root, "api") == "api"
    saved = root / expected / "_harness" / "config.json"
    assert json.loads(saved.read_text(encoding="utf-8"))["runtime"] == "api"
    other = root / ("outputs" if expected == "work/outputs" else "work/outputs")
    assert not other.exists()


@pytest.mark.parametrize("case,expected", [("with_work", "work/outputs"), ("without_work", "outputs")])
def test_agents_are_told_the_resolved_folder_and_that_outputs_means_it(request, case, expected):
    from easel.harnesses.base import RunRequest
    from easel.harnesses.workspace import harness_instructions

    root = request.getfixturevalue(case).resolve()
    text = harness_instructions(RunRequest("hi", root, {"EASEL_AGENT_RUNTIME": "claude"}))
    folder = str(root / expected)
    assert f"产物保存到 {folder}" in text
    assert f"相对路径 outputs/ 一律指 {folder}/" in text


@pytest.mark.parametrize("case,expected", [("with_work", "work/outputs"), ("without_work", "outputs")])
def test_the_generic_acp_setting_file_is_read_from_the_resolved_folder(request, case, expected):
    from easel.harnesses import commands

    root = request.getfixturevalue(case)
    config = root / expected / "_harness" / "acp.json"
    config.parent.mkdir(parents=True)
    config.write_text(json.dumps({"command": [sys.executable, "agent.py"]}), encoding="utf-8")
    assert commands.acp_command(root) == (sys.executable, "agent.py")


# ---- skill scripts (their root comes from EASEL_ROOT, so a throwaway root reaches them) ---------

@pytest.mark.parametrize("case,expected", [("with_work", "work/outputs"), ("without_work", "outputs")])
def test_the_outputs_layout_checker_uses_the_resolved_folder(request, monkeypatch, case, expected):
    root = request.getfixturevalue(case).resolve()
    monkeypatch.setenv("EASEL_ROOT", str(root))
    output_paths = load("output_paths_for_outputs_dir", SHARED / "output_paths.py")
    folder = root / expected
    assert output_paths.OUTPUTS_DIR == folder
    # a skill document says outputs/...; the checker maps it to the real folder
    assert output_paths.validate_output_path("outputs/Acme/post.md") == folder / "Acme" / "post.md"
    assert output_paths.validate_output_path(folder / "Acme" / "post.md") == folder / "Acme" / "post.md"
    with pytest.raises(output_paths.OutputPathError):
        output_paths.validate_output_path(root / "somewhere-else" / "Acme" / "post.md")


def test_the_checker_finds_the_project_root_through_a_work_outputs_link(tmp_path, monkeypatch):
    # the OpenClaw workspace links outputs/ to the project's real output folder
    project = tmp_path / "project"
    (project / "work" / "outputs").mkdir(parents=True)
    workspace = tmp_path / "workspace"
    (workspace / "shared" / "scripts").mkdir(parents=True)
    (workspace / "outputs").symlink_to(project / "work" / "outputs", target_is_directory=True)
    copy = workspace / "shared" / "scripts"
    for name in ("output_paths.py", "private_work.py"):
        (copy / name).write_text((SHARED / name).read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.delenv("EASEL_ROOT", raising=False)
    module = load("output_paths_in_workspace_copy", copy / "output_paths.py")
    assert module.PROJECT_ROOT == project.resolve()
    assert module.OUTPUTS_DIR == project.resolve() / "work" / "outputs"


@pytest.mark.parametrize("case,expected", [("with_work", "work/outputs"), ("without_work", "outputs")])
def test_the_step_manifest_script_uses_the_resolved_folder(request, monkeypatch, case, expected):
    root = request.getfixturevalue(case)
    monkeypatch.setenv("EASEL_ROOT", str(root))
    manifest = load("manifest_for_outputs_dir", SHARED / "manifest.py")
    assert manifest.OUTPUTS_DIR == root / expected


@pytest.mark.parametrize("case,expected", [("with_work", "work/outputs"), ("without_work", "outputs")])
def test_the_publish_log_script_keeps_its_data_in_the_resolved_folder(request, monkeypatch, case, expected):
    root = request.getfixturevalue(case)
    monkeypatch.setenv("EASEL_ROOT", str(root))
    log = load("publish_log_for_outputs_dir", REPO / "skills/builtin/skill-publish-log/scripts/log.py")
    assert log.DEFAULT_DATA == root / expected / "_analytics" / "publish-log.json"


# ---- no file builds the folder by hand --------------------------------------------------------

CODE_ROOTS = ("easel", "web", "scripts", "skills", "ops", "agents")
SKIPPED_FOLDERS = {"node_modules", "dist", "tests", "__pycache__", "openclaw", "models", ".venv"}
# `outputs` directly after one of these is a hand-built path or a default that names the folder
BUILT_BY_HAND = re.compile(r"""(?:/\s*|=\s*|\(\s*|joinpath\(\s*)f?["']outputs(?:["'](?!\s*,\s*\))|/)""")


def code_files():
    for top in CODE_ROOTS:
        for folder, names, files in os.walk(REPO / top):
            names[:] = [name for name in names if name not in SKIPPED_FOLDERS]  # never walk the big folders
            for file in files:
                if not file.endswith(".py") or file.startswith("test_") or file.endswith(".test.py"):
                    continue
                if file in ("private_work.py", "conftest.py"):
                    continue
                yield Path(folder) / file


def test_no_code_file_builds_the_output_folder_by_hand():
    offenders = []
    for path in code_files():
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            if BUILT_BY_HAND.search(line):
                offenders.append(f"{path.relative_to(REPO).as_posix()}:{number}: {line.strip()[:110]}")
    assert offenders == [], "\n" + "\n".join(offenders)


# ---- the skill-backups folder (issue 137, part 3) ---------------------------------------------

def test_with_the_work_folder_present_skill_backups_live_in_work_archive(with_work):
    assert pw.skill_backups_dir(with_work) == with_work / "work" / "archive" / "skill-backups"


def test_without_the_work_folder_skill_backups_live_under_the_project_archive(without_work):
    assert pw.skill_backups_dir(without_work) == without_work / "archive" / "skill-backups"
