"""What the Flow video skill's text must say (plan .scratch/flow-video-skill, issue 11).

Run by path, as the other skills' own tests are:
    python -m pytest -q -p no:cacheprovider skills/builtin/flow-video/skill.test.py
The draft pass command's behaviour is tested in tests/test_flow_video_skill.py.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

SKILL = Path(__file__).resolve().parent / "SKILL.md"
VALIDATOR = Path(__file__).resolve().parents[3] / "scripts" / "validate_skills.py"


def description() -> str:
    spec = importlib.util.spec_from_file_location("validate_skills", VALIDATOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.read_description(SKILL)


def test_the_description_makes_a_brand_or_product_video_request_reach_the_skill():
    for words in ("品牌", "产品视频", "Flow"):
        assert words in description()


def test_the_skill_runs_the_owners_order_with_the_credit_question_last():
    text = SKILL.read_text(encoding="utf-8")
    order = ["选题", "脚本", "分镜表", "审批页", "分镜图", "storyboard_check.py", "flow_draft_pass.py question",
             "question tool", "flow_draft_pass.py run"]
    spots = [text.find(word) for word in order]
    assert -1 not in spots, dict(zip(order, spots))
    assert spots == sorted(spots), dict(zip(order, spots))


def test_the_skill_says_no_other_video_route_is_used_and_reads_sizes_from_the_brands_profile():
    text = SKILL.read_text(encoding="utf-8")
    assert "不会改用" in text and "Seedance" in text and "LibTV" in text
    assert "platforms.md" in text and "preferences.md" in text  # sizes and caption styles come from the brand's settings


def test_the_skill_checks_every_draft_frame_by_frame_before_the_owner_sees_it_and_reports_a_failed_one_without_redoing_it():
    text = SKILL.read_text(encoding="utf-8")
    order = ["flow_draft_pass.py run", "flow_frame_check.py", "--failed", "放大遍有它自己的 yes"]
    spots = [text.find(word) for word in order]
    assert -1 not in spots, dict(zip(order, spots))
    assert spots == sorted(spots), dict(zip(order, spots))
    assert "每秒 8 帧" in text and "真实产品照片" in text and "批准的分镜图" in text  # frames at 8 a second, beside the photo and the still
    assert "不自动重做" in text and "重做的 yes" in text  # a re-render spends credits the owner has not approved


def test_the_skill_compares_the_packs_look_only_and_never_reads_or_raises_its_printed_wording():
    text = SKILL.read_text(encoding="utf-8")
    assert "只比较包装的外观" in text
    assert "不读、不引述、不提示包装上印的文字，也不因此缩小或遮挡包装" in text


def test_the_skills_finishing_step_runs_the_composer_command_with_flags_the_composer_accepts():
    import re
    import shlex
    import subprocess
    import sys

    text = SKILL.read_text(encoding="utf-8")
    command = re.search(r"```bash\n\s*(python skills/builtin/auto-short-video/scripts/assemble\.py flow-finish.*?)```", text, re.S)
    assert command, "the finishing step must show the flow-finish command"
    words = shlex.split(command.group(1).replace("\\\n", " "))
    assert text.find("flow_draft_pass.py run") < command.start()  # finishing comes after the draft pass
    composer = Path(__file__).resolve().parents[1] / "auto-short-video" / "scripts" / "assemble.py"
    help_text = subprocess.run([sys.executable, str(composer), "flow-finish", "--help"], capture_output=True, text=True).stdout
    for flag in (w for w in words if w.startswith("--")):
        assert flag in help_text, f"{flag} is in the skill's command but not in the composer"
    assert "--focus" in text and "3:4" in text and "4:5" in text and "9:16" in text
    # Easel reads the brand's own profile and passes the values; the skill invents no profile lines
    assert "--aspect" in words and "--sub-size" in words and "--profile" not in words
    assert "尺寸：" not in text and "字幕字号：" not in text
    step = text[command.start():]
    assert "platforms.md" in step and "preferences.md" in step
    assert "画像没写" in step and "片段自己的尺寸" in step and "小红书" in step and "Instagram" in step and "报告" in step
