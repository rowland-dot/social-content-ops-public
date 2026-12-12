"""Flow video provider (plan .scratch/flow-video-skill, issue 02): credit sums and refusals come before any browser call.

Seam: the Flow helper's job interface (flow_video.submit), replaced here by a fake. Tests drive ai_video.py's command
line (in process, so the fake can be put in place) and check what a user sees: the readiness lines, the credit
figures, the refusal message, the job handed to the fake. Expected values are literals from the ticket or Google's
published table, never recomputed from the code's own table. No test touches a real Flow window or Chrome.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

MP4 = b"\x00\x00\x00\x18ftypmp42ORIGINALCLIP"  # an original MP4 starts with an "ftyp" box
GIF = b"GIF89a-the-270p-animated-preview"

REPO = Path(__file__).resolve().parents[1]
SHARED = REPO / "skills/shared/scripts"
AI_VIDEO = SHARED / "ai_video.py"


@pytest.fixture
def video(monkeypatch, tmp_path):
    """ai_video imported with Flow's helper replaced by a recorder that hands back a small clip."""
    monkeypatch.syspath_prepend(str(SHARED))
    import ai_video
    import flow_image
    import flow_video

    import output_paths

    monkeypatch.setattr(output_paths, "OUTPUTS_DIR", tmp_path / "outputs")  # the real path check, a scratch folder
    monkeypatch.chdir(tmp_path)
    for name in ("VIDEO_PROVIDER", "EASEL_FLOW_PYTHON"):
        monkeypatch.delenv(name, raising=False)
    seen = type("Seen", (), {})()
    seen.calls, seen.bytes, seen.balances = [], MP4, (None, None)
    seen.ai_video, seen.flow_image, seen.flow_video = ai_video, flow_image, flow_video

    def fake_submit(job, *, timeout=900):
        seen.calls.append(job)
        return flow_video.FlowClip(seen.bytes, "Omni 1.2 Flash", *seen.balances)

    seen.real_submit = flow_video.submit  # for the tests that go through the helper hand-over (flow_image.send, faked)
    monkeypatch.setattr(flow_video, "submit", fake_submit)

    def run(*argv):
        monkeypatch.setattr(sys, "argv", ["ai_video.py", *argv])
        try:
            return seen.ai_video.main()
        except SystemExit as stopped:
            return stopped.code

    seen.run = run
    seen.out = tmp_path / "outputs" / "flow-trial" / "shot-1.mp4"
    seen.still = tmp_path / "still.png"
    seen.still.write_bytes(b"\x89PNG\r\n\x1a\nSTILL")

    def clip(*extra, seconds="8", resolution="360p", phase="draft"):
        """image2video through the flow provider, one shot, with whatever yes flags the test passes."""
        return run("image2video", "--provider", "flow", "--image", str(seen.still), "--prompt", "slow push-in",
                   "--duration", seconds, "--ratio", "9:16", "--resolution", resolution, "--pass", phase,
                   "-o", str(seen.out), *extra)

    seen.clip = clip
    return seen


# ---- seam: check reports ready or not without a key and without opening a window -------------------------------

def test_check_for_flow_is_not_ready_without_the_windows_helper_and_asks_for_no_key(tmp_path):
    (tmp_path / "empty-bin").mkdir()
    env = {"PATH": str(tmp_path / "empty-bin"), "HOME": str(tmp_path)}  # no Windows Python, no key
    done = subprocess.run([sys.executable, str(AI_VIDEO), "check", "--provider", "flow"], env=env, cwd=tmp_path,
                          capture_output=True, text=True, timeout=60)
    assert done.returncode == 1, done.stdout + done.stderr
    assert "provider = flow" in done.stdout
    assert "Windows" in done.stdout and "Python" in done.stdout and "Chrome" in done.stdout
    assert "API_KEY" not in done.stdout


def test_check_for_flow_is_ready_when_the_helper_says_so(video, capsys, monkeypatch):
    monkeypatch.setattr(video.flow_image, "check", lambda: (True, "flow = py.exe -3.11"))
    assert video.run("check", "--provider", "flow") == 0
    out = capsys.readouterr().out
    assert "provider = flow" in out and "flow = py.exe -3.11" in out
    assert video.calls == []


def test_the_model_registry_lists_flow_as_a_video_choice_with_no_keys(monkeypatch):
    monkeypatch.syspath_prepend(str(SHARED))
    import model_registry

    assert "flow" in model_registry.provider_ids("video")
    assert model_registry.provider_required_env("video")["flow"] == ()


# ---- seam: one price table, and a credits command that sums it ----------------------------------------------

OMNI, VEO = "omni-1.2-flash", "veo-3.1-lite"


def total(video, capsys, model, resolution, phase, *seconds):
    """What `credits` prints as the sum, as a number."""
    assert video.run("credits", "--model", model, "--resolution", resolution, "--pass", phase,
                     "--shots", *map(str, seconds)) == 0
    out = capsys.readouterr().out
    [line] = [ln for ln in out.splitlines() if ln.startswith("total")]
    return int(line.split("=")[1].split()[0]), out


@pytest.mark.parametrize("model, resolution, phase, seconds, credits", [
    (OMNI, "360p", "draft", [8], 8),          # the ticket's example: an 8 s Omni draft at 360p
    (OMNI, "360p", "draft", [10], 10),        # 1 credit a second up to 10 s
    # Google's table: only the seconds past the tenth cost the higher rate (research, section 2.2, rows for Omni 1.2)
    (OMNI, "360p", "draft", [12], 14),        # 10 x 1 + 2 x 2
    (OMNI, "360p", "draft", [15], 20),        # 10 x 1 + 5 x 2 (Google's own quote for 15 s)
    (OMNI, "720p", "native", [8], 24),        # the ticket's example: an 8 s native 720p render
    (OMNI, "720p", "native", [10], 30),       # 3 a second up to 10 s
    (OMNI, "720p", "native", [12], 42),       # 10 x 3 + 2 x 6
    (OMNI, "720p", "native", [15], 60),       # 10 x 3 + 5 x 6 (Google's own quote for 15 s)
    (OMNI, "720p", "upscale", [8], 0),        # upscale to 720p is free for 1 to 10 s
    (OMNI, "1080p", "upscale", [10], 0),      # upscale to 1080p is free for 1 to 10 s
    (OMNI, "1080p", "upscale", [12], 2),      # 1 credit a second past 10 s
    (OMNI, "1080p", "upscale", [15], 5),
    (OMNI, "4k", "upscale", [8], 50),         # 4K is 50 flat for 1 to 10 s
    (OMNI, "4k", "upscale", [5, 8], 100),     # flat per clip, not per second
    (OMNI, "4k", "upscale", [12], 60),        # 50 + 5 a second past 10 s
    (VEO, "720p", "draft", [8], 5),           # Veo 3.1 Lite is 5 a clip
    (VEO, "720p", "draft", [4, 6, 8], 15),
    (OMNI, "360p", "draft", [8, 8, 5], 21),   # a list of shots is summed
])
def test_credits_match_googles_published_figures(video, capsys, model, resolution, phase, seconds, credits):
    assert total(video, capsys, model, resolution, phase, *seconds)[0] == credits


def test_credits_says_each_shots_figure_before_the_sum(video, capsys):
    _, out = total(video, capsys, OMNI, "360p", "draft", 8, 5)
    assert "shot 1" in out and "8 s" in out and "shot 2" in out and "5 s" in out
    assert "total = 13 credits" in out


def test_credits_refuses_a_figure_google_has_not_published(video, capsys):
    assert video.run("credits", "--model", OMNI, "--resolution", "1080p", "--pass", "upscale",
                     "--shots", "16") == 1
    assert "not published" in capsys.readouterr().err
    assert video.run("credits", "--model", OMNI, "--resolution", "360p", "--pass", "draft",
                     "--shots", "16") == 1
    assert "not published" in capsys.readouterr().err


# ---- seam: refusals come before the helper is called ----------------------------------------------------------

def refused(video, capsys, code, *needles):
    assert code == 1
    err = capsys.readouterr().err
    for needle in needles:
        assert needle in err, err
    assert video.calls == [], "the helper must not be called"
    assert not video.out.exists()


def test_an_11_s_clip_is_refused_even_with_every_yes(video, capsys):
    code = video.clip("--yes-draft", "--yes-upscale", "--shot", "shot-1", "--yes-shot", "shot-1", seconds="11")
    refused(video, capsys, code, "11 s", "10 s")


def test_a_draft_pass_without_its_yes_is_refused(video, capsys):
    refused(video, capsys, video.clip(), "draft pass", "yes")


def upscale_refused(drafts, capsys, code, *needles):
    """refused(), minus its check on video.out, which is one of this fixture's drafts."""
    assert code == 1
    err = capsys.readouterr().err
    assert all(needle in err for needle in needles), err
    assert drafts.calls == [], "the helper must not be called"
    assert sorted(p.name for p in drafts.folder.iterdir()) == ["shot-1.mp4", "shot-2.mp4", "shot-3.mp4"]


def test_a_native_720p_request_without_a_yes_for_that_shot_is_refused(video, capsys):
    code = video.clip("--yes-draft", "--shot", "shot-2", resolution="720p", phase="native")
    refused(video, capsys, code, "native 720p", "yes for this shot", "shot-2")


def test_a_yes_for_shot_2_does_not_let_shot_3_run_a_native_720p_render(video, capsys):
    code = video.clip("--shot", "shot-3", "--yes-shot", "shot-2", resolution="720p", phase="native")
    refused(video, capsys, code, "native 720p", "yes for this shot", "shot-3")


def test_a_native_720p_request_that_names_no_shot_is_refused_even_with_a_yes_for_a_shot(video, capsys):
    code = video.clip("--yes-shot", "shot-2", resolution="720p", phase="native")
    refused(video, capsys, code, "native 720p", "yes for this shot")


def test_an_upscale_through_image2video_is_refused_and_points_to_the_upscale_command(video, capsys):
    # tidy-up from ticket 06: an upscale lifts a saved draft and is saved beside it, so it has one route only
    for resolution in ("1080p", "4k"):
        code = video.clip("--yes-draft", "--yes-upscale", "--shot", "shot-2", "--yes-shot", "shot-2",
                          resolution=resolution, phase="upscale")
        refused(video, capsys, code, "upscale command")


def test_a_clip_with_no_start_frame_is_refused_because_text_to_video_is_out_of_scope(video, capsys):
    code = video.run("text2video", "--provider", "flow", "--prompt", "x", "-o", str(video.out))
    refused(video, capsys, code, "start frame")


# ---- seam: a request that passes every gate becomes one job for the helper -----------------------------------

def test_a_passing_draft_request_hands_the_helper_a_job_with_output_count_1_and_silent_clips(video, capsys):
    import base64

    assert video.clip("--yes-draft") == 0
    [job] = video.calls
    assert job["kind"] == "video" and job["pass"] == "draft"
    assert job["model"] == "omni-1.2-flash" and job["resolution"] == "360p"
    assert job["seconds"] == 8 and job["output_count"] == 1 and job["silent"] is True
    assert job["prompt"] == "slow push-in" and job["ratio"] == "9:16"
    assert job["start_frame"]["name"] == "still.png"
    assert base64.b64decode(job["start_frame"]["data_b64"]) == video.still.read_bytes()
    assert video.out.read_bytes() == MP4
    assert "8 credits" in capsys.readouterr().err
    assert job["expected_credits"] == 8  # the price table's figure, for the helper to hold Flow's live quote against


def test_a_native_720p_render_runs_for_the_named_shot_on_that_shots_yes_and_shows_24_credits_and_the_balance(
        video, capsys):
    video.balances = (10050, 10026)
    video.out = video.out.with_name("shot-2-720p.mp4")
    assert video.clip("--shot", "shot-2", "--yes-shot", "shot-2", resolution="720p", phase="native") == 0
    [job] = video.calls
    assert (job["pass"], job["resolution"], job["seconds"], job["expected_credits"]) == ("native", "720p", 8, 24)
    assert job["pass_credits"] == 24 and job["prompt"] == "slow push-in" and "start_frame" in job
    assert video.out.read_bytes() == MP4
    err = capsys.readouterr().err
    assert "24 credits" in err and "balance before 10,050" in err and "balance after 10,026" in err
    assert "credits used 24" in err


@pytest.mark.parametrize("seconds", ["4", "9", "10"])
def test_a_length_outside_5_to_8_s_is_allowed_but_warned(video, capsys, seconds):
    assert video.clip("--yes-draft", seconds=seconds) == 0
    assert "5 to 8 s" in capsys.readouterr().err
    assert len(video.calls) == 1


def test_a_length_inside_5_to_8_s_is_not_warned(video, capsys):
    assert video.clip("--yes-draft", seconds="6") == 0
    assert "5 to 8 s" not in capsys.readouterr().err


def test_flow_clips_are_silent_so_the_capability_entry_says_no_native_audio(video, capsys):
    assert video.run("capabilities", "--provider", "flow") == 0
    assert '"native_audio": false' in capsys.readouterr().out


# ---- ticket 04: the clip is saved by shot, and the run reports the credits it used -----------------------------

def test_the_clip_is_saved_as_the_original_mp4_in_the_videos_own_folder_named_by_shot(video, capsys):
    video.out = video.out.with_name("shot-3.mp4")
    assert video.clip("--yes-draft") == 0
    assert video.out.parent.name == "flow-trial" and video.out.read_bytes() == MP4
    assert [p.name for p in video.out.parent.iterdir()] == ["shot-3.mp4"]
    assert str(video.out) in capsys.readouterr().out


def test_a_preview_or_gif_is_never_saved_as_the_clip(video, capsys):
    video.bytes = GIF
    assert video.clip("--yes-draft") == 1
    assert "MP4" in capsys.readouterr().err
    assert not video.out.exists()


def test_the_run_prints_balance_before_balance_after_and_the_credits_actually_used(video, capsys):
    video.balances = (10050, 10042)
    assert video.clip("--yes-draft") == 0
    err = capsys.readouterr().err
    assert "balance before 10,050" in err and "balance after 10,042" in err and "credits used 8" in err


def test_a_balance_that_could_not_be_read_afterwards_is_said_so_and_the_clip_is_still_saved(video, capsys):
    video.balances = (10050, None)
    assert video.clip("--yes-draft") == 0
    err = capsys.readouterr().err
    assert "balance before 10,050" in err and "balance after not read" in err and "credits used not known" in err
    assert video.out.read_bytes() == MP4


def test_a_stop_from_flow_ends_the_run_with_its_message_and_writes_no_clip(video, capsys, monkeypatch):
    def stopped(job, *, timeout=900):
        raise video.flow_video.FlowError("Flow 出现了人机验证（captcha），已停止。")

    monkeypatch.setattr(video.flow_video, "submit", stopped)
    assert video.clip("--yes-draft") == 1
    assert "captcha" in capsys.readouterr().err
    assert not video.out.exists()


# ---- ticket 03: the balance command, through the helper's job interface replaced by a fake -------------------

@pytest.fixture
def helper(video, monkeypatch):
    """flow_image.send (the hand-over to the Windows helper) replaced by a recorder that answers like the helper."""
    helper = type("Helper", (), {})()
    helper.jobs, helper.answer = [], {"status": "ok", "balance": 10050, "resets": "Resets 12 Jan at 9:02 am"}

    def fake_send(job, timeout):
        helper.jobs.append(job)
        return helper.answer

    monkeypatch.setattr(video.flow_image, "send", fake_send)
    return helper


def test_the_balance_command_prints_the_credits_and_flows_own_reset_words(video, helper, capsys):
    assert video.run("balance") == 0
    out = capsys.readouterr().out
    assert "10,050 Google Flow credits" in out and "Resets 12 Jan at 9:02 am" in out


def test_the_balance_command_hands_the_helper_a_read_only_job_and_generates_nothing(video, helper):
    assert video.run("balance") == 0
    assert helper.jobs == [{"kind": "balance"}]  # no prompt, no start frame, no model: nothing to generate
    assert video.calls == []  # the clip hand-over was never used
    assert not video.out.exists()


def test_a_stop_from_the_helper_ends_the_balance_command_with_its_message_and_prints_no_figure(video, helper, capsys):
    helper.answer = {"status": "stopped", "message": "Flow 出现了人机验证（captcha），已停止。"}
    assert video.run("balance") == 1
    captured = capsys.readouterr()
    assert "captcha" in captured.err and "credits" not in captured.out


# ---- ticket 05: the run stops when the credits run out or Flow refuses, and never moves to another route ----------

RESET = "Resets 12 Jan at 9:02 am"


@pytest.fixture
def no_other_route(video, monkeypatch):
    """Every provider but Flow is made to record itself if it is ever started (Seedance, LibTV-style or any paid route)."""
    started = []
    for name in list(video.ai_video.GENERATORS):
        if name != "flow":
            monkeypatch.setitem(video.ai_video.GENERATORS, name, lambda *a, _name=name: started.append(_name))
    return started


def test_no_credits_from_the_helper_stops_the_command_naming_the_reset_date_and_starts_no_other_provider(
        video, helper, monkeypatch, capsys, no_other_route):
    monkeypatch.setattr(video.flow_video, "submit", video.real_submit)
    helper.answer = {"status": "no_credits", "message": "Flow 的积分不够：现有 5，这一遍要 8，已停止，没有出片。", "reset": RESET}
    assert video.clip("--yes-draft") == 1
    err = capsys.readouterr().err
    assert RESET in err and "Seedance" in err and "LibTV" in err  # the date, and a plain word that no other route is used
    assert len(helper.jobs) == 1 and no_other_route == [] and not video.out.exists()


def test_the_pass_credit_sum_travels_with_the_job_and_defaults_to_the_clips_own_credits(video):
    assert video.clip("--yes-draft", "--pass-credits", "21") == 0
    assert video.clip("--yes-draft") == 0
    assert [job["pass_credits"] for job in video.calls] == [21, 8]


def test_a_refused_generation_ends_the_command_with_flows_own_reason_and_the_shot_is_sent_only_once(
        video, helper, monkeypatch, capsys, no_other_route):
    reason = "This video couldn't be generated. It may include a prominent person."
    monkeypatch.setattr(video.flow_video, "submit", video.real_submit)
    helper.answer = {"status": "stopped", "message": f"Flow 拒绝或没能做出这一段。Flow 说：{reason} 已停止。"}
    assert video.clip("--yes-draft") == 1
    assert reason in capsys.readouterr().err
    assert len(helper.jobs) == 1, "the refused shot must not be submitted a second time"
    assert no_other_route == [] and not video.out.exists()


# ---- ticket 06: approved drafts are upscaled to 1080p for free, behind a second yes ---------------------------------

UPSCALED = b"\x00\x00\x00\x18ftypmp42UPSCALED1080P"


@pytest.fixture
def drafts(video):
    """Three saved drafts beside each other (shot-1 to shot-3); the fake helper hands back a 1080p clip."""
    folder = video.out.parent
    folder.mkdir(parents=True)
    for n in (1, 2, 3):
        (folder / f"shot-{n}.mp4").write_bytes(MP4)
    video.bytes = UPSCALED

    def upscale(*extra, approve=("shot-1", "shot-2")):
        argv = ["upscale", "--provider", "flow", "--duration", "8"]
        for n in (1, 2, 3):  # each draft with the motion prompt that made it: the helper finds the draft by that
            argv += ["--draft", str(folder / f"shot-{n}.mp4"), f"motion {n}"]
        for shot in approve:
            argv += ["--approve", shot]
        return video.run(*argv, *extra)

    video.upscale, video.folder = upscale, folder
    return video


def test_an_approved_draft_becomes_a_1080p_clip_saved_by_shot_beside_its_draft_and_an_unapproved_one_is_left_alone(
        drafts, capsys):
    assert drafts.upscale("--yes-upscale") == 0
    assert (drafts.folder / "shot-1-1080p.mp4").read_bytes() == UPSCALED
    assert (drafts.folder / "shot-2-1080p.mp4").read_bytes() == UPSCALED
    assert not (drafts.folder / "shot-3-1080p.mp4").exists()  # shot 3 was not approved
    assert [(j["pass"], j["resolution"], j["prompt"]) for j in drafts.calls] == [
        ("upscale", "1080p", "motion 1"), ("upscale", "1080p", "motion 2")]
    assert all(j["expected_credits"] == 0 and "start_frame" not in j for j in drafts.calls)
    assert sorted(p.name for p in drafts.folder.iterdir()) == [
        "shot-1-1080p.mp4", "shot-1.mp4", "shot-2-1080p.mp4", "shot-2.mp4", "shot-3.mp4"]  # the drafts are untouched
    assert str(drafts.folder / "shot-1-1080p.mp4") in capsys.readouterr().out


def test_an_upscale_pass_without_its_own_yes_is_refused_and_the_draft_pass_yes_does_not_cover_it(drafts, capsys):
    for extra in ((), ("--yes-draft",)):
        upscale_refused(drafts, capsys, drafts.upscale(*extra), "upscale pass", "its own yes")


def test_the_upscale_pass_shows_the_credit_sum_of_0_and_reports_balance_before_and_after_and_credits_used(drafts, capsys):
    drafts.balances = (10050, 10050)  # a 1080p upscale up to 10 s takes no credits
    assert drafts.upscale("--yes-upscale") == 0
    err = capsys.readouterr().err
    assert "upscale pass" in err and "2 clips" in err and "0 credits" in err  # the sum, shown before anything is sent
    assert "balance before 10,050" in err and "balance after 10,050" in err and "credits used 0" in err


def test_a_stalled_export_stops_the_pass_with_flows_plain_message_and_nothing_is_tried_again(drafts, capsys, monkeypatch):
    tried = []

    def stalled(job, *, timeout=900):
        tried.append(job["prompt"])
        raise drafts.flow_video.FlowError("Flow 超过 60 秒还没画好，已停止。 Flow did not finish within 60 seconds.")

    monkeypatch.setattr(drafts.flow_video, "submit", stalled)
    assert drafts.upscale("--yes-upscale") == 1
    assert "60" in capsys.readouterr().err
    assert tried == ["motion 1"]  # the second approved draft is not started, and the first is not asked for again
    assert not list(drafts.folder.glob("*-1080p.mp4"))


@pytest.mark.parametrize("approve", [(), ("shot-9",)])
def test_a_pass_with_no_approved_draft_or_an_approval_for_a_draft_that_does_not_exist_is_refused(drafts, capsys, approve):
    code = drafts.upscale("--yes-upscale", approve=approve)
    upscale_refused(drafts, capsys, code, "approved" if not approve else "shot-9")


# ---- ticket 07: a 4K upscale or a native 720p re-render runs only on a yes for that shot -----------------------------

UPSCALED_4K = b"\x00\x00\x00\x18ftypmp42UPSCALED4K"


def test_a_4k_upscale_runs_for_the_named_shot_only_on_that_shots_yes_and_shows_50_credits_and_the_balance(drafts, capsys):
    drafts.bytes = UPSCALED_4K
    drafts.balances = (10050, 10000)
    assert drafts.upscale("--resolution", "4k", "--yes-shot", "shot-2", approve=("shot-2",)) == 0
    assert (drafts.folder / "shot-2-4k.mp4").read_bytes() == UPSCALED_4K
    assert not list(drafts.folder.glob("shot-1-*")) and not list(drafts.folder.glob("shot-3-*"))
    [job] = drafts.calls
    assert (job["pass"], job["resolution"], job["prompt"], job["expected_credits"]) == ("upscale", "4k", "motion 2", 50)
    assert job["pass_credits"] == 50 and "start_frame" not in job
    captured = capsys.readouterr()
    assert "4k" in captured.err and "50 credits" in captured.err  # the figure, shown before anything is sent
    assert "balance before 10,050" in captured.err and "balance after 10,000" in captured.err
    assert "credits used 50" in captured.err and str(drafts.folder / "shot-2-4k.mp4") in captured.out


@pytest.mark.parametrize("yes", [(), ("--yes-upscale",), ("--yes-draft", "--yes-upscale")])
def test_a_4k_upscale_without_a_yes_for_that_shot_is_refused_whatever_other_yes_is_passed(drafts, capsys, yes):
    code = drafts.upscale("--resolution", "4k", *yes, approve=("shot-2",))
    upscale_refused(drafts, capsys, code, "4K upscale", "yes for this shot", "shot-2")


def test_a_yes_for_shot_2_does_not_let_shot_3_run_a_4k_upscale_and_nothing_runs_for_shot_2_either(drafts, capsys):
    code = drafts.upscale("--resolution", "4k", "--yes-shot", "shot-2", approve=("shot-2", "shot-3"))
    upscale_refused(drafts, capsys, code, "4K upscale", "yes for this shot", "shot-3")


def test_a_yes_for_shot_2_alone_lets_shot_2_run_and_shot_3_has_to_be_asked_for_by_name(drafts):
    drafts.bytes = UPSCALED_4K
    assert drafts.upscale("--resolution", "4k", "--yes-shot", "shot-2", "--yes-shot", "shot-3",
                          approve=("shot-2", "shot-3")) == 0
    assert [j["prompt"] for j in drafts.calls] == ["motion 2", "motion 3"]
    assert [j["pass_credits"] for j in drafts.calls] == [100, 100]  # the pass sum, 2 x 50, so a short balance stops at shot 2


def test_the_upscale_pass_never_adds_a_4k_job_by_itself_even_when_a_shot_has_a_yes(drafts):
    # the default size is 1080p: a yes for a shot's 4K does not turn the free pass into the 50-credit one
    assert drafts.upscale("--yes-upscale", "--yes-shot", "shot-1") == 0
    assert [(j["resolution"], j["expected_credits"]) for j in drafts.calls] == [("1080p", 0), ("1080p", 0)]


def test_the_draft_pass_makes_only_a_draft_and_never_a_4k_or_native_job(video):
    # pins existing behaviour (ticket 04): the one draft request hands the helper one 360p draft job and nothing else
    assert video.clip("--yes-draft", "--shot", "shot-2", "--yes-shot", "shot-2") == 0
    assert [(j["pass"], j["resolution"]) for j in video.calls] == [("draft", "360p")]


# ---- ticket 08: Veo 3.1 Lite is a second model choice, with its own length and resolution gates ------------------------

@pytest.mark.parametrize("seconds", ["4", "6", "8"])
def test_a_veo_request_at_4_6_or_8_s_hands_the_helper_a_job_naming_veo_720p_one_output_silent_and_5_credits(
        video, capsys, seconds):
    # pins existing behaviour (tickets 02 and 04): the price table and the job already carry Veo; this keeps them so
    assert video.clip("--yes-draft", "--model", VEO, seconds=seconds, resolution="720p") == 0
    [job] = video.calls
    assert (job["model"], job["resolution"], job["output_count"], job["silent"]) == (VEO, "720p", 1, True)
    assert job["seconds"] == int(seconds) and job["expected_credits"] == 5
    assert "5 credits" in capsys.readouterr().err


@pytest.mark.parametrize("seconds", ["5", "10"])
def test_a_veo_request_at_5_s_or_10_s_is_refused_with_a_plain_message_and_the_helper_is_not_called(
        video, capsys, seconds):
    code = video.clip("--yes-draft", "--model", VEO, seconds=seconds, resolution="720p")
    refused(video, capsys, code, f"{seconds} s", "4, 6 or 8 s")


def test_a_veo_request_at_360p_is_refused_with_a_plain_message_and_the_helper_is_not_called(video, capsys):
    code = video.clip("--yes-draft", "--model", VEO, seconds="8", resolution="360p")
    refused(video, capsys, code, "360p", "720p only")


def test_omni_requests_still_take_5_s_and_10_s_and_360p(video):
    # pins existing behaviour (ticket 04): the Veo gates must not reach Omni
    assert video.clip("--yes-draft", seconds="5") == 0
    assert video.clip("--yes-draft", seconds="10") == 0
    assert [(j["model"], j["resolution"], j["seconds"]) for j in video.calls] == [
        ("omni-1.2-flash", "360p", 5), ("omni-1.2-flash", "360p", 10)]
