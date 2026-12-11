#!/usr/bin/env python3
"""Draw Chinese text on top of an existing image (for xhs cover / ending cards).

Typical use: user provides a real photo, we overlay a hook line as a cover card.

- Preserves aspect ratio; optional center-crop + resize to 3:4 (900x1200 default)
- Text box with semi-transparent backdrop for legibility
- Expects a CJK-capable font in assets/fonts/ (falls back to PIL default w/ warning)

Usage:
    python3 text_on_image.py INPUT OUTPUT --text "一句钩子" \
        [--position top|center|bottom] [--font PATH] [--size 72] \
        [--color "#FFFFFF"] [--bg "#000000AA"] [--fit 3x4]

Typed-font sets (xhs-reference-visual, issue 81): the words of a card are set from one stored styling, on the
drawn image as it is (no crop, no resize), and each card writes a record of the values it used:
    python3 text_on_image.py INPUT OUTPUT --styling STYLING.json --blocks BLOCKS.json --record RECORD.json
    python3 text_on_image.py --check-records STYLING.json RECORD.json [RECORD.json ...]

STYLING.json  {"font_file": "NotoSerifCJK-Bold.ttc" (a path, or a file name found in the Noto, LXGW WenKai and on-demand font folders),
               "fill": "#FFFFFF", "outline_width": 5, "outline_color": "#B08050",
               "shadow": null or {"dx": 4, "dy": 4, "color": "#00000066"},
               "sizes": {"main title": 96, "subtitle": 48}}     one size per title level
BLOCKS.json   [{"text": "...", "level": "main title", "at": [0.5, 0.2], "max_width": 0.8}]
              "at" is the centre of the block as fractions of the image width and height (from the card's
              layout plan); "max_width" (fraction of the width, optional) wraps long lines.
              "keep_words" (optional, issue 156): product names from the post's plan; a line break never cuts one, and one
              wider than the block stops the run naming it. Without it the wrapping is unchanged.
STYLING.json may also hold "body" (issue 126: the picked lettering styles titles only; body text is one plain style;
              issue 143: one size for all body text in the set):
               "body": {"font_file": "...", "fill": "#333333", "size": 34}
              A block whose "level" is "body" is set with it: no outline, no shadow. Without "body" the styling is title-only.
              Issue 205: "body" may also hold "align" ("left", the default, or "center") and "weight" (the face's weight, e.g.
              "Regular"; "weight_reason" says why a weight lighter than Regular is used). A left-set body block (the default) takes
              its "at" as the LEFT EDGE and vertical centre: every line starts at that x, so all body blocks of a set share one
              left edge. Titles stay centred. Wrapping, keep_words, highlight bars and the safe margin work as for centred blocks.
              The record holds each body block's align, left_x, box and measured darkness (the contrast ratio, in the finished
              card, between the median of the letters' pixels and the median of the pixels behind them), and each heading's box
              and line count ("headings"). --check-records also fails (each naming the card and the block): a body block that is
              not left-set; body blocks with more than one left edge; a body weight lighter than Regular with no "weight_reason"
              (proposal, issue 205); darkness below 4.5:1 (proposal, issue 205); a body block under its heading by less than 1
              heading height (issue 142) or more than 1.5 heading heights (proposal, issue 205; a heading height is one line of it).
STYLING.json may also hold "title_size" (issue 127): one size for every block marked "role": "title" in BLOCKS.json
              (the cover's title and each card's page title), whatever its level. --check-records fails a title block of another size.
The check fails (exit 1) on any value other than the per-level size that differs from the styling.

Highlights (issue 187): the plan's key words are drawn as a marker strip (a rounded bar behind the glyphs).
STYLING.json may hold "highlight": {"color": "#9FD6CE"} (one colour for the set; the strip shape is fixed here).
A block may hold "highlight": ["word", ...]: each word (every place it occurs in the block) gets a strip under the text,
its outline and its shadow, and is kept on one line like a keep_words name. A word the block does not carry, or a block
with highlights in a styling with no highlight colour, stops the run naming it.
Headings carry no comma (issue 199): a block set with the title lettering (not "body") whose text holds a comma ("，" or ",") stops the run
naming the block. Where a heading pauses it holds one full-width space "　"; the setter leaves a blank gap there of 7% of the image's
width, from the last ink before it to the first ink after it (ink boxes, outline included; never the font's own width for "　").
A line break that falls on the gap drops it. A heading with no "　" and every body block are set exactly as before.
For lettering this script does not set (a hand-drawn title painted into the card image) a strip-only entry sits in
BLOCKS.json beside the text blocks:
    {"strip_only": "约 60g", "box": [x0, y0, x1, y1] (fractions of the image), "letter_color": "#141414", "tolerance": 40}
The strip fills a rounded bar over the box, except on pixels within "tolerance" (largest channel difference) of
"letter_color", which are the hand-drawn letters and keep their pixels, so the strip reads as behind them.
The card record gains "highlights": [{"word", "block" (the block's text, or "hand-drawn"), "color"}], only when something
was drawn; a card with no highlight fields renders and records exactly as before.
    python3 text_on_image.py --check-highlights STYLING.json HIGHLIGHTS.json RECORD.json [RECORD.json ...]
HIGHLIGHTS.json is the plan's words, {"card3": ["约 60g", "素颜出门也有底气"], ...}. A record belongs to the card whose
key equals the record file's name without extension, or is that name up to a "-", "_" or "." (card3-record.json is
card3's). The check fails (exit 1) when a planned word is not recorded as drawn, is recorded in a colour other than the
styling's highlight colour, a planned card has no record, or the plan names words and the styling has no colour.
It reads records only, so it runs the same for typed and hand-drawn titles.
A highlight is a marker bar behind the words, never a font-colour change (issue 190). The check also fails a planned word
that has no bar recorded and sits in a block that is not body text, set in the record's title "fill" when that differs from
the styling's body ink ("body" "fill"): the words keep the body text's own colour, and a label with recoloured text is no highlight.
"""
from __future__ import annotations
import argparse
import json
import os
import re
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("ERROR: Pillow required (pip install Pillow)", file=sys.stderr)
    sys.exit(2)

REPO_ROOT = Path(__file__).resolve().parent.parent
BODY_LEVEL = "body"  # the one level body text is set at; its one size is the styling's body "size" (issue 143)
DEFAULT_FONT_CANDIDATES = [
    REPO_ROOT / "assets" / "fonts" / "SourceHanSansCN-Bold.otf",
    Path("/System/Library/Fonts/PingFang.ttc"),
    Path("/System/Library/Fonts/STHeiti Medium.ttc"),
    Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
]
# where a bare font file name in a styling is looked for (fonts-noto-cjk installs under opentype/ on Ubuntu;
# the third typed font, LXGW WenKai Medium, is put in the last folder by ops/wsl-setup, issue 116)
FONT_DIRS = [
    Path("/usr/share/fonts/opentype/noto"),
    Path("/usr/share/fonts/truetype/noto"),
    Path("/usr/local/share/fonts/lxgw-wenkai"),
]


FACE_SCAN_LIMIT = 32  # a collection holds a handful of faces; stop looking at a file that claims more


def chinese_face_index(path) -> int:
    """Index of the Simplified Chinese face of a font collection (.ttc): the first face whose family name ends in
    " SC". A collection opened with no index gives its first face, and for the Noto CJK collections that face is
    the Japanese one, so Chinese text comes out in Japanese glyph shapes (issue 138). A single-font file, and a
    collection with no such face, give 0: they load as they always did."""
    if Path(path).suffix.lower() != ".ttc":
        return 0
    for index in range(FACE_SCAN_LIMIT):
        try:
            family = ImageFont.truetype(str(path), 10, index=index).getname()[0]
        except OSError:  # no face at this index: the end of the collection
            break
        if family.endswith(" SC"):
            return index
    return 0


def open_chinese_font(path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size, index=chinese_face_index(path))


def load_font(path: str | None, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates: list[Path] = []
    if path:
        candidates.append(Path(path))
    candidates.extend(DEFAULT_FONT_CANDIDATES)
    for p in candidates:
        if p.exists():
            try:
                return open_chinese_font(p, size)
            except Exception:
                continue
    print("WARN: no CJK font found, using PIL default (CJK may render as boxes)",
          file=sys.stderr)
    return ImageFont.load_default()


def fit_aspect(img: Image.Image, ratio: str) -> Image.Image:
    if not ratio:
        return img
    w_r, h_r = map(int, ratio.lower().replace("x", ":").split(":"))
    target = w_r / h_r
    w, h = img.size
    cur = w / h
    if abs(cur - target) < 0.01:
        return img
    if cur > target:  # too wide -> crop sides
        new_w = int(h * target)
        off = (w - new_w) // 2
        return img.crop((off, 0, off + new_w, h))
    # too tall -> crop top/bottom
    new_h = int(w / target)
    off = (h - new_h) // 2
    return img.crop((0, off, w, off + new_h))


def parse_color(s: str) -> tuple[int, int, int, int]:
    s = s.lstrip("#")
    if len(s) == 6:
        r, g, b = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
        return r, g, b, 255
    if len(s) == 8:
        return (int(s[0:2], 16), int(s[2:4], 16),
                int(s[4:6], 16), int(s[6:8], 16))
    raise ValueError(f"bad color {s!r}")


# issue 154: line-break rules for a wrapped block. A line never starts with a closing mark or ends with an opening mark,
# and the last line is never one character.
NO_LINE_START = set("，。、！？；：）」』》〉】〕”’…—,.!?;:)]}")
NO_LINE_END = set("（「『《〈【〔“‘([{")


def _in_one_word(a: str, b: str) -> bool:
    """Two neighbouring characters that are both letters or digits of an English word or a number: never split."""
    return a.isascii() and a.isalnum() and b.isascii() and b.isalnum()


class ProtectedWordTooWide(ValueError):
    """A word the post asked to keep whole is wider than the block it is set in."""


def _blocked_breaks(para: str, keep_words, fits) -> frozenset:
    """Positions in para where a line break would cut a protected word (issue 156). A word wider than one line is
    reported, never split."""
    blocked: set[int] = set()
    for word in keep_words:
        if word in para and not fits(word):  # only a name this paragraph carries can stop the run
            raise ProtectedWordTooWide(f"{word!r} is wider than the block it is set in; a protected word is never "
                                       f"split, so widen the block or shorten the name")
        at = para.find(word)
        while at != -1:
            blocked.update(range(at + 1, at + len(word)))
            at = para.find(word, at + 1)
    return frozenset(blocked)


def _wrap_paragraph(para: str, fits, blocked: frozenset = frozenset()) -> list[str]:
    """One author-written paragraph: fill each line until the next character does not fit, pulling characters down
    to the next line where a rule above needs it. A fix that would make a line too wide is skipped. `blocked` holds the
    positions inside a protected word, where a break is never made (empty: the rules above only)."""
    lines, buf = [], ""
    for pos, ch in enumerate(para):
        if fits(buf + ch) or not buf:
            buf += ch
            continue
        keep, carry = buf, ""
        floor = 0 if pos in blocked else 1  # a one-character line is better than a cut name
        while len(keep) > floor and ((carry or ch)[0] in NO_LINE_START or keep[-1] in NO_LINE_END
                                     or _in_one_word(keep[-1], (carry or ch)[0]) or pos - len(carry) in blocked):
            keep, carry = keep[:-1], keep[-1] + carry
        # a fix that leaves a one-character line, or overflows, is skipped (a one-character line is taken to save a name)
        if carry and keep and (len(keep) >= 2 or pos in blocked) and fits(carry + ch):
            lines.append(keep)
            buf = carry + ch
        else:
            lines.append(buf)
            buf = ch
    if buf:
        lines.append(buf)
    if len(lines) > 1 and len(lines[-1]) == 1:
        prev, last = lines[-2], lines[-1]
        for k in range(1, 9):  # take one to eight characters down (a whole short word), the fewest that keep every rule
            if len(prev) - k < 2:
                break
            moved = prev[-k:]
            if (moved[0] not in NO_LINE_START and prev[-k - 1] not in NO_LINE_END
                    and not _in_one_word(prev[-k - 1], moved[0]) and len(para) - len(last) - k not in blocked
                    and fits(moved + last)):
                lines[-2:] = [prev[:-k], moved + last]
                break
    return lines


def wrap_cjk(text: str, font, max_width: int, draw: ImageDraw.ImageDraw, keep_words=(), gap: int = 0) -> list[str]:
    """Wrap text to max_width. A line the author broke with a new line stays broken there.
    keep_words (issue 156): product names a line break never cuts; one wider than max_width raises ProtectedWordTooWide.
    gap (issue 199): the width in pixels each "　" will be set at; 0 measures it as an ordinary character, as before.
    shortcut: punctuation and last-line rules only, no word boundaries (no Chinese word splitter is installed);
    upgrade if one is approved."""
    def fits(s: str) -> bool:
        if gap and HEADING_GAP in s:  # a gap is gap pixels wide, and one at the end of a line is dropped
            parts = [part for part in s.split(HEADING_GAP) if part]
            return sum(draw.textlength(part, font=font) for part in parts) + gap * (len(parts) - 1) <= max_width
        return draw.textlength(s, font=font) <= max_width

    paragraphs = text.split("\n")
    lines: list[str] = []
    for i, para in enumerate(paragraphs):
        if not para and i == len(paragraphs) - 1:
            continue  # a trailing new line adds no empty line, as before
        lines.extend(_wrap_paragraph(para, fits, _blocked_breaks(para, keep_words, fits)) or [""])
    return lines


# ---- typed-font sets: words set from one stored styling (issue 81) --------------------------------

HEADING_GAP = "　"  # issue 199: where a heading pauses; set as a blank gap, never as the font's own space
HEADING_GAP_SHARE = 0.07  # of the image's width: 0.5 cm on a phone showing the card edge to edge
COMMA = re.compile(r"[，,]")
SAFE_MARGIN = 0.05  # issue 104: of the width left and right, of the height top and bottom; fixed, not a styling field

STYLE_KEYS = ("font_file", "fill", "outline_width", "outline_color", "shadow")

# issue 205. The three values marked "proposal" are triage's, not the owner's words; the owner can change them here.
BODY_ALIGNS = ("left", "center")
CONTRAST_MIN = 4.5  # proposal, issue 205: the common body-text level for screens
GAP_MIN, GAP_MAX = 1.0, 1.5  # heading heights between a heading and the body under it: minimum issue 142, maximum proposal issue 205
LIGHT_WEIGHTS = {"thin", "hairline", "extralight", "ultralight", "light"}  # proposal, issue 205: Regular or heavier unless a reason is given
LEFT_EDGE_TOLERANCE = 0.002  # of the image width
_WEIGHT_IN_FILE_NAME = re.compile(r"[-_ ](thin|hairline|extralight|ultralight|light)$", re.IGNORECASE)
_LINEAR = [(c / 255 / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4) for c in range(256)]


def _luminance(pixel) -> float:
    return _LINEAR[pixel[0]] * 0.2126 + _LINEAR[pixel[1]] * 0.7152 + _LINEAR[pixel[2]] * 0.0722


def _median(values: list[float]) -> float:
    values = sorted(values)
    mid = len(values) // 2
    return values[mid] if len(values) % 2 else (values[mid - 1] + values[mid]) / 2


def _contrast(card: Image.Image, box: tuple[int, int, int, int], letters: Image.Image) -> float | None:
    """How dark the drawn letters are against what is behind them, on the finished card (issue 205, proposal): the contrast
    ratio between the median luminance of the pixels the letters cover and the median of the pixels in the block's box that
    no letter touches (a highlight bar behind the words counts as background). The ink colour value never enters: thin
    strokes blend into the photo at their edges, so a hairline face reads lighter than its ink. None when either set is empty."""
    pixels = list(card.crop(box).getdata())
    coverage = list(letters.getdata())
    ink = [_luminance(p) for p, c in zip(pixels, coverage) if c >= 32]
    behind = [_luminance(p) for p, c in zip(pixels, coverage) if c == 0]
    if not ink or not behind:
        return None
    a, b = _median(ink), _median(behind)
    return round((max(a, b) + 0.05) / (min(a, b) + 0.05), 2)


def font_search_dirs() -> list[Path]:
    """FONT_DIRS plus one folder per font installed on demand (issue 119, xhs-reference-visual's install_font.py).
    The root is a setting so tests can point it at a temporary folder; keep the default in step with install_font.py."""
    root = Path(os.environ.get("EASEL_ONDEMAND_FONT_ROOT", "/usr/local/share/fonts/on-demand"))
    on_demand = sorted(p for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    return [*FONT_DIRS, *on_demand]


def find_font_file(name: str) -> Path:
    """The styling's font: a path that exists, or a file name found in the font folders. Never a silent fallback."""
    direct = Path(name)
    if direct.is_file():
        return direct
    folders = font_search_dirs()
    for folder in folders:
        if (folder / name).is_file():
            return folder / name
    raise SystemExit(f"ERROR: font {name!r} not found (looked in {[str(d) for d in folders]})")


def _norm(value):
    """Colours compare without case; a shadow compares by its parts."""
    if isinstance(value, str):
        return value.lower()
    if isinstance(value, dict):
        return {k: _norm(v) for k, v in value.items()}
    return value


STRIP_PAD = 0.06  # of the font size: the strip's margin around the glyphs
STRIP_ROUND = 0.25  # of the strip's height: its corner radius
HAND_DRAWN = "hand-drawn"


def _highlight_words(block: dict) -> list[str]:
    words = block.get("highlight") or []
    if not isinstance(words, list) or not all(isinstance(w, str) and w.strip() for w in words):
        raise SystemExit(f"ERROR: block {block.get('text')!r}: highlight must be a list of non-empty strings")
    return words


def _draw_strips(draw: ImageDraw.ImageDraw, text: str, words: list[str], font, cx: float, cy: float, color,
                 left: bool = False) -> None:
    """A rounded strip behind every place a highlight word sits in the wrapped text: centred on cx, or (left, issue 205)
    with every line starting at cx."""
    lines = text.split("\n")
    _, top, _, bottom = draw.textbbox((0, 0), "国", font=font, anchor="la")
    pitch = draw.multiline_textbbox((0, 0), "国\n国", font=font, anchor="la")[3] - bottom
    y0 = draw.multiline_textbbox((cx, cy), text, font=font, anchor="lm" if left else "mm", align="left" if left else "center")[1]
    pad = font.size * STRIP_PAD
    for word in words:
        found = False
        for i, line in enumerate(lines):
            at = line.find(word)
            while at != -1:
                found = True
                x = (cx if left else cx - draw.textlength(line, font=font) / 2) + draw.textlength(line[:at], font=font)
                y = y0 + i * pitch
                box = (x - pad, y - pad, x + draw.textlength(word, font=font) + pad, y + (bottom - top) + pad)
                draw.rounded_rectangle(box, radius=(box[3] - box[1]) * STRIP_ROUND, fill=color)
                at = line.find(word, at + 1)
        if not found:  # the block carries the word, but a line break the author wrote cuts it
            raise SystemExit(f"ERROR: highlight word {word!r} is split by a line break in {text!r}; it is kept whole")


def _strip_only(img: Image.Image, entry: dict, color) -> None:
    """A strip over a box of the image, left off the pixels of hand-drawn letters (issue 187)."""
    word, box = entry["strip_only"], entry.get("box")
    if not isinstance(word, str) or not word.strip() or not (isinstance(box, list) and len(box) == 4) \
            or "letter_color" not in entry:
        raise SystemExit(f"ERROR: strip_only entry {word!r} needs a word, a box of four fractions and a letter_color")
    W, H = img.size
    x0, y0, x1, y1 = round(box[0] * W), round(box[1] * H), round(box[2] * W), round(box[3] * H)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((x0, y0, x1, y1), radius=(y1 - y0) * STRIP_ROUND, fill=255)
    letter, tolerance = parse_color(entry["letter_color"])[:3], int(entry.get("tolerance", 40))
    pixels, bar = img.load(), mask.load()
    for y in range(max(y0, 0), min(y1 + 1, H)):
        for x in range(max(x0, 0), min(x1 + 1, W)):
            if bar[x, y] and max(abs(a - b) for a, b in zip(pixels[x, y][:3], letter)) > tolerance:
                pixels[x, y] = color


def _ink_box(part: str, font, stroke: int) -> tuple[int, int, int, int]:
    """The ink of `part` (outline included) as (left, top, right, bottom) from the drawing origin at anchor "lm";
    right is one past the last inked column."""
    size = int(font.size)
    ox, oy = size + stroke, size * 3 // 2
    mask = Image.new("L", (int(font.getlength(part)) + 2 * (size + stroke), size * 3), 0)
    ImageDraw.Draw(mask).text((ox, oy), part, font=font, fill=255, stroke_width=stroke, stroke_fill=255, anchor="lm")
    left, top, right, bottom = mask.getbbox() or (ox, oy, ox, oy)
    return left - ox, top - oy, right - ox, bottom - oy


def _gap_layout(text: str, font, stroke: int, gap: int, cx: float, cy: float, draw: ImageDraw.ImageDraw, shadow_dx: int = 0):
    """Where each part of a heading with gaps goes (issue 199): (lines, box). A line is (y of its middle, [(part, x origin)]);
    each line is centred on its ink, with `gap` blank pixels from the last ink of a part to the first ink of the next.
    box is the glyph ink's (x0, y0, x1, y1). A shadow's sideways offset counts as ink when the gap is measured, so the gap
    the eye sees is `gap`. shortcut: lines are spaced as the strips are, by two "国" glyphs; fine for headings."""
    parts_by_line = [[p for p in line.split(HEADING_GAP) if p] for line in text.split("\n")]
    parts_by_line = [parts for parts in parts_by_line if parts]
    if not parts_by_line:
        raise SystemExit(f"ERROR: block {text!r} has no words around its gaps")
    _, top, _, bottom = draw.textbbox((0, 0), "国", font=font, anchor="la")
    pitch = draw.multiline_textbbox((0, 0), "国\n国", font=font, anchor="la")[3] - bottom
    lines, x0, y0, x1, y1 = [], None, None, None, None
    for i, parts in enumerate(parts_by_line):
        boxes = [_ink_box(part, font, stroke) for part in parts]
        origins = [0.0]
        for prev, box in zip(boxes, boxes[1:]):
            origins.append(origins[-1] + prev[2] + max(0, shadow_dx) + gap - (box[0] + min(0, shadow_dx)))
        left, right = origins[0] + boxes[0][0], origins[-1] + boxes[-1][2]
        shift = round(cx - (left + right) / 2)
        yc = cy + (i - (len(parts_by_line) - 1) / 2) * pitch
        lines.append((yc, [(part, round(o) + shift) for part, o in zip(parts, origins)]))
        lo, hi = round(left) + shift, round(right) + shift
        x0, x1 = (lo if x0 is None else min(x0, lo)), (hi if x1 is None else max(x1, hi))
        t, b = yc + min(box[1] for box in boxes), yc + max(box[3] for box in boxes)
        y0, y1 = (t if y0 is None else min(y0, t)), (b if y1 is None else max(y1, b))
    return lines, (x0, y0, x1, y1)


def _draw_gap_strips(draw: ImageDraw.ImageDraw, lines, words: list[str], font, color) -> None:
    """The marker strip of _draw_strips, behind every place a highlight word sits inside one part of a gap heading."""
    _, top, _, bottom = draw.textbbox((0, 0), "国", font=font, anchor="lm")
    pad = font.size * STRIP_PAD
    for word in words:
        found = False
        for yc, parts in lines:
            for part, x0 in parts:
                at = part.find(word)
                while at != -1:
                    found = True
                    x = x0 + draw.textlength(part[:at], font=font)
                    box = (x - pad, yc + top - pad, x + draw.textlength(word, font=font) + pad, yc + bottom + pad)
                    draw.rounded_rectangle(box, radius=(box[3] - box[1]) * STRIP_ROUND, fill=color)
                    at = part.find(word, at + 1)
        if not found:
            raise SystemExit(f"ERROR: highlight word {word!r} is split by a gap or a line break; it is kept whole")


def set_typed_words(src: Image.Image, style: dict, blocks: list[dict]) -> tuple[Image.Image, dict]:
    """Set the blocks on src from the styling; return the image (same size) and the card's record."""
    font_path = find_font_file(style["font_file"])
    body = style.get("body")
    if body and "size" not in body:
        raise SystemExit('ERROR: the styling body style needs one "size" for all body text in the set (issue 143); '
                         'per-level "sizes" are no longer used')
    body_font_path = find_font_file(body["font_file"]) if body else None
    body_align = (body or {}).get("align", "left")  # issue 205: body text is set on a left edge unless the styling says centre
    if body_align not in BODY_ALIGNS:
        raise SystemExit(f'ERROR: the styling body "align" is {body_align!r}; it is one of {list(BODY_ALIGNS)} (issue 205)')
    left = body_align == "left"
    img = src.convert("RGBA")
    W, H = img.size
    draw = ImageDraw.Draw(img, "RGBA")
    title_fill = parse_color(style["fill"])
    outline = parse_color(style["outline_color"])
    title_width = int(style["outline_width"])
    title_shadow = style.get("shadow")
    used = []
    highlight_style = style.get("highlight")
    highlight_color = parse_color(highlight_style["color"]) if highlight_style else None
    drawn = []
    headings = []  # issue 205: each heading's box and line count, for the gap check
    darkness = []  # issue 205: (record entry, box, letter mask) of each body block, measured on the finished card
    for block in blocks:
        if "strip_only" in block:
            if highlight_color is None:
                raise SystemExit(f"ERROR: strip_only {block['strip_only']!r}: the styling has no highlight colour")
            _strip_only(img, block, highlight_color)
            drawn.append({"word": block["strip_only"], "block": HAND_DRAWN, "color": highlight_style["color"]})
            continue
        level = block["level"]
        is_body = bool(body) and level == BODY_LEVEL and level not in style["sizes"]
        if not is_body and level not in style["sizes"]:
            raise SystemExit(f"ERROR: level {level!r} is not in the styling's title sizes {list(style['sizes'])}"
                             + (f" or the body level {BODY_LEVEL!r}" if body else " (the styling has no body style)"))
        face = body_font_path if is_body else font_path
        is_title = block.get("role") == "title" and not is_body and style.get("title_size") is not None
        size = int(body["size"] if is_body else style["title_size"] if is_title else style["sizes"][level])
        font = open_chinese_font(face, size)
        fill = parse_color(body["fill"]) if is_body else title_fill
        width = 0 if is_body else title_width
        shadow = None if is_body else title_shadow
        text = block["text"]
        if not is_body and COMMA.search(text):
            raise SystemExit(f"ERROR: block {text!r}: a heading carries no comma (issue 199); write one full-width space "
                             f"\"{HEADING_GAP}\" where it pauses")
        gap = round(W * HEADING_GAP_SHARE) if not is_body and HEADING_GAP in text else 0
        keep_words = block.get("keep_words") or []
        if not isinstance(keep_words, list) or not all(isinstance(k, str) and k.strip() for k in keep_words):
            raise SystemExit(f"ERROR: block {block['text']!r}: keep_words must be a list of non-empty strings "
                             "(product names a line break never cuts)")
        highlights = _highlight_words(block)
        if highlights and highlight_color is None:
            raise SystemExit(f"ERROR: block {block['text']!r} names highlight words but the styling has no "
                             '"highlight" colour (issue 187)')
        for word in highlights:
            if word not in text:
                raise SystemExit(f"ERROR: block {block['text']!r}: highlight word {word!r} is not in the block's text")
        if block.get("max_width"):
            try:
                text = "\n".join(wrap_cjk(text, font, int(W * block["max_width"]), draw, [*keep_words, *highlights], gap))
            except ProtectedWordTooWide as exc:
                raise SystemExit(f"ERROR: block {block['text']!r}: {exc}")
        cx, cy = block["at"][0] * W, block["at"][1] * H
        left_set = is_body and left  # "at" is the left edge and vertical centre of a left-set body block (issue 205)
        anchor, align = ("lm", "left") if left_set else ("mm", "center")
        if gap:
            gap_lines, (x0, y0, x1, y1) = _gap_layout(text, font, width, gap, cx, cy, draw, shadow["dx"] if shadow else 0)
        else:
            x0, y0, x1, y1 = draw.multiline_textbbox((cx, cy), text, font=font, stroke_width=width, anchor=anchor, align=align)
        if shadow:  # the box grows by the shadow offset on the side it falls
            x0, x1 = x0 + min(0, shadow["dx"]), x1 + max(0, shadow["dx"])
            y0, y1 = y0 + min(0, shadow["dy"]), y1 + max(0, shadow["dy"])
        mx, my = W * SAFE_MARGIN, H * SAFE_MARGIN
        if x0 < mx or y0 < my or x1 > W - mx or y1 > H - my:
            raise SystemExit(f"ERROR: block {block['text']!r} is drawn at ({x0:.0f},{y0:.0f})-({x1:.0f},{y1:.0f}), outside the "
                             f"safe margin ({mx:.0f}px left/right, {my:.0f}px top/bottom of {W}x{H}); correct the layout plan and set the words again")
        if highlights:
            if gap:
                _draw_gap_strips(draw, gap_lines, highlights, font, highlight_color)
            else:
                _draw_strips(draw, text, highlights, font, cx, cy, highlight_color, left=left_set)
            drawn.extend({"word": w, "block": block["text"], "color": highlight_style["color"]} for w in highlights)
        if gap:
            passes = ([(shadow["dx"], shadow["dy"], parse_color(shadow["color"]), parse_color(shadow["color"]))] if shadow else [])
            for dx, dy, ink, edge in passes + [(0, 0, fill, outline)]:
                for yc, parts in gap_lines:
                    for part, x in parts:
                        draw.text((x + dx, yc + dy), part, font=font, fill=ink, stroke_width=width, stroke_fill=edge, anchor="lm")
        else:
            if shadow:
                sc = parse_color(shadow["color"])
                draw.multiline_text((cx + shadow["dx"], cy + shadow["dy"]), text, font=font, fill=sc,
                                    stroke_width=width, stroke_fill=sc, anchor="mm", align="center")
            draw.multiline_text((cx, cy), text, font=font, fill=fill, stroke_width=width, stroke_fill=outline,
                                anchor=anchor, align=align)
        entry = {"text": block["text"], "level": level, "size": size, "at": block["at"]}
        box = [round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)]
        if is_body:
            entry["kind"] = "body"
            entry["align"] = body_align
            if left:
                entry["left_x"] = block["at"][0]
            entry["box"] = box
            mask = Image.new("L", (int(x1 + 1) - int(x0), int(y1 + 1) - int(y0)), 0)  # the letters alone, to find their pixels
            ImageDraw.Draw(mask).multiline_text((cx - int(x0), cy - int(y0)), text, font=font, fill=255, anchor=anchor, align=align)
            darkness.append((entry, (int(x0), int(y0), int(x1) + 1, int(y1) + 1), mask))
        else:
            headings.append({"text": block["text"], "box": box, "lines": len(gap_lines) if gap else text.count("\n") + 1})
        if is_title:
            entry["role"] = "title"
        used.append(entry)
    finished = img.convert("RGB")
    for entry, box, mask in darkness:
        entry["contrast"] = _contrast(finished, box, mask)
    record = {key: style.get(key) for key in STYLE_KEYS}
    if any(b.get("kind") == "body" for b in used):
        record["body"] = {"font_file": body["font_file"], "fill": body["fill"], "outline_width": 0, "shadow": None,
                          "align": body_align}
        for key in ("weight", "weight_reason"):
            if body.get(key):
                record["body"][key] = body[key]
        record["headings"] = headings
    record["blocks"] = used
    if drawn:
        record["highlights"] = drawn
    return finished, record


def compare_records(style: dict, records: dict[str, dict]) -> list[str]:
    """Differences between each card's record and the set's styling. Only the size may differ between
    levels, and each level's size must be the set's size for that level."""
    problems = []
    for name, record in records.items():
        for key in STYLE_KEYS:
            if _norm(record.get(key)) != _norm(style.get(key)):
                problems.append(f"{name}: {key} is {record.get(key)!r}, the set's styling has {style.get(key)!r}")
        body = style.get("body")
        rec_body = record.get("body")
        if rec_body is not None:
            want = {"font_file": body["font_file"], "fill": body["fill"], "outline_width": 0, "shadow": None} if body else None
            if want is None:
                problems.append(f"{name}: body text is set but the set's styling has no body style")
            else:
                for key, value in want.items():
                    if _norm(rec_body.get(key)) != _norm(value):
                        problems.append(f"{name}: body {key} is {rec_body.get(key)!r}, the body style has {value!r}")
        for block in record.get("blocks", []):
            level, size = block.get("level"), block.get("size")
            if block.get("kind") == "body":
                if not body or level != BODY_LEVEL:
                    problems.append(f"{name}: body block at level {level!r} uses title styling or a level other than {BODY_LEVEL!r}")
                elif size != body.get("size"):
                    problems.append(f"{name}: body text is size {size}, the set has one body size, {body.get('size')}")
            elif block.get("role") == "title" and style.get("title_size") is not None:
                if size != style["title_size"]:
                    problems.append(f"{name}: title {block.get('text')!r} is size {size}, title_size is {style['title_size']}")
            elif level not in style["sizes"]:
                problems.append(f"{name}: title level {level!r} is not in the set's styling")
            elif size != style["sizes"][level]:
                problems.append(f"{name}: {level} is size {size}, the set's styling has {style['sizes'][level]}")
    return problems + compare_body(style, records)


def body_weight(body_style: dict | None) -> str | None:
    """The body face's weight: the styling's "weight", else the one its font file name ends in ("...-Light.ttf"), else None.
    shortcut: names only; a face whose file name carries no weight word must say it in "weight"."""
    body_style = body_style or {}
    if body_style.get("weight"):
        return str(body_style["weight"])
    found = _WEIGHT_IN_FILE_NAME.search(Path(str(body_style.get("font_file", ""))).stem)
    return found.group(1) if found else None


def compare_body(style: dict, records: dict[str, dict]) -> list[str]:
    """Issue 205: what the body text of each card must look like, from the card's record. Each failure names the card
    (the record file) and the block."""
    problems = []
    left_edges: list[tuple[str, str, float]] = []
    for name, record in records.items():
        body_style = record.get("body") or style.get("body") or {}
        blocks = record.get("blocks", [])
        weight = body_weight(body_style)
        has_body = any(b.get("kind") == "body" for b in blocks)
        if has_body and weight and re.sub(r"[\s_-]", "", weight).lower() in LIGHT_WEIGHTS \
                and not str(body_style.get("weight_reason") or "").strip():
            problems.append(f"{name}: body weight is {weight!r}, lighter than Regular, and the styling gives no "
                            f'"weight_reason"; Regular or heavier is the floor (proposal, issue 205)')
        for block in blocks:
            if block.get("kind") != "body":
                continue
            label, text = f"{name}: body block {block.get('text')!r}", block.get("text")
            if block.get("align") != "left":
                problems.append(f"{label} is set {'centred' if block.get('align') in (None, 'center') else block.get('align')}, "
                                f"not on a left edge; body groups share one left edge (issue 126, issue 205)")
            elif block.get("left_x") is not None:
                left_edges.append((name, text, float(block["left_x"])))
            contrast = block.get("contrast")
            if contrast is None:
                problems.append(f"{label} has no measured darkness in its record; set it again (issue 205)")
            elif contrast < CONTRAST_MIN:
                problems.append(f"{label} reads at {contrast}:1 against what is behind it, under {CONTRAST_MIN}:1; the "
                                f"letters are too thin or too light for the photo (proposal, issue 205)")
        problems.extend(_gap_problems(name, record))
    if left_edges:
        edge = max(left_edges, key=lambda e: sum(abs(e[2] - o[2]) <= LEFT_EDGE_TOLERANCE for o in left_edges))[2]
        for name, text, x in left_edges:
            if abs(x - edge) > LEFT_EDGE_TOLERANCE:
                problems.append(f"{name}: body block {text!r} starts at left edge {x}, the set's left edge is {edge}; "
                                f"all body blocks of a set share one left edge (issue 142, issue 205)")
    return problems


def _gap_problems(name: str, record: dict) -> list[str]:
    """The space between a heading and the body block right under it, in heading heights (one line of the heading):
    at least GAP_MIN (issue 142), at most GAP_MAX (proposal, issue 205). The block above is the nearest one by its middle."""
    problems = []
    boxes = [("heading", h["text"], h["box"], max(1, h.get("lines", 1))) for h in record.get("headings", []) if h.get("box")]
    boxes += [("body", b["text"], b["box"], 1) for b in record.get("blocks", []) if b.get("kind") == "body" and b.get("box")]
    for kind, text, box, _ in boxes:
        if kind != "body":
            continue
        middle = (box[1] + box[3]) / 2
        above = [b for b in boxes if (b[2][1] + b[2][3]) / 2 < middle and b[2] is not box]
        if not above:
            continue
        nearest = max(above, key=lambda b: b[2][3])
        if nearest[0] != "heading":
            continue  # a body block under another body block of the same group: no heading gap to measure
        height = (nearest[2][3] - nearest[2][1]) / nearest[3]
        gap = (box[1] - nearest[2][3]) / height
        label = f"{name}: body block {text!r} sits {gap:.2f} heading heights under the heading {nearest[1]!r}"
        if gap < GAP_MIN:
            problems.append(f"{label}, under the minimum of {GAP_MIN:g} (issue 142)")
        elif gap > GAP_MAX:
            problems.append(f"{label}, over the maximum of {GAP_MAX:g} (proposal, issue 205)")
    return problems


def _card_of(plan: dict, record_path: str):
    """The plan key a record file belongs to: its name without extension, or that name up to a -, _ or . (issue 187)."""
    stem = Path(record_path).stem
    return next((key for key in plan if stem == key or stem.startswith((key + "-", key + "_", key + "."))), None)


def compare_highlights(style: dict, plan: dict, records: dict[str, dict]) -> list[str]:
    """The plan's highlight words per card against what each card's record says was drawn (issue 187)."""
    color = (style.get("highlight") or {}).get("color")
    ink = (style.get("body") or {}).get("fill")
    by_card: dict[str, list[dict]] = {}
    set_blocks: dict[str, list[tuple[dict, object]]] = {}
    for path, record in records.items():
        card = _card_of(plan, path)
        if card is not None:
            by_card.setdefault(card, []).extend(record.get("highlights", []))
            set_blocks.setdefault(card, []).extend((b, record.get("fill")) for b in record.get("blocks", []))
    given = {card for card in map(lambda p: _card_of(plan, p), records) if card is not None}
    problems = []
    for card, words in plan.items():
        if not words:
            continue
        if color is None:
            problems.append(f"{card}: the plan names highlights {words!r} but the set's styling has no highlight colour")
        if card not in given:
            problems.append(f"{card}: the plan names highlights {words!r} but no record for this card was given")
            continue
        for word in words:
            made = [h for h in by_card.get(card, []) if h.get("word") == word]
            recoloured = [fill for block, fill in set_blocks.get(card, [])
                          if block.get("kind") != "body" and word in block.get("text", "")
                          and ink is not None and fill is not None and _norm(fill) != _norm(ink)]
            if made and recoloured:  # a bar does not excuse recoloured text (issue 190)
                problems.append(f"{card}: highlight {word!r} has its bar but its text is recoloured to {recoloured[0]!r}; "
                                f"a highlighted word keeps the body ink {ink!r}")
            if not made:
                if recoloured:
                    problems.append(f"{card}: highlight {word!r} is drawn by changing the text colour to {recoloured[0]!r}; "
                                    f"a highlight is a marker bar behind the words and the text keeps the body ink {ink!r}")
                else:
                    problems.append(f"{card}: planned highlight {word!r} is not recorded as drawn")
            elif color is not None and not any(_norm(h.get("color")) == _norm(color) for h in made):
                problems.append(f"{card}: highlight {word!r} is recorded in {made[0].get('color')!r}, "
                                f"the set's highlight colour is {color!r}")
    return problems


def _load_json(path: str):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def typed_main(args: argparse.Namespace) -> int:
    if not args.blocks or not args.input or not args.output:
        print("ERROR: --styling needs INPUT OUTPUT and --blocks", file=sys.stderr)
        return 2
    out, record = set_typed_words(Image.open(args.input), _load_json(args.styling), _load_json(args.blocks))
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    out.save(args.output)
    if args.record:
        Path(args.record).parent.mkdir(parents=True, exist_ok=True)
        Path(args.record).write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK: {args.output} ({out.size[0]}x{out.size[1]}, {len(record['blocks'])} block(s))")
    return 0


def check_main(styling_path: str, record_paths: list[str]) -> int:
    if not record_paths:
        print("ERROR: --check-records needs STYLING.json and at least one RECORD.json", file=sys.stderr)
        return 2
    problems = compare_records(_load_json(styling_path), {p: _load_json(p) for p in record_paths})
    for line in problems:
        print("FAIL", line)
    print("PASS" if not problems else f"{len(problems)} difference(s)")
    return 1 if problems else 0


def check_highlights_main(paths: list[str]) -> int:
    if len(paths) < 3:
        print("ERROR: --check-highlights needs STYLING.json, HIGHLIGHTS.json and at least one RECORD.json", file=sys.stderr)
        return 2
    problems = compare_highlights(_load_json(paths[0]), _load_json(paths[1]), {p: _load_json(p) for p in paths[2:]})
    for line in problems:
        print("FAIL", line)
    print("PASS" if not problems else f"{len(problems)} difference(s)")
    return 1 if problems else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("input", nargs="?")
    ap.add_argument("output", nargs="?")
    ap.add_argument("--text", default=None)
    ap.add_argument("--styling", default=None, help="typed-font set: the stored styling file")
    ap.add_argument("--blocks", default=None, help="typed-font set: this card's text blocks")
    ap.add_argument("--record", default=None, help="typed-font set: where to write this card's record")
    ap.add_argument("--check-records", nargs="+", metavar=("STYLING", "RECORD"), default=None,
                    help="compare cards' records with the set's styling")
    ap.add_argument("--check-highlights", nargs="+", metavar=("STYLING", "HIGHLIGHTS"), default=None,
                    help="compare the plan's highlight words with each card's record")
    ap.add_argument("--position", choices=("top", "center", "bottom"),
                    default="bottom")
    ap.add_argument("--font", default=None)
    ap.add_argument("--size", type=int, default=72)
    ap.add_argument("--color", default="#FFFFFF")
    ap.add_argument("--bg", default="#000000AA",
                    help="backdrop color w/ alpha; empty to disable")
    ap.add_argument("--fit", default="3:4",
                    help="target aspect ratio, e.g. 3:4; empty to skip")
    ap.add_argument("--padding", type=int, default=48)
    args = ap.parse_args()
    if args.check_records:
        return check_main(args.check_records[0], args.check_records[1:])
    if args.check_highlights:
        return check_highlights_main(args.check_highlights)
    if args.styling:
        return typed_main(args)
    if args.text is None or not args.input or not args.output:
        ap.error("INPUT, OUTPUT and --text are required")

    src = Image.open(args.input).convert("RGBA")
    src = fit_aspect(src, args.fit)
    W, H = src.size

    overlay = Image.new("RGBA", src.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = load_font(args.font, args.size)

    max_w = W - 2 * args.padding
    lines = wrap_cjk(args.text, font, max_w, draw)
    line_h = args.size + 12
    block_h = line_h * len(lines)

    if args.position == "top":
        y0 = args.padding
    elif args.position == "center":
        y0 = (H - block_h) // 2
    else:
        y0 = H - block_h - args.padding

    if args.bg:
        bg = parse_color(args.bg)
        draw.rectangle(
            (args.padding // 2, y0 - 24,
             W - args.padding // 2, y0 + block_h + 24),
            fill=bg,
        )

    color = parse_color(args.color)
    for i, line in enumerate(lines):
        w = draw.textlength(line, font=font)
        x = (W - w) / 2
        draw.text((x, y0 + i * line_h), line, font=font, fill=color)

    out = Image.alpha_composite(src, overlay).convert("RGB")
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    out.save(args.output, quality=92)
    print(f"OK: {args.output} ({W}x{H}, {len(lines)} line(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
