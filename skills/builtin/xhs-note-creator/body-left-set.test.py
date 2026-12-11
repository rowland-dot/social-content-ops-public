"""Red/green check for issue 205: typed body text on photo-scene cards is set on one left edge, at a weight and darkness
that read against the photo, close enough under its heading, and the delivery check (`--check-records`) fails cards that
break any of it. Every picture here is generated; no model draws anything.

Run: python skills/builtin/xhs-note-creator/body-left-set.test.py   (exit 0 = pass). It drives scripts/text_on_image.py
through its command line, like typed-text.test.py. Set TEXT_ON_IMAGE_SCRIPT to run it against another copy of the script
(how the red run against the code as it was before the change is made).

Seams (the issue's "Agreed seams"):
  1. the setter: a left-set body block puts every wrapped line at one x, with highlight bars under the right words;
  2. the card record: align, left_x, box and measured darkness of each body block, the heading boxes;
  3. --check-records: centred body, two left edges, a body face lighter than Regular with no reason, darkness under 4.5,
     and a gap under 1 or over 1.5 heading heights each fail; the set that does none of these passes.
The weight floor (Regular), the 4.5:1 darkness level and the 1.5 heading-height ceiling are proposals (issue 205).
"""

import json
import os
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

from PIL import Image

warnings.simplefilter("ignore")

HERE = Path(__file__).resolve().parent
SCRIPT = Path(os.environ.get("TEXT_ON_IMAGE_SCRIPT") or HERE / "scripts" / "text_on_image.py")

PALE = (240, 236, 228)      # a pale curtain, like December post 01 card 2
DARKER = (190, 185, 178)    # a darker part of the photo
STRIP = (159, 214, 206)     # #9FD6CE
INK = "#1F1F1F"             # the near-black body ink of December post 01
TITLE = "放卧室这样用"
BODY = "天然精油每天用一点点就够了真的"
CHARS = sorted(set(TITLE + BODY + "冷门在哪儿"))

work = Path(tempfile.mkdtemp(prefix="body-left-"))
results = {}


def make_font(name, stroke):
    """A synthetic face where every character is a square frame; `stroke` is the frame's line width in 1/1000 em.
    5 is a hairline (what a Light face looks like in the drawn strokes), 150 is heavy. Ink starts 0.1 em in from the origin."""
    try:
        from fontTools.fontBuilder import FontBuilder
        from fontTools.pens.ttGlyphPen import TTGlyphPen
    except ImportError:
        return None
    names = [".notdef"] + [f"c{ord(c)}" for c in CHARS]
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap({ord(c): f"c{ord(c)}" for c in CHARS})
    glyphs, metrics = {}, {}
    for glyph in names:
        pen = TTGlyphPen(None)
        if glyph != ".notdef":
            pen.moveTo((100, 0)); pen.lineTo((100, 700)); pen.lineTo((800, 700)); pen.lineTo((800, 0)); pen.closePath()
            s = stroke
            pen.moveTo((100 + s, s)); pen.lineTo((800 - s, s)); pen.lineTo((800 - s, 700 - s)); pen.lineTo((100 + s, 700 - s))
            pen.closePath()
        glyphs[glyph], metrics[glyph] = pen.glyph(), (900, 100)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": name, "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200)
    fb.setupPost()
    path = work / f"{name}.ttf"
    fb.save(str(path))
    return path


HEAVY = make_font("Heavy", 150)
HAIRLINE = make_font("Hairline", 5)
if HEAVY is None:
    print("FAIL fontTools is not installed here; these tests need it to build their test faces")
    sys.exit(1)


def write_json(name, data):
    path = work / name
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def styling(body=None, **changes):
    base = {"font_file": HEAVY.as_posix(), "fill": "#FFFFFF", "outline_width": 0, "outline_color": "#B08050",
            "shadow": None, "sizes": {"main title": 60}, "body": {"font_file": HEAVY.as_posix(), "fill": INK, "size": 40,
                                                                  "weight": "Regular"}}
    base.update(changes)
    if body is not None:
        base["body"] = {**base["body"], **body}
    return base


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, timeout=120,
                          encoding="utf-8", errors="replace")


def set_card(card, style, blocks, bg=PALE, size=(600, 800)):
    """Set blocks on a plain background; return (process, output path, record path)."""
    source = work / f"{card}-in.png"
    Image.new("RGB", size, bg).save(source)
    out, record = work / f"{card}-out.png", work / f"{card}-record.json"
    proc = run(source, out, "--styling", write_json(f"{card}-style.json", style),
               "--blocks", write_json(f"{card}-blocks.json", blocks), "--record", record)
    return proc, out, record


def read_record(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def check_records(style, *records):
    return run("--check-records", write_json("check-style.json", style), *records)


def body_block(x, y, text=BODY, **extra):
    return {"text": text, "level": "body", "at": [x, y], "max_width": 0.4, **extra}


def line_starts(path, bg=PALE):
    """The leftmost inked column of each line of text (rows of ink separated by blank rows)."""
    img = Image.open(path).convert("RGB")
    w, h = img.size
    data = img.load()
    starts, current = [], None
    for y in range(h):
        row = [x for x in range(w) if data[x, y] != bg]
        if row:
            current = min(row) if current is None else min(current, min(row))
        elif current is not None:
            starts.append(current)
            current = None
    return starts


def test(fn):
    try:
        fn()
    except AssertionError as exc:
        results[fn.__name__] = str(exc)
    except Exception as exc:  # a crash is a failure too, named as one
        results[fn.__name__] = f"{type(exc).__name__}: {exc}"
    return fn


@test
def test_left_set_body_puts_every_wrapped_line_on_one_left_edge():
    proc, out, record = set_card("left", styling(), [body_block(0.1, 0.5)])
    assert proc.returncode == 0, f"a left-set body block was not set: {proc.stderr.strip()[-300:]}"
    starts = line_starts(out)
    assert len(starts) >= 3, f"the body did not wrap to three lines: {starts}"
    want = 0.1 * 600 + 0.1 * 40  # the left edge plus the face's own 0.1 em left bearing
    assert all(abs(s - want) <= 1 for s in starts), f"the lines do not all start at x {want:.0f}: {starts}"
    assert min(starts) >= 600 * 0.05, f"a line starts inside the 5% safe margin: {starts}"


@test
def test_left_set_body_is_still_refused_outside_the_safe_margin():
    proc, out, _ = set_card("left-margin", styling(), [body_block(0.02, 0.5)])
    assert proc.returncode != 0 and not out.exists() and "margin" in proc.stderr.lower(), \
        f"a left edge at 2% of the width was not refused for the safe margin: {proc.stderr.strip()[-300:]}"


@test
def test_left_set_body_draws_highlight_bars_under_the_word_from_the_left_edge():
    style = styling(highlight={"color": "#9FD6CE"})
    proc, out, _ = set_card("left-bar", style, [body_block(0.1, 0.5, highlight=["天然精油"])])
    assert proc.returncode == 0, f"a left-set body block with a highlight was not set: {proc.stderr.strip()[-300:]}"
    img = Image.open(out).convert("RGB")
    data = img.load()
    bar = [(x, y) for y in range(img.size[1]) for x in range(img.size[0]) if data[x, y] == STRIP]
    assert bar, "no highlight bar was drawn"
    x0 = min(x for x, _ in bar)
    left = 0.1 * 600
    assert left - 12 <= x0 < left, f"the bar starts at x {x0}, not just left of the left edge {left:.0f}"


@test
def test_record_holds_alignment_left_edge_box_darkness_and_heading_boxes():
    blocks = [{"text": TITLE, "level": "main title", "at": [0.5, 0.15]}, body_block(0.1, 0.6)]
    proc, _, record = set_card("rec", styling(), blocks)
    assert proc.returncode == 0, f"the card was not set: {proc.stderr.strip()[-300:]}"
    rec = read_record(record)
    entry = next(b for b in rec["blocks"] if b.get("kind") == "body")
    assert entry.get("align") == "left", f"the body block's align is {entry.get('align')!r}"
    assert entry.get("left_x") == 0.1, f"the body block's left_x is {entry.get('left_x')!r}"
    assert isinstance(entry.get("box"), list) and len(entry["box"]) == 4, f"the body block's box is {entry.get('box')!r}"
    assert isinstance(entry.get("contrast"), (int, float)) and entry["contrast"] > 4.5, \
        f"the body block's measured darkness is {entry.get('contrast')!r}"
    heads = rec.get("headings") or []
    assert [h.get("text") for h in heads] == [TITLE] and len(heads[0].get("box", [])) == 4, f"heading boxes: {heads}"


@test
def test_check_records_fails_a_centred_body_block_and_passes_it_set_left():
    blocks = [body_block(0.5, 0.5, text="天然精油每天用", max_width=0.6)]
    _, _, centred = set_card("centred", styling(body={"align": "center"}), blocks)
    bad = check_records(styling(body={"align": "center"}), centred)
    assert bad.returncode == 1 and "centred" in bad.stdout.lower() and "天然精油每天用" in bad.stdout \
        and "centred-record.json" in bad.stdout, f"a centred body block did not fail naming card and block: {bad.stdout.strip()[-300:]}"
    _, _, left = set_card("centred-fixed", styling(), [body_block(0.1, 0.5, text="天然精油每天用", max_width=0.6)])
    good = check_records(styling(), left)
    assert good.returncode == 0, f"the same set, left-set, failed: {good.stdout.strip()[-300:]}"


@test
def test_check_records_fails_body_groups_with_two_left_edges():
    style = styling()
    _, _, one = set_card("edge-one", style, [body_block(0.1, 0.5)])
    _, _, two = set_card("edge-two", style, [body_block(0.14, 0.5)])
    bad = check_records(style, one, two)
    assert bad.returncode == 1 and "left edge" in bad.stdout and "edge-two-record.json" in bad.stdout, \
        f"two different left edges did not fail naming the card: {bad.stdout.strip()[-300:]}"
    _, _, same = set_card("edge-same", style, [body_block(0.1, 0.3)])
    good = check_records(style, one, same)
    assert good.returncode == 0, f"two cards on the same left edge failed: {good.stdout.strip()[-300:]}"


@test
def test_check_records_fails_a_light_body_with_no_reason_and_passes_regular():
    light = styling(body={"weight": "Light"})
    _, _, rec = set_card("light", light, [body_block(0.1, 0.5)])
    bad = check_records(light, rec)
    assert bad.returncode == 1 and "Light" in bad.stdout and "light-record.json" in bad.stdout, \
        f"a Light body face with no reason did not fail naming the card: {bad.stdout.strip()[-300:]}"
    reasoned = styling(body={"weight": "Light", "weight_reason": "the brand's thin serif pairs with the heading"})
    _, _, rec2 = set_card("light-reason", reasoned, [body_block(0.1, 0.5)])
    ok = check_records(reasoned, rec2)
    assert ok.returncode == 0, f"a Light body face with a stated reason failed: {ok.stdout.strip()[-300:]}"
    regular = styling(body={"weight": "Regular"})
    _, _, rec3 = set_card("regular", regular, [body_block(0.1, 0.5)])
    assert check_records(regular, rec3).returncode == 0, "a Regular body face failed"


@test
def test_check_records_fails_a_light_near_black_body_on_pale_and_passes_heavier_on_a_darker_area():
    thin = styling(body={"font_file": HAIRLINE.as_posix(), "weight": "Light", "weight_reason": "test: weight is not the subject"})
    assert thin["body"]["fill"] == INK
    _, _, pale = set_card("dark-pale", thin, [body_block(0.1, 0.5)], bg=PALE)
    bad = check_records(thin, pale)
    assert bad.returncode == 1 and "4.5" in bad.stdout and "dark-pale-record.json" in bad.stdout, \
        f"a Light #1F1F1F body on a pale background did not fail the darkness check: {bad.stdout.strip()[-300:]}"
    heavy = styling(body={"weight": "Regular"})
    _, _, darker = set_card("dark-ok", heavy, [body_block(0.1, 0.5)], bg=DARKER)
    ok = check_records(heavy, darker)
    assert ok.returncode == 0, f"the same text at Regular or heavier on a darker area failed: {ok.stdout.strip()[-300:]}"


def _gap_card(card, gap_in_heading_heights):
    """A heading and a body block with the given gap between them, in heading heights (one line of the heading)."""
    style = styling()
    heading = {"text": TITLE, "level": "main title", "at": [0.5, 0.2]}
    _, _, trial = set_card(f"{card}-trial", style, [heading, body_block(0.1, 0.6)])
    rec = read_record(trial)
    assert rec.get("headings"), f"the card's record holds no heading boxes for the gap check: {sorted(rec)}"
    hx0, hy0, hx1, hy1 = rec["headings"][0]["box"]
    height = (hy1 - hy0) / rec["headings"][0]["lines"]
    bx0, by0, bx1, by1 = next(b for b in rec["blocks"] if b.get("kind") == "body")["box"]
    centre = hy1 + gap_in_heading_heights * height + (by1 - by0) / 2
    proc, _, record = set_card(card, style, [heading, body_block(0.1, centre / 800)])
    assert proc.returncode == 0, f"the card with a {gap_in_heading_heights} heading-height gap was not set: {proc.stderr.strip()[-200:]}"
    return style, record


@test
def test_check_records_fails_a_gap_over_1_5_heading_heights():
    style, record = _gap_card("gap-wide", 2.0)
    bad = check_records(style, record)
    assert bad.returncode == 1 and "1.5" in bad.stdout and "gap-wide-record.json" in bad.stdout, \
        f"a gap of two heading heights did not fail: {bad.stdout.strip()[-300:]}"


@test
def test_check_records_passes_a_gap_from_1_to_1_5_heading_heights():
    style, record = _gap_card("gap-fine", 1.25)
    ok = check_records(style, record)
    assert ok.returncode == 0, f"a gap of 1.25 heading heights failed: {ok.stdout.strip()[-300:]}"


@test
def test_check_records_still_fails_a_gap_under_1_heading_height():
    style, record = _gap_card("gap-tight", 0.5)
    bad = check_records(style, record)
    assert bad.returncode == 1 and "gap-tight-record.json" in bad.stdout, \
        f"a gap of half a heading height did not fail: {bad.stdout.strip()[-300:]}"


for name in sorted(results):
    print("FAIL", name, "-", results[name])
total = sum(1 for n in list(globals()) if n.startswith("test_") and callable(globals()[n]))
print(f"{total - len(results)} of {total} passed")
print("PASS" if not results else f"{len(results)} failed")
sys.exit(1 if results else 0)
