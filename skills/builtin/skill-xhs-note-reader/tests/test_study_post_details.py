"""Issue 308: the topic study saves each post's own text, details and top comments, and a finished study can get them later.

Seam: run_study() and main() of study_topic.py with the stand-ins of test_study_topic.py (no test reaches Xiaohongshu). Expected
values are the literals below, never read back from the script.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

_spec = importlib.util.spec_from_file_location("study_helpers", Path(__file__).with_name("test_study_topic.py"))
h = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(h)
st, rn = h.st, h.rn

# 2026-12-01 12:34 in Beijing is 04:34 UTC
TIME_MS = 1796099640000
TEXT = "第一行  两个空格\n\n第三行 #胶原拿铁[话题]# 😭\n  缩进的一行 <尖括号> & 符号"
EXTRA = {"desc": TEXT, "time": TIME_MS,
         "interact_info": {"liked_count": "1.2万", "collected_count": "683", "share_count": "41", "comment_count": "77"}}
LIKES = ["3", "1.2万", "0", "15", "15", "", "200"]  # 12000, 200, 15, 15 (in the platform's order), 3 are the top five


def comments_answer(pid: str, likes=LIKES) -> list:
    return [{"id": f"c{i}", "content": f"评论-{pid}-{i}：原样  的字\n第二行", "like_count": like,
             "user_info": {"nickname": f"网友{i}", "user_id": "u", "xsec_token": "user-secret-token"}}
            for i, like in enumerate(likes)]


def top_five(pid: str) -> list:
    return [{"nickname": f"网友{i}", "text": f"评论-{pid}-{i}：原样  的字\n第二行", "likes": n}
            for i, n in ((1, 12000), (6, 200), (3, 15), (4, 15), (0, 3))]


def deps(**kw):
    kw.setdefault("read_extra", EXTRA)
    kw.setdefault("comments", comments_answer)
    return h.make_deps(**kw)


def post_json(tmp_path, n: int, pid: str) -> dict:
    return json.loads((h.folders(tmp_path)[0] / h.set_name(n, pid) / "post.json").read_text(encoding="utf-8"))


def test_each_filed_set_gets_post_json_with_the_text_as_written_the_beijing_date_the_counts_and_the_five_most_liked_comments(tmp_path):
    d, calls = deps()
    result = h.study(tmp_path, d)
    assert calls.comments == h.TOP_FIVE                     # one comments read per filed set, nothing else
    assert result["reads_used"] == 11                       # one search, five reads, five comments reads
    assert post_json(tmp_path, 2, "p5") == {
        "title": "标题-p5", "text": TEXT, "posted": "2026-12-01 12:34", "likes": 12000, "saves": 683, "shares": 41,
        "comments": 77, "top_comments": top_five("p5")}
    raw = h.folders(tmp_path)[1] / "raw" / "p5" / "comments.json"
    assert json.loads(raw.read_text(encoding="utf-8")) == comments_answer("p5")   # the platform's own answer, beside read.json
    assert (raw.parent / "read.json").is_file()


def test_fewer_than_five_comments_are_all_kept(tmp_path):
    d, _ = deps(comments=lambda pid: comments_answer(pid, ["2", "9"]))
    h.study(tmp_path, d, n=1)
    assert [c["likes"] for c in post_json(tmp_path, 1, "p3")["top_comments"]] == [9, 2]


def test_a_guard_refusal_on_the_comments_read_stops_the_study_and_the_set_is_not_filed(tmp_path):
    seen = []

    def comments(pid):
        seen.append(pid)
        if len(seen) == 2:
            raise rn.ReadFailed("redbook-guard: daily cap reached", code=65)
        return comments_answer(pid)

    d, calls = deps(comments=comments)
    result = h.study(tmp_path, d)
    assert result["status"] == "stopped" and result["stopped"]["pick"] == 2 and "daily cap" in result["stopped"]["reason"]
    assert calls.reads == ["p3", "p5"]                      # nothing read after the refusal
    assert [s["folder"] for s in result["sets"]] == [h.set_name(1, "p3")]
    assert sorted(p.name for p in h.folders(tmp_path)[0].iterdir()) == [h.set_name(1, "p3")]
    assert result["reads_used"] == 4                        # the search, two reads, one comments read; the refused one is not spent


def test_post_details_fills_a_study_saved_before_this_change_with_no_search_no_read_and_no_download(tmp_path, capsys):
    d, _ = deps()
    h.study(tmp_path, d)
    image_sets, study_dir = h.folders(tmp_path)
    for path in [*image_sets.rglob("post.json"), *study_dir.rglob("comments.json")]:   # as a study saved before issue 308
        path.unlink()
    again, calls = deps()
    assert st.main(h._argv(tmp_path, "--post-details"), deps=again) == 0
    assert calls.searches == [] and calls.reads == [] and calls.downloads == []
    assert calls.comments == h.TOP_FIVE
    assert post_json(tmp_path, 4, "p2")["top_comments"] == top_five("p2")
    assert post_json(tmp_path, 4, "p2")["text"] == TEXT
    third, calls = deps()
    assert st.main(h._argv(tmp_path, "--post-details"), deps=third) == 0
    assert calls.comments == []                             # a second run spends nothing: every set already has its details


def test_post_details_stops_on_a_guard_refusal_with_exit_3(tmp_path, capsys):
    d, _ = deps()
    h.study(tmp_path, d)
    for path in h.folders(tmp_path)[0].rglob("post.json"):
        path.unlink()
    refused, calls = deps(comments=lambda pid: (_ for _ in ()).throw(rn.ReadFailed("redbook-guard: tripped", code=66)))
    assert st.main(h._argv(tmp_path, "--post-details"), deps=refused) == 3
    assert "tripped" in capsys.readouterr().err
    assert calls.comments == ["p3"]                         # stopped at the first refusal
