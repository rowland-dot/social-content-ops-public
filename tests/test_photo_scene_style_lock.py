"""Issue 157: prompt_check.py refuses the body guard wording and passes a whole card prompt with a style lock."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROMPT_CHECK = ROOT / "skills" / "builtin" / "xhs-reference-visual" / "scripts" / "prompt_check.py"
SAMPLE = """\
## Part 1 — the user's words
(copied unchanged, with who said it and the date)

## Part 2 — Easel's additions, not the user's words
Style lock for this set (from the set plan): sub-style warm tactile minimal; main colours ivory and oat, secondary colour a muted terracotta; light soft window light from the left, slightly warm; materials linen and pale wood, secondary matte ceramic; props at most two, each from this card's prop list; composition off-centre balance; shot distance standard; person a woman's hand (from this card's photography note); text strategy undecided until the lettering picks; banned elements floating petals, gold, marble.
Only product: the pack in image 1, from the real product photo.
Borrowed from reference image 2 for this card: the direction of its window light and its low table corner framing.
Excluded from reference image 2 for this card: its products, people, hands and words.
Corner and subject (cover card, so the pack is the hero): the bedroom dressing table corner; the pack beside a folded linen cloth.
"""


def test_prompt_checker_still_refuses_the_two_guard_phrases():
    for phrase in ("natural wrist and finger angles", "believable body proportions"):
        f = ROOT / "tests" / "__guard_probe.md"
        try:
            f.write_text(f"## Part 2\n{phrase}.\n", encoding="utf-8")
            proc = subprocess.run([sys.executable, str(PROMPT_CHECK), str(f)], capture_output=True, text=True)
        finally:
            f.unlink(missing_ok=True)
        assert proc.returncode == 1, (phrase, proc.stdout)


def test_a_whole_card_prompt_with_a_style_lock_passes(tmp_path):
    f = tmp_path / "sample.prompt.md"
    f.write_text(SAMPLE, encoding="utf-8")
    proc = subprocess.run([sys.executable, str(PROMPT_CHECK), str(f)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
