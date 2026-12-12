#!/usr/bin/env python3
"""flow_draft_pass.py — the Flow draft pass over an approved storyboard (plan .scratch/flow-video-skill, issue 11).

Two commands, one set of gates. Both refuse before the Flow helper is called when the storyboard check does not pass,
when two shots share a number, when a shot's still is not a file, or when a shot's length or model is one the draft
pass cannot make. Exit 2 is a refusal; exit 1 is a run Flow stopped (or a balance that could not be read).

    question  prints what the owner is asked: the shot count, each shot's draft credits, the total and the balance.
              It reads the balance (read-only) and generates nothing.
    run       with the owner's yes (--yes-draft, passed in after the question tool's answer; nothing here asks),
              makes one 360p draft per shot, one at a time, in shot order, saved as <out-dir>/shot-<number>.mp4, and
              reports balance before and after and credits used for each shot and for the pass. The first shot that
              fails stops the pass: it is not sent again, the shots after it are not started, and no other route is tried.

Credits come from the one price table in flow_video.py; clips come from ai_video.py's flow provider.

Usage:
    flow_draft_pass.py question <storyboard.json> --product-description "<the one fixed product description>"
    flow_draft_pass.py run <storyboard.json> --product-description "..." --out-dir outputs/<brand>/<month>/<video> --yes-draft
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import ai_video
import flow_video
from output_paths import OutputPathError, validate_output_path

HERE = Path(__file__).resolve().parent
DEFAULT_STILLS_FOLDER = "storyboard"  # beside the storyboard JSON, as storyboard_page.py writes the stills


def _die(msg: str, code: int = 2) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


def draft_resolution(model: str) -> str:
    """The draft is the 360p clip where the model has one, else its 720p clip (as storyboard_page.py counts it)."""
    return "360p" if "360p" in flow_video.PRICES[model]["generate"] else "720p"


def shots_to_draft(args: argparse.Namespace) -> list[dict]:
    """Every gate that needs no helper. Returns the shots with their still file and draft credits worked out."""
    board = Path(args.storyboard)
    if not board.is_file():
        _die(f"找不到 {board}。 Storyboard not found: {board}.")
    checked = subprocess.run([sys.executable, str(HERE / "storyboard_check.py"), str(board),
                              "--product-description", args.product_description],
                             capture_output=True, text=True, encoding="utf-8")
    if checked.returncode != 0:
        _die(f"分镜检查没有通过，已拒绝，没有打开 Flow。 The storyboard check did not pass; refused.\n{checked.stderr.strip()}")
    stills = Path(args.stills) if args.stills else board.parent / DEFAULT_STILLS_FOLDER
    shots, seen = [], set()
    for shot in json.loads(board.read_text(encoding="utf-8"))["shots"]:  # the check has read this file: it is valid
        name = f"shot-{shot['number']}"
        if name in seen:
            _die(f"镜号重复：{shot['number']}（有待定结尾的分镜一次只做一个结尾）。 Two shots are numbered {shot['number']}; refused.")
        seen.add(name)
        still = stills / shot["still"]
        if not still.is_file():
            _die(f"{name} 的分镜图 {still} 不存在，已拒绝，没有打开 Flow。 The still for {name} is missing; refused.")
        resolution = draft_resolution(shot["model"]) if shot["model"] in flow_video.PRICES else None
        try:  # the length and Veo gates for every shot now, so no shot is refused after an earlier one has spent credits
            flow_video.check_request("draft", resolution, shot["seconds"], yes_draft=True, yes_upscale=False, model=shot["model"])
            credits = flow_video.clip_credits(shot["model"], "draft", resolution, shot["seconds"])
        except (ValueError, TypeError) as err:
            _die(f"{name}：{err}")
        shots.append({**shot, "name": name, "still_path": still, "resolution": resolution, "draft_credits": credits})
    return shots


def shown(n: int | None) -> str:
    return "not read" if n is None else f"{n:,}"


def cmd_question(args: argparse.Namespace) -> int:
    shots = shots_to_draft(args)
    try:
        found = flow_video.balance()
    except flow_video.FlowError as exc:
        _die(str(exc), 1)  # no figure is printed: the question is not put without a balance
    print(f"Flow 草稿遍 draft pass: {len(shots)} shots")
    for shot in shots:
        print(f"{shot['name']}: {shot['seconds']} s, {shot['model']} {shot['resolution']} = {shot['draft_credits']} credits")
    print(f"total = {sum(s['draft_credits'] for s in shots)} credits")
    print(f"balance = {found.credits:,} Google Flow credits")
    print(found.resets)
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    if not args.yes_draft:
        _die("草稿遍还没有负责人的 yes，已拒绝，没有打开 Flow。 The draft pass has no yes; refused (pass --yes-draft after the owner's yes).")
    shots = shots_to_draft(args)
    total = sum(s["draft_credits"] for s in shots)
    print(f"[flow] 草稿遍 draft pass: {len(shots)} shots，{total} credits", file=sys.stderr)
    first = last = None
    for done, shot in enumerate(shots):
        try:
            out = validate_output_path(Path(args.out_dir) / f"{shot['name']}.mp4")
        except OutputPathError as exc:
            _die(str(exc))
        one = argparse.Namespace(model=shot["model"], duration=shot["seconds"], phase="draft", resolution=shot["resolution"],
                                 ratio=args.ratio, prompt=shot["motion_prompt"], output=str(out), timeout=args.timeout,
                                 yes_draft=True, yes_upscale=False, shot=shot["name"], yes_shot=[], pass_credits=total)
        try:
            ai_video.generate_flow(one, str(shot["still_path"]))  # a stop prints Flow's own message and exits
        except SystemExit:
            print(f"[flow] 草稿遍停在 {shot['name']}：已存 {done} 个，没有重试，也没有换路线。"
                  f" Draft pass stopped at {shot['name']}; {done} saved; nothing retried, no other route.", file=sys.stderr)
            return 1
        before, after = one.balances
        first = before if first is None else first
        last = after
        used = "not known" if None in (before, after) else before - after
        print(f"{shot['name']}: {out} · balance before {shown(before)} · balance after {shown(after)} · credits used {used}")
    used = "not known" if None in (first, last) else first - last
    print(f"草稿遍 draft pass 完成：{len(shots)} clips · balance before {shown(first)} · balance after {shown(last)}"
          f" · credits used {used}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="The Flow draft pass over an approved storyboard")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, func, text in (("question", cmd_question, "print the approval question: credits and balance"),
                             ("run", cmd_run, "make every shot's draft, on the owner's yes")):
        p = sub.add_parser(name, help=text)
        p.add_argument("storyboard", help="the storyboard.json written by storyboard_page.py")
        p.add_argument("--product-description", required=True,
                       help="the one fixed product description (the storyboard check needs it)")
        p.add_argument("--stills", help="the folder of approved stills (default: storyboard/ beside the storyboard JSON)")
        p.set_defaults(func=func)
        if name == "run":
            p.add_argument("--out-dir", required=True, help="the video's folder under outputs/; clips are saved as shot-<number>.mp4")
            p.add_argument("--yes-draft", action="store_true", help="the owner's yes to the draft pass (passed in; nothing asks)")
            p.add_argument("--ratio", default="9:16", help="the clip's size from the brand's profile settings (default 9:16)")
            p.add_argument("--timeout", type=int, default=900, help="seconds to wait for each clip (default 900)")
    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
