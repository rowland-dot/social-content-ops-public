#!/usr/bin/env python3
"""draw_card.py — draw one card, or one cover, from the post's own plan (issue 305).

Only for a post whose set plan holds one picked direction (`## 选定的方向`). The request Codex gets is the card's row of
逐张计划, copied out of the plan by this script: nobody rewords it on the way. A cover adds four cells of its own row of
封面方向; its notes about the other covers stay behind, because naming them asks for several pictures in one. The plan's
judgement section (`## 判断标准`) is never sent. The package's fixed de-AI line (house_standard.py, issue 314) follows the row. The picture itself is drawn by the shared picture command (ai_image.py),
called as it is, so every guard of that command holds.

Usage:
    draw_card.py --plan <set-plan.md> (--card <卡> | --cover <A|B|C|D>) [--product <photo>] [--start <earlier picture>]
                 [--person <earlier picture>] [--hand <hand photo>] [--state <photo of the opened product>]
                 [--base <picture> --say "<words>"] [--say "<words>"] --output <file.png> [--dry-run]

--say     the words of the person who saw the last picture, copied unchanged.
--base    a picture already liked: the request is then only the words of --say.
--dry-run prints the request and the command; nothing is drawn.
The request is saved beside the picture as <name>.request.txt, with one `image:` line per picture sent.
Exit codes: 2 bad input (nothing drawn); otherwise the picture command's own.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_page import AXES, PICK, _die, check_first_card, picked_direction, rows_of, tables  # noqa: E402
from prompt_check import hits  # noqa: E402
from output_paths import OutputPathError, validate_output_path  # noqa: E402  (plan_page puts the shared scripts on the path)
from house_standard import StandardMissing, block  # noqa: E402

AI_IMAGE = Path(__file__).resolve().parents[3] / "shared" / "scripts" / "ai_image.py"
FIXED = "按下面这张图的计划，画一张真实拍出来的照片，照着计划画。图上不写任何字。"
WITH_PRODUCT = "第 1 张附图是真实商品，照它的样子画。"
NO_PRODUCT = "画面里不出现任何商品和包装。"
COVER_CELLS = (*AXES, "记忆点")
NO_PICTURES = "无"
SAME_PLACE = "只照这张图的地方、光和里面的东西，镜头和在做什么照计划"  # the picture command's own --start-image needs a product photo


def lines_of(row: dict[str, str], keys) -> list[str]:
    return [f"{k}：{row[k]}" for k in keys]


def find_row(rows: list[dict[str, str]] | None, table: str, column: str, name: str) -> dict[str, str]:
    row = next((r for r in rows or [] if r[column] == name), None)
    if row is None:
        _die(f"「{table}」里没有 {name}")
    return row


def build_request(rows: dict, card: str | None, cover: str | None, product: bool, say: str | None) -> str:
    """The fixed line, the card's whole row, the cover's four cells, the person's words; no cell is changed."""
    cards = rows["逐张计划"]
    direction = find_row(rows["封面方向"], "封面方向", "方向", cover) if cover else None
    row = cards[0] if cover and cards else find_row(cards, "逐张计划", "卡", card)
    if cover:
        check_first_card(row)
    out = [FIXED, WITH_PRODUCT if product else NO_PRODUCT, "", *lines_of(row, row)]
    if direction:
        out += ["", "这是封面，下面几条和上面不一样的，照下面的：", *lines_of(direction, COVER_CELLS)]
    built = hits("\n".join(out))
    if built:
        _die(f"计划的这一行在教 Codex 手或身体怎么长：「{built[0][1]}」。只写谁、在做什么；量度写进「判断标准」")
    try:
        out += ["", block()]
    except StandardMissing as exc:
        _die(str(exc))
    if say:
        out += ["", f"看过上一张的人说：{say}"]
    return "\n".join(out)


def picked_pictures(pick: dict[str, str], sets: list[dict[str, str]] | None, plan: Path) -> list[tuple[Path, str]]:
    """The pictures the pick shows Codex, each with the plan's own words on what to borrow from it."""
    cell = pick["给 Codex 看的图"]
    if cell == NO_PICTURES:
        return []
    borrow = find_row(sets, "研究的图集", "图集", pick["图集"])["借什么"]
    return [(plan.parent / name.strip().strip("`"), borrow) for name in cell.split("、")]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Draw one card or cover from the post's plan, its row copied word for word")
    ap.add_argument("--plan", required=True, type=Path)
    which = ap.add_mutually_exclusive_group(required=True)
    which.add_argument("--card", help="the card, as 逐张计划 writes it")
    which.add_argument("--cover", help="the cover, as 封面方向 writes it")
    ap.add_argument("--product", type=Path, help="the real product photo; left out when the picture has no product")
    ap.add_argument("--start", type=Path, help="an earlier picture of this post whose place and objects this one keeps")
    ap.add_argument("--person", type=Path, help="an earlier picture of this post showing the same person")
    ap.add_argument("--hand", type=Path, action="append", default=[], help="the team's hand photo, at most two; needs --product")
    ap.add_argument("--state", type=Path, action="append", default=[], help="a real photo of the product opened or in use, at most two; needs --product")
    ap.add_argument("--base", type=Path, help="a picture already liked, to change only what --say names")
    ap.add_argument("--say", help="what the person who saw the last picture said, unchanged")
    ap.add_argument("--output", "-o", required=True, type=Path)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    if not a.plan.is_file():
        _die(f"plan not found: {a.plan}")
    try:
        a.output = validate_output_path(a.output)  # as the picture command reads it: outputs/... is the real output folder
    except OutputPathError as exc:
        _die(str(exc))
    if a.output.exists():
        _die(f"输出已存在，不覆盖：{a.output}")
    if a.base and not a.say:
        _die("--base 要和 --say 一起给：要改的那句原话")
    if a.base and (a.start or a.person):
        _die("--base 只改那一张图，不和 --start、--person 一起给")
    text = a.plan.read_text(encoding="utf-8")
    found = tables(text)
    rows = {name: rows_of(name, found) for name in ("研究的图集", "封面方向", "逐张计划", PICK)}
    pick = picked_direction(rows, text)
    if pick is None:
        _die(f"这篇的计划里没有「{PICK}」，不用这条命令，照原来的步骤画")

    request = a.say if a.base else build_request(rows, a.card, a.cover, bool(a.product), a.say)
    shown = [] if a.base else picked_pictures(pick, rows["研究的图集"], a.plan)
    if a.start and not a.product:
        shown.append((a.start, SAME_PLACE))
    given = [(flag, p) for flag, p in (
        ("--image", a.product), ("--base-image" if a.product else "--image", a.base), ("--start-image", a.start if a.product else None),
        ("--identity-image", a.person), *(("--hand-image", p) for p in a.hand), *(("--state-image", p) for p in a.state)) if p]
    sent = [p for _, p in given] + [p for p, _ in shown]
    for p in sent:
        if not p.is_file():
            _die(f"图不在磁盘上：{p}")
    cmd = [sys.executable, str(AI_IMAGE), "img2img" if given else "text2img", "--prompt", request, "--size", "3:4", "--output", str(a.output)]
    for flag, p in given:
        cmd += [flag, str(p)]
    for p, borrow in shown:
        cmd += ["--post-image", f"{p}::{borrow}"]

    if a.dry_run:
        print(request + "\n--- command\n" + "\n".join(cmd))
        return 0
    record = a.output.with_suffix(".request.txt")
    record.parent.mkdir(parents=True, exist_ok=True)
    images = [f"image: {os.path.relpath(p, a.plan.parent).replace(os.sep, '/')}" for p in sent]
    record.write_text("\n".join([request, "", *images]) + "\n", encoding="utf-8")
    return subprocess.run(cmd).returncode


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
