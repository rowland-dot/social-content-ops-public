"""Issue 31 on the conversion page: each main-image slot diagram draws the pack's box, labelled; each layout shows the leader whose arrangement it follows and the
strengths it takes from other leaders; each slot pair shows both points by their Chinese names; each review shows what the leader line has that ours does not; and
each position shows the leader screen numbers it is set against. Stand-in data only (tests/tmall_fixture_advice.py)."""
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import tmall_advice as adv, tmall_page as pg
from tmall_fixture_advice import good_advice

def row(text, pid):
    start = text.index(f"<div class='part' data-part='{pid}'")
    end = text.find("<div class='part'", start + 10)
    return text[start:end if end != -1 else len(text)]

def grab(pattern, text, what):
    """The first group of `pattern` in `text`; a failed assertion naming what the page lacks when it is not there."""
    m = re.search(pattern, text, re.S)
    assert m, f"the page has no {what}"
    return m.group(1)

def part(a, pid): return next(p for p in a["main_images"] + a["detail_screens"] if p["id"] == pid)

def test_a_main_image_diagram_draws_the_pack_box_labelled_at_its_place():
    m1 = row(pg.build_advice(good_advice()), "M1")
    diagram = re.search(r"<div class='diagram' data-diagram='M1-A'.*?</div>", m1, re.S).group(0)
    assert re.search(r"<span class='pack' data-pack='M1-A' style='left:25(\.0)?%;top:52(\.0)?%;width:50(\.0)?%;height:28(\.0)?%'>包装</span>", diagram), diagram
    assert "data-slot='A1'" in diagram, "the slot boxes are still drawn beside it"

def test_a_layout_without_a_pack_box_draws_none_and_a_detail_screen_that_shows_the_pack_draws_it_too():
    a = good_advice(); part(a, "D1")["layouts"][0].pop("pack")
    text = pg.build_advice(a)
    assert "data-pack='D1-A'" not in row(text, "D1")
    assert "data-pack='D2-A'" in row(text, "D2")

def test_each_layout_shows_the_leader_it_follows_and_the_strengths_it_takes_from_other_leaders():
    m1 = row(pg.build_advice(good_advice()), "M1")
    follows = grab(r"<p class='follows' data-arrangement='M1-A'>(.*?)</p>", m1, "follows line")
    assert "BrandA" in follows and "照这家图上的版面排：标题在上，包装在中间" in follows
    uses = grab(r"<div class='uses' data-uses='M1-A'>(.*?)</div>", m1, "uses line")
    assert "版面A用了其他领先者的长处" in uses and "BrandA" in uses and "一句话讲清卖点" in uses
    assert "data-uses=" not in row(pg.build_advice(good_advice()), "M2"), "a position with one recorded leader records no uses"

def test_each_slot_pair_shows_both_points_by_their_chinese_names():
    text = pg.build_advice(good_advice())
    pair = grab(r"<li data-slot='A1'>(.*?)</li>", row(text, "M1"), "slot pair")
    assert pair.count("用量或规格") == 2, pair                                   # ours, and the leader slot it takes
    assert "amount" not in pair
    assert "产地或来源" in grab(r"<li data-slot='A1'>(.*?)</li>", row(text, "M3"), "slot pair")
    a = good_advice(); part(a, "M1")["copy"][0]["point"] = "result:hair"
    assert "效果或结果：hair" in row(pg.build_advice(a), "M1"), "a result point shows its area"

def test_a_slot_no_leader_has_shows_its_reason_where_the_leader_words_would_be():
    a = good_advice(); part(a, "M1")["layouts"][0]["slots"][0].update(no_leader_has="九款里没有一款在这张图上讲怎么用")
    part(a, "M1")["layouts"][0]["slots"][0].pop("takes")
    pair = grab(r"<li data-slot='A1'>(.*?)</li>", row(pg.build_advice(a), "M1"), "slot pair")
    assert "没有领先者讲这一点：九款里没有一款在这张图上讲怎么用" in pair

def test_a_review_shows_what_the_leader_line_has_that_ours_does_not_and_says_nothing_when_the_list_is_empty():
    a = good_advice(); assert "对方有、我们没有" not in row(pg.build_advice(a), "M3")
    part(a, "M3")["copy"][0]["review"]["theirs_has"] = ["写了牧场的名字", "写了产地年份"]
    m3 = row(pg.build_advice(a), "M3")
    assert "对方有、我们没有：写了牧场的名字；写了产地年份" in m3

def test_each_position_shows_the_leader_screen_numbers_it_is_set_against():
    text = pg.build_advice(good_advice())
    m1 = grab(r"<div class='screens' data-screens='M1'>(.*?)</div>", row(text, "M1"), "screens line")
    assert "BrandA 第1屏" in m1 and "BrandB 第1屏" in m1
    d1 = grab(r"<div class='screens' data-screens='D1'>(.*?)</div>", row(text, "D1"), "screens line")
    assert "BrandA 第2屏" in d1 and "BrandB" not in d1, "a listing with no such screen has no number"
    assert "data-screens=" not in row(text, "D3"), "a screen no leader has is set against none"
    a = good_advice(); part(a, "M4")["leaders"][1]["screen"] = 4
    assert "BrandB 第4屏" in row(pg.build_advice(a), "M4")

def test_the_point_names_are_one_fixed_list_beside_the_roles_and_each_has_its_chinese_name():
    points, name = getattr(adv, "POINTS", {}), getattr(adv, "point_name", lambda point: None)
    assert points.get("amount") == "用量或规格" and points.get("origin") == "产地或来源" and points.get("result") == "效果或结果"
    assert set(points).isdisjoint(adv.ROLES) and all(points.values())
    assert name("result:hair") == "效果或结果：hair" and name("amount") == "用量或规格"

def test_each_slot_pair_shows_what_our_line_sells_beside_what_the_leader_slot_sells():
    a = good_advice()
    part(a, "M1")["copy"][0]["sells"] = "每天吃多少一眼清楚"
    part(a, "M1")["leaders"][1]["slots"][0]["sells"] = "一勺就够一天，省心"
    pair = grab(r"<li data-slot='A1'>(.*?)</li>", row(pg.build_advice(a), "M1"), "slot pair")
    ours, theirs = pair.index("每天吃多少一眼清楚"), pair.index("一勺就够一天，省心")
    assert ours < theirs and "卖给买家" in pair, pair                       # ours first, then the leader slot's, each labelled
    assert pair.count("卖给买家") == 2
