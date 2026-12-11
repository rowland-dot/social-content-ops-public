"""Issue 305: a photo post's plan holds one picked direction. Seam: the command line of plan_page.py, on the example plan of
tests/test_xhs_plan_page.py with the two new sections added. A plan without them is covered by that file, unchanged."""
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("plan_page_helpers", Path(__file__).with_name("test_xhs_plan_page.py"))
_plan = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_plan)
SCRIPT, work = _plan.SCRIPT, _plan.work  # work is a fixture, used by name
SKILL = SCRIPT.parents[1]

PICK_HEAD = "| 图集 | 谁选的 | 日期 | 原话 | 给 Codex 看的图 |\n|---|---|---|---|---|\n"
PICK_ROW = "| 套A（冷水化开） | 负责人 | 2026-12-12 | 选 A，要这种光 | 无 |\n"
STANDING = ("商品的状态", "日常东西像真的", "每张卡同一样东西")  # the owner, 2026-12-12: in every post's judgement
JUDGEMENT = "- 看得出是早上的光\n- 手正常，五根手指\n" + "".join(f"- {s}：这篇的具体东西\n" for s in STANDING)
COVERS = (
    "| A | 套A（冷水化开） | 俯拍 | 近景 | 量勺里的粉 |  | 一勺粉 | 和另外三个不同 |\n"
    "| B | 套A（冷水化开） | 平视 | 中景 | 整个台面 |  | 一杯水 | 和另外三个不同 |\n"
    "| C | 套A（冷水化开） | 斜侧 45 度 | 特写 | 手里的杯子 |  | 一只杯 | 和另外三个不同 |\n"
    "| D | 套A（冷水化开） | 仰拍 | 远景 | 窗边的光 |  | 一扇窗 | 和另外三个不同 |\n")
CARDS = _plan.CARDS_ROWS.replace("套B（早餐台面）", "套A（冷水化开）")


def picked_plan(pick: str | None = PICK_ROW, judgement: str | None = JUDGEMENT, covers: str = COVERS, cards: str = CARDS) -> str:
    text = _plan.plan_text(directions=covers, cards=cards)
    if pick is not None:
        text = text.replace("## 同一个家（厨房）", f"## 选定的方向\n{PICK_HEAD}{pick}\n## 同一个家（厨房）")
    if judgement is not None:
        text += f"\n## 判断标准\n{judgement}"
    return text


def stops(proc, *needles):
    assert proc.returncode == 2, (proc.returncode, proc.stdout, proc.stderr)
    for n in needles:
        assert n in proc.stdout + proc.stderr, (n, proc.stdout + proc.stderr)


def builds(proc):
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_a_plan_with_one_picked_direction_builds_and_the_page_shows_the_pick_and_the_judgement(work):
    builds(_plan.build(work, picked_plan()))
    page = next(work.glob("*.html")).read_text(encoding="utf-8")
    assert "选 A，要这种光" in page and "看得出是早上的光" in page


def test_a_cover_from_another_set_stops_the_build(work):
    stops(_plan.build(work, picked_plan(covers=COVERS.replace("| B | 套A（冷水化开）", "| B | 套B（早餐台面）"))), "方向 B", "套A（冷水化开）")


def test_a_card_from_another_set_stops_the_build(work):
    stops(_plan.build(work, picked_plan(cards=_plan.CARDS_ROWS)), "卡 2", "套A（冷水化开）")


def test_two_covers_alike_in_all_three_stop_the_build_and_alike_in_two_do_not(work):
    alike_in_two = COVERS.replace("| 平视 | 中景 |", "| 俯拍 | 近景 |")
    builds(_plan.build(work, picked_plan(covers=alike_in_two)))
    stops(_plan.build(work, picked_plan(covers=alike_in_two.replace("整个台面", "量勺里的粉"))), "方向 B", "方向 A")


def test_one_new_section_without_the_other_stops_the_build(work):
    stops(_plan.build(work, picked_plan(judgement=None)), "判断标准")
    stops(_plan.build(work, picked_plan(pick=None)), "选定的方向")


@pytest.mark.parametrize("bad", [dict(judgement="\n"), dict(pick=PICK_ROW.replace("选 A，要这种光", "")), dict(pick=PICK_ROW * 2),
                                 dict(pick=PICK_ROW.replace("套A（冷水化开）", "没有的套"))])
def test_an_empty_judgement_an_empty_pick_cell_two_picks_or_an_unknown_set_stop_the_build(work, bad):
    stops(_plan.build(work, picked_plan(**bad)), "判断标准" if "judgement" in bad else "选定的方向")


@pytest.mark.parametrize("check", STANDING)
def test_a_judgement_without_one_of_the_three_standing_checks_stops_the_build(work, check):
    line = f"- {check}：这篇的具体东西\n"
    stops(_plan.build(work, picked_plan(judgement=JUDGEMENT.replace(line, ""))), "判断标准", check)
    stops(_plan.build(work, picked_plan(judgement=JUDGEMENT.replace(line, f"- {check}：\n"))), "判断标准", check)  # named, nothing said


def test_a_pick_written_as_a_sentence_stops_the_build(work):
    stops(_plan.build(work, picked_plan().replace(PICK_HEAD + PICK_ROW, "负责人选了套A。\n")), "选定的方向", "给 Codex 看的图")


def test_a_first_card_that_talks_about_the_other_covers_stops_the_build(work):
    first, rest = CARDS.split("\n", 1)
    cells = first.split("|")
    cells[9] = " 方向 A、B：无；方向 C：一只手 "
    stops(_plan.build(work, picked_plan(cards="|".join(cells) + "\n" + rest)), "方向 A", "四个封面")


def test_a_picked_plan_needs_no_four_studied_sets(work):
    one_set = _plan.SETS_ROWS.splitlines(keepends=True)[0]
    builds(_plan.build(work, picked_plan().replace(_plan.SETS_ROWS, one_set)))


def test_the_covers_page_accepts_a_picked_direction(work):
    plan = work / "set-plan.md"
    plan.write_text(picked_plan(), encoding="utf-8")
    builds(subprocess.run([sys.executable, str(SCRIPT), "covers", "--plan", str(plan)], capture_output=True, text=True, timeout=120))


def test_the_directions_page_shows_every_set_and_needs_nothing_else_in_the_plan(work):
    plan = work / "set-plan.md"
    plan.write_text(f"# 测试帖子\n\n## 研究的图集\n{_plan.SETS_HEAD}{_plan.SETS_ROWS}", encoding="utf-8")
    run = lambda: subprocess.run([sys.executable, str(SCRIPT), "directions", "--plan", str(plan)], capture_output=True, text=True, timeout=120)
    builds(run())
    page = (work / "方向选择页.html").read_text(encoding="utf-8")
    for words in ("套A（冷水化开）", "套D（窗边下午茶）", "步骤卡的排法 &amp; 小框", "image-sets/oat-water-A.png", ">A　套A（冷水化开）<", ">D　套D（窗边下午茶）<"):
        assert words in page, words
    (work / "image-sets" / "oat-cup-C.png").unlink()
    stops(run(), "oat-cup-C.png")


def test_a_new_plan_without_a_pick_stops_and_one_whose_plan_page_already_exists_still_builds(work):
    (work / "先前的计划页.pdf").unlink()
    stops(_plan.build(work, _plan.plan_text()), "选定的方向", "photo-scene-picked-direction.md")
    assert not list(work.glob("*计划页*"))
    (work / "方向选择页.html").write_text("x", encoding="utf-8")  # the page of choices is not a plan page
    stops(_plan.build(work, _plan.plan_text()), "选定的方向")
    (work / "测试 帖子01 计划页.html").write_text("x", encoding="utf-8")
    builds(_plan.build(work, _plan.plan_text()))


def test_every_new_post_takes_the_page_and_it_names_both_commands():
    page = (SKILL / "references" / "photo-scene-picked-direction.md").read_text(encoding="utf-8")
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    for must in ("每篇新帖子都走这一页", "plan_page.py directions", "draw_card.py", "从不传给 Codex",
                 "商品的状态", "日常东西像真的", "每张卡同一样东西"):
        assert must in page, must
    assert "试用" not in page + skill
    assert "方向" in re.search(r"\*\*停下的地方：\*\*(.*)", skill).group(1).split("计划页")[0]
    for old in ("cover-versions", "drawing"):
        assert "选方向的帖子" in "".join((SKILL / "references" / f"photo-scene-{old}.md").read_text(encoding="utf-8").splitlines()[:4]), old
