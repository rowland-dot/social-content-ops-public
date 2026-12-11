"""Issue 165: a post published on a brand's official account has no first person in its published words.

Run: python skills/builtin/xhs-note-creator/voice-person.test.py   (exit 0 = pass).
Drives scripts/validate_meta.py on generated notes for a made-up account, and reads SKILL.md, the meta schema
and the quality check's Xiaohongshu rules.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import reference_fixture as rf
script = here / "scripts" / "validate_meta.py"
GATE_RULES = here.parent / "skill-quality-gate" / "references" / "platform-xiaohongshu.md"


def post(publisher="brand_official", caption="字" * 150, tags=None, card_content="内容", narration=None, title="测试标题",
         card_title="内容") -> dict:
    meta = {
        "title": title, "platform": "小红书", "created_at": "2026-11-30T10:00:00+08:00",
        "caption": caption, "hashtags": tags or [f"#话题{i}" for i in range(5)], "claims": [],
        rf.FIELD: rf.ANALYSIS_PATH,
        "creation_guide": {"path": "profiles/acme-test/creation-guide.md", "date": "2026-10-29"},
        "card_count": 3,
        "cards": [{"page": 1, "type": "cover", "title": "封面", "content": "封面"},
                  {"page": 2, "type": "content", "title": card_title, "content": card_content},
                  {"page": 3, "type": "ending", "title": "结尾", "content": "结尾"}],
    }
    if publisher is not None:
        meta["publisher"] = publisher
    return meta


def run(meta, note_md=None):
    with tempfile.TemporaryDirectory() as d:
        rf.write_analysis(Path(d))
        if note_md is not None:
            (Path(d) / "note.md").write_text(note_md, encoding="utf-8")
        f = Path(d) / "meta.json"
        f.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([sys.executable, str(script), str(f)], capture_output=True, text=True, encoding="utf-8",
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return r.returncode, r.stdout


failures = []


def check(name, ok, out=""):
    if not ok:
        failures.append(f"{name}: {out.strip()!r}")


code, out = run(post(caption="字" * 100 + "，评论区告诉我你的想法" + "字" * 40))
check("an official-account caption with 我 is refused and the line is quoted",
      code == 1 and "caption" in out and "评论区告诉我" in out, out)
code, out = run(post(caption="字" * 120 + "\n我个人觉得不错\n中间没有问题\n评论区告诉我"))
errs = [l for l in out.splitlines() if l.startswith("ERROR") and "caption" in l]
check("a caption with 我 on two lines gives two errors, each quoting only its own line",
      len(errs) == 2 and "我个人觉得不错" in errs[0] and "评论区告诉我" not in errs[0] and "中间没有问题" not in errs[0]
      and "评论区告诉我" in errs[1] and "我个人觉得不错" not in errs[1], out)
code, out = run(post(caption="字" * 100 + "\n品牌手册里写着：「我们每天为你准备一勺」\n" + "字" * 20))
check("an official-account caption quoting a line with 我们 is still refused",
      code == 1 and "caption" in out and "我们每天为你准备一勺" in out, out)
code, out = run(post(card_content="咱们一起喝"))
check("an official-account card with 咱们 is refused", code == 1 and "cards[1]" in out and "咱" in out, out)
code, out = run(post(tags=["#我的日常", "#话题1", "#话题2", "#话题3", "#话题4"]))
check("an official-account hashtag with 我 is refused", code == 1 and "hashtags" in out, out)
code, out = run(post(title="找到我的本命护手霜了|冷门但巨好闻！"))
check("issue 209: a brand_official post whose title has 我 and whose other fields are clean passes with no ERROR",
      code == 0 and "ERROR" not in out, out)
code, out = run(post(card_title="我的本命"))
check("issue 209: a brand_official post with 我 in a card's title is still refused and names cards[1].title",
      code == 1 and "cards[1].title" in out and "first person" in out, out)
code, out = run(post(caption="字" * 120 + "，自我修护的日常" + "字" * 20))
check("自我 alone is not a first person", code == 0 and "ERROR" not in out, out)
code, out = run(post(publisher="creator", caption="字" * 100 + "，我个人觉得不错" + "字" * 40))
check("a creator post with 我 passes", code == 0 and "ERROR" not in out, out)
code, out = run(post(publisher="personal", caption="字" * 100 + "，我个人觉得不错" + "字" * 40))
check("a personal post with 我 passes", code == 0 and "ERROR" not in out, out)
code, out = run(post(publisher=None))
check("a post with no publisher is refused and the field is named", code == 1 and "publisher" in out, out)
code, out = run(post(publisher="brand"))
check("an unknown publisher is refused and the field is named", code == 1 and "publisher" in out, out)
code, out = run(post(), note_md="审批记录：我和团队都选 c。我改成了第三人称。")
check("working notes in note.md with 我 do not fail a clean official post", code == 0 and "ERROR" not in out, out)

video = post()
video["post_format"] = "video"
video["cards"] = [video["cards"][0]]
video.pop("card_count")
video["shots"] = [{"index": i, "duration_sec": 3, "narration": "旁白" if i else "我来说说", "on_screen_text": "字幕",
                   "visual": "画面"} for i in range(6)]
code, out = run(video)
check("an official-account shot narration with 我 is refused", code == 1 and "shots[0].narration" in out, out)

skill = (here / "SKILL.md").read_text(encoding="utf-8")
for need in ("issue 209", "issue 165", "publisher", "brand_official", "creator", "第三人称", "评论区说说", "评论区告诉我",
             "标题公式", "去 AI"):
    check(f"SKILL.md says: {need}", need in skill)
# issue 257: the person item overrides only first-person devices and keeps the spoken register
person_item = next((l for l in skill.splitlines() if l.startswith("6. **谁发布这篇帖子**")), "")
for need in ("issue 257", "闺蜜语气", "我一直觉得", "亲测", "我先冲了", "啦", "～", "！", "口语"):
    check(f"person item says: {need}", need in person_item)
check("person item does not say the friendly voice cannot be used as a whole", "都不能用" not in person_item, person_item[-200:])
code, out = run(post(caption="字" * 100 + "，用完很舒服啦～越用越喜欢！" + "字" * 20))
check("issue 257: an official-account caption with 啦, ～, ！ and no 我/咱 passes", code == 0 and "ERROR" not in out, out)
# the person rule must not push SKILL.md past the skill check's 200-line limit
check("SKILL.md stays within 200 lines", len(skill.splitlines()) <= 200, f"{len(skill.splitlines())} lines")
schema = (here / "references" / "meta-schema.md").read_text(encoding="utf-8")
for need in ("publisher", "brand_official", "creator", "personal"):
    check(f"meta-schema.md says: {need}", need in schema)
gate = GATE_RULES.read_text(encoding="utf-8")
for need in ("issue 165", "我", "咱", "xhs-note-creator"):
    check(f"the quality check's Xiaohongshu rules say: {need}", need in gate)

for line in failures:
    print("FAIL", line)
print("PASS" if not failures else f"{len(failures)} failed")
sys.exit(1 if failures else 0)
