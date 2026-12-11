#!/usr/bin/env python3
"""plan_page.py — the photo-scene plan page, built from the set plan (issue 87).

The owner's rule (CLAUDE.md, photo-scene step 3): he sees the plan as a web page, built from Easel's plan with nothing
reworded: each card's plan next to the real set it borrows from, the colour swatches and the icons. This builds that
page from the set plan's own tables; it reads nothing else, rewords nothing, and adds only fixed headings and labels.

The plan layout it reads is fixed once, in references/photo-scene-plan-page.md: five headed tables (研究的图集,
封面方向, 逐张计划, 颜色和层级, 图标清单), or the line 这套不用图标 in place of the icon list. It follows the video
storyboard page command (skills/shared/scripts/storyboard_page.py), whose table reading it reuses and which it does not
change.

The page marks its parts with classes (the tests read them): each card is an element of class `card` (data-card = the
card) holding its plan cells (a span of class `v` with data-field) and a `figure.studied` with the studied set's image
(`img.set-image`) and that set's row; each colour row is a `div.colour-row` with a `span.swatch` (data-hex); each icon
is a `div.icon-row`; `p.no-icons` carries the line 这套不用图标. Issue 88 adds the cover directions (four since issue 140:
every pick offers four options): each is an `article.direction` (data-direction = A, B, C or D) holding the table row's
cells and a `figure.dir-set` with its studied set's image (`img.dir-image`) and that set's row. The covers page (the
`covers` command) is a `div.covers` holding one `article.cover` per direction: the drawn cover (`img.cover-image`), its
label (`h3.cover-label`) and the direction's row (`div.dir-row`), copied unchanged.
The set page (the `set` command, issue 90) shows the drawn set side by side for the user's one look: a `div.set` holding
one `article.set-card` per row of the 逐张计划 table in plan order (cover first), each with `h3.set-label`, the drawn card
(`img.card-image`), the whole plan row (`div.plan-row`) and, when the card's check file has 如实 lines, `span.not-passing`
and one `p.honest` per line, copied unchanged. The set page is not built until `set.md` in the checks folder answers every
set-level item (issue 143): a missing file, a missing section or a section with no answer stops it (exit code 2).
Layout (issue 140): the container of the covers page and of the set page carries a second class, `grid` (a two-by-two
田字格, the default, easy to read on a phone) or `row` (one row left to right, for the owner's PC, asked for with --row).
A set page of five cards or more is always `row`; --row changes nothing there.
The directions page (the `directions` command, issues 305 and 308) is a `div.covers` with one `article.cover` per studied set,
lettered by the set's row. When the set's folder is found (the 并排图 name is `<set folder>-图组.jpg`, looked up in the brand's
`品牌资料/对标笔记库/image-sets/`, then in --sets-folder), it shows the post's `post.json` as written (`h4.post-title`,
`p.post-facts`, `div.post-text`, one `li.comment` per top comment) and, in place of the overview picture, every original
picture once, in order, each an `a.original` linked where it already is. A click opens it large in the page's one `div.viewer`
(previous and next, arrow keys, swipe, Esc; never printed). A set without `post.json` shows `p.not-saved`; a set whose
originals are not found shows its overview picture as before.

Usage:
    plan_page.py build  --plan <set-plan.md> [--sets-folder <folder of studied-set images>] [-o <page.html>]
    plan_page.py directions --plan <set-plan.md> [--sets-folder <folder>] [-o <page.html>]
    plan_page.py pdf    --page <page.html> [--originals] [--limit-mb <MB>] [-o <page.pdf>]
    plan_page.py covers --plan <set-plan.md> [--images-folder <folder of cover-A/B/C/D images>] [--mix <A+C>] [--row] [-o <page.html>]
    plan_page.py set    --plan <set-plan.md> [--images-folder <folder of card-<卡> images>] [--checks-folder <folder of card-<卡>.md>] [--row] [-o <page.html>]

Defaults: the studied-set images are in `image-sets/` beside the plan (pass the brand's own image-sets folder as
--sets-folder), and the page is saved beside the plan, so the image paths on the page are relative and the folder
opens on its own. The covers are `cover-A`, `cover-B`, `cover-C`, `cover-D` (png, jpg, jpeg or webp) in `images/` beside the plan.
The set page's cards (the `set` command) are the `card-<卡>` images in `final/` beside the plan when that folder exists, otherwise in
`images/` (issue 269); a `final/` that lacks a card stops the page, it never falls back to `images/` card by card. --images-folder
names the folder and wins. The `covers` command always reads `images/`.
Exit code 0 on success, 2 for bad input; nothing is written then.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote, unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "shared" / "scripts"))
from storyboard_page import _die, split_row, tables  # noqa: E402  (the video page's table reading, unchanged)

SECTIONS = {
    "研究的图集": ["图集", "并排图", "点赞", "收藏", "合计", "借什么"],
    "封面方向": ["方向", "借的图集", "角度", "取景", "领头", "撞上的卡和改法", "记忆点", "和另外两个怎么不同"],
    "逐张计划": ["卡", "读者的问题", "主体", "场景和小事", "道具", "机位", "短文案", "包装角色", "手和人物", "借的图集"],
    "颜色和层级": ["层级", "颜色", "覆盖的元素"],
    "图标清单": ["图标", "意思", "出现的卡"],
    "选定的方向": ["图集", "谁选的", "日期", "原话", "给 Codex 看的图"],
}
PICK, JUDGEMENT = "选定的方向", "判断标准"  # issue 305: both in the plan of a post that follows one picked direction, or neither
STANDING_CHECKS = ("商品的状态", "日常东西像真的", "每张卡同一样东西")  # the owner, 2026-12-12: a line of each in every judgement
OTHER_COVERS = re.compile(r"(?:方向|封面)\s*[ABCD](?![A-Za-z])")
DIRECTIONS_PAGE_NAME = "方向选择页.html"
NO_ICONS = "这套不用图标"
DEFAULT_PAGE_NAME = "计划页-审批稿.html"
COVERS_PAGE_NAME = "封面对比页.html"
SET_PAGE_NAME = "整套并排页.html"
DEFAULT_CHECKS_FOLDER = "checks"
NOT_PASSING = "未通过检查"
SET_CHECK_FILE = "set.md"  # the written set side-by-side check, in the checks folder (issue 143)
SET_CHECK_SECTIONS = (  # one `## ` section per set-level item; the same words are listed in references/photo-scene-set-page.md
    "标题的位置和字体", "正文的位置和字号", "图标全有或全无", "每只手数过手指", "手和身体的透视与比例",
    "包装只在封面当主角", "每张卡的照片各不相同并画出卡上的字说到的东西", "整套色调和封面一致")
CARD_CHECK_SECTIONS = ("商品真实大小", "摆放和握法")  # issue 175: each card's card-<卡>.md answers both; quoted in references/photo-scene-set-page.md
SIZE_SECTION = CARD_CHECK_SECTIONS[0]
NOT_APPLICABLE = "不适用："  # a section may hold one line starting with this, then a reason
LENGTH = re.compile(r"\d+(?:\.\d+)?\s*(?:cm|mm|厘米|毫米)", re.I)
SET_HINT = "（写法见 skills/builtin/xhs-reference-visual/references/photo-scene-set-page.md）"
DEFAULT_IMAGES_FOLDER = "images"
FINAL_FOLDER = "final"  # the finished cards, when a post has this folder (issue 269)
COVER_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")
DIRECTION_LETTERS = ["A", "B", "C", "D"]  # every pick offers four options (issue 140)
LETTER_LIST = "、".join(DIRECTION_LETTERS)
AXES = ("角度", "取景", "领头")  # the owner's three axes, CLAUDE.md photo-scene step 4 (axes, not choices)
AXES_PREFIX = "三个轴："
MIX_LABEL = re.compile(r"[ABCD](\+[ABCD])+")
LONG_SET = 5  # a finished set of this many cards or more is always one row (issue 140)
MUST_FILL = ("借的图集", "角度", "取景", "领头", "记忆点", "和另外两个怎么不同")  # 撞上的卡和改法 may be empty: most directions collide with nothing
DEFAULT_SETS_FOLDER = "image-sets"
HEX = re.compile(r"#[0-9A-Fa-f]{6}(?![0-9A-Fa-f])")
LAYOUT_HINT = "（写法见 skills/builtin/xhs-reference-visual/references/photo-scene-plan-page.md）"


def rows_of(name: str, found: list[tuple[str, list[str]]]) -> list[dict[str, str]] | None:
    """The rows of the one table whose heading contains `name`, every row checked; None when there is none."""
    mine = [lines for heading, lines in found if name in heading]
    if not mine:
        return None
    if len(mine) > 1:
        _die(f"「{name}」应只有一张表，找到 {len(mine)} 张。{LAYOUT_HINT}")
    columns, rows = SECTIONS[name], [split_row(line) for line in mine[0]]
    if rows[0] != columns:
        _die(f"「{name}」表头不对：应为 {' | '.join(columns)}，实际是 {' | '.join(rows[0])}。{LAYOUT_HINT}")
    if len(rows) < 3 or not all(re.fullmatch(r":?-{3,}:?", c) for c in rows[1]):
        _die(f"「{name}」的表头下面没有分隔行，或没有任何一行。{LAYOUT_HINT}")
    out = []
    for row in rows[2:]:
        where = f"「{name}」{columns[0]} {row[0] if row else '?'}"
        if len(row) != len(columns):
            _die(f"{where}：这一行有 {len(row)} 格，应有 {len(columns)} 格。{LAYOUT_HINT}")
        out.append(dict(zip(columns, row)))
    return out


def picked_direction(rows: dict, text: str) -> dict[str, str] | None:
    """The plan's one picked direction (issue 305); None for a plan without that section."""
    picks = rows.get(PICK)
    if picks is None:
        if re.search(rf"^#+\s.*{PICK}", text, re.M):  # a pick written as a sentence must not pass for no pick
            _die(f"「{PICK}」下面没有表：一行，列依次为 {' | '.join(SECTIONS[PICK])}。{LAYOUT_HINT}")
        return None
    if len(picks) != 1:
        _die(f"「{PICK}」应只有一行，找到 {len(picks)} 行：整篇只走一个方向。{LAYOUT_HINT}")
    empty = [k for k, v in picks[0].items() if not v]
    if empty:
        _die(f"「{PICK}」：{'、'.join(empty)} 一格是空的。{LAYOUT_HINT}")
    return picks[0]


def check_first_card(row: dict[str, str]) -> None:
    """A cover's request is the first card's whole row (issue 305), so the row may not talk about one cover apart from another."""
    for column, cell in row.items():
        named = OTHER_COVERS.search(cell)
        if named:
            _die(f"「逐张计划」卡 {row['卡']} 的 {column} 一格写了「{named.group(0)}」：这一行四个封面共用，"
                 f"只写四个封面都一样的；哪个封面不一样，写进「封面方向」那一行。{LAYOUT_HINT}")


def check_directions(directions: list[dict[str, str]], sets: dict, pick: dict[str, str] | None = None) -> None:
    """A, B, C and D first, each on a different studied set and differing from the others on every axis; any rows after
    them are mixed picks (issues 88, 99, 140). With a picked direction (issue 305) every row borrows the picked set, and no
    two of the four share all three axes."""
    count = len(DIRECTION_LETTERS)
    if pick is None and len(sets) < count:
        _die(f"「研究的图集」只有 {len(sets)} 套，不足四套：{LETTER_LIST} 四个封面要借四套不同的图集，不重用一套，也不凭空编方向。{LAYOUT_HINT}")
    kept, mixed = directions[:count], directions[count:]
    if [r["方向"] for r in kept] != DIRECTION_LETTERS:
        _die(f"「封面方向」的方向一格应依次为 {LETTER_LIST}，实际是 {'、'.join(r['方向'] for r in kept)}。{LAYOUT_HINT}")
    for row in mixed:
        if not MIX_LABEL.fullmatch(row["方向"]):
            _die(f"「封面方向」方向 {row['方向']}：{LETTER_LIST} 之后的行只能是混合选择，方向一格写 A+C 这样的字母组合。{LAYOUT_HINT}")
    for row in directions:
        where = f"「封面方向」方向 {row['方向']}"
        for column in MUST_FILL:
            if not row[column]:
                _die(f"{where}：{column} 一格是空的。{LAYOUT_HINT}")
        for name in row["借的图集"].split("、") if row in mixed else [row["借的图集"]]:
            if name not in sets:
                _die(f"{where}：借的图集不在「研究的图集」表里：「{name}」")
            if pick and name != pick["图集"]:
                _die(f"{where}：借的图集是「{name}」，这篇选定的方向是「{pick['图集']}」，封面都走选定的方向")
    for i, row in enumerate(kept):
        for other in kept[:i]:
            if pick:
                if all(row[axis] == other[axis] for axis in AXES):
                    _die(f"「封面方向」方向 {row['方向']}：和方向 {other['方向']} 的角度、取景、领头都一样，至少要有一样不同")
                continue
            if row["借的图集"] == other["借的图集"]:
                _die(f"「封面方向」方向 {row['方向']}：和方向 {other['方向']} 借了同一个图集「{row['借的图集']}」，四个方向要借四套不同的图集")
            for axis in AXES:
                if row[axis] == other[axis]:
                    _die(f"「封面方向」方向 {row['方向']}：和方向 {other['方向']} 的{axis}一样（{row[axis]}），四个方向的角度、取景和领头要各自都不同")


def axes_line(text: str) -> str:
    """The plan's one line stating the declared axes, copied unchanged onto the pages (issue 99)."""
    for line in text.splitlines():
        if line.startswith(AXES_PREFIX):
            return line.strip()
    _die(f"「封面方向」缺一行「{AXES_PREFIX}角度、取景、领头」，写在方向表上面。{LAYOUT_HINT}")


def read_plan(text: str, sets_folder: Path) -> dict:
    found = tables(text)
    sections = {name: rows_of(name, found) for name in SECTIONS}
    for name in ("研究的图集", "封面方向", "逐张计划", "颜色和层级"):
        if sections[name] is None:
            _die(f"计划里缺一张表：标题含「{name}」的表，列依次为 {' | '.join(SECTIONS[name])}。{LAYOUT_HINT}")
    if sections["图标清单"] is None and NO_ICONS not in text:
        _die(f"计划里没有「图标清单」表，也没有「{NO_ICONS}」这句话。{LAYOUT_HINT}")
    sets = {}
    for row in sections["研究的图集"]:
        where = f"「研究的图集」图集 {row['图集']}"
        image = row["并排图"]
        if not image or "/" in image or "\\" in image:
            _die(f"{where}：并排图 一格只能写文件名，不能为空或带路径：{image}")
        if not (sets_folder / image).is_file():
            _die(f"{where}：并排图「{image}」不在磁盘上（找过 {sets_folder}）")
        if row["图集"] in sets:
            _die(f"{where}：两行用了同一个图集名")
        sets[row["图集"]] = row
    pick = picked_direction(sections, text)
    if pick:
        if pick["图集"] not in sets:
            _die(f"「{PICK}」：选的图集不在「研究的图集」表里：「{pick['图集']}」")
        check_first_card(sections["逐张计划"][0])
    check_directions(sections["封面方向"], sets, pick)
    axes_line(text)
    for row in sections["逐张计划"]:
        if row["借的图集"] not in sets:
            _die(f"「逐张计划」卡 {row['卡']}：借的图集不在「研究的图集」表里：「{row['借的图集']}」")
        if pick and row["借的图集"] != pick["图集"]:
            _die(f"「逐张计划」卡 {row['卡']}：借的图集是「{row['借的图集']}」，这篇选定的方向是「{pick['图集']}」")
    for row in sections["颜色和层级"]:
        if len(HEX.findall(row["颜色"])) != 1:
            _die(f"「颜色和层级」层级 {row['层级']}：颜色一格没有有效的十六进制值（写成「颜色名 #RRGGBB」）：{row['颜色']}")
    return {**sections, "sets": sets}


def layout_class(row: bool) -> str:
    """The container's layout class: a two-by-two grid (田字格, phone-friendly) by default, one row left to right on request."""
    return "row" if row else "grid"


def e(text: str) -> str:
    return html.escape(text, quote=True)


def cells(row: dict[str, str], skip: tuple[str, ...] = ()) -> str:
    return "".join(
        f'<p class="cell"><span class="k">{e(k)}</span><span class="v" data-field="{e(k)}">{e(v)}</span></p>'
        for k, v in row.items() if k not in skip)


def card_article(row: dict[str, str], sets: dict, sets_folder: Path, page_folder: Path, raw: str = "") -> str:
    studied = sets[row["借的图集"]]
    path = os.path.relpath(sets_folder / studied["并排图"], page_folder).replace(os.sep, "/")
    return (
        f'<article class="card" data-card="{e(row["卡"])}" data-line="{e(raw)}">'
        f'<div class="plan"><h3>卡 {e(row["卡"])}</h3>{cells(row)}</div>'
        f'<figure class="studied" data-set="{e(studied["图集"])}">'
        f'<img class="set-image" src="{quote(path)}" alt="{e(studied["图集"])}">'
        f'<figcaption>{cells(studied, ("并排图",))}</figcaption></figure></article>')


def direction_article(row: dict[str, str], sets: dict, sets_folder: Path, page_folder: Path, raw: str = "") -> str:
    studied = sets[row["借的图集"]]
    path = os.path.relpath(sets_folder / studied["并排图"], page_folder).replace(os.sep, "/")
    return (
        f'<article class="direction" data-direction="{e(row["方向"])}" data-line="{e(raw)}">'
        f'<div class="plan"><h3>封面 {e(row["方向"])}</h3>{cells(row)}</div>'
        f'<figure class="dir-set" data-set="{e(studied["图集"])}">'
        f'<img class="dir-image" src="{quote(path)}" alt="{e(studied["图集"])}">'
        f'<figcaption>{cells(studied, ("并排图",))}</figcaption></figure></article>')


def colour_row(row: dict[str, str], raw: str = "") -> str:
    value = HEX.search(row["颜色"]).group(0)
    return (f'<div class="colour-row" data-line="{e(raw)}"><span class="swatch" data-hex="{e(value)}" style="background:{e(value)}"></span>'
            f'<div>{cells(row)}</div></div>')




STYLE = """
body{margin:0;background:#FBF8F3;color:#25292B;font-family:"Noto Sans CJK SC","PingFang SC","Microsoft YaHei",sans-serif}
.wrap{max-width:1080px;margin:0 auto;padding:32px 24px 64px}
h1{font-size:28px;margin:0 0 18px}h2{font-size:22px;margin:32px 0 12px}h3{margin:0 0 8px}
.card{display:flex;gap:20px;padding:16px;background:#fff;border-bottom:1px solid #e6dfd3}
.card .plan{flex:1;min-width:0}.card .studied{flex:0 0 300px;margin:0}.card .studied img{width:100%;border-radius:6px;display:block}
p.cell{margin:6px 0;font-size:16px;line-height:1.65}.k{display:inline-block;min-width:5.6em;color:#8a7f70;font-size:13px}
.direction{display:flex;gap:20px;padding:16px;background:#fff;border-bottom:1px solid #e6dfd3}
.direction .plan{flex:1;min-width:0}.direction .dir-set{flex:0 0 300px;margin:0}.direction .dir-set img{width:100%;border-radius:6px;display:block}
.set{gap:12px;align-items:flex-start}.set.row{display:flex;overflow-x:auto}.set.row .set-card{flex:0 0 260px}.set.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}.set-card{background:#fff;padding:12px;border-radius:8px}.set-card img{width:100%;border-radius:6px;display:block}.set-label{font-size:28px;margin:0 0 8px}.not-passing{display:inline-block;background:#b3261e;color:#fff;border-radius:4px;padding:2px 8px;margin-top:8px}.honest{color:#b3261e}
.covers{gap:16px;align-items:flex-start}.covers.row{display:flex}.covers.row .cover{flex:1}.covers.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}.cover{min-width:0;background:#fff;padding:12px;border-radius:8px}
.cover img{width:100%;border-radius:6px;display:block}.cover-label{font-size:32px;margin:0 0 8px}
.colour-row{display:flex;gap:14px;align-items:flex-start;padding:10px 16px;background:#fff;border-bottom:1px solid #e6dfd3}
.swatch{flex:0 0 44px;height:44px;border-radius:8px;border:1px solid rgba(0,0,0,.2)}
.icon-row{padding:6px 16px;background:#fff;border-bottom:1px solid #e6dfd3}
.menu{position:sticky;top:0;display:flex;flex-wrap:wrap;gap:8px;padding:8px 0;background:#FBF8F3}.menu a{padding:4px 10px;background:#fff;border-radius:6px;border:1px solid #e6dfd3;color:#25292B;text-decoration:none;font-size:14px}
.lead{font-size:16px;line-height:1.65}.file-box{margin:24px 0;padding:8px 20px 16px;background:#fff;border:1px solid #e6dfd3;border-radius:10px}.file-label{font-size:16px;color:#8a7f70;margin:8px 0}
p.line,p.axes{margin:6px 0;font-size:16px;line-height:1.65;white-space:pre-wrap}h3.heading{margin:20px 0 6px}.named{margin:8px 0}.named img{max-width:100%;border-radius:6px;display:block}
@media(max-width:640px){.card,.direction{flex-direction:column}.card .studied,.direction .dir-set{flex:none}.covers.row{flex-direction:column}}
"""


FIXED_SECTIONS = [  # issue 123: the set plan's sections, in this order; （…） and … are the post's own content
    "研究了哪一次", "研究的图集", PICK, "同一个家（…）", "人物：同一个人，身份来源只有一张", "服装（…）", "人物真实感（…）",
    "逐张计划", "真实包装照片清单", "真实状态来源清单", "封面方向", "字体体系（…）", "颜色和层级", "图标清单",
    "上图逐字清单（…）", "已定的…件事（…）", "出图顺序（…）", JUDGEMENT]
PICKED_SECTIONS = (PICK, JUDGEMENT)
PLANNED_BEFORE = "*计划页*"  # a plan page already beside the plan: the post began before a picked direction was asked of every post
PICTURE_SECTIONS = {4, 8, 9, 11}  # the sections whose backticked image files the page shows after them
PICTURE = re.compile(r"`([^`\n]+\.(?:png|jpe?g|webp))`", re.I)
SECTION_HEADING = re.compile(r"^##\s+(.*?)\s*$")
CANDIDATES = "候选方向表"  # the candidate cover table: its heading shows, its rows stay in the plan file
COMPANION_COVER, COMPANION_ICONS = "layout-plan-card_1-ABC.md", "icon-list.md"


def section_index(heading: str) -> int | None:
    for i, fixed in enumerate(FIXED_SECTIONS):
        pattern = re.escape(fixed).replace("…", ".+").replace("\\（", "（").replace("\\）", "）")
        if re.fullmatch(pattern, heading):
            return i
    return None


def check_sections(text: str, name: str) -> list[tuple[int, str]]:
    """The plan's `## ` sections as (fixed index, heading); stops on a missing, out-of-order, duplicated or unknown one."""
    found: list[tuple[int, str]] = []
    for line in text.splitlines():
        m = SECTION_HEADING.match(line)
        if not m:
            continue
        i = section_index(m.group(1))
        if i is None:
            _die(f"{name}「{m.group(1)}」：不是固定的段落，页上不加没有的段落。{LAYOUT_HINT}")
        if any(j == i for j, _ in found):
            _die(f"{name}「{m.group(1)}」：这一段重复了，应只有一段（固定的「{FIXED_SECTIONS[i]}」）。{LAYOUT_HINT}")
        if found and i < found[-1][0]:
            _die(f"{name}「{m.group(1)}」：段落顺序不对，应排在「{FIXED_SECTIONS[found[-1][0]]}」前面。{LAYOUT_HINT}")
        found.append((i, m.group(1)))
    present = {FIXED_SECTIONS[j] for j, _ in found}
    for fixed in FIXED_SECTIONS:
        if fixed not in present and (fixed not in PICKED_SECTIONS or present & set(PICKED_SECTIONS)):
            _die(f"{name}缺一段：「{fixed}」。{LAYOUT_HINT}")
    return found


def named_pictures(text: str, plan: Path, name: str) -> dict[int, list[Path]]:
    """The image files (in backticks) the plan names in the picture sections; stops when one is not on disk."""
    out: dict[int, list[Path]] = {}
    current = None
    for line in text.splitlines():
        m = SECTION_HEADING.match(line)
        if m:
            current = section_index(m.group(1))
        elif current in PICTURE_SECTIONS:
            for token in PICTURE.findall(line):
                if not (plan.parent / token).is_file():
                    _die(f"{name}「{FIXED_SECTIONS[current]}」：计划写了图 {token}，不在磁盘上（找过 {plan.parent}）")
                if (plan.parent / token) not in out.get(current, []):  # a file named twice in one section is shown once
                    out.setdefault(current, []).append(plan.parent / token)
    return out


def line_html(line: str) -> str:
    raw = line.rstrip()
    if raw.startswith(AXES_PREFIX):
        return f'<p class="axes">{e(raw.strip())}</p>'
    m = re.match(r"^#+\s*(.*)$", raw)
    if m:
        return f'<h3 class="line heading" data-line="{e(raw)}">{e(m.group(1))}</h3>'
    return f'<p class="line" data-line="{e(raw)}">{e(raw)}</p>'


def picture_html(paths: list[Path], page_folder: Path) -> str:
    return "".join(
        f'<figure class="named"><img class="named-picture" src="{quote(os.path.relpath(p, page_folder).replace(os.sep, "/"))}"'
        f' alt="{e(p.name)}"></figure>' for p in paths)


def set_plan_box(text: str, structured: dict[str, str], pictures: dict[int, list[Path]], page_folder: Path) -> str:
    """Every line of the set plan, in order, unchanged: table rows with a structured form are that element (the raw row is
    in its data-line); the candidate cover table's rows are left in the plan file; pictures follow the section naming them."""
    out, current, skipping = [], None, False
    def close():
        if current in pictures:
            out.append(picture_html(pictures[current], page_folder))
    for line in text.splitlines():
        m = SECTION_HEADING.match(line)
        if m:
            close()
            current = section_index(m.group(1))
        if line.startswith("#"):
            skipping = CANDIDATES in line
        elif skipping or not line.strip():
            continue
        out.append(structured.get(line.rstrip()) or line_html(line))
    close()
    return "\n".join(out)


def file_box(i: int, name: str, body: str) -> str:
    return f'<section class="file-box" id="file-{i}" data-file="{e(name)}"><h2 class="file-label">{e(name)}</h2>\n{body}\n</section>'


def companion_files(plan: Path, cards: list[str]) -> list[Path]:
    names = [COMPANION_ICONS, COMPANION_COVER, *[f"layout-plan-card_{c}.md" for c in cards[1:]]]
    for n in names:
        if not (plan.parent / n).is_file():
            _die(f"{n}：计划页要显示的文件不在磁盘上（找过 {plan.parent}）。{LAYOUT_HINT}")
    return [plan.parent / n for n in names]


def raw_rows(found: list[tuple[str, list[str]]], name: str) -> list[str]:
    return next(lines[2:] for heading, lines in found if name in heading)


PLAN_STYLE = (
    ':root{--ink:#25292B;--line:#e3e3e3;--bg:#f6f6f4}body{margin:0;padding:24px 16px 80px;background:var(--bg);color:var(--ink);'
    'font:15px/1.65 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif}main{max-width:1280px;margin:0 auto}h1{font-size:22px}'
    'h2{font-size:20px;margin:0 0 8px}h3{font-size:17px;margin:20px 0 6px;padding-bottom:4px;border-bottom:2px solid #A07E6244}'
    'h4,h5{font-size:15px;margin:14px 0 4px}nav{background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 14px;'
    'margin-bottom:18px;position:sticky;top:0}nav a{margin-right:14px;color:#A07E62;text-decoration:none}'
    'section{background:#fff;border:1px solid var(--line);border-radius:10px;padding:18px;margin-bottom:18px}'
    'table{border-collapse:collapse;width:100%;font-size:14px;margin:6px 0 10px}'
    'th,td{border:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}th{background:#f3f3f1}'
    'code{background:#f1f1ef;padding:0 4px;border-radius:3px;font-size:13px;word-break:break-all}li.sub{margin-left:20px}'
    '.sw{display:inline-block;width:30px;height:16px;border-radius:3px;border:1px solid #bbb;vertical-align:-3px;margin-right:6px}'
    'figure{margin:8px 0 14px}figure img{width:100%;border:1px solid var(--line);border-radius:6px}figcaption{font-size:13px;color:#555}'
    '.fn{color:#999;font-size:12px;word-break:break-all}.two{display:grid;grid-template-columns:1fr 1fr;gap:16px}'
    '.three{display:grid;grid-template-columns:1fr 1fr 1fr;gap:16px}.note,.src{font-size:13px;color:#777}'
    '.lead{background:#fff7ec;border:1px solid #ecd9bf;border-radius:10px;padding:12px 16px}')
INLINE_CODE = re.compile(r"`([^`\n]+)`")
INLINE_BOLD = re.compile(r"\*\*([^*\n]+)\*\*")


def inline(text: str) -> str:
    """One line's inline marks: `code` and **bold**; everything else is the plan's own words, escaped."""
    return INLINE_BOLD.sub(r"<strong>\1</strong>", INLINE_CODE.sub(r"<code>\1</code>", e(text)))


def table_html(lines: list[str], colours: bool, directions: bool = False) -> str:
    rows = [split_row(l) for l in lines]
    if directions:  # mixed picks (A+C) join the plan after the covers are drawn; the plan page never shows them
        rows = [r for i, r in enumerate(rows) if i < 2 or not MIX_LABEL.fullmatch(r[0])]
    out = ["<table><tr>" + "".join(f"<th>{inline(c)}</th>" for c in rows[0]) + "</tr>"]
    for row in rows[2:]:
        cells_ = []
        for c in row:
            swatch = HEX.search(c) if colours else None
            cells_.append("<td>" + (f'<span class="sw" style="background:{swatch.group(0)}"></span>' if swatch else "") + inline(c) + "</td>")
        out.append("<tr>" + "".join(cells_) + "</tr>")
    return "".join(out) + "</table>"


def figure_html(caption: str, path: Path, page_folder: Path) -> str:
    rel = os.path.relpath(path, page_folder).replace(os.sep, "/")
    try:  # a small picture (a cropped reference) is shown at its own size, never stretched to the page width
        from PIL import Image
        with Image.open(path) as im:
            cap = f' style="max-width:{im.width}px"'
    except Exception:
        cap = ""
    return (f'<figure><figcaption>{e(caption)}</figcaption><img loading="lazy" src="{quote(rel)}"{cap}>'
            f'<div class="fn">{e(path.name)}</div></figure>')


def markdown_html(text: str, extra_after: dict[int, str] | None = None) -> str:
    """A plan file as the approved page shows it (the plan page the owner approved on 2026-10-30): `# ` is the box title, `## ` and `### ` are headings,
    `- ` lines are a list, `|` lines are a real table, other lines are paragraphs. The candidate cover table keeps only its
    heading. `extra_after` maps a fixed-section index to figures put at the end of that section."""
    out, bullets, table, heading, current, first = [], [], [], "", None, True
    def flush():
        nonlocal bullets, table
        if bullets:
            out.append("<ul>\n" + "\n".join(bullets) + "\n</ul>")
            bullets = []
        if table:
            if CANDIDATES not in heading:
                out.append(table_html(table, "颜色和层级" in heading, "封面方向" in heading))
            table = []
    for line in text.splitlines():
        if line.lstrip().startswith("|"):
            if bullets:
                flush()
            table.append(line)
            continue
        flush()
        if not line.strip():
            continue
        m = re.match(r"^(#+)\s*(.*?)\s*$", line)
        if m:
            level, words = len(m.group(1)), m.group(2)
            if level == 2:
                if extra_after and current in extra_after:
                    out.append(extra_after.pop(current))
                current = section_index(words)
            heading = words
            tag = "h2" if level == 1 and first else {1: "h3", 2: "h3", 3: "h4"}.get(level, "h5")
            first = first and level != 1
            out.append(f"<{tag}>{inline(words)}</{tag}>")
            continue
        b = re.match(r"^(\s*)-\s+(.*)$", line)
        if b:
            bullets.append(f'<li class="sub">{inline(b.group(2))}</li>' if len(b.group(1)) >= 2 else f"<li>{inline(b.group(2))}</li>")
            continue
        out.append(f"<p>{inline(line.strip())}</p>")
    flush()
    if extra_after:
        for k in sorted(extra_after):
            out.append(extra_after[k])
    return "\n".join(out)


COPY_NAMES = ("草稿.md", "note.md")  # the post's copy: the approved draft first, the finished note otherwise
WORDING_SECTION = "上图逐字清单"
WORDING_STYLE = ('.wording{border:2px solid #A07E62;padding:22px 26px}.wording h2{font-size:22px}'
                 '.wording .copy-title{font-size:20px;border:none;margin:6px 0 10px}.wording p,.wording li{font-size:17px;line-height:1.8}'
                 '.wording .tags{color:#A07E62}.wording h4.card-name{margin:16px 0 2px;color:#A07E62;font-size:14px}'
                 '.wording p.card-line{margin:2px 0}.wording p.card-title{font-weight:700}')


def find_copy(plan: Path, named: str | None) -> Path:
    """The post's copy file: the one named, else 草稿.md or note.md beside the plan or in the post folder above it."""
    if named:
        if not Path(named).is_file():
            _die(f"--copy {named}：帖子文案文件不在磁盘上")
        return Path(named)
    for folder in (plan.parent, plan.parent.parent):
        for name in COPY_NAMES:
            if (folder / name).is_file():
                return folder / name
    _die(f"缺帖子文案：在 {plan.parent} 和 {plan.parent.parent} 里找不到 {'、'.join(COPY_NAMES)}，或用 --copy 指明。"
         "计划页最上面要放帖子文案和卡上的字（issue 144）")


def copy_html(text: str) -> str:
    """The post's copy as written: the `# ` line is the title, a line of #tags stays one line, every other line a paragraph."""
    out = []
    for line in text.splitlines():
        raw = line.strip()
        if not raw:
            continue
        if raw.startswith("# "):
            out.append(f'<h3 class="copy-title">{e(raw[2:].strip())}</h3>')
        elif raw.startswith("#"):
            out.append(f'<p class="tags">{e(raw)}</p>')
        else:
            out.append(f"<p>{e(raw)}</p>")
    return "\n".join(out)


def wording_lines(text: str) -> str:
    """The lines of the plan's 上图逐字清单 section, unchanged, for the top of the page."""
    out, inside = [], False
    for line in text.splitlines():
        m = SECTION_HEADING.match(line)
        if m:
            inside = WORDING_SECTION in m.group(1)
            continue
        if inside:
            out.append(line)
    return "\n".join(out)


def card_label(name: str) -> str:
    """The team reads Chinese: card_1 / 1 is 第1张（封面）, card_N is 第N张; anything else stays as written."""
    m = re.fullmatch(r"(?:card_?)?(\d+)", name.strip(), re.I)
    if not m:
        return name
    n = int(m.group(1))
    return f"第{n}张（封面）" if n == 1 else f"第{n}张"


HEADING_GAP = "　"  # the one full-width space that marks a heading's pause (issue 199)
COMMAS = ("，", ",")


def check_heading_commas(text: str) -> None:
    """A heading in the word-for-word list (a 块 cell containing 标题) carries no comma: a pause is the gap 「　」 (issue 199)."""
    for _heading, rows in tables(wording_lines(text)):
        head = split_row(rows[0])
        if "文字" not in head or "块" not in head:
            continue
        for row in (split_row(r) for r in rows[2:]):
            if len(row) == len(head) and "标题" in row[head.index("块")] and any(c in row[head.index("文字")] for c in COMMAS):
                _die(f"「上图逐字清单」{row[0]} 的标题「{row[head.index('文字')]}」带逗号：卡上的标题不出现逗号，"
                     f"要停顿的地方把逗号换成「{HEADING_GAP}」（issue 199）。{LAYOUT_HINT}")


def card_words_html(lines: str) -> str:
    """The card wording at the top of the page: when the section is a table with a card column and a 文字 column, each
    card's words alone, card by card, in order (headings in bold); sources stay in the plan below. Otherwise the section
    as written."""
    for _heading, rows in tables(lines):
        head = split_row(rows[0])
        if "文字" not in head:
            continue
        card_col, word_col = 0, head.index("文字")
        block_col = head.index("块") if "块" in head else None
        out, current = [], None
        for row in (split_row(r) for r in rows[2:]):
            if len(row) != len(head):
                continue
            if row[card_col] != current:
                current = row[card_col]
                out.append(f'<h4 class="card-name">{e(card_label(current))}</h4>')
            title = block_col is not None and "标题" in row[block_col]
            out.append(f'<p class="card-line{" card-title" if title else ""}">{e(row[word_col])}</p>')
        return "\n".join(out)
    return markdown_html(lines)


def wording_sections(copy: Path, text: str) -> list[str]:
    """Two boxes at the top: the post's own text, then the words on the cards (owner, 2026-11-02: split them)."""
    return [f'<section id="copy" class="wording"><h2>帖子文案</h2>\n{copy_html(copy.read_text(encoding="utf-8"))}\n</section>',
            f'<section id="card-words" class="wording"><h2>卡上的字</h2>\n{card_words_html(wording_lines(text))}\n</section>']


def build_page(plan: Path, sets_folder: Path, page: Path, copy_file: str | None = None) -> str:
    text = plan.read_text(encoding="utf-8")
    headings = check_sections(text, plan.name)
    if not any(h == PICK for _, h in headings) and not any(plan.parent.glob(PLANNED_BEFORE)):
        _die(f"{plan.name} 没有「{PICK}」：每篇新帖子都先让人选一个方向，再写计划（issue 305）。"
             "照 skills/builtin/xhs-reference-visual/references/photo-scene-picked-direction.md 做")
    if any(h == JUDGEMENT for _, h in headings) and not section_lines(plan, JUDGEMENT):
        _die(f"{plan.name}「{JUDGEMENT}」：这一段是空的。{LAYOUT_HINT}")
    if any(h == JUDGEMENT for _, h in headings):
        for check in STANDING_CHECKS:
            if not any(re.search(rf"{check}[：:*`\s]*\w", line) for line in section_lines(plan, JUDGEMENT)):
                _die(f"{plan.name}「{JUDGEMENT}」缺一条「{check}：」，后面写这篇的具体东西（写法见 skills/builtin/xhs-reference-visual/references/photo-scene-picked-direction.md）")
    check_heading_commas(text)
    copy = find_copy(plan, copy_file)
    pictures = named_pictures(text, plan, plan.name)
    data = read_plan(text, sets_folder)
    companions = companion_files(plan, [r["卡"] for r in data["逐张计划"]])
    title = next((m.group(1) for m in re.finditer(r"^#\s+(.*?)\s*$", text, re.M)), plan.parent.name)
    extra = {i: "".join(figure_html(f"{p.name}", p, page.parent) for p in paths) for i, paths in pictures.items()}
    sets_index = FIXED_SECTIONS.index("研究的图集")
    extra[sets_index] = "".join(
        figure_html(f"{name}（并排图）", sets_folder / row["并排图"], page.parent) for name, row in data["sets"].items()) + extra.get(sets_index, "")
    boxes = [*wording_sections(copy, text), f'<section id="plan">{markdown_html(text, extra)}</section>']
    nav = [("copy", "帖子文案"), ("card-words", "卡上的字"), ("plan", "套系计划")]
    for path in companions:
        body = markdown_html(path.read_text(encoding="utf-8"))
        boxes.append(f'<section id="{e(path.name)}"><div class="src">文件：photo-scene/{e(path.name)}</div>{body}</section>')
        card = re.fullmatch(r"layout-plan-card_(.+)\.md", path.name)
        nav.append((path.name, "图标" if path.name == COMPANION_ICONS else "封面版面" if path.name == COMPANION_COVER else card_label(card.group(1))))
    names = "、".join(f"photo-scene/{n}" for n in [plan.name, *[p.name for p in companions]])
    return (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>{e(title)}</title><style>{PLAN_STYLE}{WORDING_STYLE}</style></head><body><main>\n'
        f'<div class="lead">这一页的文字从 Easel 的计划文件原样搬过来，没有改写：{e(names)}；最上面两块是帖子文案和卡上的字。图片是研究图集和包装照片的原图。'
        '<strong>还没有出任何图；计划页批准之前不画任何一张。</strong></div>\n'
        '<nav>' + "".join(f'<a href="#{e(i)}">{e(label)}</a>' for i, label in nav) + '</nav>'
        + "\n".join(boxes) + '\n</main></body></html>\n')


def cover_file(images: Path, letter: str) -> Path:
    found = [images / f"cover-{letter}{ext}" for ext in COVER_SUFFIXES if (images / f"cover-{letter}{ext}").is_file()]
    if len(found) != 1:
        _die(f"方向 {letter}：封面图 cover-{letter}（{'、'.join(COVER_SUFFIXES)} 中的一种）应在 {images} 里有且只有一张，找到 {len(found)} 张")
    return found[0]


OVERVIEW_SUFFIX = "-图组.jpg"
NOT_SAVED = "这套研究时没存下帖子的正文和评论。"
DIRECTIONS_STYLE = (".post{margin:12px 0}.post-title{font-size:18px;margin:8px 0}.post-facts{color:#8a7f70;font-size:14px}"
                    ".post-text{white-space:pre-wrap;font-size:15px;line-height:1.7;background:#FBF8F3;padding:10px 12px;border-radius:6px}"
                    ".comments{padding-left:22px}.comment{margin:6px 0;white-space:pre-wrap}.comment-who{color:#8a7f70}.comment-likes{color:#b3261e;font-size:13px}"
                    ".not-saved,.comments-problem{color:#8a7f70}.originals{display:grid;grid-template-columns:repeat(auto-fill,minmax(110px,1fr));gap:8px;margin:4px 0 10px}"
                    ".originals img{cursor:zoom-in}"
                    ".viewer{position:fixed;inset:0;z-index:10;background:rgba(0,0,0,.9);display:flex;align-items:center;justify-content:center;touch-action:pan-y pinch-zoom}"
                    ".viewer[hidden]{display:none}.viewer-image{max-width:100%;max-height:100%;object-fit:contain;user-select:none;-webkit-user-drag:none}"
                    ".viewer button{position:absolute;width:48px;height:48px;border:0;border-radius:24px;background:rgba(255,255,255,.18);color:#fff;font-size:30px;line-height:48px;cursor:pointer}"
                    ".viewer-close{top:12px;right:12px}.viewer-prev{left:12px;top:calc(50% - 24px)}.viewer-next{right:12px;top:calc(50% - 24px)}"
                    ".viewer-count{position:absolute;left:0;right:0;bottom:14px;margin:0;text-align:center;color:#fff;font-size:15px}"
                    "@media print{.viewer{display:none!important}}")
# One viewer for the page (issue 308, the owner 2026-12-12): a click opens the picture large on the same page; previous and next,
# the arrow keys or a swipe move through that post's pictures (wrapping round), Esc, the cross or the dark background close it.
VIEWER = ('<div class="viewer" hidden><button class="viewer-close" aria-label="关闭">✕</button>'
          '<button class="viewer-prev" aria-label="上一张">‹</button><img class="viewer-image" alt="">'
          '<button class="viewer-next" aria-label="下一张">›</button><p class="viewer-count"></p></div>\n<script>(function(){'
          'var v=document.querySelector(".viewer"),img=v.querySelector(".viewer-image"),count=v.querySelector(".viewer-count"),'
          'list=[],i=0,x0=null,swiped=false;'
          'function show(n){i=(n+list.length)%list.length;img.src=list[i].getAttribute("href");count.textContent=(i+1)+" / "+list.length;}'
          'function close(){v.hidden=true;document.body.style.overflow="";}'
          'document.querySelectorAll(".originals").forEach(function(strip){var links=[].slice.call(strip.querySelectorAll("a.original"));'
          'links.forEach(function(a,n){a.addEventListener("click",function(ev){ev.preventDefault();list=links;v.hidden=false;'
          'document.body.style.overflow="hidden";show(n);});});});'
          'v.querySelector(".viewer-prev").addEventListener("click",function(){show(i-1);});'
          'v.querySelector(".viewer-next").addEventListener("click",function(){show(i+1);});'
          'v.querySelector(".viewer-close").addEventListener("click",close);'
          'v.addEventListener("click",function(ev){if(ev.target===v&&!swiped)close();swiped=false;});'
          'v.addEventListener("pointerdown",function(ev){swiped=false;if(ev.target.tagName!=="BUTTON")x0=ev.clientX;});'
          'v.addEventListener("pointerup",function(ev){if(x0===null)return;var dx=ev.clientX-x0;x0=null;'
          'if(Math.abs(dx)>40){swiped=true;show(i+(dx<0?1:-1));}});'
          'img.addEventListener("dragstart",function(ev){ev.preventDefault();});'
          'document.addEventListener("keydown",function(ev){if(v.hidden)return;if(ev.key==="ArrowRight")show(i+1);'
          'else if(ev.key==="ArrowLeft")show(i-1);else if(ev.key==="Escape")close();});'
          '})();</script>\n')


def set_folder(plan: Path, sets_folder: Path, image: str) -> Path | None:
    """The studied set's own folder: `<set folder>-图组.jpg` names it; the brand's image-sets first, then the sets folder."""
    if not image.endswith(OVERVIEW_SUFFIX):
        return None
    name, where = image[:-len(OVERVIEW_SUFFIX)], plan.resolve().parents
    places = [sets_folder]
    if len(where) > 3 and where[0].name == "photo-scene" and where[1].name.startswith("帖子"):
        places.insert(0, where[3] / "品牌资料" / "对标笔记库" / "image-sets")
    return next((place / name for place in places if (place / name).is_dir()), None)


def originals_html(pictures: list[Path], page: Path) -> str:
    """The set's original pictures once, in order, linked where they are (relative to the page); the viewer opens them."""
    links = []
    for picture in pictures:
        href = quote(os.path.relpath(picture, page.parent).replace(os.sep, "/"))
        links.append(f'<a class="original" href="{href}"><img src="{href}" alt="{e(picture.name)}"></a>')
    return '<div class="originals">' + "".join(links) + "</div>"


def post_html(folder: Path | None) -> str:
    """The post's own words and numbers from post.json, unchanged; one line when the study did not save them."""
    data = folder / "post.json" if folder else None
    if not (data and data.is_file()):
        return f'<p class="not-saved">{NOT_SAVED}</p>'
    d = json.loads(data.read_text(encoding="utf-8"))
    facts = "　".join(([f"发布 {d['posted']}"] if d.get("posted") else []) +
                     [f"点赞 {d['likes']}", f"收藏 {d['saves']}", f"转发 {d['shares']}", f"评论 {d['comments']}"])
    comments = "".join(f'<li class="comment"><span class="comment-who">{e(c["nickname"])}</span>：<span class="comment-text">{e(c["text"])}</span>'
                       f'　<span class="comment-likes">赞 {c["likes"]}</span></li>' for c in d["top_comments"])
    return (f'<div class="post"><h4 class="post-title">{e(d["title"])}</h4><p class="post-facts">{e(facts)}</p>'
            f'<div class="post-text">{e(d["text"])}</div>'
            + (f'<h4>点赞最多的评论</h4><ol class="comments">{comments}</ol>' if comments else "")
            + (f'<p class="comments-problem">评论没取到：{e(d["comments_problem"])}</p>' if d.get("comments_problem") else "") + '</div>')


def build_directions_page(plan: Path, sets_folder: Path, page: Path) -> str:
    """Every studied set as a choice, lettered in the order of the table (issue 305). Needs only the 研究的图集 table."""
    text = plan.read_text(encoding="utf-8")
    rows = rows_of("研究的图集", tables(text))
    if rows is None:
        _die(f"计划里缺一张表：标题含「研究的图集」的表，列依次为 {' | '.join(SECTIONS['研究的图集'])}。{LAYOUT_HINT}")
    title = next((m.group(1) for m in re.finditer(r"^#\s+(.*?)\s*$", text, re.M)), plan.parent.name)
    articles = []
    for i, row in enumerate(rows):
        image = sets_folder / row["并排图"]
        if not row["并排图"] or not image.is_file():
            _die(f"「研究的图集」图集 {row['图集']}：并排图「{row['并排图']}」不在磁盘上（找过 {sets_folder}）")
        letter = chr(ord("A") + i)
        folder = set_folder(plan, sets_folder, row["并排图"])
        pictures = sorted(folder.glob("[0-9][0-9].jpg")) if folder else []
        path = os.path.relpath(image, page.parent).replace(os.sep, "/")
        shown = (originals_html(pictures, page) if pictures  # the overview only when the originals are not found: no picture twice
                 else f'<img class="cover-image" src="{quote(path)}" alt="{e(row["图集"])}">')
        articles.append(f'<article class="cover" data-direction="{letter}"><h3 class="cover-label">{letter}　{e(row["图集"])}</h3>'
                        f'{shown}<p>{e(row["借什么"])}</p><p class="lead">点赞 {e(row["点赞"])}　收藏 {e(row["收藏"])}</p>'
                        f'{post_html(folder)}</article>')
    return (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{e(title)}</title><style>{STYLE}{DIRECTIONS_STYLE}</style></head><body><div class="wrap"><h1>{e(title)}</h1>\n'
        '<h2>选一个方向</h2>\n<p class="lead">整篇照选定的这一个来。都不合适，就给自己的参考图。</p>\n'
        '<div class="covers">\n' + "\n".join(articles) + '\n</div>\n</div>\n' + VIEWER + '</body></html>\n')


def build_covers_page(plan: Path, images: Path, page: Path, mix: str | None = None, one_row: bool = False) -> str:
    text = plan.read_text(encoding="utf-8")
    found = tables(text)
    sections = {name: rows_of(name, found) for name in ("研究的图集", "封面方向", PICK)}
    for name, rows in sections.items():
        if rows is None and name != PICK:
            _die(f"计划里缺一张表：标题含「{name}」的表，列依次为 {' | '.join(SECTIONS[name])}。{LAYOUT_HINT}")
    sets = {r["图集"]: r for r in sections["研究的图集"]}
    check_directions(sections["封面方向"], sets, picked_direction(sections, text))
    title = next((m.group(1) for m in re.finditer(r"^#\s+(.*?)\s*$", text, re.M)), plan.parent.name)
    shown = sections["封面方向"][:len(DIRECTION_LETTERS)]
    if mix:
        shown = [r for r in sections["封面方向"][len(DIRECTION_LETTERS):] if r["方向"] == mix]
        if not shown:
            _die(f"--mix {mix}：「封面方向」表里没有这个混合选择的行（{LETTER_LIST} 本身不是混合选择）。{LAYOUT_HINT}")
    articles = []
    for row in shown:
        path = os.path.relpath(cover_file(images, row["方向"]), page.parent).replace(os.sep, "/")
        articles.append(
            f'<article class="cover" data-direction="{e(row["方向"])}"><h3 class="cover-label">{e(row["方向"])}</h3>'
            f'<img class="cover-image" src="{quote(path)}" alt="{e(row["方向"])}"><div class="dir-row">{cells(row)}</div></article>')
    return (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{e(title)}</title><style>{STYLE}</style></head><body><div class="wrap"><h1>{e(title)}</h1>\n'
        f'<h2>封面方向</h2>\n<p class="axes">{e(axes_line(text))}</p>\n<div class="covers {layout_class(one_row)}">\n' + "\n".join(articles) + '\n</div>\n</div></body></html>\n')


def section_lines(check: Path, heading: str, contains: bool = False) -> list[str]:
    """The non-empty lines under `## <heading>` in a check file (under every heading that contains it when `contains`);
    none when there is no file or no such section."""
    if not check.is_file():
        return []
    out, inside = [], False
    for line in check.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            name = line.lstrip("#").strip()
            inside = heading in name if contains else name == heading
        elif inside and line.strip():
            out.append(line)
    return out


NO_FAILURE = ("无", "没有")  # a 如实 line that only says there is nothing to report


def honest_lines(check: Path) -> list[str]:
    """A card's failure lines (issue 289): the lines under every heading that contains 如实, bullet marks dropped. A line that
    only says 无 or 没有, or has no words (a dash), is not one. The set page's label and the group sender both read this."""
    lines = [re.sub(r"^\s*[-*]\s+", "", line).strip() for line in section_lines(check, "如实", contains=True)]
    return [x for x in lines if re.search(r"\w", x) and x.rstrip("。.！! ") not in NO_FAILURE]


def check_set_file(checks: Path) -> None:
    """The set side-by-side page waits for the written set check: set.md in the checks folder, every section answered (issue 143)."""
    path = checks / SET_CHECK_FILE
    if not path.is_file():
        _die(f"整套检查文件 {SET_CHECK_FILE} 不在磁盘上（找过 {checks}）：整套并排看过之后，先写好它，每个条目一节。{SET_HINT}")
    text = path.read_text(encoding="utf-8")
    headings = {line.lstrip("#").strip() for line in text.splitlines() if line.startswith("#")}
    for name in SET_CHECK_SECTIONS:
        if name not in headings:
            _die(f"{SET_CHECK_FILE} 缺一节：「{name}」（找过 {path}）。{SET_HINT}")
        if not section_lines(path, name):
            _die(f"{SET_CHECK_FILE} 里「{name}」这一节下面没有写答案（{path}）。{SET_HINT}")


def check_card_file(checks: Path, card: str) -> None:
    """Each card's check file answers the size and the placement-and-grip sections, or says 不适用： and why (issue 175)."""
    name = f"card-{card}.md"
    path = checks / name
    if not path.is_file():
        _die(f"卡 {card} 的检查文件 {name} 不在磁盘上（找过 {checks}）：先写好它，含 {'、'.join('## ' + s for s in CARD_CHECK_SECTIONS)} 两节。{SET_HINT}")
    text = path.read_text(encoding="utf-8")
    headings = {line.lstrip("#").strip() for line in text.splitlines() if line.startswith("#")}
    for section in CARD_CHECK_SECTIONS:
        if section not in headings:
            _die(f"{name} 缺一节：## {section}（找过 {path}）。{SET_HINT}")
        lines = [re.sub(r"^\s*[-*]\s+", "", x).strip() for x in section_lines(path, section)]
        if not lines:
            _die(f"{name} 里 ## {section} 这一节下面没有写答案（{path}）。{SET_HINT}")
        if lines[0].startswith(NOT_APPLICABLE):
            if not lines[0][len(NOT_APPLICABLE):].strip():
                _die(f"{name} 里 ## {section} 写了「{NOT_APPLICABLE}」却没写原因（{path}）。{SET_HINT}")
        elif section == SIZE_SECTION and not LENGTH.search("\n".join(lines)):
            _die(f"{name} 里 ## {section} 没有带长度单位（cm、mm、厘米、毫米）的数字：商品的真实尺寸写进来；品牌资料里没有真实尺寸，就写一个带单位的估计值并标明“估计”（{path}）。{SET_HINT}")


def has_heading_row(text: str, card: str) -> bool:
    """True when the plan's 上图逐字清单 table has a row for this card whose 块 cell contains 标题."""
    for _heading, rows in tables(wording_lines(text)):
        head = split_row(rows[0])
        if "块" not in head:
            continue
        if any(len(r) == len(head) and r[0] == card and "标题" in r[head.index("块")] for r in map(split_row, rows[2:])):
            return True
    return False


def picked_cover(plan: Path, card: str) -> Path | None:
    """The file named by the newest cover-pick entry for this card in approvals.json beside the plan, voided or not; None when there is none."""
    record = plan.parent / "approvals.json"
    if not record.is_file():
        return None
    # the approvals script imports this one, so the record is read here, not through its loader
    picks = [e for e in json.loads(record.read_text(encoding="utf-8"))["entries"] if e["kind"] == "cover-pick" and e["card"] == card]
    return plan.parent / max(picks, key=lambda e: e["id"])["file"] if picks else None


def resolve_card(images: Path, card: str, plan: Path | None = None) -> tuple[Path, bool]:
    """The card's image and whether it is the picked cover standing in. A card-<卡> image wins. With the plan, card 1 (the
    first row of 逐张计划) with no card-<卡> image and no heading row in the word list is the picked cover (issue 253)."""
    found = [images / f"card-{card}{ext}" for ext in COVER_SUFFIXES if (images / f"card-{card}{ext}").is_file()]
    if len(found) == 1:
        return found[0], False
    missing = f"卡 {card}：卡图 card-{card}（{'、'.join(COVER_SUFFIXES)} 中的一种）应在 {images} 里有且只有一张，找到 {len(found)} 张"
    if found or plan is None:
        _die(missing)
    text = plan.read_text(encoding="utf-8")
    if card != rows_of("逐张计划", tables(text))[0]["卡"]:
        _die(missing)
    if has_heading_row(text, card):
        _die(f"{missing}。卡 {card} 在「{WORDING_SECTION}」里有标题，卡图 card-{card} 是有字的封面，它不在磁盘上，不能拿没有字的封面顶替")
    cover = picked_cover(plan, card)
    if cover is None or not cover.is_file():
        named = f"，批准记录里的封面是 {cover.name}，它不在磁盘上" if cover else f"，{plan.parent / 'approvals.json'} 里没有卡 {card} 的 cover-pick 条目（或没有这个文件）"
        _die(f"{missing}{named}：卡 {card} 没有 card-{card}，也没有可用的选定封面")
    return cover, True


def card_image(images: Path, card: str, plan: Path | None = None) -> Path:
    return resolve_card(images, card, plan)[0]


def build_set_page(plan: Path, images: Path, checks: Path, page: Path, one_row: bool = False) -> str:
    text = plan.read_text(encoding="utf-8")
    rows = rows_of("逐张计划", tables(text))
    if rows is None:
        _die(f"计划里缺一张表：标题含「逐张计划」的表，列依次为 {' | '.join(SECTIONS['逐张计划'])}。{LAYOUT_HINT}")
    title = next((m.group(1) for m in re.finditer(r"^#\s+(.*?)\s*$", text, re.M)), plan.parent.name)
    check_set_file(checks)
    for row in rows:
        check_card_file(checks, row["卡"])
    articles = []
    for row in rows:
        card = row["卡"]
        image, stands_in = resolve_card(images, card, plan)
        path = os.path.relpath(image, page.parent).replace(os.sep, "/")
        cover_note = f'<p class="cover-file">取自选定的封面：{e(image.name)}</p>' if stands_in else ""
        honest = honest_lines(checks / f"card-{card}.md")
        flag = "".join([f'<span class="not-passing">{NOT_PASSING}</span>'] + [f'<p class="honest">{e(x)}</p>' for x in honest]) if honest else ""
        articles.append(
            f'<article class="set-card" data-card="{e(card)}"><h3 class="set-label">{e(card)}</h3>{cover_note}'
            f'<img class="card-image" src="{quote(path)}" alt="{e(card)}"><div class="plan-row">{cells(row)}</div>{flag}</article>')
    return (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{e(title)}</title><style>{STYLE}</style></head><body><div class="wrap"><h1>{e(title)}</h1>\n'
        f'<h2>整套并排</h2>\n<div class="set {layout_class(one_row or len(rows) >= LONG_SET)}">\n' + "\n".join(articles) + '\n</div>\n</div></body></html>\n')


def cards_folder(plan: Path) -> Path:
    """Where the set page's cards are: `final/` beside the plan when that folder exists, otherwise `images/` (issue 269).
    The group sender's check asks this too, so the choice is made in this one place."""
    final = plan.parent / FINAL_FOLDER
    return final if final.is_dir() else plan.parent / DEFAULT_IMAGES_FOLDER


def cmd_set(a) -> int:
    plan = Path(a.plan)
    if not plan.is_file():
        _die(f"plan not found: {plan}")
    images = Path(a.images_folder) if a.images_folder else cards_folder(plan)
    checks = Path(a.checks_folder) if a.checks_folder else plan.parent / DEFAULT_CHECKS_FOLDER
    page = Path(a.output) if a.output else plan.parent / SET_PAGE_NAME
    content = build_set_page(plan, images, checks, page, a.row)
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(content, encoding="utf-8")
    print(f"OK: {page}")
    return 0


def cmd_covers(a) -> int:
    plan = Path(a.plan)
    if not plan.is_file():
        _die(f"plan not found: {plan}")
    images = Path(a.images_folder) if a.images_folder else plan.parent / DEFAULT_IMAGES_FOLDER
    page = Path(a.output) if a.output else plan.parent / COVERS_PAGE_NAME
    content = build_covers_page(plan, images, page, a.mix, a.row)
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(content, encoding="utf-8")
    print(f"OK: {page}")
    return 0


def cmd_directions(a) -> int:
    plan = Path(a.plan)
    if not plan.is_file():
        _die(f"plan not found: {plan}")
    sets_folder = Path(a.sets_folder) if a.sets_folder else plan.parent / DEFAULT_SETS_FOLDER
    page = Path(a.output) if a.output else plan.parent / DIRECTIONS_PAGE_NAME
    content = build_directions_page(plan, sets_folder, page)
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(content, encoding="utf-8")
    print(f"OK: {page}")
    return 0


def plan_page_name(plan: Path) -> str:
    """Inside a post folder (<brand>/<month plan>/帖子NN MM-DD <topic>/photo-scene/), the page says brand, post, date and
    topic at first sight (issue 144); anywhere else it keeps the plain default name."""
    parts = plan.resolve().parts
    if len(parts) >= 5 and parts[-2] == "photo-scene" and parts[-3].startswith("帖子"):
        return f"{parts[-5]} {parts[-3]} 计划页.html"
    return DEFAULT_PAGE_NAME


def cmd_build(a) -> int:
    plan = Path(a.plan)
    if not plan.is_file():
        _die(f"plan not found: {plan}")
    sets_folder = Path(a.sets_folder) if a.sets_folder else plan.parent / DEFAULT_SETS_FOLDER
    page = Path(a.output) if a.output else plan.parent / plan_page_name(plan)
    content = build_page(plan, sets_folder, page, a.copy)
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(content, encoding="utf-8")
    print(f"OK: {page}")
    return 0


PDF_LIMIT_MB = 8.0  # a review PDF over this is stopped and the largest images named (issue 145)
PDF_ORIGINALS_LIMIT_MB = 40.0  # with --originals every picture keeps its own pixels, so card text can be zoomed (issue 308)
PDF_LONG_EDGE = 1400  # the page shows a picture about 700 px wide; twice that stays sharp on a phone
PDF_BROWSERS = (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                "/mnt/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",  # the same browsers as seen from WSL
                "/mnt/c/Program Files/Microsoft/Edge/Application/msedge.exe",
                "/mnt/c/Program Files/Google/Chrome/Application/chrome.exe")
IMG_SRC = re.compile(r'(<img\b[^>]*?\bsrc=")([^"]+)(")')


def in_wsl() -> bool:
    return bool(os.environ.get("WSL_DISTRO_NAME"))


def windows_path(p: Path) -> str:
    """The path the Windows browser must be given; under WSL a Linux path is converted with wslpath."""
    if not in_wsl():
        return str(p)
    return subprocess.run(["wslpath", "-w", str(p)], capture_output=True, text=True, check=True).stdout.strip()


def browser_uri(p: Path) -> str:
    if not in_wsl():
        return p.as_uri()
    return "file:///" + quote(windows_path(p).replace("\\", "/"), safe="/:")


def scratch_folder() -> tempfile.TemporaryDirectory:
    """Under WSL the Windows browser can only read the Windows disk, so the scratch folder goes in Windows' own temp folder."""
    if not in_wsl():
        return tempfile.TemporaryDirectory()
    win_temp = subprocess.run(["cmd.exe", "/c", "echo %TEMP%"], capture_output=True, text=True).stdout.strip()
    folder = subprocess.run(["wslpath", "-u", win_temp], capture_output=True, text=True, check=True).stdout.strip()
    return tempfile.TemporaryDirectory(dir=folder)


def small_copy(src: Path, dest: Path) -> int:
    """Write a JPEG copy of src, long edge at most PDF_LONG_EDGE; the original is never touched. Returns the copy's size.
    Pillow when it is installed, ffmpeg otherwise (the WSL Python has no Pillow)."""
    try:
        from PIL import Image
    except ImportError:
        edge = PDF_LONG_EDGE
        graph = (f"scale='min({edge},iw)':'min({edge},ih)':force_original_aspect_ratio=decrease,"
                 "split[a][b];[a]drawbox=c=white:t=fill[w];[w][b]overlay")  # transparency becomes white, as with Pillow
        try:
            done = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", graph, "-frames:v", "1", "-q:v", "4", str(dest)],
                                  capture_output=True, text=True)
        except FileNotFoundError:
            _die("making small copies needs Pillow or ffmpeg, and neither is installed")
        if done.returncode != 0 or not dest.is_file():
            _die(f"ffmpeg could not make a small copy of {src}: {done.stderr.strip()}")
        return dest.stat().st_size
    with Image.open(src) as im:
        rgba = im.convert("RGBA")
        rgba.thumbnail((PDF_LONG_EDGE, PDF_LONG_EDGE))
        flat = Image.new("RGB", rgba.size, "white")
        flat.paste(rgba, mask=rgba.split()[-1])
        flat.save(dest, "JPEG", quality=82)
    return dest.stat().st_size


def original_copy(src: Path, tmp: Path, n: int) -> Path:
    """The picture at its own pixels for the PDF, never resized: a JPEG or PNG as its own bytes; any other kind (the study's
    pictures are WebP files named NN.jpg) as a JPEG of the same size, because the browser stores those uncompressed (issue 308)."""
    try:
        from PIL import Image
    except ImportError:  # shortcut: without Pillow every picture goes in as its own bytes; install Pillow if WebP PDFs get too big
        Image = None
    if Image is not None:
        with Image.open(src) as im:
            if im.format not in ("JPEG", "PNG"):
                rgba = im.convert("RGBA")
                flat = Image.new("RGB", rgba.size, "white")
                flat.paste(rgba, mask=rgba.split()[-1])
                dest = tmp / f"{n}.jpg"
                flat.save(dest, "JPEG", quality=95)
                return dest
    dest = tmp / f"{n}{src.suffix}"
    shutil.copyfile(src, dest)
    return dest


def cmd_pdf(a) -> int:
    page = Path(a.page)
    if not page.is_file():
        _die(f"page not found: {page}")
    browser = next((b for b in PDF_BROWSERS if Path(b).exists()), None)
    if not browser:
        _die("no Edge or Chrome found to print the page with")
    out = Path(a.output) if a.output else page.with_suffix(".pdf")
    limit = a.limit_mb if a.limit_mb is not None else PDF_ORIGINALS_LIMIT_MB if a.originals else PDF_LIMIT_MB
    with scratch_folder() as tmp:
        tmp = Path(tmp)
        copies: dict[str, int] = {}
        made: dict[Path, str] = {}  # a picture shown twice is copied once

        def swap(m):
            ref = m.group(2)
            if re.match(r"^(https?:|data:|file:)", ref):
                return m.group(0)
            src = (page.parent / unquote(ref)).resolve()
            if not src.is_file():
                _die(f"picture not found: {src} (named in {page.name})")
            if src not in made:
                if a.originals:  # in the scratch folder the browser can read (also under WSL)
                    dest = original_copy(src, tmp, len(made))
                    copies[src.name] = dest.stat().st_size
                else:
                    dest = tmp / f"{len(made)}.jpg"
                    copies[src.name] = small_copy(src, dest)
                made[src] = browser_uri(dest)
            return m.group(1) + made[src] + m.group(3)

        html_text = IMG_SRC.sub(swap, page.read_text(encoding="utf-8")).replace(' loading="lazy"', "")
        work_page = tmp / "page.html"
        work_page.write_text(html_text, encoding="utf-8")
        printed = tmp / "printed.pdf"
        subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={windows_path(tmp / 'profile')}",
                        f"--print-to-pdf={windows_path(printed)}", browser_uri(work_page)], capture_output=True, timeout=180)
        if not printed.is_file():
            _die("the browser did not write the PDF")
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(printed, out)
    size = out.stat().st_size
    print(f"OK: {out} ({size / 1048576:.1f} MB, {len(made)} pictures {'at their original size' if a.originals else 'as small copies'})")
    if size > limit * 1048576:
        biggest = ", ".join(f"{n} ({b // 1024} KB)" for n, b in sorted(copies.items(), key=lambda kv: -kv[1])[:5])
        _die(f"the PDF is {size / 1048576:.1f} MB, over the {limit} MB limit. Largest pictures: {biggest or 'none'}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Build the photo-scene plan page from the set plan")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("build", help="build the page")
    p.add_argument("--plan", required=True, help="the post's set-plan.md")
    p.add_argument("--sets-folder", help="the folder of studied-set images (default: image-sets/ beside the plan)")
    p.add_argument("--copy", help="the post's copy file (default: 草稿.md or note.md beside the plan or in the post folder)")
    p.add_argument("-o", "--output", help="the page to write (default: beside the plan)")
    p.set_defaults(func=cmd_build)
    q = sub.add_parser("directions", help="build the page that shows every studied set, for a person to pick one direction")
    q.add_argument("--plan", required=True, help="the post's set-plan.md; only its 研究的图集 table is needed")
    q.add_argument("--sets-folder", help="the folder of studied-set images (default: image-sets/ beside the plan)")
    q.add_argument("-o", "--output", help="the page to write (default: beside the plan)")
    q.set_defaults(func=cmd_directions)
    c = sub.add_parser("covers", help="build the page that shows the four drawn covers (a two-by-two grid by default)")
    c.add_argument("--plan", required=True, help="the post's set-plan.md")
    c.add_argument("--images-folder", help="the folder of cover-A/B/C/D images (default: images/ beside the plan)")
    c.add_argument("--row", action="store_true", help="lay the covers out in one row, left to right (for the owner's PC)")
    c.add_argument("-o", "--output", help="the page to write (default: beside the plan)")
    c.add_argument("--mix", help="show only the mixed cover of this row of the directions table (for example A+C)")
    c.set_defaults(func=cmd_covers)
    t = sub.add_parser("set", help="build the page that shows the whole drawn set (a grid for four cards or fewer, one row for five or more)")
    t.add_argument("--plan", required=True, help="the post's set-plan.md")
    t.add_argument("--row", action="store_true", help="lay four cards or fewer out in one row (a set of five or more is always one row)")
    t.add_argument("--images-folder", help="the folder of card-<卡> images (default: final/ beside the plan when that folder exists, otherwise images/)")
    t.add_argument("--checks-folder", help="the folder of card-<卡>.md check files and the set check set.md (default: checks/ beside the plan)")
    t.add_argument("-o", "--output", help="the page to write (default: beside the plan)")
    t.set_defaults(func=cmd_set)
    d = sub.add_parser("pdf", help="print a built page to a PDF that carries small copies of the images (--originals: the originals)")
    d.add_argument("--page", required=True, help="the built page (the .html)")
    d.add_argument("-o", "--output", help="the PDF to write (default: beside the page, same name)")
    d.add_argument("--originals", action="store_true",
                   help="put every picture in at its original pixels, never a small copy (the directions page; the plan page keeps small copies)")
    d.add_argument("--limit-mb", type=float, help="stop if the PDF is bigger than this (default 8, or 40 with --originals)")
    d.set_defaults(func=cmd_pdf)
    a = ap.parse_args()
    if not getattr(a, "func", None):
        ap.print_help()
        return 2
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
