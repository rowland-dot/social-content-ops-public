"""Stage 3 conversion advice: finds the method packs (never copies them), checks the advice file, and writes the page plan from the approved advice.

The advice file is `conversion-advice.json` in the product folder. The allowed values are the constants below; the file's structure is shown by
references/conversion-advice.example.json, which the tests keep identical to the stand-in data.

Issue 18: `check` returns problems about structure only (missing fields, wrong ids, evidence pointers that lead nowhere, a main image with no leaders,
a verdict stronger than the leaders' lines allow). Every wording rule (evidence grade, red cards, brand red lines, platform wording, advertising law,
prices, bundles, competitor names, word-for-word copying) is a note beside the line: `notes` returns them, nothing is refused for them.

Issue 22 is the second exception: every selling-point card and every copy line carries `source_quote` (the source's own words, in the source's own language) and
`source_rank` (brand, competitor or reference), and `check` refuses a card or line with no quote, a quote not found word for word in the file or listing it cites,
and a line whose only source is reference material. That is a refusal of missing or unfound evidence, which is structure; it never refuses a word of our own line.

Issue 21 is the third: the five main images are one set, so `check` refuses two main-image lines (same image or not) that share a run of RUN_CHARS characters once the
product's own names (`build.own_names`) are set aside, or that quote the same source sentence, unless one line names the other in `proves`. Detail screens are not
compared, and a repeat in different words is not caught.

Issue 29 (kept) holds a reserved slot (a promotion strip or event mark with no settled price or campaign) to no text, and a headline's `highlight` to being part of
the headline's own text.

Issue 30 is the layout-first order, for every main image and every detail screen: analyse, then decide the layout, then fit the words. Each position carries an
analysis (`leaders`, one entry per studied listing: the leader image's job, its slots in order with role, box and words, what works and what does not) and one to three
layouts (a fixed slot list, each slot taking one leader slot and holding a word budget). `check` refuses an analysis that misses a listing, a slot that takes a slot the
analysis does not record, a budget above the leader slot's characters, a layout with more slots than the largest single analysed leader carries (a price strip split into
pieces counts as one), two or three layouts with no trade-off, and a line with no slot, two in one slot, an empty slot (a reserved price or event slot stays empty), or over
its budget. It replaces issue 20's per-role ceiling and issue 29's main image 1 floor and layout element list. The volume of wording is refused; no word is.

The issue 29 addendum, slot to slot since issue 30, holds every line whose slot takes a leader slot to that leader line: the line records it (`against`, the words of the slot it takes), a smaller mass or volume than that
line's is refused unless `why_still_favours` says why, a fact that line carries and a settled fact supports may not be dropped, and every line carries its looked
`review` (at least as much reason to click as the leader line, with the reason), a "no" failing the check before the owner is asked to approve.

Issue 31 closes six gaps in that order. (1) A layout combines the strengths of several leaders: at a position where two or more listings' images are recorded with slots, a layout
whose slots all take from one listing is refused (a one-slot layout is exempt), and every layout records `uses` (recorded goods of other leaders it takes). (2) A line is measured
against a leader slot on the same point: every leader slot and every line carries `point`, from one fixed list (POINTS, each with its Chinese name; a result names its area); a
line whose point differs from the slot it takes is refused, and a point no leader makes goes in a slot with `no_leader_has` (budget at most the longest leader slot of that role).
(3) Boxes: slots may not overlap each other or the pack (`pack`, recorded on every main-image layout), slots are listed in reading order, each layout records the leader whose
`arrangement` it follows, and three or more positions of one kind that share one layout template while the leaders they follow do not are refused. (4) A review records
`theirs_has`; a review marked true with anything in it, or with a conceding phrase in its reason, is refused. (5) The order is the leaders' order: each analysis entry with an
image records `screen`, each studied listing records its set-apart screens and content-screen counts, and a position the leaders place earlier than a position ahead of it is
refused unless a call names it. (6) Two lines of one layout with the same point are refused, and a main-image slot with `no_leader_has` needs a call naming the image.
(7) Every line is a selling point, never paperwork: every leader slot and every copy line records `sells` (what it sells the buyer); a line whose words carry a PAPERWORK marker
(a credential, a supplier or maker, a partnership, a process or traceability statement, a count of studies) is refused unless it records `supports` (the slot of another line
of its layout that sells and that it backs up), a headline slot is refused such a line outright, and a layout in which every line is paperwork is refused. Issue 32: a paperwork line that is tied to a result (its point is one of
SELLING_POINTS and its `gets` holds the words of its own text that say what the buyer gets) is none of that: it may be a headline, needs no `supports` and counts as a selling line."""
from __future__ import annotations
import argparse, difflib, itertools, os, re, statistics, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tmall_common as common, tmall_copy, tmall_plan, tmall_prices, tmall_rules
import private_work

ADVICE_FILE = "conversion-advice.json"
PACKS_FOLDER = "team-packages/xiaobai-ecommerce"
PACKS = ["detail-page-optimizer", "selling-point-brainstorm", "competitor-analyzer", "main-image-analysis",
         "main-image-optimizer", "main-image-design-brief", "detail-page-image-generator", "review-analyzer"]
# Reference files the design does not apply, so no agent is sent to read them: report-export and screenshot tooling, and the review pack's
# written good reviews, planted buyer questions and ranking-algorithm scores (writing reviews for one's own store is not built or suggested).
NOT_READ = {"export-guide.md", "screenshot-guide.md", "output-templates.md", "algorithm-mapping.md"}

PAGE_SOURCES = ("live", "team_version")
STRATEGY_FIELDS = ("type", "surface_need", "real_need", "if_not_buy", "main_resistance", "opening_strategy")
CHAIN_STAGES = ("first_screen", "need", "selling_point", "trust", "close")
GRADES = ("excellent", "good", "clear_problem", "seriously_hurts")
CONFIDENCE = ("high", "medium", "low")
VERDICTS = ("keep", "move_up", "move_down", "redo", "delete")
QUESTIONS = ("what_is_it", "whats_it_to_me", "why_you", "is_it_true", "what_after")
CARD_GRADES = ("green", "yellow", "red")
QUADRANTS = ("exclusive", "common", "weakness", "blank")
UNPLACED = "unplaced"
KINDS = ("number", "effect", "scene", "emotion", "fact", "price")
NUMBER_OR_EFFECT = ("number", "effect")
TIERS = ("headline", "needed", "extra")
MARKS = ("kept", "rewritten", "new")
FIX_FIELDS = ("location", "current", "change_to", "sample_copy", "picture_advice", "reason", "chain_stage", "measure")
FIX_LIMITS = {"P0": (2, 3), "P1": (3, 5), "P2": (2, 3)}
BLOCKER_KINDS = ("wrong_fact", "ad_law", "platform_rule")
BLOCKER_FIELDS = ("where", "wrong", "why")
GAP_KINDS = ("learn", "counter", "avoid", "test")
# issue 17: the head-to-head comparison, and the evidence pointer every statement about a competitor carries (listing: brand and item id, plus a
# reference the owner can open: a knowledge-base id or a capture file name)
COMPARE_VERDICTS = ("win", "level", "lose")
EVIDENCE_FIELDS = ("brand", "item_id", "ref")
LEADER_WORDS = ("领先", "头部", "竞品", "同行", "leaders", "competitors")     # a fix or call that says what the leaders do
BRAND_DIR_SETTING = "TMALL_BRAND_DIR"                                       # names the brand's knowledge-base folder when the profile mapping cannot
BRIEF_FIELDS = ("task", "claim", "structure", "stress", "weaken", "leave_out")
# issue 18: the leaders' own words on the matching image of each studied listing. Strength order of a line's kind for "at least as strong a reason to
# click": a number or an effect ranks above a scene or an emotion, which rank above a fact or a price.
NOT_RECORDED = "not_recorded"
LEADER_KINDS = KINDS + ("none",)
STRENGTH = {"number": 3, "effect": 3, "scene": 2, "emotion": 2, "fact": 1, "price": 1, "none": 0}
# a brief's leave_out lists props, background and staging only; a term below means it names wording, a price, a promotion, an effect claim, or a
# before/after or certificate picture (issue 18). Lower case: the check lowers the text first.
LEAVE_OUT_WORDING = ("功效", "效果", "价格", "价钱", "促销", "折扣", "优惠", "文案", "文字", "卖点", "证书", "认证", "前后对比", "对比图",
                     "before", "after", "price", "promo", "discount", "claim", "certificate", "wording")
# issue 30: the jobs an image or screen does for the buyer (the fixed list, each with its Chinese name: a main image's role is the job most analysed leaders' images do at
# its position, and "close" is not one), the roles a slot takes, and the number of layouts a position may offer
ROLES = {"click": "点击", "trust_proof": "信任证明", "ingredient_source": "成分与产地", "mechanism": "成分或机理", "dosage_usage": "用量与用法",
         "effect_results": "效果与结果", "scene": "场景", "price_offer": "价格与优惠"}
SLOT_ROLES = {"headline": "大字标题", "highlight": "高亮短语", "benefit": "带图标的好处点", "badge": "徽章或印章", "product_name": "产品名行", "promo": "价格或促销条"}
MAX_LAYOUTS = 3
# issue 31: the kinds of thing a line or a leader slot says (the fixed list, each with its Chinese name; generic to any brand, product or category). A leader slot is held to
# the line that fills the slot taking it on this point; a result names the area or outcome it is about as part of the point ("result:<area>"), so two results on different
# areas are different points.
POINTS = {"what_it_is": "是什么产品", "amount": "用量或规格", "contents": "含有什么", "left_out": "不含什么", "origin": "产地或来源", "how_to_use": "怎么用或什么时候用",
          "proof": "检测或认证证明", "reputation": "口碑或销量", "result": "效果或结果", "price": "价格", "offer": "赠品或优惠"}
RESULT_POINT = "result"
# a review's reason that gives the leader line the win cannot carry `true` (lower case; the reason is lowered first). A review is judged, never a word of our page copy (issue 18).
# Issue 34 adds the wording concessions (a review that says the line is looser, more colloquial or less standard than the leader line); they come first so a longer phrase is named whole.
WORDING_CONCESSIONS = ("换成口语", "改成口语", "更口语", "没有它工整", "不如它紧凑", "不如它规范", "more colloquial", "less standard", "looser")
CONCEDING = WORDING_CONCESSIONS + ("it is stronger", "not stronger", "we have none", "its information is richer",
             "它更强", "他们更强", "对方更强", "领先者更强", "没有他们强", "不如它", "不如对方", "我们没有", "它的信息更丰富", "对方的信息更丰富")
# issue 34: filler a line may not carry unless the leader line beside it carries the same: adverbs and intensifiers anywhere, sentence-final particles only at the end of the line or of
# one of its halves, and a doubled character before 的 or 地 (a doubled form excuses a doubled form). Generic to any product or category.
FILLER = ("总是", "一直", "真的", "超级", "特别", "非常", "其实", "简直", "好像", "有点")
FILLER_PARTICLES = ("啦", "呢", "吧", "哦", "呀", "嘛")
DOUBLED_DE = re.compile(r"([一-鿿])\1[的地]")
HALF_SEPARATORS = re.compile(r"[\s、，,/|｜·]+")     # a line splits into halves at whitespace and at these separators
PARALLEL_GAP = 1                                      # a leader line is two parallel halves when it has exactly two and their characters differ by at most this
TERM_ROLES = ("headline", "highlight", "benefit")     # the slots whose review must record the leader's terms; on the others `terms` is optional
TERM_MIN_LETTERS = 2
WORDING = "(issue 34)"
# issue 31, gap 7: a line whose words carry one of these is paperwork (a credential, a supplier's or maker's name, a partnership, a process or traceability statement, a count of
# studies, a certificate), not a selling point; it may stand only as the support inside a line that sells. Lower case; the line is lowered first. Generic to any product.
PAPERWORK = ("认证", "证书", "合作伙伴", "原料商", "供应商", "工厂", "可追溯", "追溯", "临床研究", "项研究", "certificate", "certified", "partner", "supplier", "manufacturer",
             "traceable", "studies")
HEADLINE_PAPERWORK, UNSUPPORTED_PAPERWORK = "a headline slot carries a paperwork line", "its words are paperwork"
# issue 32: a paperwork line is tied to a result, and so is allowed (a headline too), when its point is one of these selling kinds (a result or a feeling, an ease, a value) and it
# records `gets`, the words of its own text that say what the buyer gets. Generic to any product.
SELLING_POINTS = ("result", "how_to_use", "price", "offer")
GETS_MIN_LETTERS = 2
ORDER_TOLERANCE = 0.15                   # a position the leaders place this much earlier than a position ahead of it is out of their order
OVERLAP_TOLERANCE = 0.005                # two boxes that share less than this fraction of the image's area (a shared edge, a sliver) do not overlap
GRID = 3                                 # the signature of a layout: the cells of a GRID by GRID grid that its slot centres and the pack's centre fall in
# issue 29 addendum: the quantities two lines are compared on (a bigger dose is a stronger reason to click), each unit with its size in mg or ml
MASS_MG = {"mg": 1, "毫克": 1, "g": 1000, "克": 1000, "kg": 1000000, "千克": 1000000, "公斤": 1000000}
VOLUME_ML = {"ml": 1, "毫升": 1, "l": 1000, "升": 1000}
QUANTITY = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(mg|ml|kg|毫克|毫升|千克|公斤|g|l|克|升)(?![A-Za-z])", re.I)
NOTE_FIELDS = ("rule", "source", "safer")
# issue 22: the three ranks of a source. brand: the brand's own site and material in their original language (a `ref` quote). competitor: a winning
# leader's own words (a `leader` quote). reference: the team's Chinese, translations, earlier drafts: read for how to reword, never the source.
SOURCE_RANKS = ("brand", "competitor", "reference")
RUN_CHARS = 5                             # issue 21: two main-image lines that share a run of this many characters (own names set aside) repeat each other
MIN_QUOTE_CHARS = 8                      # a quote shorter than this (whitespace and markdown marks not counted) cannot stand in for a sentence
QUOTE_STRIPPED = re.compile(r"[\s*`]")     # removed from both sides before a quote is compared; nothing else is normalised
CHINESE = re.compile(r"[一-鿿]")
ASSET_STATUSES = ("ready", "crop_reuse", "shoot_required", "ai_generatable", "blocked")
MAX_BLOCKERS, MAX_QUESTIONS, MAX_HEADLINE_CARDS = 10, 3, 3
PART_LISTS = ("main_images", "detail_screens", "fixes", "cards", "blockers", "questions")   # the parts a ruling names by id: M1 to M5, D1 onwards, X, K, R, Q
# whole sections with no part ids: a ruling names them by section, and a ruling that names none of them may not change them (autoplan DX review)
SECTION_PARTS = ("product", "page_read", "diagnosis", "attribution", "strategy_card", "chain", "current_screens", "data_line", "comparison", "gaps",
                 "build", "deleted_screens", "calls")

# ---- the method packs: found where the private work folder keeps them, never copied -------------------------------------------------

def pack_files(root: Path, name: str) -> list[Path] | None:
    """The files of one pack that stage 3 reads: its SKILL.md and every reference text (.md or .json) except those in NOT_READ. HTML templates,
    example reports and the pack's own scripts are not read. None when the pack is not there."""
    for outer in sorted(root.glob(f"{name}-v*")):
        for inner in sorted(p for p in outer.iterdir() if p.is_dir()):
            if (inner / "SKILL.md").is_file():
                refs = sorted(p for p in (inner / "references").glob("*") if p.suffix in {".md", ".json"} and p.name not in NOT_READ) if (inner / "references").is_dir() else []
                return [inner / "SKILL.md", *refs]
    return None

def cmd_packs(root: Path | None = None) -> int:
    if private_work.work_dir(root) is None:
        print("The method packs are not on this machine. " + private_work.missing_message("The method packs"), file=sys.stderr); return 2
    folder = private_work.private_file(PACKS_FOLDER, root)
    found = {n: pack_files(folder, n) for n in PACKS} if folder else {}
    missing = [n for n in PACKS if not found.get(n)]
    if missing:
        print(f"The method packs are not on this machine: missing {', '.join(missing)} under {folder or PACKS_FOLDER} (each pack is "
              "<name>-v<version>/<folder>/SKILL.md). Nothing is improvised in their place; the owner places the packs there.", file=sys.stderr)
        return 2
    for n in PACKS:
        print("\n".join(str(f) for f in found[n]))
    return 0

# ---- the advice file's parts -------------------------------------------------------------------------------------------------------

def parts(advice: dict) -> dict:
    """Part id (or section name) -> its content, for comparing two versions of the advice file: every byte of the file belongs to one part."""
    out = {p["id"]: p for key in PART_LISTS for p in advice.get(key, []) if isinstance(p, dict) and p.get("id")}
    out.update({key: advice[key] for key in SECTION_PARTS if key in advice})
    return out

def _text(x) -> bool:
    return isinstance(x, str) and x.strip() != ""

def _copy_parts(advice: dict) -> list[dict]:
    return advice.get("main_images", []) + advice.get("detail_screens", [])

# ---- the check ---------------------------------------------------------------------------------------------------------------------

def _diagnosis_problems(a: dict) -> list[str]:
    out, d = [], a.get("diagnosis") or {}
    if not _text(d.get("sentence")) or len([x for x in d.get("top_dropoffs", []) if _text(x)]) != 3:
        out.append("diagnosis: needs the one-sentence diagnosis and exactly three top drop-off points")
    read = a.get("page_read") or {}
    if read.get("source") not in PAGE_SOURCES or not _text(read.get("label")):
        out.append("page_read: the diagnosis must say which current page it read (the live listing with its capture date, or the team version with its knowledge-base id)")
    if not _text((a.get("attribution") or {}).get("main_cause")):
        out.append("attribution: names no main cause")
    if not _text(a.get("data_line")):
        out.append("data_line: the diagnosis must carry its data line (without back-office data, one line saying it rests on page structure and visible "
                   "material only; with the per-product sheet or screenshots, the figures used and the period)")
    card = a.get("strategy_card") or {}
    lacking = [k for k in STRATEGY_FIELDS if not _text(card.get(k))]
    if lacking:
        out.append(f"strategy_card: lacks {', '.join(lacking)}")
    if sorted(c.get("stage") or "" for c in a.get("chain", [])) != sorted(CHAIN_STAGES):
        out.append(f"chain: needs exactly the five stages {', '.join(CHAIN_STAGES)}")
    for c in a.get("chain", []):
        if c.get("grade") not in GRADES: out.append(f"chain {c.get('stage')}: lacks a grade ({'/'.join(GRADES)})")
        if c.get("confidence") not in CONFIDENCE: out.append(f"chain {c.get('stage')}: lacks a confidence ({'/'.join(CONFIDENCE)})")
    return out

def _screen_problems(a: dict) -> list[str]:
    out, screens = [], {s.get("id"): s for s in a.get("current_screens", [])}
    for s in screens.values():
        if s.get("verdict") not in VERDICTS:
            out.append(f"current screen {s.get('id')}: verdict {s.get('verdict')!r} is not one of {', '.join(VERDICTS)}")
    used: dict[str, list[dict]] = {}
    for d in a.get("detail_screens", []):
        if d.get("mark") not in MARKS:
            out.append(f"{d.get('id')}: mark {d.get('mark')!r} is not one of {', '.join(MARKS)}"); continue
        if d["mark"] == "rewritten" and not _text(d.get("old_text")): out.append(f"{d.get('id')}: a rewritten screen must show the old text")
        if d["mark"] == "new" and not _text(d.get("reason")): out.append(f"{d.get('id')}: a new screen must say why it is added")
        if d["mark"] in ("kept", "rewritten"):
            if d.get("from_screen") not in screens: out.append(f"{d.get('id')}: marked {d['mark']} but names no current-page screen it comes from")
            used.setdefault(d.get("from_screen"), []).append(d)
    if not any(d.get("mark") in ("rewritten", "new") for d in a.get("detail_screens", [])):
        out.append("the rewrite has no rewritten screen and no new screen")
    listed = {x.get("from_screen"): x for x in a.get("deleted_screens", [])}
    for sid, s in screens.items():
        if s.get("verdict") == "redo" and not any(d["mark"] == "rewritten" for d in used.get(sid, [])):
            out.append(f"current screen {sid} is marked redo but no rewritten screen comes from it")
        if s.get("verdict") == "delete":
            if used.get(sid): out.append(f"current screen {sid} is marked delete but {used[sid][0].get('id')} comes from it")
            if not _text((listed.get(sid) or {}).get("reason")): out.append(f"current screen {sid} is marked delete but is not listed once with its reason")
    return out

def _id_problems(a: dict) -> list[str]:
    out, seen = [], {}
    for key in PART_LISTS:
        for p in a.get(key, []):
            pid = p.get("id")
            if not _text(pid): out.append(f"{key}: an entry has no part id"); continue
            if pid in seen: out.append(f"part id {pid} is used twice ({seen[pid]} and {key})")
            seen.setdefault(pid, key)
    return out

def _card_problems(a: dict, settled: set) -> list[str]:
    out, cards = [], a.get("cards", [])
    for c in cards:
        for key, ok in (("point", _text(c.get("point"))), ("question", c.get("question") in QUESTIONS), ("grade", c.get("grade") in CARD_GRADES), ("source", _text(c.get("source"))),
                        ("quadrant", c.get("quadrant") in QUADRANTS), ("placement", _text(c.get("placement"))), ("benefit id", _text(c.get("benefit_id")))):
            if not ok: out.append(f"card {c.get('id')}: lacks its {key}")
        if c.get("grade") == "green" and not any(f in settled for f in c.get("fact_ids", [])):
            out.append(f"card {c.get('id')}: a green card must name a settled fact-sheet id")
        elif c.get("grade") == "green":                      # one settled id is not enough: the page shows the card as proven, so every id it names must be
            out += [f"card {c.get('id')}: a green card rests on {f}, which is not a settled fact" for f in c.get("fact_ids", []) if f not in settled]
    if sum(1 for c in cards if c.get("headline")) > MAX_HEADLINE_CARDS:
        out.append(f"more than {MAX_HEADLINE_CARDS} cards are marked as headline points")
    return out

def _kept(items: list[dict], screens: dict, label: str) -> list[str]:
    return [f"{label} {i.get('id')}: lists an item the diagnosis marks keep" for i in items
            if i.get("verdict") == "keep" or (screens.get(i.get("from_screen")) or {}).get("verdict") == "keep"]

def _fix_problems(a: dict) -> list[str]:
    out, fixes = [], a.get("fixes", [])
    for level, (lo, hi) in FIX_LIMITS.items():
        n = sum(1 for f in fixes if f.get("level") == level)
        if not lo <= n <= hi: out.append(f"fixes: {level} has {n} fixes; it needs {lo} to {hi}")
    for f in fixes:
        if f.get("level") not in FIX_LIMITS: out.append(f"fix {f.get('id')}: level {f.get('level')!r} is not P0, P1 or P2")
        out += [f"fix {f.get('id')}: lacks {k}" for k in FIX_FIELDS if not _text(f.get(k))]
        if _text(f.get("chain_stage")) and f["chain_stage"] not in CHAIN_STAGES:
            out.append(f"fix {f.get('id')}: chain_stage {f['chain_stage']!r} is not one of {', '.join(CHAIN_STAGES)}")
    return out

def _blocker_problems(a: dict, rules: dict) -> list[str]:
    out, blockers = [], a.get("blockers", [])
    confirmed = {p for p, r in tmall_rules.walk(rules) if r["status"] == "confirmed"}
    if len(blockers) > MAX_BLOCKERS: out.append(f"blockers: {len(blockers)} lines; at most {MAX_BLOCKERS}")
    for b in blockers:
        i, kind = b.get("id"), b.get("kind")
        if kind not in BLOCKER_KINDS: out.append(f"blocker {i}: kind {kind!r} is not one of {', '.join(BLOCKER_KINDS)}")
        if not _text(b.get("safer")): out.append(f"blocker {i}: has no safer wording")
        if kind == "ad_law" and not _text(b.get("law_article")): out.append(f"blocker {i}: an advertising-law line names no law article")
        if kind == "platform_rule" and not _text(b.get("rule_entry")): out.append(f"blocker {i}: a platform line names no rules-file entry")
        elif kind == "platform_rule" and b["rule_entry"] not in confirmed:
            out.append(f"blocker {i}: {b['rule_entry']} is not a confirmed rule in the rules file")
    return out

def _question_problems(a: dict) -> list[str]:
    qs = a.get("questions", [])
    out = [f"questions: {len(qs)} questions for the owner; at most {MAX_QUESTIONS}"] if len(qs) > MAX_QUESTIONS else []
    for q in qs:
        if not _text(q.get("recommended")): out.append(f"question {q.get('id')}: has no recommended answer")
        if not _text(q.get("full_text")): out.append(f"question {q.get('id')}: lacks the full text it asks about")
    return out

def _shown_problems(a: dict) -> list[str]:
    """What the conversion page shows and the spec requires (3c gaps, 3e briefs and assets, 3f blocker lines, 3g questions, deleted screens):
    a file that passes the check never breaks the page."""
    out, ids = [], {p.get("id") for p in _copy_parts(a)}
    gaps = a.get("gaps", [])
    if not gaps:
        out.append("gaps: the competitor gaps are missing")
    for g in gaps:
        kind, text = g.get("kind"), g.get("text")
        if kind not in GAP_KINDS:
            out.append(f"gap {text!r}: kind {kind!r} is not one of {', '.join(GAP_KINDS)}"); continue
        if not _text(text): out.append(f"gap ({kind}): lacks its text")
        if kind in ("learn", "counter") and g.get("answered_by") not in ids:
            out.append(f"gap ({kind}) {text!r}: names no image or screen of the rewrite that answers it")
        if kind == "avoid" and not _text(g.get("left_out_because")):
            out.append(f"gap (avoid) {text!r}: does not say what the rewrite leaves out and why")
    for m in a.get("main_images", []):
        lacking = [k for k in BRIEF_FIELDS if not _text((m.get("brief") or {}).get(k))] + [k for k in ("click_reason",) if not _text(m.get(k))]
        if lacking: out.append(f"{m.get('id')}: lacks {', '.join(lacking)}")
    for d in a.get("detail_screens", []):
        if any(not _text(x.get("need")) or x.get("status") not in ASSET_STATUSES for x in d.get("assets", [])):
            out.append(f"{d.get('id')}: an asset needs what is needed and a status ({', '.join(ASSET_STATUSES)})")
    for b in a.get("blockers", []):
        lacking = [k for k in BLOCKER_FIELDS if not _text(b.get(k))]
        if lacking: out.append(f"blocker {b.get('id')}: lacks {', '.join(lacking)}")
    for q in a.get("questions", []):
        if not _text(q.get("text")) or len([o for o in q.get("options", []) if _text(o)]) < 2:
            out.append(f"question {q.get('id')}: needs its question and at least two options")
    out += [f"deleted screen {x.get('from_screen')}: needs the current screen it removes and its reason" for x in a.get("deleted_screens", [])
            if not (_text(x.get("from_screen")) and _text(x.get("reason")))]
    out += [f"call {n}: lacks its text" for n, c in enumerate(a.get("calls", []), 1) if not _text(c.get("text"))]
    return out

def _worked_price(w: dict, prices: dict):
    """The price a line says it worked out, recomputed here from a settled price with the skill's price code; None when it cannot be."""
    try:
        base = prices[w["from_fact"]]
        if w.get("kind") == "per_day": return tmall_prices.per_day(base, w["pack_g"], w["daily_g"])
        if w.get("kind") == "per_serve": return tmall_prices.per_serve(base, w["serves"])
    except (KeyError, TypeError, ValueError, ArithmeticError):
        return None
    return None

def _settled_prices(sheet: dict) -> dict:
    return {f["id"]: tmall_prices.money(f["text"]) for f in sheet["facts"] if f["kind"] == "price" and f["status"] == "settled"}

def _at(notes: list[dict], **loc) -> list[dict]:
    """Notes the check computed, put where they sit (`part`, `line`); `origin` tells them from the notes the writer wrote on the line."""
    return [{**n, **loc, "origin": "check"} for n in notes]

def _price_notes(where: str, text: str, worked_line, prices: dict) -> list[dict]:
    """A price in `text` that is neither a settled price nor one the line worked out (with its basis shown, and reproduced by the price code) gets a
    note that names the settled prices as the safer wording."""
    out, allowed = [], set(prices.values())
    if worked_line:
        worked = _worked_price(worked_line, prices)
        if worked is None or not _text(worked_line.get("basis")):
            out.append(tmall_rules.note(where, "price", "写明的算出价格没有从已定价格算出，或没写算法", "价格表和价格代码（tmall_prices）",
                                        tmall_copy.price_hint(allowed) + "；算出的价格要写明算法"))
        else:
            allowed.add(worked)
    return out + [tmall_rules.note(where, "price", f"价格 {p} 既不是已定价格，也没有写明算法", "价格表和价格代码（tmall_prices）", tmall_copy.price_hint(allowed))
                  for p in tmall_prices.check_printed(text, allowed)]

def _slot_of(part: dict, ln: dict):
    """The layout slot a copy line fills (issue 30): the slot of the layout the line names; None when it names none that exists."""
    lay = next((l for l in part.get("layouts") or [] if isinstance(l, dict) and l.get("id") == ln.get("layout")), None)
    return next((x for x in (lay or {}).get("slots") or [] if isinstance(x, dict) and x.get("id") == ln.get("slot")), None)

def _reserved(part: dict, ln: dict) -> bool:
    """Issue 29, as slots since issue 30: a price strip or event mark with no settled price or campaign is a reserved slot. It holds its place and size and
    carries no text, so a line filling it is not a line of the page."""
    return bool((_slot_of(part, ln) or {}).get("reserved"))

def _highlight_problems(where: str, ln: dict, part: dict) -> list[str]:
    """Issue 29: the key phrase a headline highlights is recorded as a substring of the headline's own text (whitespace aside), and checked as one."""
    h = ln.get("highlight")
    if h is None:
        return []
    if (_slot_of(part, ln) or {}).get("role") != "headline": return [f"{where}: highlight belongs on a headline slot"]
    if not _text(h) or _squeeze(h) not in _squeeze(ln.get("text")): return [f"{where}: highlight {h!r} is not part of the headline text"]
    return []

def _line_problems(a: dict, sheet: dict, rules: dict) -> list[str]:
    """Structure of every copy line: its card, kind, tier, number source and the notes the writer wrote. Wording is `_line_notes`, never here."""
    out = []
    cards = {c.get("id"): c for c in a.get("cards", [])}
    for part in _copy_parts(a):
        for ln in part.get("copy", []):
            where, card = f"{part.get('id')} line {ln.get('id', '?')}", cards.get(ln.get("card"))
            if _reserved(part, ln):                             # issue 29: a slot that holds its place and carries no words has no card, kind, tier or source
                continue
            out += _highlight_problems(where, ln, part)
            if card is None: out.append(f"{where}: cites no selling-point card")
            elif card.get("placement") != part.get("id") and not (card.get("grade") == "red" and card.get("placement") == UNPLACED):
                out.append(f"{where}: cites card {card['id']}, which is placed on {card.get('placement')}")
            if not _text(ln.get("sells")): out.append(f"{where}: lacks its sells (what it sells the buyer, in the buyer's terms)")
            if ln.get("kind") not in KINDS: out.append(f"{where}: lacks its kind ({'/'.join(KINDS)})")
            if ln.get("tier") not in TIERS: out.append(f"{where}: lacks its tier ({'/'.join(TIERS)})")
            if ln.get("kind") == "number" and not _text(ln.get("source")): out.append(f"{where}: a number line has no source line")
            for n in ln.get("notes") or []:
                out += [f"{where}: a note lacks its {k}" for k in NOTE_FIELDS if not (isinstance(n, dict) and _text(n.get(k)))]
    return out

def _line_notes(a: dict, sheet: dict, rules: dict) -> list[dict]:
    """The advice beside every copy line: the card's grade, prices, bundles, competitor names, the rules-file word lists, the brand's red lines,
    a line that repeats a leader's own words, and the notes the writer wrote."""
    out, cards = [], {c.get("id"): c for c in a.get("cards", [])}
    prices, brands, examples, bundles = _settled_prices(sheet), _brands(a), tmall_copy.example_facts(sheet), sheet.get("bundle_rows", [])
    leaders = {p.get("id"): p.get("leaders") or [] for p in a.get("main_images", [])}
    for part in _copy_parts(a):
        for ln in part.get("copy", []):
            if _reserved(part, ln): continue
            loc, where, text, card = {"part": part.get("id"), "line": ln.get("id")}, f"{part.get('id')} line {ln.get('id', '?')}", ln.get("text") or "", cards.get(ln.get("card"))
            mine = []
            if card is not None and card.get("grade") == "red":
                mine.append(tmall_rules.note(where, "red_card", f"引用了未证实（红）的卖点卡 {card['id']}", f"卖点卡 {card['id']} 的证据等级为未证实",
                                             "先补上这张卡需要的证明（" + str(card.get("proof_needed") or "见卡片") + "），或改写成场景句或已证实的说法"))
            if card is not None and ln.get("kind") in NUMBER_OR_EFFECT and card.get("grade") != "green":
                mine.append(tmall_rules.note(where, "number_grade", f"{common.KIND_ZH.get(ln['kind'], ln['kind'])}类文案引用了证据等级不是“已证实”的卖点卡 {card['id']}", f"卖点卡 {card['id']} 的证据等级",
                                             "补上这张卡的证明，或把这句改写成场景或事实类的写法"))
            mine += _price_notes(where, text, ln.get("worked"), prices)
            mine += tmall_copy.bundle_note(where, text, bundles)
            mine += [tmall_rules.note(where, "competitor", f"商品页上写了读过的竞品的品牌名 {b}", "广告法第十三条（贬低他人的商品或服务）",
                                      "写我们自己的事实，不点名对方" + (f"，例如：{'；'.join(examples)}" if examples else "")) for b in brands if b.lower() in text.lower()]
            mine += tmall_rules.word_notes(text, rules, where, examples)
            mine += tmall_copy.forbidden_notes(where, text, sheet.get("forbidden", []), examples)
            mine += _copying_notes(where, text, leaders.get(part.get("id"), []), examples)
            out += _at(mine, **loc)
            out += [{**tmall_rules.note(where, "written", n["rule"], n["source"], n["safer"]), **loc, "origin": "written"}
                    for n in ln.get("notes") or [] if isinstance(n, dict) and all(_text(n.get(k)) for k in NOTE_FIELDS)]
    return out

MIN_COPIED = 4        # a leader's line this short ("x") is not a quotation worth a note

def _copying_notes(where: str, text: str, leaders: list, examples=()) -> list[dict]:
    """A line that repeats one of its image's leader lines word for word: the leaders' own words are the starting point (issue 18), so it is a note with
    a reworded alternative, never a refusal."""
    said = [l["text"] for l in leaders if isinstance(l, dict) and _text(l.get("text")) and l["text"] != NOT_RECORDED and len(l["text"].strip()) >= MIN_COPIED]
    return [tmall_rules.note(where, "copying", f"这句和领先者的原话一字不差：{s}", "阶段 2 的规律笔记（读过的商品）",
                             "用自己的话写同一个意思，落在我们自己的事实上" + (f"，例如：{'；'.join(examples)}" if examples else "")) for s in said if s.strip() in text]

# ---- the source's own words (issue 22) ---------------------------------------------------------------------------------------------------------

def _squeeze(text) -> str:
    return QUOTE_STRIPPED.sub("", text) if isinstance(text, str) else ""

def _studied(a: dict) -> set:
    return {l["item_id"] for l in (a.get("comparison") or {}).get("listings", []) if isinstance(l, dict) and _text(l.get("item_id"))}

def _heard(a: dict) -> dict:
    """Listing item id -> every recorded word of that listing on any main image or detail screen: an entry's `text` and each slot's `text`."""
    out: dict = {}
    for p in _copy_parts(a):
        for e in p.get("leaders") or []:
            if isinstance(e, dict) and _text(e.get("text")) and e["text"] != NOT_RECORDED:
                out.setdefault(e.get("item_id"), []).extend([e["text"], *[x["text"] for x in _leader_slots(e)]])
    return out

def _plain(ref: str) -> bool:
    return not (Path(ref).is_absolute() or ".." in Path(ref).parts)

def _cited_texts(ref: str, ev: dict):
    """The text of the file a `ref` quote cites, as a list (the file's own text when it is text, and its `_text/<path>.md` copy when the knowledge base
    keeps one); None when the reference does not lead to a file. A reference is a catalog id or file name, a plain path inside the brand's folder, or a
    capture file in the product folder."""
    brand, folder, listed = ev.get("brand_dir"), ev.get("folder"), (ev.get("paths") or {}).get(ref)
    where = [(Path(brand), listed)] if brand and listed and _plain(listed) else []
    if _plain(ref):
        where += [(Path(root), ref) for root in (brand, folder) if root]
    for root, rel in where:
        found, texts = False, []
        for p in (root / rel, root / "_text" / f"{rel}.md"):
            if p.is_file():
                found = True
                try:
                    texts.append(p.read_text(encoding="utf-8"))
                except (UnicodeDecodeError, OSError):
                    pass                      # not text: only its `_text` copy can hold the words
        if found:
            return texts
    return None

def _quote_problems(where: str, q, studied: set, heard: dict, ev) -> list[str]:
    """One quote: its shape (a ref or a leader, and its words, long enough), a ref quote in the original language, and that the words are in the
    cited file or in the cited listing's recorded words."""
    if not isinstance(q, dict) or not _text(q.get("text")):
        return [f"{where}: a quote lacks its text (the source's own words)"]
    ref, leader, text = q.get("ref"), q.get("leader"), q["text"]
    if _text(ref) == _text(leader):
        return [f"{where}: a quote names neither a ref nor a leader" if not _text(ref) else f"{where}: a quote names both a ref and a leader; it cites one"]
    if len(_squeeze(text)) < MIN_QUOTE_CHARS:
        return [f"{where}: quote {text!r} is shorter than {MIN_QUOTE_CHARS} characters (whitespace not counted); quote the whole sentence"]
    mine = _squeeze(text)
    if _text(leader):
        if leader not in studied:
            return [f"{where}: quote names leader {leader}, which is not a studied listing"]
        if not any(mine in _squeeze(t) for t in heard.get(leader, [])):
            return [f"{where}: quote not found word for word in the recorded words of listing {leader}: {text!r}"]
        return []
    if CHINESE.search(text):
        return [f"{where}: quote from {ref} contains Chinese, so it is reference material (rank 3), never the source; quote the original-language words: {text!r}"]
    if ev is None:
        return []
    texts = _cited_texts(ref, ev)
    if texts is None:
        return [f"{where}: quote cites {ref}, which does not resolve to a file in the knowledge base or the product folder"]
    if not any(mine in _squeeze(t) for t in texts):
        return [f"{where}: quote not found word for word in {ref}: {text!r}" + ("" if texts else " (the file is not text and the knowledge base has no _text copy of it)")]
    return []

def _source_one(where: str, item: dict, studied: set, heard: dict, ev) -> list[str]:
    """A card or a copy line: its rank, its quotes, and that the rank is backed by the kind of quote it names."""
    rank, quotes, out = item.get("source_rank"), item.get("source_quote"), []
    if rank == "reference":
        out.append(f"{where}: source_rank: reference (the team's Chinese, translations, earlier drafts) is reference only and never the source of a line or card; "
                   "rewrite it from the brand's own material (a ref quote) or from a winning leader's line (a leader quote)")
    elif rank not in SOURCE_RANKS:
        out.append(f"{where}: lacks its source rank ({', '.join(SOURCE_RANKS)})" if rank is None else f"{where}: source rank {rank!r} is not one of {', '.join(SOURCE_RANKS)}")
    if not isinstance(quotes, list) or not quotes:
        return out + [f"{where}: lacks its source_quote (the source's own words, copied exactly, with the file or listing they come from)"]
    for q in quotes:
        out += _quote_problems(where, q, studied, heard, ev)
    refs = any(isinstance(q, dict) and _text(q.get("ref")) for q in quotes)
    leaders = any(isinstance(q, dict) and _text(q.get("leader")) for q in quotes)
    if rank == "brand" and not refs:
        out.append(f"{where}: source_rank: brand needs at least one ref quote (the brand's own words in the file they are in)")
    if rank == "competitor" and not leaders:
        out.append(f"{where}: source_rank: competitor needs at least one leader quote (the winning leader's own words)")
    return out

def _source_problems(a: dict, ev) -> list[str]:
    """Issue 22: every card and every copy line, on main images and detail screens alike, carries its source's own words and rank. Refuses missing or
    unfound evidence; never a word of our own line (issue 18). Without `ev` the cited files are not opened, so only shape and leader quotes are checked."""
    studied, heard, out = _studied(a), _heard(a), []
    for c in a.get("cards", []):
        out += _source_one(f"card {c.get('id')}", c, studied, heard, ev)
    for part in _copy_parts(a):
        for ln in part.get("copy", []):
            if _reserved(part, ln): continue
            out += _source_one(f"{part.get('id')} line {ln.get('id', '?')}", ln, studied, heard, ev)
    return out

# ---- the five main images as one set (issue 21) ------------------------------------------------------------------------------------------------

def _own_names(a: dict) -> list[str]:
    """The brand, product and ingredient names the advice file sets aside (`build.own_names`), whitespace removed, lower case, longest first."""
    names = (a.get("build") or {}).get("own_names")
    return sorted({_squeeze(n).lower() for n in names if _text(n)} if isinstance(names, list) else (), key=len, reverse=True)

def _own_name_problems(a: dict, sheet: dict) -> list[str]:
    """Each own name must be the product's own (found in the fact sheet's product or in a settled fact, whitespace and case aside) and hold no digit, so a
    number or a line of ours cannot be set aside by listing it. No `own_names` sets nothing aside: the repeat rule then errs towards refusing."""
    names = (a.get("build") or {}).get("own_names")
    if names is None:
        return []
    if not isinstance(names, list):
        return ["build own_names: must be a list of strings (the brand, the product name and the ingredient name)"]
    known = _squeeze(" ".join([str(sheet.get("product") or "")] + [str(f.get("text") or "") for f in sheet.get("facts", []) if f.get("status") == "settled"])).lower()
    out = []
    for n in names:
        if not _text(n): out.append(f"build own_names: {n!r} is not a name")
        elif _has_digit(n): out.append(f"build own_names: {n!r} holds a digit, so it is not a name; a number cannot be set aside")
        elif _squeeze(n).lower() not in known: out.append(f"build own_names: {n!r} is not in the fact sheet's product or in a settled fact")
    return out

def _forms(text, names=()) -> list[str]:
    """A line as the segments it is compared in: whitespace removed, lower case, punctuation a break, and each own name a break too (set aside, so the
    text on its two sides never joins into one run)."""
    s = _squeeze(text).lower()
    for n in names:
        s = s.replace(n, "|")
    return [x for x in re.split(r"[\W_]+", s) if x]

def _longest_shared(a: list[str], b: list[str]) -> str:
    best = ""
    for x, y in itertools.product(a, b):
        m = difflib.SequenceMatcher(None, x, y, autojunk=False).find_longest_match(0, len(x), 0, len(y))
        if m.size > len(best):
            best = x[m.a:m.a + m.size]
    return best

def _sentences(ln: dict) -> dict:
    """The source sentences a line quotes (long enough to be a sentence), each as the compared form (`_squeeze`) -> the words as quoted."""
    return {_squeeze(q["text"]): q["text"] for q in ln.get("source_quote") or [] if isinstance(q, dict) and len(_squeeze(q.get("text"))) >= MIN_QUOTE_CHARS}

def _repeat_problems(a: dict) -> list[str]:
    """Issue 21: every pair of main-image lines, on one image or on two, is compared; a shared run of RUN_CHARS characters is a repeat. Detail screens are not.
    Two layouts of one image (issue 30) each carry their own fitted lines, so lines of different layouts of one image are not compared with each other: only
    one of them is drawn."""
    names = _own_names(a)
    lines = [(m.get("id"), ln, _forms(ln.get("text"), names)) for m in a.get("main_images", []) for ln in m.get("copy", []) if not _reserved(m, ln)]
    out = []
    for (pa, la, fa), (pb, lb, fb) in itertools.combinations(lines, 2):
        if pa == pb and la.get("layout") != lb.get("layout"):
            continue
        who = f"{pa} line {la.get('id', '?')} and {pb} line {lb.get('id', '?')}"
        run = _longest_shared(fa, fb)
        if len(run) >= RUN_CHARS:
            out.append(f"{who} repeat {run}; a line goes on the one image whose job it is")
        if la.get("proves") == lb.get("id") or lb.get("proves") == la.get("id"):        # a headline and the line that proves it may quote one sentence
            continue
        same = _sentences(la).keys() & _sentences(lb).keys()
        out += [f"{who} quote the same source sentence ({_sentences(la)[s]}); say it on one image, and let the other line name it in `proves` only when it proves it" for s in sorted(same)]
    return out

def _picked(part: dict, picks):
    """The layout of a position the plan carries: its only layout, else the one the owner picked (`picks`: position id -> layout id); None when none is picked."""
    layouts = [l for l in part.get("layouts") or [] if isinstance(l, dict)]
    if len(layouts) == 1:
        return layouts[0]
    return next((l for l in layouts if l.get("id") == (picks or {}).get(part.get("id"))), None)

# Issue 33: what a plan line and a plan slot carry. Everything else on a line (what it says, what it sells, what the buyer gets, the leader's words it was measured
# against, the review, the notes, the sources) stays in the advice file: it is a note about the line, never words for the image. An allow-list, so a field added
# later stays out of the plan by default. A line: its words, the key phrase set off in them, and what places it (layout, slot), traces it (card) and sorts it (kind, tier).
# A slot: where it sits and how much it holds (box, budget, reserved) and which leader slot it takes.
PLAN_LINE_FIELDS = ("id", "text", "highlight", "card", "kind", "tier", "layout", "slot")
PLAN_SLOT_FIELDS = ("id", "role", "box", "budget", "reserved", "takes")

def _plan_line(ln: dict) -> dict:
    return {k: ln[k] for k in PLAN_LINE_FIELDS if k in ln}

def _plan_layout(lay: dict) -> dict:
    return {**lay, "slots": [{k: x[k] for k in PLAN_SLOT_FIELDS if k in x} if isinstance(x, dict) else x for x in lay.get("slots") or []]}

def build_plan(advice: dict, sheet: dict, picks=None) -> dict:
    """The page plan this advice file becomes (what `plan` writes): items carry the cards their copy cites, the cards used on the page become
    claims, and each card's placement becomes the selling-point map stage 6 reads. Issue 30: an item carries only its picked layout and the lines that fill it
    (`picks` maps a position with more than one layout to the owner's pick); without a pick the lines of every layout are kept, which is how the check reads it.
    Issue 33: each line and slot is narrowed to PLAN_LINE_FIELDS and PLAN_SLOT_FIELDS, so no note about a line reaches the design step."""
    build = advice.get("build") or {}
    def item(part, extra):
        pick = _picked(part, picks)
        lines = [ln for ln in part.get("copy", []) if pick is None or ln.get("layout") == pick.get("id")]
        cited = list(dict.fromkeys(ln["card"] for ln in lines if ln.get("card")))
        return {"id": part.get("id"), "question": part.get("doubt", ""), "card_ids": cited, "copy": [_plan_line(ln) for ln in lines],
                **({"layout": _plan_layout(pick)} if pick else {}), **extra}
    mains = [item(p, {k: p.get(k) for k in ("role", "click_reason", "brief", "pack_angle", "varies", "scene", "comparison", "checks", "directions", "leaders") if k in p})
             for p in advice.get("main_images", [])]
    details = [item(p, {k: p[k] for k in ("mark", "module", "goal", "headline", "body_points", "picture", "assets", "design_note", "leaders") if k in p})
               for p in advice.get("detail_screens", [])]
    cited = {cid for it in mains + details for cid in it["card_ids"]}
    used = [c for c in advice.get("cards", []) if c.get("id") in cited or c.get("headline")]
    plan = {"main_size": build.get("main_size"), "style_lock": build.get("style_lock", {}), "main_images": mains, "detail_screens": details,
            "claims": [{"id": c["id"], "text": c.get("point", ""), "grade": c.get("grade"), "fact_ids": c.get("fact_ids", []),
                        "benefit_id": c.get("benefit_id"), "headline": bool(c.get("headline"))} for c in used],
            "selling_point_map": {c["id"]: c["placement"] for c in used if c.get("placement") not in (None, UNPLACED)}}
    if build.get("angle_note"): plan["angle_note"] = build["angle_note"]
    return plan

# ---- the head-to-head comparison and the evidence behind every statement about a competitor (issue 17) ---------------------------------------------

def load_evidence(note_text: str, catalog_text: str, folder=None) -> dict:
    """What an evidence pointer is checked against: the listings the pattern note has (its `## Listing <item id>` headings), and every file the
    knowledge-base catalog lists (`id | category | product | type | date | status | path | summary | other copies`), by its id and by its file
    name, each mapped to its path. `titles` maps the same keys, and the path itself, to the file's readable title (the catalog's "what it is" column, its runs
    of spaces set as " | ") for the files that have one (issue 36). `folder` is where capture files may also be found."""
    paths, titles = {}, {}
    for line in catalog_text.splitlines():
        f = [x.strip() for x in line.split(" | ")]
        if len(f) >= 7 and f[0]:
            paths[f[0]] = f[6]
            paths.setdefault(re.split(r"[\\/]", f[6])[-1], f[6])
            title = re.sub(r"\s{2,}", " | ", f[7]) if len(f) > 7 else ""
            for key in (f[0], f[6], re.split(r"[\\/]", f[6])[-1]) if title else ():
                titles.setdefault(key, title)
    return {"listings": set(re.findall(r"(?m)^## Listing (\S+)[ \t]*$", note_text)), "paths": paths, "titles": titles, "folder": Path(folder) if folder else None}

def find_brand_dir(folder, settings=None):
    """The brand's folder in the knowledge base: TMALL_BRAND_DIR when set, else the profile folder that Easel's profile setting maps for the
    brand named by the product folder (outputs/<Brand>/天猫商品内容/<product>), one level up. None when neither names one."""
    if os.environ.get(BRAND_DIR_SETTING):
        return Path(os.environ[BRAND_DIR_SETTING])
    brand = Path(folder).resolve().parent.parent.name
    root = str(private_work.project_root())
    if root not in sys.path:
        sys.path.insert(0, root)
    try:
        from easel import persona
        mapped = persona.external_profile_dirs(settings)
    except (ImportError, OSError):
        return None
    return next((profile.parent for name, profile in mapped.items() if name.lower() == brand.lower()), None)

def _brands(a: dict) -> list[str]:
    return [l["brand"] for l in (a.get("comparison") or {}).get("listings", []) if isinstance(l, dict) and _text(l.get("brand"))]

def _ref_found(ref: str, ev: dict) -> bool:
    if ref in ev["paths"]:
        return True
    plain = not (Path(ref).is_absolute() or ".." in Path(ref).parts)
    return bool(plain and ev["folder"] and (ev["folder"] / ref).is_file())

def _pointer_problems(where: str, pointers, ev) -> list[str]:
    """Every pointer has its brand, item id and reference; with `ev`, the item is a listing in the pattern note and the reference is in the
    catalog or is a capture file that exists."""
    if not isinstance(pointers, list) or not pointers:
        return [f"{where}: carries no evidence pointer"]
    out = []
    for p in pointers:
        if not (isinstance(p, dict) and all(_text(p.get(k)) for k in EVIDENCE_FIELDS)):
            out.append(f"{where}: an evidence pointer lacks its brand, item id or reference"); continue
        if ev is None:
            continue
        if p["item_id"] not in ev["listings"]:
            out.append(f"{where}: evidence names item {p['item_id']}, which is not a listing in the pattern note")
        if not _ref_found(p["ref"], ev):
            out.append(f"{where}: evidence {p['ref']} is not in the knowledge-base catalog and is not a capture file that exists")
    return out

def _claim_problems(where: str, claim, pointers, studied: int) -> list[str]:
    """A claim that counts listings ("7 of 9") lists every listing it counts, and says how many the comparison studies."""
    if claim is None:
        return []
    n, of = (claim.get("n"), claim.get("of")) if isinstance(claim, dict) else (None, None)
    if not (isinstance(n, int) and isinstance(of, int)):
        return [f"{where}: its claim count needs whole numbers n and of"]
    listed = {p.get("item_id") for p in pointers if isinstance(p, dict)} if isinstance(pointers, list) else set()
    return ([f"{where}: claims {n} of {of} but its evidence lists {len(listed)} listings"] if len(listed) != n else []) \
        + ([f"{where}: claims {n} of {of} but the comparison studies {studied} listings"] if of != studied else [])

# ---- a count written in a text agrees with the entry's own record (issue 35) ----------------------------------------------------------------------

_CN = "一二两三四五六七八九"
NUM = rf"(?:\d+|十[{_CN}]?|[{_CN}]十[{_CN}]?|[{_CN}零〇])"
ENGLISH = {w: n for n, w in enumerate(("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"), 1)}
GAP_CHARS = r"[^，。；,.;（(）)\d]{0,6}?"             # a few words between "九款" and what the leaders do ("九款领先者没有一款放")
ZERO = r"(?:没有一款|一款(?:都|也)没有)"
MEASURE = r"(?:勺|克|g\b|mg|ml|kg|毫|升|片|粒|袋|次|天|日|周|月|年|%)"      # "1/2勺" is a fraction of a spoon, not one of two listings
# The forms of a written count of studied listings: the ratio, "M 款里有 N 款", and the zero forms; `n` is the count (a zero form has none) and `of` the denominator.
# A bare tally with no denominator ("3 家放证书") is a partial tally inside a claim and is not a form.
WRITTEN_COUNTS = tuple(re.compile(p, re.I) for p in (
    rf"(?<![\d.\-/])(?P<n>{NUM})\s*[／/]\s*(?P<of>{NUM})(?![\d.\-/]|\s*{MEASURE})",
    rf"(?<![\d.])(?P<n>{NUM})\s*(?:out\s+of|of)\s*(?P<of>{NUM})(?![\d.])",
    rf"(?<!\d)(?P<of>{NUM})\s*款{GAP_CHARS}(?:里面|里|中)\s*有\s*(?P<n>{NUM})\s*款",
    rf"(?<!\d)(?P<of>{NUM})\s*款{GAP_CHARS}(?:(?:里面|里|中)\s*)?(?:{ZERO}|都没有)",
    rf"\bnone of the(?:\s+(?P<of>\d+|{'|'.join(ENGLISH)})\b)?",
    r"\bno leaders?\b",
    ZERO,
))

def _number(word: str) -> int:
    """A written number: digits, an English word from one to ten, or a Chinese numeral from one to ninety-nine (零 is 0)."""
    word = word.lower()
    if word.isdigit():
        return int(word)
    if word in ENGLISH:
        return ENGLISH[word]
    if word in "零〇":
        return 0
    small = {c: n for n, c in enumerate("一二三四五六七八九", 1)} | {"两": 2}
    tens, _, ones = word.partition("十")
    if "十" not in word:
        return small[word]
    return (small[tens] if tens else 1) * 10 + (small[ones] if ones else 0)

def written_counts(text: str) -> list[dict]:
    """Every count of studied listings a text states: `{n, of, span}`, `of` None when the text gives no denominator. A match inside a longer one ("没有一款" inside
    "九款里没有一款") belongs to the longer one."""
    found = [m for pattern in WRITTEN_COUNTS for m in pattern.finditer(text or "")]
    group = lambda m, name: m.group(name) if name in m.re.groupindex else None
    return [{"n": _number(group(m, "n")) if group(m, "n") else 0, "of": _number(group(m, "of")) if group(m, "of") else None, "span": m.group(0)}
            for m in sorted(found, key=lambda m: m.start())
            if not any(o is not m and o.start() <= m.start() and m.end() <= o.end() and (o.start(), o.end()) != (m.start(), m.end()) for o in found)]

def _count_problems(where: str, text: str, item: dict, studied: int) -> list[str]:
    """Each count written in `text` equals the entry's record: its `claim_count` when it has one, else the distinct listings in its evidence and the studied listings."""
    claim, pointers = item.get("claim_count"), item.get("evidence")
    if claim is not None:
        if not (isinstance(claim, dict) and isinstance(claim.get("n"), int) and isinstance(claim.get("of"), int)):
            return []                                                   # `_claim_problems` names a claim count of the wrong shape
        n, of, basis = claim["n"], claim["of"], "its claim count"
    else:
        listed = {p.get("item_id") for p in pointers if isinstance(p, dict)} if isinstance(pointers, list) else set()
        n, of, basis = len(listed), studied, "its evidence and the listings studied"
    out = []
    for w in written_counts(text):
        off = [f"it writes {w['n']}" if w["n"] != n else None, f"a total of {w['of']}" if w["of"] not in (None, of) else None]
        if any(off):
            out.append(f"{where}: writes {w['span']!r}, but {basis} records {n} of {of}; {' and '.join(x for x in off if x)} disagrees with it (issue 35)")
    return out

def _written_count_problems(a: dict) -> list[str]:
    studied, out = len((a.get("comparison") or {}).get("listings") or []), []
    for n, c in enumerate(a.get("calls", []), 1):
        out += _count_problems(f"call {n}", str(c.get("text") or ""), c, studied)
    for g in a.get("gaps", []):
        out += _count_problems(f"gap ({g.get('kind')}) {g.get('text')!r}", " ".join(str(g.get(k) or "") for k in ("text", "left_out_because")), g, studied)
    for f in a.get("fixes", []):
        out += _count_problems(f"fix {f.get('id')}", " ".join(str(f.get(k) or "") for k in FIX_FIELDS), f, studied)
    for x in a.get("deleted_screens", []):
        out += _count_problems(f"deleted screen {x.get('from_screen')}", str(x.get("reason") or ""), x, studied)
    return out

# ---- a screen the leaders use is not deleted over a worry (issue 35) --------------------------------------------------------------------------

BECAUSE_KINDS = ("fact", "ruling", "rule")
RULING_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
USED_BY = 2                                    # a screen two or more studied leaders do is not deleted without a confirmed reason

def _doing_job(a: dict, job: str, deletion: dict) -> set:
    """The studied listings that do `job`: every listing with a recorded leader entry doing it, in any main image or detail screen, and every listing the deletion's own evidence names."""
    ids = {e.get("item_id") for p in _copy_parts(a) for e in p.get("leaders") or [] if isinstance(e, dict) and _leader_slots(e) and e.get("job") == job}
    pointers = deletion.get("evidence")
    return {i for i in ids | ({p.get("item_id") for p in pointers if isinstance(p, dict)} if isinstance(pointers, list) else set()) if _text(i)}

def _because_problems(where: str, because, status: dict) -> list[str]:
    """The confirmed reason a used screen is deleted for: a settled fact (a fact-sheet id), an owner ruling (his words and the date) or a rule this skill states (where it is written)."""
    if not isinstance(because, dict):
        return [f"{where}: because is {{kind, ref}}: a settled fact, an owner ruling with his words and the date, or a rule this skill states"]
    if because.get("kind") not in BECAUSE_KINDS:
        return [f"{where}: because kind {because.get('kind')!r} is not one of {', '.join(BECAUSE_KINDS)}"]
    kind, ref = because["kind"], because.get("ref")
    if not _text(ref):
        return [f"{where}: because names no {kind} (a settled fact id, an owner ruling with his words and the date, or the place a rule of this skill is written)"]
    if kind == "fact" and status.get(ref) != "settled":
        return [f"{where}: because names {ref}, which is {status.get(ref) or 'not in the fact sheet'}: that is an open question, not a confirmed reason. Put it on the list of things to get "
                "from the brand and keep the screen (verdict redo or keep, with its layout) (issue 35)"]
    if kind == "ruling" and not RULING_DATE.search(ref):
        return [f"{where}: because records the owner's ruling without its date (his words, then the date as YYYY-MM-DD)"]
    return []

def _deleted_problems(a: dict, sheet: dict, ev) -> list[str]:
    """Each deleted screen records its job (one of ROLES); when USED_BY or more studied listings do that job it also records a confirmed `because`."""
    status, studied, out = {f["id"]: f["status"] for f in sheet["facts"]}, len((a.get("comparison") or {}).get("listings") or []), []
    for x in a.get("deleted_screens", []):
        where = f"deleted screen {x.get('from_screen')}"
        if x.get("evidence"):
            out += _pointer_problems(where, x["evidence"], ev) + _claim_problems(where, x.get("claim_count"), x["evidence"], studied)
        if x.get("job") not in ROLES:
            out.append(f"{where}: lacks its job, or its job {x.get('job')!r} is not one of {', '.join(ROLES)}; it is what the screen does for the buyer, and decides whether the leaders use it")
            continue
        users = sorted(_doing_job(a, x["job"], x))
        if len(users) < USED_BY:
            continue
        if "because" not in x:
            out.append(f"{where}: {len(users)} studied listings ({', '.join(users)}) do its job {x['job']}, so deleting it needs `because`: a settled fact, an owner ruling with his "
                       "words and the date, or a rule this skill states. A worry (rights, permissions, missing originals) is an open question: put it on the list of things to get from "
                       "the brand and keep the screen (verdict redo or keep, with its layout) (issue 35)")
        else:
            out += _because_problems(where, x["because"], status)
    return out

def _says_what_leaders_do(text: str, brands: list[str]) -> bool:
    low = text.lower()
    return any(w in low for w in LEADER_WORDS) or any(b.lower() in low for b in brands)

def _statement_problems(where: str, text: str, item: dict, brands: list[str], ev, studied: int) -> list[str]:
    """A fix or call must carry evidence when it names a studied competitor or says what the leaders do; evidence it carries is checked either way."""
    pointers = item.get("evidence")
    if not pointers:
        return [f"{where}: names a studied competitor or says what the leaders do, but carries no evidence pointer"] if _says_what_leaders_do(text, brands) else []
    return _pointer_problems(where, pointers, ev) + _claim_problems(where, item.get("claim_count"), pointers, studied)

def _our_cell_problems(where: str, ours: dict, settled: set) -> list[str]:
    """Our cell rests on settled facts (an evidence pointer); a price in it that is not a settled or worked-out price is a note, never here."""
    ids = ours.get("fact_ids") or []
    out = [f"{where}: rests on {f}, which is not a settled fact" for f in ids if f not in settled] if any(f in settled for f in ids) \
        else [f"{where}: names no settled fact id"]
    if not _text(ours.get("text")):
        out.append(f"{where}: lacks its text")
    return out

def _recorded(entries) -> list[dict]:
    """The leader entries that hold the leader's own words (not `not_recorded`) with a kind the strength order knows."""
    return [e for e in entries or [] if isinstance(e, dict) and _text(e.get("text")) and e["text"] != NOT_RECORDED and e.get("kind") in STRENGTH]

def _whole(n) -> bool:
    """A whole number of at least one (a screen number, a count of content screens)."""
    return isinstance(n, int) and not isinstance(n, bool) and n >= 1

def _has_digit(text) -> bool:
    return isinstance(text, str) and any(ch.isdigit() for ch in text)

def _chars(text) -> int:
    """Characters counted the same way on both sides: every character except whitespace."""
    return len(re.sub(r"\s", "", text or ""))

def _leader_slots(entry) -> list[dict]:
    """The usable slots of a leader entry that records words: a role the check knows and some text. Empty for an entry that records none (it does not count)."""
    if not (isinstance(entry, dict) and _text(entry.get("text")) and entry["text"] != NOT_RECORDED and isinstance(entry.get("slots"), list)):
        return []
    return [x for x in entry["slots"] if isinstance(x, dict) and x.get("role") in SLOT_ROLES and _text(x.get("text"))]

def _slot_count(slots) -> int:
    """How many slots a layout or a leader image carries: a price strip split into several promo pieces is one slot (issue 30), or a strip of seven pieces
    would lift the cap."""
    roles = [x.get("role") for x in slots]
    return sum(1 for r in roles if r != "promo") + (1 if "promo" in roles else 0)

def _box_ok(box) -> bool:
    """A slot's box: [x, y, width, height] as fractions of the image's width and height, inside the image."""
    ok = isinstance(box, (list, tuple)) and len(box) == 4 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in box)
    return ok and box[0] >= 0 and box[1] >= 0 and box[2] > 0 and box[3] > 0 and box[0] + box[2] <= 1.0001 and box[1] + box[3] <= 1.0001

def _point_problem(point) -> str | None:
    """Issue 31: why a point is not one of the fixed list (None when it is): `<point>`, or `result:<area>` for a result, which names its area or outcome."""
    if not _text(point):
        return f"lacks its point (the kind of thing it says: one of {', '.join(POINTS)}; a result is result:<area>)"
    base, _, area = point.partition(":")
    if base not in POINTS:
        return f"point {point!r} is not one of the fixed points ({', '.join(POINTS)})"
    if base == RESULT_POINT and not _text(area):
        return "a result point names its area or outcome (result:<area>)"
    if base != RESULT_POINT and area:
        return f"point {point!r}: only a result point names an area"
    return None

def point_name(point) -> str:
    """A point in Chinese, for the page and the messages; a result carries its area after the name."""
    base, _, area = str(point or "").partition(":")
    return POINTS.get(base, str(point)) + (f"：{area}" if area else "")

def _named(pid: str, text) -> bool:
    return bool(re.search(rf"(?<![A-Za-z0-9]){re.escape(str(pid))}(?!\d)", str(text or "")))

def _slot_entry_problems(where: str, e: dict) -> list[str]:
    """A leader image whose words are recorded is recorded as an analysis (issue 30): the job it does for the buyer, its slots in order (id, role, box, words)
    and what works and what does not, each with its reason. Read from the captured image, so no leader passes on a record that was never analysed."""
    out = []
    if e.get("job") not in ROLES:
        out.append(f"{where}: lacks its job (what the image does for the buyer): one of {', '.join(ROLES)}")
    slots = e.get("slots")
    if not isinstance(slots, list) or not slots:
        return out + [f"{where}: records words but no slots (each slot is {{id, role, box, text}}, role one of {'/'.join(SLOT_ROLES)}, read from the captured image)"]
    seen = set()
    for n, x in enumerate(slots, 1):
        if not (isinstance(x, dict) and _text(x.get("id")) and x.get("role") in SLOT_ROLES and _box_ok(x.get("box")) and _text(x.get("text"))):
            out.append(f"{where}: slot {n} needs an id, a role ({'/'.join(SLOT_ROLES)}), a box ([x, y, w, h] as fractions of the image) and its text")
        elif x["id"] in seen:
            out.append(f"{where}: slot id {x['id']} is used twice")
        else:
            seen.add(x["id"])
            if (why := _point_problem(x.get("point"))): out.append(f"{where}: slot {x['id']} {why}")
            if not _text(x.get("sells")): out.append(f"{where}: slot {x['id']} lacks its sells (what that slot sells the buyer, in a few words)")
    judged = [j for k in ("goods", "bads") for j in (e.get(k) if isinstance(e.get(k), list) else [])]
    if not judged:
        out.append(f"{where}: records neither what works nor what does not (goods and bads: each a line with its reason)")
    out += [f"{where}: a good or a bad needs its text and its reason" for j in judged if not (isinstance(j, dict) and _text(j.get("text")) and _text(j.get("reason")))]
    return out

def _no_leader_problems(pid: str, entries: list) -> list[str]:
    """Issue 28: a detail screen that no leader has says so in one entry, `{no_leader: true, reason}`, standing alone."""
    said = [e for e in entries if isinstance(e, dict) and e.get("no_leader")]
    if not said:
        return []
    return ([f"{pid}: a no_leader entry stands alone (drop it, or drop the leader screens beside it)"] if len(entries) > 1 else []) \
        + [f"{pid}: its no_leader entry lacks the reason no leader has this step" for e in said if not _text(e.get("reason"))]

def _leaders_problems(a: dict, ev) -> list[str]:
    """Issue 30, issue 25 and issue 26: every main image and every detail screen carries the analysis of its position in `leaders`, one entry per studied
    listing: the leader's image there (an evidence pointer, its words and kind, its job, its slots, what works and what does not), or the marker that its words were
    not recorded, or the marker that the listing has no such image (`none_here` with the reason). A detail screen that no leader has says so in one `no_leader` entry
    with the reason, standing alone. Structure only: the strength rules are `_strength_problems`."""
    studied = [l["item_id"] for l in (a.get("comparison") or {}).get("listings", []) if isinstance(l, dict) and _text(l.get("item_id"))]
    out = []
    for part in _copy_parts(a):
        pid, entries = part.get("id"), part.get("leaders")
        if not isinstance(entries, list) or not entries:
            out.append(f"{pid}: lacks leaders (the analysis: one entry per studied listing, what that listing's image at this position does)"); continue
        out += _no_leader_problems(pid, entries)
        alone = any(isinstance(e, dict) and e.get("no_leader") for e in entries)
        entries = [e for e in entries if not (isinstance(e, dict) and e.get("no_leader"))]
        for e in entries:
            item = e.get("item_id", "?") if isinstance(e, dict) else "?"
            where = f"{pid} leader for listing {item}"
            if not isinstance(e, dict):
                out.append(f"{where}: an analysis entry is an object"); continue
            if "none_here" in e:                                  # the listing has no image or screen at this position: the marker with its reason
                out += [f"{where}: says the listing has no such image but gives no reason"] if not _text(e["none_here"]) else []
                out += [f"{where}: lacks its item id"] if not _text(e.get("item_id")) else []
                continue
            out += _pointer_problems(where, [e], ev)
            if not _whole(e.get("screen")): out.append(f"{where}: lacks its screen (this image's number in the leader's own sequence, shop banners and promotions not counted)")
            if not _text(e.get("text")): out.append(f"{where}: lacks its text (the leader's own words, or {NOT_RECORDED})")
            if e.get("kind") not in LEADER_KINDS: out.append(f"{where}: kind {e.get('kind')!r} is not one of {', '.join(LEADER_KINDS)}")
            elif e["kind"] in ("fact", "none") and _has_digit(e.get("text")): out.append(f"{where}: its text has a digit, so its kind cannot be fact or none")
            if _text(e.get("text")) and e["text"] != NOT_RECORDED:
                out += _slot_entry_problems(where, e)
        have = {e.get("item_id") for e in entries if isinstance(e, dict)}
        out += [] if alone else [f"{pid}: analysis lacks a studied listing ({s})" for s in studied if s not in have]
    return out

def _role_problems(a: dict) -> list[str]:
    """Issue 25: each main image's role is the job most analysed leaders' images do at its position, from the one fixed list (`close` is not on it). A role
    that differs needs a line in 我们的取舍 (`calls`) naming the image; a position with no recorded leader image is a question for the owner, never a default.
    Issue 26: a detail screen no leader has keeps its place only with such a line, and every job an entry names is on the fixed list."""
    out, calls, asks = [], [c.get("text") for c in a.get("calls", []) if isinstance(c, dict)], [" ".join(str(q.get(k) or "") for k in ("text", "full_text")) for q in a.get("questions", [])]
    for part in _copy_parts(a):
        pid, mains = part.get("id"), part in a.get("main_images", [])
        jobs: dict = {}
        for e in part.get("leaders") or []:
            if _leader_slots(e) and e.get("job") in ROLES:
                jobs[e["job"]] = jobs.get(e["job"], 0) + 1
        if mains and part.get("role") not in ROLES:
            out.append(f"{pid}: role {part.get('role')!r} is not one of the fixed roles ({', '.join(ROLES)}); a main image has no close role")
        if not jobs:
            if mains and not any(_named(pid, t) for t in asks):
                out.append(f"{pid}: no leader image is recorded at this position, so there is no job to take; put a question to the owner that names {pid}, never a default role")
            elif not mains and not any(_named(pid, t) for t in calls):
                out.append(f"{pid}: no leader does this screen; it keeps its place only with a line in 我们的取舍 (a call) naming {pid} and saying why")
        elif mains and part.get("role") in ROLES:
            top = [r for r, n in jobs.items() if n == max(jobs.values())]
            if part["role"] not in top and not any(_named(pid, t) for t in calls):
                out.append(f"{pid}: role {part['role']} differs from the job most analysed leaders' images do here ({', '.join(top)}); take that role, or give a line "
                           f"in 我们的取舍 (a call) naming {pid} and why")
    return out

def _strongest(part: dict) -> str:
    """The line kind of the part's own lines with the highest strength; `none` for a part with no line."""
    kinds = [ln.get("kind") for ln in part.get("copy", []) if ln.get("kind") in STRENGTH]
    return max(kinds, key=STRENGTH.get) if kinds else "none"

def _strength_problems(a: dict) -> list[str]:
    """A main image whose own lines have no number or effect line is refused when more than half of its recorded leaders have one: the issue's
    "at least as strong a reason to click as theirs", in the strength order number or effect over scene or emotion over fact or price."""
    out = []
    for m in a.get("main_images", []):
        seen = _recorded(m.get("leaders"))
        led = sum(1 for e in seen if e["kind"] in NUMBER_OR_EFFECT)
        if seen and led * 2 > len(seen) and not any(ln.get("kind") in NUMBER_OR_EFFECT for ln in m.get("copy", [])):
            out.append(f"{m.get('id')}: no number or effect line, but {led} of {len(seen)} recorded leaders have one")
    return out

def _wording_row_problems(where: str, row: dict, mains: dict) -> list[str]:
    """A comparison row with `wording: true` is graded from the leaders' lines on the main image that answers it, not by the writer: if our strongest
    kind ranks below what most leaders carry, only `lose` passes; if it ranks equal, `level` or `lose` passes."""
    m = mains.get(row.get("answered_by"))
    if row.get("wording") is not True or m is None or row.get("verdict") not in COMPARE_VERDICTS:
        return []
    seen = sorted(_recorded(m.get("leaders")), key=lambda e: STRENGTH[e["kind"]], reverse=True)
    if not seen:
        return []
    theirs, ours = seen[len(seen) // 2]["kind"], _strongest(m)
    if STRENGTH[ours] < STRENGTH[theirs]: allowed = ("lose",)
    elif STRENGTH[ours] == STRENGTH[theirs]: allowed = ("level", "lose")
    else: return []
    if row["verdict"] in allowed:
        return []
    return [f"{where}: wording verdict {row['verdict']!r} is stronger than the leaders' lines allow; our strongest line is {ours} and most leaders have {theirs} "
            f"(only {' or '.join(allowed)} passes)"]

def _quantity(text) -> dict:
    """The largest mass (in mg) and volume (in ml) a line states, whatever unit it writes them in (10 g is 10000 mg). Only the units in MASS_MG and VOLUME_ML
    are read: a number of more of a dose is a stronger reason to click, so these are the ones a smaller figure loses on (a price or a day count is not)."""
    out = {}
    for num, unit in QUANTITY.findall(str(text or "")):
        for dim, table in (("mass", MASS_MG), ("volume", VOLUME_ML)):
            if unit.lower() in table:
                out[dim] = max(out.get(dim, 0), float(num.replace(",", "")) * table[unit.lower()])
    return out

def _num(v: float) -> str:
    return str(int(v)) if v == int(v) else str(v)

def _review_problems(where: str, review) -> list[str]:
    """Issue 29 addendum: the looked review on a main-image line, recorded on the line: whether ours gives at least as much reason to click as the leader line
    it follows, and why. A "no" fails the advice check, so the text is not put to the owner. Issue 31: the review also lists, in `theirs_has` (always present, empty when
    nothing), what the leader line gives the buyer that ours does not; a "yes" with anything listed, or with a conceding phrase in its reason, is refused, so the line
    is rewritten (or its slot changed) until it does not lose."""
    if review is None:
        return [f"{where}: lacks its review (whether ours gives at least as much reason to click as the leader line, with the reason)"]
    if not (isinstance(review, dict) and isinstance(review.get("at_least_as_strong"), bool) and _text(review.get("reason"))):
        return [f"{where}: its review needs at_least_as_strong (true or false) and the reason"]
    theirs = review.get("theirs_has")
    listed = [t for t in theirs if _text(t)] if isinstance(theirs, list) else []
    out = [] if isinstance(theirs, list) and len(listed) == len(theirs) else [
        f"{where}: its review lacks `theirs_has` (a list, empty when the leader line gives the buyer nothing ours lacks)"]
    if not review["at_least_as_strong"]:
        return out + [f"{where}: the review says ours does not give as much reason to click as the leader line: {review['reason']}"]
    if listed:
        out.append(f"{where}: its review says ours is at least as strong but `theirs_has` lists what the leader line gives that ours does not: {'；'.join(listed)}; "
                   "rewrite the line until the list is empty, or change the slot")
    conceded = next((c for c in CONCEDING if c in review["reason"].lower()), None)
    if conceded:
        out.append(f"{where}: its review says ours is at least as strong but its reason concedes the leader line ({conceded!r}); rewrite the line or change the slot until it does not lose")
    return out

def _against_problems(where: str, ln: dict, ag, studied: set, heard: dict, sheet: dict) -> list[str]:
    """Issue 29 addendum: the leader line a main-image line is measured against must be words recorded for a studied listing. Against those words, a smaller
    number in the same unit is refused unless the line records why the comparison still favours us (`why_still_favours`), and a fact the leader line carries
    that an approved (settled) fact also supports is refused when the line drops it, naming the fact."""
    if not (isinstance(ag, dict) and _text(ag.get("item_id")) and _text(ag.get("text"))):
        return [f"{where}: `against` needs the listing and the leader line's words"]
    if ag["item_id"] not in studied:
        return [f"{where}: measured against listing {ag['item_id']}, which is not a studied listing"]
    if not any(_squeeze(ag["text"]) in _squeeze(t) for t in heard.get(ag["item_id"], [])):
        return [f"{where}: the leader line it is measured against is not in the recorded words of listing {ag['item_id']}: {ag['text']!r}"]
    out, mine, theirs = [], _quantity(ln.get("text")), _quantity(ag["text"])
    for dim, unit in (("mass", "mg"), ("volume", "ml")):
        if dim in mine and dim in theirs and mine[dim] < theirs[dim] and not _text(ln.get("why_still_favours")):
            out.append(f"{where}: states {_num(mine[dim])} {unit}, the leader line it follows states {_num(theirs[dim])} {unit}; a smaller number loses the comparison, "
                       "so record why it still favours us in `why_still_favours`")
    ours = _squeeze(ln.get("text")).lower()
    settled = [(f["id"], _squeeze(f["text"]).lower()) for f in sheet.get("facts", []) if f.get("status") == "settled" and _text(f.get("text"))]
    for seg in re.split(r"[\s/、,，;；。·|]+", ag["text"]):
        key = _squeeze(seg).lower()
        if len(key) >= 2 and key not in ours:
            fid = next((i for i, t in settled if key in t), None)
            if fid: out.append(f"{where}: drops {seg!r}, which the leader line carries and approved fact {fid} supports")
    return out

def _taken(part: dict, ln: dict):
    """The leader slot the slot a line fills takes: (the `takes` record, the slot as the analysis records it); None when the slot takes none."""
    t = (_slot_of(part, ln) or {}).get("takes")
    if not isinstance(t, dict):
        return None
    for e in part.get("leaders") or []:
        if isinstance(e, dict) and e.get("item_id") == t.get("item_id"):
            for x in _leader_slots(e):
                if x.get("id") == t.get("slot"):
                    return t, x
    return None

def _source_slot(part: dict, ln: dict):
    """The leader slot the slot a line fills takes: (the `takes` record, its words); None when the slot takes none."""
    found = _taken(part, ln)
    return (found[0], found[1]["text"]) if found else None

def _point_problems(where: str, part: dict, ln: dict) -> list[str]:
    """Issue 31: a line says one kind of thing (`point`, from the fixed list), and where its slot takes a leader slot that slot says the same kind of thing. A slot that
    says no leader has the point (`no_leader_has`) holds a point that no recorded leader slot at the position makes."""
    why = _point_problem(ln.get("point"))
    if why:
        return [f"{where}: {why}"]
    found, slot = _taken(part, ln), _slot_of(part, ln) or {}
    if found:
        took, theirs = found
        if theirs.get("point") != ln["point"] and not _point_problem(theirs.get("point")):
            return [f"{where}: its point {point_name(ln['point'])} differs from the point of the leader slot its slot takes (listing {took.get('item_id')} slot {took.get('slot')}: "
                    f"{point_name(theirs.get('point'))}); take a slot that says the same kind of thing, or give the slot `no_leader_has`"]
    elif slot.get("no_leader_has") is not None:
        made = next(((e.get("item_id"), x.get("id")) for e in part.get("leaders") or [] for x in _leader_slots(e) if x.get("point") == ln["point"]), None)
        if made:
            return [f"{where}: its slot says no leader has this point, but listing {made[0]} slot {made[1]} makes it ({point_name(ln['point'])}); take that slot"]
    return []

def _halves(text) -> list[str]:
    """Issue 34: a line's halves, split at whitespace and at the separators in HALF_SEPARATORS; empty pieces dropped."""
    return [h for h in HALF_SEPARATORS.split(str(text or "")) if h]

def _parallel(halves: list[str]) -> bool:
    """Exactly two halves whose characters (`_chars`) differ by at most PARALLEL_GAP."""
    return len(halves) == 2 and abs(_chars(halves[0]) - _chars(halves[1])) <= PARALLEL_GAP

def _shape(halves: list[str]) -> str:
    return "+".join(str(_chars(h)) for h in halves) or "0"

def _filler(text) -> list[str]:
    """Issue 34: the filler a line carries, in the order it appears: FILLER words, doubled forms before 的 or 地, and a FILLER_PARTICLES character ending the line or one of its halves."""
    s = str(text or "")
    found = {w for w in FILLER if w in s} | {m.group(0) for m in DOUBLED_DE.finditer(s)}
    for h in _halves(s):
        end = re.sub(r"[\W_]+$", "", h)
        if end and end[-1] in FILLER_PARTICLES:
            found.add(end[-1])
    return sorted(found, key=lambda w: (s.find(w) if w in s else len(s), w))

def _terms_problems(where: str, ln: dict, slot_role, said: str, heard: dict) -> list[str]:
    """Issue 34: the review's `terms` (`{theirs, ours}` each): `theirs` a term of the leader line, `ours` the term our line uses for it, word for word in each (whitespace aside),
    each at least TERM_MIN_LETTERS letters or characters. `ours` is `theirs` or is found in the recorded words of a studied listing, so it is a term the category itself uses.
    Required (one entry or more) where the slot's role is in TERM_ROLES; optional on the others and checked when given. Which of the leader's words are its standard terms is the reviewer's looked call."""
    review = ln.get("review")
    if not isinstance(review, dict):
        return []
    terms, need = review.get("terms"), slot_role in TERM_ROLES
    if terms is None or terms == []:
        return [f"{where}: its review lacks `terms` (the leader line's terms it was held to, each {{theirs, ours}}; at least one on a headline, highlight or benefit slot) {WORDING}"] if need else []
    if not isinstance(terms, list):
        return [f"{where}: its review's `terms` is a list of {{theirs, ours}} {WORDING}"]
    out = []
    for t in terms:
        theirs, ours = (t.get("theirs"), t.get("ours")) if isinstance(t, dict) else (None, None)
        if not all(isinstance(x, str) and sum(c.isalpha() for c in x) >= TERM_MIN_LETTERS for x in (theirs, ours)):
            out.append(f"{where}: its review's terms: a term needs `theirs` and `ours`, each at least {TERM_MIN_LETTERS} letters or Chinese characters (digits and punctuation do not count) {WORDING}")
        elif _squeeze(theirs) not in _squeeze(said):
            out.append(f"{where}: its review's terms: {theirs!r} is not word for word in the leader line's words {said!r} {WORDING}")
        elif _squeeze(ours) not in _squeeze(ln.get("text")):
            out.append(f"{where}: its review's terms: {ours!r} is not word for word in our line {WORDING}")
        elif _squeeze(ours) != _squeeze(theirs) and not any(_squeeze(ours) in _squeeze(w) for words in heard.values() for w in words):
            out.append(f"{where}: its review's terms: our {ours!r} stands for the leader's {theirs!r}, which no studied listing uses in its own recorded words; "
                       f"use {theirs!r}, or a term a studied listing's own words use {WORDING}")
    return out

def _wording_problems(where: str, part: dict, ln: dict, said: str, heard: dict) -> list[str]:
    """Issue 34: a line whose slot takes a leader slot is held to that leader line's wording, `said`. (1) No longer than it, both counted as the budget counts (`_chars`), unless
    `longer_because` records what more it sells. (2) No filler the leader line does not carry (a doubled form excuses a doubled form). (3) Two parallel halves where the leader line is two.
    (4) The terms recorded in the review (`_terms_problems`). Structure and records only; the reviewer's call on which words are the leader's standard terms is looked."""
    mine, out = str(ln.get("text") or ""), []
    n, m, because = _chars(mine), _chars(said), ln.get("longer_because")
    if n > m and not _text(because):
        out.append(f"{where}: {n} characters, the leader line it follows has {m} (whitespace not counted, as the budget counts); a line is no longer than it unless `longer_because` records, "
                   f"in words, what more it sells {WORDING}")
    elif because is not None and not _text(because):
        out.append(f"{where}: `longer_because` is empty; leave it out, or say in words what more the line sells {WORDING}")
    theirs_filler = _filler(said)
    doubled_ok = any(DOUBLED_DE.fullmatch(w) for w in theirs_filler)
    loose = [w for w in _filler(mine) if w not in theirs_filler and not (doubled_ok and DOUBLED_DE.fullmatch(w))]
    if loose:
        out.append(f"{where}: carries filler {'、'.join(loose)} that the leader line beside it does not; a line is never more colloquial than the leader line it follows {WORDING}")
    theirs_halves, our_halves = _halves(said), _halves(mine)
    if _parallel(theirs_halves) and not _parallel(our_halves):
        out.append(f"{where}: the leader line is built in two parallel halves (ours {_shape(our_halves)}, the leader line {_shape(theirs_halves)}); build the line as exactly two halves "
                   f"that differ by at most {PARALLEL_GAP} character {WORDING}")
    return out + _terms_problems(where, ln, (_slot_of(part, ln) or {}).get("role"), said, heard)

def _follow_problems(a: dict, sheet: dict) -> list[str]:
    """Issue 29 addendum, slot to slot (issue 30): each line whose slot takes a leader slot records the words of that slot (`against`), is held to them
    (`_against_problems`) and carries its review, on main images and detail screens alike. A line whose slot takes none (no leader image there) is held to nothing."""
    studied, heard, out = _studied(a), _heard(a), []
    for part in _copy_parts(a):
        for ln in part.get("copy", []):
            if _reserved(part, ln):
                continue
            where, ag, src = f"{part.get('id')} line {ln.get('id', '?')}", ln.get("against"), _source_slot(part, ln)
            out += _point_problems(where, part, ln)
            if src is None:
                if ag is not None:
                    out += _against_problems(where, ln, ag, studied, heard, sheet)
                elif any(isinstance(q, dict) and _text(q.get("leader")) for q in ln.get("source_quote") or []):
                    out.append(f"{where}: cites a leader line but records no `against` (the leader line it is measured against)")
                continue
            took, said = src
            if ag is None:
                out.append(f"{where}: its slot takes a leader slot (listing {took.get('item_id')} slot {took.get('slot')}) but the line records no `against` (that slot's words)")
            elif not (isinstance(ag, dict) and ag.get("item_id") == took.get("item_id") and _squeeze(ag.get("text")) == _squeeze(said)):
                out.append(f"{where}: `against` is not the words of the leader slot its slot takes (listing {took.get('item_id')} slot {took.get('slot')}: {said!r})")
            else:
                out += _against_problems(where, ln, ag, studied, heard, sheet) + _wording_problems(where, part, ln, ag["text"], heard)
            out += _review_problems(where, ln.get("review"))
    return out

def _no_leader_slot_problems(sw: str, x: dict, said, recorded: list) -> list[str]:
    """Issue 31: a slot that takes no leader slot because no leader makes the line's point records why (`no_leader_has`), and its budget is at most the longest recorded
    leader slot of its own role at the position. It still counts toward the slot cap."""
    if not _text(said):
        return [f"{sw}: `no_leader_has` gives the reason no leader has this point, in words"]
    budget, same = x.get("budget"), [_chars(s["text"]) for e in recorded for s in _leader_slots(e) if s.get("role") == x.get("role")]
    if not same:
        return [f"{sw}: no recorded leader slot of role {x.get('role')} at this position to size its budget from"]
    if isinstance(budget, int) and not isinstance(budget, bool) and budget > max(same):
        return [f"{sw}: budget {budget} is above the {max(same)} characters of the longest recorded leader slot of the same role ({x.get('role')}) at this position"]
    return []

def _layout_problems(a: dict) -> list[str]:
    """Issue 30: each position offers one to three layouts, each a fixed slot list. A slot has a role, a box (fractions of the image), a word budget (a reserved
    price or event slot has none) and the leader slot it takes (listing and slot of the analysis). Refused: a slot that takes a slot the analysis does not record,
    a budget above the characters of the slot it takes, a layout with more slots than the largest single analysed leader carries (a split price strip is one
    slot), two or three layouts with no trade-off. Where no leader image is recorded the one layout takes no leader slot."""
    out = []
    for part in _copy_parts(a):
        pid, layouts, entries = part.get("id"), part.get("layouts"), part.get("leaders") or []
        if not isinstance(layouts, list) or not layouts:
            out.append(f"{pid}: lacks layouts (one to {MAX_LAYOUTS}, each a fixed slot list)"); continue
        if len(layouts) > MAX_LAYOUTS:
            out.append(f"{pid}: {len(layouts)} layouts; at most {MAX_LAYOUTS} (one best route, or two or three variations)")
        recorded = [e for e in entries if _leader_slots(e)]
        free = not recorded
        source = {(e.get("item_id"), x["id"]): x for e in recorded for x in _leader_slots(e) if _text(x.get("id"))}
        widest = max(recorded, key=lambda e: _slot_count(_leader_slots(e)), default=None)
        cap = _slot_count(_leader_slots(widest)) if widest else 0
        if free and len(layouts) > 1:
            out.append(f"{pid}: no leader slot to take from, so it has one layout whose slots take no leader slot")
        seen = set()
        for lay in layouts:
            lid = lay.get("id") if isinstance(lay, dict) else None
            where = f"{pid} layout {lid}"
            if not (isinstance(lay, dict) and _text(lid)):
                out.append(f"{pid}: a layout has no id"); continue
            if lid in seen: out.append(f"{where}: the layout id is used twice")
            seen.add(lid)
            if len(layouts) > 1 and not _text(lay.get("trade_off")):
                out.append(f"{where}: lacks its trade-off (what this layout gives up that the other layouts keep); two or three layouts each state one")
            slots = lay.get("slots")
            if not isinstance(slots, list) or not slots:
                out.append(f"{where}: lacks its slots"); continue
            ids = set()
            for x in slots:
                sid = x.get("id") if isinstance(x, dict) else None
                sw = f"{where} slot {sid}"
                if not (isinstance(x, dict) and _text(sid)):
                    out.append(f"{where}: a slot has no id"); continue
                if sid in ids: out.append(f"{sw}: the slot id is used twice")
                ids.add(sid)
                if x.get("role") not in SLOT_ROLES: out.append(f"{sw}: role {x.get('role')!r} is not one of {', '.join(SLOT_ROLES)}")
                if not _box_ok(x.get("box")): out.append(f"{sw}: needs its box ([x, y, w, h] as fractions of the image)")
                budget, took = x.get("budget"), x.get("takes")
                if x.get("reserved"):
                    if x.get("role") != "promo": out.append(f"{sw}: a reserved slot is a price or promotion bar (role promo)")
                elif not (isinstance(budget, int) and not isinstance(budget, bool) and budget > 0):
                    out.append(f"{sw}: needs its word budget (a whole number of characters)")
                said = x.get("no_leader_has")
                if took is None:
                    if said is not None and not free:        # issue 31: a point no leader slot makes sits in a slot that takes none, with the reason, sized by the leaders' slots of its role
                        out += _no_leader_slot_problems(sw, x, said, recorded)
                    elif not free and not x.get("reserved"):
                        out.append(f"{sw}: takes no leader slot; every slot is taken from a leader slot at this position (the strength it keeps, the weakness it avoids)")
                elif said is not None:
                    out.append(f"{sw}: takes a leader slot and also says no leader has it; it does one")
                elif free:
                    out.append(f"{sw}: takes a leader slot, but no leader image is recorded at this position")
                else:
                    src = source.get((took.get("item_id"), took.get("slot"))) if isinstance(took, dict) else None
                    if src is None:
                        which = took if isinstance(took, dict) else {}
                        out.append(f"{sw}: takes slot {which.get('slot')} of listing {which.get('item_id')}, which the analysis does not record")
                    elif not x.get("reserved") and isinstance(budget, int) and budget > _chars(src["text"]):
                        out.append(f"{sw}: budget {budget} is above the {_chars(src['text'])} characters of the leader slot it takes (listing {took['item_id']} slot {took['slot']})")
                if x.get("avoids") is not None and not _text(x.get("avoids")):
                    out.append(f"{sw}: `avoids` names the bad it avoids, in words")
            if not free and _slot_count(slots) > cap:
                out.append(f"{where}: {_slot_count(slots)} slots; the largest slot count of any single analysed leader here is {cap} (listing {widest.get('item_id')}); "
                           "a layout never carries the sum across leaders")
    return out

def _fit_problems(a: dict) -> list[str]:
    """Issue 30: our words fill the chosen layout's slots. Each line names its layout and slot; each slot of each layout holds exactly one line, except a reserved
    price or event slot, which holds none and where text fails; a line over its slot's word budget fails."""
    out = []
    for part in _copy_parts(a):
        pid, filled = part.get("id"), {}
        for ln in part.get("copy", []):
            where, slot = f"{pid} line {ln.get('id', '?')}", _slot_of(part, ln)
            if slot is None:
                out.append(f"{where}: no slot (it names layout {ln.get('layout')!r} slot {ln.get('slot')!r}, which this position does not have; every line fills one slot of one layout)")
                continue
            filled.setdefault((ln["layout"], ln["slot"]), []).append(ln)
            if slot.get("reserved"):
                if _text(ln.get("text")): out.append(f"{where}: a reserved slot carries no text (it holds its place; the words come from a settled price or campaign)")
                continue
            budget = slot.get("budget")
            if isinstance(budget, int) and not isinstance(budget, bool) and _chars(ln.get("text")) > budget:
                out.append(f"{where}: {_chars(ln.get('text'))} characters; its slot {slot.get('id')} holds at most {budget}")
        for lay in part.get("layouts") or []:
            for x in (lay.get("slots") or []) if isinstance(lay, dict) else []:
                lines = filled.get((lay.get("id"), x.get("id")), []) if isinstance(x, dict) else []
                where = f"{pid} layout {lay.get('id')} slot {x.get('id') if isinstance(x, dict) else '?'}"
                if len(lines) > 1:
                    out.append(f"{where}: {len(lines)} lines ({', '.join(str(l.get('id')) for l in lines)}); one line per slot")
                elif not lines and isinstance(x, dict) and not x.get("reserved"):
                    out.append(f"{where}: empty; every slot holds one line (only a reserved price or event slot stays empty)")
        out += _repeated_point_problems(part)
    return out

def _repeated_point_problems(part: dict) -> list[str]:
    """Issue 31, gap 6: two lines of one layout (a main image or a detail screen) that make the same point are refused, naming both: the point list is how a line is
    weighed against what the leaders spend its slot on, and one image does not make the same kind of claim twice. Lines of different layouts of one position are alternatives."""
    said: dict = {}
    for ln in part.get("copy", []):
        if not _reserved(part, ln) and _slot_of(part, ln) is not None and not _point_problem(ln.get("point")):
            said.setdefault((ln.get("layout"), ln["point"]), []).append(str(ln.get("id")))
    return [f"{part.get('id')} layout {lid}: lines {' and '.join(ids)} make the same point ({point_name(point)}); two lines on one image do not make the same kind of claim"
            for (lid, point), ids in said.items() if len(ids) > 1]

# ---- issue 31: several leaders in one layout, boxes, the leaders' arrangement and the leaders' order -----------------------------------------------------

def _box_cells(boxes) -> tuple:
    """The cells of a GRID by GRID grid (row, column) that the centres of these boxes fall in."""
    return tuple(sorted({(min(GRID - 1, int((b[1] + b[3] / 2) * GRID)), min(GRID - 1, int((b[0] + b[2] / 2) * GRID))) for b in boxes}))

def _shared_area(a, b) -> float:
    """The area, as a fraction of the image, that two boxes [x, y, w, h] share; 0 for a shared edge or a gap."""
    w, h = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]), min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return w * h if w > 0 and h > 0 else 0.0

def _reading_order(slots: list[dict]) -> list[str]:
    """Slot ids top to bottom, then left to right; boxes whose vertical spans overlap count as one row."""
    rows, end = [], 0.0
    for x in sorted(slots, key=lambda s: (s["box"][1], s["box"][0])):
        if rows and x["box"][1] < end:
            rows[-1].append(x); end = max(end, x["box"][1] + x["box"][3])
        else:
            rows.append([x]); end = x["box"][1] + x["box"][3]
    return [x["id"] for row in rows for x in sorted(row, key=lambda s: s["box"][0])]

def _mix_problems(where: str, lay: dict, slots: list, recorded: dict) -> list[str]:
    """Where two or more listings' images are recorded with slots: a layout with two or more slots taking leader slots takes them from more than one listing, and
    every layout records `uses` (a listing and the text of one of its recorded goods at this position) naming a listing other than the one most of its slots take from."""
    if len(recorded) < 2:
        return []
    takers = [x["takes"].get("item_id") for x in slots if isinstance(x.get("takes"), dict)]
    out = []
    if len(takers) >= 2 and len(set(takers)) == 1:
        out.append(f"{where}: every slot that takes a leader slot takes it from listing {takers[0]}; a layout combines the strengths of several leaders")
    main = max(dict.fromkeys(takers), key=takers.count) if takers else None
    uses = lay.get("uses")
    if not (isinstance(uses, list) and uses):
        return out + [f"{where}: lacks `uses` (the recorded strengths it takes from the analysis: each a listing and the text of one of that listing's goods at this position)"]
    for u in uses:
        item, text = (u.get("item_id"), u.get("text")) if isinstance(u, dict) else (None, None)
        if item not in recorded:
            out.append(f"{where}: `uses` names listing {item}, which has no recorded slots at this position")
        elif not any(isinstance(g, dict) and _text(text) and _squeeze(text) == _squeeze(g.get("text")) for g in recorded[item].get("goods") or []):
            out.append(f"{where}: `uses` cites text that is not among listing {item}'s recorded goods at this position: {text!r}")
    if main is not None and all(isinstance(u, dict) and u.get("item_id") == main for u in uses):
        out.append(f"{where}: `uses` names only listing {main}, which most of its slots take from; it must use a recorded strength of another leader")
    return out

def _box_problems(where: str, lay: dict, slots: list, main: bool) -> list[str]:
    """Slot boxes do not overlap each other (a shared edge or a sliver under OVERLAP_TOLERANCE of the image is not an overlap) or the pack's box (`pack`, recorded on
    every main-image layout and on a detail-screen layout where the screen shows the pack), and the slots are listed in reading order."""
    out, pack = [], lay.get("pack")
    for x, y in itertools.combinations(slots, 2):
        if _shared_area(x["box"], y["box"]) > OVERLAP_TOLERANCE:
            out.append(f"{where}: slots {x['id']} and {y['id']} overlap")
    if pack is None:
        out += [f"{where}: lacks its pack box (`pack`: [x, y, w, h] as fractions of the image, where the pack sits)"] if main else []
    elif not _box_ok(pack):
        out.append(f"{where}: its pack box needs [x, y, w, h] as fractions of the image")
    else:
        out += [f"{where}: slot {x['id']} overlaps the pack box" for x in slots if _shared_area(x["box"], pack) > OVERLAP_TOLERANCE]
    if len(slots) == len(lay["slots"]) and _reading_order(slots) != [x["id"] for x in slots]:
        out.append(f"{where}: the slots are listed out of reading order; top to bottom, then left to right, they come out as {', '.join(_reading_order(slots))}")
    return out

def _several_problems(a: dict) -> list[str]:
    """Issue 31, gaps 1 and 3: each layout combines several leaders (`_mix_problems`), keeps its slots clear of each other and of the pack (`_box_problems`), records
    the analysed leader whose arrangement it follows (`arrangement`: a listing with slots recorded at the position, and one line saying how), and a main-image slot that says
    no leader has its point keeps its place only with a line in 我们的取舍 naming the image. Three or more main images (or detail screens) that share one layout
    template (the cells of a three by three grid that their slot centres and pack centre fall in) while the leader images they follow do not are all refused."""
    out, calls, groups = [], [c.get("text") for c in a.get("calls", []) if isinstance(c, dict)], {}
    for kind in ("main_images", "detail_screens"):
        for part in a.get(kind, []):
            pid = part.get("id")
            recorded = {e.get("item_id"): e for e in part.get("leaders") or [] if _leader_slots(e)}
            for lay in part.get("layouts") or []:
                if not (isinstance(lay, dict) and _text(lay.get("id")) and isinstance(lay.get("slots"), list)):
                    continue
                where = f"{pid} layout {lay['id']}"
                slots = [x for x in lay["slots"] if isinstance(x, dict) and _text(x.get("id")) and _box_ok(x.get("box"))]
                out += _mix_problems(where, lay, [x for x in lay["slots"] if isinstance(x, dict)], recorded) + _box_problems(where, lay, slots, kind == "main_images")
                if recorded:
                    arr = lay.get("arrangement")
                    if not (isinstance(arr, dict) and _text(arr.get("item_id")) and _text(arr.get("how"))):
                        out.append(f"{where}: lacks `arrangement` (the analysed listing whose image arrangement it follows, and one line saying how: {{item_id, how}})")
                    elif arr["item_id"] not in recorded:
                        out.append(f"{where}: arrangement follows listing {arr['item_id']}, which has no slots recorded at this position")
                    elif len(slots) == len(lay["slots"]) and slots:
                        pack = [lay["pack"]] if _box_ok(lay.get("pack")) else []
                        theirs = [x["box"] for x in _leader_slots(recorded[arr["item_id"]]) if _box_ok(x.get("box"))]
                        groups.setdefault((kind, _box_cells([x["box"] for x in slots] + pack)), []).append((pid, lay["id"], _box_cells(theirs)))
                if kind == "main_images" and recorded and not any(_named(pid, t) for t in calls):
                    out += [f"{where} slot {x.get('id')}: says no leader has this point; on a main image it keeps the slot only with a line in 我们的取舍 (a call) naming {pid} "
                            "and why the point earns the slot" for x in lay["slots"] if isinstance(x, dict) and x.get("no_leader_has") is not None]
    for (kind, _), found in groups.items():
        positions = {pid for pid, _, _ in found}
        if len(positions) >= 3 and len({theirs for _, _, theirs in found}) > 1:
            label = "main images" if kind == "main_images" else "detail screens"
            out += [f"{pid} layout {lid}: {len(positions)} {label} share one layout template while the leader images they follow do not; "
                    "each position follows the arrangement of its own leaders" for pid, lid, _ in found]
    return out

def _paperwork(text):
    """The first PAPERWORK marker a line's words carry (case aside); None when it carries none."""
    low = str(text or "").lower()
    return next((m for m in PAPERWORK if m in low), None)

def _marker_spans(text) -> list[tuple[int, int]]:
    """Every stretch of the line (case aside) that a PAPERWORK marker covers, as (start, end)."""
    low = str(text or "").lower()
    return [(m.start(), m.end()) for mark in PAPERWORK for m in re.finditer(re.escape(mark), low)]

def _gets_problem(ln: dict) -> str | None:
    """Issue 32: why a line's `gets` is not a check that holds (None when it does, or when the line records none): a string of the line's own text, word for word, with no PAPERWORK
    marker, not overlapping a marker of the line, and at least GETS_MIN_LETTERS letters or Chinese characters (digits and punctuation do not count)."""
    gets = ln.get("gets")
    if gets is None:
        return None
    if not isinstance(gets, str) or sum(c.isalpha() for c in gets) < GETS_MIN_LETTERS:
        return f"`gets` must hold at least two letters or Chinese characters of the line (digits and punctuation do not count)"
    text = str(ln.get("text") or "")
    if gets not in text:
        return f"`gets` {gets!r} is not word for word in the line's text"
    if _paperwork(gets):
        return f"`gets` {gets!r} carries a paperwork marker; it holds only the words that say what the buyer gets"
    marks = _marker_spans(text)
    starts = [i for i in range(len(text)) if text.startswith(gets, i)]
    if all(any(i < e and s < i + len(gets) for s, e in marks) for i in starts):
        return f"`gets` {gets!r} overlaps a paperwork marker of the line; it holds only the words that say what the buyer gets"
    return None

def _selling_point(ln: dict) -> bool:
    return str(ln.get("point") or "").partition(":")[0] in SELLING_POINTS

def _tied(ln: dict) -> bool:
    """Issue 32: the line says what the buyer gets alongside its proof: its point is a selling kind and its `gets` holds."""
    return _selling_point(ln) and ln.get("gets") is not None and _gets_problem(ln) is None

def _paperwork_problems(a: dict) -> list[str]:
    """Issue 31, gap 7 and issue 32: a line is a selling point, what the buyer gets as the leader slot sells it; a brand-document fact is support for a selling line, never the line.
    A line with a PAPERWORK marker that is not tied to a result (`_tied`) is refused in a headline slot; elsewhere it records `supports`, the slot of another line of its layout
    that is not untied paperwork, and the layout may not be untied paperwork from end to end. A `gets` is checked on every line that records one."""
    out = []
    for part in _copy_parts(a):
        pid, groups = part.get("id"), {}
        for ln in part.get("copy", []):
            if not _reserved(part, ln) and _slot_of(part, ln) is not None:
                groups.setdefault(ln.get("layout"), []).append(ln)
        for lid, group in groups.items():
            marks = {id(ln): None if _tied(ln) else _paperwork(ln.get("text")) for ln in group}
            by_slot = {ln.get("slot"): ln for ln in group}
            for ln in group:
                where, mark, sup = f"{pid} line {ln.get('id', '?')}", marks[id(ln)], ln.get("supports")
                if not _paperwork(ln.get("text")) and _gets_problem(ln):
                    out.append(f"{where}: {_gets_problem(ln)}")
                if not mark:
                    continue
                if (_slot_of(part, ln) or {}).get("role") == "headline":
                    why = []
                    if ln.get("gets") is not None:
                        if not _selling_point(ln):
                            why.append(f"its point {ln.get('point')!r} is not one that tells the buyer what they get ({', '.join(SELLING_POINTS)})")
                        if _gets_problem(ln):
                            why.append(_gets_problem(ln))
                    out.append(f"{where}: {HEADLINE_PAPERWORK} ({mark!r}: a credential, a supplier or maker, a partnership, a process or a count of studies is not what the buyer gets); "
                               "write what the buyer gets, and keep the fact as support inside a line that sells"
                               + ("; or tie the proof to a result: the line's point is " + "/".join(SELLING_POINTS) + " and `gets` holds the words of the line that say what the buyer gets"
                                  if not why else "; not tied to a result: " + "; ".join(why)))
                elif not _text(sup):
                    out.append(f"{where}: {UNSUPPORTED_PAPERWORK} ({mark!r}) and the line records no `supports` (the slot of a selling line of this layout that it backs up)")
                elif sup == ln.get("slot"):
                    out.append(f"{where}: `supports` names its own slot {sup}; it backs up another line of its layout")
                elif sup not in by_slot:
                    out.append(f"{where}: `supports` names slot {sup}, which is not another slot of its layout")
                elif marks[id(by_slot[sup])]:
                    out.append(f"{where}: `supports` names slot {sup}, whose line is paperwork too; it backs up a line that sells")
            if group and all(marks.values()):
                out.append(f"{pid} layout {lid}: every line is paperwork; a layout sells the buyer something")
    return out

def _screens_problems(a: dict) -> list[str]:
    """Issue 31, gap 5: each studied listing records which of its screens are shop banners or promotions, set apart, and how many content screens remain (`screens`: main
    and detail, each {set_apart: [numbers in the raw order], content: n}); every analysis entry with an image has a screen number within that count."""
    out, counts = [], {}
    for l in (a.get("comparison") or {}).get("listings") or []:
        if not (isinstance(l, dict) and _text(l.get("item_id"))):
            continue
        sc = l.get("screens")
        ok = isinstance(sc, dict) and all(isinstance(sc.get(k), dict) and _whole(sc[k].get("content")) and isinstance(sc[k].get("set_apart"), list)
                                         and all(_whole(n) for n in sc[k]["set_apart"]) for k in ("main", "detail"))
        if ok:
            counts[l["item_id"]] = sc
        else:
            out.append(f"comparison listing {l['item_id']}: lacks its set-apart screens and content-screen counts (`screens`: main and detail, each {{set_apart: [numbers], content: n}})")
    for kind, key in (("main_images", "main"), ("detail_screens", "detail")):
        for part in a.get(kind, []):
            for e in part.get("leaders") or []:
                n = ((counts.get(e.get("item_id")) or {}).get(key) or {}).get("content") if isinstance(e, dict) else None
                if n and _whole(e.get("screen")) and e["screen"] > n:
                    out.append(f"{part.get('id')} leader for listing {e['item_id']}: screen {e['screen']} is beyond the {n} content screens listing {e['item_id']} records")
    return out

def _order_problems(a: dict) -> list[str]:
    """Issue 31, gap 5: the order of the main images, and of the detail screens, is the leaders' order. A position's place among the leaders is the median, over its entries
    with a screen number, of that number divided by the listing's content-screen count. Read in our order, a position whose place comes before that of a position ahead of
    it by more than ORDER_TOLERANCE is refused unless a line in 我们的取舍 (a call) names it. A position with no leader screen has no place and is not judged."""
    calls = [c.get("text") for c in a.get("calls", []) if isinstance(c, dict)]
    counts = {l.get("item_id"): l["screens"] for l in (a.get("comparison") or {}).get("listings") or [] if isinstance(l, dict) and isinstance(l.get("screens"), dict)}
    out = []
    for kind, key in (("main_images", "main"), ("detail_screens", "detail")):
        placed = []
        for part in a.get(kind, []):
            shares = []
            for e in part.get("leaders") or []:
                n = ((counts.get(e.get("item_id")) or {}).get(key) or {}).get("content") if isinstance(e, dict) else None
                if _whole(n) and _whole(e.get("screen")):
                    shares.append(e["screen"] / n)
            if not shares:
                continue
            place, pid = statistics.median(shares), part.get("id")
            ahead = max(placed, key=lambda t: t[1], default=None)
            if ahead and ahead[1] - place > ORDER_TOLERANCE and not any(_named(pid, t) for t in calls):
                out.append(f"{pid}: the leaders put this job at {place:.2f} of their pages, before {ahead[0]} (ahead of it in ours, at {ahead[1]:.2f}); take the leaders' order, "
                           f"or give a line in 我们的取舍 (a call) naming {pid} and why")
            placed.append((pid, place))
    return out

def _leave_out_problems(a: dict) -> list[str]:
    """A brief's `leave_out` lists props, background and staging only. One that names wording, a price, a promotion, an effect claim, or a
    before/after or certificate picture is a ban in the brief, and this is the one refusal that stops a ban (issue 18); it refuses the ban, never a word."""
    out = []
    for m in a.get("main_images", []):
        left = str((m.get("brief") or {}).get("leave_out") or "").lower()
        hits = [w for w in LEAVE_OUT_WORDING if w in left]
        if hits:
            out.append(f"{m.get('id')}: leave_out names wording ({', '.join(hits)}); it lists only props, background and staging, and the wording is written "
                       "from the leaders' lines with notes beside it (issue 18)")
    return out

def _coverage_ok(cov) -> bool:
    keys = ("listings", "images", "reviews_and_questions")
    return (isinstance(cov, dict) and all(isinstance(cov.get(k), int) and not isinstance(cov.get(k), bool) and cov[k] >= 0 for k in keys)
            and cov["images"] <= cov["listings"] and cov["reviews_and_questions"] <= cov["listings"])

def _comparison_problems(a: dict, settled: set, ev) -> list[str]:
    c = a.get("comparison")
    if not isinstance(c, dict):
        return ["comparison: the head-to-head comparison is missing"]
    out = [] if _text(c.get("note_id")) else ["comparison: lacks the pattern note's knowledge-base id (note_id)"]
    listings, studied = c.get("listings") or [], []
    if not listings:
        out.append("comparison: lists no studied listing")
    for n, l in enumerate(listings, 1):
        if not (isinstance(l, dict) and all(_text(l.get(k)) for k in ("brand", "item_id", "captured"))):
            out.append(f"comparison listing {n}: lacks its brand, item id or capture date"); continue
        studied.append(l["item_id"])
        if ev is not None and l["item_id"] not in ev["listings"]:
            out.append(f"comparison listing {l['item_id']}: not a listing in the pattern note")
    cov = c.get("coverage")
    if not _coverage_ok(cov):
        out.append("comparison: lacks its coverage statement (how many listings had images captured, and how many had reviews and buyer questions)")
    elif cov["listings"] != len(studied):
        out.append(f"comparison coverage: says {cov['listings']} listings but the comparison studies {len(studied)}")
    part_ids, mains = {p.get("id") for p in _copy_parts(a)}, {p.get("id"): p for p in a.get("main_images", [])}
    if not c.get("rows"):
        out.append("comparison: has no rows")
    for n, r in enumerate(c.get("rows") or [], 1):
        where = f"comparison row {n} ({r.get('point')!r})"
        if r.get("verdict") not in COMPARE_VERDICTS:
            out.append(f"{where}: verdict {r.get('verdict')!r} is not one of {', '.join(COMPARE_VERDICTS)}")
        if r.get("answered_by") not in part_ids:
            out.append(f"{where}: names no image or screen of the rewrite that answers it")
        if isinstance(r.get("ours"), dict):
            out += _our_cell_problems(f"{where} our cell", r["ours"], settled)
        else:
            out.append(f"{where}: lacks our cell")
        out += _wording_row_problems(where, r, mains)
        cells = {x.get("item_id"): x for x in r.get("cells") or [] if isinstance(x, dict)}
        for item in studied:
            cell, cw = cells.get(item), f"{where} cell for listing {item}"
            if cell is None:
                out.append(f"{where}: lacks a cell for listing {item}")
            elif cell.get("not_recorded"):
                continue
            elif not _text(cell.get("text")):
                out.append(f"{cw} has neither its text with evidence nor a not-recorded mark")
            else:
                out += _pointer_problems(cw, cell.get("evidence"), ev)
    return out

def _competitor_problems(a: dict, ev) -> list[str]:
    """The statements outside the comparison table that speak about competitors: every gap item, and each fix or call that names one."""
    brands, studied = _brands(a), len((a.get("comparison") or {}).get("listings") or [])
    out = []
    for g in a.get("gaps", []):
        where = f"gap ({g.get('kind')}) {g.get('text')!r}"
        out += _pointer_problems(where, g.get("evidence"), ev) + _claim_problems(where, g.get("claim_count"), g.get("evidence"), studied)
    for f in a.get("fixes", []):
        out += _statement_problems(f"fix {f.get('id')}", " ".join(str(f.get(k) or "") for k in FIX_FIELDS), f, brands, ev, studied)
    for n, c in enumerate(a.get("calls", []), 1):
        out += _statement_problems(f"call {n}", str(c.get("text") or ""), c, brands, ev, studied)
    return out

def check(advice: dict, sheet: dict, rules: dict, evidence: dict | None = None) -> list[str]:
    """Every problem in the advice file, one line each. `evidence` (from load_evidence) is what pointers are resolved against; without it the
    pointers' shape is still checked but not where they lead, so the commands on a folder always pass it (and stop with exit 2 when they cannot)."""
    settled = {f["id"] for f in sheet["facts"] if f["status"] == "settled"}
    screens = {s.get("id"): s for s in advice.get("current_screens", [])}
    ids = _id_problems(advice)
    out = (_diagnosis_problems(advice) + _screen_problems(advice) + ids + _card_problems(advice, settled) + _fix_problems(advice)
           + _blocker_problems(advice, rules) + _question_problems(advice) + _shown_problems(advice) + _line_problems(advice, sheet, rules)
           + _leaders_problems(advice, evidence) + _role_problems(advice) + _strength_problems(advice) + _layout_problems(advice) + _fit_problems(advice) + _follow_problems(advice, sheet)
           + _several_problems(advice) + _paperwork_problems(advice) + _screens_problems(advice) + _order_problems(advice) + _leave_out_problems(advice)
           + _repeat_problems(advice) + _own_name_problems(advice, sheet) + _comparison_problems(advice, settled, evidence) + _competitor_problems(advice, evidence) + _source_problems(advice, evidence)
           + _written_count_problems(advice) + _deleted_problems(advice, sheet, evidence) + _kept(advice.get("fixes", []), screens, "fix") + _kept(advice.get("blockers", []), screens, "blocker"))
    if not ids:                                   # the plan this advice would become must pass the plan check too, so approved text cannot fail a later stage
        try:
            out += tmall_plan.validate(build_plan(advice, sheet), sheet, rules)
        except (KeyError, TypeError, AttributeError) as e:
            out.append(f"the page plan cannot be built from this advice file ({type(e).__name__}: {e})")
    return out

def _card_notes(a: dict) -> list[dict]:
    """A red card placed on an image or screen: advice that the card's proof is not there yet, with the part it sits on."""
    parts = {p.get("id") for p in _copy_parts(a)}
    return [{**tmall_rules.note(c.get("placement"), "red_placed", f"未证实（红）的卖点卡 {c.get('id')} 放在了 {c.get('placement')}", f"卖点卡 {c.get('id')} 的证据等级为未证实",
                                "先补上这张卡需要的证明再放上页面，或改写成已证实的说法"),
             "part": c.get("placement") if c.get("placement") in parts else None, "line": None, "origin": "check"}
            for c in a.get("cards", []) if c.get("grade") == "red" and c.get("placement") not in (UNPLACED, None, "")]

def notes(advice: dict, sheet: dict, rules: dict) -> list[dict]:
    """The advice beside the lines and parts of the advice file (issue 18), as notes `{where, kind, rule, source, safer, part, line, origin}`. `origin` is
    `check` for a note this code computed and `written` for a note the writer wrote on a line. Never a reason the file fails."""
    out = _card_notes(advice) + _line_notes(advice, sheet, rules)
    for r_no, r in enumerate((advice.get("comparison") or {}).get("rows") or [], 1):
        ours = r.get("ours") if isinstance(r.get("ours"), dict) else {}
        where = f"comparison row {r_no} ({r.get('point')!r}) our cell"
        out += _at(_price_notes(where, ours.get("text") or "", ours.get("worked"), _settled_prices(sheet)), part=None, line=None)
    for n in tmall_plan.notes(build_plan(advice, sheet), sheet, rules):          # the plan's scene and comparison wording; its red-card and grade notes are the line notes above
        if n["kind"] in ("scene", "comparison"):
            out += _at([n], part=n["where"], line=None)
    return out

def notes_folder(folder, brand_dir=None) -> list[dict]:
    """The notes for a product folder's advice file; none when a file is missing or of the wrong shape (`check_folder` names that)."""
    folder = Path(folder)
    try:
        return notes(common.read_json(folder / ADVICE_FILE), common.read_json(folder / "fact-sheet.json"), tmall_rules.load())
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        return []

def note_line(n: dict) -> str:
    return f"note {n['where']}: {n['rule']}（来源：{n['source']}）　更稳的写法：{n['safer']}"

def read_evidence(folder, note_id: str, brand_dir=None) -> tuple[dict | None, str]:
    """(evidence, "") for this folder's advice file, or (None, the one line naming what cannot be reached): the brand's knowledge-base folder, its
    catalog, the pattern note in the catalog, or the note's file. The evidence rules are never skipped when one of them is missing."""
    brand = Path(brand_dir) if brand_dir else find_brand_dir(folder)
    if brand is None or not brand.is_dir():
        return None, (f"the brand's knowledge-base folder cannot be found ({brand or 'the profile setting maps no profile for this product folder'}); "
                      f"name it with {BRAND_DIR_SETTING}. The evidence rules need it, so the advice file was not checked")
    catalog = brand / "CATALOG.md"
    if not catalog.is_file():
        return None, f"{catalog}: the knowledge-base catalog is missing, so the evidence references cannot be checked"
    path = load_evidence("", catalog.read_text(encoding="utf-8"))["paths"].get(note_id)
    if path is None:
        return None, f"pattern note {note_id} is not in the knowledge-base catalog {catalog}, so the listings cannot be checked"
    note = next((p for p in (brand / path, brand / "_text" / f"{path}.md") if p.is_file()), None)
    if note is None:
        return None, f"pattern note {note_id} is listed at {path}, but that file is not in {brand}, so the listings cannot be checked"
    return {**load_evidence(note.read_text(encoding="utf-8"), catalog.read_text(encoding="utf-8"), folder), "brand_dir": brand}, ""

def check_folder(folder, brand_dir=None) -> tuple[int, list[str]]:
    """(0, []) when the advice file passes, (1, problems) when it does not, (2, [what is missing]) when the folder lacks a file or the knowledge
    base's pattern note or catalog cannot be reached (`brand_dir` names the brand's knowledge-base folder; else TMALL_BRAND_DIR, else the profile mapping)."""
    folder = Path(folder)
    missing = [n for n in (ADVICE_FILE, "fact-sheet.json") if not (folder / n).is_file()]
    if missing:
        return 2, [f"{folder}: missing {', '.join(missing)}"]
    try:
        advice = common.read_json(folder / ADVICE_FILE)
    except ValueError as e:                        # json.JSONDecodeError: named with its line and column, never a traceback (autoplan DX review)
        return 1, [f"{ADVICE_FILE} is not valid JSON: {e}"]
    try:
        sheet = common.read_json(folder / "fact-sheet.json")
    except ValueError as e:
        return 1, [f"fact-sheet.json is not valid JSON: {e}"]
    facts = sheet.get("facts") if isinstance(sheet, dict) else None      # a sheet of the wrong shape is named as the sheet's fault, not the advice file's
    if not isinstance(facts, list) or any(not (isinstance(f, dict) and all(k in f for k in ("id", "kind", "text", "status"))) for f in facts):
        return 1, ["fact-sheet.json has no `facts` list, or a fact lacks its id, kind, text or status; run tmall_facts.py check on the folder"]
    comparison = advice.get("comparison") if isinstance(advice, dict) else None
    note_id = comparison.get("note_id") if isinstance(comparison, dict) else None
    evidence = None
    if _text(note_id):                          # without a note id the check reports the missing comparison itself; nothing passes unchecked
        evidence, unreachable = read_evidence(folder, note_id, brand_dir)
        if unreachable:
            return 2, [unreachable]
    try:
        problems = check(advice, sheet, tmall_rules.load(), evidence)
    except (AttributeError, TypeError, KeyError) as e:
        return 1, [f"{ADVICE_FILE} has a part of the wrong shape ({type(e).__name__}: {e}); compare it with references/conversion-advice.example.json"]
    return (1 if problems else 0), problems

# ---- the plan, written from the approved advice -----------------------------------------------------------------------------------

def write_plan(folder, brand_dir=None) -> tuple[int, str]:
    """Writes plan.json beside the advice file. Exit 2 and nothing written when a file is missing, or no approval is recorded, or the advice
    file no longer matches its approval; exit 1 when the advice file fails its check."""
    import tmall_flow
    folder = Path(folder)
    code, problems = check_folder(folder, brand_dir)
    if code == 2:
        return 2, problems[0]
    state = tmall_flow.load_state(folder)
    approved = (state.get("text") or {}).get("approved")
    if not approved:
        return 2, "the text has not been approved: open the conversion page for the owner and record his approval with tmall_flow.py approve-text; no plan was written"
    if not tmall_flow.text_approved(state, common.sha256(folder / ADVICE_FILE)):
        return 2, (f"the advice file changed after the owner's approval of {approved['date']}: rebuild and reopen the conversion page and ask him to "
                   "approve again; no plan was written")
    if code == 1:
        return 1, "\n".join(problems)
    advice, picks = common.read_json(folder / ADVICE_FILE), state.get("layouts") or {}
    for part in _copy_parts(advice):                      # issue 30: a position that offers several layouts is planned only once the owner has picked one
        ids = [l.get("id") for l in part.get("layouts") or []]
        if len(ids) > 1 and picks.get(part.get("id")) not in ids:
            return 2, (f"{part.get('id')} offers {len(ids)} layouts ({', '.join(map(str, ids))}) and the owner's pick is not recorded: record it with tmall_flow.py pick-layout "
                       "(his pick and his approval of that layout's words are one step); no plan was written")
    plan = build_plan(advice, common.read_json(folder / "fact-sheet.json"), picks)
    common.write_json(folder / "plan.json", plan)
    return 0, str(folder / "plan.json")

def main(argv=None, root: Path | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__); sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("packs")
    for name in ("check", "plan"):
        sub.add_parser(name).add_argument("product_dir")
    a = ap.parse_args(argv)
    if a.cmd == "packs":
        return cmd_packs(root)
    if a.cmd == "check":
        code, problems = check_folder(a.product_dir)
        print("\n".join(problems) or "OK", file=sys.stderr if code == 2 else sys.stdout)
        if code != 2:                              # advice: printed after the problems, never a reason for exit 1 (issue 18)
            for n in notes_folder(a.product_dir):
                print(note_line(n))
        return code
    code, message = write_plan(a.product_dir)
    print(message, file=sys.stdout if code == 0 else sys.stderr)
    return code

if __name__ == "__main__":
    sys.exit(main())
