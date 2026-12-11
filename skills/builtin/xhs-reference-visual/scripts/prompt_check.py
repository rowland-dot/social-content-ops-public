#!/usr/bin/env python3
"""Refuse a photo-scene card prompt that tells Codex how a hand or body is built (issues 146 and 147).

Usage: python3 skills/builtin/xhs-reference-visual/scripts/prompt_check.py <prompt-file> [<prompt-file> ...]

A prompt describes the scene only: who is in it, where, what she does with which product, the camera. It carries no
measurements, ratios, finger or limb lengths, build words (long, short, thin, slender, tapered) for a hand or limb, spread
fingers, or which finger touches what.

Exit 0 = every file is clean, 1 = such wording found (each hit printed with its line), 2 = a file is missing.
Only the part the skill adds is checked: the text after the `## Part 2` heading of the saved prompt file (the first part
holds the users' own words, copied unchanged). A file with no such heading is checked whole. The rule is in
references/photo-scene-hand-body-wording.md.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

PART_2 = re.compile(r"^## Part 2\b", re.MULTILINE)
PART = r"(?:fingers?|fingertips?|thumbs?|hands?|palms?|knuckles?|nails?|wrists?|forearms?|elbows?|arms?|legs?|limbs?|thighs?|shins?|shoulders?|deltoids?|biceps)"
PERSON = r"(?:woman|women|girl|person|body|figure|torso)"
NOT_SENTENCE_END = r"[^.;\n]"
MEASURE = r"(?:\d+(?:\.\d+)?\s*(?:cm|mm|px|%|percent|inch(?:es)?|times)\b|\b(?:twice|half|double)\b)"
# Where a scene has a hand the prompt says a woman's hand and nothing about how it looks, so any word that describes one is refused.
DESCRIBE = (r"(?:long|longer|short|shorter|thin|thinner|slim|slender|narrow|wide|small|large|big|tiny|thick|heavy|soft|smooth|fine|"
            r"delicate|graceful|elegant|feminine|masculine|manly|male|female|man's|men's|pale|dark|fair|young|old|wrinkled|veiny|bony|"
            r"muscular|strong|slight|petite|tapered|elongated|perfect|beautiful|pretty|plump|chubby|lean|clean|natural|ordinary|normal|real|realistic)")
BUILD = r"(?:long|short|thin|slim|slender|petite|plump|lean|tall|skinny|curvy)"  # the same for the person, without banning "short hair"
GAP = r"(?:[\s,'-]+[\w']+){0,2}[\s,'-]+"
REASON = "a size, ratio or describing word for a hand, arm, leg or body: say a woman's hand and nothing more about how it looks"
PATTERNS = (  # (pattern, reason)
    (re.compile(rf"{MEASURE}{NOT_SENTENCE_END}{{0,60}}\b{PART}\b|\b{PART}\b{NOT_SENTENCE_END}{{0,60}}{MEASURE}", re.IGNORECASE), REASON),
    (re.compile(rf"\b{DESCRIBE}\b(?!-){GAP}{PART}\b", re.IGNORECASE), REASON),
    (re.compile(rf"\b{BUILD}\b(?!-){GAP}{PERSON}\b", re.IGNORECASE), REASON),
    (re.compile(rf"\b(?:{PART}|{PERSON})\s+(?:is|are|look|looks|appear|appears|stay|stays|remain|remains|must be|should be|be)\s+(?:\w+\s+){{0,2}}?{DESCRIBE}\b", re.IGNORECASE), REASON),
    (re.compile(r"\b(?:tapered|elongated)\b", re.IGNORECASE), REASON),
    (re.compile(rf"\b{PERSON}\s+proportions?\b|\b(?:human |natural )?anatomy\b|\bjoint logic\b", re.IGNORECASE), REASON),  # issue 157: guard wording belongs in checks
    (re.compile(rf"\b(?:proportions?|proportional)\b{NOT_SENTENCE_END}{{0,50}}\b{PART}\b|\b{PART}\b{NOT_SENTENCE_END}{{0,50}}\bproportions?\b", re.IGNORECASE), REASON),
    (re.compile(r"(?<!aspect )\bratios?\b|\bfollow these numbers\b|\bas long as\b|\bequal to the\b|\bwrist crease\b|\bbase knuckle\b|\bfirst joint\b"
                r"|\b(?:middle|index|ring|little|pinky) finger\b|\bbase of the\b|\b(?:palm|finger|hand|thumb|forearm) length\b"
                r"|\blength of (?:the |her )?(?:palm|finger|hand|thumb|forearm|arm|leg)\b|\b(?:tip|fingertip) (?:reaches|lands)\b", re.IGNORECASE), REASON),
    (re.compile(r"\b(?:fanned out|fan out|splayed|spread (?:wide|out|apart))\b", re.IGNORECASE),
     "fingers spread out: describe the scene only"),
    (re.compile(r"(?:细长|修长|瘦长|纤长|细瘦|纤细)[^。\n]{0,5}[手指臂腿掌肢]|[手指臂腿掌肢][^。\n]{0,3}(?:细长|修长|瘦长|纤长|细瘦|纤细)"), REASON),
    (re.compile(r"(?:\d+\s*(?:厘米|毫米|像素|cm|mm|px)|比例|[两三四五六七八九十\d]倍|长度|约等于|一样长)[^。\n]{0,6}[手指臂腿掌肢]"
                r"|[手指臂腿掌肢][^。\n]{0,6}(?:\d+\s*(?:厘米|毫米|像素|cm|mm|px)|比例|[两三四五六七八九十\d]倍|长度|约等于|一样长)"), REASON),
)
POINTER = "issue 148; rules in skills/builtin/xhs-reference-visual/references/photo-scene-hand-body-wording.md"


def easel_part(body: str) -> tuple[str, int]:
    """The text to check and the line number it starts on."""
    found = PART_2.search(body)
    if not found:
        return body, 1
    return body[found.end():], body[:found.end()].count("\n") + 1


def hits(body: str) -> list[tuple[int, str, str]]:
    part, first_line = easel_part(body)
    out = []
    for pattern, reason in PATTERNS:
        for match in pattern.finditer(part):
            out.append((first_line + part[:match.start()].count("\n"), match.group(0), reason))
    return sorted(out)


def main(paths: list[str]) -> int:
    if not paths:
        print("Usage: prompt_check.py <prompt-file> [<prompt-file> ...]", file=sys.stderr)
        return 2
    status = 0
    for name in paths:
        path = Path(name)
        if not path.is_file():
            print(f"ERROR: {path} is not a file", file=sys.stderr)
            return 2
        for line, snippet, reason in hits(path.read_text(encoding="utf-8")):
            print(f"FAIL: {path}:{line}: {snippet!r} - {reason} ({POINTER})")
            status = 1
    if status == 0:
        print("OK: the prompt describes the scene only")
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
