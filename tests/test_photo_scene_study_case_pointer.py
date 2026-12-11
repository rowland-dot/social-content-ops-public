from pathlib import Path

STUDY = Path(__file__).resolve().parents[1] / "skills/builtin/xhs-reference-visual/references/photo-scene-topic-study.md"


def test_the_missing_case_folder_line_names_the_start_up_step_it_falls_back_to():
    line = next(l for l in STUDY.read_text(encoding="utf-8").splitlines() if "`case/`" in l and "包里没有" in l)
    assert "照“开工”第 4 步" in line
