"""setup.sh 在 Windows 的 Git Bash / MSYS / Cygwin 里必须一开头就拒绝（issue 147）。

只切出脚本开头那段守卫来跑，绝不跑整个安装脚本：守卫一旦被删，整脚本会接着走进
真实的安装步骤。`uname` 用一个放在 PATH 最前面的假程序代替；它写明 `#!/bin/bash`，
不会在 PATH 上找到自己。
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SETUP_SH = PROJECT_ROOT / "setup.sh"

GUARD_START = "# ---- 0. 拒绝 Windows 的 Git Bash / MSYS / Cygwin ----"
GUARD_END = "# ---- 0. end ----"


def _bash_works() -> bool:
    try:
        p = subprocess.run(["bash", "-c", "echo ok"], capture_output=True, text=True,
                           timeout=30, errors="replace")
    except (OSError, subprocess.SubprocessError):
        return False
    return p.returncode == 0 and p.stdout.strip() == "ok"


# setup.sh 是 Linux/macOS 的安装路径；这些用例要通过 bash 跑脚本片段，Windows 上不跑。
needs_bash = pytest.mark.skipif(os.name == "nt" or not _bash_works(),
                                reason="setup.sh 用例只在 Linux/macOS（WSL）里跑")


def _guard_block() -> str:
    """按内容锚点切出守卫；找不到就返回空串（用例随后因行为不对而红，而不是因加载报错）。"""
    lines = SETUP_SH.read_text(encoding="utf-8").splitlines()
    start = next((n for n, line in enumerate(lines) if line.startswith(GUARD_START)), None)
    if start is None:
        return ""
    end = next((n for n, line in enumerate(lines) if n > start and line.startswith(GUARD_END)), None)
    return "" if end is None else "\n".join(lines[start:end])


def _run_guard(tmp_path: Path, uname_value: str) -> subprocess.CompletedProcess:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    fake_uname = bin_dir / "uname"
    fake_uname.write_text(f"#!/bin/bash\necho '{uname_value}'\n", encoding="utf-8")
    fake_uname.chmod(0o755)
    script = f'set -euo pipefail\nexport PATH="{bin_dir}:$PATH"\n{_guard_block()}\necho REACHED_END\n'
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True,
                          timeout=60, errors="replace")


@needs_bash
@pytest.mark.parametrize("uname_value", ["MINGW64_NT-10.0", "MSYS_NT", "CYGWIN_NT"])
def test_windows_shell_is_refused_with_one_plain_line(tmp_path: Path, uname_value: str) -> None:
    r = _run_guard(tmp_path, uname_value)
    assert r.returncode != 0, f"{uname_value} 下应当拒绝并以非零退出，实际 {r.returncode}"
    assert "REACHED_END" not in r.stdout, f"{uname_value} 下拒绝之后脚本还在往下走"
    message = (r.stdout + r.stderr).strip().splitlines()
    assert len(message) == 1, f"应只打印一行说明，实际：{message}"
    assert "WSL" in message[0] and "setup.ps1" in message[0], message[0]


@needs_bash
@pytest.mark.parametrize("uname_value", ["Linux", "Darwin"])
def test_linux_and_macos_pass_the_guard(tmp_path: Path, uname_value: str) -> None:
    assert _guard_block(), "setup.sh 开头找不到 Windows 守卫"
    r = _run_guard(tmp_path, uname_value)
    assert r.returncode == 0, f"{uname_value} 不该被拒绝：{r.stderr}"
    assert "REACHED_END" in r.stdout
    assert (r.stdout + r.stderr).strip() == "REACHED_END", "通过时守卫不该打印任何东西"


def test_guard_comes_before_every_step() -> None:
    """文字检查：守卫必须排在第一个 PROJECT_ROOT 赋值、参数解析和任何 step/python3/npm 之前。"""
    lines = SETUP_SH.read_text(encoding="utf-8").splitlines()
    guard = next((n for n, line in enumerate(lines) if line.startswith(GUARD_START)), None)
    assert guard is not None, "setup.sh 里没有 Windows 守卫"
    first_work = next(n for n, line in enumerate(lines)
                      if not line.lstrip().startswith("#")
                      and (line.startswith("PROJECT_ROOT=") or "for argument in" in line
                           or "python3" in line or "npm " in line or line.startswith("step ")))
    assert guard < first_work, f"守卫（第 {guard + 1} 行）排在第 {first_work + 1} 行的实际工作之后"
