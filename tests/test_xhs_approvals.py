"""approvals.py: the photo-scene approval record, one per post (issue 111).

Seam: the `record` and `check` command lines of skills/builtin/xhs-reference-visual/scripts/approvals.py, run on a small
example plan and example images written for these tests. The record is `approvals.json` beside the plan; its fields and
the dependency list are in skills/builtin/xhs-reference-visual/references/photo-scene-approvals.md. Expected values are
the literals written below, never read back from the script.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "builtin" / "xhs-reference-visual" / "scripts" / "approvals.py"

CARDS = ("| 卡 | 读者的问题 | 主体 | 场景和小事 | 道具 | 机位 | 短文案 | 包装角色 | 手和人物 | 借的图集 |\n"
         "|---|---|---|---|---|---|---|---|---|---|\n"
         "| 1 | 一份是多少？ | 量勺 | 厨房台面 | 量勺 | 俯拍 | 一勺就够 | 主角 | 无 | 套A |\n"
         "| 2 | 冷水能化开吗？ | 玻璃杯 | 倒水 | 杯子 | 平视 | 冷水也能化 | 很小 | 无 | 套B |\n"
         "| 3 | 怎么喝？ | 杯子 | 餐桌 | 杯子 | 平视 | 早上喝 | 很小 | 无 | 套B |\n")
COLOURS = "| 层级 | 颜色 | 覆盖的元素 |\n|---|---|---|\n| 页头标题 | 暖橙 #F28C28 | 封面大标题 |\n"
ICONS = "| 图标 | 意思 | 出现的卡 |\n|---|---|---|\n| 细线对勾 | 做完了 | 1、2 |\n"


def plan_text(cards=CARDS, colours=COLOURS, icons=ICONS) -> str:
    return (f"# 测试套系计划\n\n## 逐张计划\n{cards}\n## 颜色和层级\n{colours}\n## 图标清单\n{icons}\n"
            "## 变更记录\n- 测试用\n")


@pytest.fixture
def work(tmp_path):
    (tmp_path / "images").mkdir()
    for name in ("cover-C.png", "card-2.png", "card-3.png"):
        (tmp_path / "images" / name).write_bytes(name.encode())
    (tmp_path / "set-plan.md").write_text(plan_text(), encoding="utf-8")
    return tmp_path


def run(work: Path, *args: str):
    return subprocess.run([sys.executable, str(SCRIPT), args[0], "--plan", str(work / "set-plan.md"), *args[1:]],
                          capture_output=True, text=True, timeout=60)


def record(work: Path, card: str, kind: str, image: str, *extra: str):
    return run(work, "record", "--card", card, "--kind", kind, "--file", f"images/{image}", "--date", "2026-10-28",
               "--words", "批准", *extra)


def approve_all(work: Path):
    assert record(work, "1", "cover-pick", "cover-C.png").returncode == 0
    assert record(work, "2", "set-page", "card-2.png").returncode == 0
    assert record(work, "3", "set-page", "card-3.png").returncode == 0


def entries(work: Path) -> list[dict]:
    return json.loads((work / "approvals.json").read_text(encoding="utf-8"))["entries"]


def voided(work: Path) -> dict[str, str]:
    return {e["card"]: e["voided"]["dependency"] for e in entries(work) if not e["valid"]}


def edit_plan(work: Path, old: str, new: str):
    plan = work / "set-plan.md"
    plan.write_text(plan.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")


def test_record_then_check_passes(work):
    approve_all(work)
    assert [e["card"] for e in entries(work)] == ["1", "2", "3"]
    assert entries(work)[0]["words"] == "批准" and entries(work)[0]["date"] == "2026-10-28"
    assert run(work, "check", "--today", "2026-10-29").returncode == 0


def test_changing_the_colour_table_voids_every_card_and_names_it(work):
    approve_all(work)
    edit_plan(work, "暖橙 #F28C28", "青绿 #2FA58A")
    proc = run(work, "check", "--today", "2026-10-29")
    assert proc.returncode == 1
    assert voided(work) == {"1": "table:颜色和层级", "2": "table:颜色和层级", "3": "table:颜色和层级"}
    assert entries(work)[0]["voided"]["found_on"] == "2026-10-29"
    assert "table:颜色和层级" in proc.stdout


def test_changing_the_picked_cover_voids_every_card_including_the_cover_itself(work):
    approve_all(work)
    (work / "images" / "cover-C.png").write_bytes(b"redrawn cover")
    assert run(work, "check", "--today", "2026-10-29").returncode == 1
    assert voided(work) == {"1": "file:images/cover-C.png", "2": "file:images/cover-C.png", "3": "file:images/cover-C.png"}


def test_changing_one_cards_row_voids_only_that_card(work):
    approve_all(work)
    edit_plan(work, "冷水也能化", "冷水也能化开")
    assert run(work, "check", "--today", "2026-10-29").returncode == 1
    assert voided(work) == {"2": "row:2"}


def test_recording_a_second_approval_voids_nothing(work):
    assert record(work, "1", "cover-pick", "cover-C.png").returncode == 0
    assert record(work, "2", "set-page", "card-2.png").returncode == 0
    assert run(work, "check").returncode == 0
    assert record(work, "3", "set-page", "card-3.png").returncode == 0
    assert run(work, "check").returncode == 0
    assert voided(work) == {}


def test_a_voided_entry_stays_with_its_last_approved_file_and_is_not_revalidated(work):
    approve_all(work)
    edit_plan(work, "冷水也能化", "冷水也能化开")
    run(work, "check", "--today", "2026-10-29")
    edit_plan(work, "冷水也能化开", "冷水也能化")  # change undone: re-approval is a new entry, not a revived one
    assert run(work, "check").returncode == 1
    two = [e for e in entries(work) if e["card"] == "2"]
    assert len(two) == 1 and two[0]["file"] == "images/card-2.png" and two[0]["valid"] is False
    assert record(work, "2", "card-change", "card-2.png").returncode == 0
    assert [e["valid"] for e in entries(work) if e["card"] == "2"] == [False, True]


def test_a_typed_styling_file_and_a_prompt_images_list_are_dependencies(work):
    (work / "typed-styling.json").write_text('{"font_file": "a.ttf"}', encoding="utf-8")
    (work / "images" / "product.png").write_bytes(b"pack")
    (work / "prompt-2.txt").write_text("画一杯水\nimage: images/product.png\n", encoding="utf-8")
    approve_all(work)
    assert record(work, "2", "card-change", "card-2.png", "--prompt-file", "prompt-2.txt").returncode == 0
    (work / "images" / "product.png").write_bytes(b"other pack photo")
    assert run(work, "check").returncode == 1
    assert voided(work) == {"2": "file:images/product.png"}
    (work / "typed-styling.json").write_text('{"font_file": "b.ttf"}', encoding="utf-8")
    run(work, "check")
    assert set(voided(work)) == {"1", "2", "3"}


def test_check_with_no_record_file_exits_2_and_names_it(work):
    proc = run(work, "check")
    assert proc.returncode == 2 and "approvals.json" in proc.stderr
    assert not (work / "approvals.json").exists()


def test_an_entry_naming_a_card_not_in_the_plan_exits_2(work):
    proc = record(work, "9", "set-page", "card-2.png")
    assert proc.returncode == 2 and "9" in proc.stderr
    assert not (work / "approvals.json").exists()
    approve_all(work)
    edit_plan(work, "| 3 | 怎么喝？", "| 4 | 怎么喝？")
    proc = run(work, "check")
    assert proc.returncode == 2 and "3" in proc.stderr


def test_an_approved_image_not_on_disk_exits_2(work):
    proc = record(work, "2", "set-page", "missing.png")
    assert proc.returncode == 2 and "missing.png" in proc.stderr
    assert not (work / "approvals.json").exists()
    approve_all(work)
    (work / "images" / "card-3.png").unlink()
    proc = run(work, "check")
    assert proc.returncode == 2 and "card-3.png" in proc.stderr


# ---- issue 123: a plan-page approval depends on every file the page shows --------------------------


def plan_page_files(work: Path):
    for name in ("icon-list.md", "layout-plan-card_1-ABC.md", "layout-plan-card_2.md", "layout-plan-card_3.md"):
        (work / name).write_text(f"{name} 的计划\n", encoding="utf-8")
    assert record(work, "set", "plan-page", "card-2.png").returncode == 0


def test_changing_a_layout_plan_file_voids_a_plan_page_approval_and_names_the_file(work):
    plan_page_files(work)
    assert run(work, "check").returncode == 0
    (work / "layout-plan-card_2.md").write_text("改过的版面计划\n", encoding="utf-8")
    assert run(work, "check", "--today", "2026-10-29").returncode == 1
    assert voided(work) == {"set": "file:layout-plan-card_2.md"}


@pytest.mark.parametrize("name", ["icon-list.md", "layout-plan-card_1-ABC.md", "layout-plan-card_3.md"])
def test_changing_any_other_file_the_plan_page_shows_voids_the_plan_page_approval(work, name):
    plan_page_files(work)
    (work / name).write_text("改过\n", encoding="utf-8")
    assert run(work, "check").returncode == 1
    assert voided(work) == {"set": f"file:{name}"}


def test_changing_plan_text_outside_the_five_tables_voids_a_plan_page_approval(work):
    plan_page_files(work)
    edit_plan(work, "- 测试用", "- 测试用，改过")
    assert run(work, "check").returncode == 1
    assert voided(work) == {"set": "file:set-plan.md"}


# ---- issue 196: an approval is voided when the image it approved changes -----------------------------


def test_a_per_card_set_page_entry_is_voided_when_its_card_image_is_overwritten(work):
    assert record(work, "2", "set-page", "card-2.png").returncode == 0
    assert record(work, "3", "set-page", "card-3.png").returncode == 0
    assert run(work, "check").returncode == 0
    (work / "images" / "card-2.png").write_bytes(b"redrawn card 2")
    assert run(work, "check", "--today", "2026-12-01").returncode == 1
    assert voided(work) == {"2": "file:images/card-2.png"}


def test_a_card_change_entry_is_voided_when_its_base_image_changes(work):
    (work / "images" / "base.png").write_bytes(b"base")
    assert record(work, "2", "card-change", "card-2.png", "--base-file", "images/base.png").returncode == 0
    assert run(work, "check").returncode == 0
    (work / "images" / "base.png").write_bytes(b"other base")
    assert run(work, "check", "--today", "2026-12-01").returncode == 1
    assert voided(work) == {"2": "file:images/base.png"}


def test_a_lettering_pick_entry_is_voided_when_its_picked_lettering_image_changes(work):
    assert record(work, "set", "lettering-pick", "card-2.png").returncode == 0
    assert run(work, "check").returncode == 0
    (work / "images" / "card-2.png").write_bytes(b"new lettering")
    assert run(work, "check", "--today", "2026-12-01").returncode == 1
    assert voided(work) == {"set": "file:images/card-2.png"}


def test_a_plan_page_entry_is_not_voided_when_only_its_own_file_changes(work):
    plan_page_files(work)
    (work / "images" / "card-2.png").write_bytes(b"other picture")
    assert run(work, "check").returncode == 0
    assert voided(work) == {}


def test_record_card_set_kind_set_page_exits_2_names_the_per_card_route_and_writes_nothing(work):
    proc = record(work, "set", "set-page", "card-2.png")
    assert proc.returncode == 2 and "每张卡" in proc.stderr and "set-page" in proc.stderr
    assert not (work / "approvals.json").exists()
    assert record(work, "2", "set-page", "card-2.png").returncode == 0
    before = (work / "approvals.json").read_bytes()
    assert record(work, "set", "set-page", "card-2.png").returncode == 2
    assert (work / "approvals.json").read_bytes() == before


def test_an_old_whole_set_set_page_entry_with_no_file_dependency_still_passes_check(work):
    assert record(work, "set", "lettering-pick", "card-2.png").returncode == 0
    path = work / "approvals.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    old = data["entries"][0]
    old["kind"] = "set-page"  # the shape recorded before issue 196: whole set, tables only, no file: dependency
    old["deps"] = {d: f for d, f in old["deps"].items() if not d.startswith("file:")}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (work / "images" / "card-2.png").write_bytes(b"overwritten after approval")
    assert run(work, "check").returncode == 0
    assert voided(work) == {}


# ---- issue 149: a voided entry can be linked to the entry that replaced it ---------------------------


def replaced_card_2(work: Path):
    """Entries 1 to 3 approved, card 2's row changed (check voids entry 2), card 2 approved again as entry 4."""
    approve_all(work)
    edit_plan(work, "冷水也能化", "冷水也能化开")
    assert run(work, "check", "--today", "2026-11-11").returncode == 1
    assert record(work, "2", "card-change", "card-2.png").returncode == 0


def replace(work: Path, old: str, new: str):
    return run(work, "replace", "--entry", old, "--by", new)


def test_a_voided_entry_linked_to_its_replacement_is_history_and_the_check_passes(work):
    replaced_card_2(work)
    assert replace(work, "2", "4").returncode == 0
    assert [e.get("replaced_by") for e in entries(work)] == [None, 4, None, None]
    assert [e["valid"] for e in entries(work)] == [True, False, True, True]
    proc = run(work, "check")
    assert proc.returncode == 0
    assert "卡 2" in proc.stdout and "被条目 4 取代" in proc.stdout


def test_a_voided_entry_with_no_link_still_fails_the_check_and_says_how_to_link_it(work):
    replaced_card_2(work)
    proc = run(work, "check")
    assert proc.returncode == 1
    assert "row:2" in proc.stdout and "replace --entry 2 --by <新条目>" in proc.stdout


def refused(work: Path, old: str, new: str, words: str):
    """`replace` exits 2 with `words` on stderr and leaves approvals.json byte for byte as it was."""
    before = (work / "approvals.json").read_bytes()
    proc = replace(work, old, new)
    assert proc.returncode == 2 and words in proc.stderr
    assert (work / "approvals.json").read_bytes() == before


def test_replace_refuses_an_old_entry_that_is_still_valid(work):
    replaced_card_2(work)
    assert record(work, "2", "card-change", "card-2.png").returncode == 0  # entries 4 and 5 are both valid
    refused(work, "4", "5", "还有效")


def test_replace_refuses_a_new_entry_that_is_voided(work):
    replaced_card_2(work)
    edit_plan(work, "冷水也能化开", "冷水也能化开了")  # the row changes again, so entry 4 is voided too
    run(work, "check", "--today", "2026-11-12")
    refused(work, "2", "4", "已失效")


def test_replace_refuses_a_new_entry_that_is_not_later(work):
    (work / "images" / "product.png").write_bytes(b"pack")
    (work / "prompt-2.txt").write_text("画一杯水\nimage: images/product.png\n", encoding="utf-8")
    assert record(work, "2", "set-page", "card-2.png").returncode == 0
    assert record(work, "2", "card-change", "card-2.png", "--prompt-file", "prompt-2.txt").returncode == 0
    (work / "images" / "product.png").write_bytes(b"other pack photo")  # voids entry 2 only
    assert run(work, "check").returncode == 1 and voided(work) == {"2": "file:images/product.png"}
    refused(work, "2", "1", "不晚于")


def test_replace_refuses_two_entries_for_different_cards(work):
    approve_all(work)
    edit_plan(work, "冷水也能化", "冷水也能化开")
    edit_plan(work, "早上喝", "早上喝一杯")
    assert run(work, "check").returncode == 1 and set(voided(work)) == {"2", "3"}
    assert record(work, "2", "card-change", "card-2.png").returncode == 0
    refused(work, "3", "4", "不是同一张卡")


def test_for_the_set_replace_refuses_different_kinds_and_accepts_the_same_kind(work):
    assert record(work, "set", "plan-page", "card-2.png").returncode == 0
    edit_plan(work, "- 测试用", "- 测试用，改过")
    assert run(work, "check").returncode == 1
    assert record(work, "set", "lettering-pick", "card-2.png").returncode == 0
    refused(work, "1", "2", "种类不同")
    assert record(work, "set", "plan-page", "card-2.png").returncode == 0
    assert replace(work, "1", "3").returncode == 0
    assert entries(work)[0]["replaced_by"] == 3


def test_replace_refuses_an_old_entry_that_was_already_replaced(work):
    replaced_card_2(work)
    assert replace(work, "2", "4").returncode == 0
    assert record(work, "2", "card-change", "card-2.png").returncode == 0
    refused(work, "2", "5", "已被取代")


def test_replace_refuses_an_entry_number_that_is_not_in_the_record(work):
    replaced_card_2(work)
    refused(work, "9", "4", "没有条目 9")
    refused(work, "2", "9", "没有条目 9")


def test_a_replacing_entry_voided_later_counts_on_its_own_and_the_old_one_stays_history(work):
    replaced_card_2(work)
    assert replace(work, "2", "4").returncode == 0
    edit_plan(work, "冷水也能化开", "冷水也能化开了")
    proc = run(work, "check", "--today", "2026-11-12")
    assert proc.returncode == 1
    assert [(e["id"], e["valid"], e.get("replaced_by")) for e in entries(work)] == [
        (1, True, None), (2, False, 4), (3, True, None), (4, False, None)]
    assert "被条目 4 取代" in proc.stdout and "replace --entry 4 --by <新条目>" in proc.stdout


def test_a_replaced_by_naming_an_entry_not_in_the_record_exits_2_and_writes_nothing(work):
    replaced_card_2(work)
    path = work / "approvals.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["entries"][1]["replaced_by"] = 9
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    before = path.read_bytes()
    proc = run(work, "check")
    assert proc.returncode == 2 and "没有条目 9" in proc.stderr
    assert path.read_bytes() == before


def test_a_change_to_the_zhangzhang_table_voids_the_set_entries_and_linking_them_makes_the_check_pass(work):
    """Post 04's shape: set entries voided by a change to the 逐张计划 table, then approved again and linked."""
    assert record(work, "set", "plan-page", "card-2.png").returncode == 0
    assert record(work, "set", "lettering-pick", "card-2.png").returncode == 0
    edit_plan(work, "冷水也能化", "冷水也能化开")
    proc = run(work, "check", "--today", "2026-11-11")
    assert proc.returncode == 1
    assert [(e["id"], e["voided"]["dependency"]) for e in entries(work)] == [(1, "table:逐张计划"), (2, "table:逐张计划")]
    assert record(work, "set", "plan-page", "card-2.png").returncode == 0
    assert record(work, "set", "lettering-pick", "card-2.png").returncode == 0
    assert run(work, "check").returncode == 1  # not linked yet
    assert replace(work, "1", "3").returncode == 0 and replace(work, "2", "4").returncode == 0
    proc = run(work, "check")
    assert proc.returncode == 0
    assert "被条目 3 取代" in proc.stdout and "被条目 4 取代" in proc.stdout
    assert [(e["id"], e["valid"], e.get("replaced_by")) for e in entries(work)] == [
        (1, False, 3), (2, False, 4), (3, True, None), (4, True, None)]


# ---- issue 276: a card the team adds after the plan page is approved ---------------------------------


def test_a_card_added_after_approval_goes_from_added_to_check_exit_0_by_the_approvals_page_commands(work):
    """The page's order on a plan with icons and three approved cards: check, add the card to the plan, approve the
    whole set again, link every voided entry. Expected ids are counted by hand from the order the entries are recorded."""
    plan_page_files(work)  # entry 1: plan-page
    assert record(work, "set", "lettering-pick", "card-2.png").returncode == 0  # entry 2
    approve_all(work)  # entries 3 (cover pick), 4 and 5 (set pages of cards 2 and 3)
    assert run(work, "check").returncode == 0  # the check before the edit: everything was valid
    (work / "images" / "card-4.png").write_bytes(b"card-4.png")
    (work / "layout-plan-card_4.md").write_text("layout-plan-card_4.md 的计划\n", encoding="utf-8")
    edit_plan(work, "| 套B |\n\n", "| 套B |\n| 4 | 能空腹喝吗？ | 杯子 | 窗边 | 杯子 | 平视 | 饭后更好 | 很小 | 无 | 套B |\n\n")
    edit_plan(work, "| 1、2 |", "| 1、2、4 |")
    assert run(work, "check", "--today", "2026-12-08").returncode == 1
    assert {e["id"]: e["voided"]["dependency"] for e in entries(work) if not e["valid"]} == {
        1: "table:逐张计划", 2: "table:逐张计划", 3: "table:图标清单", 4: "table:图标清单", 5: "table:图标清单"}
    for card, image in (("1", "cover-C.png"), ("2", "card-2.png"), ("3", "card-3.png"), ("4", "card-4.png")):  # entries 6 to 9
        assert record(work, card, "set-page", image).returncode == 0
    assert record(work, "set", "plan-page", "card-2.png").returncode == 0  # entry 10
    assert record(work, "set", "lettering-pick", "card-2.png").returncode == 0  # entry 11
    assert run(work, "check").returncode == 1  # recorded, not linked yet
    for old, new in ((3, 6), (4, 7), (5, 8), (1, 10), (2, 11)):
        assert replace(work, str(old), str(new)).returncode == 0
    assert run(work, "check").returncode == 0
    assert [e["valid"] for e in entries(work)] == [False] * 5 + [True] * 6
