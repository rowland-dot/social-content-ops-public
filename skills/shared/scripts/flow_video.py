#!/usr/bin/env python3
"""flow_video.py — 经 Google Flow（负责人的 Ultra 订阅）做视频片段（plan .scratch/flow-video-skill）。标准库。

ai_video.py 的 flow provider 在算完积分、过完所有关口之后，把一个视频任务交给这里的 submit()；submit() 和 flow_image.draw()
走同一条 Windows Python + flow_driver.py 的路。测试把 submit() 换成假的，不碰真的 Flow 窗口。
"""

from __future__ import annotations

import base64
from dataclasses import dataclass

import flow_image
from flow_image import FlowError

# The one price table: Google's figures, read on 2026-12-12, on the Ultra plan. Every credit figure comes from here.
# Seconds 1 to 10 cost the first figure; each second past the tenth costs the second figure (seconds 11 to 15).
# generate: resolution -> (credits a second for seconds 1 to 10, credits for each second past the tenth),
#   or a flat price a clip. upscale: resolution -> (credits a clip for 1 to 10 s, credits for each second past the tenth).
PRICES = {
    "omni-1.2-flash": {
        "generate": {"360p": (1, 2), "720p": (3, 6)},
        "upscale": {"720p": (0, 1), "1080p": (0, 1), "4k": (50, 5)},
    },
    "veo-3.1-lite": {"generate": {"720p": 5}, "upscale": {}},
}
MAX_PRICED_SECONDS = 15  # Google publishes nothing above this
PRICED_AT_BASE_SECONDS = 10  # up to here the first figure applies


class FlowNoCredits(FlowError):
    """The credits cannot pay for this pass. reset is Flow's own words for when they come back."""

    def __init__(self, message: str, reset: str):
        super().__init__(message)
        self.reset = reset


@dataclass
class FlowClip:
    data: bytes
    model: str
    balance_before: int | None
    balance_after: int | None


@dataclass
class FlowBalance:
    credits: int
    resets: str  # Flow's own words, e.g. "Resets 12 Jan at 9:02 am"


def balance(*, timeout: int = 120) -> FlowBalance:
    """只读：让 Flow 助手打开“Account details”读余额和重置时间，不出片、不花积分。Flow 停下了就抛 FlowError。"""
    answer = flow_image.send({"kind": "balance"}, timeout)
    if answer["status"] == "ok":
        return FlowBalance(int(answer["balance"]), str(answer.get("resets") or ""))
    raise FlowError(str(answer.get("message", "")) or "Flow 停下了，没有说明原因。")


def submit(job: dict, *, timeout: int = 900) -> FlowClip:
    """把一个视频任务交给 Flow 助手，返回片段字节。Flow 停下了就抛 FlowError（不换路线）。"""
    answer = flow_image.send(job, timeout)
    if answer["status"] == "ok":
        return FlowClip(base64.b64decode(answer["file_b64"]), str(answer.get("model") or job["model"]),
                        answer.get("balance_before"), answer.get("balance_after"))
    if answer["status"] == "no_credits":
        raise FlowNoCredits(str(answer.get("message", "")), str(answer.get("reset") or "（Flow 没有说 / Flow did not say）"))
    raise FlowError(str(answer.get("message", "")) or "Flow 停下了，没有说明原因。")


def is_mp4(data: bytes) -> bool:
    """An original MP4 has an "ftyp" box right after its 4-byte size; a GIF or a preview image does not."""
    return data[4:8] == b"ftyp"


def clip_credits(model: str, phase: str, resolution: str, seconds: int) -> int:
    """Credits one clip costs. phase: draft and native generate a clip; upscale lifts an existing one.
    Raises ValueError (a plain sentence) for a combination Google has not published."""
    if model not in PRICES:
        raise ValueError(f"unknown Flow model {model}; known: {', '.join(PRICES)}")
    if not 1 <= seconds <= MAX_PRICED_SECONDS:
        raise ValueError(f"the price for {seconds} s is not published (Google publishes 1 to {MAX_PRICED_SECONDS} s)")
    table = PRICES[model]
    extra = max(seconds - PRICED_AT_BASE_SECONDS, 0)
    if phase == "upscale":
        price = table["upscale"].get(resolution)
        if price is None:
            raise ValueError(f"{model} has no published upscale to {resolution}")
        return price[0] + price[1] * extra
    price = table["generate"].get(resolution)
    if price is None:
        raise ValueError(f"{model} has no published {resolution} price")
    if isinstance(price, int):
        return price
    return price[0] * min(seconds, PRICED_AT_BASE_SECONDS) + price[1] * extra


MAX_SECONDS = 10  # no shot goes past this: above it Flow bills the double rate
VEO_SECONDS = (4, 6, 8)  # Veo 3.1 Lite makes these lengths only, at 720p only (ticket 08)
WARN_BELOW, WARN_ABOVE = 5, 8


def check_request(phase: str, resolution: str, seconds: int, *, yes_draft: bool, yes_upscale: bool,
                  shot: str | None = None, yes_shots=(), model: str | None = None) -> list[str]:
    """The gates, run before the helper is ever called. Returns warnings; raises ValueError with a plain refusal.
    The yes flags are inputs the caller passes (after a question-tool answer); nothing here asks. A 4K upscale or a
    native 720p render spends credits, so it runs only for a named `shot` that is itself in `yes_shots`."""
    if model == "veo-3.1-lite" and phase != "upscale":  # an upscale never names Veo: it lifts a saved clip
        if seconds not in VEO_SECONDS:
            raise ValueError(f"Veo 3.1 Lite 只做 4、6 或 8 秒，{seconds} 秒已拒绝，没有打开 Flow。"
                             f" Veo 3.1 Lite makes 4, 6 or 8 s clips only; {seconds} s refused.")
        if resolution != "720p":
            raise ValueError(f"Veo 3.1 Lite 只有 720p，没有 {resolution}，已拒绝，没有打开 Flow。"
                             f" Veo 3.1 Lite is 720p only; {resolution} refused.")
    if seconds > MAX_SECONDS:
        raise ValueError(f"一个 Flow 镜头不能超过 {MAX_SECONDS} 秒，已拒绝，没有打开 Flow。"
                         f" A Flow clip may not be over {MAX_SECONDS} s; {seconds} s refused.")
    if phase == "draft" and not yes_draft:
        raise ValueError("草稿遍还没有负责人的 yes，已拒绝，没有打开 Flow。"
                         " The draft pass has no yes; refused (pass --yes-draft after the owner's yes).")
    if phase == "upscale" and resolution != "4k" and not yes_upscale:  # a 4K upscale has only its shot's yes, not the free pass's
        raise ValueError("放大遍要有它自己的 yes（草稿遍的 yes 不算），已拒绝。"
                         " The upscale pass needs its own yes; refused (pass --yes-upscale).")
    costly = ("a native 720p re-render" if phase == "native"
              else "a 4K upscale" if phase == "upscale" and resolution == "4k" else "")
    if costly and (not shot or shot not in yes_shots):  # these two spend credits, so each shot needs its own yes
        name = shot or "(no shot named)"
        raise ValueError(f"{costly}（会花积分）要有这一个镜头（{name}）自己的 yes，已拒绝。"
                         f" {costly.capitalize()} needs a yes for this shot, {name}; refused"
                         f" (name the shot and pass --yes-shot <shot> after the owner's yes for it).")
    if not WARN_BELOW <= seconds <= WARN_ABOVE:
        return [f"警告：{seconds} 秒不在 5 到 8 秒之内（允许，但提醒）。 Warning: {seconds} s is outside 5 to 8 s."]
    return []
