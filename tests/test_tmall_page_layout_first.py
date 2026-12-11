"""Issue 30 on the conversion page: each position's row shows what each leader's image there does (a picture with its goods and bads), each layout as a slot diagram
with its trade-off, and our line beside the leader line its slot takes, slot by slot. It no longer lists every listing's words beside ours. Every role shows in
Chinese (issue 25). Stand-in data only."""
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import tmall_advice as adv, tmall_page as pg
from tmall_fixture_advice import good_advice, layout, box

def row(text, pid):
    start = text.index(f"<div class='part' data-part='{pid}'")
    end = text.find("<div class='part'", start + 10)
    return text[start:end if end != -1 else len(text)]

def with_two_layouts(a):
    m = next(p for p in a["main_images"] if p["id"] == "M3")
    m["layouts"] = [layout("A", ("benefit", 6, ("111", "s2")), trade_off="大字少字，一眼看懂"),
                    layout("B", ("headline", 4, ("222", "s1")), trade_off="更短的标题，少一个好处点")]
    m["copy"].append(dict(m["copy"][0], id="M3.2", text="澳洲产", layout="B", slot="B1", against={"item_id": "222", "text": "澳洲奶源"}))
    return a

def test_each_row_shows_the_leaders_images_with_what_works_and_what_does_not():
    m1 = row(pg.build_advice(good_advice()), "M1")
    assert "data-leaders='M1'" in m1 and "data-listing='111'" in m1 and "data-listing='222'" in m1
    assert "好：" in m1 and "一句话讲清卖点" in m1 and "买家在缩略图上一眼看懂" in m1 and "不好：" in m1 and "字太满" in m1
    assert "<a class='ev' href='KB-IMG-A1'" in m1                                                  # the leader's image, one link, in the row

def test_each_row_shows_the_layout_as_a_slot_diagram_with_labelled_boxes():
    m1 = row(pg.build_advice(good_advice()), "M1")
    assert "data-layout='M1' data-layout-id='A'" in m1 and "data-diagram='M1-A'" in m1
    assert re.search(r"<span class='slot' data-slot='A1' style='left:\d+(\.\d)?%;top:\d+(\.\d)?%;width:\d+(\.\d)?%;height:\d+(\.\d)?%'>A1 大字标题</span>", m1), m1

def test_each_slot_shows_our_line_beside_the_leader_line_its_slot_takes():
    m1 = row(pg.build_advice(good_advice()), "M1")
    pair = re.search(r"<li data-slot='A1'>(.*?)</li>", m1, re.S).group(1)
    assert pair.index("每日一勺 约10克") < pair.index("一勺搞定全天营养") and "BrandB" in pair and "最多 8 字" in pair
    m3 = row(pg.build_advice(good_advice()), "M3")
    assert "澳洲牧场直供" in re.search(r"<li data-slot='A1'>(.*?)</li>", m3, re.S).group(1)

def test_the_page_no_longer_lists_every_listings_words_beside_ours():
    text = pg.build_advice(good_advice())
    m3 = row(text, "M3")
    assert "进口原料" not in m3 and "澳洲奶源" not in m3                                              # words of leader slots no slot of ours takes
    m4 = row(text, "M4")
    assert "早晨一杯" not in m4 and "办公室也能喝" in m4                                              # only the slot our slot takes
    assert "budget" not in text and "data-budget" not in text                                          # the issue 20 per-role table is gone

def test_two_layouts_are_each_a_diagram_with_their_trade_off_and_their_own_slot_pairs():
    m3 = row(pg.build_advice(with_two_layouts(good_advice())), "M3")
    assert m3.count("class='layout'") == 2 and "data-layout-id='A'" in m3 and "data-layout-id='B'" in m3
    assert "取舍：大字少字，一眼看懂" in m3 and "取舍：更短的标题，少一个好处点" in m3
    assert "版面 A" in m3 and "版面 B" in m3 and "data-slot='B1'" in m3 and "澳洲产" in m3

def test_a_reserved_slot_is_shown_as_a_reserved_place_and_never_as_words():
    a = good_advice()
    m1 = next(p for p in a["main_images"] if p["id"] == "M1")
    m1["layouts"][0]["slots"].append({"id": "A2", "role": "promo", "box": box(5), "reserved": True})
    text = row(pg.build_advice(a), "M1")
    assert "data-reserved='A2'" in text and "预留位" in text and "class='slot reserved' data-slot='A2'" in text

def test_a_screen_no_leader_has_says_so_with_its_reason_beside_its_layout():
    d3 = row(pg.build_advice(good_advice()), "D3")
    assert "没有领先者做这一步" in d3 and "九款里没有一款做上班冲饮这一屏" in d3 and "data-diagram='D3-A'" in d3 and "没有对应的领先者字" in d3

def test_a_listing_without_the_image_or_without_recorded_words_is_named_never_dropped():
    text = pg.build_advice(good_advice())
    assert "data-leader-text='not_recorded'" in row(text, "M2") and "未记录" in row(text, "M2")
    assert "这一家详情里没有这一屏：这家没有做这一屏" in row(text, "D1")      # issue 37: named by the position, a screen on a detail row

def test_every_role_shows_in_chinese_and_no_raw_code_reaches_the_page():
    a = good_advice()
    text = pg.build_advice(a)
    assert "价格与优惠" in row(text, "M5") and "信任证明" in row(text, "M2")
    for code, zh in adv.ROLES.items():
        assert zh and pg.ROLE_ZH[code] == zh
    for m in a["main_images"]:
        m["role"] = "ingredient_source" if m["id"] == "M3" else m["role"]
    assert "成分与产地" in row(pg.build_advice(a), "M3") and ">ingredient_source<" not in pg.build_advice(a)
    assert "close" not in adv.ROLES and "收尾" not in pg.ROLE_ZH.values()
