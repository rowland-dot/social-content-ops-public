"""Issue 308: the directions page shows each studied post's own text, details, top comments and every original picture, each
opening at full size; its PDF can keep the original pixels.

Seam: the `directions` and `pdf` command lines of skills/builtin/xhs-reference-visual/scripts/plan_page.py, on a made-up post
folder laid out as the brand's outputs are (outputs/<brand>/<month plan>/帖子NN …/photo-scene/set-plan.md, the sets in
outputs/<brand>/品牌资料/对标笔记库/image-sets/). Expected values are the literals below, never read back from the script.
"""
from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "builtin" / "xhs-reference-visual"
SCRIPT = SKILL / "scripts" / "plan_page.py"

SET1 = "2026-12-12-胶原拿铁-1-一杯解锁胶原少女感！"
SET2 = "2026-12-12-胶原拿铁-2-老的一套"
SET3 = "2026-10-23-达人A-没有文件夹"  # an old study whose set folder is not found: only its overview picture is there
TEXT = "第一行  两个空格\n\n第三行 #胶原拿铁[话题]# 😭\n  缩进的一行 <尖括号> & 符号"
COMMENTS = [{"nickname": "网友1", "text": "好看  想买\n第二行", "likes": 12000}, {"nickname": "网友<6>", "text": "求链接 & 价格", "likes": 200},
            {"nickname": "网友3", "text": "三", "likes": 15}, {"nickname": "网友4", "text": "四", "likes": 15},
            {"nickname": "网友0", "text": "零", "likes": 3}]
POST = {"title": "30+也能嫩回去｜一杯解锁胶原少女感！", "text": TEXT, "posted": "2026-12-01 12:34", "likes": 12000, "saves": 683,
        "shares": 41, "comments": 77, "top_comments": COMMENTS}
SETS_HEAD = "| 图集 | 并排图 | 点赞 | 收藏 | 合计 | 借什么 |\n|---|---|---|---|---|---|\n"


@pytest.fixture
def post(tmp_path):
    brand = tmp_path / "outputs" / "Acme"
    photo = brand / "2026-12 月度计划" / "帖子04 12-11 一分钟胶原拿铁" / "photo-scene"
    (photo / "research-sets").mkdir(parents=True)
    image_sets = brand / "品牌资料" / "对标笔记库" / "image-sets"
    for name, count in ((SET1, 3), (SET2, 2)):
        (image_sets / name).mkdir(parents=True)
        for k in range(1, count + 1):
            Image.new("RGB", (60 + k, 80), (k * 40, 0, 0)).save(image_sets / name / f"{k:02d}.jpg")
        Image.new("RGB", (200, 80)).save(image_sets / name / "contact-sheet.jpg")
        Image.new("RGB", (200, 80)).save(photo / "research-sets" / f"{name}-图组.jpg")
    Image.new("RGB", (200, 80)).save(photo / "research-sets" / f"{SET3}-图组.jpg")
    (image_sets / SET1 / "post.json").write_text(json.dumps(POST, ensure_ascii=False), encoding="utf-8")
    plan = photo / "set-plan.md"
    plan.write_text(f"# 测试帖子\n\n## 研究的图集\n{SETS_HEAD}"
                    f"| 第1套 少女感 | {SET1}-图组.jpg | 1212 | 683 | 1895 | 家里的桌面 |\n"
                    f"| 第2套 老的 | {SET2}-图组.jpg | 9 | 8 | 17 | 超市货架 |\n"
                    f"| 第3套 更老的 | {SET3}-图组.jpg | 5 | 4 | 9 | 窗边 |\n", encoding="utf-8")
    return plan


def directions(plan: Path) -> str:
    proc = subprocess.run([sys.executable, str(SCRIPT), "directions", "--plan", str(plan), "--sets-folder", str(plan.parent / "research-sets")],
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return (plan.parent / "方向选择页.html").read_text(encoding="utf-8")


def article(page: str, letter: str) -> str:
    return re.search(rf'<article class="cover" data-direction="{letter}".*?</article>', page, re.S).group(0)


def texts(block: str, cls: str) -> list[str]:
    return [html.unescape(re.sub(r"<[^>]+>", "", m)) for m in re.findall(rf'<[a-z0-9]+ class="{cls}"[^>]*>(.*?)</[a-z0-9]+>', block, re.S)]


def test_the_set_shows_its_title_date_counts_and_the_text_exactly_as_written(post):
    a = article(directions(post), "A")
    assert texts(a, "post-title") == ["30+也能嫩回去｜一杯解锁胶原少女感！"]
    assert texts(a, "post-text") == [TEXT]
    facts = texts(a, "post-facts")[0]
    for must in ("2026-12-01 12:34", "点赞 12000", "收藏 683", "转发 41", "评论 77"):
        assert must in facts, (must, facts)


def test_the_five_most_liked_comments_show_with_their_likes_in_the_saved_order_unchanged(post):
    a = article(directions(post), "A")
    assert texts(a, "comment-who") == [c["nickname"] for c in COMMENTS]
    assert texts(a, "comment-text") == [c["text"] for c in COMMENTS]
    assert texts(a, "comment-likes") == [f"赞 {c['likes']}" for c in COMMENTS]


def originals_of(post: Path, name: str) -> Path:
    return post.parents[3] / "品牌资料" / "对标笔记库" / "image-sets" / name


def test_every_original_picture_shows_once_in_order_linked_where_it_already_is_and_nothing_is_copied(post):
    a = article(directions(post), "A")
    links = re.findall(r'<a class="original" href="([^"]+)"[^>]*><img src="([^"]+)"', a)
    assert all(href == src for href, src in links)
    assert all(not re.match(r"^(/|[A-Za-z]:|file:)", unquote(href)) for href, _ in links)   # relative to the page
    assert [(post.parent / unquote(h)).resolve() for h, _ in links] == [(originals_of(post, SET1) / f"{k:02d}.jpg").resolve() for k in (1, 2, 3)]
    assert "cover-image" not in a                    # the overview picture is not shown beside the same pictures
    assert 'target="_blank"' not in a
    assert not (post.parent / "原图").exists()       # no copies on disk


def test_an_old_set_shows_its_one_line_and_its_pictures_once_and_a_set_with_no_folder_shows_its_overview(post):
    page = directions(post)
    b, c = article(page, "B"), article(page, "C")
    assert texts(b, "not-saved") == ["这套研究时没存下帖子的正文和评论。"]
    assert len(re.findall(r'<a class="original"', b)) == 2 and "cover-image" not in b
    assert "超市货架" in b and "点赞 9" in b and not texts(b, "post-text")
    assert texts(c, "not-saved") == ["这套研究时没存下帖子的正文和评论。"]
    assert "cover-image" in c and f"{SET3}-图组.jpg" in unquote(c) and '<a class="original"' not in c
    assert ">A　第1套 少女感<" in page and ">B　第2套 老的<" in page and ">C　第3套 更老的<" in page  # the letters stay the set numbers


def test_a_click_opens_the_picture_large_on_the_same_page_and_moves_through_that_posts_pictures(post):
    sync = pytest.importorskip("playwright.sync_api")
    directions(post)
    url = (post.parent / "方向选择页.html").as_uri()
    with sync.sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context()
        pg = context.new_page()
        pg.goto(url)
        count = lambda: pg.inner_text(".viewer-count")
        shown = lambda: unquote(pg.get_attribute(".viewer-image", "src") or "")
        viewer = pg.locator(".viewer")
        assert not viewer.is_visible()
        pg.locator('article[data-direction="A"] a.original').nth(1).click()
        assert viewer.is_visible() and count() == "2 / 3" and shown().endswith(f"{SET1}/02.jpg")
        assert pg.url == url and len(context.pages) == 1          # same page, no new tab
        pg.keyboard.press("ArrowRight"); assert count() == "3 / 3"
        pg.keyboard.press("ArrowRight"); assert count() == "1 / 3" and shown().endswith("/01.jpg")   # wraps round
        pg.keyboard.press("ArrowLeft"); assert count() == "3 / 3"
        pg.click(".viewer-next"); assert count() == "1 / 3"
        pg.click(".viewer-prev"); assert count() == "3 / 3"
        box = pg.locator(".viewer-image").bounding_box()          # a swipe to the left is the next picture
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        pg.mouse.move(x + 100, y); pg.mouse.down(); pg.mouse.move(x - 100, y, steps=5); pg.mouse.up()
        assert count() == "1 / 3" and viewer.is_visible()
        pg.keyboard.press("Escape"); assert not viewer.is_visible()
        pg.locator('article[data-direction="A"] a.original').nth(0).click()
        pg.click(".viewer-close"); assert not viewer.is_visible()
        pg.locator('article[data-direction="B"] a.original').nth(1).click()
        assert count() == "2 / 2" and shown().endswith(f"{SET2}/02.jpg")    # B's own pictures only
        pg.mouse.click(3, 3); assert not viewer.is_visible()                # a click on the dark background closes it
        pg.locator('article[data-direction="A"] a.original').nth(0).click()
        pg.emulate_media(media="print"); assert not viewer.is_visible()     # never printed
        browser.close()


def test_the_pages_say_how_the_directions_page_and_its_pdf_are_built_and_that_the_study_saves_text_and_comments():
    picked = (SKILL / "references" / "photo-scene-picked-direction.md").read_text(encoding="utf-8")
    study = (SKILL / "references" / "photo-scene-topic-study.md").read_text(encoding="utf-8")
    assert "plan_page.py pdf" in picked and "--originals" in picked
    assert "post.json" in study and "--post-details" in study


def test_the_picked_direction_page_says_each_sets_pictures_show_once_and_open_large_on_the_same_page():
    picked = (SKILL / "references" / "photo-scene-picked-direction.md").read_text(encoding="utf-8")
    line = next((l for l in picked.splitlines() if "--originals" in l and "原话" in l), "")
    for must in ("原图只排一次", "在本页放大", "左右翻"):
        assert must in line, (must, line)


def test_item_7_every_set_the_study_saved_is_a_row_and_so_a_choice_and_none_is_left_out():
    picked = (SKILL / "references" / "photo-scene-picked-direction.md").read_text(encoding="utf-8")
    line = next((l for l in picked.splitlines() if "研究存下的每一套" in l), "")
    for must in ("`## 研究的图集`", "方向页", "借什么", "一套也不漏"):
        assert must in line, (must, line)


# --- the PDF keeps the original pixels ------------------------------------------------------------------------------------

BROWSERS = (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            "/mnt/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "/mnt/c/Program Files/Microsoft/Edge/Application/msedge.exe",
            "/mnt/c/Program Files/Google/Chrome/Application/chrome.exe")


@pytest.mark.skipif(not any(Path(b).exists() for b in BROWSERS) or not shutil.which("pdfimages"),
                    reason="needs Edge or Chrome to print and pdfimages to measure")
def test_pdf_originals_embeds_every_picture_at_its_own_pixels_and_allows_more_than_8_mb(tmp_path):
    (tmp_path / "refs").mkdir()
    tags = []
    for k in range(5):  # noisy JPEGs: about 2 MB each, so the PDF passes the old 8 MB limit
        Image.frombytes("RGB", (1200, 1600), os.urandom(1200 * 1600 * 3)).save(tmp_path / "refs" / f"card {k}.jpg", quality=95)
        tags.append(f'<img src="refs/card%20{k}.jpg" style="width:120px">')
    page = tmp_path / "方向选择页.html"
    page.write_text("<html><body>" + "".join(tags) + "</body></html>", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(SCRIPT), "pdf", "--page", str(page), "--originals"], capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    pdf = page.with_suffix(".pdf")
    assert pdf.stat().st_size > 8 * 1048576
    listed = subprocess.run(["pdfimages", "-list", str(pdf)], capture_output=True, text=True, timeout=60).stdout.splitlines()[2:]
    sizes = [tuple(int(x) for x in line.split()[3:5]) for line in listed if line.split()[2] == "image"]
    assert sizes == [(1200, 1600)] * 5


@pytest.mark.skipif(not any(Path(b).exists() for b in BROWSERS) or not shutil.which("pdfimages"),
                    reason="needs Edge or Chrome to print and pdfimages to measure")
def test_pdf_originals_keeps_the_pixels_of_a_webp_saved_under_a_jpg_name_and_embeds_it_compressed(tmp_path):
    # the study's pictures are WebP files named NN.jpg (seen on the 2026-12-12 latte study); the browser stores WebP uncompressed
    Image.new("RGB", (1080, 1440), (200, 180, 160)).save(tmp_path / "01.jpg", "WEBP", quality=90)
    page = tmp_path / "方向选择页.html"
    page.write_text('<html><body><img src="01.jpg" style="width:120px"></body></html>', encoding="utf-8")
    proc = subprocess.run([sys.executable, str(SCRIPT), "pdf", "--page", str(page), "--originals"], capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    listed = subprocess.run(["pdfimages", "-list", str(page.with_suffix(".pdf"))], capture_output=True, text=True, timeout=60).stdout.splitlines()[2:]
    rows = [line.split() for line in listed if line.split()[2] == "image"]
    assert [(int(r[3]), int(r[4]), r[8]) for r in rows] == [(1080, 1440, "jpeg")]
