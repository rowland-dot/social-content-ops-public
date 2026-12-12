"""Issue 317: the Flow helper (skills/shared/scripts/flow_driver.py), which runs under Windows Python and drives the
owner's Flow-only Chrome window over CDP. Never driven against the real window here.

Seams (the issue's "Agreed seams", 5 and 6):
  - run_job(job, page, ...) against a fake page that implements the helper's page interface (the real one is a thin
    Playwright wrapper): pacing, one prompt at a time, the run cap, the stops, the account panel;
  - ensure_browser(...) and launch_args(...): the window is started only when the port does not answer, with a time
    limit, visible, on the Flow-only profile.
Every number and message below is a literal from the issue.
"""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

import pytest

SHARED = Path(__file__).resolve().parents[1] / "skills/shared/scripts"
sys.path.insert(0, str(SHARED))

import flow_driver  # noqa: E402

PICTURE = b"FULLPICTURE"
LIMIT_TEXT = "You've reached the daily limit for Nano Banana 3. It resets in 5 hours."
FLOW_HOME = "https://flow.google.com/?pli=1"
# The real account panel's footer (read from the live window, 2026-12-12); it is not a captcha.
PANEL_FOOTER = "This site is protected by reCAPTCHA and the Google Privacy Policy and Terms of Service apply."


class Clock:
    """Time that only moves when something sleeps; every sleep is written down in the shared event list."""

    def __init__(self, events):
        self.now, self.events = 1_000_000.0, events

    def __call__(self):
        return self.now

    def pause(self, seconds):  # the pacer's sleep: a person's wait between UI actions
        self.events.append(("pause", seconds))
        self.now += seconds

    def poll(self, seconds):  # the short wait while a picture is being drawn
        self.events.append(("poll", seconds))
        self.now += seconds


class FakePage:
    """The helper's page interface. Every UI action is written to the event list; reads are not."""

    def __init__(self, events, *, url=FLOW_HOME, balance=10050, polls_to_draw=2):
        self.events, self.current_url, self.balance = events, url, balance
        self.polls_to_draw, self.polls, self.pending = polls_to_draw, 0, False
        self.panel, self.tiles = False, 0
        self.warning, self.warn_after = None, None
        self.warning_on = False
        self.close_works = True
        self.attached, self.typed = None, []
        self.fail_on = None

    def act(self, name):
        self.events.append(("action", name))
        if self.fail_on == name:  # what Playwright raises when a click cannot land
            raise RuntimeError("Timeout 30000ms exceeded.\nCall log:\n  - waiting for get_by_role(...)")
        if self.warn_after == name:
            self.warning_on = True

    @property
    def url(self):
        return self.current_url

    def text(self):
        parts = ["Google Flow", "What do you want to create?"]
        if self.panel:
            parts.append(f"Account details ULTRA {self.balance:,} Google Flow credits Resets 12 Jan at 9:02 am")
            parts.append(PANEL_FOOTER)
        if self.warning and (self.warn_after is None or self.warning_on):
            parts.append(self.warning)
        return "\n".join(parts)

    def panel_open(self):
        return self.panel

    def open_account_panel(self):
        self.act("open_account_panel")
        self.panel = True

    def close_account_panel(self):  # the panel's own close button; Escape does nothing there
        self.act("close_account_panel")
        self.panel = not self.close_works

    def clear_prompt(self):  # what a stopped run left in the prompt box (pictures, words) goes first
        self.act("clear_prompt")
        self.attached, self.typed = None, []

    def attach(self, paths):
        self.act("attach")
        self.attached = [(Path(p).name, Path(p).read_bytes()) for p in paths]

    def type_prompt(self, text):
        self.act("type_prompt")
        self.typed.append(text)

    def start_generation(self):
        self.act("start_generation")
        assert not self.pending, "a second prompt was sent while one was still being drawn"
        self.pending, self.polls = True, 0

    def tile_count(self):
        if self.pending and self.polls_to_draw is not None:
            self.polls += 1
            if self.polls >= self.polls_to_draw:
                self.tiles, self.pending = self.tiles + 1, False
        return self.tiles

    def download_full(self):  # a fetch of the picture's address, not a click on Flow's page
        self.events.append(("fetch", "download_full"))
        return PICTURE

    @property
    def fetched(self):
        return ("fetch", "download_full") in self.events


def world(tmp_path, **page_args):
    events = []
    clock = Clock(events)
    rands = []

    def rand(low, high):
        rands.append((low, high))
        return high  # the slowest a person could be, so the test is fast and the bound is exercised

    page = FakePage(events, **page_args)
    counter = flow_driver.RunCounter(tmp_path / "state" / "run-count.json", clock=clock)
    pacer = flow_driver.Pacer(sleep=clock.pause, rand=rand)

    class World:
        pass

    w = World()
    w.events, w.clock, w.rands, w.page, w.counter = events, clock, rands, page, counter
    w.run = lambda job=None: flow_driver.run_job(job or {"kind": "image", "prompt": "a mug", "images": []}, page,
                                                 pacer=pacer, counter=counter, sleep=clock.poll, clock=clock)
    w.actions = lambda: [e[1] for e in events if e[0] == "action"]
    return w


def job_with(*names):
    return {"kind": "image", "prompt": "With Nano Banana 3, generate exactly one image: a mug\nAspect ratio: 1:1.",
            "images": [{"name": n, "data_b64": base64.b64encode(f"bytes of {n}".encode()).decode()} for n in names]}


# ---- pacing and order -------------------------------------------------------------------------------------

def test_every_ui_action_follows_a_pause_drawn_from_12_to_28_seconds(tmp_path):
    w = world(tmp_path)
    assert w.run(job_with("1-product.png"))["status"] == "ok"
    assert w.rands and set(w.rands) == {(12, 28)}
    for i, event in enumerate(w.events):
        if event[0] == "action":
            assert i > 0 and w.events[i - 1][0] == "pause" and 12 <= w.events[i - 1][1] <= 28, w.events[: i + 1]


def test_one_prompt_is_typed_once_and_the_order_is_attach_type_start_then_save(tmp_path):
    w = world(tmp_path)
    w.run(job_with("1-product.png", "2-style.png"))
    assert w.actions() == ["clear_prompt", "attach", "type_prompt", "start_generation"]
    assert w.page.fetched
    assert len(w.page.typed) == 1 and w.page.typed[0].startswith("With Nano Banana 3, generate exactly one image")


def test_the_picture_is_saved_as_soon_as_flow_shows_it_with_no_pause(tmp_path):
    w = world(tmp_path)
    w.run()
    after_start = w.events[w.events.index(("action", "start_generation")) + 1:]
    assert ("pause", 28) not in after_start and after_start[-1] == ("fetch", "download_full"), after_start


def test_a_picture_never_opens_the_account_panel_because_pictures_cost_no_credits(tmp_path):
    w = world(tmp_path)
    answer = w.run(job_with("1-product.png"))
    assert answer["status"] == "ok" and "open_account_panel" not in w.actions()
    assert answer["balance_before"] is None and answer["balance_after"] is None


def test_without_pictures_nothing_is_attached(tmp_path):
    w = world(tmp_path)
    w.run()
    assert "attach" not in w.actions()


def test_the_pictures_reach_the_page_in_order_with_their_bytes(tmp_path):
    w = world(tmp_path)
    w.run(job_with("1-product.png", "2-style.png"))
    assert w.page.attached == [("1-product.png", b"bytes of 1-product.png"), ("2-style.png", b"bytes of 2-style.png")]


def test_the_answer_carries_the_full_picture_and_the_model(tmp_path):
    w = world(tmp_path)
    answer = w.run()
    assert answer == {"status": "ok", "file_b64": base64.b64encode(PICTURE).decode(), "model": "Nano Banana 3",
                      "balance_before": None, "balance_after": None}


def test_a_left_open_account_panel_that_will_not_close_through_its_own_button_stops_the_run(tmp_path):
    w = world(tmp_path)
    w.page.panel, w.page.close_works = True, False
    answer = w.run()
    assert answer["status"] == "stopped" and "Account details" in answer["message"]
    assert "type_prompt" not in w.actions() and "start_generation" not in w.actions()


def test_a_panel_left_open_by_an_earlier_run_is_closed_first(tmp_path):
    w = world(tmp_path)
    w.page.panel = True
    answer = w.run()
    assert answer["status"] == "ok", answer
    assert w.actions()[:2] == ["close_account_panel", "clear_prompt"]


def test_a_click_that_fails_on_the_page_stops_the_run_with_a_plain_message(tmp_path):
    w = world(tmp_path)
    w.page.fail_on = "start_generation"
    answer = w.run()
    assert answer["status"] == "stopped" and "start_generation" not in answer["message"], answer
    assert "Timeout 30000ms exceeded" in answer["message"] and not w.page.fetched


def test_waiting_for_the_picture_has_a_time_limit_and_nothing_is_saved(tmp_path):
    w = world(tmp_path, polls_to_draw=None)
    answer = w.run({**job_with(), "timeout": 60})
    assert answer["status"] == "stopped" and "60" in answer["message"]
    assert not w.page.fetched
    assert w.counter.path.exists() is False


def test_only_pictures_are_drawn_by_this_helper(tmp_path):
    w = world(tmp_path)
    answer = w.run({"kind": "video", "prompt": "x", "images": []})
    assert answer["status"] == "stopped" and "video" in answer["message"]
    assert w.events == []


# ---- the run cap: 40 pictures --------------------------------------------------------------------------------

def test_a_run_stops_after_40_pictures_before_touching_the_page(tmp_path):
    w = world(tmp_path)
    w.counter.path.parent.mkdir(parents=True)
    w.counter.path.write_text(json.dumps({"count": 40, "last": w.clock()}), encoding="utf-8")
    answer = w.run()
    assert answer["status"] == "stopped" and "40" in answer["message"]
    assert w.events == []


def test_the_fortieth_picture_is_drawn_and_the_forty_first_is_not(tmp_path):
    w = world(tmp_path)
    w.counter.path.parent.mkdir(parents=True)
    w.counter.path.write_text(json.dumps({"count": 39, "last": w.clock()}), encoding="utf-8")
    assert w.run()["status"] == "ok"
    assert w.run()["status"] == "stopped"


def test_a_run_that_stopped_does_not_count_and_an_idle_pause_starts_a_new_run(tmp_path):
    w = world(tmp_path)
    w.page.warning, w.page.warn_after = "Please complete the CAPTCHA", None
    assert w.run()["status"] == "stopped"
    assert not w.counter.path.exists()
    w.page.warning = None
    w.counter.path.parent.mkdir(parents=True)
    w.counter.path.write_text(json.dumps({"count": 40, "last": w.clock() - 3 * 3600}), encoding="utf-8")
    assert w.run()["status"] == "ok"
    assert json.loads(w.counter.path.read_text(encoding="utf-8"))["count"] == 1


# ---- stops: every warning ends the run at once, with a plain message ------------------------------------------

WARNINGS = [
    ("Please complete the CAPTCHA to continue", FLOW_HOME, "captcha"),
    ("Our systems have detected unusual traffic from your computer network", FLOW_HOME, "unusual traffic"),
    ("Too many requests. Please slow down.", FLOW_HOME, "rate-limit"),
    ("Sign in with Google to continue", FLOW_HOME, "sign-in"),
    ("You have been signed out", FLOW_HOME, "sign-in"),
]


@pytest.mark.parametrize(("warning", "url", "kind"), WARNINGS)
def test_a_warning_before_anything_is_done_stops_the_run_with_no_action(tmp_path, warning, url, kind):
    w = world(tmp_path)
    w.page.warning = warning
    answer = w.run(job_with("1-product.png"))
    assert answer["status"] == "stopped" and answer["message"], answer
    assert w.events == [], f"the page was touched after a {kind} warning: {w.events}"


@pytest.mark.parametrize(("warning", "url", "kind"), WARNINGS)
def test_a_warning_that_appears_while_typing_stops_the_run_before_the_generation_starts(tmp_path, warning, url, kind):
    w = world(tmp_path)
    w.page.warning, w.page.warn_after = warning, "type_prompt"
    answer = w.run()
    assert answer["status"] == "stopped" and "start_generation" not in w.actions()


def test_the_account_panels_recaptcha_footer_is_not_a_captcha(tmp_path):
    w = world(tmp_path)
    w.page.warning = PANEL_FOOTER
    answer = w.run()
    assert answer["status"] == "ok", answer


def test_a_sign_in_page_stops_with_the_one_sign_in_step_named(tmp_path):
    w = world(tmp_path, url="https://accounts.google.com/v3/signin/identifier?continue=flow")
    answer = w.run()
    assert answer["status"] == "stopped" and w.events == []
    assert "登录" in answer["message"] and "Flow 窗口" in answer["message"] and "sign in" in answer["message"]


def test_an_unexpected_page_stops_the_run(tmp_path):
    w = world(tmp_path, url="https://example.com/surprise")
    answer = w.run()
    assert answer["status"] == "stopped" and "example.com" in answer["message"] and w.events == []


def test_the_daily_limit_ends_the_drawing_with_flows_own_reset_words_and_saves_nothing(tmp_path):
    w = world(tmp_path)
    w.page.warning, w.page.warn_after = LIMIT_TEXT, "start_generation"
    answer = w.run()
    assert answer["status"] == "daily_limit" and "resets in 5 hours" in answer["reset"]
    assert not w.page.fetched and not w.counter.path.exists()


def test_the_credit_balance_is_read_from_the_account_panel_text():
    assert flow_driver.read_balance("Account details ULTRA 10,050 Google Flow credits Resets 12 Jan") == 10050
    assert flow_driver.read_balance("nothing here") is None


# ---- seam 6: the window is started only when the port does not answer ----------------------------------------

def test_a_window_that_already_answers_is_left_alone():
    launched = []
    flow_driver.ensure_browser(probe=lambda: True, launch=lambda: launched.append(1), sleep=lambda s: None,
                               clock=lambda: 0)
    assert launched == []


def test_a_closed_window_is_started_once_and_waited_for():
    answers = iter([False, False, False, True])
    launched, now = [], [0.0]
    flow_driver.ensure_browser(probe=lambda: next(answers), launch=lambda: launched.append(1),
                               sleep=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0])
    assert launched == [1]


def test_a_window_that_never_opens_is_given_up_on_after_the_time_limit():
    launched, now = [], [0.0]
    with pytest.raises(flow_driver.Stop) as stopped:
        flow_driver.ensure_browser(probe=lambda: False, launch=lambda: launched.append(1),
                                   sleep=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0],
                                   wait_seconds=60)
    assert launched == [1] and "60" in str(stopped.value) and now[0] <= 70


def test_the_window_is_started_visible_on_the_flow_only_profile_and_the_local_port():
    args = flow_driver.launch_args("C:/Chrome/chrome.exe")
    assert args[0] == "C:/Chrome/chrome.exe"
    assert not [a for a in args if "headless" in a]
    assert "--remote-debugging-port=9222" in args and "--remote-debugging-address=127.0.0.1" in args
    profile = [a for a in args if a.startswith("--user-data-dir=")]
    assert len(profile) == 1 and profile[0].replace("\\", "/").endswith("/EaselFlowChrome")
    assert "User Data" not in profile[0]  # never Chrome's everyday profile folder


def test_the_helper_attaches_to_a_real_chrome_and_never_starts_a_browser_or_reads_sign_in_files():
    source = (SHARED / "flow_driver.py").read_text(encoding="utf-8")
    assert "connect_over_cdp" in source
    for forbidden in ("headless", "chromium.launch", "launch_persistent_context", "Login Data", "Cookies",
                      "Local State", "storage_state"):
        assert forbidden not in source, forbidden
