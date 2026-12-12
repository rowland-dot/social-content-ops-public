"""The Flow video skill takes an approved storyboard through the draft pass (plan .scratch/flow-video-skill, issue 11).

Seams: the command line of skills/shared/scripts/flow_draft_pass.py (run in process so the fake helper can be put
in place) and the repository's skill validator on the new skill. The Flow helper's job interface (flow_video.submit
and flow_video.balance) is replaced by a fake, as in test_flow_video_provider.py; no test touches a real Flow window.
Storyboards are written in the key names storyboard_page.py writes, by the builders in test_storyboard_check.py.
Expected credit figures are literals from Google's published table, never recomputed from the code's own table.
The product is made up.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from tests.test_storyboard_check import PRODUCT, prompt, shot

ROOT = Path(__file__).resolve().parents[1]
SHARED = ROOT / "skills/shared/scripts"
SKILL = ROOT / "skills/builtin/flow-video/SKILL.md"
MP4 = b"\x00\x00\x00\x18ftypmp42DRAFTCLIP"
RESETS = "Resets 12 Jan at 9:02 am"


@pytest.fixture
def draft(monkeypatch, tmp_path):
    """flow_draft_pass with the helper replaced: submit() answers from a queue, balance() answers 10,050."""
    monkeypatch.syspath_prepend(str(SHARED))
    import flow_draft_pass
    import flow_video
    import output_paths

    monkeypatch.setattr(output_paths, "OUTPUTS_DIR", tmp_path / "outputs")  # the real path check, a scratch folder
    monkeypatch.chdir(tmp_path)
    for name in ("VIDEO_PROVIDER", "EASEL_FLOW_PYTHON"):
        monkeypatch.delenv(name, raising=False)
    seen = type("Seen", (), {})()
    seen.module, seen.jobs, seen.balance_reads = flow_draft_pass, [], 0
    seen.answers = []  # one entry per submit call: (balance_before, balance_after) or an exception to raise
    seen.out_dir = tmp_path / "outputs" / "brand" / "month" / "video"
    seen.folder = tmp_path / "plan"
    (seen.folder / "storyboard").mkdir(parents=True)

    def fake_submit(job, *, timeout=900):
        seen.jobs.append(job)
        answer = seen.answers[len(seen.jobs) - 1]
        if isinstance(answer, Exception):
            raise answer
        return flow_video.FlowClip(MP4, "Omni 1.2 Flash", *answer)

    def fake_balance(*, timeout=120):
        seen.balance_reads += 1
        return flow_video.FlowBalance(10050, RESETS)

    monkeypatch.setattr(flow_video, "submit", fake_submit)
    monkeypatch.setattr(flow_video, "balance", fake_balance)
    seen.flow_video = flow_video

    def board(shots):
        """Write the storyboard JSON and an approved still for every shot that names one."""
        (seen.folder / "storyboard.json").write_text(
            json.dumps({"do_not_edit": "test", "shots": shots}, ensure_ascii=False), encoding="utf-8")
        for one in shots:
            if one["still"]:
                (seen.folder / "storyboard" / one["still"]).write_bytes(b"\x89PNG\r\n\x1a\nSTILL")

    def command(name, *extra, product=PRODUCT):
        monkeypatch.setattr(sys, "argv", ["flow_draft_pass.py", name, str(seen.folder / "storyboard.json"),
                                          "--product-description", product, *extra])
        try:
            return seen.module.main()
        except SystemExit as stopped:
            return stopped.code

    def run(*extra, **kw):
        return command("run", "--out-dir", str(seen.out_dir), *extra, **kw)

    seen.board, seen.question, seen.run = board, lambda **kw: command("question", **kw), run
    return seen


def three_shots(**second):
    """An 8 s Omni shot, a 5 s Omni shot and an 8 s Veo shot: 8 + 5 + 5 = 18 draft credits."""
    return [shot("01", seconds=8, still="a.png"),
            shot("02", seconds=5, still="b.png", move="partial orbit", **second),
            shot("03", seconds=8, still="c.png", move="crane up", model="veo-3.1-lite")]


def assert_nothing_sent(draft, capsys, code):
    """A refusal: exit 2, a message on stderr, the helper never called (no clip job, no balance read), nothing saved."""
    assert code == 2
    assert capsys.readouterr().err.strip()
    assert draft.jobs == [] and draft.balance_reads == 0
    assert not draft.out_dir.exists()


# ---- seam 1: the approval question ---------------------------------------------------------------------------

def test_the_question_gives_the_shot_count_each_shots_credits_the_total_and_the_balance(draft, capsys):
    draft.board(three_shots())
    assert draft.question() == 0
    out = capsys.readouterr().out
    assert "3 shots" in out
    assert "shot-01: 8 s, omni-1.2-flash 360p = 8 credits" in out
    assert "shot-02: 5 s, omni-1.2-flash 360p = 5 credits" in out
    assert "shot-03: 8 s, veo-3.1-lite 720p = 5 credits" in out
    assert "total = 18 credits" in out
    assert "10,050 Google Flow credits" in out and RESETS in out
    assert draft.jobs == []  # reading the balance spends nothing and makes no clip


def test_a_balance_that_cannot_be_read_ends_the_question_with_flows_message_and_no_figures(draft, monkeypatch, capsys):
    def stopped(*, timeout=120):
        raise draft.flow_video.FlowError("Flow 出现了人机验证（captcha），已停止。")

    monkeypatch.setattr(draft.flow_video, "balance", stopped)
    draft.board(three_shots())
    assert draft.question() == 1
    captured = capsys.readouterr()
    assert "captcha" in captured.err and "total" not in captured.out


# ---- seam 2: the draft pass with the owner's yes -------------------------------------------------------------

def test_the_draft_pass_saves_one_clip_per_shot_in_shot_order_and_reports_balances_and_credits_per_shot_and_in_total(
        draft, capsys):
    draft.answers = [(10050, 10042), (10042, 10037), (10037, 10032)]
    draft.board(three_shots())
    assert draft.run("--yes-draft") == 0
    assert [p.name for p in sorted(draft.out_dir.iterdir())] == ["shot-01.mp4", "shot-02.mp4", "shot-03.mp4"]
    assert all(p.read_bytes() == MP4 for p in draft.out_dir.iterdir())
    assert [(j["pass"], j["model"], j["resolution"], j["seconds"], j["output_count"], j["silent"])
            for j in draft.jobs] == [("draft", "omni-1.2-flash", "360p", 8, 1, True),
                                     ("draft", "omni-1.2-flash", "360p", 5, 1, True),
                                     ("draft", "veo-3.1-lite", "720p", 8, 1, True)]
    assert [j["start_frame"]["name"] for j in draft.jobs] == ["a.png", "b.png", "c.png"]
    assert all(j["pass_credits"] == 18 and j["ratio"] == "9:16" for j in draft.jobs)  # the pass sum, so a short balance stops early
    out = capsys.readouterr().out
    assert "shot-01.mp4 · balance before 10,050 · balance after 10,042 · credits used 8" in out
    assert "shot-02.mp4 · balance before 10,042 · balance after 10,037 · credits used 5" in out
    assert "shot-03.mp4 · balance before 10,037 · balance after 10,032 · credits used 5" in out
    assert "3 clips · balance before 10,050 · balance after 10,032 · credits used 18" in out


def test_each_shots_motion_prompt_is_what_flow_is_asked_to_make(draft):
    draft.answers = [(None, None)] * 3
    draft.board(three_shots())
    assert draft.run("--yes-draft") == 0
    assert [j["prompt"] for j in draft.jobs] == [prompt("slow push-in"), prompt("partial orbit"), prompt("crane up")]


def test_the_size_comes_from_the_caller_not_from_the_script(draft):
    draft.answers = [(None, None)]
    draft.board([shot("01", still="a.png")])
    assert draft.run("--yes-draft", "--ratio", "16:9") == 0
    assert draft.jobs[0]["ratio"] == "16:9"


# ---- seam 3: refusals come before the helper is called -------------------------------------------------------

def test_a_run_without_the_owners_yes_is_refused(draft, capsys):
    draft.board(three_shots())
    assert_nothing_sent(draft, capsys, draft.run())


def test_a_storyboard_that_does_not_pass_the_check_is_refused_by_the_run_and_by_the_question(draft, capsys):
    draft.board(three_shots(motion=prompt("partial orbit", product="a different tub")))  # no fixed product description
    assert_nothing_sent(draft, capsys, draft.run("--yes-draft"))
    assert draft.question() == 2
    assert "分镜检查" in capsys.readouterr().err and draft.balance_reads == 0


def test_a_shot_whose_still_is_missing_is_refused_and_no_earlier_shot_is_made(draft, capsys):
    draft.board(three_shots())
    (draft.folder / "storyboard" / "c.png").unlink()  # the third shot's approved still is not there
    code = draft.run("--yes-draft")
    assert "shot-03" in capsys.readouterr().err
    assert code == 2 and draft.jobs == [] and draft.balance_reads == 0 and not draft.out_dir.exists()


def test_a_shot_with_no_still_named_in_the_storyboard_is_refused(draft, capsys):
    draft.board([shot("01", still="a.png"), shot("02", still=None)])
    assert_nothing_sent(draft, capsys, draft.run("--yes-draft"))


def test_a_veo_shot_of_5_s_is_refused_before_the_earlier_shots_are_made(draft, capsys):
    draft.board([shot("01", still="a.png"), shot("02", still="b.png", seconds=5, model="veo-3.1-lite")])
    assert_nothing_sent(draft, capsys, draft.run("--yes-draft"))


def test_two_shots_with_one_number_are_refused_so_no_clip_is_overwritten(draft, capsys):
    draft.board([shot("01", still="a.png"), shot("01", still="b.png")])
    assert_nothing_sent(draft, capsys, draft.run("--yes-draft"))


# ---- seam 4: the first failed shot stops the run -------------------------------------------------------------

@pytest.mark.parametrize("stop", ["refusal", "no_credits"])
def test_the_first_failed_shot_stops_the_run_and_no_shot_is_submitted_twice(draft, monkeypatch, capsys, stop):
    reason = "This video couldn't be generated. It may include a prominent person."
    failure = (draft.flow_video.FlowError(f"Flow 拒绝或没能做出这一段。Flow 说：{reason} 已停止。") if stop == "refusal"
               else draft.flow_video.FlowNoCredits("Flow 的积分不够：现有 5，这一遍要 8，已停止，没有出片。", RESETS))
    draft.answers = [(10050, 10042), failure, (10042, 10037)]
    started = []
    import ai_video
    for name in list(ai_video.GENERATORS):  # every route but Flow records itself if it is ever started
        if name != "flow":
            monkeypatch.setitem(ai_video.GENERATORS, name, lambda *a, _name=name: started.append(_name))
    draft.board(three_shots())
    assert draft.run("--yes-draft") == 1
    err = capsys.readouterr().err
    assert (reason if stop == "refusal" else RESETS) in err and "shot-02" in err
    assert len(draft.jobs) == 2, "shot 3 is never started and shot 2 is never sent again"
    assert [p.name for p in draft.out_dir.iterdir()] == ["shot-01.mp4"]
    assert started == []


def test_a_return_that_is_not_an_original_mp4_stops_the_run_and_saves_nothing_for_that_shot(draft, monkeypatch, capsys):
    monkeypatch.setattr(draft.flow_video, "submit",
                        lambda job, *, timeout=900: draft.flow_video.FlowClip(b"GIF89a-preview", "Omni", 1, 1))
    draft.board(three_shots())
    assert draft.run("--yes-draft") == 1
    assert "MP4" in capsys.readouterr().err
    assert not list(draft.out_dir.glob("*.mp4"))


# ---- seam 5: the skill ---------------------------------------------------------------------------------------

def validator():
    spec = importlib.util.spec_from_file_location("validate_skills", ROOT / "scripts" / "validate_skills.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_new_skill_passes_the_repositorys_skill_validator():
    assert validator().validate(SKILL) == []
    assert validator().validate_output_layout_references() == []


def test_the_seedance_and_libtv_skills_are_untouched():
    shown = subprocess.run(["git", "-c", "safe.directory=*", "rev-parse", "--verify", "main"], cwd=ROOT, capture_output=True, text=True)
    if shown.returncode != 0:
        pytest.skip("no main branch to compare with")
    changed = subprocess.run(["git", "-c", "safe.directory=*", "diff", "--name-only", "main", "--", "skills/builtin/ai-video-gen",
                              "skills/builtin/libtv-cli"], cwd=ROOT, capture_output=True, text=True)
    assert changed.returncode == 0 and changed.stdout.strip() == ""
