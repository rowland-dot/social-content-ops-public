#!/usr/bin/env python3
"""house_standard.py — the package's fixed de-AI line, copied into every new-way and realistic request (issue 314).

Before 2026-12-08 every staged request was written from the package's per-picture brief template
(`playbook/EXECUTION-BRIEF.md`), and that carried the template's fixed line 「去AI感执行：…」. The owner had it restored
to that level (2026-12-12). A picked-direction request is only the plan's row and a realistic request only its scene,
so a program copies that one line out of the package in use, word for word: draw_card.py adds it after the row, the
realistic route of the shared picture command after its own fixed line. No reference pictures go with it (owner,
2026-12-12). When the line cannot be found, drawing stops and names the file: it never drops out silently.

    house_standard.py block      prints the line a request gets
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from package import DEFAULT_REL, TEAM_REL, default_root  # noqa: E402

BRIEF = "playbook/EXECUTION-BRIEF.md"
PACKAGES = (TEAM_REL, DEFAULT_REL)  # the team's package first, then the default one in this skill
FIELD = "去AI感执行："


class StandardMissing(RuntimeError):
    """The package's brief template, or its de-AI line, is not there."""


def brief_file(root: Path | None = None) -> Path:
    root = root or default_root()
    for pack in PACKAGES:
        if (root / pack / BRIEF).is_file():
            return root / pack / BRIEF
    raise StandardMissing("找不到资料包的执行说明模板，查过：" + "、".join(f"{p}/{BRIEF}" for p in PACKAGES) + "。不出图。")


def block(root: Path | None = None) -> str:
    """The template's de-AI line, word for word, without its list mark."""
    path = brief_file(root)
    for line in path.read_text(encoding="utf-8").splitlines():
        words = line.lstrip("-* ").strip()
        if words.startswith(FIELD) and len(words) > len(FIELD):
            return words
    raise StandardMissing(f"{path} 里没有找到「{FIELD}…」那一行。不出图。")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] != ["block"]:
        sys.exit(__doc__)
    try:
        print(block())
    except StandardMissing as exc:
        sys.exit(str(exc))
