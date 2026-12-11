#!/usr/bin/env python3
"""google_image.py — 经 Google AI Pro 订阅里的 Nano Banana 3 出图（issue 306）：只运行官方的 Antigravity 命令行工具 `agy`。

用法：在 .env 里写 IMG_PROVIDER=google（不是 key，不计费）。codex_image.generate_png() 做完它那一整套出图前的检查
（张数、每张图的顺序和角色句、写实路线、帖子参考图规则、每次最多 4 张）之后，把同一段提示词和同一批图、同一个顺序
交给这里的 draw()。标准库，不 import codex_image（它从命令行直接跑时会是另一份拷贝）；错误类自己的，由 codex_image 转成它的。

做法：`agy -p` 无界面、沙盒、关掉斜杠命令、关掉付费额度（--settings useG1Credits=false）、在一个固定的空文件夹里跑；
让它内置的 generate_image 工具画一次，取它回复里点名的那一个图片文件。

硬规矩：
  - 子进程环境里清掉所有 Gemini / Google / OpenAI 的 key 变量，agy 因此没有任何办法改走按次计费的 key。
  - 额度或限流用完就停，带上 agy 的原话；重置时间先取它原话里的，没有才取 `agy usage` 里剩 0% 的那条
    （出图工具有自己的限额，`agy usage` 不显示它；issue 311）。绝不改走 Codex，绝不用付费额度。
  - 只运行官方工具，绝不读它的登录文件（~/.gemini 下的东西）；只读它点名的那一张图。
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

TOOL_MISSING = "GOOGLE_IMAGE_TOOL_MISSING"
# 子进程里不留这些变量：有了它们 agy 才可能走按次计费的 key 模式。
SCRUBBED_PREFIXES = ("GEMINI", "GOOGLE", "OPENAI")
SCRUBBED_NAMES = ("CODEX_API_KEY", "IMG_API_KEY", "IMG_BASE_URL", "ANTHROPIC_API_KEY")
RESET_AFTER = re.compile(r"reset after ([0-9hms]+)", re.IGNORECASE)
IMAGE_PATH = re.compile(r"(/[^\s\"'`]+\.(?:png|jpe?g|webp))", re.IGNORECASE)
LIMIT_WORDS = re.compile(r"quota|exhausted|rate.?limit|limit reached|too many requests|\b429\b", re.IGNORECASE)
USAGE_TIMEOUT = 30


class GoogleImageError(RuntimeError):
    """Google 路线失败。codex_image 把它转成 CodexImageError，调用方当作终止错误，不得改走别的路线。"""


def find_agy() -> str:
    path = shutil.which("agy")
    if not path:
        raise GoogleImageError(
            "找不到 agy 命令。IMG_PROVIDER=google 需要本机装好官方的 Antigravity 命令行工具（agy）"
            "并已用 Google 账号登录（不会改用付费 key，也不会改用 Codex）。")
    return path


def child_env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items()
            if not k.upper().startswith(SCRUBBED_PREFIXES) and k.upper() not in SCRUBBED_NAMES}


def workdir() -> Path:
    """固定的空文件夹：agy 在哪个文件夹启动就要信任哪个，所以不用项目文件夹，也不用家目录。"""
    folder = Path(os.environ.get("EASEL_AGY_WORKDIR") or Path.home() / "agy-image-work")
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def usage_lines(exe: str) -> list[tuple[str, int, str]]:
    """`agy usage` 里 Gemini 的各条限额：(名字, 剩余百分比, 重置时间)。读不出来就是空表。"""
    try:
        done = subprocess.run([exe, "usage"], env=child_env(), cwd=workdir(), capture_output=True, text=True,
                              encoding="utf-8", timeout=USAGE_TIMEOUT, stdin=subprocess.DEVNULL)
    except (subprocess.TimeoutExpired, OSError):
        return []
    if done.returncode != 0:
        return []
    lines = []
    for row in done.stdout.splitlines():
        cols = [c.strip() for c in row.split("\t")]
        if len(cols) >= 3 and cols[0].startswith("Gemini") and re.fullmatch(r"\d+%", cols[2]):
            lines.append((cols[1], int(cols[2][:-1]), cols[3] if len(cols) > 3 else ""))
    return lines


def reset_time(exe: str, said: str) -> str:
    """Google 说的重置时间：agy 原话里的“reset after …”；没有就取 `agy usage` 里剩 0% 的那条；都没有就直说。
    剩得不是 0% 的那几条说的是别的限额，不拿来当这次的重置时间。"""
    found = RESET_AFTER.search(said)
    if found:
        return f"{found.group(1)} 之后 / after {found.group(1)}"
    times = [t for _, pct, t in usage_lines(exe) if pct == 0 and t]
    return min(times) if times else "（Google 没有说 / Google did not say）"


def limit_error(exe: str, said: str) -> GoogleImageError:
    when = reset_time(exe, said)
    words = said.strip()[-600:]
    return GoogleImageError(
        f"Google AI Pro 订阅的出图额度（Nano Banana 3）这会儿用完了，重置时间：{when}。agy 的原话：{words}"
        " 本项目不会改用 Codex，也不会用付费额度；等到重置后再出图，或者把 .env 里的 IMG_PROVIDER 改成 codex。"
        f" The Google plan's image allowance is used up; it resets {when}. agy said: {words}"
        " Nothing was drawn, and Easel will not switch to Codex or paid credits on its own.")


def check() -> tuple[bool, str]:
    """离线可用：找得到 agy，且 `agy usage` 读得出额度（登录了才读得出）。不出图、不花额度。"""
    try:
        exe = find_agy()
    except GoogleImageError as exc:
        return False, str(exc)
    if not usage_lines(exe):
        return False, (f"agy = {exe}，但没有登录：请在 WSL 里运行一次 agy，用 Google 账号在浏览器里登录。"
                       f" agy is installed but not signed in.")
    return True, f"agy = {exe}（已登录）"


def instruction(prompt: str, images: list[str], ratio: str | None) -> str:
    """给 agy 的话：只许调用一次内置的 generate_image，图的顺序和 Codex 收到的一样，提示词原样放进去。"""
    with_images = f"ImagePaths={json.dumps(images, ensure_ascii=False)}" if images else "no ImagePaths"
    shape = f" and AspectRatio {ratio}" if ratio else ""
    return (f"Call the built-in generate_image tool exactly once, with {with_images}{shape}. "
            "Pass the text between BEGIN PROMPT and END PROMPT as the Prompt, unchanged. "
            "Do not retry, do not run shell commands, do not edit files. "
            "Reply with only the absolute path of the image file.\n"
            f"BEGIN PROMPT\n{prompt}\nEND PROMPT")


def draw(prompt: str, images: list[str], *, ratio: str | None = None, timeout: int = 900) -> bytes:
    """让 agy 画一张图（给了 images 就是带着这些图画），返回它存下的那个文件的字节（JPEG 或 PNG）。
    失败抛 GoogleImageError。"""
    exe = find_agy()
    cmd = [exe, "-p", instruction(prompt, images, ratio), "--sandbox", "--disable-slash-commands",
           "--settings", json.dumps({"useG1Credits": False}), "--output-format", "json"]
    started = time.time()
    try:
        done = subprocess.run(cmd, env=child_env(), cwd=workdir(), capture_output=True, text=True,
                              encoding="utf-8", timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise GoogleImageError(f"agy 出图超过 {timeout} 秒没有结束，已放弃。") from None
    except OSError as exc:
        raise GoogleImageError(f"无法启动 agy：{exc}") from exc
    try:
        result = json.loads(done.stdout)
    except ValueError:
        result = {}
    result = result if isinstance(result, dict) else {}
    response = str(result.get("response", ""))
    said = " ".join((done.stdout, done.stderr, response))
    if done.returncode != 0 or (result.get("status") not in (None, "SUCCESS")):
        if LIMIT_WORDS.search(said):
            raise limit_error(exe, response or (done.stderr or done.stdout))
        detail = (done.stderr or done.stdout).strip()[-600:]
        raise GoogleImageError(f"agy 退出码 {done.returncode}：{detail}")
    drawn = [Path(p) for p in IMAGE_PATH.findall(response)]
    conversation = str(result.get("conversation_id") or "")
    # 只取本次运行自己的图：文件在它这次对话的文件夹里，并且是这次运行开始之后才写的
    mine = [p for p in drawn if p.is_file() and (not conversation or conversation in p.parts)
            and p.stat().st_mtime >= started - 2]
    if not mine:
        if LIMIT_WORDS.search(response):
            raise limit_error(exe, response)
        if TOOL_MISSING in response:
            raise GoogleImageError("agy 的内置 generate_image 工具不可用。不会回退到付费 key 或 Codex；"
                                   "请升级或重新登录 agy 后再试。")
        raise GoogleImageError(f"agy 没有产出图片。它的最后一句话：{response.strip() or '（无）'}")
    return mine[-1].read_bytes()
