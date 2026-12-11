"""Text check for tmall-product-content's SKILL.md and its worked example.

Run: python skills/builtin/tmall-product-content/skill-text.test.py   (exit 0 = pass). The same checks, plus the
skill validator and the web skill list, are in tests/test_tmall_skill.py, which CI collects; this copy sits beside
the skill because the edit guard for skill folders wants a check file here.
"""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OPEN_PHRASES = ("owner's question", "是负责人的问题", "不替他定", "待定事项", "outstanding decision", "open question")


def quotes_the_owner(body):
    """A quote line, or a quoted English sentence attributed to the owner: tracked pages state rules and keep a pointer to the issue, never the words."""
    return bool(re.search(r"(?m)^\s*>", body)
                or re.search(r"(?:负责人|owner)[^\n]{0,30}[:：,，]\s*[\"“「][A-Za-z][^\n\"”」]{20,}[\"”」]", body))


REFUSAL_PHRASES = ("永远不上页面", "必须是 green", "绝不重用", "只能进", "never reaches the page", "still stops")


def precedence_problems(label, body):
    """The precedence rule (issues 09, 13 and 18): the platform reading is a fallback, a case always wins over it, the advertising-law flag stays as
    advice beside the line (never a reason the line is not written), wording is written from the leaders' own words first, every former ban is advice with
    a safer wording, and the page points at issues 13 and 18 without calling the law question open or quoting the owner."""
    low, out = body.lower(), []
    if not ("fallback" in low or "后备" in body):
        out.append(f"{label} does not say the reading is a fallback")
    if not ("case always wins" in low or "案例永远优先" in body):
        out.append(f"{label} does not say the case always wins over the reading")
    if not ("advertising law" in low or "广告法" in body):
        out.append(f"{label} does not say the advertising-law flag stays as advice beside the line")
    if "issue 13" not in low:
        out.append(f"{label} does not point at issue 13")
    if "issue 18" not in low:
        out.append(f"{label} does not point at issue 18")
    if not ("leaders' own words" in low or "领先者的原话" in body):
        out.append(f"{label} does not say the wording is written from the leaders' own words first")
    if not ("safer wording" in low or "更安全的写法" in body or "更稳的写法" in body):
        out.append(f"{label} does not say every former ban is advice with a safer wording")
    if any(p in low for p in OPEN_PHRASES):
        out.append(f"{label} still calls the advertising-law question open")
    if quotes_the_owner(body):
        out.append(f"{label} quotes the owner")
    return out


def run():
    failures = []
    skill = HERE / "SKILL.md"
    if not skill.is_file():
        failures.append("SKILL.md does not exist")
        text = ""
    else:
        text = skill.read_text(encoding="utf-8")
        if not re.search(r"(?m)^name: tmall-product-content\s*$", text):
            failures.append("the header has no 'name: tmall-product-content'")
        if not re.search(r"(?m)^layer: produce\s*$", text):
            failures.append("the header has no 'layer: produce'")
        if len(text.splitlines()) > 200:
            failures.append("SKILL.md is over 200 lines")
        desc = re.search(r"(?m)^description:\s*(.+)$", text)
        d = desc.group(1) if desc else ""
        if not ("天猫" in d and "主图" in d and "商详页" in d and "转化建议" in d and "改写" in d and "ecom-details-image" in d):
            failures.append("the description does not lead with 天猫 / 主图 / 商详页, add 转化建议 and 改写, and name ecom-details-image")
        elif d.index("天猫") > d.index("ecom-details-image"):
            failures.append("the description names ecom-details-image before 天猫")

        for s in re.findall(r"`(scripts/tmall_[a-z_]+\.py)`", text):
            if not (HERE / s).is_file():
                failures.append(f"the page names {s}, which does not exist")
        for n in range(1, 9):
            if f"references/stage-{n}-" not in text:
                failures.append(f"the page does not point at the stage {n} file")
            if not list((HERE / "references").glob(f"stage-{n}-*.md")):
                failures.append(f"references/stage-{n}-*.md does not exist")
        if "python3 " in text:
            failures.append("the page says python3; other builtin skills say python (the browser steps need the venv's Python)")
        for name in ("NEXT_STEP", "HeldError", "PaidRouteRefused", "PackNeedsCutout", "FontNotLicensed"):
            if name not in text:
                failures.append(f"the error table does not name {name}")
        for needle in ("HELD", "references/held.json", "issue 94", "issue 95", "never"):
            if needle not in text and needle not in text.lower():
                failures.append(f"the page does not say: {needle}")
        for needle in ("包装上印的字不检查", "不付费", "知识库", "先看三个封面", "只通过 Easel 改", "先批准文字", "不得自己记录批准", "转化与改写方案", "tmall_advice.py",
                       "tmall_page.py advice", "approve-text", "方法包的文字只留在"):
            if needle not in text:
                failures.append(f"the page does not state the rule: {needle}")
        # issue 309: one plain line (a quote line is refused on this page) says the picture engine comes from IMG_PROVIDER and where to read its name and limits
        if not any("出图引擎由项目设置" in l and "IMG_PROVIDER=codex" in l and "IMG_PROVIDER=google" in l and "check" in l and not l.lstrip().startswith(">") for l in text.splitlines()):
            failures.append("the page has no plain engine line saying the picture engine comes from IMG_PROVIDER and that `check` gives its name and limits (issue 309)")
        if "出图引擎（issue 306）" in text or "只用 Codex" in text:
            failures.append("the page still carries the issue 306 note or says Codex is the only picture engine (issue 309)")
        # the text-card layout check is not a Tmall check (rule dated 2026-10-28)
        if "card_audit" in text or "不用于天猫" not in text:
            failures.append("the page must say the card layout check is not used for Tmall, and must not list it as a check")
        for gone in ("stage-3-page-design", "stage-4-copy"):
            if gone in text:
                failures.append(f"the page still names the replaced file {gone}")

    example = HERE / "references" / "stage-5-images.md"
    if not example.is_file():
        failures.append("references/stage-5-images.md does not exist")
    else:
        e = example.read_text(encoding="utf-8")
        for needle in ("gather(", "load_state", "save_state", "tmall_page.py report", "tmall_advice.py plan", "may_make", 'claims=plan["claims"]'):
            if needle not in e:
                failures.append(f"the worked example does not contain {needle}")
        if e.count("style_lock_version") < 2:
            failures.append("the worked example must pass style_lock_version to compose and to gather's style lock")
        if "headline/A/M1.png" not in text + e or "promote_pick" not in text + e:
            failures.append("the headline version folders and promote_pick are not explained")
    handover = HERE / "references" / "stage-8-handover.md"
    if not handover.is_file() or "allowed_main_sizes" not in handover.read_text(encoding="utf-8"):
        failures.append("references/stage-8-handover.md does not name tmall_rules.allowed_main_sizes (the 3:4 sizes are allowed at handover too)")

    # Issues 09 and 13 (2026-10-29): the Tmall platform standards are read first, but only as a fallback; a competitor case wins over them, and never over the advertising law.
    for label, page in (("SKILL.md", skill), ("the stage 2 notes", HERE / "references" / "stage-2-competitor-read.md"),
                        ("the stage 3 notes", HERE / "references" / "stage-3-conversion-advice.md"),
                        ("the Tmall rules file introduction", HERE / "references" / "tmall-rules.md")):
        body = page.read_text(encoding="utf-8") if page.is_file() else ""
        if label.startswith("the Tmall rules"):
            body = body.split("\n## ", 1)[0]
        failures += precedence_problems(label, body)

    # Rules the method packs' own text does not carry: no reviews written for the store, and an example of a question worth asking the owner
    for label, name, needles in (("the stage 3 notes", "stage-3-conversion-advice.md", ("不为本店写评价", "大促期间主图 1", "conversion-advice.example.json",
                                                                                        # issue 17: the comparison, its verdicts, the evidence pointer and what the check needs
                                                                                        "和竞品逐项对比", "not_recorded", "win", "level", "lose", "证据指针", "claim_count",
                                                                                        "内部建议，不放进商品页", "TMALL_BRAND_DIR", "issue 17")),
                                 ("the stage 2 notes", "stage-2-competitor-read.md", ("不为本店写评价",)),
                                 ("the stage 4 notes", "stage-4-text-approval.md", ("按推荐答案", "在 `compare-ruling` 接受这次改动之前"))):
        page = HERE / "references" / name
        body = page.read_text(encoding="utf-8") if page.is_file() else ""
        failures += [f"{label} do not say: {n}" for n in needles if n not in body]
    # every page the skill makes for the owner is opened in his browser by the session; the trial page's command only writes it
    stage2 = HERE / "references" / "stage-2-competitor-read.md"
    s2 = stage2.read_text(encoding="utf-8") if stage2.is_file() else ""
    trial_line = next((l for l in s2.splitlines() if "trial-sheet" in l), "")
    if not ("在负责人的浏览器里打开" in trial_line and "读工具结果确认真的打开了" in trial_line):
        failures.append("the stage 2 notes do not say the session opens the trial page in the owner's browser and reads the tool result")
    # the stage 3 notes must not send Easel to the constants or to the page for field names: the structure is the example file
    stage3 = HERE / "references" / "stage-3-conversion-advice.md"
    s3 = stage3.read_text(encoding="utf-8") if stage3.is_file() else ""
    failures += [f"the stage 3 notes still say {w!r}; the advice file's structure comes from references/conversion-advice.example.json"
                 for w in ("所有字段名都在", "用本页的字段名") if w in s3]
    if "data_line" not in s3 or "检查要求必有" not in s3:
        failures.append("the stage 3 notes do not say the check requires the diagnosis data line (data_line), with or without back-office data")

    # Issue 18: no rule on any page or in any script refuses, removes or leaves out wording; every former ban is advice with a safer wording
    for path in sorted(HERE.rglob("*")):
        if path.is_file() and path.suffix in {".md", ".py", ".json"} and path.name != "skill-text.test.py":
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                for phrase in REFUSAL_PHRASES:
                    if phrase in line:
                        failures.append(f"{path.relative_to(HERE).as_posix()}:{n} still says {phrase!r}: a rule on wording is advice with a safer wording, never a refusal (issue 18)")
    # the stage 6 page says the wording checks give advice, and the stage 3 page says what the leaders and the notes are
    for label, name, needles in (("the stage 6 notes", "stage-6-checks.md", ("`advice`", "plan_notes")),
                                 ("the stage 3 notes", "stage-3-conversion-advice.md", ("leaders", "`wording: true`", "`{rule, source, safer}`", "leave_out", "上线前合规提示")),
                                 ("SKILL.md", "../SKILL.md", ("上线前合规提示", "领先者的原话", "issue 18"))):
        page = HERE / "references" / name
        body = page.read_text(encoding="utf-8") if page.is_file() else ""
        failures += [f"{label} do not say: {n}" for n in needles if n not in body]

    # Issue 20: a main image is read at thumbnail size, so its wording budget comes from the leaders' images at that position, block by block;
    # stage 2 records the leaders' words that way and stage 3 states the rule, each with the pointer to the issue and no quotes
    # (issue 30 replaced stage 3's per-role ceiling with the layout rules below; stage 2's capture format is unchanged)
    for label, name, needles in (("the stage 2 notes", "stage-2-competitor-read.md", ("issue 20", "按块记下", "`blocks`", "`role`", "hook", "line", "badge", "promo")),):
        page = HERE / "references" / name
        body = page.read_text(encoding="utf-8") if page.is_file() else ""
        failures += [f"{label} do not say (issue 20): {n}" for n in needles if n not in body]
        if quotes_the_owner(body):
            failures.append(f"{label} quote the owner (issue 20)")

    # Issue 22: every card and line carries the source's own words and the rank of its source; stage 3 states the writing rule and the three ranks in
    # order, with the pointer to the issue and no quotes
    page = HERE / "references" / "stage-3-conversion-advice.md"
    body = page.read_text(encoding="utf-8") if page.is_file() else ""
    failures += [f"the stage 3 notes do not say (issue 22): {n}" for n in ("issue 22", "`source_quote`", "`source_rank`", "`brand`", "`competitor`", "`reference`", "`ref`", "`leader`",
                                                                          "第一等", "第二等", "第三等", "不描述文件本身", "来源没有支持的词不加", "从不删字", "退出码 1", "不要求照抄")
                 if n not in body]
    if body.find("第一等") > body.find("第二等") or body.find("第二等") > body.find("第三等"):
        failures.append("the stage 3 notes do not give the three ranks in order, first to third (issue 22)")
    if quotes_the_owner(body):
        failures.append("the stage 3 notes quote the owner (issue 22)")

    # Issue 21: the five main images are written and checked as one set, each line on the one image whose job it is; stage 3 states the repeat rule and
    # names `own_names` and `proves`, with the pointer to the issue and no quotes
    body = (HERE / "references" / "stage-3-conversion-advice.md").read_text(encoding="utf-8") if page.is_file() else ""
    failures += [f"the stage 3 notes do not say (issue 21): {n}" for n in ("issue 21", "五张主图当作一套", "该上它的那一张图", "每一对", "`RUN_CHARS`", "`own_names`", "`proves`",
                                                                          "同一句来源原话", "宁可多拒", "详情屏不比")
                 if n not in body]
    if quotes_the_owner(body):
        failures.append("the stage 3 notes quote the owner (issue 21)")

    # Issue 29: main image 1 is built, drawn and checked against the leaders' first images. Stage 3 states the floor, the reserved slots, the highlight and the
    # layout elements; stage 5 the designed layout (named layers, palette colours, the leader it follows, props in the scene prompt, the pack only scaled
    # and moved); stage 6 the side-by-side look. Each with the pointer to the issue and no quotes.
    for label, name, needles in (("the stage 3 notes", "stage-3-conversion-advice.md", ("issue 29", "`reserved`", "预留位", "`highlight`",
                                                                                         "退出码 1", "重新批准", "issue 21",
                                                                                         # the addendum: each line is held to the leader line it follows
                                                                                         "`against`", "`why_still_favours`", "`review`", "丢掉", "并排", "批准文字之前")),
                                 ("the stage 5 notes", "stage-5-images.md", ("issue 29", "色块", "图标行", "印章", "品牌标", "`elements`", "道具", "scene_prompt", "调色板",
                                                                             "icons-licensed.json", "只缩放", "leaders_side_by_side_looked")),
                                 ("the stage 6 notes", "stage-6-checks.md", ("issue 29", "leaders_side_by_side_looked", "side_by_side_sheet", "leader_images", "搜索结果", "只对主图1",
                                                                             "明显更单薄", "重做", "`LOOKED`")),
                                 ("SKILL.md", "../SKILL.md", ("issue 29", "领先者的第一张图", "IconNotLicensed")),
                                 ("the Tmall rules file", "tmall-rules.md", ("issue 29",))):
        page = HERE / "references" / name
        body = page.read_text(encoding="utf-8") if page.is_file() else ""
        failures += [f"{label} do not say (issue 29): {n}" for n in needles if n not in body]
        if quotes_the_owner(body):
            failures.append(f"{label} quote the owner (issue 29)")
    # the worked example shows the designed layout: layout elements, the leader it follows, the side-by-side sheet; no longer one headline over an empty scene
    example = (HERE / "references" / "stage-5-images.md")
    e = example.read_text(encoding="utf-8") if example.is_file() else ""
    failures += [f"the worked example does not show (issue 29): {n}" for n in ("elements=", '"kind": "field"', '"kind": "seal"', '"kind": "icon"', '"kind": "mark"', "side_by_side_sheet(",
                                                                              "leader_images(", "FOLLOWS =") if n not in e]

    # Issue 30: layout first. Analyse each position across every leader, form one layout (or two or three variations) with a fixed slot list from the analysis, then fit our words
    # into the slots; roles from one fixed list; the owner's pick per position; compose places text by slot and stage 6 checks it. Rules only, a pointer to the issue, no quotes.
    for label, name, needles in (("the stage 3 notes", "stage-3-conversion-advice.md", ("issue 30", "先版面，再填字", "`leaders`", "`layouts`", "`slots`", "`takes`", "`budget`", "`trade_off`",
                                                                                         "`layout`", "`slot`", "固定角色表", "`none_here`", "`no_leader`", "`goods`", "`bads`", "`job`",
                                                                                         "pick-layout", "我们的取舍", "重新批准", "issue 25", "issue 26", "`close`", "`reserved`",
                                                                                         "只算一个槽", "退出码 1", "每个版面的每个槽正好有一行")),
                                 ("the stage 4 notes", "stage-4-text-approval.md", ("issue 30", "pick-layout", "退出码 2", "plan.json")),
                                 ("the stage 5 notes", "stage-5-images.md", ("issue 30", "`slot`", "`layout`", "text_slots", "fit_screen", "`slots=`", "`reserved`")),
                                 ("the stage 6 notes", "stage-6-checks.md", ("issue 30", "text_slots", "slot_problems", "`slot`")),
                                 ("SKILL.md", "../SKILL.md", ("issue 30", "先版面，再填字", "pick-layout"))):
        page = HERE / "references" / name
        body = page.read_text(encoding="utf-8") if page.is_file() else ""
        failures += [f"{label} do not say (issue 30): {n}" for n in needles if n not in body]
        if quotes_the_owner(body):
            failures.append(f"{label} quote the owner (issue 30)")
    e = (HERE / "references" / "stage-5-images.md").read_text(encoding="utf-8")
    failures += [f"the worked example does not set texts in slots (issue 30): {n}" for n in ("layout=LAYOUT", '"slot": slot["id"]', "LAYOUT = M1") if n not in e]

    # Issue 31: a layout combines the strengths of several leaders (`uses`), each line meets a leader slot on the same point (`point`, `no_leader_has`), slot boxes stay clear of each
    # other and of the pack (`pack`, `arrangement`), a review lists what the leader line has that ours lacks (`theirs_has`), the order is the leaders' order (`screen`), and two
    # lines of one layout never make the same point. Rules only, a pointer to the issue, no quotes.
    for label, name, needles in (("the stage 3 notes", "stage-3-conversion-advice.md", ("issue 31", "`uses`", "`point`", "`no_leader_has`", "`pack`", "`arrangement`", "`theirs_has`", "`screen`",
                                                                                         "`set_apart`", "`content`", "result:<", "0.15", "0.5%", "三乘三", "我们的取舍", "重新批准", "`sells`", "`supports`", "文书",
                                                                                         "从上到下，再从左到右", "每个主图版面带包装的框", "同一个版面的两行文案")),
                                 ("the stage 4 notes", "stage-4-text-approval.md", ("issue 31", "不得自己记录批准", "重新批准")),
                                 ("SKILL.md", "../SKILL.md", ("issue 31", "`uses`", "`point`", "`pack`", "`theirs_has`", "`screen`", "`sells`", "`supports`"))):
        page = HERE / "references" / name
        body = page.read_text(encoding="utf-8") if page.is_file() else ""
        failures += [f"{label} do not say (issue 31): {n}" for n in needles if n not in body]
        if quotes_the_owner(body):
            failures.append(f"{label} quote the owner (issue 31)")

    # Issue 32: a proof word may stand in a line that also says what the buyer gets (`gets`, a selling `point`), a headline included; proof alone may not. Rules only, a pointer to the issue, no quotes.
    for label, name, needles in (("the stage 3 notes", "stage-3-conversion-advice.md", ("issue 32", "`gets`", "`point`", "`supports`", "一字不差", "两个字母或汉字")),
                                 ("SKILL.md", "../SKILL.md", ("issue 32", "`gets`"))):
        page = HERE / "references" / name
        body = page.read_text(encoding="utf-8") if page.is_file() else ""
        failures += [f"{label} do not say (issue 32): {n}" for n in needles if n not in body]
        if quotes_the_owner(body):
            failures.append(f"{label} quote the owner (issue 32)")

    # Issue 33: the notes under our line (what it says, sells, gets) sit apart from the line, marked as not going on the image; the plan carries only each line's words and
    # what places and traces them. Rules only, a pointer to the issue, no quotes.
    for label, name, needles in (("the stage 3 notes", "stage-3-conversion-advice.md", ("issue 33", "备注，不上图", "13 像素", "不加粗", "`point`", "`sells`", "`gets`")),
                                 ("the stage 5 notes", "stage-5-images.md", ("issue 33", "只带它的字和放置、追溯它的东西", "留在建议文件里，不进方案"))):
        page = HERE / "references" / name
        body = page.read_text(encoding="utf-8") if page.is_file() else ""
        failures += [f"{label} do not say (issue 33): {n}" for n in needles if n not in body]
        if quotes_the_owner(body):
            failures.append(f"{label} quote the owner (issue 33)")

    # Issue 34: every line whose slot takes a leader slot is held to that leader line's wording (length, filler, two parallel halves, the leader's terms recorded in the review, wording
    # concessions). Rules only, a pointer to the issue, no quotes, no brand; the skill's one-line summary names the review's new fields because it already names `theirs_has`.
    for label, name, needles in (("the stage 3 notes", "stage-3-conversion-advice.md", ("issue 34", "`longer_because`", "`terms`", "`FILLER`", "不比它长", "不带水词", "两半对两半", "用它的叫法", "不能认输用词", "不用任何一张按品类写好的词表")),
                                 ("SKILL.md", "../SKILL.md", ("issue 34", "`terms`", "`longer_because`"))):
        page = HERE / "references" / name
        body = page.read_text(encoding="utf-8") if page.is_file() else ""
        failures += [f"{label} do not say (issue 34): {n}" for n in needles if n not in body]
        if quotes_the_owner(body):
            failures.append(f"{label} quote the owner (issue 34)")

    # Issue 35: a count written in a call, gap, fix or deletion reason agrees with the entry's own record (a correction that repeats the wrong figure is refused too), and a current screen
    # that two or more studied leaders do is deleted only with a confirmed reason (a settled fact, an owner ruling with its date, a rule this skill states); an open question keeps the
    # screen. Rules only, a pointer to the issue, no quotes, no brand, no figure from the record the issue came from.
    for label, name, needles in (("the stage 3 notes", "stage-3-conversion-advice.md", ("issue 35", "写出来的数和它的记录一致", "被领先者用着的屏，不因为担心而删", "`claim_count`", "`evidence`",
                                                                                         "没有总数的", "更正上一版的数", "`deleted_screens`", "`job`", "`because`", "未决的问题",
                                                                                         "负责人的话和日期", "本技能写下的规则", "平台阅读里的规则和广告法提示也不是确认的删除原因")),):
        page = HERE / "references" / name
        body = page.read_text(encoding="utf-8") if page.is_file() else ""
        failures += [f"{label} do not say (issue 35): {n}" for n in needles if n not in body]
        if quotes_the_owner(body):
            failures.append(f"{label} quote the owner (issue 35)")

    # Issue 36: the fold under each main image and detail screen shows, per line, its name and at most three plain parts (the source with its readable name, the leader line then our
    # reason, the warnings once), never a code, a path or a repeat; the leaders' column is one counted line per leader. Rules only, a pointer to the issue, no quotes, no brand.
    for label, name, needles in (("the stage 3 notes", "stage-3-conversion-advice.md", ("issue 36", "名字下面最多三块", "每条只出现一次", "任何地方都不显示文件路径", "知识库里的一份资料", "第一个标题",
                                                                                         "“卖点卡”", "重复的字只显示一次", "价格或促销条 ×8", "每个领先者一行", "默认收起")),):
        page = HERE / "references" / name
        body = page.read_text(encoding="utf-8") if page.is_file() else ""
        failures += [f"{label} do not say (issue 36): {n}" for n in needles if n not in body]
        if quotes_the_owner(body):
            failures.append(f"{label} quote the owner (issue 36)")

    # Issue 37: a leader with no image at a position is named by the position (主图N, or the detail screen), the reason says what the leader does there instead and never a capture file name
    # or file count, and a row's name and our column stay in view beside the leader column on a wide screen. Rules only, a pointer to the issue, no quotes, no brand.
    for label, name, needles in (("the stage 3 notes", "stage-3-conversion-advice.md", ("issue 37", "这一家没有主图N", "这一家详情里没有这一屏", "改做了什么", "不写抓取文件的名字", "也不写文件有几个")),):
        page = HERE / "references" / name
        body = page.read_text(encoding="utf-8") if page.is_file() else ""
        failures += [f"{label} do not say (issue 37): {n}" for n in needles if n not in body]
        if quotes_the_owner(body):
            failures.append(f"{label} quote the owner (issue 37)")

    # Issue 39: our column has no scroll of its own; a column taller than the window travels with the page until its last line shows, then holds. Rules only, a pointer to the issue.
    for label, name, needles in (("the stage 3 notes", "stage-3-conversion-advice.md", ("issue 40", "随页面正常滚动", "不固定在窗口里", "没有自己的滚动条")),):
        page = HERE / "references" / name
        body = page.read_text(encoding="utf-8") if page.is_file() else ""
        failures += [f"{label} do not say (issue 40): {n}" for n in needles if n not in body]
        if quotes_the_owner(body):
            failures.append(f"{label} quote the owner (issue 40)")

    pin = re.compile(r"800\s*(?:[×xX*]|by)\s*800|\(800,\s*800\)|\[800,\s*800\]|800x800")
    for path in sorted(HERE.rglob("*")):
        if path.is_file() and path.suffix in {".md", ".py", ".json"} and path.name not in {"tmall-rules.md", "skill-text.test.py"}:
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if pin.search(line):
                    failures.append(f"{path.relative_to(HERE).as_posix()}:{n} still pins main images to one fixed size (the sizes live in references/tmall-rules.md)")

    # the source line of each stage page names a section the spec really has (read from the private spec when this copy has it, else against the
    # names the rewrite replaced), and never quotes an English label from one of the owner's earlier choices: pages state rules, not his words
    spec = HERE.parents[2] / "work" / "docs" / "specs" / "2026-10-25-tmall-product-content-spec.md"
    headings = set(re.findall(r"(?m)^#{2,3} (.+?)\s*$", spec.read_text(encoding="utf-8"))) if spec.is_file() else None
    replaced = ("Stage 1 — Fact and claims sheet", "Stage 5 — Images", "Stage 6 — Checks", "Stage 7 — Approval page", "Stage 8 — Handover and results")
    for page in sorted((HERE / "references").glob("stage-*.md")):
        source = next((l for l in page.read_text(encoding="utf-8").splitlines() if l.startswith("来源")), "")
        for quoted in re.findall(r"“([A-Za-z][^”]*)”", source):
            if not quoted.startswith("Stage"):
                failures.append(f"{page.name}: the source line quotes the English label {quoted!r}; state the rule and point at the date of the decision instead")
            elif quoted in replaced or (headings is not None and quoted not in headings):
                failures.append(f"{page.name}: the source line cites the spec section {quoted!r}, which the spec no longer has")

    # Issue 27: the conversion page is built for the owner's approval; PRODUCT.md records who reads it and what leads, scoped to that page only, and the
    # stage 3 notes say the words lead in full-width rows with the rest folded. Rules only: a pointer to the issue, no quotes
    product = HERE / "PRODUCT.md"
    body = product.read_text(encoding="utf-8") if product.is_file() else ""
    failures += [f"PRODUCT.md does not say (issue 27): {n}" for n in ("issue 27", "转化与改写方案.html", "## Users", "## Platform", "full width", "closed by default",
                                                                      "nothing is dropped", "every brand")
                 if n not in body]
    if quotes_the_owner(body):
        failures.append("PRODUCT.md quotes the owner (issue 27)")
    s3 = (HERE / "references" / "stage-3-conversion-advice.md").read_text(encoding="utf-8")
    failures += [f"the stage 3 notes do not say (issue 27): {n}" for n in ("issue 27", "整行", "点开才看") if n not in s3]
    failures += [f"the stage 3 notes still give the issue 16 layout (issue 27): {n}" for n in ("旧文和新文并排", "页面是中文，按这个顺序") if n in s3]

    # Issue 28: the page's colours come from the brand's profile, it shows no codes, says each fact once and opens pictures in the page; a detail screen
    # lists only the leader screens it follows, or one no_leader entry with its reason. Rules only, a pointer to the issue, no quotes
    failures += [f"the stage 3 notes do not say (issue 28): {n}" for n in ("issue 28", "品牌画像", "中性色", "4.5 比 1", "不显示编号", "第1款", "只在一处说", "Esc",
                                                                          "`no_leader`", "`none_here`")
                 if n not in s3]
    failures += [f"the stage 3 notes still list the summary section (issue 28): {n}" for n in ("、摘要、",) if n in s3]
    failures += [f"PRODUCT.md does not say (issue 28): {n}" for n in ("issue 28", "profile", "plain name", "one place") if n not in body]

    # Issues 94 and 95 are on main: the hold file releases both tools, and the page says so beside the hold rule
    import json
    held = json.loads((HERE / "references" / "held.json").read_text(encoding="utf-8"))
    for tool, issue in (("ai-image-gen", "95"), ("skill-quality-gate", "94")):
        entry = held.get(tool, {})
        if entry.get("held", True) or issue not in entry.get("released", ""):
            failures.append(f"references/held.json does not release {tool} with issue {issue} recorded as confirmed on main")
    if "两项都已放行" not in text:
        failures.append("SKILL.md does not say both held tools are released")

    meta = HERE / "EASEL-META.md"
    meta_text = meta.read_text(encoding="utf-8") if meta.is_file() else ""
    if not all(n in meta_text for n in ("tmall-product-content", "tmall_advice.py", "conversion-advice.example.json")):
        failures.append("EASEL-META.md is missing, does not name the skill, or does not list tmall_advice.py and the example advice file")
    return failures


if __name__ == "__main__":
    failures = run()
    for line in failures:
        print("FAIL", line)
    print("PASS" if not failures else f"{len(failures)} failed")
    sys.exit(1 if failures else 0)
