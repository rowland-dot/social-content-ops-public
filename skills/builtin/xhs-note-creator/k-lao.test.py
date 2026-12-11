"""Issue 170: a post on a brand's official account writes k老, never 抗老; k老 is never a typo.

Run: python skills/builtin/xhs-note-creator/k-lao.test.py   (exit 0 = pass).
Drives scripts/validate_meta.py on generated notes for a made-up account, and reads SKILL.md and the
quality check's Xiaohongshu rules. Reuses the note builder of voice-person.test.py's style.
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


def post(publisher="brand_official", caption="字" * 150, tags=None, card_content="内容", title="测试标题") -> dict:
    meta = {
        "title": title, "platform": "小红书", "created_at": "2026-12-01T10:00:00+08:00",
        "caption": caption, "hashtags": tags or [f"#话题{i}" for i in range(5)], "claims": [],
        rf.FIELD: rf.ANALYSIS_PATH, "publisher": publisher,
        "creation_guide": {"path": "profiles/acme-test/creation-guide.md", "date": "2026-10-29"},
        "card_count": 3,
        "cards": [{"page": 1, "type": "cover", "title": "封面", "content": "封面"},
                  {"page": 2, "type": "content", "title": "内容", "content": card_content},
                  {"page": 3, "type": "ending", "title": "结尾", "content": "结尾"}],
    }
    return meta


def run(meta):
    with tempfile.TemporaryDirectory() as d:
        rf.write_analysis(Path(d))
        f = Path(d) / "meta.json"
        f.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([sys.executable, str(script), str(f)], capture_output=True, text=True, encoding="utf-8",
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return r.returncode, r.stdout


failures = []


def check(name, ok, out=""):
    if not ok:
        failures.append(f"{name}: {out.strip()!r}")


code, out = run(post(caption="字" * 100 + "\n30+抗老的核心是内养\n" + "字" * 20))
check("an official-account caption with 抗老 is refused; the error names the field, quotes the line, says k老",
      code == 1 and "caption" in out and "30+抗老的核心是内养" in out and "k老" in out and "issue 170" in out, out)
code, out = run(post(tags=["#30+抗老", "#话题1", "#话题2", "#话题3", "#话题4"]))
check("an official-account hashtag with 抗老 is refused", code == 1 and "hashtags[0]" in out and "k老" in out, out)
code, out = run(post(title="30+抗老的核心"))
check("issue 209: a brand_official post with 抗老 in its title is refused and the error names title",
      code == 1 and "title: write" in out and "k老" in out, out)
code, out = run(post(card_content="抗老化从内养起"))
check("an official-account card with 抗老化 is refused", code == 1 and "cards[1].content" in out and "抗老化从内养起" in out, out)
code, out = run(post(caption="字" * 100 + "\n30+k老的核心\n" + "字" * 20))
check("an official-account caption with 30+k老的核心 passes with no typo flag",
      code == 0 and "ERROR" not in out and "typo" not in out.lower() and "错字" not in out, out)
code, out = run(post(publisher="creator", caption="字" * 100 + "\n30+抗老的核心是内养\n" + "字" * 20))
check("a creator post with 抗老 passes", code == 0 and "ERROR" not in out, out)

skill = (here / "SKILL.md").read_text(encoding="utf-8")
for need in ("issue 170", "k老", "抗老", "brand_official", "不是错字"):
    check(f"SKILL.md says: {need}", need in skill)
check("SKILL.md stays within 200 lines", len(skill.splitlines()) <= 200, f"{len(skill.splitlines())} lines")
gate = GATE_RULES.read_text(encoding="utf-8")
for need in ("issue 170", "k老", "抗老", "xhs-note-creator"):
    check(f"the quality check's Xiaohongshu rules say: {need}", need in gate)

for line in failures:
    print("FAIL", line)
print("PASS" if not failures else f"{len(failures)} failed")
sys.exit(1 if failures else 0)
