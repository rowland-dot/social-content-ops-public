import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import io, json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from PIL import Image
import pytest
import tmall_capture as cap

def _png(w, h):
    b = io.BytesIO(); Image.new("RGB", (w, h), "white").save(b, "PNG"); return b.getvalue()

class Site(BaseHTTPRequestHandler):
    hits = []                       # every path asked for, so a test can see which pages were (not) visited
    wall_reviews_prefix = None      # an item id prefix whose reviews page redirects to the wall
    wall_qa_prefix = None           # the same for the buyer-questions page
    login_item_prefix = None        # an item id prefix whose listing page redirects to the login page (the saved login expired)
    login_reviews_prefix = None     # the same for the reviews page

    def log_message(self, *a): pass
    def do_GET(self):
        path = self.path; Site.hits.append(path)
        if any(p and path.startswith(f"{page}?id={p}") for p, page in ((Site.login_item_prefix, "/item"), (Site.login_reviews_prefix, "/reviews"))):
            self.send_response(302); self.send_header("Location", "/login.taobao.com/member/login.jhtml"); self.end_headers(); return
        if path.startswith("/login.taobao.com"):
            body, ctype = b"<html><body>log in</body></html>", "text/html; charset=utf-8"
        elif Site.wall_qa_prefix and path.startswith(f"/qa?id={Site.wall_qa_prefix}"):
            self.send_response(302); self.send_header("Location", "/punish?x=1"); self.end_headers(); return
        elif path.startswith("/img/"):
            w, h = (int(x) for x in path.split("/")[2].split(".")[0].split("x")); body, ctype = _png(w, h), "image/png"
        elif path.startswith("/search"):
            tiles = "".join(f"<div class='tile'><a href='/item?id={i}00000000{i}'>t{i}</a><span>{n}人付款</span></div>" for i, n in ((1, "3000+"), (2, "2万+"), (3, "800+")))
            body, ctype = f"<html><body>{tiles}</body></html>".encode(), "text/html; charset=utf-8"
        elif path.startswith("/item?id=3"):
            self.send_response(302); self.send_header("Location", "/punish?x=1"); self.end_headers(); return
        elif Site.wall_reviews_prefix and path.startswith(f"/reviews?id={Site.wall_reviews_prefix}"):
            self.send_response(302); self.send_header("Location", "/punish?x=1"); self.end_headers(); return
        elif path.startswith("/punish"):
            body, ctype = b"<html><body><div id='nocaptcha'>slide</div></body></html>", "text/html; charset=utf-8"
        elif path.startswith("/reviews"):             # the top-ranked listing (id 2) has 25 reviews, the other none
            n = 25 if "id=2" in path else 0
            body, ctype = ("<html><body>" + "".join(f"<div class='rate-item'>评价{i}</div>" for i in range(n)) + "</body></html>").encode(), "text/html; charset=utf-8"
        elif path.startswith("/qa"):                  # the top-ranked listing has 12 questions, the second 2, any other none
            n = 12 if "id=2" in path else 2 if "id=1" in path else 0
            body, ctype = ("<html><body>" + "".join(f"<div class='qa-item'><p>问题{i}</p><p>回答{i}</p></div>" for i in range(n)) + "</body></html>").encode(), "text/html; charset=utf-8"
        else:
            g = "".join(f"<img src='/img/800x800.png?{i}'>" for i in range(4))
            d = "".join(f"<img src='/img/790x900.png?{i}'>" for i in range(3))
            r = "".join(f"<img src='/img/790x700.png?r{i}'>" for i in range(2))
            body = (f"<html><body><div class='gallery'>{g}</div><div class='detail-body'>{d}</div>"
                    f"<div class='rate-list'>{r}</div><div class='guess-you-like'><img src='/img/790x700.png?g'></div></body></html>").encode(); ctype = "text/html; charset=utf-8"
        self.send_response(200); self.send_header("Content-Type", ctype); self.end_headers(); self.wfile.write(body)

@pytest.fixture
def site():
    Site.hits = []; Site.wall_reviews_prefix = Site.wall_qa_prefix = Site.login_item_prefix = Site.login_reviews_prefix = None
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Site); threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"; srv.shutdown()

def plain_context(p):                       # tests use a plain headless browser, never the saved Tmall login
    return p.chromium.launch(args=["--no-sandbox"]).new_context()

def stand_in(site, **extra):                # every page the run loads comes from the stand-in site
    return dict(open_context=plain_context, search_url=site + "/search?q={q}", item_url=site + "/item?id={id}", reviews_url=site + "/reviews?id={id}",
                qa_url=site + "/qa?id={id}", review_selectors=(".rate-item", ".qa-item"), scroll_steps=1, **extra)

def pacer(tmp_path, cap_=10, name="v.json"):
    return cap.Pacer(tmp_path / name, gap=(0, 0), daily_cap=cap_, sleep=lambda s: None, rng=lambda a, b: 0)

def test_run_captures_main_and_detail_images_only_and_stops_at_a_wall_keeping_what_it_has(site, tmp_path, chromium):
    report = cap.run_capture(out_dir=tmp_path / "out", query="demo", top_n=3, pacer=pacer(tmp_path), **stand_in(site))
    assert [i["rank"] for i in report["items"]] == [1, 2, 3]
    first = report["items"][0]
    assert first["main_saved"] == 4 and first["detail_saved"] == 3            # review photos and recommendations left out
    assert report["stopped"] and "punish" in report["stopped"] and report["stop_kind"] == "wall"     # the third listing hit the wall
    assert [r["rank"] for r in report["ranked"]] == [1, 2, 3] and "payers" not in json.dumps(report["ranked"])
    assert (tmp_path / "out" / "capture-report.json").is_file()
    assert "payers" not in json.dumps(report)

def test_each_listing_also_saves_its_top_reviews_and_buyer_questions_as_text(site, tmp_path, chromium):
    report = cap.run_capture(out_dir=tmp_path / "out", query="demo", top_n=2, pacer=pacer(tmp_path), **stand_in(site))
    first, second = report["items"]
    assert first["reviews_done"] and first["reviews_count"] == 20 and first["questions_count"] == 10       # up to 20 reviews, up to 10 questions
    saved = json.loads((tmp_path / "out" / first["id"] / "reviews.json").read_text(encoding="utf-8"))
    assert saved["reviews"][0] == "评价0" and len(saved["reviews"]) == 20 and saved["questions"][0] == {"q": "问题0", "a": "回答0"}
    some = json.loads((tmp_path / "out" / second["id"] / "reviews.json").read_text(encoding="utf-8"))
    assert some["showed_none"] == {"reviews": True, "questions": False} and second["reviews_done"] and second["questions_count"] == 2   # one empty page is recorded, not retried
    assert report["incomplete"] == []

def test_a_listing_whose_reviews_and_questions_came_back_empty_is_read_once_more_then_finished(site, tmp_path, chromium):
    # autoplan DX and eng reviews: the selectors are unmeasured leads, so a first empty read is retried; a second empty read means the listing has none
    report = cap.run_capture(out_dir=tmp_path / "out", item_ids=["400000004"], pacer=pacer(tmp_path), **stand_in(site))
    assert not report["items"][0]["reviews_done"] and report["incomplete"] == ["400000004"]
    saved = json.loads((tmp_path / "out" / "400000004" / "reviews.json").read_text(encoding="utf-8"))
    assert saved["showed_none"] == {"reviews": True, "questions": True}
    Site.hits.clear()
    again = cap.run_capture(out_dir=tmp_path / "out", item_ids=["400000004"], pacer=pacer(tmp_path), **stand_in(site))
    assert [h.split("?")[0] for h in Site.hits] == ["/reviews", "/qa"]          # read again, for the reviews step only
    assert again["items"][0]["reviews_done"] and again["incomplete"] == []     # the second empty read finishes it
    Site.hits.clear()
    cap.run_capture(out_dir=tmp_path / "out", item_ids=["400000004"], pacer=pacer(tmp_path), **stand_in(site))
    assert Site.hits == []                                                     # and it costs no visit after that

def test_a_second_run_skips_listings_already_captured(site, tmp_path, chromium):
    kw = dict(out_dir=tmp_path / "out", query="demo", top_n=2, **stand_in(site))
    cap.run_capture(pacer=pacer(tmp_path), **kw)
    Site.hits.clear()
    again = cap.run_capture(pacer=pacer(tmp_path), **kw)
    assert all(i.get("skipped") for i in again["items"])
    assert not any(h.startswith(("/item", "/reviews", "/qa")) for h in Site.hits)

def test_a_listing_whose_downloads_all_fail_is_recorded_and_retried_next_time(site, tmp_path, chromium, monkeypatch):
    # Autoplan review: _save used to swallow every error, so a listing with zero pictures counted as finished and was skipped for good.
    kw = dict(out_dir=tmp_path / "out", query="demo", top_n=2, **stand_in(site))
    real = cap._save
    monkeypatch.setattr(cap, "_save", lambda ctx, url, path: f"{url}: HTTP 403")
    first = cap.run_capture(pacer=pacer(tmp_path), **kw)
    assert len(first["incomplete"]) == 2 and all(i["main_saved"] == 0 and "HTTP 403" in i["failed_downloads"][0] for i in first["items"])
    assert not any(h.startswith("/reviews") for h in Site.hits)               # no gallery saved: the reviews step waits for the retry
    monkeypatch.setattr(cap, "_save", real)
    again = cap.run_capture(pacer=pacer(tmp_path), **kw)
    assert not any(i.get("skipped") for i in again["items"]) and again["incomplete"] == [] and again["items"][0]["main_saved"] == 4

def test_a_listing_that_crashes_is_recorded_and_the_report_still_written(site, tmp_path, chromium, monkeypatch):
    monkeypatch.setattr(cap, "_visit", lambda *a: (_ for _ in ()).throw(TimeoutError("page took too long")))
    report = cap.run_capture(out_dir=tmp_path / "out", query="demo", top_n=2, pacer=pacer(tmp_path), **stand_in(site))
    assert report["stop_kind"] == "error" and "page took too long" in report["items"][0]["error"]
    assert "page took too long" in (tmp_path / "out" / "capture-report.json").read_text(encoding="utf-8")

def test_an_early_stop_keeps_the_listings_finished_in_earlier_runs(site, tmp_path, chromium):
    kw = stand_in(site); kw.pop("search_url")
    cap.run_capture(pacer=pacer(tmp_path), out_dir=tmp_path / "out", query="demo", top_n=2, search_url=site + "/search?q={q}", **kw)
    stopped = cap.run_capture(pacer=pacer(tmp_path), out_dir=tmp_path / "out", query="demo", top_n=2, search_url=site + "/punish?q={q}", **kw)          # the search page itself is walled
    assert stopped["stop_kind"] == "wall"
    kept = json.loads((tmp_path / "out" / "capture-report.json").read_text(encoding="utf-8"))["items"]
    assert len(kept) == 2 and all(i["main_saved"] == 4 and i["reviews_done"] for i in kept)

def test_a_wall_during_the_reviews_step_keeps_the_gallery_and_the_next_run_visits_only_the_reviews(site, tmp_path, chromium):
    Site.wall_reviews_prefix = "2"
    kw = dict(out_dir=tmp_path / "out", query="demo", top_n=1, **stand_in(site))
    stopped = cap.run_capture(pacer=pacer(tmp_path), **kw)
    assert stopped["stop_kind"] == "wall" and "punish" in stopped["stopped"]
    entry = stopped["items"][0]
    assert entry["main_saved"] == 4 and entry["detail_saved"] == 3 and not entry.get("reviews_done") and entry["blocked"]
    Site.wall_reviews_prefix = None; Site.hits.clear()
    again = cap.run_capture(pacer=pacer(tmp_path), **kw)
    assert not any(h.startswith("/item") for h in Site.hits)                      # the gallery and detail page are not visited again
    done = again["items"][0]
    assert done["reviews_done"] and done["main_saved"] == 4 and done["detail_saved"] == 3 and not done.get("skipped")
    assert again["incomplete"] == [] and again["stop_kind"] is None

def test_a_listing_captured_before_the_reviews_step_existed_is_visited_again_for_that_step_only(site, tmp_path, chromium):
    out = tmp_path / "out"; out.mkdir()
    (out / "capture-report.json").write_text(json.dumps({"items": [{"rank": 1, "id": "200000002", "title": "t1", "main_saved": 4, "detail_saved": 3}]}), encoding="utf-8")
    report = cap.run_capture(out_dir=out, item_ids=["200000002"], pacer=pacer(tmp_path), **stand_in(site))
    assert [h.split("?")[0] for h in Site.hits] == ["/reviews", "/qa"]
    assert report["items"][0]["reviews_done"] and report["items"][0]["main_saved"] == 4

def test_a_reviews_only_revisit_by_item_id_keeps_the_title_an_earlier_run_recorded_and_a_skipped_listing_carries_the_own_flag(site, tmp_path, chromium):
    # QA: the item-id run has no titles, so the revisit overwrote the recorded title with an empty one; a listing skipped as finished lost the own mark
    out = tmp_path / "out"; out.mkdir()
    (out / "capture-report.json").write_text(json.dumps({"items": [{"rank": 1, "id": "200000002", "title": "旧标题", "main_saved": 4, "detail_saved": 3}]}), encoding="utf-8")
    report = cap.run_capture(out_dir=out, item_ids=["200000002"], pacer=pacer(tmp_path), **stand_in(site))
    assert report["items"][0]["title"] == "旧标题" and report["items"][0]["reviews_done"]
    again = cap.run_capture(out_dir=out, item_ids=["200000002"], own=True, pacer=pacer(tmp_path), **stand_in(site))
    assert again["items"][0]["skipped"] and again["items"][0]["own"] is True and again["items"][0]["title"] == "旧标题"

def test_each_extra_page_counts_as_a_visit_and_the_daily_cap_stops_the_run_during_the_reviews_step(site, tmp_path, chromium):
    p = pacer(tmp_path, cap_=3)
    ok = cap.run_capture(out_dir=tmp_path / "a", query="demo", top_n=1, pacer=p, **stand_in(site))
    assert ok["stop_kind"] is None and len(json.loads((tmp_path / "v.json").read_text(encoding="utf-8"))) == 3       # the listing, its reviews, its questions
    stopped = cap.run_capture(out_dir=tmp_path / "b", query="demo", top_n=1, pacer=pacer(tmp_path, cap_=2, name="w.json"), **stand_in(site))
    entry = stopped["items"][0]
    assert stopped["stop_kind"] == "daily_cap" and entry["main_saved"] == 4 and not entry.get("reviews_done") and stopped["incomplete"] == [entry["id"]]
    assert len(json.loads((tmp_path / "w.json").read_text(encoding="utf-8"))) == 2

def test_given_item_ids_replace_the_search_and_the_store_s_own_listing_is_marked(site, tmp_path, chromium):
    report = cap.run_capture(out_dir=tmp_path / "out", item_ids=["200000002"], own=True, pacer=pacer(tmp_path), **stand_in(site))
    assert not any(h.startswith("/search") for h in Site.hits)
    assert report["items"][0]["own"] is True and report["items"][0]["rank"] == 1 and report["items"][0]["reviews_done"]
    saved = json.loads((tmp_path / "out" / "capture-report.json").read_text(encoding="utf-8"))["items"][0]
    assert saved["own"] is True
    again = cap.run_capture(out_dir=tmp_path / "out", item_ids=["200000002"], own=True, pacer=pacer(tmp_path), **stand_in(site))
    assert again["items"][0]["skipped"] and again["items"][0]["own"] is True

def test_a_refused_download_is_named_and_nothing_is_written(tmp_path):
    # reviewed-plan audit pass 1: the test above replaces _save, so a _save that swallowed HTTP errors again survived every test
    class Refused: ok, status = False, 403
    class Ctx:
        class request:
            @staticmethod
            def get(url, timeout): return Refused()
    assert cap._save(Ctx(), "u", tmp_path / "x.jpg") == "u: HTTP 403" and not (tmp_path / "x.jpg").exists()

def test_each_kind_of_stop_has_its_own_exit_code_and_next_step():
    codes = {k: c for k, (c, _msg) in cap.NEXT_STEP.items()}
    assert len({codes["wall"], codes["login"], codes["daily_cap"], codes["error"]}) == 4 and 0 not in codes.values()
    assert "tmall_login.py login" in cap.NEXT_STEP["login"][1]


# ---- coverage fill (pipeline Step 7): spec, Contract — reviews and Q&A and Contract — own listing: the stops other than the daily cap --------

def test_an_expired_login_on_the_listing_page_stops_the_run_as_a_login_expiry_not_a_wall(site, tmp_path, chromium):
    Site.login_item_prefix = "2"
    report = cap.run_capture(out_dir=tmp_path / "out", query="demo", top_n=2, pacer=pacer(tmp_path), **stand_in(site))
    assert report["stop_kind"] == "login" and "login.taobao.com" in report["stopped"] and report["items"][0]["blocked"]
    assert cap.NEXT_STEP["login"][0] == 3 and cap.NEXT_STEP["wall"][0] == 2                  # exit 3 for the login, 2 for a wall
    assert not any(h.startswith(("/reviews", "/qa")) for h in Site.hits)                    # nothing more is loaded once the login is gone

def test_an_expired_login_during_the_reviews_step_keeps_the_gallery_and_the_next_run_reads_only_the_reviews(site, tmp_path, chromium):
    Site.login_reviews_prefix = "2"
    kw = dict(out_dir=tmp_path / "out", query="demo", top_n=1, **stand_in(site))
    stopped = cap.run_capture(pacer=pacer(tmp_path), **kw)
    entry = stopped["items"][0]
    assert stopped["stop_kind"] == "login" and entry["main_saved"] == 4 and entry["detail_saved"] == 3 and not entry.get("reviews_done")
    assert not (tmp_path / "out" / entry["id"] / "reviews.json").exists()                  # nothing half-read is saved as if it were the answer
    Site.login_reviews_prefix = None; Site.hits.clear()
    again = cap.run_capture(pacer=pacer(tmp_path), **kw)
    assert [h.split("?")[0] for h in Site.hits if not h.startswith("/search")] == ["/reviews", "/qa"]          # the search is read again; the listing itself is not
    assert again["items"][0]["reviews_done"] and again["stop_kind"] is None

def test_a_wall_on_the_buyer_questions_page_counts_both_loads_as_visits_and_saves_no_reviews_file(site, tmp_path, chromium):
    Site.wall_qa_prefix = "2"
    p = pacer(tmp_path)
    stopped = cap.run_capture(out_dir=tmp_path / "out", query="demo", top_n=1, pacer=p, **stand_in(site))
    entry = stopped["items"][0]
    assert stopped["stop_kind"] == "wall" and entry["main_saved"] == 4 and not entry.get("reviews_done") and entry["blocked"]
    assert not (tmp_path / "out" / entry["id"] / "reviews.json").exists()                  # the reviews page was fine, but half a step is not saved
    assert len(json.loads((tmp_path / "v.json").read_text(encoding="utf-8"))) == 3          # the listing, the reviews page and the walled questions page

def test_several_given_item_ids_are_captured_in_order_and_a_wall_keeps_the_ones_already_done(site, tmp_path, chromium):
    report = cap.run_capture(out_dir=tmp_path / "out", item_ids=["200000002", "100000001", "300000003"], pacer=pacer(tmp_path), **stand_in(site))
    assert [(i["rank"], i["id"]) for i in report["items"]] == [(1, "200000002"), (2, "100000001"), (3, "300000003")]
    assert report["stop_kind"] == "wall" and report["items"][0]["reviews_done"] and report["items"][1]["reviews_done"] and report["items"][2]["blocked"]
    saved = json.loads((tmp_path / "out" / "capture-report.json").read_text(encoding="utf-8"))["items"]
    assert [i["id"] for i in saved] == ["200000002", "100000001", "300000003"] and not any(i.get("own") for i in saved)

def test_the_store_s_own_listing_keeps_its_own_mark_when_a_wall_or_the_daily_cap_stops_it(site, tmp_path, chromium):
    Site.wall_reviews_prefix = "2"
    walled = cap.run_capture(out_dir=tmp_path / "a", item_ids=["200000002"], own=True, pacer=pacer(tmp_path), **stand_in(site))
    assert walled["stop_kind"] == "wall" and walled["items"][0]["own"] is True
    Site.wall_reviews_prefix = None
    capped = cap.run_capture(out_dir=tmp_path / "b", item_ids=["200000002"], own=True, pacer=pacer(tmp_path, cap_=2, name="w.json"), **stand_in(site))
    assert capped["stop_kind"] == "daily_cap" and capped["items"][0]["own"] is True and capped["incomplete"] == ["200000002"]
    saved = json.loads((tmp_path / "b" / "capture-report.json").read_text(encoding="utf-8"))["items"][0]
    assert saved["own"] is True and saved["main_saved"] == 4

def test_a_review_page_shows_only_text_and_never_adds_review_photos_to_the_listing_s_images(site, tmp_path, chromium):
    report = cap.run_capture(out_dir=tmp_path / "out", item_ids=["200000002"], pacer=pacer(tmp_path), **stand_in(site))
    assert report["items"][0]["detail_saved"] == 3                                          # the stand-in listing also carries two review photos and a recommendation
    saved = json.loads((tmp_path / "out" / "200000002" / "reviews.json").read_text(encoding="utf-8"))
    assert set(saved) == {"reviews", "questions", "showed_none"} and all(isinstance(r, str) for r in saved["reviews"])
    assert all(set(q) == {"q", "a"} for q in saved["questions"]) and len(saved["questions"]) == 10
    assert sorted(p.name for p in (tmp_path / "out" / "200000002").iterdir() if p.suffix == ".jpg") == [f"{k}_{i:02d}.jpg" for k, n in (("detail", 3), ("main", 4)) for i in range(n)]
