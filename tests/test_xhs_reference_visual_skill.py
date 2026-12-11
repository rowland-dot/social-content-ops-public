"""The photo-scene skill in Easel: the skill library and the note skill hand over to it, its pages find a brand's files through
the profile setting, they name no brand, and the code tests of the commands it uses pass. The pages' sizes, links and fixed
headings are checked in tests/test_photo_scene_pages.py.
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

import web.app as web
from easel.persona import profile_dir

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "builtin" / "xhs-reference-visual"
VENDOR = SKILL_DIR / "references" / "vendor"
NOTE_SKILL = ROOT / "skills" / "builtin" / "xhs-note-creator"
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
MADEUP = "madeup-test"      # a made-up brand: the skill's tests name no real brand
MADEUP_FILE = "Madeup"      # the name its style file and post-image folder carry
# Issue 125: wordings that fit one account left the skills for that account's creation guide.
ISSUE_125_MOVED_GONE = [
    "拿着包装、打开、一勺粉、倒进杯里", "一份是多少？", "例如打开的量勺、玻璃杯、勺子", "粉末在落、液面在升",
    "粉没有落、液面没有动", "例如粉末化开了、勺子里的量", "in gym clothing or sportswears",
    "穿运动服的模特的默认值", "是客户资料库里天猫商品图中的模特", "例如标题旁的小桂花",
    "显示粉末、打开的包装或冲好的饮品的状态", "天猫商品图里剪出来的一小块", "实测 14 px 被嫌挤",
    "超过 3 件", "不来自商品的道具一律拒绝"]


def _mapped_brand_names() -> list[str]:
    """The brand names this machine maps in EASEL_PROFILE_DIRS (git-ignored), so no brand name is written in a test."""
    from easel.persona import external_profile_dirs
    return list(external_profile_dirs())


def _client_kb_brand_names() -> list[str]:
    """Brand folder names in the client knowledge base on this machine (none is written in a test); empty when it is absent."""
    for base in (Path.home() / "OneDrive" / "Client KB", Path.home() / "Claude Cowork" / "Client KB"):
        if (base / "brands").is_dir():
            return [p.name for p in (base / "brands").iterdir() if p.is_dir()]
    return []


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _validator():
    spec = importlib.util.spec_from_file_location("validate_skills", ROOT / "scripts" / "validate_skills.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _pages() -> list[Path]:
    """SKILL.md and every page of the skill, the default package included."""
    return [SKILL_DIR / "SKILL.md", *sorted((SKILL_DIR / "references").rglob("*.md"))]


def _is_brand_part(path: str) -> bool:
    """A brand style file (anything in the team's file/ folder except the design memory) or anything under case/."""
    if "<资料包目录>/case/" in path:
        return True
    folder, _, name = path.rpartition("/")
    return folder.endswith("<资料包目录>/file") and name != "DESIGN-MEMORY.md"


def test_the_brand_part_check_catches_a_style_file_a_post_image_and_the_case_index():
    base = "skills/builtin/xhs-reference-visual/<资料包目录>"
    assert _is_brand_part(f"{base}/file/Madeup.md")
    assert _is_brand_part(f"{base}/case/references/Madeup/01-madeup.png")
    assert _is_brand_part(f"{base}/case/CASES.md")
    assert not _is_brand_part(f"{base}/file/DESIGN-MEMORY.md")
    assert not _is_brand_part(f"{base}/standards/ecommerce-natural-v1/CASES.md")


def test_the_vendored_team_skill_is_not_a_second_skill_in_the_library():
    assert sum(1 for s in web.get_skills() if "reference-visual" in s["name"].lower()) == 1


def test_vendored_documents_add_no_output_layout_error():
    assert _validator().validate_output_layout_references() == []


def test_skill_library_lists_it_under_produce_and_it_is_not_hidden():
    listed = [s for s in web.get_skills() if s["name"] == "xhs-reference-visual"]
    assert len(listed) == 1
    assert listed[0]["layer"] == "produce"
    header = _text(SKILL_DIR / "SKILL.md").split("---", 2)[1]
    assert "disable-model-invocation" not in header


def test_description_carries_a_trigger_phrase_only_an_explicit_request_matches():
    description = next(s for s in web.get_skills() if s["name"] == "xhs-reference-visual")["description"]
    assert "照片场景帖" in description and "photo-scene post" in description


def test_the_typed_word_setter_code_test_passes():
    # the code test sets two levels on two plain images from one styling and drives the comparison check
    test = NOTE_SKILL / "typed-text.test.py"
    proc = subprocess.run([sys.executable, str(test)], capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_note_skill_intake_offers_photo_scene_post():
    text = _text(NOTE_SKILL / "SKILL.md")
    intake = text.split("### Step 0 — Intake", 1)[1].split("### Step 0.5", 1)[0]
    assert "photo-scene post" in intake and "照片场景帖" in intake


def test_note_skill_strategy_table_sends_photo_scene_to_the_new_skill_and_text_cards_stay():
    text = _text(NOTE_SKILL / "SKILL.md")
    rows = {ln.split("|")[1].strip(): ln for ln in text.splitlines() if ln.startswith("| `")}
    assert "../xhs-reference-visual/SKILL.md" in rows["`photo_scene`"]
    assert "../card-xiaohongshu/SKILL.md" in rows["`html_card`"]
    assert "scripts/text_on_image.py" in rows["`text_on_photo`"]
    assert "scripts/collage_3x4.py" in rows["`collage`"]


def test_note_skill_never_picks_photo_scene_on_its_own_and_keeps_its_text_check():
    text = _text(NOTE_SKILL / "SKILL.md")
    assert "只有用户在 Step 0 选了照片场景帖" in text
    visual_gate = text.split("**② 视觉门**", 1)[1].split("任一非 0", 1)[0]
    assert "仅 `html_card`" in visual_gate
    text_gate = text.split("**① 文本/结构门**", 1)[1].split("**② 视觉门**", 1)[0]
    assert "photo_scene" in text_gate


def test_metadata_document_lists_the_new_strategy_in_both_places():
    schema = _text(NOTE_SKILL / "references" / "meta-schema.md")
    assert schema.count("html_card | text_on_photo | collage | photo_scene") >= 2
    assert "html_card | text_on_photo | collage\"" not in schema


def test_note_skill_still_passes_the_skill_check():
    assert _validator().validate(NOTE_SKILL / "SKILL.md") == []


def _madeup_profile(root: Path) -> Path:
    profile = root / "client-kb" / "brands" / MADEUP / "profile"
    (profile / "assets" / "products").mkdir(parents=True)
    (profile / "assets" / "products" / "pack.png").write_bytes(b"x")
    (profile / "photo-scene" / "file").mkdir(parents=True)
    (profile / "photo-scene" / "case" / "references" / MADEUP_FILE).mkdir(parents=True)
    (profile / "photo-scene" / "file" / f"{MADEUP_FILE}.md").write_text("style\n", encoding="utf-8")
    (profile / "photo-scene" / "case" / "CASES.md").write_text("# index\n", encoding="utf-8")
    (profile / "photo-scene" / "case" / "manifest.json").write_text("[]", encoding="utf-8")
    (profile / "photo-scene" / "case" / "references" / MADEUP_FILE / "01-madeup.png").write_bytes(b"x")
    return profile


def _profile_relative_reads() -> list[str]:
    """Every path the skill's pages tell the agent to read from the brand's profile folder."""
    text = "\n".join(map(_text, _pages()))
    found = re.findall(r"`(?:<画像目录>/)?((?:photo-scene/(?:file|case)|assets/products)/[^`]*)`", text)
    return sorted({p.replace("<品牌>", MADEUP_FILE) for p in found})


def test_the_wrapper_reads_a_brands_photo_scene_files_from_the_folder_the_profile_setting_points_to(tmp_path, monkeypatch):
    profile = _madeup_profile(tmp_path)
    monkeypatch.setenv("EASEL_PROFILE_DIRS", f"{MADEUP}={profile}")
    assert profile_dir(MADEUP) == profile
    reads = _profile_relative_reads()
    assert {"photo-scene/file/Madeup.md", "photo-scene/case/CASES.md",
            "photo-scene/case/references/Madeup/", "assets/products/"} <= set(reads), reads
    for rel in reads:
        assert (profile_dir(MADEUP) / rel).exists(), f"does not resolve from the profile folder: {rel}"


def test_no_page_reads_a_brands_style_file_or_case_index_from_the_vendored_folder():
    for page in _pages():
        assert "<资料包目录>/case" not in _text(page), page.name
        assert re.findall(r"<资料包目录>/file/(?!DESIGN-MEMORY\.md)", _text(page)) == [], page.name


def test_the_video_storyboard_command_is_the_pattern_and_is_not_changed_by_issue_87():
    video = _text(ROOT / "skills" / "shared" / "scripts" / "storyboard_page.py")
    assert "plan_page" not in video and "xhs-reference-visual" not in video


def test_the_plan_page_command_test_passes_from_the_skill_folder():
    proc = subprocess.run([sys.executable, str(SKILL_DIR / "plan-page.test.py")], capture_output=True, text=True,
                          timeout=300)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_no_lovart_file_was_copied_into_the_vendored_folder():
    names = [p.as_posix() for p in VENDOR.rglob("*")]
    assert not any("image-cleanup-director" in n or "marketing-style-lifestyle-scene" in n for n in names)


def _prompt_check(tmp_path: Path, easel_part: str) -> subprocess.CompletedProcess:
    prompt = tmp_path / "card-1-v1.md"
    prompt.write_text(f"# card 1 v1\n\n## Part 1\n- users' words\n\n## Part 2\n{easel_part}\n", encoding="utf-8")
    return subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "prompt_check.py"), str(prompt)],
                          capture_output=True, text=True, timeout=60)


def test_issue_201_sentence_that_points_to_the_hand_reference_passes_prompt_check(tmp_path):
    sentence = "The hand and nails follow the hand reference image."
    assert sentence in _text(SKILL_DIR / "references" / "photo-scene-hand-body-wording.md"), "the page does not carry the sentence it asks the prompt to use"
    proc = _prompt_check(tmp_path, "A woman's hand holds the tube of hand cream on a bedside table. 一只女人的手。 " + sentence)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_issue_201_describing_the_hand_in_words_is_still_refused_by_prompt_check(tmp_path):
    proc = _prompt_check(tmp_path, "A slim hand with long almond nails holds the tube.")
    assert proc.returncode == 1


def test_issue_201_the_hand_reference_folder_is_ignored_in_the_private_work_repository():
    work = ROOT / "work"
    if not (work / ".git").exists():
        pytest.skip("no private work repository on this machine")
    proc = subprocess.run(["git", "-C", str(work), "check-ignore", "team-packages/xhs-reference-visual/hand-references/n1.jpg"],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, "the hand reference folder is not git-ignored in work/"


def test_no_page_names_a_brand_and_no_hand_photo_is_in_the_skill():
    for page in _pages():
        body = _text(page).lower().replace("-", " ")
        for name in _client_kb_brand_names() + _mapped_brand_names():
            assert name.lower().replace("-", " ") not in body, (page.name, name)
    assert not any(p.suffix.lower() in IMAGE_SUFFIXES and "hand" in p.parent.name.lower() for p in SKILL_DIR.rglob("*") if p.is_file())


def test_the_install_command_code_test_passes():
    # stand-in downloader and a temporary install root: nothing touches the network or this PC's fonts
    proc = subprocess.run([sys.executable, str(SKILL_DIR / "install-font.test.py")], capture_output=True, text=True,
                          timeout=300)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def _issue_125_skill_files():
    for base in (SKILL_DIR, ROOT / "skills" / "builtin" / "card-design", ROOT / "skills" / "builtin" / "xhs-note-creator"):
        for p in base.rglob("*"):
            if p.is_file() and "vendor" not in p.parts and ".test." not in p.name and p.suffix in {".md", ".py"}:
                yield p


def test_issue_125_moved_wordings_left_the_skills():
    text = "\n".join(p.read_text(encoding="utf-8") for p in _issue_125_skill_files())
    assert [n for n in ISSUE_125_MOVED_GONE if n in text] == []


def test_issue_140_plan_page_script_text_has_four_directions_and_no_three_cover_wording():
    text = _text(SKILL_DIR / "scripts" / "plan_page.py")
    assert 'DIRECTION_LETTERS = ["A", "B", "C", "D"]' in text
    for stale in ("不足三套", "三个方向"):
        assert stale not in text, stale
    assert not re.search(r"cover-A/B/C(?!/D)", text)


def test_issue_187_the_script_docstring_lists_the_highlight_block_field():
    # the note skill's own text does not list typed-text block fields; the script's opening note is where they are listed
    text = _text(NOTE_SKILL / "scripts" / "text_on_image.py")
    for need in ('"highlight": ["word", ...]', '"strip_only"', "--check-highlights", '"highlight": {"color"'):
        assert need in text, need


def test_issue_187_the_highlight_code_test_passes():
    proc = subprocess.run([sys.executable, str(NOTE_SKILL / "highlights.test.py")], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=300)
    assert proc.returncode == 0, (proc.stdout or "") + (proc.stderr or "")


def test_issue_190_the_script_names_no_recoloured_record_field():
    assert '"recoloured"' not in _text(NOTE_SKILL / "scripts" / "text_on_image.py")


def test_issue_205_left_set_body_code_test_passes():
    proc = subprocess.run([sys.executable, str(NOTE_SKILL / "body-left-set.test.py")], capture_output=True, text=True,
                          timeout=300, encoding="utf-8", errors="replace")
    assert proc.returncode == 0, proc.stdout + proc.stderr
