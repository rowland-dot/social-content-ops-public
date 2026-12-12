#!/usr/bin/env python3
"""flow_driver.py — 操作 Google Flow 的助手（issue 317）。跑在 Windows 的 Python 3.11 里，由 flow_image.py 从 WSL 调用。

做法：用 CDP 连上负责人那个只给 Flow 用的真 Chrome 窗口（资料夹 %LOCALAPPDATA%\\EaselFlowChrome，端口 127.0.0.1:9222），
窗口一直看得见；不开任何没有界面的浏览器，不碰日常的 Chrome 资料夹，也不读窗口资料夹里的登录文件。端口没应答时自己把这个
窗口打开（同一个资料夹、同一个端口），带时间限制地等它。一个任务一次调用：stdin 进一行 JSON，stdout 出最后一行 JSON。

规矩（都在下面的常量和函数里，tests/test_flow_driver.py 用一个假页面逐条验证）：
  - 每个界面动作之前先等 12~28 秒（随机），一次只发一条提示词；
  - 一轮最多 40 张图（停手两小时以上算新的一轮）；
  - 出现验证码、登录页、“unusual traffic”、限流提示、被登出或任何意料之外的页面，立刻停，说一句人话，绝不去解、去绕；
  - 打开的“Account details”面板用它自己的关闭按钮关（它不理 Escape）；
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
ACTION_PAUSE = (12, 28)  # seconds a person waits between two UI actions
MAX_IMAGES_PER_RUN = 40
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
RESET_WORDS = re.compile(r"resets?\b[^.\n]*", re.I)
BALANCE = re.compile(r"([\d,]+)\s+Google Flow credits", re.I)


class Stop(Exception):
    """A plain-words stop; the run ends here."""


class DailyLimit(Stop):
    def __init__(self, message: str, reset: str):
        super().__init__(message)
        self.reset = reset


class Pacer:
    """The person's wait between two UI actions: a random 12 to 28 seconds."""

    def __init__(self, sleep=time.sleep, rand=random.uniform):
        self.sleep, self.rand = sleep, rand

    def pause(self) -> None:
        self.sleep(self.rand(*ACTION_PAUSE))


class RunCounter:
    """How many pictures this run has drawn. Pictures only count once they are saved."""

    def __init__(self, path: Path, clock=time.time):
        self.path, self.clock = path, clock

    def _count(self) -> int:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            count, last = int(data["count"]), float(data["last"])
        except (OSError, ValueError, KeyError, TypeError):
            return 0
        return 0 if self.clock() - last > RUN_IDLE_RESET_SECONDS else count

    def check(self) -> None:
        if self._count() >= MAX_IMAGES_PER_RUN:
            raise Stop(f"这一轮已经出满 {MAX_IMAGES_PER_RUN} 张图（上限），已停止；停手两小时以上再开始新的一轮。"
                       f" This run has drawn the cap of {MAX_IMAGES_PER_RUN} pictures; stopped.")

    def add(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"count": self._count() + 1, "last": self.clock()}), encoding="utf-8")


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


def _balance(page, pacer: Pacer) -> int | None:
    """Read the credit balance from the "Account details" panel, then close it with its own close button."""
    if not page.panel_open():  # an earlier stopped run may have left it open; clicking under it would time out
        pacer.pause()
        page.open_account_panel()
    look(page)
    balance = read_balance(page.text())
    pacer.pause()
    page.close_account_panel()
    if page.panel_open():
        raise Stop("“Account details”面板没能用它自己的关闭按钮关上（它不理 Escape），已停止，免得挡住后面的点击。"
                   " The Account details panel did not close with its own close button; stopped.")
    return balance


def _draw_image(job: dict, page, pacer: Pacer, counter: RunCounter, sleep, clock) -> dict:
    if job.get("kind") != "image":
        raise Stop(f"这个助手现在只出图片，收到的任务是 {job.get('kind')}（video 另有计划）。 This helper draws pictures only.")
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
        timeout = int(job.get("timeout") or 900)
        deadline = clock() + timeout
        while True:
            look(page)
            if page.tile_count() > tiles:
                break
            if clock() >= deadline:
                raise Stop(f"Flow 超过 {timeout} 秒还没画好，已停止，没有保存任何图。 Flow did not finish within {timeout} seconds.")
            sleep(POLL_SECONDS)
        data = page.download_full()  # an in-page fetch, not a click, so it needs no pause
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    counter.add()
    return {"status": "ok", "file_b64": base64.b64encode(data).decode(), "model": "Nano Banana 3",
            "balance_before": None, "balance_after": None}


def run_job(job: dict, page, *, pacer: Pacer, counter: RunCounter, sleep=time.sleep, clock=time.time) -> dict:
    """One job in, one answer out: ok with the picture, daily_limit with Flow's own reset words, or stopped with a plain message."""
    try:
        return _draw_image(job, page, pacer, counter, sleep, clock)
    except DailyLimit as limit:
        return {"status": "daily_limit", "message": str(limit), "reset": limit.reset}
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

    def clear_prompt(self) -> None:
        clear = self._button("Clear prompt")  # shown only while the prompt box holds something
        if clear.count() and clear.is_visible():
            clear.click()

    def attach(self, paths: list[str]) -> None:
        # "Add ingredients to the prompt box" opens a menu; its "Upload media" opens the file picker (seen 2026-12-12)
        self._button("Add ingredients").click()
        self.pause()
        with self.page.expect_file_chooser() as chooser:
            self._overlay().get_by_role("button", name=re.compile("Upload media", re.I)).first.click()
        chooser.value.set_files(paths)
        # Flow's "Rights to use this image" box after an upload: the owner chose that Easel clicks "I agree" for the
        # brands' own pictures (2026-12-12, issue 317). It may not show every time.
        from playwright.sync_api import TimeoutError as PlaywrightTimeout
        agree = self.page.get_by_role("button", name=re.compile(r"^I agree$", re.I)).first
        for _ in paths:
            try:
                agree.wait_for(state="visible", timeout=8000)
            except PlaywrightTimeout:
                break
            self.pause()
            agree.click()
        # An upload only lands in the media picker: each picture is then picked in its list and sent with
        # "Add to prompt", which closes the picker (seen 2026-12-12). Newest first, so .first is this upload.
        for n, path in enumerate(paths):
            if n:
                self.pause()
                self._button("Add ingredients").click()
            item = self._overlay().get_by_role("option").filter(has_text=Path(path).stem).first
            item.wait_for(state="visible", timeout=60000)
            self.pause()
            item.click()
            self.pause()
            self._overlay().get_by_role("button", name=re.compile(r"^Add to prompt$", re.I)).first.click()

    def type_prompt(self, text: str) -> None:
        box = self.page.get_by_role("textbox", name="What do you want to create?")
        box.click()
        # pasted, as a person pastes a prepared prompt: typing hundreds of letters ran past the 30-second step limit,
        # and a typed line break would send the prompt early (seen 2026-12-12)
        self.page.keyboard.insert_text(text)

    def start_generation(self) -> None:
        self._button("Start generation").click()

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
                             counter=RunCounter(STATE_DIR / "run-count.json"))
    except Stop as stop:
        answer = {"status": "stopped", "message": str(stop)}
    print(json.dumps(answer))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
