"""Check for one body size per set and the set check file (issue 143), each card's size and placement-and-grip sections (issue 175), and the estimate rule for a missing real size (issue 204).

Run: python skills/builtin/xhs-reference-visual/set-rules.test.py   (exit 0 = pass). The cases are in
tests/test_photo_scene_set_rules.py (the record check, and no never-estimate wording) and tests/test_photo_scene_set_check.py (the
set page command refusing to build until set.md answers every item), which CI collects; this file sits beside the skill
because the edit guard for skill folders wants a check file here, and it runs those cases.

Failing case it guards against (2026-11-02): a set went to the owner with a different heading place on every card,
a six-fingered hand, the pack as the hero of several cards and body text in several sizes. The skill described a
side-by-side check in prose, but nothing made it run: the set page built as soon as every card had one image.

Failing case (2026-12-02, issue 204): two sets stopped to ask for a product's real size because the skill said never to
estimate it, a rule the owner never gave. The cases now require the skill folder to carry no stop-and-ask or
never-estimate wording for the size.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

# Issue 289: the whole-set checklist lives only in the set list (the content-session guide points here), and `## 如实`
# holds only what fails now. Expected words are literals; the fuller cases are in tests/test_photo_scene_set_rules.py.
REFS = Path(__file__).resolve().parent / "references"
set_page = (REFS / "photo-scene-set-page.md").read_text(encoding="utf-8")
check_order = (REFS / "photo-scene-check-order.md").read_text(encoding="utf-8")
for must, page in (("和标题分得开", set_page), ("整套不发给团队", set_page), ("只放现在不合格的", check_order), ("`## 说明`", check_order)):
    if must not in page:
        sys.exit(f"missing in the skill's pages: {must}")

# Issue 293 (and 301, both routes): the set keeps one corner, the benchtop, the background and every object; the old rule
# (change corner and benchtop on every card) is gone from every page, and the object comparison sits in the fixed section.
for page in sorted(REFS.glob("photo-scene-*.md")):
    body = page.read_text(encoding="utf-8")
    for old in ("每张换角落、台面、机位和主体，不换地方", "带水垢的水壶", "换角落"):  # issue 301: a realistic card keeps the corner too
        if old in body:
            sys.exit(f"wrong place wording in {page.name}: {old}")
setting = (REFS / "photo-scene-setting.md").read_text(encoding="utf-8")
for must in ("两条路线", "整套一个角落", "台面、背景和每样东西", "写实路线选定封面之后", "带刻度的水壶", "不受 issue 293 管"):
    if must not in setting:
        sys.exit(f"missing in photo-scene-setting.md: {must}")
for must in ("两张以上", "背景相同不算重复", "`## 如实`"):
    if must not in set_page:
        sys.exit(f"missing in photo-scene-set-page.md: {must}")

# Issue 296 (worded engine-neutral, issue 309): the drawing page says only the engine that drew a picture changes it (the fuller case is in tests/test_photo_scene_set_rules.py).
drawing = (REFS / "photo-scene-drawing.md").read_text(encoding="utf-8")
for must in ("只有画它的那个引擎能改", "让它重画", "issue 296"):
    if must not in drawing:
        sys.exit(f"missing in photo-scene-drawing.md: {must}")

# Issue 301: a later card starts from the earlier picture that carries its object (the fuller cases are in
# tests/test_photo_scene_set_rules.py); no page fails a card for looking like its starting picture's place and objects.
approvals = (REFS / "photo-scene-approvals.md").read_text(encoding="utf-8")
for must in ("--start-image", "不要求批准"):
    if must not in drawing + approvals:
        sys.exit(f"missing in the drawing and approvals pages: {must}")
if "不能看着像它的起点那张图" in approvals or "看着像它不合格" in check_order:
    sys.exit("a page still fails a card for looking like its starting picture's place and objects")

# Issue 301, part 4: the one-corner rule is kept in three places only (the setting page's place section, the per-card check
# and the whole-set check). The approvals page does not say it again; the ruling that a redraw changes the angle or scene
# and never the background lives in the per-card check. (The fuller cases are in tests/test_photo_scene_set_rules.py.)
for copy in ("背景里的东西画得不一样", "不换背景和东西"):
    if copy in approvals:
        sys.exit(f"the approvals page still says the one-corner rule: {copy}")
card_line = next(l for l in check_order.splitlines() if "issue 293" in l)
for must in ("任何原因重出，都只换角度或场景，不换背景和东西",):
    if must not in card_line:
        sys.exit(f"missing in the per-card check line: {must}")
# The kept places: the setting page (checked above), the per-card check line, and the whole-set check line. The other
# pages do not state it; the team-package override stays on the topic-study page and points to the setting page.
if "两条路线整套都是一个角落" not in set_page or "台面、墙和背景" not in card_line:
    sys.exit("a kept place lost the one-corner rule: the per-card check or the whole-set check")
packs = (REFS / "photo-scene-special-packs.md").read_text(encoding="utf-8")
topic_study = (REFS / "photo-scene-topic-study.md").read_text(encoding="utf-8")
for name, page, copies in (("drawing", drawing, ("另外借台面、背景", "都是选定封面里的那些")),
                           ("special-packs", packs, ("光和东西都不换",)),
                           ("set-page", set_page.split("## 整套并排看", 1)[0], ("不换背景和东西",)),
                           ("topic-study", topic_study, ("背景和东西也整套一样",))):
    for copy in copies:
        if copy in page:
            sys.exit(f"{name} still says the one-corner rule: {copy}")
override = next(l for l in topic_study.splitlines() if "每张换一种台面" in l)
if "改为整套一个地方" not in override or "(photo-scene-setting.md)" not in override:
    sys.exit("the team-package override on the topic-study page is gone or no longer points to the setting page")

proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                       "tests/test_photo_scene_set_rules.py", "tests/test_photo_scene_set_check.py"],
                      cwd=ROOT, capture_output=True, text=True, timeout=240)
print(proc.stdout + proc.stderr)
sys.exit(proc.returncode)
