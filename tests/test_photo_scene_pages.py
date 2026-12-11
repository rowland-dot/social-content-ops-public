"""Issue 285: the photo skill is one short page per step. Sizes are counted in characters, because a limit in lines was met by
making the lines longer. A rule that does not fit replaces or joins another one."""
import importlib.util
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "builtin" / "xhs-reference-visual"
PAGES = sorted((SKILL / "references").glob("*.md"))
TEXT = {p.name: p.read_text(encoding="utf-8") for p in (SKILL / "SKILL.md", *PAGES)}


def test_the_pages_stay_short():
    assert len(TEXT["SKILL.md"]) <= 4000
    assert {n: len(t) for n, t in TEXT.items() if n != "SKILL.md" and len(t) > 5000} == {}
    assert sum(map(len, TEXT.values())) <= 40000


def test_no_page_tells_easel_to_cut_out_or_paste_a_pack():
    # Issue 270: a photo-scene card never gets a pasted pack. The scripts stay; the pages stop naming them.
    assert {n: [w for w in ("remove_bg.py", "image_ops.py place", "--style-image") if w in t] for n, t in TEXT.items()
            if any(w in t for w in ("remove_bg.py", "image_ops.py place", "--style-image"))} == {}


def test_every_link_resolves_and_skill_md_links_every_page():
    for page in (SKILL / "SKILL.md", *PAGES):
        for target in re.findall(r"\]\(([^)]+)\)", TEXT[page.name]):
            assert (page.parent / target).is_file(), (page.name, target)
    assert [p.name for p in PAGES if f"(references/{p.name})" not in TEXT["SKILL.md"]] == []


def test_every_photo_page_named_in_the_project_exists():
    named = subprocess.run(["git", "grep", "-ohE", r"photo-scene-[a-z-]+\.md", "--", "skills", "easel", "web", "agents", "ops", "docs"],
                           cwd=ROOT, capture_output=True, text=True, timeout=120).stdout.split()
    assert named
    assert sorted(set(named) - set(TEXT)) == []


def test_the_fixed_headings_and_table_headers_are_the_ones_the_command_reads():
    spec = importlib.util.spec_from_file_location("plan_page", SKILL / "scripts" / "plan_page.py")
    code = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(code)
    plan, whole_set, card = (TEXT[f"photo-scene-{n}.md"] for n in ("plan-page", "set-page", "check-order"))
    assert [h for h in code.FIXED_SECTIONS if f"`## {h}`" not in plan] == []
    assert [c for c in code.SECTIONS.values() if "| " + " | ".join(c) + " |" not in plan] == []
    assert [h for h in code.SET_CHECK_SECTIONS if f"`## {h}`" not in whole_set] == []
    assert [h for h in code.CARD_CHECK_SECTIONS if f"`## {h}`" not in card] == []
