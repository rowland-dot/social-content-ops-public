"""Issue 305: a card's plan row goes to Codex word for word.

Seam: the command line of draw_card.py. `--dry-run` prints the request it would send; the last test runs the whole way to a
stand-in `codex` program (a POSIX script, so it is skipped on Windows). Expected words are literals.
"""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest


def _load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_picked, _posts = _load("test_photo_scene_picked_direction"), _load("test_codex_image_post_references")
world, listening, post = _posts.world, _posts.listening, _posts.post  # fixtures, used by name
ROOT = Path(__file__).resolve().parents[1]
DRAW = ROOT / "skills" / "builtin" / "xhs-reference-visual" / "scripts" / "draw_card.py"

CARD_2 = ["2", "冷水能化开吗？为什么::呢", "玻璃杯", "倒水，粉末在落　停一下", "玻璃杯、\"旧\"勺子", "平视", "冷水也能化 <开>", "很小", "无", "套A（冷水化开）"]
CARD_1 = ["1", "一份是多少？", "打开的量勺", "厨房台面，舀一勺", "量勺、玻璃杯", "俯拍", "一勺就够", "主角", "手从右侧入画", "套A（冷水化开）"]
CARDS = "".join("| " + " | ".join(c) + " |\n" for c in (CARD_1, CARD_2))
COVERS = (
    "| A | 套A（冷水化开） | 俯拍角 | 近景框 | 量勺里的粉 | 撞上第 2 张就改 | 记住一勺粉 | 比 B 低比 C 远 |\n"
    "| B | 套A（冷水化开） | 平视角 | 中景框 | 整个台面 |  | 记住一杯水 | 乙不同 |\n"
    "| C | 套A（冷水化开） | 斜侧角 | 特写框 | 手里的杯子 |  | 记住一只杯 | 丙不同 |\n"
    "| D | 套A（冷水化开） | 仰拍角 | 远景框 | 窗边的光 |  | 记住一扇窗 | 丁不同 |\n")
JUDGEMENT = "- 看得出是早上的光\n- 达到 75 分就通过\n"


@pytest.fixture
def scene(tmp_path, monkeypatch):
    monkeypatch.setenv("EASEL_ROOT", str(tmp_path))
    folder = tmp_path / "outputs" / "测试帖子"
    (folder / "assets").mkdir(parents=True)
    (folder / "pack.png").write_bytes(_posts.PNG_BYTES)
    (folder / "assets" / "ref-team.png").write_bytes(_posts.PNG_BYTES)
    write(folder)
    return folder


def write(folder, **kw):
    text = _picked.picked_plan(**{"cards": CARDS, "covers": COVERS, "judgement": JUDGEMENT, **kw})
    (folder / "set-plan.md").write_text(text, encoding="utf-8")


def draw(folder, *args, output="images/tries/x.png"):
    return subprocess.run([sys.executable, str(DRAW), "--plan", str(folder / "set-plan.md"), "--output", str(folder / output), "--dry-run", *args],
                          capture_output=True, text=True, encoding="utf-8", timeout=60)


def request(proc):
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return proc.stdout.split("\n--- command\n")[0]


def command(proc):
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return proc.stdout.split("\n--- command\n")[1]


def refused(proc, *needles):
    assert proc.returncode == 2, (proc.returncode, proc.stdout, proc.stderr)
    for n in needles:
        assert n in proc.stderr + proc.stdout, (n, proc.stderr, proc.stdout)


def test_every_cell_of_the_card_reaches_the_request_unchanged(scene):
    sent = request(draw(scene, "--card", "2"))
    assert [c for c in CARD_2 if c not in sent] == []
    assert "打开的量勺" not in sent  # another card's row


def test_a_cover_carries_card_one_and_its_own_four_cells_and_no_word_about_the_other_covers(scene):
    sent = request(draw(scene, "--cover", "B"))
    assert [c for c in CARD_1 + ["平视角", "中景框", "整个台面", "记住一杯水"] if c not in sent] == []
    assert [c for c in ("乙不同", "俯拍角", "记住一扇窗", "比 B 低比 C 远") if c in sent] == []
    first = request(draw(scene, "--cover", "A"))
    assert "撞上第 2 张就改" not in first and "比 B 低比 C 远" not in first


@pytest.mark.parametrize("which", [("--card", "1"), ("--card", "2"), ("--cover", "A"), ("--cover", "D")])
def test_no_line_of_the_judgement_is_in_any_request(scene, which):
    out = draw(scene, *which).stdout
    assert "早上的光" not in out and "75" not in out


def test_the_words_of_a_person_go_in_unchanged(scene):
    words = "杯子太满了，\"倒掉\"一半::还有手"
    sent = request(draw(scene, "--card", "2", "--say", words))
    assert words in sent and CARD_2[3] in sent


def test_every_card_and_cover_request_ends_its_plan_part_with_the_package_standard_copied_by_the_command(scene):
    """Issue 314: the package's section-六 paragraph follows the plan's row, before the words of a person."""
    sys.path.insert(0, str(DRAW.parent))
    import house_standard
    standard = house_standard.block()
    for which in (("--card", "2"), ("--cover", "B")):
        assert standard in request(draw(scene, *which)), which
    sent = request(draw(scene, "--card", "2", "--say", "再近一点"))
    assert sent.index(CARD_2[3]) < sent.index(standard) < sent.index("再近一点")


def test_changing_a_liked_picture_sends_only_the_words(scene):
    proc = draw(scene, "--card", "2", "--product", str(scene / "pack.png"), "--base", str(scene / "pack.png"), "--say", "把勺子拿走")
    assert request(proc).strip() == "把勺子拿走"
    assert "--base-image" in command(proc)
    refused(draw(scene, "--card", "2", "--base", str(scene / "pack.png")), "--say")


def test_with_no_product_photo_the_request_says_no_product(scene):
    assert "不出现任何商品" in request(draw(scene, "--card", "2"))
    assert "不出现任何商品" not in request(draw(scene, "--card", "2", "--product", str(scene / "pack.png")))


def test_a_plan_with_no_picked_direction_is_refused(scene):
    write(scene, pick=None, judgement=None)
    refused(draw(scene, "--card", "2"), "选定的方向")


@pytest.mark.parametrize("which", [("--card", "9"), ("--cover", "E")])
def test_an_unknown_card_or_cover_is_refused(scene, which):
    refused(draw(scene, *which), which[1])


def test_a_missing_picture_is_refused(scene):
    refused(draw(scene, "--card", "2", "--product", str(scene / "nothing.png")), "nothing.png")


def test_an_existing_output_is_refused(scene):
    (scene / "images" / "tries").mkdir(parents=True)
    (scene / "images" / "tries" / "x.png").write_bytes(b"x")
    refused(draw(scene, "--card", "2"), "x.png")
    short = subprocess.run([sys.executable, str(DRAW), "--plan", str(scene / "set-plan.md"), "--output", "outputs/测试帖子/images/tries/x.png", "--dry-run",
                            "--card", "2"], capture_output=True, text=True, encoding="utf-8", timeout=60)
    refused(short, "x.png")


def test_a_card_with_no_product_can_still_keep_the_place_and_the_person_of_an_earlier_picture(scene):
    earlier = str(scene / "pack.png")
    sent = command(draw(scene, "--card", "2", "--start", earlier, "--person", earlier)).splitlines()
    assert "--start-image" not in sent and "--style-image" not in sent  # the picture command refuses the first without a product
    assert any(line.startswith(earlier + "::") for line in sent) and "--identity-image" in sent
    assert "--start-image" in command(draw(scene, "--card", "2", "--start", earlier, "--product", earlier))


def test_changing_a_liked_picture_with_no_product_edits_that_picture_alone(scene):
    sent = command(draw(scene, "--card", "2", "--base", str(scene / "pack.png"), "--say", "把勺子拿走")).splitlines()
    assert "img2img" in sent and "--image" in sent and "--base-image" not in sent
    refused(draw(scene, "--card", "2", "--base", str(scene / "pack.png"), "--say", "x", "--start", str(scene / "pack.png")), "--base")


def test_hand_photos_and_state_photos_go_with_the_request(scene):
    pack = str(scene / "pack.png")
    sent = command(draw(scene, "--card", "2", "--product", pack, "--hand", pack, "--state", pack))
    assert "--hand-image" in sent and "--state-image" in sent
    refused(draw(scene, "--card", "2", "--product", pack, "--hand", str(scene / "gone.png")), "gone.png")


def test_a_first_row_that_talks_about_the_other_covers_is_refused(scene):
    write(scene, cards=CARDS.replace("手从右侧入画", "方向 A、B：无；方向 C：一只手"))
    refused(draw(scene, "--cover", "A"), "方向 A", "四个封面")


def test_a_row_that_measures_a_hand_is_refused_but_the_words_of_a_person_are_not(scene):
    write(scene, cards=CARDS.replace("手从右侧入画", "手长 12 厘米，手指细长"))
    refused(draw(scene, "--card", "1"), "手指细长")
    assert "手指细长" in request(draw(scene, "--card", "2", "--say", "手指细长一点"))


def test_a_pick_written_as_a_sentence_is_refused_and_not_taken_for_no_pick(scene):
    text = (scene / "set-plan.md").read_text(encoding="utf-8")
    (scene / "set-plan.md").write_text(text.replace(_picked.PICK_HEAD + _picked.PICK_ROW, "负责人选了套A。\n"), encoding="utf-8")
    refused(draw(scene, "--card", "2"), "选定的方向", "给 Codex 看的图")


def test_the_pictures_the_pick_names_go_with_the_request_and_none_when_it_says_none(scene):
    assert "--post-image" not in command(draw(scene, "--card", "2"))
    write(scene, pick=_picked.PICK_ROW.replace("| 无 |", "| assets/ref-team.png |"))
    sent = command(draw(scene, "--card", "2"))
    assert "--post-image" in sent and "ref-team.png::步骤卡的排法 & 小框" in sent
    write(scene, pick=_picked.PICK_ROW.replace("| 无 |", "| assets/gone.png |"))
    refused(draw(scene, "--card", "2"), "gone.png")


@pytest.mark.skipif(sys.platform == "win32", reason="fake codex is a POSIX script")
def test_the_drawing_command_receives_the_request_and_the_product_photo(post):
    folder = post.post
    write(folder)
    out = folder / "images/tries/card-2-try1.png"
    proc = _posts.run(post, DRAW, "--plan", str(folder / "set-plan.md"), "--card", "2", "--product", str(folder / "assets/pack.png"), "--output", str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    (call,) = post.calls()
    assert [c for c in CARD_2 if c not in call["prompt"]] == []
    assert [Path(p).name for p in _posts._image_arguments(call["argv"])] == ["pack.png"]
    assert "早上的光" not in call["prompt"]
    saved = (folder / "images/tries/card-2-try1.request.txt").read_text(encoding="utf-8")
    assert CARD_2[3] in saved and "image: assets/pack.png" in saved
