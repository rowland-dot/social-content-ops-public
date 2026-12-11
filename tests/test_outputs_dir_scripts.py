"""The shell scripts that name Easel's output folder follow the same rule as the Python lookup (issue 137, phase 2a).

With the private `work/` folder present the output folder is `work/outputs`; without it, `outputs` under the
project root. Each test builds a throwaway project root, copies the script into it and runs it there, so the
script finds that root from its own location. Nothing here reads or writes this machine's real `outputs/` or
`work/` folder. Expected values are literals built from the throwaway root.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
posix_only = pytest.mark.skipif(os.name == "nt" or not shutil.which("bash"), reason="POSIX shell scripts")
LAYOUTS = [("with_work", "work/outputs"), ("without_work", "outputs")]


def project(tmp_path: Path, layout: str) -> Path:
    root = tmp_path / layout
    root.mkdir()
    if layout == "with_work":
        (root / "work").mkdir()
    return root


# ---- scripts/cleanup_outputs.sh -------------------------------------------------------------------

def cleanup_in(root: Path, *flags: str) -> subprocess.CompletedProcess:
    (root / "scripts").mkdir()
    shutil.copy(ROOT / "scripts" / "cleanup_outputs.sh", root / "scripts" / "cleanup_outputs.sh")
    return subprocess.run(["bash", str(root / "scripts" / "cleanup_outputs.sh"), *flags],
                          capture_output=True, text=True, timeout=30)


@posix_only
@pytest.mark.parametrize("layout,expected", LAYOUTS)
def test_cleanup_plan_names_the_test_picture_in_the_resolved_folder(tmp_path, layout, expected):
    root = project(tmp_path, layout)
    picture = root / expected / "card_preview_1.png"
    picture.parent.mkdir(parents=True)
    picture.write_bytes(b"x")
    result = cleanup_in(root)
    assert result.returncode == 0, result.stderr
    assert f"rm -f {picture}" in result.stdout
    assert picture.exists()  # a preview deletes nothing


@posix_only
@pytest.mark.parametrize("layout,expected", LAYOUTS)
def test_cleanup_removes_the_test_picture_from_the_resolved_folder_only(tmp_path, layout, expected):
    root = project(tmp_path, layout)
    inside = root / expected / "card_preview_1.png"
    # with work/ present, a picture in the old plain outputs/ is outside the output folder and is left alone
    old_place = root / "outputs" / "card_preview_2.png"
    for path in (inside, old_place) if layout == "with_work" else (inside,):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")
    result = cleanup_in(root, "--apply")
    assert result.returncode == 0, result.stderr
    assert not inside.exists()
    if layout == "with_work":
        assert old_place.exists()


# ---- agents/sync.sh --------------------------------------------------------------------------------

def sync_in(root: Path, workspace: Path) -> subprocess.CompletedProcess:
    (root / "agents").mkdir()
    shutil.copy(ROOT / "agents" / "sync.sh", root / "agents" / "sync.sh")
    shutil.copytree(ROOT / "agents" / "workspace", root / "agents" / "workspace")
    (root / "skills" / "builtin" / "demo-skill").mkdir(parents=True)
    (root / "skills" / "builtin" / "demo-skill" / "SKILL.md").write_text("demo", encoding="utf-8")
    (root / "skills" / "shared" / "scripts").mkdir(parents=True)
    (root / "profiles").mkdir()
    home = root.parent / (root.name + "-home")
    home.mkdir()
    env = {**os.environ, "HOME": str(home), "EASEL_OPENCLAW_WORKSPACE": str(workspace)}
    return subprocess.run(["bash", str(root / "agents" / "sync.sh")], env=env, cwd=root,
                          capture_output=True, text=True, timeout=60)


@posix_only
@pytest.mark.parametrize("layout,expected", LAYOUTS)
def test_sync_links_the_openclaw_workspace_to_the_resolved_folder_and_says_what_outputs_means(
        tmp_path, layout, expected):
    root = project(tmp_path, layout).resolve()
    workspace = tmp_path / ("ws-" + layout)
    result = sync_in(root, workspace)
    assert result.returncode == 0, result.stderr
    folder = root / expected
    assert (workspace / "outputs").readlink() == folder
    assert not folder.exists()  # linking creates nothing; the folder appears when Easel first writes
    agents = (workspace / "AGENTS.md").read_text(encoding="utf-8")
    assert f"产物保存到 {folder}。本文档与技能中的相对路径 outputs/ 一律指 {folder}/。" in agents
    context = (workspace / "CONTEXT.md").read_text(encoding="utf-8")
    assert f"产物输出到：{folder}/" in context


@posix_only
@pytest.mark.parametrize("layout,expected", LAYOUTS)
def test_sync_keeps_files_left_in_a_real_workspace_outputs_folder(tmp_path, layout, expected):
    root = project(tmp_path, layout).resolve()
    workspace = tmp_path / ("ws-" + layout)
    (workspace / "outputs" / "Acme").mkdir(parents=True)
    (workspace / "outputs" / "Acme" / "post.md").write_text("kept", encoding="utf-8")
    result = sync_in(root, workspace)
    assert result.returncode == 0, result.stderr
    assert (root / expected / "Acme" / "post.md").read_text(encoding="utf-8") == "kept"
    assert (workspace / "outputs").is_symlink()
