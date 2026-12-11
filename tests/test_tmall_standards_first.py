"""Issues 09, 13 and 18: the Tmall platform reading is a fallback and a competitor case wins over it; the advertising-law flag stays as a note beside the line
(issue 18 changed issue 13, which kept such a line out of the page); wording is written from the leaders' own words first and every former ban is advice.

The four pages the following work sessions read each carry the rule and pointers to issues 13 and 18, never call the law question open, and never quote the owner."""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "builtin" / "tmall-product-content"

def read(p): return Path(p).read_text(encoding="utf-8")

def _text_check():
    """The skill folder's own text check (it sits beside the skill); loaded, not run."""
    spec = importlib.util.spec_from_file_location("tmall_skill_text_check", SKILL / "skill-text.test.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module

PAGES = {"skill page": SKILL / "SKILL.md", "stage 2 notes (competitor read)": SKILL / "references" / "stage-2-competitor-read.md",
         "stage 3 notes (conversion advice)": SKILL / "references" / "stage-3-conversion-advice.md",
         "Tmall rules file introduction": SKILL / "references" / "tmall-rules.md"}

def test_the_four_pages_state_the_fallback_rule_the_advice_rule_and_the_issue_13_and_18_pointers():
    check = _text_check()
    for name, page in PAGES.items():
        text = read(page)
        if page.name == "tmall-rules.md":
            text = text.split("\n## ", 1)[0]                                                   # the introduction: everything before the first section
        assert check.precedence_problems(name, text) == [], name

def test_the_whole_skill_text_check_passes():
    r = subprocess.run([sys.executable, str(SKILL / "skill-text.test.py")], capture_output=True, text=True)
    assert r.returncode == 0 and "PASS" in r.stdout, r.stdout

GOOD = ("The reading is a fallback only; the case always wins over it (issue 13), the advertising law flag stays as a note beside the line, and the wording is written "
        "from the leaders' own words first, every former ban being advice with a safer wording (issue 18).")

@pytest.mark.parametrize("text,expect", [
    (GOOD.replace("fallback only", "guide"), "does not say the reading is a fallback"),
    (GOOD.replace("the case always wins over it (issue 13), ", "(issue 13), "), "does not say the case always wins"),
    (GOOD.replace("the advertising law flag stays as a note beside the line, ", ""), "does not say the advertising-law flag stays as advice beside the line"),
    (GOOD.replace(" (issue 13)", ""), "does not point at issue 13"),
    (GOOD.replace(" (issue 18)", ""), "does not point at issue 18"),
    (GOOD.replace("the wording is written from the leaders' own words first, ", ""), "does not say the wording is written from the leaders' own words first"),
    (GOOD.replace(", every former ban being advice with a safer wording", ""), "does not say every former ban is advice with a safer wording"),
    (GOOD + " Whether the case wins over the law is the owner's question.", "still calls the advertising-law question open"),
    (GOOD + " 这是负责人的问题。", "still calls the advertising-law question open"),
    (GOOD + " See Outstanding decisions in the brief.", "still calls the advertising-law question open"),
    (GOOD + "\n> the reading will be served as a fallback only, where a competitor's case wins", "quotes the owner"),
    (GOOD + "\n负责人：“the reading will be served as a fallback ONLY where a competitor case wins”", "quotes the owner"),
])
def test_each_defect_in_a_page_is_caught(text, expect):
    problems = _text_check().precedence_problems("page", text)
    assert any(expect in p for p in problems), problems

def test_a_page_that_states_the_rule_in_plain_words_is_clean():
    assert _text_check().precedence_problems("page", GOOD) == []
    assert _text_check().precedence_problems("页面", "这份阅读只是后备（fallback）；案例永远优先于它（issue 13）；广告法的提示照留在那一句旁边；文字先照领先者的原话写，每条旧禁令都是带更安全的写法的建议（issue 18）。") == []
