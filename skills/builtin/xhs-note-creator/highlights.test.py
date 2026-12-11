"""Red/green check for issue 187: the typed-lettering script draws a set's planned key-word highlights and a set check
stops a card whose planned highlights are not recorded as drawn.

Run: python skills/builtin/xhs-note-creator/highlights.test.py   (exit 0 = pass). tests/test_xhs_reference_visual_skill.py
runs this file, which is how CI collects it. Plain images made here, no model.

Seams (the issue's "Agreed seams"): the blocks file ("highlight" per block, "strip_only" entries for hand-drawn
lettering), the styling's "highlight" colour, the card record's "highlights" list, and the --check-highlights mode.
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageFont

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "scripts" / "text_on_image.py"
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "skills" / "shared" / "scripts"))
from private_work import skill_backups_dir  # noqa: E402

BACKUP_SCRIPT = skill_backups_dir() / "xhs-note-creator" / "2026-11-30-issue-187" / "scripts" / "text_on_image.py"
FONTS = [Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"), Path("C:/Windows/Fonts/msyh.ttc"),
         Path("C:/Windows/Fonts/simhei.ttf")]
font_file = next((p for p in FONTS if p.is_file()), None)
if font_file is None:
    print("FAIL no usable font on this machine")
    sys.exit(1)

COLOUR = "#9FD6CE"
RGB = (0x9F, 0xD6, 0xCE)
SIZE = 30
BODY_TEXT = "把底子养好，把日常营养补到位，素颜出门也有底气"
WORD = "素颜出门也有底气"
failures = []
work = Path(tempfile.mkdtemp(prefix="highlights-"))


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_json(name, data):
    path = work / name
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def styling(highlight=True):
    data = {"font_file": font_file.as_posix(), "fill": "#FFFFFF", "outline_width": 2, "outline_color": "#B08050",
            "shadow": None, "sizes": {"main title": 40},
            "body": {"font_file": font_file.as_posix(), "fill": "#333333", "size": SIZE,
                     "align": "center"}}  # issue 205: body text is left-set by default; these checks pin the centred strips
    if highlight:
        data["highlight"] = {"color": COLOUR}
    return write_json("style.json" if highlight else "style-plain.json", data)


def run(blocks, size=(1000, 400), style=None, image=None, script=SCRIPT):
    src = image or work / "in.png"
    if image is None:
        Image.new("RGB", size, (200, 200, 200)).save(src)
    out = work / "out.png"
    rec = work / "record.json"
    rec.unlink(missing_ok=True)
    result = subprocess.run([sys.executable, str(script), str(src), str(out), "--styling", str(style or styling()),
                             "--blocks", str(write_json("blocks.json", blocks)), "--record", str(rec)],
                            capture_output=True, text=True, encoding="utf-8", timeout=120)
    record = json.loads(rec.read_text(encoding="utf-8")) if rec.is_file() else None
    return result, record, out


def strip_pixels(path):
    img = Image.open(path).convert("RGB")
    w, h = img.size
    return [(x, y) for y in range(h) for x in range(w) if img.getpixel((x, y)) == RGB]


font = ImageFont.truetype(str(font_file), SIZE)

# 1. a body block with a highlight: strip colour behind those characters only, the record lists word and colour
result, record, out = run([{"text": BODY_TEXT, "level": "body", "at": [0.5, 0.5], "highlight": [WORD]}])
if result.returncode != 0:
    failures.append(f"a body block with a highlight did not set: {result.stderr.strip()[-200:]}")
pixels = strip_pixels(out)
if not pixels:
    failures.append(f"no pixel of {COLOUR} was drawn behind {WORD!r}")
else:
    total = font.getlength(BODY_TEXT)
    left = 500 - total / 2
    start = left + font.getlength(BODY_TEXT[:BODY_TEXT.index(WORD)])
    end = start + font.getlength(WORD)
    xs = [x for x, _ in pixels]
    if min(xs) < start - 8 or max(xs) > end + 8:
        failures.append(f"strip pixels span x {min(xs)}-{max(xs)}, the word sits at {start:.0f}-{end:.0f}")
    if max(xs) - min(xs) < (end - start) * 0.8:
        failures.append(f"the strip covers x {min(xs)}-{max(xs)}, narrower than the word at {start:.0f}-{end:.0f}")
want = [{"word": WORD, "block": BODY_TEXT, "color": COLOUR}]
if record is None or record.get("highlights") != want:
    failures.append(f"the record lists {None if record is None else record.get('highlights')!r}, wanted {want!r}")

# 2. a phrase that an unprotected wrap would split stays on one line, and is highlighted
PHRASE_TEXT = "40+真正需要关注的，是胶原和蛋白的双重营养支持。"
PHRASE = "双重营养支持"
module = load(SCRIPT, "text_on_image_highlights")
from PIL import ImageDraw  # noqa: E402
probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
fraction = None
for step in range(40, 90):
    width = step / 100
    lines = module.wrap_cjk(PHRASE_TEXT, font, int(1000 * width), probe)
    if not any(PHRASE in line for line in lines) and font.getlength(PHRASE) <= 1000 * width:
        fraction = width
        break
if fraction is None:
    failures.append("no block width splits the phrase without protection: the test cannot tell the fix apart")
else:
    result, record, out = run([{"text": PHRASE_TEXT, "level": "body", "at": [0.5, 0.5], "max_width": fraction,
                                "highlight": [PHRASE]}])
    pixels = strip_pixels(out)
    if result.returncode != 0 or not pixels:
        failures.append(f"the phrase was not highlighted: exit {result.returncode}, {result.stderr.strip()[-200:]}")
    else:
        ys = [y for _, y in pixels]
        if max(ys) - min(ys) > SIZE * 1.5:
            failures.append(f"the highlight of {PHRASE!r} spans y {min(ys)}-{max(ys)}: the phrase was split over lines")

# 3. a word the block does not carry stops the run, naming it
result, _, _ = run([{"text": BODY_TEXT, "level": "body", "at": [0.5, 0.5], "highlight": ["不在这里的词"]}])
if result.returncode == 0 or "不在这里的词" not in result.stderr:
    failures.append(f"a highlight word absent from its block did not stop the run naming it: exit {result.returncode}, "
                    f"{result.stderr.strip()[-200:]}")

# 4. a block with highlights while the styling has no highlight colour stops the run
result, _, _ = run([{"text": BODY_TEXT, "level": "body", "at": [0.5, 0.5], "highlight": [WORD]}], style=styling(False))
if result.returncode == 0 or "highlight" not in result.stderr:
    failures.append(f"highlights with no styling colour did not stop the run: exit {result.returncode}")

# 5. strip-only for hand-drawn lettering: the letters' pixels are unchanged, the word is recorded
LETTER = (20, 20, 20)
hand = Image.new("RGB", (1000, 400), (200, 200, 200))
for x in range(450, 470):  # stand-ins for hand-drawn strokes
    for y in range(180, 230):
        hand.putpixel((x, y), LETTER)
hand_path = work / "hand.png"
hand.save(hand_path)
entry = {"strip_only": "约 60g", "box": [0.4, 0.4, 0.6, 0.6], "letter_color": "#141414", "tolerance": 30}
result, record, out = run([entry], image=hand_path)
if result.returncode != 0:
    failures.append(f"a strip-only highlight did not run: {result.stderr.strip()[-200:]}")
else:
    after = Image.open(out).convert("RGB")
    moved = [(x, y) for x in range(450, 470) for y in range(180, 230) if after.getpixel((x, y)) != LETTER]
    if moved:
        failures.append(f"{len(moved)} hand-drawn letter pixels changed under the strip")
    if not strip_pixels(out):
        failures.append("the strip-only highlight drew no strip")
    want = [{"word": "约 60g", "block": "hand-drawn", "color": COLOUR}]
    if record is None or record.get("highlights") != want:
        failures.append(f"the strip-only record is {None if record is None else record.get('highlights')!r}, wanted {want!r}")

# 6. the check
styling_path = styling()
plan = write_json("highlights.json", {"card3": ["约 60g", WORD]})


def record_file(name, drawn):
    return write_json(name, {"blocks": [], "highlights": [{"word": w, "block": "hand-drawn", "color": c} for w, c in drawn]})


def check(*records, plan_path=plan, style_path=styling_path):
    return subprocess.run([sys.executable, str(SCRIPT), "--check-highlights", str(style_path), str(plan_path),
                           *map(str, records)], capture_output=True, text=True, encoding="utf-8", timeout=60)


one = check(record_file("card3.json", [(WORD, COLOUR)]))
if one.returncode != 1 or "约 60g" not in one.stdout or "card3" not in one.stdout:
    failures.append(f"the check did not fail naming card and word with one of two recorded: exit {one.returncode}, {one.stdout!r}")
both = check(record_file("card3.json", [("约 60g", COLOUR), (WORD, COLOUR.lower())]))
if both.returncode != 0:
    failures.append(f"the check failed with both words recorded in {COLOUR}: {both.stdout!r}")
other = check(record_file("card3.json", [("约 60g", "#FFFF00"), (WORD, COLOUR)]))
if other.returncode != 1 or "约 60g" not in other.stdout:
    failures.append(f"the check did not fail a word recorded in another colour: exit {other.returncode}, {other.stdout!r}")
free = check(record_file("card4.json", []), plan_path=write_json("p4.json", {"card4": []}))
if free.returncode != 0:
    failures.append(f"a card the plan gives no highlights failed: {free.stdout!r}")
missing = check(record_file("card4.json", []), plan_path=write_json("p2.json", {"card3": ["约 60g"]}))
if missing.returncode != 1 or "card3" not in missing.stdout:
    failures.append(f"a planned card with no record did not fail naming the card: {missing.stdout!r}")
nocolour = check(record_file("card3.json", [("约 60g", COLOUR), (WORD, COLOUR)]), style_path=styling(False))
if nocolour.returncode != 1:
    failures.append(f"the check passed although the plan names highlights and the styling has no colour: {nocolour.stdout!r}")

# 7. a hand-drawn-title set (typed body text): a real record from a run is checked, the check runs and reports
result, record, _ = run([{"text": BODY_TEXT, "level": "body", "at": [0.5, 0.5], "highlight": [WORD]}])
real = write_json("card5-record.json", record or {})
hd = check(real, plan_path=write_json("p5.json", {"card5": [WORD]}))
if hd.returncode != 0 or "PASS" not in hd.stdout:
    failures.append(f"the check did not pass a real record of a typed-body set: exit {hd.returncode}, {hd.stdout!r}")
hd_fail = check(real, plan_path=write_json("p6.json", {"card5": [WORD, "约 60g"]}))
if hd_fail.returncode != 1:
    failures.append("the check did not report a planned word missing from a real record")

# 8. no highlight fields: the image and record are as before (the backup copy of the script is the reference)
plain_blocks = [{"text": "给宝宝挑C+身体乳", "level": "main title", "at": [0.5, 0.3]},
                {"text": BODY_TEXT, "level": "body", "at": [0.5, 0.6]}]
new_result, new_record, new_out = run(plain_blocks, style=styling(False))
if new_record is not None and "highlights" in new_record:
    failures.append("a card with no highlights carries a highlights key in its record")
if BACKUP_SCRIPT.is_file():
    new_bytes = new_out.read_bytes()
    old_result, old_record, old_out = run(plain_blocks, style=styling(False), script=BACKUP_SCRIPT)
    # issue 205 added keys to the record (alignment, boxes, darkness, headings); the rest of the record is compared as before
    if new_record:
        new_record.pop("headings", None)
        (new_record.get("body") or {}).pop("align", None)
        for block in new_record.get("blocks", []):
            for key in ("align", "box", "contrast", "left_x"):
                block.pop(key, None)
    if old_out.read_bytes() != new_bytes or old_record != new_record:
        failures.append("with no highlight fields the image or record differs from before the change")
else:
    failures.append(f"the backup copy of the script is missing at {BACKUP_SCRIPT}; the byte-for-byte check could not run")

# 9. issue 190: a highlight is a marker bar behind the words, never a font-colour change. A word in a title-level block set
# in teal with no bar fails the check; the same word in a body block with a bar passes.
TEAL = "#3A868B"
LABEL = "早餐"
LABEL_BLOCK = "早餐 蛋白粉加一勺"
label_plan = write_json("p190.json", {"card2": [LABEL]})
BODY_INK = "#333333"

teal = check(write_json("card2.json", {"fill": TEAL, "blocks": [{"text": LABEL_BLOCK, "level": "main title"}]}),
             plan_path=label_plan)
if teal.returncode != 1 or LABEL not in teal.stdout or "marker bar" not in teal.stdout:
    failures.append(f"a block with {LABEL!r} drawn teal and no bar did not fail naming the word and the bar: "
                    f"exit {teal.returncode}, {teal.stdout!r}")
barred = check(write_json("card2.json", {"fill": TEAL, "body": {"fill": BODY_INK},
                                         "blocks": [{"text": LABEL_BLOCK, "level": "body", "kind": "body"}],
                                         "highlights": [{"word": LABEL, "block": LABEL_BLOCK, "color": COLOUR}]}),
               plan_path=label_plan)
if barred.returncode != 0:
    failures.append(f"{LABEL!r} with a {COLOUR} bar and body-ink text did not pass: {barred.stdout!r}")
# A bar behind the word does not excuse recoloured text: the words keep the body ink.
both = check(write_json("card2.json", {"fill": TEAL, "blocks": [{"text": LABEL_BLOCK, "level": "main title"}],
                                       "highlights": [{"word": LABEL, "block": LABEL_BLOCK, "color": COLOUR}]}),
             plan_path=label_plan)
if both.returncode != 1 or LABEL not in both.stdout or "body ink" not in both.stdout:
    failures.append(f"{LABEL!r} with a {COLOUR} bar but teal text did not fail naming the word and the body ink: "
                    f"exit {both.returncode}, {both.stdout!r}")

# issue 199: a heading with a full-width space "　" (a gap of 7% of the width) still gets its strip behind a planned word
# that sits inside one part; the strip is the same width as the word and stays off the gap
GAP_PX = 70  # 7% of this 1000-px-wide image
gap_result, gap_record, gap_out = run([{"text": "把底子养好　" + WORD, "level": "main title", "at": [0.5, 0.5], "highlight": [WORD]}])
if gap_result.returncode != 0 or not gap_record:
    failures.append(f"a heading with a gap and a highlight word did not set: {gap_result.stderr.strip()[-200:]}")
else:
    bar = strip_pixels(gap_out)
    xs = [x for x, _ in bar]
    word_width = ImageFont.truetype(str(font_file), 40).getlength(WORD)
    if not bar or abs((max(xs) - min(xs) + 1) - word_width) > 0.12 * word_width + 4:
        failures.append(f"the strip behind {WORD!r} in a heading with a gap is {max(xs) - min(xs) + 1 if bar else 0} px wide, "
                        f"the word is {word_width:.0f} px")
    shot = Image.open(gap_out).convert("RGB")
    left_ink = [x for x in range(min(xs)) for y in range(shot.size[1]) if shot.getpixel((x, y)) != (200, 200, 200)] if bar else []
    blank = min(xs) - max(left_ink) - 1 if left_ink else 0  # the strip begins 40 * 0.06 = 2.4 px before its word
    if abs(blank - (GAP_PX - 2.4)) > 3:
        failures.append(f"the blank gap before the highlighted word is {blank} px, not about {GAP_PX - 2.4:.0f} px (7% of the width less the strip's margin)")
    if [h["word"] for h in gap_record.get("highlights", [])] != [WORD]:
        failures.append(f"the record of a heading with a gap does not list {WORD!r} as drawn: {gap_record.get('highlights')}")

for line in failures:
    print("FAIL", line)
print("PASS" if not failures else f"{len(failures)} failed")
sys.exit(1 if failures else 0)
