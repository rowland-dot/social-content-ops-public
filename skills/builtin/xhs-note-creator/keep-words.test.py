"""Red/green check for issue 156, point 8 (the code half): the typed-lettering wrapper keeps a protected product name
on one line.

Run: python skills/builtin/xhs-note-creator/keep-words.test.py   (exit 0 = pass). tests/test_multi_product_post_lessons.py
runs this file, which is how CI collects it. A block in the blocks file may carry "keep_words": ["C+", ...] (the
short-video skill's subtitle_keep_words shape); the list comes from the post's plan, never from the brand's name.
"""
import importlib.util
import inspect
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "scripts" / "text_on_image.py"
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "skills" / "shared" / "scripts"))
from private_work import skill_backups_dir  # noqa: E402

BACKUP_SCRIPT = skill_backups_dir() / "xhs-note-creator" / "2026-11-30-issue-156" / "scripts" / "text_on_image.py"
FONTS = [Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"), Path("C:/Windows/Fonts/msyh.ttc"),
         Path("C:/Windows/Fonts/simhei.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")]
font_file = next((p for p in FONTS if p.is_file()), None)
if font_file is None:
    print("FAIL no usable font on this machine")
    sys.exit(1)

failures = []


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


module = load(SCRIPT, "text_on_image_keep_words")
font = ImageFont.truetype(str(font_file), 40)
probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
char_w = probe.textlength("燕", font=font)
accepts = "keep_words" in inspect.signature(module.wrap_cjk).parameters


def wrap(text, limit, keep=()):
    """Wrap with the protected words when the wrapper takes them; before the change it takes none, so the call is made
    without them and the assertions below fail on the behaviour (the name is split), not on an unknown argument."""
    kwargs = {"keep_words": list(keep)} if keep and accepts else {}
    return module.wrap_cjk(text, font, limit, probe, **kwargs)


def split_at(lines, word):
    """True when `word` is not wholly inside one line (a line break cut it)."""
    return not any(word in line for line in lines)


CASES = [
    ("C+", "新生儿到全家的C+系列修护乳，每天早晚各一次"),
    ("C+", "给宝宝挑C+身体乳要看成分"),
    ("燕麦蛋白", "每天一勺燕麦蛋白粉真的省心"),
    ("燕麦蛋白", "早餐加燕麦蛋白粉很稳"),
]
for word, text in CASES:
    unprotected_splits = False
    for steps in range(6, 30):  # widths from 3 to 14.5 characters
        limit = char_w * (steps / 2)
        if limit < probe.textlength(word, font=font):
            continue
        if split_at(wrap(text, limit), word):
            unprotected_splits = True
        lines = wrap(text, limit, [word])
        if "".join(lines) != text:
            failures.append(f"{word!r} protected at {limit:.0f}px: the lines {lines} do not join back to the text")
        if split_at(lines, word):
            failures.append(f"{word!r} is split by a line break at {limit:.0f}px: {lines}")
        if any(probe.textlength(line, font=font) > limit for line in lines):
            failures.append(f"{word!r} protected at {limit:.0f}px: a line is wider than the block: {lines}")
    if not unprotected_splits:
        failures.append(f"the case {text!r} never splits {word!r} without protection: the test cannot tell the fix apart")

# with no list given the output is the same as before the change (the backup copy of the script is the reference)
if BACKUP_SCRIPT.is_file():
    old = load(BACKUP_SCRIPT, "text_on_image_before")
    for text in [t for _, t in CASES] + ["第一行\n第二行文字", "35+早餐轻养｜吃饱到位，精神也稳稳在线"]:
        for steps in range(6, 30):
            limit = char_w * (steps / 2)
            if wrap(text, limit) != old.wrap_cjk(text, font, limit, probe):
                failures.append(f"with no keep_words {text!r} wraps differently from before at {limit:.0f}px")
                break

# a protected word wider than a whole line is reported, not split
LONG = "特别特别长的商品名称"
try:
    lines = wrap("这是一个" + LONG, char_w * 3.5, [LONG])
    failures.append(f"a protected word too wide for one line was not reported: {lines}")
except ValueError as exc:
    if LONG not in str(exc):
        failures.append(f"the too-wide report does not name the word: {exc}")

# a protected word the paragraph does not carry never stops the run, however wide it is (one plan list, many blocks)
try:
    wrap("给宝宝挑C+身体乳", char_w * 3.5, ["C+", LONG])
except ValueError as exc:
    failures.append(f"a too-wide protected word absent from the text stopped the wrap: {exc}")

# through the command line: a block with keep_words sets the words; a too-wide protected word fails the run
work = Path(tempfile.mkdtemp(prefix="keep-words-"))
Image.new("RGB", (400, 300), (200, 200, 200)).save(work / "in.png")
styling = {"font_file": font_file.as_posix(), "fill": "#FFFFFF", "outline_width": 3, "outline_color": "#B08050",
           "shadow": None, "sizes": {"main title": 40}}
(work / "style.json").write_text(json.dumps(styling), encoding="utf-8")


def run_blocks(blocks):
    (work / "blocks.json").write_text(json.dumps(blocks, ensure_ascii=False), encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPT), str(work / "in.png"), str(work / "out.png"), "--styling",
                           str(work / "style.json"), "--blocks", str(work / "blocks.json"), "--record",
                           str(work / "record.json")], capture_output=True, text=True, encoding="utf-8", timeout=120)


ok = run_blocks([{"text": "给宝宝挑C+身体乳", "level": "main title", "at": [0.5, 0.5], "max_width": 0.6,
                  "keep_words": ["C+"]}])
if ok.returncode != 0:
    failures.append(f"a block with keep_words did not set: {ok.stderr.strip()[-200:]}")
too_wide = run_blocks([{"text": "这是一个" + LONG, "level": "main title", "at": [0.5, 0.5], "max_width": 0.3,
                        "keep_words": [LONG]}])
if too_wide.returncode == 0 or LONG not in too_wide.stderr:
    failures.append("a protected word too wide for its block did not fail the run naming the word: "
                    f"exit {too_wide.returncode}, {too_wide.stderr.strip()[-200:]}")
bad = run_blocks([{"text": "C+", "level": "main title", "at": [0.5, 0.5], "keep_words": "C+"}])
if bad.returncode == 0:
    failures.append("keep_words that is not a list of non-empty strings was accepted")

# issue 199: a heading with a full-width space "　" keeps its protected name whole and gets a gap of 7% of the image's width
# (28 px on this 400-px-wide image), from the last ink of the part before it to the first ink of the part after it
gapped = run_blocks([{"text": "挑　C+身体乳", "level": "main title", "at": [0.5, 0.5], "max_width": 0.8, "keep_words": ["C+"]}])
if gapped.returncode != 0:
    failures.append(f"a heading with a gap and keep_words did not set: {gapped.stderr.strip()[-200:]}")
else:
    shot = Image.open(work / "out.png").convert("RGB")
    inked = [any(shot.getpixel((x, y)) != (200, 200, 200) for y in range(shot.size[1])) for x in range(shot.size[0])]
    first, last = inked.index(True), len(inked) - 1 - inked[::-1].index(True)
    runs, run = [], 0
    for x in range(first, last + 1):
        if inked[x]:
            runs.append(run)
            run = 0
        else:
            run += 1
    if abs(max(runs) - 28) > 2:
        failures.append(f"the gap in a heading with keep_words is {max(runs)} px, not 28 px (7% of 400, ±2)")

for line in failures:
    print("FAIL", line)
print("PASS" if not failures else f"{len(failures)} failed")
sys.exit(1 if failures else 0)
