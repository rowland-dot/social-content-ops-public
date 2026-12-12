#!/usr/bin/env python3
"""flow_image.py — 经 Google Flow（负责人的 Ultra 订阅）出图（issue 317）。这是 WSL 里的调用方；真正操作 Flow 的是 flow_driver.py。

用法：在 .env 里写 IMG_PROVIDER=flow（不是 key，不计费）。codex_image.generate_png() 做完它那一整套出图前的检查之后，
把同一批图、同一个顺序和一段提示词交给这里的 draw()。标准库。

做法：每次出图把一个任务（JSON）交给 Windows 的 Python 3.11 去跑 flow_driver.py，它用 CDP 连上负责人那个只给 Flow 用的
真 Chrome 窗口（端口 127.0.0.1:9222），按真人节奏操作；结果也是一行 JSON，图片是 base64。

硬规矩：
  - 不在 WSL 里开任何浏览器、不转发端口、不改 WSL 网络；窗口和端口都留在 Windows 本机。
  - Flow 当天的图片额度用完是 FlowDailyLimit（由 codex_image 改走 Google 路线）；其它停止（验证码、登录、异常页面）
    都是 FlowError，直接停，不换引擎。绝不改走 Codex 或任何付费路线。
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

DRIVER = Path(__file__).with_name("flow_driver.py")
PROBE_TIMEOUT = 60
NO_PYTHON = ("找不到 Windows 的 Python 3.11（py.exe）。IMG_PROVIDER=flow 要用 Windows 上装好 Playwright 的 Python 3.11 去操作 Flow 的窗口"
             "（不会改用 Codex 或付费路线）。 Windows Python 3.11 (py.exe) was not found; the Flow route needs it.")


class FlowError(RuntimeError):
    """Flow 停下了，带一句人话。调用方当作终止错误，不得改走别的引擎。"""


class FlowDailyLimit(FlowError):
    """Flow 当天的 Nano Banana 3 图片额度用完了。reset 是 Flow 自己说的重置时间。"""

    def __init__(self, message: str, reset: str):
        super().__init__(message)
        self.reset = reset


@dataclass
class FlowPicture:
    data: bytes
    model: str
    balance_before: int | None
    balance_after: int | None


def windows_python() -> list[str] | None:
    explicit = os.environ.get("EASEL_FLOW_PYTHON")
    if explicit:
        return [explicit]
    launcher = shutil.which("py.exe")
    return [launcher, "-3.11"] if launcher else None


def _driver_argument() -> str:
    """Windows 的 Python 要的是 Windows 路径；不在 WSL 里（没有 wslpath）就原样给。"""
    wslpath = shutil.which("wslpath")
    if wslpath:
        done = subprocess.run([wslpath, "-w", str(DRIVER)], capture_output=True, text=True, encoding="utf-8")
        if done.returncode == 0 and done.stdout.strip():
            return done.stdout.strip()
    return str(DRIVER)


def _answer(stdout: str) -> dict | None:
    for line in reversed(stdout.splitlines()):
        try:
            found = json.loads(line)
        except ValueError:
            continue
        if isinstance(found, dict) and "status" in found:
            return found
    return None


def send(job: dict, timeout: int) -> dict:
    """把一个任务交给 Windows 的 Python 去跑 flow_driver.py，返回它最后一行 JSON 答复；出不来答复就抛 FlowError。"""
    python = windows_python()
    if python is None:
        raise FlowError(NO_PYTHON)
    try:
        done = subprocess.run([*python, _driver_argument()], input=json.dumps(job), capture_output=True, text=True,
                              encoding="utf-8", errors="replace",  # Windows Python may write its crash in GBK
                              timeout=timeout + 600)  # + the person-paced pauses between actions
    except subprocess.TimeoutExpired:
        raise FlowError(f"Flow 出图超过 {timeout} 秒没有结束，已放弃。") from None
    except OSError as exc:
        raise FlowError(f"无法启动 Windows 的 Python：{exc}") from exc
    answer = _answer(done.stdout)
    if answer is None:
        detail = (done.stderr or done.stdout).strip()[-600:]
        raise FlowError(f"Flow 助手没有给出结果（退出码 {done.returncode}）：{detail}")
    return answer


def draw(prompt: str, images: list[str], *, timeout: int = 900) -> FlowPicture:
    """让 Flow 画一张图（给了 images 就是带着这些图画），返回 Flow 的原图字节（PNG 或 WebP）。失败抛 FlowError。"""
    def upload(n: int, path: str) -> dict:
        data = Path(path).read_bytes()
        # the fingerprint lets the helper reuse a photo already uploaded to the Flow project, and only the same photo
        name = f"{n}-{hashlib.sha256(data).hexdigest()[:8]}-{Path(path).name}"
        return {"name": name, "data_b64": base64.b64encode(data).decode()}

    job = {"kind": "image", "prompt": prompt, "timeout": timeout,
           "images": [upload(n, p) for n, p in enumerate(images, 1)]}
    answer = send(job, timeout)
    message = str(answer.get("message", ""))
    if answer["status"] == "ok":
        return FlowPicture(base64.b64decode(answer["file_b64"]), str(answer.get("model") or "Nano Banana 3"),
                           answer.get("balance_before"), answer.get("balance_after"))
    if answer["status"] == "daily_limit":
        raise FlowDailyLimit(message, str(answer.get("reset") or "（Flow 没有说 / Flow did not say）"))
    raise FlowError(message or "Flow 停下了，没有说明原因。")


def check() -> tuple[bool, str]:
    """离线可用：找得到 Windows 的 Python 3.11，flow_driver.py 在，Python 里装了 Playwright。不开窗口、不出图、不花额度。"""
    python = windows_python()
    if python is None:
        return False, NO_PYTHON
    if not DRIVER.is_file():
        return False, f"缺少 Flow 助手：{DRIVER}"
    try:
        done = subprocess.run([*python, "-c", "import playwright"], capture_output=True, text=True,
                              encoding="utf-8", timeout=PROBE_TIMEOUT)
    except (subprocess.TimeoutExpired, OSError) as exc:
        return False, f"Windows 的 Python 跑不起来：{exc}"
    if done.returncode != 0:
        return False, f"Windows 的 Python（{' '.join(python)}）没有装 Playwright：{done.stderr.strip()[-300:]}"
    return True, (f"flow = {' '.join(python)}（Flow 专用的 Chrome 窗口会在第一次出图时自动打开；"
                  f"窗口里要先登录一次 Ultra 账号）")
