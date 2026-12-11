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
    for must in ("每篇新帖子都走这一页", "plan_page.py directions", "draw_card.py", "从不传给出图引擎",
                 "商品的状态", "日常东西像真的", "每张卡同一样东西"):
        assert must in page, must
    assert "试用" not in page + skill
    assert "方向" in re.search(r"\*\*停下的地方：\*\*(.*)", skill).group(1).split("计划页")[0]
    for old in ("cover-versions", "drawing"):
        assert "选方向的帖子" in "".join((SKILL / "references" / f"photo-scene-{old}.md").read_text(encoding="utf-8").splitlines()[:4]), old


# The 2026-12-12 health review of the photo skill: the old pages say, in a note, which text a picked-direction post skips.
REFS = SKILL / "references"


def page(name: str) -> str:
    return (REFS / f"photo-scene-{name}.md").read_text(encoding="utf-8")


def line_with(text: str, needle: str) -> str:
    return next(l for l in text.splitlines() if needle in l)


def head(name: str, n: int = 6) -> str:
    return "".join(page(name).splitlines()[:n])


def test_finding_1_two_failed_redraws_stop_the_post_and_the_pages_that_say_otherwise_point_back():
    stop = line_with(page("picked-direction"), "两次还不过")
    for must in ("停下", "不再画", "检查表", "approvals", "整套页"):
        assert must in stop, must
    assert "选方向的帖子" in line_with(page("check-order"), "没有次数上限")
    assert "选方向的帖子" in line_with(page("set-page"), "一直不过的卡")
    assert "选方向的帖子" in head("approvals") and "停下" in head("approvals")


def test_finding_2_the_planning_page_opens_with_what_a_picked_direction_post_skips():
    top = head("setting", 5)
    for must in ("选方向的帖子", "风格锁", "不分摆拍和写实", "判断标准"):
        assert must in top, must


def test_findings_3_22_the_cover_table_has_one_way_per_path_and_the_old_names_are_explained():
    plan, picked = page("plan-page"), page("picked-direction")
    table = line_with(plan, "候选方向表")
    assert "选方向的帖子" in table and "老办法" in table and "三个轴" in table
    assert any("旧名" in l and "另外三个" in l for l in plan.splitlines() if "和另外两个怎么不同" in l)
    assert "旧名" in line_with(plan, "layout-plan-card_1-ABC")
    assert "旧名" in line_with(page("cover-versions"), "和另外两个怎么不同")
    cells = line_with(picked, "封面 A、B、C、D 是同一个方向")
    assert "记忆点" in cells and "必填" in cells and "撞上的卡和改法" in cells


def test_finding_4_a_passing_try_is_copied_to_its_final_name_on_a_picked_direction_post():
    picked = page("picked-direction")
    assert "复制成" in picked and "images/cover-" in picked and "还不存在" in picked


def test_finding_5_hand_lettering_is_the_one_prompt_easel_writes_on_a_picked_direction_post():
    picked = page("picked-direction")
    assert "手绘字除外" in line_with(picked, "Easel 不另写提示词")
    lettering = line_with(picked, "ai_image.py")
    for must in ("手绘字", "--base-image", "prompt_check.py", "draw_card.py"):
        assert must in lettering, must


def test_findings_6_14_editing_an_approved_card_on_a_picked_direction_post_uses_the_draw_command_and_its_request_file():
    top = head("approvals")
    for must in ("选方向的帖子", "draw_card.py", "--base", "--say", "request.txt", "收集的图", "提示词文件"):
        assert must in top, must


def test_finding_7_the_plan_line_is_sent_as_written_and_changing_it_means_a_new_approval():
    picked = page("picked-direction")
    assert "一个字都不会再改" not in picked
    assert "重建计划页，重新批准" in line_with(picked, "照原样送出去")


def test_finding_8_team_pictures_reach_codex_only_through_the_pick():
    plan = line_with(page("plan-page"), "团队发来的哪几张图")
    for must in ("老办法", "选方向的帖子", "给 Codex 看的图", "只是字"):
        assert must in plan, must
    assert "不会传" in line_with(page("picked-direction"), "给 Codex 看的图")


def test_finding_9_hand_checks_on_a_picked_direction_post_do_not_wait_on_a_route():
    top = head("hand-body-wording", 6)
    for must in ("选方向的帖子", "不分摆拍和写实", "手的样子", "--hand"):
        assert must in top, must
    assert "选方向的帖子" in line_with(page("set-page"), "`## 手的样子`")


def test_finding_10_the_overview_picture_is_never_listed_for_codex():
    assert "并排总览图从不写" in line_with(page("picked-direction"), "给 Codex 看的图")


def test_findings_12_15_16_17_18_23_the_pack_conflicts_are_overridden_in_the_study_pages_own_list():
    study = page("topic-study")
    block = study.split("不执行，以这里为准", 1)[1].split("\n## ", 1)[0]
    for must in ("去 AI 感", "EXECUTION-BRIEF", "与其他图片的背景区别", "选主参考", "三个封面", "三个策略方向",
                 "PORTRAIT-PROMPT-RULES", "`case/`", "photo-scene/case/"):
        assert must in block, must


def test_finding_13_the_same_person_comes_from_one_picture_chosen_in_a_stated_order():
    person = line_with(page("picked-direction"), "--person")
    for must in ("封面里有人", "第一张画出这个人", "模特图"):
        assert must in person, must
    assert "选方向的帖子" in page("people")


def test_finding_20_the_same_objects_rule_is_compared_in_one_place_and_the_others_point_to_it():
    picked = page("picked-direction")
    standing = line_with(picked, "`每张卡同一样东西：`")
    assert "check-order" in standing and "第一张拍到它" not in standing
    assert "第一张拍到它" not in line_with(page("cover-versions"), "`--start-image ")
    assert "第一张拍到它" not in line_with(page("drawing"), "`--start-image`")
    assert sum(page(n).count("第一张拍到它") for n in ("approvals", "check-order", "drawing", "cover-versions",
                                                        "setting", "set-page", "picked-direction")) == 2


def test_finding_21_the_two_fixed_headings_are_named_and_the_real_size_is_written_once():
    line = line_with(page("picked-direction"), "两节固定标题")
    for must in ("`## 商品真实大小`", "`## 摆放和握法`", "商品的状态"):
        assert must in line, must


def test_finding_24_the_letters_on_the_directions_page_are_not_the_cover_letters():
    line = line_with(page("picked-direction"), "图集的号")
    assert "封面" in line and "图集名" in line


def test_on_nano_banana_3_a_failed_picture_is_not_redrawn_and_the_codex_redraw_line_stays():
    """Issue 312: the owner's ruling of 2026-12-12 disables the automatic redraw on the Google engine only."""
    page = (SKILL / "references" / "photo-scene-picked-direction.md").read_text(encoding="utf-8")
    line = next((l for l in page.splitlines() if l.startswith("- 不合格，用同一条命令再画。")), "")
    assert "重画两次还不过，就停下，把图和没过的那一条给用户看，不再画。" in line, line
    for must in ("`IMG_PROVIDER=google`", "这一页说的重画都不做", "每张只画一次", "用户说重画哪张才重画哪张"):
        assert must in line, (must, line)


def test_each_cover_row_and_each_cover_are_set_beside_the_picked_sets_own_pictures():
    """Issue 310: the plan's cover rows and the drawn covers are compared with the picked set's pictures, not only with the plan."""
    page = (SKILL / "references" / "photo-scene-picked-direction.md").read_text(encoding="utf-8")
    plan, check = page.split("## 2. 计划")[1].split("## 3. 画")[0], page.split("## 4. 检查")[1].split("## 5.")[0]
    assert "给人看计划页之前" in plan and "选定那一套的原图" in plan
    assert "选定那一套的原图" in check
    for must in ("主体", "取景", "姿势", "人", "整体样子"):
        assert must in check.split("选定那一套的原图")[1].split("\n")[0], must
