"""Issue 143: the set side-by-side page is not built until the written set check (set.md) answers every item.

Seam: the `set` command line of skills/builtin/xhs-reference-visual/scripts/plan_page.py, run on the example plan of
tests/test_xhs_plan_page.py with two drawn cards. The check file is `set.md` in the checks folder, one `## ` section per
set-level item. Expected values are the literals below, never read back from the script.
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

# Loaded by path, not as `tests.test_xhs_plan_page`: in a full run another `tests` package shadows this folder's name.
_spec = importlib.util.spec_from_file_location("_plan_page_examples", Path(__file__).with_name("test_xhs_plan_page.py"))
_examples = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_examples)
PNG, plan_text = _examples.PNG, _examples.plan_text

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "builtin" / "xhs-reference-visual" / "scripts" / "plan_page.py"

SECTIONS = [
    "标题的位置和字体", "正文的位置和字号", "图标全有或全无", "每只手数过手指", "手和身体的透视与比例",
    "包装只在封面当主角", "每张卡的照片各不相同并画出卡上的字说到的东西", "整套色调和封面一致"]
ANSWER = "两张卡并排看过：一致。"

# Issue 175: each card's own check file `card-<卡>.md` holds these two sections; wording exact.
SIZE = "商品真实大小"
PLACE = "摆放和握法"
CARD_SIZES = {"cm": "宽 12 cm，高 18 cm，对着手掌宽 8 cm 比过。", "mm": "宽 120mm，高 180mm，对着玻璃杯比过。",
              "厘米": "宽 12 厘米，高 18 厘米，对着台面比过。", "毫米": "宽 120毫米，高 180毫米，对着手比过。"}
PLACE_ANSWER = "放在台面上站得住，手托着底，握得住它的重量。"
NOT_APPLICABLE = "不适用：这张卡没有商品。"


def card_check(size: str | None = CARD_SIZES["cm"], place: str | None = PLACE_ANSWER, empty: str | None = None) -> str:
    """A card check file; `size` or `place` None leaves that heading out, `empty` leaves one heading with no answer."""
    out = ["# 卡检查", "", "## 如实", ""]
    for name, answer in ((SIZE, size), (PLACE, place)):
        if answer is None:
            continue
        out += [f"## {name}", "" if name == empty else f"- {answer}", ""]
    return "\n".join(out)


def set_check(skip: str | None = None, empty: str | None = None) -> str:
    """A set check file answering every item; `skip` leaves one heading out, `empty` leaves one heading with no answer."""
    out = ["# 整套检查", ""]
    for name in SECTIONS:
        if name == skip:
            continue
        out.append(f"## {name}")
        out.append("" if name == empty else f"- {ANSWER}")
        out.append("")
    return "\n".join(out)


@pytest.fixture
def drawn(tmp_path):
    (tmp_path / "images").mkdir()
    for card in ("1", "2"):
        (tmp_path / "images" / f"card-{card}.png").write_bytes(PNG)
    (tmp_path / "checks").mkdir()
    for card in ("1", "2"):
        (tmp_path / "checks" / f"card-{card}.md").write_text(card_check(), encoding="utf-8")
    return tmp_path


def run_set(folder: Path, *extra: str) -> subprocess.CompletedProcess:
    plan = folder / "set-plan.md"
    plan.write_text(plan_text(), encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPT), "set", "--plan", str(plan), *extra],
                          capture_output=True, text=True, timeout=120)


def test_set_exits_2_and_writes_no_page_when_set_md_is_missing_and_the_error_names_the_file(drawn):
    proc = run_set(drawn)
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "set.md" in proc.stderr
    assert not (drawn / "整套并排页.html").exists()


def test_set_exits_2_when_the_checks_folder_does_not_exist_and_names_the_file(drawn):
    proc = run_set(drawn, "--checks-folder", str(drawn / "nowhere"))
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "set.md" in proc.stderr
    assert not (drawn / "整套并排页.html").exists()


@pytest.mark.parametrize("item", SECTIONS)
def test_set_exits_2_and_names_the_item_when_a_required_section_is_missing(drawn, item):
    (drawn / "checks" / "set.md").write_text(set_check(skip=item), encoding="utf-8")
    proc = run_set(drawn)
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert item in proc.stderr
    assert not (drawn / "整套并排页.html").exists()


@pytest.mark.parametrize("item", SECTIONS)
def test_set_exits_2_and_names_the_item_when_a_required_section_has_no_answer(drawn, item):
    (drawn / "checks" / "set.md").write_text(set_check(empty=item), encoding="utf-8")
    proc = run_set(drawn)
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert item in proc.stderr
    assert not (drawn / "整套并排页.html").exists()


def test_set_builds_the_page_as_before_when_the_file_answers_every_item(drawn):
    (drawn / "checks" / "set.md").write_text(set_check(), encoding="utf-8")
    proc = run_set(drawn)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    page = (drawn / "整套并排页.html").read_text(encoding="utf-8")
    assert page.count('class="set-card"') == 2
    assert 'class="set grid"' in page and "整套并排" in page
    assert ANSWER not in page  # the answers stay in the check file; the page is the cards beside their plan rows


def test_set_reads_set_md_from_the_checks_folder_given_on_the_command_line(drawn):
    elsewhere = drawn / "my-checks"
    elsewhere.mkdir()
    (elsewhere / "set.md").write_text(set_check(), encoding="utf-8")
    for card in ("1", "2"):
        (elsewhere / f"card-{card}.md").write_text(card_check(), encoding="utf-8")
    proc = run_set(drawn, "--checks-folder", str(elsewhere))
    assert proc.returncode == 0, proc.stdout + proc.stderr


def run_with_set_check(folder: Path) -> subprocess.CompletedProcess:
    (folder / "checks" / "set.md").write_text(set_check(), encoding="utf-8")
    return run_set(folder)


def refused(proc: subprocess.CompletedProcess, folder: Path, *named: str) -> None:
    assert proc.returncode == 2, proc.stdout + proc.stderr
    for word in named:
        assert word in proc.stderr
    assert not (folder / "整套并排页.html").exists()


@pytest.mark.parametrize("card", ["1", "2"])
def test_set_exits_2_and_names_the_card_when_its_check_file_is_missing(drawn, card):
    (drawn / "checks" / f"card-{card}.md").unlink()
    refused(run_with_set_check(drawn), drawn, f"card-{card}.md")


@pytest.mark.parametrize("card", ["1", "2"])
@pytest.mark.parametrize("section", [SIZE, PLACE])
def test_set_exits_2_and_names_the_card_and_section_when_a_section_is_missing(drawn, card, section):
    text = card_check(size=None if section == SIZE else CARD_SIZES["cm"], place=None if section == PLACE else PLACE_ANSWER)
    (drawn / "checks" / f"card-{card}.md").write_text(text, encoding="utf-8")
    refused(run_with_set_check(drawn), drawn, f"card-{card}.md", f"## {section}")


@pytest.mark.parametrize("section", [SIZE, PLACE])
def test_set_exits_2_and_names_the_card_and_section_when_a_section_has_no_answer(drawn, section):
    (drawn / "checks" / "card-2.md").write_text(card_check(empty=section), encoding="utf-8")
    refused(run_with_set_check(drawn), drawn, "card-2.md", f"## {section}")


@pytest.mark.parametrize("size", ["看起来跟手差不多大。", "宽 12，高 18，对着手比过。", "约 500g 一包，一只手托得住。", "宽 12 inch。"])
def test_set_exits_2_when_the_size_section_holds_no_number_with_a_length_unit(drawn, size):
    (drawn / "checks" / "card-2.md").write_text(card_check(size=size), encoding="utf-8")
    refused(run_with_set_check(drawn), drawn, "card-2.md", f"## {SIZE}")


@pytest.mark.parametrize("unit", list(CARD_SIZES))
def test_set_builds_when_the_size_section_holds_a_number_with_cm_mm_or_chinese_unit(drawn, unit):
    (drawn / "checks" / "card-2.md").write_text(card_check(size=CARD_SIZES[unit]), encoding="utf-8")
    proc = run_with_set_check(drawn)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_issue_204_set_builds_when_the_size_section_holds_an_estimate_marked_as_one(drawn):
    (drawn / "checks" / "card-2.md").write_text(card_check(size="约 35 cm（估计）"), encoding="utf-8")
    proc = run_with_set_check(drawn)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert (drawn / "整套并排页.html").exists()


def test_issue_204_the_refusal_for_a_size_with_no_number_no_longer_says_stop_and_ask_or_never_estimate(drawn):
    (drawn / "checks" / "card-2.md").write_text(card_check(size="看起来跟手差不多大。"), encoding="utf-8")
    proc = run_with_set_check(drawn)
    refused(proc, drawn, "card-2.md", f"## {SIZE}", "估计")
    assert "停下来问" not in proc.stderr
    assert "不估" not in proc.stderr


@pytest.mark.parametrize("section", [SIZE, PLACE])
def test_set_builds_when_a_section_says_not_applicable_with_a_reason(drawn, section):
    (drawn / "checks" / "card-1.md").write_text(
        card_check(size=NOT_APPLICABLE if section == SIZE else CARD_SIZES["cm"],
                   place=NOT_APPLICABLE if section == PLACE else PLACE_ANSWER), encoding="utf-8")
    proc = run_with_set_check(drawn)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_set_exits_2_when_not_applicable_has_no_reason(drawn):
    (drawn / "checks" / "card-1.md").write_text(card_check(size="不适用："), encoding="utf-8")
    refused(run_with_set_check(drawn), drawn, "card-1.md", f"## {SIZE}")


def test_set_still_marks_a_card_not_passing_from_its_honest_section(drawn):
    (drawn / "checks" / "card-2.md").write_text(card_check().replace("## 如实\n", "## 如实\n- 包装偏小\n"), encoding="utf-8")
    proc = run_with_set_check(drawn)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    page = (drawn / "整套并排页.html").read_text(encoding="utf-8")
    assert "未通过检查" in page and "包装偏小" in page


# ---- issue 289: one reading of a card's failure lines, shared by the set page and the group sender ------------------------

FAILURE = "白屑偏灰、数量只有 4–5 点（第四版再画 1 次没有更好）"
NOT_PASSING_LABEL = "未通过检查"


def set_page_for(drawn: Path, card_2_text: str) -> str:
    (drawn / "checks" / "card-2.md").write_text(card_2_text, encoding="utf-8")
    proc = run_with_set_check(drawn)
    assert proc.returncode == 0, proc.stdout + proc.stderr  # the page is still built when a card fails
    return (drawn / "整套并排页.html").read_text(encoding="utf-8")


@pytest.mark.parametrize("heading", ["## 如实（更新）", "## 不合格项（如实记，不改图）"])
def test_issue_289_a_failure_under_any_heading_that_contains_ru_shi_marks_the_card(drawn, heading):
    page = set_page_for(drawn, card_check() + f"\n{heading}\n\n- {FAILURE}\n")
    assert NOT_PASSING_LABEL in page and FAILURE in page


@pytest.mark.parametrize("noise", ["无", "- 无。", "没有", "- 没有。", "---", "-", ""])
def test_issue_289_an_empty_section_a_no_a_not_any_or_a_dash_is_not_a_failure(drawn, noise):
    page = set_page_for(drawn, card_check().replace("## 如实\n", f"## 如实\n{noise}\n"))
    assert NOT_PASSING_LABEL not in page and 'class="honest"' not in page


def test_issue_289_a_no_in_one_section_and_a_failure_in_a_second_still_marks_the_card_and_shows_only_the_failure(drawn):
    text = card_check().replace("## 如实\n", "## 如实\n- 无。\n") + f"\n## 如实（更新）\n\n- {FAILURE}\n"
    page = set_page_for(drawn, text)
    assert NOT_PASSING_LABEL in page and FAILURE in page
    assert page.count('class="honest"') == 1


def test_issue_289_lines_under_a_notes_heading_never_mark_a_card(drawn):
    page = set_page_for(drawn, card_check() + f"\n## 说明\n\n- {FAILURE}\n")
    assert NOT_PASSING_LABEL not in page and FAILURE not in page


TONE = "整套色调和封面一致"


def test_issue_188_set_exits_2_and_names_the_tone_section_when_set_md_lacks_it(drawn):
    text = set_check().replace(f"## {TONE}", "## 别的节")
    (drawn / "checks" / "set.md").write_text(text, encoding="utf-8")
    proc = run_set(drawn)
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert TONE in proc.stderr
    assert not (drawn / "整套并排页.html").exists()


def test_issue_188_set_builds_when_the_tone_section_is_answered(drawn):
    (drawn / "checks" / "set.md").write_text(set_check(), encoding="utf-8")
    assert f"## {TONE}" in (drawn / "checks" / "set.md").read_text(encoding="utf-8")
    proc = run_set(drawn)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert (drawn / "整套并排页.html").exists()


# ---- issue 253: card 1 is the picked cover when there is no card-1 and card 1 has no heading -----------------------------

import json  # noqa: E402
import re  # noqa: E402


def pick(entry_id: int, file: str = "images/cover-A.png", valid: bool = True, kind: str = "cover-pick", card: str = "1") -> dict:
    """One approvals.json entry written by hand, in the shape the approvals record uses."""
    return {"id": entry_id, "card": card, "kind": kind, "file": file, "date": "2026-12-04", "words": "选 A", "deps": {},
            "valid": valid, "voided": None if valid else {"dependency": f"file:{file}", "found_on": "2026-12-04"}}


@pytest.fixture
def covered(drawn):
    """The drawn folder as the cover step leaves it: cover-A picked, card 2 drawn, no card-1."""
    (drawn / "images" / "card-1.png").unlink()
    (drawn / "images" / "cover-A.png").write_bytes(PNG)
    (drawn / "checks" / "set.md").write_text(set_check(), encoding="utf-8")
    return drawn


def write_record(folder: Path, *entries: dict) -> None:
    (folder / "approvals.json").write_text(json.dumps({"entries": list(entries)}, ensure_ascii=False), encoding="utf-8")


def card_one_article(folder: Path) -> str:
    page = (folder / "整套并排页.html").read_text(encoding="utf-8")
    return next(a for a in page.split("<article") if 'data-card="1"' in a)


def test_issue_253_card_1_is_the_picked_cover_when_there_is_no_card_1_and_no_heading_row(covered):
    write_record(covered, pick(1))
    proc = run_set(covered)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    article = card_one_article(covered)
    assert 'src="images/cover-A.png"' in article  # the cover is card 1's image
    assert "cover-A.png" in re.sub(r"<img[^>]*>", "", article)  # and the page names the file in words, outside the picture tag


def test_issue_253_a_card_1_image_wins_over_the_picked_cover(covered):
    write_record(covered, pick(1))
    (covered / "images" / "card-1.png").write_bytes(PNG)
    proc = run_set(covered)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    article = card_one_article(covered)
    assert 'src="images/card-1.png"' in article and "cover-A" not in article


def test_issue_253_a_heading_row_for_card_1_keeps_the_refusal_naming_card_1(covered):
    write_record(covered, pick(1))
    rows = "| 张 | 块 | 文字 | 来源 |\n|---|---|---|---|\n| 1 | 标题 | 一勺就够 | 草稿 |\n| 1 | 正文 | 早上一勺 | 草稿 |\n"
    plan = plan_text().replace("## 上图逐字清单（全套）\n- 一勺就够\n", f"## 上图逐字清单（全套）\n{rows}")
    (covered / "set-plan.md").write_text(plan, encoding="utf-8")
    proc = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), "set", "--plan", str(covered / "set-plan.md")],
                          capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "card-1" in proc.stderr and "有字的封面" in proc.stderr  # the message says the lettered cover is missing
    assert not (covered / "整套并排页.html").exists()


def test_issue_253_no_cover_pick_entry_for_card_1_stops_naming_both_files_looked_for(covered):
    write_record(covered, pick(1, card="2"), pick(2, kind="plan-page"))
    proc = run_set(covered)
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "card-1" in proc.stderr and "cover-pick" in proc.stderr
    assert not (covered / "整套并排页.html").exists()


def test_issue_253_no_approvals_record_stops_naming_both_files_looked_for(covered):
    proc = run_set(covered)
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "card-1" in proc.stderr and "approvals.json" in proc.stderr
    assert not (covered / "整套并排页.html").exists()


def test_issue_253_a_pick_whose_file_is_not_on_disk_stops_naming_the_file(covered):
    write_record(covered, pick(1, file="images/cover-C.png"))
    proc = run_set(covered)
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "card-1" in proc.stderr and "cover-C.png" in proc.stderr


def test_issue_253_the_newest_pick_counts_even_when_it_was_voided_by_a_change_to_its_file(covered):
    (covered / "images" / "cover-B.png").write_bytes(PNG)
    write_record(covered, pick(1, file="images/cover-A.png"), pick(2, file="images/cover-B.png", valid=False))
    proc = run_set(covered)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert 'src="images/cover-B.png"' in card_one_article(covered)


# ---- issue 269: with no flag the cards come from final/ when it exists; card 1 stays the picked cover ------------------

SET_PAGE_DOC = ROOT / "skills" / "builtin" / "xhs-reference-visual" / "references" / "photo-scene-set-page.md"


def test_issue_269_card_1_is_the_picked_cover_when_final_has_no_card_1_and_card_1_has_no_heading(covered):
    (covered / "final").mkdir()
    (covered / "final" / "card-2.png").write_bytes(PNG)
    write_record(covered, pick(1))                       # the pick is images/cover-A.png
    proc = run_set(covered)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert 'src="images/cover-A.png"' in card_one_article(covered)
    page = (covered / "整套并排页.html").read_text(encoding="utf-8")
    assert 'src="final/card-2.png"' in next(a for a in page.split("<article") if 'data-card="2"' in a)
