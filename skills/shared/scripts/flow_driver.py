#!/usr/bin/env python3
"""flow_driver.py — 操作 Google Flow 的助手（issue 317）。跑在 Windows 的 Python 3.11 里，由 flow_image.py 从 WSL 调用。

做法：用 CDP 连上负责人那个只给 Flow 用的真 Chrome 窗口（资料夹 %LOCALAPPDATA%\\EaselFlowChrome，端口 127.0.0.1:9222），
窗口一直看得见；不开任何没有界面的浏览器，不碰日常的 Chrome 资料夹，也不读窗口资料夹里的登录文件。端口没应答时自己把这个
窗口打开（同一个资料夹、同一个端口），带时间限制地等它。一个任务一次调用：stdin 进一行 JSON，stdout 出最后一行 JSON。

规矩（都在下面的常量和函数里，tests/test_flow_driver.py 用一个假页面逐条验证）：
  - 每个界面动作之前先等 2~5 秒（随机，负责人 2026-12-13），一次只发一条提示词；
  - 一轮最多 40 张图（停手两小时以上算新的一轮）；
  - 出现验证码、登录页、“unusual traffic”、限流提示、被登出或任何意料之外的页面，立刻停，说一句人话，绝不去解、去绕；
  - 打开的“Account details”面板用它自己的关闭按钮关（它不理 Escape）；
  - “video”任务（ticket 04）：把批准的静帧当起始帧（Frames），选 Omni 1.2 Flash、360p、镜头时长、每次只出 1 个（x1，Flow 默认 2 个会翻倍）、
    只要无声片段；读 Flow 自己的积分报价，和价目表不一致就在出片前停；两个视频之间再等 45~90 秒，一轮最多 15 个；
    出片前后各读一次余额；下载 “Original size” 的原始 MP4；页面上的各个标签都集中在 VIDEO_LABELS；
  - “video”任务的放大遍（ticket 06）：按草稿当初的动作提示词找到那一段，下载菜单里点 “720p/1080p Upscaled”（免费，10 秒内 0 积分），
    等 Flow 把 1080p 交出来；等待有时间限制（Flow 的 1080p 导出常卡住），到点就停并说人话，绝不自动重试；放大不算新的一次生成，
    所以不加 45~90 秒、也不占那 15 个的名额；前后各读一次余额；
  - ticket 07：4K 放大（下载菜单 “4K Upscaled”，每镜头 50 积分）和原生 720p 重做（pass=native，同草稿的做法，只是 720p）；
    4K 放大在打开草稿之前先看余额够不够；是否该做由调用方先拿到负责人对这一个镜头的 yes，这里不问；
  - 视频任务在改任何设置之前先看余额：不够这一遍（job 里的 pass_credits，没给就是这一段）就停，答复 no_credits 并带 Flow 自己的
    重置时间；Flow 拒绝或出错（页面上多出一个错误块）就停，原样转述 Flow 的原因，这一镜绝不重发；
  - 只读的“balance”任务：打开“Account details”读余额和 Flow 自己的重置时间，再关上，不出图、不花积分；
  - 图片不花积分，所以出图时不读余额；Flow 一画好就立刻把原图存下来，不再等（负责人，2026-12-12）。
"""

from __future__ import annotations

import base64
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

HOST, PORT = "127.0.0.1", 9222
FLOW_URL = "https://flow.google.com/"
FLOW_HOST = "flow.google.com"
ACTION_PAUSE = (2, 5)  # seconds between two UI actions (owner, 2026-12-13: quick clicks, no extra gap between pictures)
VIDEO_PAUSE = (45, 90)  # seconds between two video generations, on top of the action pause
MAX_IMAGES_PER_RUN = 40
MAX_VIDEOS_PER_RUN = 15
# shortcut: a "run" is the pictures drawn with no gap longer than this; Flow has no run notion, so the count is kept
# in a small file outside the Chrome profile. Upgrade if the owner wants a fixed daily window instead.
RUN_IDLE_RESET_SECONDS = 2 * 60 * 60
POLL_SECONDS = 5
LAUNCH_WAIT_SECONDS = 60
LOCAL = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
PROFILE_DIR = LOCAL / "EaselFlowChrome"  # the Flow-only Chrome profile; never Chrome's everyday "User Data" folder
STATE_DIR = LOCAL / "EaselFlow"  # the run count lives here, beside the profile and not inside it

SIGN_IN = ("Flow 要求登录。请在已经打开的 Flow 窗口里用 Ultra 账号登录一次（只需这一次），然后再出图；这里不会替你登录，"
           "也不会绕过任何检查。 Flow asks you to sign in: sign in once in the open Flow window with the Ultra "
           "account, then run again.")
# (pattern on the page text, plain message). The daily limit is looked for first among the limit words: Flow's own
# daily-limit banner may also say "try again later", which is not a rate-limit banner.
STOPS = [
    # Not the account panel's standing footer "This site is protected by reCAPTCHA ...", which is no challenge.
    (re.compile(r"(?<!protected by re)captcha|i'?m not a robot|verify (that )?you'?re (a )?human", re.I),
     "Flow 出现了人机验证（captcha），已停止；这里不会去解它。请你在 Flow 窗口里自己处理。 Flow shows a captcha; stopped."),
    (re.compile(r"unusual traffic", re.I),
     "Flow 提示“unusual traffic”（流量异常），已停止，没有再点任何东西。 Flow reported unusual traffic; stopped."),
    (re.compile(r"sign in with google|sign in to (continue|use)|choose an account|signed out|session (has )?expired",
                re.I), SIGN_IN),
]
DAILY = re.compile(r"daily (image |generation )?limit", re.I)
RATE = re.compile(r"too many requests|rate.?limit|slow down", re.I)
VIDEO_OUTPUT_COUNT = 1
# The video composer's labels, all in one place so the trial (ticket 14) can correct them against the live page.
# Taken from the research note 2026-12-12-google-flow-image-and-video-capabilities-research.md (secondhand, GTAI-1 and
# gflow notes, not seen on this account): "Video", "Frames", "+ Add start frame", the 360p / 720p choice, the 9:16 /
# 16:9 aspect choice, the "<N> credits" quote link, "More options", "Download", "<native> Original size".
# Guesses (named in the ticket or the note but never seen as a control): the model names as menu items, the Length
# slider keys, the "Return silent videos" switch, and the "x1" output-count item.
VIDEO_LABELS = {
    # guess: the menu item text of each model ("Veo 3.1 Lite" is the name in the ticket, never seen as a menu item)
    "model": {"omni-1.2-flash": "Omni 1.2 Flash", "veo-3.1-lite": "Veo 3.1 Lite"},
    "resolution": {"360p": "360p", "720p": "720p"},  # note (the 360p / 720p choice; "720p" is for the native re-render, ticket 07)
    "aspect": {"9:16": "9:16", "16:9": "16:9"},  # note
    "video": "Video",  # note
    "frames": "Frames",  # note
    "start_frame": "Add start frame",  # note
    "silent": "Return silent videos",  # ticket text; guess that it is a switch
    "output_count": "x{count}",  # note: "x1 to x4"
    "quote": r"^\s*([\d,]+)\s+credits\s*$",  # note: read only the link named "<N> credits"
    "more_options": "More options",  # note
    "download": "Download",  # note
    # note: the download menu's upscale item, "720p/1080p Upscaled". Guesses (never seen run): that a draft's tile is found
    # by the motion prompt it was made from, and that choosing this item starts an export Flow delivers as a download.
    "upscale": "720p/1080p Upscaled",
    "upscale_4k": "4K Upscaled",  # note (ticket 07): the 4K item in the same download menu; costs 50 credits. Same guesses as above
    "original": "Original size",  # note: "<native> Original size", never "Animated GIF" or "Upscaled"
    # Guesses (ticket 05; the real wording was never seen): Flow telling the owner the credits are gone, and the text of a
    # failed or refused video tile. Both are looked for in video jobs only: pictures cost no credits.
    "no_credits": r"\b(out of|not enough|insufficient|no) (google )?(flow )?credits|ran out of (flow )?credits",
    "failed": r"couldn'?t (be )?(generate|create)d?|failed to (generate|create)|generation failed|something went wrong"
              r"|(may|might) violate|not able to generate",
}
NO_CREDITS = re.compile(VIDEO_LABELS["no_credits"], re.I)
FAILED = re.compile(VIDEO_LABELS["failed"], re.I)
RESET_WORDS = re.compile(r"resets?\b[^.\n]*", re.I)
BALANCE = re.compile(r"([\d,]+)\s+Google Flow credits", re.I)


class Stop(Exception):
    """A plain-words stop; the run ends here."""


class DailyLimit(Stop):
    def __init__(self, message: str, reset: str):
        super().__init__(message)
        self.reset = reset


class NoCredits(Stop):
    """The credits cannot pay for this video pass; `reset` is Flow's own words for when they come back."""

    def __init__(self, message: str, reset: str):
        super().__init__(message)
        self.reset = reset


class Pacer:
    """The wait between two UI actions: a random 2 to 5 seconds."""

    def __init__(self, sleep=time.sleep, rand=random.uniform):
        self.sleep, self.rand = sleep, rand

    def pause(self) -> None:
        self.sleep(self.rand(*ACTION_PAUSE))

    def video_pause(self) -> None:
        self.sleep(self.rand(*VIDEO_PAUSE))


class RunCounter:
    """How many pictures (or videos) this run has made. They only count once they are saved."""

    def __init__(self, path: Path, clock=time.time, limit: int = MAX_IMAGES_PER_RUN, unit=("张图", "pictures")):
        self.path, self.clock, self.limit, self.unit = path, clock, limit, unit

    def count(self) -> int:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            count, last = int(data["count"]), float(data["last"])
        except (OSError, ValueError, KeyError, TypeError):
            return 0
        return 0 if self.clock() - last > RUN_IDLE_RESET_SECONDS else count

    def check(self) -> None:
        if self.count() >= self.limit:
            raise Stop(f"这一轮已经出满 {self.limit} {self.unit[0]}（上限），已停止；停手两小时以上再开始新的一轮。"
                       f" This run has made the cap of {self.limit} {self.unit[1]}; stopped.")

    def add(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"count": self.count() + 1, "last": self.clock()}), encoding="utf-8")


def video_counter(path: Path, clock=time.time) -> RunCounter:
    return RunCounter(path, clock, MAX_VIDEOS_PER_RUN, ("个视频", "videos"))


def look(page) -> None:
    """Called before and after every UI action: stop on anything that is not an ordinary Flow page."""
    host = urlparse(page.url).hostname or ""
    if host == "accounts.google.com":
        raise Stop(SIGN_IN)
    if host != FLOW_HOST:
        raise Stop(f"Flow 窗口里出现了意料之外的页面（{host or page.url}），已停止，没有点任何东西。"
                   f" The Flow window shows an unexpected page ({host or page.url}); stopped.")
    text = page.text()
    for pattern, message in STOPS:
        if pattern.search(text):
            raise Stop(message)
    found = DAILY.search(text)
    if found:
        reset = RESET_WORDS.search(text[found.start():])
        said = text[found.start():].splitlines()[0].strip()
        raise DailyLimit(f"Flow 当天的 Nano Banana 3 图片额度用完了。Flow 说：{said} Flow's daily image limit is used up.",
                         reset.group(0).strip() if reset else "（Flow 没有说 / Flow did not say）")
    if RATE.search(text):
        raise Stop("Flow 出现了限流提示，已停止，没有再点任何东西。 Flow shows a rate-limit notice; stopped.")


def read_balance(text: str) -> int | None:
    found = BALANCE.search(text)
    return int(found.group(1).replace(",", "")) if found else None


def _read_account(page, pacer: Pacer) -> dict:
    """The read-only balance job: open "Account details", read the credits and Flow's own reset words, close it with its
    own close button. Nothing is typed, generated or fetched, so no credit is spent."""
    look(page)
    if not page.panel_open():  # an earlier stopped run may have left it open; clicking under it would time out
        pacer.pause()
        page.open_account_panel()
    look(page)
    text = page.text()
    balance = read_balance(text)
    found = BALANCE.search(text)
    reset = RESET_WORDS.search(text[found.end():]) if found else None
    pacer.pause()
    page.close_account_panel()
    if page.panel_open():
        raise Stop("“Account details”面板没能用它自己的关闭按钮关上（它不理 Escape），已停止，免得挡住后面的点击。"
                   " The Account details panel did not close with its own close button; stopped.")
    if balance is None:
        raise Stop("“Account details”面板里没有读到积分余额，已停止。 The credit balance line was not found in the panel; stopped.")
    return {"status": "ok", "balance": balance,
            "resets": reset.group(0).strip() if reset else "（Flow 没有说 / Flow did not say）"}


def _stop_on_failed_tile(page, failed_before: int) -> None:
    """A new error tile means Flow refused or failed this video: stop with Flow's own words and never send it again."""
    failures = page.video_failures()
    if len(failures) <= failed_before:
        return
    said = failures[-1]
    if NO_CREDITS.search(said):
        reset = RESET_WORDS.search(said) or RESET_WORDS.search(page.text())
        raise NoCredits(f"Flow 说积分用完了：{said} 已停止。 Flow says the credits are used up: {said}; stopped.",
                        reset.group(0).strip() if reset else "（Flow 没有说 / Flow did not say）")
    raise Stop(f"Flow 拒绝或没能做出这一段。Flow 说：{said} 已停止，这一镜没有重发。"
               f" Flow refused or failed this clip: {said} Stopped; this shot is not sent again.")


def _wait_until_drawn(page, count, before: int, job: dict, sleep, clock, noun: str, failed_before: int | None = None) -> None:
    """Wait, with a time limit, until Flow shows one more result than `before`; the page is looked at on every poll.
    For a video, `failed_before` is how many error tiles the page already had: one more ends the wait."""
    timeout = int(job.get("timeout") or 900)
    deadline = clock() + timeout
    while True:
        look(page)
        if failed_before is not None:
            _stop_on_failed_tile(page, failed_before)
        if count() > before:
            return
        if clock() >= deadline:
            raise Stop(f"Flow 超过 {timeout} 秒还没画好，已停止，没有保存任何{noun}。 Flow did not finish within {timeout} seconds.")
        sleep(POLL_SECONDS)


def _upscale_video(job: dict, page, pacer: Pacer, sleep, clock) -> dict:
    """One approved draft in, its free 1080p export out: the draft's tile is opened by the motion prompt that made it,
    the download menu's upscale item is asked for once, and the export is waited for with a time limit. It is not a
    new generation, so it is neither paced with the 45 to 90 s wait nor counted in the 15 a run; and it is never
    asked for twice, because a stalled export is reported, not retried."""
    label = {"1080p": VIDEO_LABELS["upscale"], "4k": VIDEO_LABELS["upscale_4k"]}.get(job.get("resolution"))
    if label is None:
        raise Stop(f"这个助手的放大只做 1080p 和 4K，收到的是 {job.get('resolution')}。 The upscale here builds 1080p or 4K only.")
    look(page)
    account = _read_account(page, pacer)
    before = account["balance"]
    needed = max(job.get("pass_credits") or 0, job.get("expected_credits") or 0)  # 1080p is 0; a 4K upscale is 50 a clip
    if before < needed:
        raise NoCredits(f"Flow 的积分不够：现有 {before}，这一遍要 {needed}，已停止，没有放大。"
                        f" Flow has {before} credits and this pass needs {needed}; stopped before any upscale.",
                        account["resets"])
    for act, *args in ((page.open_draft, job["prompt"]), (page.request_upscale, label)):
        pacer.pause()
        act(*args)
        look(page)
    _wait_until_drawn(page, page.upscaled_count, 0, job, sleep, clock, "1080p 片段")
    data = page.download_upscaled()
    try:
        after = _read_account(page, pacer)["balance"]
    except Stop:  # the clip is already in hand: never lose it over a balance line
        after = None
    return {"status": "ok", "file_b64": base64.b64encode(data).decode(),
            "model": VIDEO_LABELS["model"].get(job.get("model"), job.get("model")),
            "balance_before": before, "balance_after": after}


def _make_video(job: dict, page, pacer: Pacer, counter: RunCounter, sleep, clock) -> dict:
    """One approved still in, one silent 360p draft clip out, the way a person does it in Flow's video composer:
    the still is the start frame, the model and settings are chosen, Flow's own credit quote is checked against the
    price table (the job carries the table's figure), and only then is one video started."""
    if job.get("pass") == "upscale":
        return _upscale_video(job, page, pacer, sleep, clock)
    if job.get("pass") not in ("draft", "native"):  # a native 720p re-render is a generation like the draft, at 720p
        raise Stop(f"这个助手只做草稿遍（draft）、原生 720p 重做（native）和放大遍（upscale），收到的是 {job.get('pass')}。"
                   f" This helper builds the draft, native and upscale passes only; got {job.get('pass')}.")
    fields = (("model", "model"), ("resolution", "resolution"), ("aspect", "ratio"))
    labels = {key: VIDEO_LABELS[key].get(job.get(field)) for key, field in fields}
    missing = [f"{field}={job.get(field)}" for key, field in fields if labels[key] is None]
    if missing:
        raise Stop(f"这个助手还不认识这些视频设置：{', '.join(missing)}，已停止。 Unknown video settings: {', '.join(missing)}; stopped.")
    look(page)
    counter.check()
    account = _read_account(page, pacer)
    before = account["balance"]
    needed = max(job.get("pass_credits") or 0, job["expected_credits"])  # the whole pass, when the caller gave its sum
    if before < needed:  # stop here: no setting is touched and nothing is sent, and no other route is tried
        raise NoCredits(f"Flow 的积分不够：现有 {before}，这一遍要 {needed}，已停止，没有出片。"
                        f" Flow has {before} credits and this pass needs {needed}; stopped before any generation.",
                        account["resets"])
    folder = Path(tempfile.mkdtemp(prefix="flow-in-"))
    try:
        frame = folder / Path(job["start_frame"]["name"]).name
        frame.write_bytes(base64.b64decode(job["start_frame"]["data_b64"]))
        for act, *args in (
            (page.clear_prompt,),
            (page.choose_model, labels["model"]),  # before the start frame: switching models afterwards drops it
            (page.choose_video_frames,),
            (page.choose_aspect, labels["aspect"]),
            (page.choose_resolution, labels["resolution"]),
            (page.set_length, job["seconds"]),
            (page.set_output_count, VIDEO_OUTPUT_COUNT),  # forced: Flow's own default of two doubles the cost
            (page.set_silent, True),  # "Return silent videos"
            (page.attach_start_frame, str(frame)),
            (page.type_prompt, job["prompt"]),
        ):
            pacer.pause()
            act(*args)
            look(page)
        quote = page.read_quote()  # Flow's own "<N> credits" link, read after every setting is in place
        if quote != job["expected_credits"]:
            raise Stop(f"Flow 现在报价 {quote if quote is not None else '（没读到）'} 积分，价目表是 {job['expected_credits']}，"
                       f"已停止，没有出片。 Flow quotes {quote} credits but the price table says {job['expected_credits']}; "
                       f"stopped before any generation.")
        clips, failed = page.video_tile_count(), len(page.video_failures())
        if counter.count():  # shortcut: waits 45 to 90 s whenever an earlier video is in this run, even if setup took longer
            pacer.video_pause()
        pacer.pause()
        page.start_generation()
        _wait_until_drawn(page, page.video_tile_count, clips, job, sleep, clock, "片段", failed_before=failed)
        data = page.download_video_original()
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    counter.add()
    try:
        after = _read_account(page, pacer)["balance"]
    except Stop:  # the clip is already paid for and in hand: never lose it over a balance line
        after = None
    return {"status": "ok", "file_b64": base64.b64encode(data).decode(), "model": labels["model"],
            "balance_before": before, "balance_after": after}


def _draw_image(job: dict, page, pacer: Pacer, counter: RunCounter, sleep, clock) -> dict:
    if job.get("kind") != "image":
        raise Stop(f"这个助手只认图片、视频和余额任务，收到的任务是 {job.get('kind')}。 This helper draws pictures and video clips only.")
    look(page)
    counter.check()
    # pictures cost no credits, so no balance is read for them (owner, 2026-12-12)
    if page.panel_open():  # an earlier stopped run may have left it open; clicking under it would time out
        pacer.pause()
        page.close_account_panel()
        if page.panel_open():
            raise Stop("“Account details”面板没能用它自己的关闭按钮关上（它不理 Escape），已停止，免得挡住后面的点击。"
                       " The Account details panel did not close with its own close button; stopped.")
    pacer.pause()
    page.clear_prompt()  # pictures or words a stopped run left in the prompt box would be sent twice
    look(page)
    folder = Path(tempfile.mkdtemp(prefix="flow-in-"))
    try:
        paths = []
        for image in job.get("images") or []:
            path = folder / Path(image["name"]).name
            path.write_bytes(base64.b64decode(image["data_b64"]))
            paths.append(str(path))
        if paths:
            pacer.pause()
            page.attach(paths)
            look(page)
        pacer.pause()
        page.type_prompt(job["prompt"])
        look(page)
        tiles = page.tile_count()
        pacer.pause()
        page.start_generation()  # one prompt at a time: nothing else is sent until this picture is saved or the run stops
        _wait_until_drawn(page, page.tile_count, tiles, job, sleep, clock, "图")
        data = page.download_full()  # an in-page fetch, not a click, so it needs no pause
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    counter.add()
    return {"status": "ok", "file_b64": base64.b64encode(data).decode(), "model": "Nano Banana 3",
            "balance_before": None, "balance_after": None}


def run_job(job: dict, page, *, pacer: Pacer, counter: RunCounter, video_counter: RunCounter, sleep=time.sleep,
            clock=time.time) -> dict:
    """One job in, one answer out: ok with the picture, daily_limit with Flow's own reset words, or stopped with a plain message."""
    try:
        look(page)
        if not page.in_project():  # a freshly started window shows the project list, which has no prompt box
            pacer.pause()
            page.open_latest_project()
            look(page)
        if job.get("kind") == "balance":
            return _read_account(page, pacer)
        if job.get("kind") == "video":
            return _make_video(job, page, pacer, video_counter, sleep, clock)
        return _draw_image(job, page, pacer, counter, sleep, clock)
    except DailyLimit as limit:
        return {"status": "daily_limit", "message": str(limit), "reset": limit.reset}
    except NoCredits as out:
        return {"status": "no_credits", "message": str(out), "reset": out.reset}
    except Stop as stop:
        return {"status": "stopped", "message": str(stop)}
    except Exception as exc:  # a click that did not land on the real page (Playwright's timeouts): stop, never retry
        said = (str(exc).strip().splitlines() or [type(exc).__name__])[0]
        return {"status": "stopped", "message": f"Flow 页面上有一步没点成（{said}），已停止，没有再点别的。"
                                                 f" A step on the Flow page did not work ({said}); stopped."}


# ---- starting the Flow-only Chrome window ----------------------------------------------------------------------

def launch_args(chrome: str) -> list[str]:
    return [chrome, f"--remote-debugging-port={PORT}", f"--remote-debugging-address={HOST}",
            f"--user-data-dir={PROFILE_DIR}", "--no-first-run", "--no-default-browser-check", FLOW_URL]


def ensure_browser(*, probe, launch, sleep=time.sleep, clock=time.time, wait_seconds=LAUNCH_WAIT_SECONDS) -> None:
    """The window is opened only when the port does not answer, and waited for with a time limit."""
    if probe():
        return
    launch()
    deadline = clock() + wait_seconds
    while clock() < deadline:
        sleep(2)
        if probe():
            return
    raise Stop(f"Flow 专用的 Chrome 窗口 {wait_seconds} 秒内没有打开（{HOST}:{PORT} 没有应答），已停止。"
               f" The Flow window did not open within {wait_seconds} seconds.")


def probe() -> bool:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # a local port is never sent through a proxy
    try:
        with opener.open(f"http://{HOST}:{PORT}/json/version", timeout=2):
            return True
    except (OSError, ValueError):
        return False


def find_chrome() -> str:
    explicit = os.environ.get("EASEL_FLOW_CHROME")
    roots = (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"), str(LOCAL))
    candidates = [explicit, *(str(Path(r) / "Google/Chrome/Application/chrome.exe") for r in roots if r)]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    raise Stop("找不到 Windows 上的 Chrome（chrome.exe），没法打开 Flow 的窗口。 Chrome was not found on Windows.")


def launch() -> None:
    # a visible window that outlives this helper; DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(launch_args(find_chrome()), creationflags=0x00000008 | 0x00000200, close_fds=True)


# ---- the real page: a thin Playwright wrapper, the only part not covered by the fake page -------------------------
# Names come from the page as read on 2026-12-12 (issue 317): the prompt box "What do you want to create?", the
# button "Start generation", "Account details" and its panel in .cdk-overlay-container, "Clear prompt", the
# "Add ingredients to the prompt box" picker with "Upload media" and "Add to prompt", and each drawing in the
# assistant panel. All were checked against the live window on the first real runs.

class PlaywrightFlowPage:
    def __init__(self, page, pause):
        self.page, self.pause = page, pause
        self._downloads = []  # downloads Flow starts by itself (a 1080p export arrives late), kept as they come
        # a lambda, not list.append: Playwright sets an attribute on the handler, which a built-in method refuses
        page.on("download", lambda download: self._downloads.append(download))

    @property
    def url(self) -> str:
        return self.page.url

    def text(self) -> str:
        return self.page.inner_text("body")

    def _button(self, name: str):
        return self.page.get_by_role("button", name=re.compile(name, re.I)).first

    def open_account_panel(self) -> None:
        self._button("Account details").click()
        # the balance line renders a moment after the panel; reading at once gave no balance on the first real run
        self._overlay().get_by_text(BALANCE).first.wait_for(state="visible", timeout=15000)

    def _overlay(self):
        return self.page.locator(".cdk-overlay-container")

    def panel_open(self) -> bool:
        return self._overlay().get_by_text(BALANCE).count() > 0

    def close_account_panel(self) -> None:
        self._overlay().get_by_role("button", name=re.compile("close", re.I)).first.click()

    def _prompt_box(self):
        return self.page.get_by_role("textbox", name="What do you want to create?")

    def in_project(self) -> bool:
        return self._prompt_box().count() > 0

    def open_latest_project(self) -> None:
        # the project list's cards are links named "Open project", newest first under "Last modified" (seen 2026-12-13)
        latest = self.page.get_by_role("link", name=re.compile(r"^Open project$", re.I)).first
        (latest if latest.count() else self._button("New project")).click()
        self._prompt_box().wait_for(state="visible", timeout=60000)

    def clear_prompt(self) -> None:
        clear = self._button("Clear prompt")  # shown only while the prompt box holds something
        if clear.count() and clear.is_visible():
            clear.click()

    def attach(self, paths: list[str], opener: str = "Add ingredients") -> None:
        # "Add ingredients to the prompt box" opens a menu; its "Upload media" opens the file picker (seen 2026-12-12)
        from playwright.sync_api import TimeoutError as PlaywrightTimeout
        self._button(opener).click()
        self.pause()
        # The picker lists every photo already uploaded to this project; a name carries the photo's fingerprint
        # (flow_image.py), so a listed name is the same photo and is picked again, not uploaded again (owner, 2026-12-13).
        options = self._overlay().get_by_role("option")
        try:
            options.first.wait_for(state="visible", timeout=5000)
        except PlaywrightTimeout:
            pass  # a project with no uploads yet shows no list
        missing = [p for p in paths if not options.filter(has_text=Path(p).stem).count()]
        if missing:
            self._upload(missing, PlaywrightTimeout)
        self._pick_uploads(paths, opener)

    def _upload(self, paths: list[str], PlaywrightTimeout) -> None:
        with self.page.expect_file_chooser() as chooser:
            self._overlay().get_by_role("button", name=re.compile("Upload media", re.I)).first.click()
        chooser.value.set_files(paths)
        # Flow's "Rights to use this image" box after an upload: the owner chose that Easel clicks "I agree" for the
        # brands' own pictures (2026-12-12, issue 317). It may not show every time.
        agree = self.page.get_by_role("button", name=re.compile(r"^I agree$", re.I)).first
        for _ in paths:
            try:
                agree.wait_for(state="visible", timeout=8000)
            except PlaywrightTimeout:
                break
            self.pause()
            agree.click()

    def _pick_uploads(self, paths: list[str], opener: str) -> None:
        # An upload only lands in the media picker: each picture is then picked in its list and sent with
        # "Add to prompt", which closes the picker (seen 2026-12-12). Newest first, so .first is this upload.
        for n, path in enumerate(paths):
            if n:
                self.pause()
                self._button(opener).click()
            item = self._overlay().get_by_role("option").filter(has_text=Path(path).stem).first
            item.wait_for(state="visible", timeout=60000)
            self.pause()
            item.click()
            self.pause()
            self._overlay().get_by_role("button", name=re.compile(r"^Add to prompt$", re.I)).first.click()

    def type_prompt(self, text: str) -> None:
        self._prompt_box().click()
        # pasted, as a person pastes a prepared prompt: typing hundreds of letters ran past the 30-second step limit,
        # and a typed line break would send the prompt early (seen 2026-12-12)
        self.page.keyboard.insert_text(text)

    def start_generation(self) -> None:
        self._button("Start generation").click()

    # ---- the video composer. Every name comes from VIDEO_LABELS, whose entries are marked as read from the research
    # note or guessed; none of this has been run against the live page (the trial, ticket 14, corrects it).
    def _pick(self, label: str) -> None:
        self.page.get_by_text(re.compile(rf"^\s*{re.escape(label)}\s*$", re.I)).first.click()

    def choose_model(self, label: str) -> None:
        self._pick(label)

    def choose_video_frames(self) -> None:
        self._pick(VIDEO_LABELS["video"])
        self.pause()
        self._pick(VIDEO_LABELS["frames"])

    def attach_start_frame(self, path: str) -> None:
        self.attach([path], opener=VIDEO_LABELS["start_frame"])

    def choose_aspect(self, label: str) -> None:
        self._pick(label)

    def choose_resolution(self, label: str) -> None:
        self._pick(label)

    def set_length(self, seconds: int) -> None:
        # the Length slider runs 3 to 15 s in one-second steps (note): Home, then one arrow press per second above 3
        slider = self.page.get_by_role("slider").first
        slider.focus()
        self.page.keyboard.press("Home")
        for _ in range(seconds - 3):
            self.page.keyboard.press("ArrowRight")

    def set_output_count(self, count: int) -> None:
        self._pick(VIDEO_LABELS["output_count"].format(count=count))

    def set_silent(self, on: bool) -> None:
        switch = self.page.get_by_role("switch", name=re.compile(VIDEO_LABELS["silent"], re.I)).first
        if (switch.get_attribute("aria-checked") == "true") != on:
            switch.click()

    def read_quote(self) -> int | None:
        link = self.page.get_by_role("link", name=re.compile(VIDEO_LABELS["quote"], re.I)).first
        found = re.search(VIDEO_LABELS["quote"], link.inner_text() if link.count() else "", re.I)
        return int(found.group(1).replace(",", "")) if found else None

    def video_tile_count(self) -> int:
        return self.page.locator("video").count()

    def video_failures(self) -> list[str]:
        # guess (VIDEO_LABELS "failed" and "no_credits"): the page lines that read like a refused or failed tile
        return [line.strip() for line in self.text().splitlines() if FAILED.search(line) or NO_CREDITS.search(line)]

    def _open_download_menu(self) -> None:
        # the toolbar shows only under a real mouse move to the tile centre (note)
        tile = self.page.locator("video").last
        box = tile.bounding_box()
        self.page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        self._button(VIDEO_LABELS["more_options"]).last.click()
        self.pause()
        self._overlay().get_by_role("menuitem", name=re.compile(VIDEO_LABELS["download"], re.I)).first.click()
        self.pause()

    def open_draft(self, prompt: str) -> None:
        # guess: a draft's tile shows the prompt it was made from, so the tile is found by its first words
        self.page.get_by_text(prompt.strip()[:60], exact=False).last.click()

    def request_upscale(self, label: str) -> None:
        # guess: the item starts an export that Flow delivers as a download some time later; the download is caught as it comes
        self._downloads.clear()
        self._open_download_menu()
        self._overlay().get_by_role("menuitem", name=re.compile(re.escape(label), re.I)).first.click()

    def upscaled_count(self) -> int:
        return len(self._downloads)

    def download_upscaled(self) -> bytes:
        return Path(self._downloads[-1].path()).read_bytes()

    def download_video_original(self) -> bytes:
        # "Original size" is the native MP4, never the "Animated GIF" or an "Upscaled" item
        self._open_download_menu()
        with self.page.expect_download() as download:
            self._overlay().get_by_role("menuitem", name=re.compile(VIDEO_LABELS["original"], re.I)).first.click()
        return Path(download.value.path()).read_bytes()

    # Each drawing appears in Flow's assistant panel as a flow-a2ui-image-option, newest last; uploads never do, so an
    # uploaded pack photo is never taken for a result. Its /asb/ address ends "=s512-rw" (the preview); "=s0" is the
    # full-size original (read on the real page 2026-12-12: 512px WebP against a 430 KB JPEG).
    def _results(self):
        return self.page.locator("flow-a2ui-image-option img")

    def tile_count(self) -> int:
        return self._results().count()

    def download_full(self) -> bytes:
        src = self._results().last.get_attribute("src") or ""
        full = re.sub(r"=[^/=]*$", "", src) + "=s0"
        got = self.page.evaluate(_FETCH, full)
        if got["status"] != 200:
            raise Stop(f"Flow 的原图取不下来（HTTP {got['status']}），已停止。 The full-size picture could not be "
                       f"fetched (HTTP {got['status']}); stopped.")
        return base64.b64decode(got["b64"])


# Runs inside the Flow page, signed in as the page is; returns the bytes as base64.
_FETCH = """
async (url) => {
  const r = await fetch(url, {credentials: 'include'});
  const b = new Uint8Array(await r.arrayBuffer());
  let s = '';
  for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000));
  return {status: r.status, b64: btoa(s)};
}
"""


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    job = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    pacer = Pacer()
    try:
        ensure_browser(probe=probe, launch=launch)
        from playwright.sync_api import sync_playwright
        with sync_playwright() as playwright:
            browser = playwright.chromium.connect_over_cdp(f"http://{HOST}:{PORT}")
            context = browser.contexts[0]
            page = next((p for p in context.pages if urlparse(p.url).hostname == FLOW_HOST), None)
            if page is None:
                page = context.new_page()
                page.goto(FLOW_URL)
            answer = run_job(job, PlaywrightFlowPage(page, pacer.pause), pacer=pacer,
                             counter=RunCounter(STATE_DIR / "run-count.json"),
                             video_counter=video_counter(STATE_DIR / "video-count.json"))
    except Stop as stop:
        answer = {"status": "stopped", "message": str(stop)}
    print(json.dumps(answer))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
