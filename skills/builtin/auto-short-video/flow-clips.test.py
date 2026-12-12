"""SKILL.md must point an agent holding saved Flow clips at the composer's flow-finish command (plan .scratch/flow-video-skill, issue 13).

The command's behaviour is tested in tests/test_flow_finish.py. Run by path:
    python -m pytest -q -p no:cacheprovider skills/builtin/auto-short-video/flow-clips.test.py
"""
from pathlib import Path

SKILL_MD = Path(__file__).resolve().parent / "SKILL.md"


def test_the_skill_sends_saved_flow_clips_to_flow_finish_and_says_where_sizes_come_from():
    text = SKILL_MD.read_text(encoding="utf-8")
    assert "assemble.py flow-finish" in text and "shot-<镜号>.mp4" in text
    assert "--aspect" in text and "--sub-size" in text and "3:4、4:5" in text and "9:16" in text  # Easel reads the profile and passes the values
    assert "平台设置" not in text  # no invented profile section
