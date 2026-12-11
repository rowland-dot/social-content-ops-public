"""cjk_face.py — pick the Simplified Chinese face of a font collection (issue 138).

A font collection file (.ttc) holds several faces, and Pillow, ffmpeg's drawtext and matplotlib all open the
first one when no face is named. For the Noto CJK collections the first face is the Japanese one, so Chinese
text is drawn in Japanese glyph shapes. The face is chosen by family name (the first one ending in " SC"),
never by a fixed index, so other collections behave correctly: a collection with no such face, and any
single-font file (.ttf, .otf), load exactly as before.

Dependency: Pillow, which is only imported when a collection file is looked at (the video scripts that use
drawtext_font run without it and keep the font-file path).
"""
from __future__ import annotations

import subprocess
from pathlib import Path

FACE_SCAN_LIMIT = 32  # a collection holds a handful of faces; stop looking at a file that claims more


def _face_name(path, index: int) -> tuple[str, str] | None:
    """(family, style) of the face at index, or None where there is no such face (or no Pillow)."""
    try:
        from PIL import ImageFont
        return ImageFont.truetype(str(path), 10, index=index).getname()
    except (ImportError, OSError):
        return None


def chinese_face_index(path) -> int:
    """Index of the Simplified Chinese face of a collection file, or 0 (the first face, as before)."""
    if Path(path).suffix.lower() != ".ttc":
        return 0
    for index in range(FACE_SCAN_LIMIT):
        name = _face_name(path, index)
        if name is None:  # no face at this index: the end of the collection
            break
        if name[0].endswith(" SC"):
            return index
    return 0


def open_chinese_font(path, size: int) -> "ImageFont.FreeTypeFont":
    """ImageFont.truetype(path, size), on the Simplified Chinese face when path is a collection that has one."""
    from PIL import ImageFont
    return ImageFont.truetype(str(path), size, index=chinese_face_index(path))


def chinese_family(path) -> str | None:
    """Family name of the Simplified Chinese face of a collection file (for example "Noto Sans CJK SC"), or
    None where the file has no such face or the face is already its first one (the file opens as it is)."""
    index = chinese_face_index(path)
    name = _face_name(path, index) if index else None
    return name[0] if name else None


def _fontconfig_gives(pattern: str, path, index: int) -> bool:
    """True when fontconfig resolves the pattern to this very face of this very file."""
    try:
        out = subprocess.run(["fc-match", "-f", "%{file}|%{index}", pattern], capture_output=True, text=True,
                             timeout=15).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    found, _, found_index = out.rpartition("|")
    try:
        return Path(found).resolve() == Path(path).resolve() and int(found_index) & 0xFFFF == index
    except (ValueError, OSError):
        return False


def drawtext_font(path) -> str:
    """The ffmpeg drawtext option that selects the font: fontfile='<path>', or, for a collection whose
    Simplified Chinese face is not its first, font='<family>:style=<style>'. drawtext has no face index, so the
    face is named and fontconfig finds it.
    shortcut: the name route needs an ffmpeg built with fontconfig and the collection in a folder fontconfig
    reads; where fontconfig does not resolve the name to this file, the font-file path is kept (the first face),
    as before. Upgrade when a collection outside fontconfig's folders must also draw its Simplified Chinese face."""
    index = chinese_face_index(path)
    name = _face_name(path, index) if index else None
    if name:
        pattern = f"{name[0]}:style={name[1]}"
        if _fontconfig_gives(pattern, path, index):
            return "font='" + pattern.replace(":", "\\:") + "'"  # the filter splits on a bare colon, even inside quotes
    return f"fontfile='{path}'"
