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
VIDEO = b"\x00\x00\x00\x18ftypmp42FULLCLIP"  # an original MP4 begins with an "ftyp" box
FRAME = b"START FRAME BYTES"
UPSCALED = b"\x00\x00\x00\x18ftypmp42UPSCALED1080"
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
        # ticket 04: the video composer. Flow quotes credits for the settings as they stand; its default is two outputs.
        self.video_tiles, self.settings, self.start_frame = 0, {}, None
        self.quote_per_clip, self.balance_unreadable_after = 8, False
        # ticket 05: a refused or failed video leaves an error tile with Flow's reason on the page
        self.refusals, self.refuse_with = [], None
        # ticket 06: an approved draft is opened by its motion prompt and exported at 1080p; the export takes a while
        self.opened, self.upscale_label, self.upscaled, self.upscale_pending = None, None, 0, False
        # a freshly started window shows Flow's project list, which has no prompt box (seen 2026-12-13)
        self.project_open = True

    def in_project(self):  # a read: is the prompt box there
        return self.project_open

    def open_latest_project(self):
        self.act("open_latest_project")
        self.project_open = True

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
            credits = "" if self.balance is None else f"{self.balance:,} Google Flow credits "
            parts.append(f"Account details ULTRA {credits}Resets 12 Jan at 9:02 am")
            parts.append(PANEL_FOOTER)
        if self.warning and (self.warn_after is None or self.warning_on):
            parts.append(self.warning)
        parts.extend(self.refusals)  # the error tiles' words are on the page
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
        if "mode" in self.settings and self.refuse_with:  # a refused video: an error tile, no clip, no credits taken
            self.refusals.append(self.refuse_with)
            self.pending = False
        elif "mode" in self.settings:  # a video: Flow takes the credits as soon as it starts
            self.balance = None if self.balance_unreadable_after else self.balance - self.read_quote()

    # -- the video composer (ticket 04)
    def choose_video_frames(self):
        self.act("choose_video_frames")
        self.settings["mode"] = "Frames"

    def attach_start_frame(self, path):
        self.act("attach_start_frame")
        self.start_frame = (Path(path).name, Path(path).read_bytes())

    def choose_aspect(self, label):
        self.act("choose_aspect")
        self.settings["aspect"] = label

    def choose_model(self, label):
        self.act("choose_model")
        self.settings["model"] = label

    def choose_resolution(self, label):
        self.act("choose_resolution")
        self.settings["resolution"] = label

    def set_length(self, seconds):
        self.act("set_length")
        self.settings["length"] = seconds

    def set_output_count(self, count):
        self.act("set_output_count")
        self.settings["output_count"] = count

    def set_silent(self, on):
        self.act("set_silent")
        self.settings["silent"] = on

    def read_quote(self):  # a read of the "<N> credits" link, not a click
        return self.quote_per_clip * self.settings.get("output_count", 2)

    def video_failures(self):  # a read of the error tiles' reason lines, oldest first
        return list(self.refusals)

    def video_tile_count(self):
        if self.pending and self.polls_to_draw is not None:
            self.polls += 1
            if self.polls >= self.polls_to_draw:
                self.video_tiles, self.pending = self.video_tiles + 1, False
        return self.video_tiles

    def download_video_original(self):  # the tile's Download > "<native> Original size", not the GIF or a preview
        self.events.append(("fetch", "download_video"))
        return VIDEO

    # -- ticket 06: the upscale of an approved draft
    def open_draft(self, prompt):
        self.act("open_draft")
        self.opened = prompt

    def request_upscale(self, label):
        self.act("request_upscale")
        self.upscale_label, self.upscale_pending, self.polls = label, True, 0

    def upscaled_count(self):  # exports Flow has delivered so far
        if self.upscale_pending and self.polls_to_draw is not None:
            self.polls += 1
            if self.polls >= self.polls_to_draw:
                self.upscaled, self.upscale_pending = self.upscaled + 1, False
        return self.upscaled

    def download_upscaled(self):
        self.events.append(("fetch", "download_upscaled"))
        return UPSCALED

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
    video_counter = flow_driver.video_counter(tmp_path / "state" / "video-count.json", clock=clock)
    pacer = flow_driver.Pacer(sleep=clock.pause, rand=rand)

    class World:
        pass

    w = World()
    w.events, w.clock, w.rands, w.page, w.counter, w.video_counter = events, clock, rands, page, counter, video_counter
    w.run = lambda job=None: flow_driver.run_job(job or {"kind": "image", "prompt": "a mug", "images": []}, page,
                                                 pacer=pacer, counter=counter, video_counter=video_counter,
                                                 sleep=clock.poll, clock=clock)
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
    answer = w.run({"kind": "music", "prompt": "x", "images": []})
    assert answer["status"] == "stopped" and "music" in answer["message"]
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


# ---- ticket 03: the read-only balance job ---------------------------------------------------------------------

BALANCE_JOB = {"kind": "balance"}


def test_the_balance_job_reads_the_credits_and_flows_own_reset_words_and_generates_nothing(tmp_path):
    w = world(tmp_path)  # the fake panel says "10,050 Google Flow credits" and "Resets 12 Jan at 9:02 am"
    answer = w.run(BALANCE_JOB)
    assert answer == {"status": "ok", "balance": 10050, "resets": "Resets 12 Jan at 9:02 am"}
    assert w.actions() == ["open_account_panel", "close_account_panel"]  # no prompt, no generate, no fetch
    assert not w.page.panel and not w.page.fetched


def test_the_balance_job_pauses_before_each_click_and_closes_the_panel_with_its_own_button(tmp_path):
    w = world(tmp_path)
    w.run(BALANCE_JOB)
    for i, event in enumerate(w.events):
        if event[0] == "action":
            assert i > 0 and w.events[i - 1][0] == "pause" and 12 <= w.events[i - 1][1] <= 28, w.events[: i + 1]
    assert w.actions()[-1] == "close_account_panel"


def test_a_panel_left_open_by_an_earlier_run_is_read_and_closed_without_opening_it_again(tmp_path):
    w = world(tmp_path)
    w.page.panel = True
    answer = w.run(BALANCE_JOB)
    assert answer["status"] == "ok" and answer["balance"] == 10050
    assert w.actions() == ["close_account_panel"]


def test_the_balance_job_stops_when_the_panel_will_not_close_through_its_own_button(tmp_path):
    w = world(tmp_path)
    w.page.close_works = False
    answer = w.run(BALANCE_JOB)
    assert answer["status"] == "stopped" and "Account details" in answer["message"]


@pytest.mark.parametrize(("warning", "url", "kind"), WARNINGS)
def test_a_warning_before_the_balance_is_read_stops_the_job_with_no_click(tmp_path, warning, url, kind):
    w = world(tmp_path)
    w.page.warning = warning
    answer = w.run(BALANCE_JOB)
    assert answer["status"] == "stopped" and answer["message"], answer
    assert "pictures only" not in answer["message"], "refused as a job kind, not stopped by the page"
    assert w.events == [], f"the page was touched after a {kind} warning: {w.events}"


def test_a_warning_that_shows_when_the_panel_opens_stops_the_job_before_anything_else_is_clicked(tmp_path):
    w = world(tmp_path)
    w.page.warning, w.page.warn_after = "Our systems have detected unusual traffic", "open_account_panel"
    answer = w.run(BALANCE_JOB)
    assert answer["status"] == "stopped" and "unusual traffic" in answer["message"]
    assert w.actions() == ["open_account_panel"]


def test_the_balance_job_on_a_sign_in_page_or_an_unexpected_page_stops_with_no_click(tmp_path):
    for url in ("https://accounts.google.com/v3/signin/identifier?continue=flow", "https://example.com/surprise"):
        w = world(tmp_path, url=url)
        answer = w.run(BALANCE_JOB)
        assert answer["status"] == "stopped" and "pictures only" not in answer["message"] and w.events == []


def test_a_balance_line_that_never_shows_stops_the_job_with_the_panel_closed(tmp_path):
    w = world(tmp_path, balance=None)
    answer = w.run(BALANCE_JOB)
    assert answer["status"] == "stopped" and "credit balance" in answer["message"]
    assert not w.page.panel


# ---- ticket 04: one approved still becomes one silent 360p draft clip --------------------------------------------

def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def video_job(**changes):
    job = {"kind": "video", "pass": "draft", "model": "omni-1.2-flash", "resolution": "360p", "seconds": 8,
           "ratio": "9:16", "prompt": "slow push-in", "output_count": 1, "silent": True, "expected_credits": 8,
           "start_frame": {"name": "still.png", "data_b64": b64(FRAME)}}
    return {**job, **changes}


def test_a_video_job_sets_the_start_frame_model_360p_length_one_output_and_silent_clips(tmp_path):
    w = world(tmp_path)
    answer = w.run(video_job())
    assert answer["status"] == "ok", answer
    assert w.page.settings == {"mode": "Frames", "aspect": "9:16", "model": "Omni 1.2 Flash", "resolution": "360p",
                               "length": 8, "output_count": 1, "silent": True}
    assert w.page.start_frame == ("still.png", FRAME)  # the still is the start frame, never a loose reference
    assert "attach" not in w.actions() and w.page.typed == ["slow push-in"]
    acts = w.actions()
    # Flow drops references when the model changes afterwards (research note), and the quote needs x1 first
    assert acts.index("choose_model") < acts.index("attach_start_frame") < acts.index("start_generation")
    assert acts.index("set_output_count") < acts.index("start_generation")


def test_a_veo_video_job_selects_the_veo_model_at_720p_before_the_start_frame_is_attached(tmp_path):
    w = world(tmp_path)
    w.page.quote_per_clip = 5  # Veo 3.1 Lite is 5 credits a clip
    answer = w.run(video_job(model="veo-3.1-lite", resolution="720p", seconds=6, expected_credits=5))
    assert answer["status"] == "ok", answer
    assert w.page.settings["model"] == "Veo 3.1 Lite" and w.page.settings["resolution"] == "720p"
    assert w.page.settings["length"] == 6 and w.page.settings["output_count"] == 1 and w.page.settings["silent"] is True
    acts = w.actions()
    assert acts.index("choose_model") < acts.index("attach_start_frame") < acts.index("start_generation")


def test_a_live_quote_that_differs_from_the_price_table_stops_the_run_before_any_generation(tmp_path):
    w = world(tmp_path)
    w.page.quote_per_clip = 9  # the price table says 8 credits for this clip
    answer = w.run(video_job())
    assert answer["status"] == "stopped" and "8" in answer["message"] and "9" in answer["message"], answer
    assert "start_generation" not in w.actions() and not w.page.fetched
    assert not w.page.panel


def test_a_video_job_answers_with_the_original_clip_the_model_and_the_balance_before_and_after(tmp_path):
    w = world(tmp_path)
    answer = w.run(video_job())
    assert answer == {"status": "ok", "file_b64": b64(VIDEO), "model": "Omni 1.2 Flash",
                      "balance_before": 10050, "balance_after": 10042}
    assert w.actions().count("open_account_panel") == 2 and not w.page.panel  # read before and after, closed each time


def test_every_video_ui_action_follows_a_pause_drawn_from_12_to_28_seconds(tmp_path):
    w = world(tmp_path)
    assert w.run(video_job())["status"] == "ok"
    for i, event in enumerate(w.events):
        if event[0] == "action":
            assert i > 0 and w.events[i - 1][0] == "pause" and 12 <= w.events[i - 1][1] <= 28, w.events[: i + 1]


def test_a_pass_the_helper_does_not_know_is_not_built(tmp_path):
    w = world(tmp_path)
    answer = w.run(video_job(**{"pass": "remix"}))
    assert answer["status"] == "stopped" and "draft" in answer["message"] and w.events == []


def test_a_clip_that_is_already_saved_is_returned_even_when_the_balance_after_cannot_be_read(tmp_path):
    w = world(tmp_path)
    w.page.balance_unreadable_after = True
    answer = w.run(video_job())
    assert answer["status"] == "ok" and answer["file_b64"] == b64(VIDEO)
    assert answer["balance_before"] == 10050 and answer["balance_after"] is None


def test_waiting_for_the_clip_has_a_time_limit_and_nothing_is_saved(tmp_path):
    w = world(tmp_path, polls_to_draw=None)
    answer = w.run(video_job(timeout=60))
    assert answer["status"] == "stopped" and "60" in answer["message"]
    assert "start_generation" in w.actions() and ("fetch", "download_video") not in w.events


def test_a_second_video_waits_45_to_90_seconds_after_the_first_and_the_first_does_not(tmp_path):
    w = world(tmp_path)
    assert w.run(video_job())["status"] == "ok"
    assert (45, 90) not in w.rands and ("pause", 90) not in w.events
    first = len(w.events)
    assert w.run(video_job())["status"] == "ok"
    assert (45, 90) in w.rands  # drawn from 45 to 90; the test's person is as slow as allowed, so 90
    second = w.events[first:]
    start = second.index(("action", "start_generation"))
    assert second[start - 2: start] == [("pause", 90), ("pause", 28)]  # the video wait, on top of the action pause


def write_video_count(w, count):
    w.video_counter.path.parent.mkdir(parents=True, exist_ok=True)
    w.video_counter.path.write_text(json.dumps({"count": count, "last": w.clock()}), encoding="utf-8")


def test_a_run_stops_after_15_videos_before_touching_the_page(tmp_path):
    w = world(tmp_path)
    write_video_count(w, 15)
    answer = w.run(video_job())
    assert answer["status"] == "stopped" and "15" in answer["message"] and w.events == []


def test_the_fifteenth_video_is_made_and_the_sixteenth_is_not(tmp_path):
    w = world(tmp_path)
    write_video_count(w, 14)
    assert w.run(video_job())["status"] == "ok"
    assert w.run(video_job())["status"] == "stopped"


def test_a_video_that_stopped_does_not_count_and_pictures_and_videos_are_counted_apart(tmp_path):
    w = world(tmp_path)
    w.page.quote_per_clip = 9
    assert w.run(video_job())["status"] == "stopped" and not w.video_counter.path.exists()
    w.page.quote_per_clip = 8
    w.counter.path.parent.mkdir(parents=True, exist_ok=True)
    w.counter.path.write_text(json.dumps({"count": 40, "last": w.clock()}), encoding="utf-8")  # the picture cap is full
    assert w.run(video_job())["status"] == "ok"
    assert json.loads(w.video_counter.path.read_text(encoding="utf-8"))["count"] == 1


@pytest.mark.parametrize(("warning", "url", "kind"), WARNINGS[:2])
def test_a_warning_before_the_video_job_starts_stops_it_with_no_click(tmp_path, warning, url, kind):
    w = world(tmp_path)
    w.page.warning = warning
    answer = w.run(video_job())
    assert answer["status"] == "stopped" and w.events == [], f"the page was touched after a {kind} warning"


@pytest.mark.parametrize(("warning", "url", "kind"), WARNINGS[:2])
def test_a_warning_that_appears_while_typing_the_motion_stops_the_job_before_the_generation(tmp_path, warning, url, kind):
    w = world(tmp_path)
    w.page.warning, w.page.warn_after = warning, "type_prompt"
    answer = w.run(video_job())
    assert answer["status"] == "stopped" and "start_generation" not in w.actions()


# ---- ticket 05: a video run stops when the credits run out, with Flow's reset words, before any setting -------------

def test_a_balance_below_the_clips_credits_stops_before_any_setting_and_names_flows_reset_words(tmp_path):
    w = world(tmp_path, balance=5)  # the draft costs 8 credits
    answer = w.run(video_job())
    assert answer["status"] == "no_credits", answer
    assert answer["reset"] == "Resets 12 Jan at 9:02 am"  # Flow's own words, as the account panel shows them
    assert "5" in answer["message"] and "8" in answer["message"]
    assert w.actions() == ["open_account_panel", "close_account_panel"]  # the balance was read; nothing was set or sent
    assert not w.page.panel and not w.video_counter.path.exists()


def test_a_balance_that_pays_for_the_clip_but_not_for_the_whole_pass_stops_at_the_first_shot(tmp_path):
    w = world(tmp_path, balance=20)  # shots of 8 + 8 + 5 s are 21 credits; this clip alone is 8
    answer = w.run(video_job(pass_credits=21))
    assert answer["status"] == "no_credits" and "21" in answer["message"], answer
    assert "start_generation" not in w.actions()
    assert w.run(video_job())["status"] == "ok"  # the same balance does pay for this clip when no pass sum is given


OUT_OF_CREDITS = "You're out of credits. Resets 12 Jan at 9:02 am"


# ---- ticket 05: the whole stop list ends a video job too (these pin behaviour the shared page check already has) ----

@pytest.mark.parametrize(("warning", "url", "kind"), WARNINGS)
def test_every_warning_before_the_video_job_starts_stops_it_with_no_click(tmp_path, warning, url, kind):
    w = world(tmp_path)
    w.page.warning = warning
    answer = w.run(video_job())
    assert answer["status"] == "stopped" and answer["message"], answer
    assert w.events == [], f"the page was touched after a {kind} warning: {w.events}"


@pytest.mark.parametrize(("warning", "url", "kind"), WARNINGS)
def test_every_warning_that_appears_while_the_clip_is_drawn_stops_the_job_and_saves_nothing(tmp_path, warning, url, kind):
    w = world(tmp_path)
    w.page.warning, w.page.warn_after = warning, "start_generation"
    answer = w.run(video_job())
    assert answer["status"] == "stopped" and ("fetch", "download_video") not in w.events, answer
    assert w.actions().count("start_generation") == 1 and not w.video_counter.path.exists()


def test_a_video_job_on_a_sign_in_page_stops_with_the_one_manual_step_named_and_no_click(tmp_path):
    w = world(tmp_path, url="https://accounts.google.com/v3/signin/identifier?continue=flow")
    answer = w.run(video_job())
    assert answer["status"] == "stopped" and w.events == []
    assert "登录" in answer["message"] and "sign in" in answer["message"]


def test_a_video_job_on_an_unexpected_page_stops_with_no_click(tmp_path):
    w = world(tmp_path, url="https://example.com/surprise")
    answer = w.run(video_job())
    assert answer["status"] == "stopped" and "example.com" in answer["message"] and w.events == []


def test_a_closed_window_is_reopened_and_then_a_sign_in_page_gives_the_plain_sign_in_message(tmp_path):
    answers, launched, now = iter([False, False, True]), [], [0.0]
    flow_driver.ensure_browser(probe=lambda: next(answers), launch=lambda: launched.append(1),
                               sleep=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0])
    assert launched == [1]  # reopened once, then waited for
    w = world(tmp_path, url="https://accounts.google.com/v3/signin/identifier?continue=flow")
    answer = w.run(video_job())
    assert answer["status"] == "stopped" and "登录" in answer["message"] and "sign in" in answer["message"]
    assert w.events == []  # the helper asks the owner for his one step and touches nothing


# ---- ticket 05: a refused or failed generation stops the run with Flow's own words and is never sent again --------

REFUSAL = "This video couldn't be generated. It may include a prominent person."


def test_a_refused_generation_stops_the_run_with_flows_own_reason_and_the_shot_is_sent_only_once(tmp_path):
    w = world(tmp_path)
    w.page.refuse_with = REFUSAL
    answer = w.run(video_job())
    assert answer["status"] == "stopped" and REFUSAL in answer["message"], answer
    assert w.actions().count("start_generation") == 1  # not re-sent into an account flag
    assert ("fetch", "download_video") not in w.events and not w.video_counter.path.exists()
    assert not w.page.panel


def test_an_error_tile_left_by_an_earlier_shot_does_not_stop_a_new_one_that_works(tmp_path):
    w = world(tmp_path)
    w.page.refusals = [REFUSAL]  # already on the page before this run sent anything
    assert w.run(video_job())["status"] == "ok"


def test_an_error_tile_that_says_the_credits_are_gone_ends_the_run_with_flows_reset_words(tmp_path):
    w = world(tmp_path)
    w.page.refuse_with = OUT_OF_CREDITS
    answer = w.run(video_job())
    assert answer["status"] == "no_credits" and answer["reset"] == "Resets 12 Jan at 9:02 am", answer
    assert w.actions().count("start_generation") == 1


# ---- ticket 06: an approved draft is upscaled to 1080p for free ------------------------------------------------

def upscale_job(**changes):
    job = {"kind": "video", "pass": "upscale", "model": "omni-1.2-flash", "resolution": "1080p", "seconds": 8,
           "ratio": "9:16", "prompt": "slow push-in", "expected_credits": 0}
    return {**job, **changes}


def test_an_upscale_job_opens_the_draft_by_its_motion_prompt_and_answers_with_the_1080p_clip_at_0_credits(tmp_path):
    w = world(tmp_path)
    answer = w.run(upscale_job())
    assert answer == {"status": "ok", "file_b64": b64(UPSCALED), "model": "Omni 1.2 Flash",
                      "balance_before": 10050, "balance_after": 10050}  # 1080p costs 0 credits: the balance does not move
    assert w.page.opened == "slow push-in" and w.page.upscale_label == "720p/1080p Upscaled"
    assert w.actions() == ["open_account_panel", "close_account_panel", "open_draft", "request_upscale",
                           "open_account_panel", "close_account_panel"]  # no setting, no prompt, no new generation
    assert not w.page.panel


def test_every_upscale_ui_action_follows_a_pause_drawn_from_12_to_28_seconds(tmp_path):
    w = world(tmp_path)
    assert w.run(upscale_job())["status"] == "ok"
    for i, event in enumerate(w.events):
        if event[0] == "action":
            assert i > 0 and w.events[i - 1][0] == "pause" and 12 <= w.events[i - 1][1] <= 28, w.events[: i + 1]


def test_a_stalled_1080p_export_stops_at_the_time_limit_with_a_plain_message_and_is_not_asked_for_again(tmp_path):
    w = world(tmp_path, polls_to_draw=None)  # Flow never delivers
    answer = w.run(upscale_job(timeout=60))
    assert answer["status"] == "stopped" and "60" in answer["message"], answer
    assert w.actions().count("request_upscale") == 1  # nothing is retried by itself
    assert ("fetch", "download_upscaled") not in w.events
    assert not w.page.panel


def test_an_upscale_is_not_a_video_generation_so_it_waits_no_45_to_90_seconds_and_uses_none_of_the_15(tmp_path):
    w = world(tmp_path)
    write_video_count(w, 14)
    assert w.run(upscale_job())["status"] == "ok" and w.run(upscale_job())["status"] == "ok"
    assert (45, 90) not in w.rands
    assert json.loads(w.video_counter.path.read_text(encoding="utf-8"))["count"] == 14


@pytest.mark.parametrize(("warning", "url", "kind"), WARNINGS[:2])
def test_a_warning_before_the_upscale_stops_it_with_no_click(tmp_path, warning, url, kind):
    w = world(tmp_path)
    w.page.warning = warning
    answer = w.run(upscale_job())
    assert answer["status"] == "stopped" and w.events == [], f"the page was touched after a {kind} warning"


def test_an_upscale_to_a_size_other_than_1080p_or_4k_is_not_built_here(tmp_path):
    w = world(tmp_path)
    answer = w.run(upscale_job(resolution="2160p"))
    assert answer["status"] == "stopped" and "1080p" in answer["message"] and w.events == []


# ---- ticket 07: a 4K upscale and a native 720p re-render, each sent only when the caller has a yes for that shot ----

def test_a_4k_upscale_job_asks_for_the_4k_upscaled_item_not_the_free_one(tmp_path):
    w = world(tmp_path)
    answer = w.run(upscale_job(resolution="4k", expected_credits=50))
    assert answer["status"] == "ok" and answer["file_b64"] == b64(UPSCALED), answer
    assert w.page.opened == "slow push-in" and w.page.upscale_label == "4K Upscaled"


def test_a_balance_below_the_4k_price_stops_the_upscale_before_the_draft_is_opened(tmp_path):
    w = world(tmp_path, balance=49)  # a 4K upscale costs 50 credits
    answer = w.run(upscale_job(resolution="4k", expected_credits=50))
    assert answer["status"] == "no_credits" and "49" in answer["message"] and "50" in answer["message"], answer
    assert w.actions() == ["open_account_panel", "close_account_panel"]


def test_a_native_720p_job_sets_720p_and_is_checked_against_24_credits_like_a_generation(tmp_path):
    w = world(tmp_path)
    w.page.quote_per_clip = 24
    answer = w.run(video_job(**{"pass": "native", "resolution": "720p", "expected_credits": 24}))
    assert answer["status"] == "ok" and answer["balance_after"] == 10026, answer
    assert w.page.settings["resolution"] == "720p" and w.page.start_frame == ("still.png", FRAME)
    assert json.loads(w.video_counter.path.read_text(encoding="utf-8"))["count"] == 1  # it is a new generation


def test_a_live_quote_that_differs_from_the_native_720p_price_stops_before_any_generation(tmp_path):
    w = world(tmp_path)
    w.page.quote_per_clip = 25
    answer = w.run(video_job(**{"pass": "native", "resolution": "720p", "expected_credits": 24}))
    assert answer["status"] == "stopped" and "24" in answer["message"] and "25" in answer["message"], answer
    assert "start_generation" not in w.actions()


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


class _PlaywrightLikePage:
    """Playwright's sync API marks every event handler with an attribute; a built-in bound method refuses one."""

    def __init__(self):
        self.handlers = {}

    def on(self, event, handler):
        setattr(handler, "_pw_impl_instance_", object())  # what wrap_handler does
        self.handlers[event] = handler


def test_real_page_wrapper_accepts_playwrights_handler_marking_and_keeps_downloads():
    page = _PlaywrightLikePage()
    wrapper = flow_driver.PlaywrightFlowPage(page, pause=lambda: None)
    page.handlers["download"]("first download")
    assert wrapper._downloads == ["first download"]


# ---- a freshly started window opens on Flow's project list, which has no prompt box (seen 2026-12-13) ----------

def test_a_window_on_the_project_list_opens_the_latest_project_before_the_picture_after_a_pause(tmp_path):
    w = world(tmp_path)
    w.page.project_open = False
    assert w.run(job_with("1-product.png"))["status"] == "ok"
    assert w.actions() == ["open_latest_project", "clear_prompt", "attach", "type_prompt", "start_generation"]
    first = w.events.index(("action", "open_latest_project"))
    assert w.events[first - 1][0] == "pause"


def test_a_window_already_in_a_project_opens_nothing_more(tmp_path):
    w = world(tmp_path)
    w.run(job_with())
    assert "open_latest_project" not in w.actions()
