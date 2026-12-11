"""Issue 143: one body size per set, through the record check that text_on_image.py runs. Issue 204: no text in the skill
folder forbids estimating a product's real size."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "builtin" / "xhs-reference-visual"
TEXT_ON_IMAGE = ROOT / "skills" / "builtin" / "xhs-note-creator" / "scripts" / "text_on_image.py"


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def run_check(styling: dict, *records: dict) -> subprocess.CompletedProcess:
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        style_path = folder / "style.json"
        style_path.write_text(json.dumps(styling), encoding="utf-8")
        paths = []
        for i, record in enumerate(records):
            p = folder / f"record{i}.json"
            p.write_text(json.dumps(record), encoding="utf-8")
            paths.append(str(p))
        return subprocess.run([sys.executable, str(TEXT_ON_IMAGE), "--check-records", str(style_path), *paths],
                              capture_output=True, text=True, timeout=120)


TITLE_STYLE = {"font_file": "F.ttc", "fill": "#FFFFFF", "outline_width": 5, "outline_color": "#B08050", "shadow": None,
               "sizes": {"main title": 80, "subtitle": 40}}
BODY = {"font_file": "F.ttc", "fill": "#143C78", "outline_width": 0, "shadow": None}


def record_with(*sizes: int) -> dict:
    return {**{k: TITLE_STYLE[k] for k in ("font_file", "fill", "outline_width", "outline_color", "shadow")},
            "body": BODY,
            # issue 205: a body block is left-set, on one left edge, and its record carries the measured darkness
            "blocks": [{"text": f"line {i}", "level": "body", "size": s, "kind": "body", "at": [0.1, 0.6],
                        "align": "left", "left_x": 0.1, "contrast": 9.0}
                       for i, s in enumerate(sizes)]}


def test_the_record_check_passes_when_every_body_block_in_every_card_has_the_one_body_size():
    style = {**TITLE_STYLE, "body": {"font_file": "F.ttc", "fill": "#143C78", "size": 34}}
    proc = run_check(style, record_with(34, 34), record_with(34))
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_the_record_check_fails_on_a_second_body_size_and_names_both_sizes():
    style = {**TITLE_STYLE, "body": {"font_file": "F.ttc", "fill": "#143C78", "size": 34}}
    proc = run_check(style, record_with(34), record_with(34, 28))
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "28" in proc.stdout and "34" in proc.stdout and "body" in proc.stdout


OLD_SIZE_STOP_WORDS_204 = ["不凭图", "重量估", "不估", "真实尺寸时停下来问"]


def test_issue_204_no_text_in_the_skill_folder_forbids_estimating_the_real_size_or_stops_to_ask_for_it():
    for path in sorted(SKILL.rglob("*")):
        if path.suffix not in (".md", ".py", ".json", ".txt"):
            continue
        body = text(path)
        for old in OLD_SIZE_STOP_WORDS_204:
            assert old not in body, (path.relative_to(SKILL).as_posix(), old)


def test_issue_289_the_set_list_holds_every_point_of_the_whole_set_check_and_the_failure_rules_are_written_once():
    refs = SKILL / "references"
    set_page, check_order = text(refs / "photo-scene-set-page.md"), text(refs / "photo-scene-check-order.md")
    for point in ("标题的位置和字体", "正文的位置和字号", "图标全有或全无", "每只手数过手指", "包装只在封面当主角",
                  "每张卡的照片各不相同并画出卡上的字说到的东西"):
        assert f"`## {point}`" in set_page, point
    body = next(l for l in set_page.splitlines() if l.startswith("- `## 正文的位置和字号`"))
    assert "和标题分得开" in body  # the one point only the guide had: the body text clearly apart from the heading
    assert "只放现在不合格的" in check_order and "`## 说明`" in check_order and "包装上的字" in check_order
    assert "整套不发给团队" in set_page
    assert "照实写进它的 `## 如实`。" not in set_page  # that sentence stopped there and read as leave to send the set


def pages() -> dict:
    return {p.name: text(p) for p in sorted((SKILL / "references").glob("photo-scene-*.md"))}


def test_issue_293_and_301_on_both_routes_the_set_keeps_one_corner_and_every_object_and_no_page_asks_a_card_for_another_place():
    allp = pages()
    for name, body in allp.items():
        assert "每张换角落、台面、机位和主体，不换地方" not in body, name
        assert "换角落" not in body, name  # issue 301: no page tells a realistic card to change its corner or benchtop
        assert "每张在这个地方里换角落、台面" not in body, name
    setting = allp["photo-scene-setting.md"]
    for must in ("两条路线", "整套一个角落", "台面、背景和每样东西", "写实路线选定封面之后", "字点名它", "没把握", "带刻度的水壶"):
        assert must in setting, must
    exempt = next(l for l in setting.splitlines() if "不受 issue 293 管" in l)
    for must in ("旅行", "替换模式", "已批准的卡"):
        assert must in exempt, must
    assert "每张写明角落和主体" not in setting  # the corner is the same for all; each card names its camera and subject
    assert "写实路线再写明角落" not in setting
    assert "封面 C、D" in setting  # realistic covers C and D still differ from each other; the one corner applies after the pick


def test_issue_301_no_page_keeps_the_one_corner_and_same_objects_rule_to_the_staged_route_only():
    allp = pages()
    for name, body in allp.items():
        for staged_only in ("摆拍路线背景里的东西", "摆拍背景里的东西", "摆拍路线不换背景", "摆拍路线选定封面之后",
                            "摆拍路线连台面", "摆拍路线整套一个角落"):
            assert staged_only not in body, (name, staged_only)
    assert "封面的角落、台面和光" in allp["photo-scene-cover-versions.md"]
    topic = next(l for l in allp["photo-scene-topic-study.md"].splitlines() if "每张换一种台面" in l)
    # the override of the team package stays, says one place for the whole set, and points to the setting page for the rule itself
    assert "改为整套一个地方" in topic and "(photo-scene-setting.md)" in topic
    assert "背景和东西也整套一样" not in topic


def test_issue_301_the_drawing_page_borrows_light_composition_and_lettering_style_but_not_the_pack_people_hands_or_words_and_does_not_say_the_one_corner_rule_again():
    drawing = pages()["photo-scene-drawing.md"]
    for must in ("只借光线、构图、字体风格，不借它的包装、人、手、字", "逐样点名起点图里的东西", "靠起点图带过来，不只靠文字"):
        assert must in drawing, must
    for copy in ("另外借台面、背景", "都是选定封面里的那些", "以第一张拍到它并过关的卡为准"):
        assert copy not in drawing, copy


def test_issue_293_a_different_object_fails_the_card_at_level_two_under_rushi_and_a_hard_background_object_is_framed_out():
    check = pages()["photo-scene-check-order.md"]
    line = next(l for l in check.splitlines() if "issue 293" in l)
    for must in ("第一张拍到它并过关的卡", "二级", "`## 如实`", "不反复重画", "不带它", "大小、裁切、虚化、透视不算不同",
                 "摆拍和写实两条路线的卡"):
        assert must in line, must


def test_issue_293_the_set_check_compares_the_objects_picture_by_picture_and_the_same_background_is_not_a_repeat():
    refs = pages()
    line = next(l for l in refs["photo-scene-set-page.md"].splitlines() if l.startswith("- `## 每张卡的照片各不相同"))
    for must in ("背景相同不算重复", "两张以上", "台面和墙", "并排", "同一大小", "同一个厨房", "`## 如实`", "issue 293",
                 "两条路线整套都是一个角落", "摆拍和写实两条路线"):
        assert must in line, must
    assert "各有自己的机位、取景和主体" in line  # the 2026-11-02 ruling stands: no two cards look alike
    assert "一直不过的卡换角度或换场景再画" in refs["photo-scene-set-page.md"]
    assert "内容会话需要改角度或场景。" in refs["photo-scene-approvals.md"]  # issue 270: the content session changes it


def test_issue_296_the_drawing_page_says_only_the_engine_that_drew_a_picture_changes_it_and_keeps_viewing_judging_and_typed_lettering():
    drawing = pages()["photo-scene-drawing.md"]
    line = next(l for l in drawing.splitlines() if "issue 296" in l)
    for must in ("只有画它的那个引擎能改", "让它重画", "一套图不混用两个引擎", "抠", "贴", "补", "模糊", "改色", "Easel 和各个会话都一样",
                 "看图", "评判", "打字的字", "照旧"):
        assert must in line, must
    # near the top: read before the first command block, so before any picture is made
    assert drawing.index("issue 296") < drawing.index("## 命令")


def test_issue_293_the_team_package_override_also_overrules_a_different_surface_per_card():
    assert "每张换一种台面" in pages()["photo-scene-topic-study.md"]


def test_issue_301_a_later_card_starts_from_the_earlier_picture_that_carries_its_object_on_both_routes():
    allp = pages()
    drawing, approvals, cover_versions = (allp[n] for n in (
        "photo-scene-drawing.md", "photo-scene-approvals.md", "photo-scene-cover-versions.md"))
    row = next(l for l in drawing.splitlines() if "`--start-image`" in l and l.startswith("|"))
    # finding 20 of the 2026-12-12 health review: the row points to approvals for which picture to pass, not a third copy of the rule
    for must in ("封面", "起点图", "不要求批准", "不是这张卡自己的旧版本"):
        assert must in row, must
    assert "不再当风格参考传" in drawing  # the cover that is the starting picture is not also passed as a style reference
    assert "不写“其余不变”" in drawing
    section = approvals.split("## 起点图", 1)[1].split("\n## ", 1)[0]
    for must in ("--start-image", "写实路线", "不要求批准", "没设字", "不保留构图", "机位和主体一样才算重复"):
        assert must in section, must
    assert "`--start-image` 的起点图" in next(l for l in approvals.splitlines() if "一定先跑 `check` 的时候" in l)
    realistic = next(l for l in cover_versions.splitlines() if "`--start-image " in l)
    for must in ("选定的写实封面", "这条路线在这篇帖子里画出的原图", "`--identity-image`", "固定的那句"):
        assert must in realistic, must


def test_issue_301_no_page_fails_a_card_for_its_starting_pictures_place_and_objects_but_a_repeated_camera_and_subject_still_fails():
    allp = pages()
    assert "不能看着像它的起点那张图" not in allp["photo-scene-approvals.md"]
    redraw = next(l for l in allp["photo-scene-approvals.md"].splitlines() if l.startswith("- **照常检查：**"))
    assert "地方和东西像它的起点那张图不算失败" in redraw and "机位和主体也一样才算" in redraw
    assert "看着像它不合格" not in allp["photo-scene-check-order.md"]
    leak = next(l for l in allp["photo-scene-check-order.md"].splitlines() if l.startswith("泄漏（issue 103）"))
    for must in ("`--start-image` 的起点图", "包装重出用的别张底图除外", "地方、东西一样不算泄漏", "整套检查"):
        assert must in leak, must
    line = next(l for l in allp["photo-scene-set-page.md"].splitlines() if l.startswith("- `## 每张卡的照片各不相同"))
    for must in ("起点图", "地方和东西和起点图一样不算重复", "机位和主体也一样才是"):
        assert must in line, must


# Issue 301, part 4: the one-corner rule is kept in three places only: the setting page's place section, the per-card
# check (check-order, second level) and the whole-set check (set-page). Each test below pins one cut and where it lives now.
def test_issue_301_the_approvals_page_does_not_say_the_one_corner_rule_again_and_the_ruling_that_a_redraw_never_changes_the_background_lives_in_the_card_check():
    allp = pages()
    approvals, check = allp["photo-scene-approvals.md"], allp["photo-scene-check-order.md"]
    for copy in ("背景里的东西画得不一样", "不换背景和东西"):
        assert copy not in approvals, copy
    # the second helper's findings: the redraw base still has to have the cover's background, and both exceptions to
    # "no limit on redraws" are still named, one on each page
    assert "选定封面之后，那张图的背景要和封面一样" in approvals
    assert "没有次数上限。只有包装不对、背景里出来不一样的东西例外" in approvals
    assert "只有包装不对、背景里出来不一样的东西例外" in check
    line = next(l for l in check.splitlines() if "issue 293" in l)  # the per-card check, second level
    for must in ("任何原因重出，都只换角度或场景，不换背景和东西", "不反复重画", "不带它"):
        assert must in line, must


def test_issue_301_the_set_page_says_the_one_corner_rule_only_in_the_whole_set_check_not_in_the_draw_the_rest_section():
    page = pages()["photo-scene-set-page.md"]
    draw_rest = page.split("## 画其余的卡", 1)[1].split("\n## ", 1)[0]
    assert "一直不过的卡换角度或换场景再画" in draw_rest  # the redraw instruction stays; the background ruling is in the card check
    for copy in ("不换背景和东西", "两条路线都不换"):
        assert copy not in page, copy
    line = next(l for l in page.splitlines() if l.startswith("- `## 每张卡的照片各不相同"))
    assert "两条路线整套都是一个角落" in line  # the whole-set check keeps the rule


def test_issue_301_the_special_packs_page_keeps_its_own_fix_after_the_cover_pick_but_not_the_one_corner_rule():
    packs = pages()["photo-scene-special-packs.md"]
    for copy in ("光和东西都不换", "（两条路线）"):
        assert copy not in packs, copy
    # what only this page says: after the pick the fix is the camera, so the right side of the same background is behind the pack
    assert "选定封面之后只换机位，让同一个背景里合适的一面在包装后面" in packs
