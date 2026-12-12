#!/usr/bin/env python3
"""storyboard_check.py — checks a Flow storyboard before the owner's approval question is put (plan .scratch/flow-video-skill, issue 10).

Reads the storyboard.json that storyboard_page.py writes and stops on the first bad shot, naming it and saying what to fix.
It reads only the prompt text Easel wrote. It never reads or compares wording printed on a product pack (project rule of
2026-10-23: a check that reads pack wording is a bug), and it opens no picture.

Usage:
    storyboard_check.py <storyboard.json> --product-description "<the one fixed product description>"

Exit 0: passes (a shot of 8 to 10 s gets a WARNING on stderr). Exit 2: refused, or the input cannot be read.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

MOVES = {m: re.sub(r"[- ]", "[- ]", m) for m in  # the six camera moves -> the pattern that finds each
         ["slow push-in", "partial orbit", "turntable", "lateral track", "macro glide", "crane up"]}
# words of any other camera move; once the six are taken out, one left over is a second or an unlisted move
OTHER_MOVE = re.compile(r"\b(pan|tilt|zoom|dolly|orbit|track|tracking|push[- ]?in|push[- ]?out|pull[- ]?(?:in|out|back)"
                        r"|crane|glide|whip|handheld|truck|pedestal)\b")
FAILURE_MOTIONS = {  # kind -> words that ask for a motion Flow is known to break (the product flips, the cap jumps ends)
    "flip": r"\bflip\w*|\bsomersault\w*|\bupside[- ]down\b",
    "end-over-end": r"\bend[- ]over[- ]end\b|\btumbl\w*|\bcartwheel\w*",
    "hands": r"\bhands?\b|\bfingers?\b|\bhold(?:s|ing)?\b|\bheld\b|\bgrab\w*|\bgrasp\w*|\bpick(?:s|ing)? up\b|\bhandl\w+",
    "pour": r"\bpour\w*",
    "thrown": r"\bthr(?:ow|ows|ew|own|owing)\b|\btoss\w*|\bcatch\w*|\bcaught\b|\bhurl\w*|\bfling\w*|\bflung\b",
}
PERSON = (r"\b(?:person|people|man|men|woman|women|girl|boy|model|host|presenter|actor|actress|influencer|customer"
          r"|chef|someone)\b|人物|模特|真人|主播")
PHOTO_REF = (r"\b(?:uploaded|upload|reference|real|portrait)\b[^.;]{0,40}\b(?:photos?|photographs?|pictures?|images?)\b"
             r"|\bselfie\b|上传|照片")
# text a prompt must not carry: quoted words, a caption, a subtitle, something a label or lid "reads" or "says"
TEXT_IN_PROMPT = (r"[\"“”「」『』]|\bcaptions?\b|\bsubtitles?\b|\b(?:reads?|says?|saying)\b|\blabel (?:text|wording|copy)\b"
                  r"|\bthe words\b|\blegal copy\b|\bslogan\b|\btagline\b|\bheadline\b")
KEYS = ("seconds", "still", "camera_move", "motion_prompt", "on_screen_text")  # what the checks read from each shot
WARN_SECONDS, MAX_SECONDS = 8, 10  # over the first is warned, over the second is refused
NO_TEXT = r"no (?:on-screen )?text or subtitles"
SHAPE = [  # (the pattern that must be in the motion prompt, what to write when it is not)
    (r"the exact .+? from the start frame", "写 \"the exact <product> from the start frame\""),
    (r"single unbroken shot", "加上 \"single unbroken shot\""),
    (r"orientation[^.]{0,40}\bfixed\b[^.]{0,20}\bunchanged\b",
     "加上保持产品朝向的一句，如 \"the product's orientation stays fixed and unchanged\"（orientation clause）"),
    (r"\A\s*" + NO_TEXT, "最前面要有 \"No on-screen text or subtitles.\"（no-text clause at the start）"),
    (NO_TEXT + r"\W*\Z", "最后要有 \"No on-screen text or subtitles.\"（no-text clause at the end）"),
]


def _die(msg: str) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(2)


def check_move(where: str, shot: dict) -> None:
    """One camera move, one of the six; the 运镜 cell and the prompt name the same one."""
    cell = shot["camera_move"].strip().lower()
    if cell not in MOVES:
        _die(f"{where}：运镜「{shot['camera_move']}」不在名单里，只能是：{'、'.join(MOVES)}")
    prompt = shot["motion_prompt"].lower()
    found = [m for m in MOVES if re.search(MOVES[m], prompt)]
    rest = OTHER_MOVE.findall(re.sub("|".join(MOVES.values()), " ", prompt))  # a move that is not on the list
    if len(found) + len(set(rest)) > 1:
        _die(f"{where}：动作提示词里不止一个运镜（{'、'.join(found + sorted(set(rest)))}），一镜只许 one camera move")
    if not found:
        _die(f"{where}：动作提示词里没有名单上的 camera move" + (f"（只有「{rest[0]}」）" if rest else "") +
             f"，要写 {cell}")
    if found[0] != cell:
        _die(f"{where}：运镜一格写的是 {cell}，动作提示词里的运镜却是 {found[0]}，两处要一致")


def check_still(where: str, shot: dict, stills: dict[str, str]) -> None:
    """Every shot is built from its own approved still: one still per angle, never shared. The file is not opened."""
    if not shot["still"]:
        _die(f"{where}：这一镜还没有批准的分镜图（still），先出图、过审，再检查")
    if shot["still"] in stills:
        _die(f"{where}：和{stills[shot['still']]}用了同一张分镜图「{shot['still']}」，每个角度、每一镜各用自己的一张")
    stills[shot["still"]] = where


def check_shot(where: str, shot: dict, product: str, stills: dict[str, str]) -> None:
    seconds = shot["seconds"]
    if seconds > MAX_SECONDS:
        _die(f"{where}：这一镜 {seconds} 秒，超过 {MAX_SECONDS} 秒不做；拆成两镜，每镜 5 到 8 秒")
    if seconds > WARN_SECONDS:
        print(f"WARNING: {where}：这一镜 {seconds} 秒，超过 {WARN_SECONDS} 秒，尽量压到 5 到 8 秒", file=sys.stderr)
    check_still(where, shot, stills)
    prompt = shot["motion_prompt"]
    if product not in prompt:
        _die(f"{where}：动作提示词里没有一字不差的产品描述「{product}」，每一镜都要原样粘贴同一段")
    for pattern, fix in SHAPE:
        if not re.search(pattern, prompt, re.I):
            _die(f"{where}：动作提示词缺少 {fix}")
    for kind, pattern in FAILURE_MOTIONS.items():
        hit = re.search(pattern, prompt, re.I)
        if hit:
            _die(f"{where}：动作提示词里有会让 Flow 出错的动作「{hit.group()}」（{kind}）；产品镜头里不要翻转、翻滚、"
                 f"手拿产品、透明部件倒液体、抛接，改写成只动镜头")
    if re.search(PERSON, prompt, re.I) and (hit := re.search(PHOTO_REF, prompt, re.I)):
        _die(f"{where}：动作提示词把人物绑在上传的照片上（「{hit.group()}」，photo）；人物只用文字描述，"
             f"不用真人照片，否则 Flow 会按「知名人物」拒绝")
    bare = re.sub(NO_TEXT, " ", prompt, flags=re.I)  # the no-text clauses are the one place the word "text" belongs
    typed = shot["on_screen_text"].strip()
    hit = re.search(TEXT_IN_PROMPT, bare, re.I)
    if hit or (typed and typed in prompt):
        _die(f"{where}：动作提示词里有字幕、标签或屏幕文字（text）「{hit.group() if hit else typed}」；"
             f"文字一律在剪辑时加，不进 Flow 提示词")
    check_move(where, shot)


def main() -> int:
    ap = argparse.ArgumentParser(description="Check a Flow storyboard's motion prompts before any credit is spent")
    ap.add_argument("storyboard", help="the storyboard.json written by storyboard_page.py")
    ap.add_argument("--product-description", required=True,
                    help="the one fixed product description that must appear word for word in every shot's prompt")
    a = ap.parse_args()
    path = Path(a.storyboard)
    if not path.is_file():
        _die(f"找不到 {path}")
    try:
        shots = json.loads(path.read_text(encoding="utf-8"))["shots"]
    except (json.JSONDecodeError, KeyError) as err:
        _die(f"{path} 不是 storyboard_page.py 写出的分镜 JSON：{err!r}")
    stills: dict[str, str] = {}
    for n, shot in enumerate(shots, 1):
        where = f"镜 {shot.get('number', f'#{n}')}"
        missing = [k for k in KEYS if k not in shot]
        if missing:
            _die(f"{where}：分镜 JSON 里缺 {'、'.join(missing)}，要用 storyboard_page.py 重新生成")
        check_shot(where, shot, a.product_description, stills)
    print(f"OK: {len(shots)} 镜通过检查")
    return 0


if __name__ == "__main__":
    sys.exit(main())
