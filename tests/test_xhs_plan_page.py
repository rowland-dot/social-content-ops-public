"""plan_page.py build: the photo-scene plan page, built from the set plan (issue 87).

Seam: the `build` and `covers` command lines of skills/builtin/xhs-reference-visual/scripts/plan_page.py, run on
example plans written for these tests. The plan layout under test is the one skills/builtin/xhs-reference-visual/
references/photo-scene-plan-page.md fixes (five headed tables, or the line 这套不用图标 in place of the icon list). The page is
read back with an HTML parser through the classes the script documents: each card is an element of class `card`
(data-card = the card), holding its plan cells (`v` spans with data-field) and a `figure.studied` holding the studied
set's image (`img.set-image`) and that set's row; each colour row is a `div.colour-row` with a `span.swatch`
(data-hex); each icon is a `div.icon-row`. Issue 88 adds the cover directions: each is an element of class `direction`
(data-direction = A, B or C) holding the table row's cells and a `figure.dir-set` with its studied set's image
(`img.dir-image`) and that set's row. The covers page (the `covers` command) is read back through `div.covers`, holding
one `article.cover` per direction with the drawn cover (`img.cover-image`), the label (`h3.cover-label`) and the
direction's row (`div.dir-row`). Issue 90 adds the set page (the `set` command): a `div.set` holding one `article.set-card`
per row of the 逐张计划 table in plan order (cover first), each with its label (`h3.set-label`), the drawn card
(`img.card-image`), the whole plan row (`div.plan-row`) and, for a card whose check file has 如实 lines, `span.not-passing`
and one `p.honest` per line.

Expected values are the literals written in the example plans below, never read back from the script.
"""

from __future__ import annotations

import base64
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "builtin" / "xhs-reference-visual" / "scripts" / "plan_page.py"
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")

SETS_HEAD = "| 图集 | 并排图 | 点赞 | 收藏 | 合计 | 借什么 |\n|---|---|---|---|---|---|\n"
CARDS_HEAD = ("| 卡 | 读者的问题 | 主体 | 场景和小事 | 道具 | 机位 | 短文案 | 包装角色 | 手和人物 | 借的图集 |\n"
              "|---|---|---|---|---|---|---|---|---|---|\n")
COLOURS_HEAD = "| 层级 | 颜色 | 覆盖的元素 |\n|---|---|---|\n"
ICONS_HEAD = "| 图标 | 意思 | 出现的卡 |\n|---|---|---|\n"

SETS_ROWS = (
    "| 套A（冷水化开） | oat-water-A.png | 3200 | 4100 | 7300 | 步骤卡的排法 & 小框 |\n"
    "| 套B（早餐台面） | oat-breakfast-B.png | 1500 | 2900 | 4400 | 封面构图 |\n"
    "| 套C（蓝杯特写） | oat-cup-C.png | 900 | 2100 | 3000 | 封面的特写 |\n"
    "| 套D（窗边下午茶） | oat-tea-D.png | 800 | 1700 | 2500 | 封面的光 |\n")
CARDS_ROWS = (
    "| 1 | 一份是多少？ | 打开的量勺 | 厨房台面，舀一勺 | 量勺、玻璃杯 | 俯拍 | 一勺就够 | 主角 | 手从右侧入画 | 套A（冷水化开） |\n"
    "| 2 | 冷水能化开吗？ | 玻璃杯 | 倒水，粉末在落 | 玻璃杯、勺子 | 平视 | 冷水也能化 <开> | 很小 | 无 | 套B（早餐台面） |\n")
COLOURS_ROWS = (
    "| 页头标题 | 暖橙 #F28C28 | 封面大标题、每张卡的页头 |\n"
    "| 对勾 | 青绿 #2FA58A | 每步完成的对勾 |\n")
DIRECTIONS_HEAD = ("| 方向 | 借的图集 | 角度 | 取景 | 领头 | 撞上的卡和改法 | 记忆点 | 和另外两个怎么不同 |\n"
                   "|---|---|---|---|---|---|---|---|\n")
AXES_LINE = "三个轴：角度、取景、领头"
DIRECTIONS_ROWS = (
    "| A | 套A（冷水化开） | 俯拍 | 近景 | 量勺里的粉 |  | 一勺粉倒进水里就化开，记住“不用搅” | 俯拍对平视和斜侧；近景对中景和特写；量勺里的粉领头，另两个是桌面和杯子 |\n"
    "| B | 套B（早餐台面） | 平视 | 中景 | 整个早餐台面 | 第 2 张：用了倒水的画面，选 B 则第 2 张改成勺子搅拌 | 满桌早餐里一杯清水，记住“早上顺手就能喝” | 平视对俯拍和斜侧；中景对近景和特写；整个早餐台面领头，另两个是粉和杯子 |\n"
    "| C | 套C（蓝杯特写） | 斜侧 45 度 | 特写 | 手里的杯子 |  | 一只握着的蓝杯，记住“随身带着喝” | 斜侧 45 度对俯拍和平视；特写对近景和中景；手里的杯子领头，另两个是粉和桌面 |\n"
    "| D | 套D（窗边下午茶） | 仰拍 | 远景 | 窗边的光 |  | 一扇窗和一只杯子，记住“下午也能喝” | 仰拍对俯拍、平视和斜侧；远景对近景、中景和特写；窗边的光领头，另三个是粉、桌面和杯子 |\n")
ICONS_ROWS = (
    "| 细线对勾，线条，线宽 2 | 这一步做完了 | 1、2 |\n"
    "| 水滴，填充 | 加水 | 2 |\n")


CANDIDATES_HEADING = "### 候选方向表（只留在计划文件里，不上计划页）"
CANDIDATES_TABLE = "| 候选 | 丢掉的理由 |\n|---|---|\n| 候选甲 | 太像别的套 |\n"


def plan_text(sets=SETS_ROWS, cards=CARDS_ROWS, colours=COLOURS_ROWS, icons: str | None = ICONS_ROWS,
              sets_head=SETS_HEAD, no_icons_line: str | None = None, directions: str | None = DIRECTIONS_ROWS,
              axes_line: str | None = AXES_LINE) -> str:
    """A made-up set plan with every fixed section of issue 123, in the fixed order."""
    axes = f"{axes_line}\n\n" if axes_line else ""
    directions_part = ("" if directions is None else
                       f"{axes}{DIRECTIONS_HEAD}{directions}\n{CANDIDATES_HEADING}\n{CANDIDATES_TABLE}")
    icons_part = (f"{ICONS_HEAD}{icons}" if icons is not None else (no_icons_line or ""))
    sections = [
        ("研究了哪一次", "测试：这篇帖子自己的主题，一次搜索。\n"),
        ("研究的图集", f"{sets_head}{sets}"),
        ("同一个家（厨房）", "一间亮亮的厨房。\n"),
        ("人物：同一个人，身份来源只有一张", "身份来源：`refs/identity.png`\n"),
        ("服装（早上）", "白 T 恤。\n"),
        ("人物真实感（手和脸）", "手上有指纹。\n"),
        ("逐张计划", f"{CARDS_HEAD}{cards}"),
        ("真实包装照片清单", "- `refs/pack.png`\n"),
        ("真实状态来源清单", "- `refs/state.png`\n"),
        ("封面方向", directions_part),
        ("字体体系（封面的字）", "字样：`refs/lettering.png`\n"),
        ("颜色和层级", "" if colours is None else f"{COLOURS_HEAD}{colours}"),
        ("图标清单", icons_part),
        ("上图逐字清单（全套）", "- 一勺就够\n"),
        ("已定的三件事（2026-10-29）", "- 一、二、三\n"),
        ("出图顺序（先封面）", "- 先封面，再按顺序\n"),
    ]
    if directions is None:
        sections = [x for x in sections if x[0] != "封面方向"]
    if colours is None:
        sections = [x for x in sections if x[0] != "颜色和层级"]
    if icons is None and not no_icons_line:
        sections = [x for x in sections if x[0] != "图标清单"]
    return "# 测试套系计划\n\n研究：测试用，不是真实帖子。\n\n" + "\n".join(f"## {n}\n{b}" for n, b in sections)


COMPANIONS = {
    "icon-list.md": "# 图标清单\n\n- 细线对勾：这一步做完了\n",
    "layout-plan-card_1-ABC.md": "# 封面版面计划\n\n- A 版：量勺在中间\n- B 版：台面在下半\n",
    "layout-plan-card_2.md": "# 卡 2 版面计划\n\n- 玻璃杯居中 <有尖括号>\n",
}


@pytest.fixture
def work(tmp_path):
    (tmp_path / "image-sets").mkdir()
    for name in ("oat-water-A.png", "oat-breakfast-B.png", "oat-cup-C.png", "oat-tea-D.png"):
        (tmp_path / "image-sets" / name).write_bytes(PNG)
    (tmp_path / "images").mkdir()
    for letter in "ABCD":
        (tmp_path / "images" / f"cover-{letter}.png").write_bytes(PNG)
    (tmp_path / "refs").mkdir()
    for name in ("identity", "pack", "state", "lettering"):
        (tmp_path / "refs" / f"{name}.png").write_bytes(PNG)
    for name, body in COMPANIONS.items():
        (tmp_path / name).write_text(body, encoding="utf-8")
    (tmp_path / "草稿.md").write_text(COPY, encoding="utf-8")
    (tmp_path / "先前的计划页.pdf").write_bytes(b"")  # these plans hold no picked direction, so the post was planned before issue 305
    return tmp_path


COPY = "# 🌿 测试标题｜冷水也能化\n\n第一段正文，讲一勺的量。\n\n第二段正文 <带尖括号>。\n\n#测试话题 #冷水冲泡\n"


def build(work: Path, text: str, *extra: str):
    plan = work / "set-plan.md"
    plan.write_text(text, encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPT), "build", "--plan", str(plan), *extra],
                          capture_output=True, text=True, timeout=120)






# ---- the page copies the plan --------------------------------------------------------------------

















class Doc(HTMLParser):
    """The plan page as the approved layout (the plan page the owner approved on 2026-10-30) shows it: a `.lead` box, a `nav` of links, then one `section`
    per file. `sections[i]` = {"id", "src", "items"}; items are in page order: ("h", level, text), ("table", rows) where each
    row is a list of cell texts (the header row first) and `swatches` holds the colours drawn in that table, ("p", text),
    ("li", text), ("figure", caption, src, filename)."""

    def __init__(self, page: str):
        super().__init__()
        self.sections: list[dict] = []
        self.nav: list[tuple[str, str]] = []
        self.lead = ""
        self.title = ""
        self._buf = None
        self._kind = None
        self._row = None
        self._table = None
        self._figure = None
        self._href = ""
        self._in = set()
        self.feed(page)

    def _items(self):
        return self.sections[-1]["items"]

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        self._in.add(tag)
        if tag == "title":
            self._buf, self._kind = "", "title"
        elif tag == "section":
            self.sections.append({"id": a.get("id"), "src": "", "items": []})
        elif "lead" in classes:
            self._buf, self._kind = "", "lead"
        elif "src" in classes:
            self._buf, self._kind = "", "src"
        elif tag == "nav":
            self._nav = True
        elif tag == "a" and "nav" in self._in:
            self._href, self._buf, self._kind = a.get("href"), "", "a"
        elif tag in ("h2", "h3", "h4", "h5", "p", "li"):
            self._buf, self._kind = "", tag
        elif tag == "table":
            self._table = {"rows": [], "swatches": []}
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._buf, self._kind = "", "cell"
        elif tag == "span" and "sw" in classes and self._table is not None:
            self._table["swatches"].append(re.search(r"#[0-9A-Fa-f]{6}", a.get("style", "")).group(0))
        elif tag == "figure":
            self._figure = {"caption": "", "src": "", "fn": ""}
        elif tag == "figcaption" and self._figure is not None:
            self._buf, self._kind = "", "figcaption"
        elif tag == "img" and self._figure is not None:
            self._figure["src"] = unquote(a.get("src", ""))
        elif "fn" in classes and self._figure is not None:
            self._buf, self._kind = "", "fn"

    def handle_endtag(self, tag):
        self._in.discard(tag)
        kind = self._kind
        if tag == "title" and kind == "title":
            self.title, self._buf, self._kind = self._buf, None, None
        elif kind == "lead" and tag == "div":
            self.lead, self._buf, self._kind = self._buf, None, None
        elif kind == "src" and tag == "div":
            self.sections[-1]["src"], self._buf, self._kind = self._buf, None, None
        elif kind == "a" and tag == "a":
            self.nav.append((self._href, self._buf)); self._buf, self._kind = None, None
        elif kind in ("h2", "h3", "h4", "h5") and tag == kind:
            self._items().append(("h", int(kind[1]), self._buf)); self._buf, self._kind = None, None
        elif kind in ("p", "li") and tag == kind:
            self._items().append((kind, self._buf)); self._buf, self._kind = None, None
        elif kind == "cell" and tag in ("td", "th"):
            self._row.append(self._buf); self._buf, self._kind = None, None
        elif tag == "tr" and self._row is not None:
            self._table["rows"].append(self._row); self._row = None
        elif tag == "table" and self._table is not None:
            self._items().append(("table", self._table["rows"], self._table["swatches"])); self._table = None
        elif kind == "figcaption" and tag == "figcaption":
            self._figure["caption"], self._buf, self._kind = self._buf, None, None
        elif kind == "fn" and tag == "div":
            self._figure["fn"], self._buf, self._kind = self._buf, None, None
        elif tag == "figure" and self._figure is not None:
            f = self._figure
            self._items().append(("figure", f["caption"], f["src"], f["fn"])); self._figure = None

    def handle_data(self, data):
        if self._buf is not None:
            self._buf += data

    # --- reading helpers
    def plan(self) -> dict:
        return next(s for s in self.sections if s["id"] == "plan")

    def table_under(self, heading: str, section: int | None = None) -> list[dict]:
        """The rows (as dicts keyed by the header) of the first table after the heading containing `heading`."""
        items, seen = (self.plan() if section is None else self.sections[section])["items"], False
        for item in items:
            if item[0] == "h" and heading in item[2]:
                seen = True
            elif seen and item[0] == "table":
                head, *rows = item[1]
                return [dict(zip(head, r)) for r in rows]
            elif seen and item[0] == "h":
                break
        return []

    def swatches_under(self, heading: str) -> list[str]:
        seen = False
        for item in self.plan()["items"]:
            if item[0] == "h" and heading in item[2]:
                seen = True
            elif seen and item[0] == "table":
                return item[2]
        return []

    def headings(self, level: int = 3) -> list[str]:
        return [i[2] for i in self.plan()["items"] if i[0] == "h" and i[1] == level]


def ok(work: Path, text: str, *extra: str) -> Doc:
    proc = build(work, text, *extra)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return Doc((work / "计划页-审批稿.html").read_text(encoding="utf-8"))


def whole(work: Path, text: str | None = None) -> Doc:
    return ok(work, text or plan_text(), "--sets-folder", str(work / "image-sets"))


def stops_at(page: Doc, heading: str) -> list[tuple]:
    """The items of the plan section between the `## ` heading containing `heading` and the next one."""
    items, out, seen = page.plan()["items"], [], False
    for item in items:
        if item[0] == "h" and item[1] == 3:
            if seen:
                break
            seen = heading in item[2]
        elif seen:
            out.append(item)
    return out


# ---- the page copies the plan, in the layout Ro approved (the plan page the owner approved on 2026-10-30) ------------------------


def test_every_cell_of_every_card_row_is_on_the_page_exactly_as_written(work):
    page = whole(work)
    rows = page.table_under("逐张计划")
    assert [r["卡"] for r in rows] == ["1", "2"]
    assert rows[0] == {
        "卡": "1", "读者的问题": "一份是多少？", "主体": "打开的量勺", "场景和小事": "厨房台面，舀一勺",
        "道具": "量勺、玻璃杯", "机位": "俯拍", "短文案": "一勺就够", "包装角色": "主角",
        "手和人物": "手从右侧入画", "借的图集": "套A（冷水化开）"}
    assert rows[1]["短文案"] == "冷水也能化 <开>"
    assert rows[1]["读者的问题"] == "冷水能化开吗？"


def test_the_tables_are_drawn_as_tables_not_as_raw_pipe_text(work):
    proc = build(work, plan_text(), "--sets-folder", str(work / "image-sets"))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    html_text = (work / "计划页-审批稿.html").read_text(encoding="utf-8")
    assert not re.search(r"^\s*\|", html_text, re.M) and "|---" not in html_text
    assert html_text.count("<table") >= 5
    assert len([i for i in Doc(html_text).plan()["items"] if i[0] == "table"]) >= 4


def test_each_studied_set_is_a_table_row_and_its_side_by_side_image_follows_the_section(work):
    page = whole(work)
    rows = page.table_under("研究的图集")
    assert rows[0] == {"图集": "套A（冷水化开）", "并排图": "oat-water-A.png", "点赞": "3200", "收藏": "4100",
                      "合计": "7300", "借什么": "步骤卡的排法 & 小框"}
    assert rows[1]["合计"] == "4400"
    figures = [i for i in stops_at(page, "研究的图集") if i[0] == "figure"]
    assert [f[1] for f in figures][:2] == ["套A（冷水化开）（并排图）", "套B（早餐台面）（并排图）"]
    assert figures[0][2].endswith("image-sets/oat-water-A.png") and figures[0][3] == "oat-water-A.png"
    assert figures[1][2].endswith("image-sets/oat-breakfast-B.png")


def test_each_colour_row_has_a_swatch_with_that_rows_hex_value_and_its_words(work):
    page = whole(work)
    assert page.swatches_under("颜色和层级") == ["#F28C28", "#2FA58A"]
    rows = page.table_under("颜色和层级")
    assert rows[0] == {"层级": "页头标题", "颜色": "暖橙 #F28C28", "覆盖的元素": "封面大标题、每张卡的页头"}
    assert rows[1]["层级"] == "对勾"


def test_each_icon_appears_with_its_description_and_its_one_meaning(work):
    rows = whole(work).table_under("图标清单")
    assert rows[0] == {"图标": "细线对勾，线条，线宽 2", "意思": "这一步做完了", "出现的卡": "1、2"}
    assert rows[1]["意思"] == "加水"


def test_a_plan_that_says_the_set_uses_no_icons_shows_that_line_instead_of_a_list(work):
    page = ok(work, plan_text(icons=None, no_icons_line="这套不用图标"), "--sets-folder", str(work / "image-sets"))
    assert page.table_under("图标清单") == []
    assert ("p", "这套不用图标") in stops_at(page, "图标清单")


def test_the_page_is_written_beside_the_plan_with_relative_image_paths(work):
    proc = build(work, plan_text(), "--sets-folder", str(work / "image-sets"))
    assert proc.returncode == 0, proc.stderr
    page_file = work / "计划页-审批稿.html"
    assert page_file.is_file()
    assert str(page_file) in proc.stdout
    page = Doc(page_file.read_text(encoding="utf-8"))
    figures = [i for s in page.sections for i in s["items"] if i[0] == "figure"]
    assert figures
    for _, _, src, _ in figures:
        assert not re.match(r"^(/|[A-Za-z]:|file:)", src), src
        assert (page_file.parent / src).resolve().is_file()


def test_the_sets_folder_defaults_to_image_sets_beside_the_plan_and_an_output_path_is_honoured(work):
    out = work / "elsewhere" / "page.html"
    proc = build(work, plan_text(), "-o", str(out))
    assert proc.returncode == 0, proc.stderr
    page = Doc(out.read_text(encoding="utf-8"))
    first = next(i for i in page.plan()["items"] if i[0] == "figure")
    assert (out.parent / first[2]).resolve().is_file()


def test_each_cover_direction_is_a_row_of_the_directions_table_exactly_as_written(work):
    page = whole(work)
    rows = page.table_under("封面方向")
    assert [r["方向"] for r in rows] == ["A", "B", "C", "D"]
    assert rows[0] == {
        "方向": "A", "借的图集": "套A（冷水化开）", "角度": "俯拍", "取景": "近景", "领头": "量勺里的粉", "撞上的卡和改法": "",
        "记忆点": "一勺粉倒进水里就化开，记住“不用搅”",
        "和另外两个怎么不同": "俯拍对平视和斜侧；近景对中景和特写；量勺里的粉领头，另两个是桌面和杯子"}
    assert rows[1]["撞上的卡和改法"] == "第 2 张：用了倒水的画面，选 B 则第 2 张改成勺子搅拌"
    assert rows[2]["角度"] == "斜侧 45 度"
    assert [r["借的图集"] for r in rows] == ["套A（冷水化开）", "套B（早餐台面）", "套C（蓝杯特写）", "套D（窗边下午茶）"]
    studied = {r["图集"]: r for r in page.table_under("研究的图集")}
    assert studied["套C（蓝杯特写）"] == {"图集": "套C（蓝杯特写）", "并排图": "oat-cup-C.png", "点赞": "900", "收藏": "2100",
                                       "合计": "3000", "借什么": "封面的特写"}


def test_each_direction_memory_point_appears_on_the_plan_page_exactly_as_written(work):
    rows = whole(work).table_under("封面方向")
    assert [r["记忆点"] for r in rows] == [
        "一勺粉倒进水里就化开，记住“不用搅”", "满桌早餐里一杯清水，记住“早上顺手就能喝”", "一只握着的蓝杯，记住“随身带着喝”",
        "一扇窗和一只杯子，记住“下午也能喝”"]


def test_the_axes_line_and_each_kept_directions_how_it_differs_line_are_on_the_plan_page_unchanged(work):
    page = whole(work)
    assert ("p", "三个轴：角度、取景、领头") in stops_at(page, "封面方向")
    assert [r["和另外两个怎么不同"] for r in page.table_under("封面方向")] == [
        "俯拍对平视和斜侧；近景对中景和特写；量勺里的粉领头，另两个是桌面和杯子",
        "平视对俯拍和斜侧；中景对近景和特写；整个早餐台面领头，另两个是粉和杯子",
        "斜侧 45 度对俯拍和平视；特写对近景和中景；手里的杯子领头，另两个是粉和桌面",
        "仰拍对俯拍、平视和斜侧；远景对近景、中景和特写；窗边的光领头，另三个是粉、桌面和杯子"]


def test_a_mixed_row_does_not_appear_on_the_plan_page_and_does_not_break_the_build(work):
    page = ok(work, plan_text(directions=DIRECTIONS_ROWS + MIX_ROW), "--sets-folder", str(work / "image-sets"))
    assert [r["方向"] for r in page.table_under("封面方向")] == ["A", "B", "C", "D"]


# ---- an unreadable plan stops the build, naming the section and the row --------------------------


def fails(work: Path, text: str, *needles: str):
    proc = build(work, text, "--sets-folder", str(work / "image-sets"))
    assert proc.returncode == 2, proc.stdout + proc.stderr
    for needle in needles:
        assert needle in proc.stderr, (needle, proc.stderr)
    assert not (work / "计划页-审批稿.html").exists()


def test_a_card_naming_a_studied_set_that_is_not_in_the_table_stops_the_build(work):
    bad = CARDS_ROWS.replace("套B（早餐台面）", "套Z（没有这套）")
    fails(work, plan_text(cards=bad), "逐张计划", "卡 2", "套Z（没有这套）", "研究的图集")


def test_a_studied_set_image_that_is_not_on_disk_stops_the_build(work):
    (work / "image-sets" / "oat-breakfast-B.png").unlink()
    fails(work, plan_text(), "研究的图集", "套B（早餐台面）", "oat-breakfast-B.png")


def test_a_colour_row_without_a_valid_hex_value_stops_the_build(work):
    for bad_cell in ("暖橙", "暖橙 #F28C2", "暖橙 #GG8C28"):
        bad = COLOURS_ROWS.replace("暖橙 #F28C28", bad_cell)
        fails(work, plan_text(colours=bad), "颜色和层级", "页头标题")


def test_a_missing_colour_table_stops_the_build(work):
    fails(work, plan_text(colours=None), "颜色和层级")


def test_a_missing_icon_list_with_no_no_icons_line_stops_the_build(work):
    fails(work, plan_text(icons=None), "图标清单")


def test_a_wrong_header_stops_the_build_naming_the_section(work):
    fails(work, plan_text(sets_head=SETS_HEAD.replace("并排图", "图片")), "研究的图集", "表头")


def test_a_card_row_with_the_wrong_number_of_cells_stops_the_build_naming_the_row(work):
    bad = CARDS_ROWS.replace("| 俯拍 |", "|")
    fails(work, plan_text(cards=bad), "逐张计划", "卡 1")


def test_an_empty_borrowed_set_cell_stops_the_build(work):
    bad = CARDS_ROWS.replace("套B（早餐台面） |", " |")
    fails(work, plan_text(cards=bad), "逐张计划", "卡 2", "借的图集")


def test_a_side_by_side_image_cell_with_a_path_in_it_stops_the_build(work):
    bad = SETS_ROWS.replace("oat-breakfast-B.png", "../elsewhere/oat-breakfast-B.png")
    fails(work, plan_text(sets=bad), "研究的图集", "套B（早餐台面）", "文件名")


def test_two_studied_set_rows_with_the_same_name_stop_the_build(work):
    bad = SETS_ROWS.replace("套B（早餐台面）", "套A（冷水化开）")
    fails(work, plan_text(sets=bad), "研究的图集", "套A（冷水化开）", "同一个图集名")


# ---- issue 88: the three cover directions on the plan page ---------------------------------------




def test_a_plan_without_the_cover_directions_table_stops_the_build(work):
    fails(work, plan_text(directions=None), "封面方向")


def test_a_direction_naming_a_set_that_is_not_in_the_studied_sets_table_stops_the_build_naming_the_row(work):
    bad = DIRECTIONS_ROWS.replace("套C（蓝杯特写）", "套Z（没有这套）")
    fails(work, plan_text(directions=bad), "封面方向", "方向 C", "套Z（没有这套）", "研究的图集")


def test_two_directions_naming_the_same_set_stop_the_build_naming_both_rows(work):
    bad = DIRECTIONS_ROWS.replace("套C（蓝杯特写）", "套B（早餐台面）")
    fails(work, plan_text(directions=bad), "封面方向", "方向 C", "套B（早餐台面）", "方向 B", "同一个图集")


@pytest.mark.parametrize("cell,old", [("角度", "平视"), ("取景", "中景"), ("领头", "整个早餐台面")])
def test_a_direction_with_an_empty_angle_framing_or_lead_stops_the_build_naming_the_row_and_the_cell(work, cell, old):
    bad = DIRECTIONS_ROWS.replace(f"| {old} |", "|  |")
    fails(work, plan_text(directions=bad), "封面方向", "方向 B", cell)


def test_directions_that_share_angle_framing_and_lead_together_are_not_four_directions_and_stop_the_build(work):
    bad = DIRECTIONS_ROWS.replace("| 斜侧 45 度 | 特写 | 手里的杯子 |", "| 俯拍 | 近景 | 量勺里的粉 |")
    fails(work, plan_text(directions=bad), "封面方向", "方向 C", "方向 A", "角度")


def test_fewer_than_four_studied_sets_stop_the_build_instead_of_reusing_or_inventing_a_direction(work):
    three_sets = "".join(SETS_ROWS.splitlines(keepends=True)[:3])
    three_directions = "".join(DIRECTIONS_ROWS.splitlines(keepends=True)[:3])
    fails(work, plan_text(sets=three_sets, directions=three_directions), "研究的图集", "不足四套")


def test_directions_must_be_exactly_a_b_c_and_d(work):
    fails(work, plan_text(directions=DIRECTIONS_ROWS.replace("| D |", "| E |")), "封面方向", "A、B、C、D")


# ---- issue 88: the covers page (the three drawn covers side by side) -----------------------------


class CoversPage(HTMLParser):
    """div.covers holds one article.cover per direction: h3.cover-label, img.cover-image, div.dir-row cells."""

    def __init__(self, page: str):
        super().__init__()
        self.covers: list[dict] = []
        self.has_covers_block = False
        self.container: list[str] = []
        self._in_label = False
        self._field = None
        self._buffer = ""
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if "covers" in classes:
            self.has_covers_block = True
            self.container = classes
        if "cover" in classes:
            self.covers.append({"direction": a.get("data-direction"), "label": "", "img": None, "row": {}})
        if "cover-label" in classes:
            self._in_label = True
        if tag == "img" and "cover-image" in classes and self.covers:
            self.covers[-1]["img"] = a.get("src")
        if "v" in classes and a.get("data-field") and self.covers:
            self._field, self._buffer = a["data-field"], ""

    def handle_endtag(self, tag):
        if tag == "h3":
            self._in_label = False
        if self._field and tag == "span":
            self.covers[-1]["row"][self._field] = self._buffer
            self._field = None

    def handle_data(self, data):
        if self._in_label:
            self.covers[-1]["label"] += data
        elif self._field:
            self._buffer += data


def covers(work: Path, text: str, *extra: str):
    plan = work / "set-plan.md"
    plan.write_text(text, encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPT), "covers", "--plan", str(plan), *extra],
                          capture_output=True, text=True, timeout=120)


def test_the_covers_page_shows_the_four_covers_labelled_a_b_c_d_each_with_its_row_as_written(work):
    proc = covers(work, plan_text())
    assert proc.returncode == 0, proc.stdout + proc.stderr
    page_file = work / "封面对比页.html"
    assert str(page_file) in proc.stdout
    page = CoversPage(page_file.read_text(encoding="utf-8"))
    assert page.has_covers_block
    assert [c["direction"] for c in page.covers] == ["A", "B", "C", "D"]
    assert [c["label"].strip() for c in page.covers] == ["A", "B", "C", "D"]
    for cover, letter in zip(page.covers, "ABCD"):
        src = unquote(cover["img"])
        assert src.endswith(f"images/cover-{letter}.png")
        assert not re.match(r"^(/|[A-Za-z]:|file:)", src), src
        assert (page_file.parent / src).resolve().is_file()
    assert page.covers[1]["row"] == {
        "方向": "B", "借的图集": "套B（早餐台面）", "角度": "平视", "取景": "中景", "领头": "整个早餐台面",
        "撞上的卡和改法": "第 2 张：用了倒水的画面，选 B 则第 2 张改成勺子搅拌",
        "记忆点": "满桌早餐里一杯清水，记住“早上顺手就能喝”",
        "和另外两个怎么不同": "平视对俯拍和斜侧；中景对近景和特写；整个早餐台面领头，另两个是粉和杯子"}
    assert page.covers[0]["row"]["撞上的卡和改法"] == ""
    assert page.covers[2]["row"]["领头"] == "手里的杯子"
    assert page.covers[3]["row"]["领头"] == "窗边的光"


def test_the_covers_page_accepts_other_image_types_and_an_images_folder_and_an_output_path(work):
    (work / "drawn").mkdir()
    for letter, ext in zip("ABCD", ("jpg", "webp", "png", "jpeg")):
        (work / "drawn" / f"cover-{letter}.{ext}").write_bytes(PNG)
    out = work / "elsewhere" / "covers.html"
    proc = covers(work, plan_text(), "--images-folder", str(work / "drawn"), "-o", str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    page = CoversPage(out.read_text(encoding="utf-8"))
    assert [unquote(c["img"]).rsplit(".", 1)[1] for c in page.covers] == ["jpg", "webp", "png", "jpeg"]
    assert all((out.parent / unquote(c["img"])).resolve().is_file() for c in page.covers)


def test_a_missing_cover_image_stops_the_covers_page_naming_the_direction(work):
    (work / "images" / "cover-B.png").unlink()
    proc = covers(work, plan_text())
    assert proc.returncode == 2
    assert "方向 B" in proc.stderr and "cover-B" in proc.stderr
    assert not (work / "封面对比页.html").exists()


def test_a_bad_direction_row_stops_the_covers_page_naming_the_row(work):
    bad = DIRECTIONS_ROWS.replace("| 俯拍 | 近景 |", "| 俯拍 |  |")
    proc = covers(work, plan_text(directions=bad))
    assert proc.returncode == 2
    assert "封面方向" in proc.stderr and "方向 A" in proc.stderr and "取景" in proc.stderr
    assert not (work / "封面对比页.html").exists()


class SetPage(HTMLParser):
    """div.set holds one article.set-card per plan row: h3.set-label, img.card-image, div.plan-row cells, honest lines."""

    def __init__(self, page: str):
        super().__init__()
        self.cards: list[dict] = []
        self.has_set_block = False
        self.container: list[str] = []
        self._target = None
        self._field = None
        self._buffer = ""
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if "set" in classes:
            self.has_set_block = True
            self.container = classes
        if "set-card" in classes:
            self.cards.append({"card": a.get("data-card"), "label": "", "img": None, "row": {}, "not_passing": False,
                               "honest": []})
        if not self.cards:
            return
        if "set-label" in classes:
            self._target = "label"
        if tag == "img" and "card-image" in classes:
            self.cards[-1]["img"] = a.get("src")
        if "not-passing" in classes:
            self.cards[-1]["not_passing"] = True
        if "honest" in classes:
            self._target, self._buffer = "honest", ""
        if "v" in classes and a.get("data-field"):
            self._field, self._buffer = a["data-field"], ""

    def handle_endtag(self, tag):
        if tag == "h3" and self._target == "label":
            self._target = None
        if tag == "p" and self._target == "honest":
            self.cards[-1]["honest"].append(self._buffer)
            self._target = None
        if self._field and tag == "span":
            self.cards[-1]["row"][self._field] = self._buffer
            self._field = None

    def handle_data(self, data):
        if self._target == "label":
            self.cards[-1]["label"] += data
        elif self._target == "honest" or self._field:
            self._buffer += data


HONEST_LINES = ["包装约占画面 1/4（计划 ≤1/8）", "手从左侧入画（计划：右侧）"]
SET_CHECK = "# 整套检查\n\n" + "".join(f"## {name}\n- 并排看过：一致。\n\n" for name in (  # issue 143: the set page waits for set.md
    "标题的位置和字体", "正文的位置和字号", "图标全有或全无", "每只手数过手指", "手和身体的透视与比例",
    "包装只在封面当主角", "每张卡的照片各不相同并画出卡上的字说到的东西", "整套色调和封面一致"))


CARD_SECTIONS = "\n## 商品真实大小\n- 宽 12 cm，高 18 cm，对着手掌比过。\n\n## 摆放和握法\n- 站得住，握得住。\n"  # issue 175


def write_set_check(folder: Path, cards: int = 2) -> None:
    """The set check plus, for every card, a check file answering the two issue 175 sections (added after any text already there)."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "set.md").write_text(SET_CHECK, encoding="utf-8")
    for n in range(1, cards + 1):
        card = folder / f"card-{n}.md"
        card.write_text((card.read_text(encoding="utf-8") if card.is_file() else f"# 卡 {n} 检查\n") + CARD_SECTIONS, encoding="utf-8")


@pytest.fixture
def drawn(work):
    """Both cards drawn; card 2 has a check file with two 如实 lines, card 1 a check file with an empty 如实 section."""
    for card in ("1", "2"):
        (work / "images" / f"card-{card}.png").write_bytes(PNG)
    (work / "checks").mkdir()
    (work / "checks" / "card-2.md").write_text(
        "# 卡 2 检查\n\n## 通过\n- 手：五指\n\n## 如实\n" + "\n".join(f"- {x}" for x in HONEST_LINES) + "\n",
        encoding="utf-8")
    (work / "checks" / "card-1.md").write_text("# 卡 1 检查\n\n## 如实\n\n", encoding="utf-8")
    write_set_check(work / "checks")
    return work


def setpage(work: Path, text: str, *extra: str):
    plan = work / "set-plan.md"
    plan.write_text(text, encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPT), "set", "--plan", str(plan), *extra],
                          capture_output=True, text=True, timeout=120)


def test_the_set_page_shows_every_card_in_plan_order_cover_first_each_beside_its_row_as_written(drawn):
    proc = setpage(drawn, plan_text())
    assert proc.returncode == 0, proc.stdout + proc.stderr
    page_file = drawn / "整套并排页.html"
    assert str(page_file) in proc.stdout
    page = SetPage(page_file.read_text(encoding="utf-8"))
    assert page.has_set_block
    assert [c["card"] for c in page.cards] == ["1", "2"]
    for card, name in zip(page.cards, ("card-1.png", "card-2.png")):
        src = unquote(card["img"])
        assert src == f"images/{name}"
        assert not re.match(r"^(/|[A-Za-z]:|file:)", src), src
        assert (page_file.parent / src).resolve().is_file()
    assert page.cards[0]["label"].strip() == "1"
    assert page.cards[1]["row"] == {
        "卡": "2", "读者的问题": "冷水能化开吗？", "主体": "玻璃杯", "场景和小事": "倒水，粉末在落",
        "道具": "玻璃杯、勺子", "机位": "平视", "短文案": "冷水也能化 <开>", "包装角色": "很小", "手和人物": "无",
        "借的图集": "套B（早餐台面）"}


def test_a_card_with_honest_report_lines_is_marked_not_passing_with_the_lines_as_written_and_a_clean_card_is_not(drawn):
    assert setpage(drawn, plan_text()).returncode == 0
    page = SetPage((drawn / "整套并排页.html").read_text(encoding="utf-8"))
    assert page.cards[1]["not_passing"] is True
    assert page.cards[1]["honest"] == HONEST_LINES
    assert page.cards[0]["not_passing"] is False and page.cards[0]["honest"] == []


def test_the_set_page_honours_the_images_checks_and_output_options(work):
    (work / "drawn").mkdir()
    (work / "drawn" / "card-1.jpg").write_bytes(PNG)
    (work / "drawn" / "card-2.webp").write_bytes(PNG)
    write_set_check(work / "only-set-check")  # the set check and a check file for each card
    out = work / "elsewhere" / "set.html"
    proc = setpage(work, plan_text(), "--images-folder", str(work / "drawn"), "--checks-folder", str(work / "only-set-check"),
                   "-o", str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    page = SetPage(out.read_text(encoding="utf-8"))
    assert [unquote(c["img"]).rsplit(".", 1)[1] for c in page.cards] == ["jpg", "webp"]
    assert all(not c["not_passing"] for c in page.cards)
    assert all((out.parent / unquote(c["img"])).resolve().is_file() for c in page.cards)


def test_a_card_in_the_plan_with_no_image_stops_the_set_page_naming_the_card(drawn):
    (drawn / "images" / "card-2.png").unlink()
    proc = setpage(drawn, plan_text())
    assert proc.returncode == 2
    assert "卡 2" in proc.stderr and "card-2" in proc.stderr
    assert not (drawn / "整套并排页.html").exists()


def test_two_images_for_one_card_stop_the_set_page_naming_the_card(drawn):
    (drawn / "images" / "card-1.jpg").write_bytes(PNG)
    proc = setpage(drawn, plan_text())
    assert proc.returncode == 2 and "卡 1" in proc.stderr
    assert not (drawn / "整套并排页.html").exists()


def test_tries_of_one_card_in_images_tries_do_not_count_as_a_second_image_for_the_card(drawn):  # issue 162
    tries = drawn / "images" / "tries"
    tries.mkdir()
    for name in ("card-1-try1.png", "card-1-try2.png", "card-2-try1.png"):
        (tries / name).write_bytes(PNG)
    proc = setpage(drawn, plan_text())
    assert proc.returncode == 0, proc.stdout + proc.stderr
    page = SetPage((drawn / "整套并排页.html").read_text(encoding="utf-8"))
    assert [unquote(c["img"]) for c in page.cards] == ["images/card-1.png", "images/card-2.png"]


def test_a_missing_plan_table_stops_the_set_page(drawn):
    proc = setpage(drawn, "# 空计划\n\n没有表。\n")
    assert proc.returncode == 2 and "逐张计划" in proc.stderr
    assert not (drawn / "整套并排页.html").exists()


def test_a_missing_plan_file_exits_2(work):
    proc = subprocess.run([sys.executable, str(SCRIPT), "build", "--plan", str(work / "nope.md")],
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 2 and "plan not found" in proc.stderr


def test_the_video_storyboard_command_is_untouched():
    text = (ROOT / "skills" / "shared" / "scripts" / "storyboard_page.py").read_text(encoding="utf-8")
    assert 'COLUMNS = ["镜", "时间", "口播", "画面", "来源", "分镜图", "备注"]' in text
    assert "plan_page" not in text




def test_a_direction_with_an_empty_memory_point_stops_the_build_naming_the_row(work):
    bad = DIRECTIONS_ROWS.replace("满桌早餐里一杯清水，记住“早上顺手就能喝”", "")
    fails(work, plan_text(directions=bad), "封面方向", "方向 B", "记忆点")


# ---- issue 99: declared axes, pairwise difference, mixed picks -----------------------------------

MIX_ROW = ("| A+C | 套A（冷水化开）、套C（蓝杯特写） | 俯拍 | 特写 | 手里的杯子 |  | 一只握着的杯子在俯拍里，记住“握杯就化开” "
           "| 角度取自 A，取景和领头取自 C |\n")
MIX_DIFFERS = "角度取自 A，取景和领头取自 C"




def test_a_plan_without_the_axes_line_stops_the_build(work):
    fails(work, plan_text(axes_line=None), "封面方向", "三个轴：")


@pytest.mark.parametrize("axis,old,new", [("角度", "| 平视 |", "| 俯拍 |"), ("取景", "| 中景 |", "| 近景 |"),
                                          ("领头", "| 整个早餐台面 |", "| 量勺里的粉 |")])
def test_two_kept_directions_sharing_one_axis_value_stop_the_build_naming_both_rows_and_the_axis(work, axis, old, new):
    assert old in DIRECTIONS_ROWS
    fails(work, plan_text(directions=DIRECTIONS_ROWS.replace(old, new)), "封面方向", "方向 B", "方向 A", axis)


def test_an_empty_how_it_differs_line_stops_the_build_naming_the_row(work):
    bad = DIRECTIONS_ROWS.replace("平视对俯拍和斜侧；中景对近景和特写；整个早餐台面领头，另两个是粉和杯子", "")
    fails(work, plan_text(directions=bad), "封面方向", "方向 B", "和另外两个怎么不同")




def test_a_row_after_d_that_is_not_a_mix_of_the_letters_stops_the_build(work):
    fails(work, plan_text(directions=DIRECTIONS_ROWS + MIX_ROW.replace("A+C", "E")), "封面方向", "混合", "E")


def test_a_mixed_row_naming_a_set_that_is_not_studied_stops_the_build_naming_the_row(work):
    bad = MIX_ROW.replace("套C（蓝杯特写）", "套Z（没有这套）")
    fails(work, plan_text(directions=DIRECTIONS_ROWS + bad), "封面方向", "方向 A+C", "套Z（没有这套）")


@pytest.fixture
def mixed(work):
    (work / "images" / "cover-A+C.png").write_bytes(PNG)
    return work


def test_the_plain_covers_page_still_shows_a_b_c_d_only_when_the_plan_has_a_mixed_row(mixed):
    proc = covers(mixed, plan_text(directions=DIRECTIONS_ROWS + MIX_ROW))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    page = CoversPage((mixed / "封面对比页.html").read_text(encoding="utf-8"))
    assert [c["direction"] for c in page.covers] == ["A", "B", "C", "D"]


def test_covers_mix_shows_the_mixed_cover_alone_with_its_row_unchanged(mixed):
    proc = covers(mixed, plan_text(directions=DIRECTIONS_ROWS + MIX_ROW), "--mix", "A+C")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    html_text = (mixed / "封面对比页.html").read_text(encoding="utf-8")
    assert '<p class="axes">三个轴：角度、取景、领头</p>' in html_text
    page = CoversPage(html_text)
    assert [c["direction"] for c in page.covers] == ["A+C"]
    assert page.covers[0]["label"].strip() == "A+C"
    assert unquote(page.covers[0]["img"]).endswith("images/cover-A+C.png")
    assert page.covers[0]["row"] == {
        "方向": "A+C", "借的图集": "套A（冷水化开）、套C（蓝杯特写）", "角度": "俯拍", "取景": "特写", "领头": "手里的杯子",
        "撞上的卡和改法": "", "记忆点": "一只握着的杯子在俯拍里，记住“握杯就化开”", "和另外两个怎么不同": MIX_DIFFERS}


@pytest.mark.parametrize("label", ["B", "D", "A+B", "A"])
def test_covers_mix_with_a_plain_letter_or_a_label_not_in_the_table_stops_with_exit_2(mixed, label):
    proc = covers(mixed, plan_text(directions=DIRECTIONS_ROWS + MIX_ROW), "--mix", label)
    assert proc.returncode == 2 and label in proc.stderr
    assert not (mixed / "封面对比页.html").exists()


def test_covers_mix_without_exactly_one_mixed_cover_image_stops_naming_the_label(mixed):
    (mixed / "images" / "cover-A+C.png").unlink()
    proc = covers(mixed, plan_text(directions=DIRECTIONS_ROWS + MIX_ROW), "--mix", "A+C")
    assert proc.returncode == 2 and "cover-A+C" in proc.stderr


# ---- issue 123: the page shows the whole plan and its companion files in the approved layout -----

FIXED_HEADINGS = [
    "研究了哪一次", "研究的图集", "同一个家（厨房）", "人物：同一个人，身份来源只有一张", "服装（早上）",
    "人物真实感（手和脸）", "逐张计划", "真实包装照片清单", "真实状态来源清单", "封面方向", "字体体系（封面的字）",
    "颜色和层级", "图标清单", "上图逐字清单（全套）", "已定的三件事（2026-10-29）", "出图顺序（先封面）"]
FILE_ORDER = ["set-plan.md", "icon-list.md", "layout-plan-card_1-ABC.md", "layout-plan-card_2.md"]




















def test_the_page_shows_the_plan_and_each_companion_file_in_the_fixed_order_as_sections(work):
    page = whole(work)
    assert [s["id"] for s in page.sections] == ["copy", "card-words", "plan", "icon-list.md", "layout-plan-card_1-ABC.md", "layout-plan-card_2.md"]
    assert page.headings()[:2] == ["研究了哪一次", "研究的图集"]
    assert [h for h in page.headings()][-1] == "出图顺序（先封面）"
    for section, name in zip(page.sections[3:], FILE_ORDER[1:]):
        assert section["src"] == f"文件：photo-scene/{name}"
        assert section["items"][0][0] == "h" and section["items"][0][1] == 2


def test_a_lead_box_names_the_files_shown_and_a_menu_bar_links_each_section(work):
    page = whole(work)
    for name in FILE_ORDER:
        assert name in page.lead
    assert page.nav == [("#copy", "帖子文案"), ("#card-words", "卡上的字"), ("#plan", "套系计划"), ("#icon-list.md", "图标"),
                        ("#layout-plan-card_1-ABC.md", "封面版面"), ("#layout-plan-card_2.md", "第2张")]


# ---- issue 144: the post's copy and the card wording come first on the plan page ---------------------


def flat(section: dict) -> list[str]:
    return [i[-1] if i[0] in ("p", "li") else i[2] if i[0] == "h" else "" for i in section["items"]]


def test_the_posts_text_and_the_card_text_are_two_separate_sections_at_the_top(work):
    page = whole(work)
    copy, cards = page.sections[0], page.sections[1]
    assert (copy["id"], cards["id"]) == ("copy", "card-words")
    for needle in ("帖子文案", "🌿 测试标题｜冷水也能化", "第一段正文，讲一勺的量。", "第二段正文 <带尖括号>。", "#测试话题 #冷水冲泡"):
        assert needle in flat(copy), (needle, flat(copy))
    assert "一勺就够" not in flat(copy)
    assert "卡上的字" in flat(cards) and "一勺就够" in flat(cards)
    assert "测试标题" not in str(flat(cards))
    assert "草稿.md" not in str(flat(copy))


def test_a_wording_table_shows_card_by_card_words_only_at_the_top_and_whole_in_the_plan(work):
    table = ("| 张 | 块 | 文字 | 来源 |\n|---|---|---|---|\n"
             "| card_1 | 主标题 | 冷水也能化 | 标题，原 |\n| card_2 | 页标题 | 一份是多少 | 新 |\n| card_2 | 正文 | 一勺就够 | 文案 |\n")
    text = plan_text().replace("## 上图逐字清单（全套）\n- 一勺就够\n", f"## 上图逐字清单（全套）\n{table}")
    page = ok(work, text, "--sets-folder", str(work / "image-sets"))
    top = [i for i in page.sections[1]["items"]]
    words = [i[-1] for i in top if i[0] in ("p", "h")]
    for needle in ("第1张（封面）", "冷水也能化", "第2张", "一份是多少", "一勺就够"):
        assert needle in words, (needle, words)
    assert not [w for w in words if "card" in w]
    assert not [i for i in top if i[0] == "table"]
    assert "标题，原" not in str(top) and "文案" not in [w for w in words]
    assert any("标题，原" in str(r) for r in page.table_under("上图逐字清单"))


def test_the_copy_file_can_be_named_on_the_command_line(work):
    (work / "草稿.md").rename(work / "my-copy.md")
    page = ok(work, plan_text(), "--sets-folder", str(work / "image-sets"), "--copy", str(work / "my-copy.md"))
    assert any(i[0] == "h" and "测试标题" in i[2] for i in page.sections[0]["items"])  # the copy section


def test_a_plan_inside_a_post_folder_names_the_page_by_brand_post_date_and_topic(tmp_path, work):
    post = tmp_path / "outputs" / "Acme Test" / "2026-11 月度计划" / "帖子03 11-10 冷水也能化"
    (post / "photo-scene").mkdir(parents=True)
    for item in work.iterdir():
        if item.name not in ("outputs",):
            target = post / "photo-scene" / item.name
            target.write_bytes(item.read_bytes()) if item.is_file() else __import__("shutil").copytree(item, target)
    plan = post / "photo-scene" / "set-plan.md"
    plan.write_text(plan_text(), encoding="utf-8")
    proc = subprocess.run([sys.executable, str(SCRIPT), "build", "--plan", str(plan)], capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert (post / "photo-scene" / "Acme Test 帖子03 11-10 冷水也能化 计划页.html").is_file()


def test_a_plan_page_without_the_posts_copy_stops_the_build(work):
    (work / "草稿.md").unlink()
    stops(work, plan_text(), "文案")


def test_the_candidate_direction_table_stays_off_the_page_but_its_heading_is_shown(work):
    page = whole(work)
    assert any(i[0] == "h" and "候选方向表" in i[2] for i in page.plan()["items"])
    flat = str(page.plan()["items"])
    assert "候选甲" not in flat and "太像别的套" not in flat


def test_a_picture_the_plan_names_comes_right_after_the_section_that_names_it(work):
    page = whole(work)
    for heading, picture in (("人物：同一个人，身份来源只有一张", "identity.png"), ("真实包装照片清单", "pack.png"),
                             ("真实状态来源清单", "state.png"), ("字体体系（封面的字）", "lettering.png")):
        figures = [i for i in stops_at(page, heading) if i[0] == "figure"]
        assert [f[3] for f in figures] == [picture], (heading, figures)


def test_the_plan_names_no_picture_the_page_shows_none_of_its_own_choosing(work):
    page = whole(work, plan_text().replace("`refs/pack.png`", "一张真实包装照"))
    assert not [i for i in stops_at(page, "真实包装照片清单") if i[0] == "figure"]


def stops(work: Path, text: str, *needles: str):
    proc = build(work, text, "--sets-folder", str(work / "image-sets"))
    assert proc.returncode == 2, proc.stdout + proc.stderr
    for needle in needles:
        assert needle in proc.stderr, (needle, proc.stderr)
    assert not (work / "计划页-审批稿.html").exists()


def test_a_missing_section_stops_the_build_naming_the_file_and_the_section(work):
    text = plan_text().replace("## 字体体系（封面的字）\n字样：`refs/lettering.png`\n\n", "")
    stops(work, text, "set-plan.md", "字体体系", "缺")


def test_an_out_of_order_section_stops_the_build_naming_the_file_and_the_section(work):
    text = plan_text()
    a, b = "## 服装（早上）\n白 T 恤。\n\n", "## 同一个家（厨房）\n一间亮亮的厨房。\n\n"
    stops(work, text.replace(a + "## 人物", "## 人物").replace(b, b + a), "set-plan.md", "顺序")


def test_a_duplicated_section_stops_the_build_naming_the_file_and_the_section(work):
    stops(work, plan_text() + "\n## 出图顺序（再来一次）\n- 重复\n", "set-plan.md", "出图顺序", "重复")


def test_a_section_the_layout_does_not_have_stops_the_build_instead_of_being_added(work):
    stops(work, plan_text() + "\n## 变更记录\n- 测试用\n", "set-plan.md", "变更记录")


def test_a_heading_with_the_post_specific_part_missing_is_not_the_fixed_section(work):
    stops(work, plan_text().replace("## 同一个家（厨房）", "## 同一个家"), "set-plan.md", "同一个家")


@pytest.mark.parametrize("name", FILE_ORDER[1:])
def test_a_missing_companion_file_stops_the_build_naming_it(work, name):
    (work / name).unlink()
    stops(work, plan_text(), name)


def test_a_picture_the_plan_names_that_is_not_on_disk_stops_the_build_naming_file_and_section(work):
    (work / "refs" / "pack.png").unlink()
    stops(work, plan_text(), "set-plan.md", "真实包装照片清单", "refs/pack.png")


# ---- issue 125: the plan names the account's creation guide at the top -------------------------


def test_a_plan_naming_the_creation_guide_before_its_first_section_builds_and_the_page_shows_that_line(work):
    guide = "创作指南：profiles/acme-test/creation-guide.md（最后修改 2026-10-29）"
    text = plan_text().replace("研究：测试用", f"{guide}\n\n研究：测试用", 1)
    assert text.index(guide) < text.index("## 研究了哪一次")
    ok(work, text, "--sets-folder", str(work / "image-sets"))
    html = (work / "计划页-审批稿.html").read_text(encoding="utf-8")
    assert guide in html


# ---- issue 140: every pick is a two-by-two grid by default, one row on request (the set of five or more cards is always one row)


def more_cards(count: int) -> str:
    extra = "".join(CARDS_ROWS.splitlines(keepends=True)[1].replace("| 2 |", f"| {n} |", 1)
                    for n in range(3, count + 1))
    return CARDS_ROWS + extra


def draw(work: Path, count: int) -> None:
    for n in range(1, count + 1):
        (work / "images" / f"card-{n}.png").write_bytes(PNG)
    write_set_check(work / "checks", count)


def test_the_covers_page_is_a_two_by_two_grid_by_default_and_one_row_with_the_row_flag(work):
    assert covers(work, plan_text()).returncode == 0
    grid = CoversPage((work / "封面对比页.html").read_text(encoding="utf-8"))
    assert "grid" in grid.container and "row" not in grid.container
    assert covers(work, plan_text(), "--row").returncode == 0
    row = CoversPage((work / "封面对比页.html").read_text(encoding="utf-8"))
    assert "row" in row.container and "grid" not in row.container
    assert [c["direction"] for c in row.covers] == [c["direction"] for c in grid.covers] == ["A", "B", "C", "D"]


def test_a_card_set_of_four_or_fewer_is_a_grid_by_default_and_one_row_with_the_row_flag(work):
    draw(work, 4)
    assert setpage(work, plan_text(cards=more_cards(4))).returncode == 0
    grid = SetPage((work / "整套并排页.html").read_text(encoding="utf-8"))
    assert [c["card"] for c in grid.cards] == ["1", "2", "3", "4"]
    assert "grid" in grid.container and "row" not in grid.container
    assert setpage(work, plan_text(cards=more_cards(4)), "--row").returncode == 0
    row = SetPage((work / "整套并排页.html").read_text(encoding="utf-8"))
    assert "row" in row.container and "grid" not in row.container


@pytest.mark.parametrize("flags", [(), ("--row",)])
def test_a_finished_set_of_five_or_more_cards_is_always_one_row_and_the_flag_changes_nothing(work, flags):
    draw(work, 5)
    assert setpage(work, plan_text(cards=more_cards(5)), *flags).returncode == 0
    page = SetPage((work / "整套并排页.html").read_text(encoding="utf-8"))
    assert [c["card"] for c in page.cards] == ["1", "2", "3", "4", "5"]
    assert "row" in page.container and "grid" not in page.container


# ---- issue 199: a heading drawn on a card carries no comma; a blank gap marks the pause ---------------------------------


def wording_plan(*rows: tuple[str, str, str, str]) -> str:
    """The made-up plan with its word-for-word list as a table of (张, 块, 文字, 来源) rows."""
    table = "| 张 | 块 | 文字 | 来源 |\n|---|---|---|---|\n" + "".join(f"| {' | '.join(r)} |\n" for r in rows)
    return plan_text().replace("## 上图逐字清单（全套）\n- 一勺就够\n", f"## 上图逐字清单（全套）\n{table}")


COMMA_HEADING = "什么时候用油，什么时候加霜？"
GAP_HEADING = "什么时候用油　什么时候加霜？"


@pytest.mark.parametrize("comma", ["，", ","])
def test_a_heading_row_with_a_comma_stops_the_build_naming_the_card_and_the_heading(work, comma):
    text = wording_plan(("card_1", "主标题", "冷水也能化", "标题"),
                        ("card_4", "页标题", COMMA_HEADING.replace("，", comma), "新"))
    stops(work, text, "card_4", "什么时候用油", "「　」")


def test_a_cover_title_row_with_a_comma_stops_the_build_too(work):
    stops(work, wording_plan(("card_1", "主标题", "冷水，也能化", "标题")), "card_1", "冷水")


def test_the_same_heading_with_a_blank_gap_in_place_of_the_comma_builds_and_the_card_words_box_shows_the_gap(work):
    page = ok(work, wording_plan(("card_1", "主标题", "冷水也能化", "标题"), ("card_4", "页标题", GAP_HEADING, "新")),
              "--sets-folder", str(work / "image-sets"))
    assert GAP_HEADING in flat(page.sections[1]), flat(page.sections[1])


def test_a_body_row_with_a_comma_still_builds_unchanged(work):
    page = ok(work, wording_plan(("card_1", "主标题", "冷水也能化", "标题"), ("card_2", "正文", "先加水，再搅匀", "文案")),
              "--sets-folder", str(work / "image-sets"))
    assert "先加水，再搅匀" in flat(page.sections[1])


def test_a_heading_row_whose_source_cell_has_a_comma_but_whose_words_have_none_still_builds(work):
    ok(work, wording_plan(("card_1", "主标题", "冷水也能化", "标题，原")), "--sets-folder", str(work / "image-sets"))


@pytest.mark.parametrize("words", ["冷水——也能化", "冷水、热水", "冷水也能化？", "冷水也能化！", "先做这步：冷水"])
def test_a_heading_row_with_a_dash_an_enumeration_comma_or_other_punctuation_builds_unchanged(work, words):
    page = ok(work, wording_plan(("card_1", "主标题", words, "标题")), "--sets-folder", str(work / "image-sets"))
    assert words in flat(page.sections[1])


# ---- issue 269: the set page takes its cards from final/ when that folder is beside the plan, otherwise from images/ ----

def add_final(work: Path, cards=("1", "2")) -> None:
    (work / "final").mkdir()
    for card in cards:
        (work / "final" / f"card-{card}.png").write_bytes(PNG)


def card_sources(work: Path) -> list[str]:
    return [unquote(c["img"]) for c in SetPage((work / "整套并排页.html").read_text(encoding="utf-8")).cards]


def test_issue_269_with_no_flag_every_card_comes_from_final_when_that_folder_is_beside_the_plan(drawn):
    add_final(drawn)
    proc = setpage(drawn, plan_text())
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert card_sources(drawn) == ["final/card-1.png", "final/card-2.png"]


def test_issue_269_with_no_final_folder_and_no_flag_the_cards_come_from_images_as_before(drawn):
    proc = setpage(drawn, plan_text())
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert card_sources(drawn) == ["images/card-1.png", "images/card-2.png"]


def test_issue_269_an_explicit_images_folder_wins_over_final(drawn):
    add_final(drawn)
    proc = setpage(drawn, plan_text(), "--images-folder", str(drawn / "images"))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert card_sources(drawn) == ["images/card-1.png", "images/card-2.png"]


def test_issue_269_a_final_folder_that_lacks_a_card_stops_the_page_naming_the_card_and_the_folder_and_never_falls_back_to_images(drawn):
    add_final(drawn, cards=("1",))  # images/ holds card 2, final/ does not
    proc = setpage(drawn, plan_text())
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "卡 2" in proc.stderr and "card-2" in proc.stderr
    assert str(drawn / "final") in proc.stderr
    assert not (drawn / "整套并排页.html").exists()


def test_issue_269_the_covers_page_still_reads_images_when_a_final_folder_exists(work):
    (work / "final").mkdir()
    for letter in "ABCD":
        (work / "final" / f"cover-{letter}.png").write_bytes(PNG)
    proc = covers(work, plan_text())
    assert proc.returncode == 0, proc.stdout + proc.stderr
    page = CoversPage((work / "封面对比页.html").read_text(encoding="utf-8"))
    assert [unquote(c["img"]) for c in page.covers] == [f"images/cover-{letter}.png" for letter in "ABCD"]


def test_issue_269_the_usage_text_and_the_images_folder_help_of_the_set_command_say_final_is_used_when_it_exists():
    docstring = SCRIPT.read_text(encoding="utf-8").split('"""')[1]
    assert "`final/`" in docstring and "issue 269" in docstring
    helped = subprocess.run([sys.executable, str(SCRIPT), "set", "--help"], capture_output=True, text=True, timeout=60)
    assert helped.returncode == 0, helped.stderr
    flat = " ".join(helped.stdout.split())
    assert "final/ beside the plan when that folder exists, otherwise images/" in flat
