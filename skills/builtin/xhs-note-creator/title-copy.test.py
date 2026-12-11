"""Issue 158: a post never uses a saved reference post's title as its own title or as a card title.

Run: python skills/builtin/xhs-note-creator/title-copy.test.py   (exit 0 = pass).
Drives scripts/validate_meta.py on generated note folders. The saved record's caption.md starts with
"# <title>" (the shape read_note.py saves). No live request.
"""
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import reference_fixture as rf

script = here / "scripts" / "validate_meta.py"
REF_TITLE = "通勤补营养的三个办法"


def post(title="我的新标题", cover_title="封面") -> dict:
    return {
        "title": title, "platform": "小红书", "created_at": "2026-12-01T10:00:00+08:00",
        "caption": "字" * 150, "hashtags": [f"#话题{i}" for i in range(5)], "claims": [],
        "creation_guide": {"path": "profiles/acme-test/creation-guide.md", "date": "2026-12-01"},
        "publisher": "creator", rf.FIELD: rf.ANALYSIS_PATH, "card_count": 3,
        "cards": [{"page": 1, "type": "cover", "title": cover_title, "content": "封面"},
                  {"page": 2, "type": "content", "title": "内容", "content": "内容"},
                  {"page": 3, "type": "ending", "title": "结尾", "content": "结尾"}],
    }


def run(meta, saved_caption="# " + REF_TITLE + "\n\n" + rf.SAVED_TEXT):
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        rf.write_analysis(folder)
        (folder / "reference" / "saved-1" / "caption.md").write_text(saved_caption, encoding="utf-8")
        f = folder / "meta.json"
        f.write_text(json.dumps(copy.deepcopy(meta), ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([sys.executable, str(script), str(f)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout


failures = []


def check(name, ok, out=""):
    if not ok:
        failures.append(f"{name}: {out.strip()!r}")


def refused(name, meta, field):
    code, out = run(meta)
    errs = [l for l in out.splitlines() if l.startswith("ERROR:") and "title" in l and field in l and "saved-1" in l]
    check(name, code == 1 and errs, out)


def passes(name, meta, **kw):
    code, out = run(meta, **kw)
    check(name, code == 0 and "ERROR" not in out, out)


refused("post title equal to the reference title fails", post(title=REF_TITLE), "title")
refused("cover card title equal to the reference title fails", post(cover_title=REF_TITLE), "cards[0].title")
refused("title differing only by spaces and punctuation fails", post(title="通勤 补营养的三个办法！"), "title")
passes("title sharing a few words passes", post(title="通勤补营养，我换了个办法"))
passes("record with no '# ' title line passes", post(title=REF_TITLE), saved_caption=rf.SAVED_TEXT)

# issue 199: a card's title is drawn on the card image and carries no comma (a blank gap marks a pause); the post's own
# title, a card's content and every other field keep theirs.
def card_titled(title) -> dict:
    meta = post()
    meta["cards"][1]["title"] = title
    return meta


for comma in ("，", ","):
    code, out = run(card_titled(f"什么时候用油{comma}什么时候加霜？"))
    errs = [l for l in out.splitlines() if l.startswith("ERROR:") and "cards[1].title" in l and "issue 199" in l]
    check(f"a card title with {comma!r} fails naming the card", code == 1 and errs, out)
passes("a card title with a blank gap and no comma passes", card_titled("什么时候用油　什么时候加霜？"))
passes("a card title with a dash, 、, ？, ！ and ： passes", card_titled("冷水——也能化、一勺？就够！先：后"))
content_meta = post()
content_meta["cards"][1]["content"] = "先加水，再搅匀"
passes("a card content with a comma passes", content_meta)
passes("a post title with a comma passes", post(title="通勤补营养，我换了个办法"))

skill = (here / "SKILL.md").read_text(encoding="utf-8")
start = skill.find("### 参考帖记录与拆解")
section = skill[start:skill.find("### Step 3")]
for need in ("issue 158", "标题", "校验会拒绝"):
    check(f"reference step says: {need}", need in section)
check("rule sits next to item 4", abs(section.find("issue 158") - section.find("按拆解写")) < 400)

for line in failures:
    print("FAIL", line)
print("PASS" if not failures else f"{len(failures)} failed")
sys.exit(1 if failures else 0)
