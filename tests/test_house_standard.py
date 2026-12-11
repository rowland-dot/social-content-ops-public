"""Issue 314: the package's fixed de-AI line reaches every new-way and realistic request, copied by a program.

Seams: house_standard.block() on a stand-in project folder, the realistic route's request (codex_image.realistic_prompt),
and the pages that tell Easel and the checker. draw_card.py's request is covered in test_photo_scene_draw_card.py.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "xhs-reference-visual" / "scripts"
REFS = SCRIPTS.parent / "references"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "skills" / "shared" / "scripts"))
import house_standard  # noqa: E402
import codex_image  # noqa: E402

TEAM = "work/team-packages/xhs-reference-visual"
DEFAULT = "skills/builtin/xhs-reference-visual/references/defaults"
LINE = "去AI感执行：柔和漫反射、克制色彩、真实材质、无重复伪纹理；保留品牌色。"


def template(root: Path, pack: str, line: str | None = LINE) -> None:
    path = root / pack / "playbook" / "EXECUTION-BRIEF.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = ["# 单张执行说明模板", "", "- 本张场景、台面材质、机位、动作：", f"- {line}" if line else "- 不迁移的参考内容：",
            "- 实际验收：文案、包装、手部接触、纹理、裁切、背景差异、输出像素。"]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def test_the_line_is_the_templates_de_ai_line_word_for_word(tmp_path):
    template(tmp_path, TEAM)
    assert house_standard.block(tmp_path) == LINE


def test_the_team_package_wins_and_the_default_package_is_used_without_it(tmp_path):
    template(tmp_path, DEFAULT, "去AI感执行：默认包的那行")
    assert house_standard.block(tmp_path) == "去AI感执行：默认包的那行"
    template(tmp_path, TEAM, "去AI感执行：团队包的那行")
    assert house_standard.block(tmp_path) == "去AI感执行：团队包的那行"


def test_no_template_or_no_de_ai_line_stops_and_names_the_file(tmp_path):
    with pytest.raises(house_standard.StandardMissing, match="不出图"):
        house_standard.block(tmp_path)
    template(tmp_path, TEAM, None)
    with pytest.raises(house_standard.StandardMissing, match="EXECUTION-BRIEF.md"):
        house_standard.block(tmp_path)


def test_this_projects_package_gives_the_line():
    assert house_standard.block() == LINE


def test_the_realistic_route_adds_the_line_after_its_fixed_line(tmp_path):
    product = tmp_path / "pack.png"
    product.write_bytes(b"x")
    sent = codex_image.realistic_prompt("a Chinese woman's hand holding a glass", str(tmp_path / "out.png"), [str(product)], False, False)
    assert sent == f"a Chinese woman's hand holding a glass {codex_image.REALISTIC_TAIL} {LINE}"
    bare = codex_image.realistic_prompt("an empty desk", str(tmp_path / "out.png"), [], False, False)
    assert bare.endswith(f"{codex_image.REALISTIC_NO_PRODUCT} {codex_image.REALISTIC_TAIL} {LINE}")


def test_the_realistic_route_leaves_an_approved_card_edit_as_written(tmp_path):
    assert codex_image.realistic_prompt("move the cup left", str(tmp_path / "o.png"), [], False, True) == "move the cup left"


def test_the_realistic_route_stops_before_drawing_when_the_line_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(house_standard, "PACKAGES", ("nowhere",))
    with pytest.raises(codex_image.CodexImageError, match="nowhere/playbook/EXECUTION-BRIEF.md"):
        codex_image.realistic_prompt("an empty desk", str(tmp_path / "out.png"), [], False, False)


def test_the_600_character_limit_counts_only_easels_own_request(tmp_path):
    assert codex_image.realistic_prompt("x" * 600, str(tmp_path / "o.png"), [], False, False).startswith("x" * 600)


def test_the_pages_restore_the_template_line_and_its_acceptance_field():
    picked = (REFS / "photo-scene-picked-direction.md").read_text(encoding="utf-8")
    row_line = next(l for l in picked.splitlines() if "逐张计划的一行" in l)
    for must in ("去AI感", "参考图不送", "issue 314"):
        assert must in row_line, (must, row_line)
    check = next(l for l in picked.splitlines() if l.startswith("- 先对着 `## 判断标准`"))
    assert "「实际验收」" in check and "`## 团队标准`" in check, check
    cover = (REFS / "photo-scene-cover-versions.md").read_text(encoding="utf-8")
    assert "去AI感" in next(l for l in cover.splitlines() if l.startswith("- 命令：") and "--route realistic" in l)
    study = (REFS / "photo-scene-topic-study.md").read_text(encoding="utf-8")
    line = next(l for l in study.splitlines() if "去 AI 感那句" in l)
    assert "选方向的帖子不带" not in line and "命令自己" in line, line
    drawing = (REFS / "photo-scene-drawing.md").read_text(encoding="utf-8")
    part2 = next(l for l in drawing.splitlines() if l.startswith("2. `## Part 2"))
    assert "EXECUTION-BRIEF" in part2 and "柔和漫反射、克制色彩、真实材质" in part2, part2
