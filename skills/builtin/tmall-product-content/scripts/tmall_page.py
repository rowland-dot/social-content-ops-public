"""Stage 7: the approval page (and the headline comparison page). Built from the checked files, nothing reworded."""
from __future__ import annotations
import copy, html, re, sys
from pathlib import Path
from urllib.parse import quote
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tmall_advice, tmall_checks, tmall_flow, tmall_layers as ly, tmall_common as common

class NotCheckedError(RuntimeError):
    pass

ADVICE_PAGE = "转化与改写方案.html"

CSS = ("body{font-family:'Noto Sans CJK SC',sans-serif;margin:16px;background:#f4f4f2;overflow-wrap:anywhere}"       # on body so every page's text wraps: a long web address in a source, a headline, a check note or an id

       ".phone{width:375px;max-width:100%;margin:0 auto 24px;background:#fff}.phone img{width:100%;display:block}"
       ".copy{padding:8px 12px;white-space:pre-wrap}.source{padding:0 12px 8px;color:#555;font-size:13px}.source.advice{margin:0 12px 8px;padding:4px 8px;background:#fdf0cf;color:#5c3500;border-radius:6px}"
       ".versions{display:flex;gap:16px}.version{flex:1;margin:0}.version img{width:100%}"       # margin:0: figure's default 40 px sides narrowed each version on a phone
       "@media(max-width:420px){body{margin:0}.versions{flex-direction:column}}")

def _shell(title: str, body: str, css: str = CSS) -> str:
    return (f"<!doctype html><html lang='zh'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{html.escape(title)}</title><style>{css}</style><body>{body}</body></html>")

def _why_not(image_id: str, report) -> str:
    if not report:
        return f"{image_id}: no check report"
    parts = [f"failed {', '.join(report.get('failed', []))}" if report.get("failed") else "",
             f"missing {', '.join(report.get('missing', []))}" if report.get("missing") else ""]
    return f"{image_id}: " + ("; ".join(p for p in parts if p) or "not passed")

def _report_notes(report) -> list[tuple[str, dict]]:
    """(check, note) for every wording note the stage 6 report carries (verdict advice), in the order of the checks."""
    results = (report or {}).get("results") or {}
    return [(c, n) for c in tmall_checks.CHECKS for n in (results.get(c) or {}).get("notes", [])]

def _note_line(n: dict) -> str:
    return f"提示：{n.get('rule', '')}（来源：{n.get('source', '')}）　更稳的写法：{n.get('safer', '')}"

def _not_confirmed(rules) -> str:
    if not rules:
        return ""
    return ("<div class='source'>以下天猫规则尚未按天猫当前规则核实（not yet confirmed against current Tmall guidance）："
            + html.escape("、".join(rules)) + "</div>")

def _passed_for_this_image(folder, image: str, report, image_id: str = "") -> bool:
    """A report counts only if it passed and was made for these exact image bytes: a round-1 report never passes a round-2 image,
    and a hand-written "passed" without the fingerprint gather records is refused (autoplan review). `image_id` is the plan id of the image
    (M1, D2): main image 1 also needs its side-by-side look at the leaders' first images (issue 29)."""
    results = (report or {}).get("results") or {}
    every_check_passed = all((results.get(c) or {}).get("verdict") in ("pass", tmall_checks.ADVICE) for c in tmall_checks.required_checks(image_id))    # the flags alone are not trusted (QA 2026-10-28); advice is a wording note, a pass (issue 18)
    return bool(report and report.get("complete") and report.get("passed") and every_check_passed          # .get: a hand-written report without these keys is refused, not a crash
                and report.get("image_sha256") == common.sha256(Path(folder) / image))

def build_approval(folder, items: list[dict], reports: dict, not_confirmed=()) -> str:
    bad = [_why_not(i["id"], reports.get(i["id"])) + ("" if not reports.get(i["id"], {}).get("passed") else ": made for another version of the image")
           for i in items if not _passed_for_this_image(folder, i["image"], reports.get(i["id"]), i["id"])]
    if bad:
        raise NotCheckedError("not shown until checked and passed; run the stage 6 checks again for these and fix what is named: " + " | ".join(bad))
    parts, n = [], {"main": 0, "detail": 0}
    for i in items:
        n[i["kind"]] += 1      # the names the owner uses in a ruling: 主图1 to 主图5, 详情第N屏
        cls, attr, label = (("main-image", "data-image", f"主图{n['main']}") if i["kind"] == "main"
                            else ("detail-screen", "data-screen", f"详情第{n['detail']}屏"))
        sources = "".join(f"<div class='source'>{html.escape(s)}</div>" for s in i["sources"])
        sources += "".join(f"<div class='source advice' data-check='{html.escape(c)}'>{html.escape(_note_line(n))}</div>" for c, n in _report_notes(reports.get(i["id"])))
        parts.append(f"<section class='phone {cls}' {attr}='{html.escape(i['id'])}'><h2 class='label'>{label}</h2>"
                     f"<img src='{html.escape(i['image'])}' alt='{html.escape(i['copy'][:120])}'>"
                     f"<div class='copy'>{html.escape(i['copy'])}</div>{sources}</section>")
    summary = f"<p class='summary'>主图 {n['main']} 张，详情 {n['detail']} 屏，全部通过检查。</p>{_not_confirmed(not_confirmed)}"
    return _shell("Tmall approval", summary + "".join(parts))

def build_headline(folder, versions: dict) -> str:
    """Spec stage 5: all three pass stage 6 before the owner sees them, so this page refuses otherwise (autoplan review)."""
    bad = [k for k, v in sorted(versions.items()) if not _passed_for_this_image(folder, v["image"], v.get("report"), "M1")]
    if bad:
        raise NotCheckedError(f"headline versions not checked and passed, so not shown: {', '.join(bad)}")
    cells = "".join(
        f"<figure class='version' data-version='{k}'><img src='{html.escape(v['image'])}' alt='Version {k}: {html.escape(v['headline'])}'>"
        f"<img class='thumb' src='{html.escape(v['image'])}' alt='Version {k} at search-result size' style='width:128px'>"
        f"<figcaption>{k}：{html.escape(v['headline'])}<br>方向：{html.escape(v['direction'])}<br>参照竞品：{html.escape(str(v['listing_id']))}</figcaption></figure>"
        for k, v in sorted(versions.items()))
    return _shell("Headline versions", f"<div class='versions'>{cells}</div>")

def build_check_report(reports: dict, not_confirmed=()) -> str:
    """What the owner gets when an image stops at the checks (spec: stop and report) and, while the quality check is held, the only page
    there is: one row per image, in words, never the raw report file (autoplan review)."""
    rows = []
    for image_id, r in sorted(reports.items()):
        state = "通过" if r.get("complete") and r.get("passed") else ("未通过" if r.get("failed") else "未完成")      # .get: a hand-written report missing keys is shown, not a crash (reviewed-plan audit pass 2)
        advice = _report_notes(r)
        state += "（有提示）" if advice and state == "通过" else ""
        notes = "".join(f"<li>{html.escape(c)}：{html.escape((r.get('results', {}).get(c) or {}).get('note') or '')}</li>" for c in r.get("failed", []))
        notes += "".join(f"<li class='advice'>{html.escape(c)}：{html.escape(_note_line(n))}</li>" for c, n in advice)
        notes += "".join(f"<li>{html.escape(c)}：没有结果（not run yet）</li>" for c in r.get("missing", []))
        rows.append(f"<section class='phone report' data-image='{html.escape(image_id)}'><h2 class='label'>{html.escape(image_id)}：{state}</h2><ul>{notes}</ul></section>")
    return _shell("Tmall check report", _not_confirmed(not_confirmed) + ("".join(rows) or "<p>还没有检查结果（no check results yet）。</p>"))

# ---- the conversion page (stage 3): built from the checked advice file, nothing reworded -----------------------------------------------
# Issue 27: the page opens with the words to approve. One full-width row per main image and per detail screen: its plain name, our lines, then the
# leaders' lines at the same position or for the same job (issue 18), side by side on a desktop and stacked on a phone. Source quotes, rule notes and
# production notes fold under each row, closed by default; every other section follows, folded the same way. A short script opens the fold a link
# points at; without it every fold still opens with a click. The one table (issue 17) scrolls inside its own box.
# Issue 28: the colours come from the brand's own profile, by role (ground, text, brand, accent), with a quiet neutral set when the profile names none,
# and every text pair is at least 4.5 to 1 whatever the brand; no internal code or long number reaches the reader (parts, cards, fixes, listings and
# files are named in plain Chinese; the codes stay in the page's attributes for the tools); each fact is said in one place; a picture opens in a
# window on the page and closes with its button, Esc or a click outside.

NEUTRAL_COLOURS = {"ground": "#ffffff", "ink": "#1f2328", "brand": "#3a4654", "accent": "#e8dfc8"}
ALERT, ALERT_SOFT = "#a8201a", "#fbe9e7"            # one red, meaning only "this hurts": P0, a losing comparison row, a stage that seriously hurts
_COLOUR_LINE = re.compile(r"主色|辅色|辅助色|品牌色")
_HEX = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9a-fA-F])\s*(?:[（(]([^）)]*)[）)])?")

def _rgb(h: str) -> tuple:
    h = h.lstrip("#")
    h = "".join(c * 2 for c in h) if len(h) == 3 else h
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def _hexc(rgb) -> str:
    return "#" + "".join(f"{round(max(0, min(255, v))):02x}" for v in rgb)

def _mix(a: str, b: str, share: float) -> str:
    """`share` of colour a, the rest b."""
    return _hexc(tuple(x * share + y * (1 - share) for x, y in zip(_rgb(a), _rgb(b))))

def _contrast(a: str, b: str) -> float:
    return ly.contrast_ratio(_rgb(a), _rgb(b))

def _lum(h: str) -> float:
    return ly.luminance(_rgb(h))

def _chroma(h: str) -> int:
    return max(_rgb(h)) - min(_rgb(h))

def _readable(colour: str, ground: str) -> str:
    """The brand colour darkened, a step at a time, until text set in it reads on the ground and on its own pale tint."""
    for _ in range(40):
        if _contrast(colour, ground) >= 5.2 and _contrast(colour, _mix(colour, ground, 0.1)) >= 4.6:
            return colour
        colour = _mix(colour, "#000000", 0.9)
    return colour

def brand_colours(style_text: str) -> dict:
    """Issue 28: the page's colours from the brand profile's style file: every #hex on a line naming the main colours (主色, 品牌色) or the secondary
    ones (辅色), with the note in brackets after it. Roles: the lightest main colour is the ground (white when none is light), the darkest that reads on
    it is the text, the one marked as an accent (点缀) is the accent, and the most saturated of the rest is the brand colour (a main colour first).
    A profile that names no colour gets the quiet neutral set."""
    found = []
    for line in (style_text or "").splitlines():
        role = _COLOUR_LINE.search(line)
        if role:
            found += [("辅" not in role.group(), "#" + m.group(1).lower() if len(m.group(1)) == 6 else _hexc(_rgb(m.group(1))), m.group(2) or "")
                      for m in _HEX.finditer(line)]
    if not found:
        return dict(NEUTRAL_COLOURS)
    main = [h for primary, h, _ in found if primary] or [h for _, h, _ in found]
    accent = next((h for _, h, note in found if "点缀" in note), None)
    ground = max(main, key=_lum)
    ground = ground if _lum(ground) >= 0.8 else "#ffffff"
    inks = [h for h in main if h not in (ground, accent) and _contrast(h, ground) >= 7]
    ink = min(inks, key=_lum) if inks else NEUTRAL_COLOURS["ink"]
    rest = lambda primary: [h for p, h, _ in found if p == primary and h not in (ground, ink, accent)]
    pick = rest(True) or rest(False)
    brand = _readable(max(pick, key=_chroma) if pick else NEUTRAL_COLOURS["brand"], ground)
    return {"ground": ground, "ink": ink, "brand": brand, "accent": accent or NEUTRAL_COLOURS["accent"]}

def _palette_css(c: dict) -> str:
    """The colour roles as CSS custom properties; every pairing the page uses is worked out here so it reads at 4.5 to 1."""
    g, ink, brand, accent = c["ground"], c["ink"], c["brand"], c["accent"]
    facing = _mix(ink, g, 0.04)
    muted = _mix(ink, g, 0.78)
    muted = muted if min(_contrast(muted, facing), _contrast(muted, _mix(brand, g, 0.1))) >= 4.5 else ink
    on_brand = g if _contrast(g, brand) >= 4.5 else "#ffffff"
    on_muted = _mix(on_brand, brand, 0.85)
    on_muted = on_muted if _contrast(on_muted, brand) >= 4.5 else on_brand
    accent_ink = ink if _contrast(ink, accent) >= 4.5 else max(("#ffffff", "#000000"), key=lambda x: _contrast(x, accent))
    roles = {"ground": g, "ink": ink, "brand": brand, "accent": accent, "accent-ink": accent_ink, "brand-soft": _mix(brand, g, 0.1),
             "brand-tint": _mix(brand, g, 0.05), "facing": facing, "rule": _mix(ink, g, 0.2), "hair": _mix(ink, g, 0.1), "muted": muted,
             "on-brand": on_brand, "on-brand-muted": on_muted, "alert": ALERT, "alert-soft": ALERT_SOFT, "alert-line": _mix(ALERT, g, 0.45)}
    return ":root{" + ";".join(f"--{k}:{v}" for k, v in roles.items()) + "}"

ADVICE_CSS = (
    "*{box-sizing:border-box}body{margin:0;font-family:'Noto Sans CJK SC','Source Han Sans SC','PingFang SC','Microsoft YaHei',sans-serif;font-size:15px;"
    "background:var(--ground);color:var(--ink);line-height:1.6;overflow-wrap:anywhere}"
    "::selection{background:var(--brand-soft);color:var(--ink)}a{color:var(--brand);text-underline-offset:2px}:focus-visible{outline:2px solid var(--brand);outline-offset:2px}"
    ".masthead{background:var(--brand);color:var(--on-brand)}.masthead .in,.bar .in,main{max-width:1800px;margin:0 auto}.masthead .in{padding:20px 24px 16px}"
    ".masthead h1{margin:0;font-size:26px;line-height:1.35}.masthead p{margin:6px 0 0;color:var(--on-brand-muted)}.masthead a{color:var(--on-brand);font-weight:bold}"
    "nav.bar{position:sticky;top:0;z-index:5;background:var(--ground);border-bottom:1px solid var(--rule)}"
    ".bar .in{padding:8px 24px;display:flex;gap:6px;overflow-x:auto;white-space:nowrap;scrollbar-width:thin;scrollbar-color:var(--rule) transparent}"
    ".bar a{padding:4px 12px;border-radius:999px;background:var(--brand-soft);color:var(--brand);text-decoration:none;font-size:13px}.bar a:hover{background:var(--brand);color:var(--on-brand)}"
    "main{padding:24px 24px 64px}section{margin:0 0 16px;scroll-margin-top:52px}#mains>h2,#details>h2{margin:0 0 8px;font-size:20px;color:var(--brand)}"
    # the rows to approve
    ".rows,.setup,.deleted,details.fold{background:var(--ground);border:1px solid var(--rule);border-radius:6px}.setup{margin:0 0 8px}.deleted{margin-top:8px}"
    ".rows>.part,.colhead{display:grid;grid-template-columns:9.5rem minmax(0,5fr) minmax(0,7fr)}.rows>.part{border-top:1px solid var(--rule);scroll-margin-top:52px}"
    ".colhead{font-size:13px;font-weight:bold;color:var(--muted)}.colhead>span{padding:8px 24px}.colhead .t{background:var(--facing);border-left:1px solid var(--rule)}"
    ".label{padding:16px 12px 16px 20px}.label h3{margin:0;font-size:20px;line-height:1.4;color:var(--brand)}.label p{margin:6px 0 0;font-size:13px;color:var(--muted)}"
    ".part.changed>.label>h3::after,.part.changed>h3::after,.setup .part.changed summary::after{content:'本轮改过';display:inline-block;margin-left:8px;padding:0 6px;"
    "border-radius:4px;background:var(--accent);color:var(--accent-ink);font-size:12px;font-weight:bold;line-height:1.6;vertical-align:middle}"
    ".mark{display:inline-block;padding:0 8px;border-radius:4px;font-weight:bold}.mk-kept{background:var(--facing);color:var(--ink);box-shadow:inset 0 0 0 1px var(--rule)}"
    ".mk-rewritten{background:var(--brand-soft);color:var(--brand)}.mk-new{background:var(--brand);color:var(--on-brand)}"
    ".layout{margin:0 0 16px}.tradeoff{margin:2px 0 8px;font-size:13px;color:var(--muted)}"
    ".diagram{position:relative;width:100%;max-width:260px;padding-bottom:min(100%,346px);margin:0 0 8px;background:var(--facing);border:1px solid var(--rule)}"
    ".diagram .slot{position:absolute;box-sizing:border-box;overflow:hidden;font-size:11px;line-height:1.2;padding:1px 3px;background:var(--brand-tint);border:1px solid var(--brand);color:var(--ink)}"
    ".diagram .slot.reserved{border-style:dashed;background:transparent}"
    ".diagram .pack{position:absolute;box-sizing:border-box;overflow:hidden;font-size:11px;line-height:1.2;padding:1px 3px;background:var(--accent);border:1px dashed var(--ink);color:var(--accent-ink)}"
    ".follows,.uses,.screens{margin:2px 0 6px;font-size:13px;color:var(--muted)}.said small.point{display:block}.mine{min-width:0}.mine .line{display:block;margin:0}.linenote{display:block;margin-top:6px;font-size:13px;font-weight:normal;color:var(--muted);line-height:1.5}.linenote>span,.linenote>b{display:block}.linenote>b{font-weight:normal;color:var(--muted)}.fpart .theirs-has{display:block;margin:4px 0 0;color:var(--alert)}"
    # issue 36: under each line's name its parts, each on its own row, small and muted; the leader line and our reason are two blocks
    ".fline{margin:8px 0 12px}.fpart{display:block;margin:4px 0 0;font-size:13px;color:var(--muted)}.fpart .src,.fpart .basis{display:block;margin:0 0 4px}"
    ".against-leader{display:block;margin:0}.against-reason{display:block;margin:4px 0 0}.against-reason .why{display:block;margin-top:2px}"
    "ul.pairs{list-style:none;margin:0;padding:0}.pairs li{display:grid;grid-template-columns:7em minmax(0,1fr) minmax(0,1fr);gap:8px 12px;padding:4px 0;border-top:1px solid var(--hair)}"
    ".pairs li.reserved{grid-template-columns:7em minmax(0,1fr)}.pairs .said{font-size:13px;color:var(--muted)}.pairs .said small{display:block}"
    ".leader{padding:8px 0;border-top:1px solid var(--hair)}.leader:first-child{border-top:0}.leader .who small{display:block;font-weight:normal;color:var(--muted)}"
    "ul.judged{list-style:none;margin:4px 0 0;padding:0;font-size:15px}.theirs ul.judged li{display:block;padding:2px 0;border-top:0}.judged small{display:block;color:var(--muted)}"
    ".ours,.theirs{padding:16px 24px;min-width:0}.theirs{background:var(--facing);border-left:1px solid var(--rule)}"
    ".line{margin:0 0 10px;font-size:20px;font-weight:600;line-height:1.5;white-space:pre-wrap}.line:last-child{margin-bottom:0}"
    ".theirs ul,ul.sources{list-style:none;margin:0;padding:0}.theirs li{display:grid;grid-template-columns:8.5em minmax(0,1fr);gap:12px;padding:4px 0;border-top:1px solid var(--hair)}"
    ".theirs li:first-child{border-top:0}.who{font-size:13px;font-weight:bold;color:var(--ink);padding-top:2px}.who>span{display:block}.who>span+span{margin-top:4px}"
    ".who small{display:block;font-weight:normal;color:var(--muted)}"
    ".said{white-space:pre-wrap}.theirs li.none .said,.theirs p.none{font-size:13px;color:var(--muted)}.theirs p.none{margin:0}"
    # folds: closed by default, opened with a click; the marker is drawn, not the browser's triangle
    "summary{display:flex;align-items:center;flex-wrap:wrap;gap:4px 10px;cursor:pointer;list-style:none}summary::-webkit-details-marker{display:none}"
    "summary::before{content:'';flex:none;width:7px;height:7px;margin-right:2px;border-right:2px solid currentColor;border-bottom:2px solid currentColor;transform:rotate(-45deg);transition:transform .15s ease-out}"
    "details[open]>summary::before{transform:rotate(45deg)}summary:hover{background:var(--brand-tint)}"
    "details.more{grid-column:2/-1;border-top:1px dashed var(--rule)}details.more>summary{flex-wrap:nowrap;padding:8px 24px;font-size:13px;color:var(--brand)}"
    "details.more>.fold-body{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:0 48px;padding:4px 24px 20px}"
    ".setup details.more,.deleted details.more{border-top:0}.setup details.more>.fold-body,.deleted details.more>.fold-body{display:block}"
    ".fold-notes{grid-column:1/-1;margin-top:12px;padding-top:10px;border-top:1px dashed var(--rule)}"
    "details.fold>summary{padding:12px 20px;border-radius:6px}details.fold[open]>summary{border-radius:6px 6px 0 0;border-bottom:1px solid var(--rule)}"
    "details.fold>summary h2{margin:0;font-size:20px;color:var(--brand)}details.fold>summary .hint{font-size:13px;color:var(--muted)}"
    "details.fold>.fold-body{padding:8px 20px 20px}#questions>details>summary{background:var(--brand-soft)}#blockers>details>summary{background:var(--facing)}"
    # parts inside the folds: full-width rows, the heading on the left and the labelled lines beside it
    ".fold .part,.more .part{display:grid;grid-template-columns:minmax(9rem,15rem) minmax(0,1fr);gap:2px 24px;padding:10px 0;border-top:1px solid var(--hair)}"
    ".part>h3{grid-column:1;margin:0;font-size:15px;line-height:1.5}.fold .part>:not(h3),.more .part>:not(h3){grid-column:2}"
    "h3.group,h4.group{margin:16px 0 4px;font-size:15px;color:var(--ink);display:flex;gap:8px;align-items:center}h4.group{margin-top:0;font-size:13px;color:var(--muted)}"
    "dl{margin:0}.lead,.notes{display:grid;grid-template-columns:7.5em minmax(0,1fr);gap:2px 12px}dt{font-size:13px;font-weight:bold;color:var(--muted)}dd{margin:0;white-space:pre-wrap}"
    ".notes dd{font-size:13px}.fold-body p,.fold-body li,.fold-body dd{max-width:45em}.fold-body .theirs li,.fold-body ul.sources li,.vs li{max-width:none}"
    ".copyline{margin:10px 0 2px;font-weight:bold}.copyline small{display:block;font-weight:normal;font-size:13px;color:var(--muted)}"
    ".quotes{margin:2px 0 8px;font-size:13px;white-space:pre-wrap}.quotes .rank{display:block;font-weight:bold;color:var(--muted)}"       # issue 22: the source's own words
    ".quotes .quote{display:block;margin-top:2px}.quotes small{display:block;font-size:13px;color:var(--muted)}"
    "ul.lnotes{list-style:none;margin:2px 0 8px;padding:0;font-size:13px}ul.lnotes li{margin:2px 0}ul.lnotes b{font-weight:bold}"
    "ul.sources{display:grid;grid-template-columns:repeat(auto-fill,minmax(12rem,1fr));gap:12px 16px}ul.sources li{padding:8px 0 0;border-top:1px solid var(--hair);min-width:0}"
    "ul.sources .who{display:block}ul.sources small{display:block;font-size:13px;color:var(--muted)}"
    # the folded sections' own blocks
    ".sentence{font-size:20px;font-weight:bold;line-height:1.5}.rec{color:var(--brand);background:var(--brand-soft);padding:0 6px;border-radius:4px}"
    ".cell.g-seriously_hurts .part{border-top:3px solid var(--alert)}.cell.g-clear_problem .part{border-top:3px solid var(--alert-line)}"
    ".lv{padding:1px 10px;border-radius:999px;font-size:13px;font-weight:bold}.l-P0 .lv{background:var(--alert);color:#fff}"
    ".l-P1 .lv,.l-P2 .lv{background:var(--facing);color:var(--ink);box-shadow:inset 0 0 0 1px var(--rule)}.lvword{font-size:13px;color:var(--muted);font-weight:normal}"
    ".call{margin:0 0 8px;padding:6px 0;border-top:1px solid var(--hair)}.internal{font-weight:bold}.coverage{font-size:13px;color:var(--muted)}"
    ".scrollbox{overflow-x:auto;border:1px solid var(--rule);border-radius:4px;scrollbar-color:var(--rule) transparent}.swipe{display:none;font-size:13px;color:var(--muted)}"
    "table.vs{border-collapse:collapse;width:100%;min-width:720px}.vs th,.vs td{border:1px solid var(--rule);padding:8px 10px;vertical-align:top;text-align:left;min-width:150px;font-size:13px}"
    ".vs thead th{background:var(--brand-soft);color:var(--brand)}.vs thead th small{display:block;font-weight:normal;color:var(--muted)}"
    ".vs th.point{min-width:130px;position:sticky;left:0;background:var(--facing);color:var(--ink)}.vs thead th.point{background:var(--brand-soft);color:var(--brand)}"
    ".vs td.ours{background:var(--brand-tint)}.vs thead th.ours{background:var(--brand);color:var(--on-brand)}"
    ".vs small{display:block;font-weight:normal;color:var(--muted)}.vs .none{color:var(--muted)}"
    ".verdict{display:inline-block;margin:4px 0;padding:1px 10px;border-radius:999px;font-size:13px;font-weight:bold}.v-win{background:var(--brand-soft);color:var(--brand)}"
    ".v-level{background:var(--facing);color:var(--ink);box-shadow:inset 0 0 0 1px var(--rule)}.v-lose{background:var(--alert-soft);color:var(--alert)}"
    ".evidence{display:flex;flex-wrap:wrap;gap:8px;margin-top:4px}a.ev{display:flex;flex-direction:column;align-items:flex-start;gap:2px;font-size:13px;max-width:100%}"
    "img.thumb{width:72px;height:72px;object-fit:cover;border-radius:4px;border:1px solid var(--rule)}"
    # issue 28: a picture opens in a window on the page
    "dialog.viewer{padding:0;border:0;border-radius:8px;max-width:min(94vw,1000px);max-height:94vh;background:var(--ground);color:var(--ink);box-shadow:0 12px 40px rgba(0,0,0,.35)}"
    "dialog.viewer::backdrop{background:rgba(0,0,0,.62)}.viewer figure{margin:0;padding:12px;display:flex;flex-direction:column;gap:8px}"
    ".viewer img{display:block;max-width:100%;max-height:calc(94vh - 84px);margin:0 auto;object-fit:contain}"
    ".viewer figcaption{display:flex;justify-content:space-between;align-items:center;gap:12px;font-size:13px}"
    ".viewer button{font:inherit;font-weight:bold;padding:4px 16px;border-radius:999px;border:0;background:var(--brand);color:var(--on-brand);cursor:pointer}"
    "@media(max-width:720px){main{padding:12px 8px 48px}.masthead .in{padding:16px}.masthead h1{font-size:20px}.bar .in{padding:8px}"
    ".rows>.part,.colhead{grid-template-columns:minmax(0,1fr)}.colhead>span{padding:6px 16px}.colhead>span:first-child{display:none}.colhead .t{border-left:0}"
    ".label{padding:12px 16px 0}.ours,.theirs{padding:12px 16px}.theirs{border-left:0;border-top:1px solid var(--rule)}.line{font-size:18px}.theirs li{grid-template-columns:6em minmax(0,1fr);gap:8px}"
    "details.more{grid-column:1}details.more>summary{padding:8px 16px}details.more>.fold-body{grid-template-columns:minmax(0,1fr);padding:4px 16px 16px}"
    "details.fold>summary{padding:10px 12px}details.fold>.fold-body{padding:8px 12px 16px}"
    ".fold .part,.more .part{grid-template-columns:minmax(0,1fr)}.fold .part>:not(h3),.more .part>:not(h3){grid-column:1}.lead,.notes{grid-template-columns:minmax(0,1fr);gap:0}dd{margin-bottom:4px}"
    "table.vs{min-width:560px}.vs th,.vs td{min-width:130px}.vs th.point{min-width:96px}.swipe{display:block}}"
    # issue 40 (replacing issues 37 and 39): every row scrolls with the page; nothing in the row grid sticks or has a scroll of its own
    "@media(prefers-reduced-motion:reduce){summary::before{transition:none}}")
# a link to a folded section (the questions link at the top, the section bar) opens its fold; the page works without it, one click per fold
OPEN_LINKED = ("<script>function o(){var t=location.hash&&document.getElementById(decodeURIComponent(location.hash.slice(1)));"
               "var d=t&&t.querySelector(':scope>details');if(d)d.open=true}addEventListener('hashchange',o);o()</script>")
# issue 28: an image link opens in the window below instead of leaving the page; without the script (or the dialog element) the link opens as before
VIEWER = ("<dialog class='viewer' id='viewer' aria-label='查看图片'><figure><img alt=''><figcaption><span></span>"
          "<button type='button'>关闭</button></figcaption></figure></dialog>"
          "<script>(function(){var v=document.getElementById('viewer');if(!v||!v.showModal)return;var i=v.querySelector('img'),c=v.querySelector('figcaption span');"
          "document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[data-image]');if(!a)return;e.preventDefault();"
          "var t=a.getAttribute('data-image')||a.textContent.trim();i.setAttribute('src',a.getAttribute('href'));i.alt=t;c.textContent=t;v.showModal()});"
          "v.addEventListener('click',function(e){if(e.target===v)v.close()});v.querySelector('button').addEventListener('click',function(){v.close()})})()</script>")
VERDICT_ZH = {"keep": "保留", "move_up": "上移", "move_down": "下移", "redo": "重做", "delete": "删除"}
MARK_ZH = {"kept": "保留", "rewritten": "改写", "new": "新增"}
GRADE_ZH = {"excellent": "优秀", "good": "良好", "clear_problem": "有明显问题", "seriously_hurts": "严重拖累转化"}
CARD_ZH = common.CARD_ZH
# every code the advice file carries is shown in Chinese; an unknown value (a role taken from a competitor case, say) is shown as written
ROLE_ZH = tmall_advice.ROLES                       # issue 30 and 25: one fixed list of jobs, each with its Chinese name, so no raw code reaches the page
QUADRANT_ZH = {"exclusive": "独家", "common": "共有", "weakness": "弱项", "blank": "空白"}
CONFIDENCE_ZH = {"high": "高", "medium": "中", "low": "低"}
KIND_ZH = common.KIND_ZH
TIER_ZH = {"headline": "标题", "needed": "必要", "extra": "多余"}
ASSET_ZH = {"ready": "已有", "crop_reuse": "裁切复用", "shoot_required": "需要实拍", "ai_generatable": "可用 AI 生成", "blocked": "缺素材"}
TYPE_ZH = {"standard": "标准品", "semi-standard": "半标准品", "non-standard": "非标准品"}
ANGLE_ZH = {"front": "正面", "back": "背面", "side": "侧面", "top": "顶部", "open": "打开"}
PLACEMENT_ZH = {"unplaced": "暂未放置"}
NOTE_LABEL = "备注，不上图"          # issue 33: opens every per-line note, which is never copy for the image
SLOT_ZH = tmall_advice.SLOT_ROLES                     # issue 30: the roles a slot takes
# the skill's own words for the method's parts: no label, heading or wording taken from the licensed packs (step 3 audit pass 1)
QUESTION_ZH = {"what_is_it": "是什么产品", "whats_it_to_me": "对买家有什么用", "why_you": "凭什么选这款", "is_it_true": "怎么证明", "what_after": "用后的变化"}
GAP_ZH = {"learn": "借鉴", "counter": "反击", "avoid": "回避", "test": "试验"}
BLOCKER_ZH = {"wrong_fact": "事实错误", "ad_law": "广告法提示", "platform_rule": "平台规则提示"}
CHAIN_ZH = {"first_screen": "首屏", "need": "让买家想要", "selling_point": "讲清卖点", "trust": "打消顾虑", "close": "促成下单"}
COMPARE_ZH = {"win": "我们占优", "level": "持平", "lose": "我们落后"}
LEVEL_ZH = {"P0": "最先改", "P1": "其次", "P2": "有空再改"}
RANK_ZH = {"brand": "第一等：品牌自己的资料", "competitor": "第二等：竞品的原话", "reference": "第三等：仅供参考（不能做来源）"}      # issue 22: the three ranks of a source
IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp", ".gif")

# issue 28: the codes the advice file's own prose uses, replaced by plain names when shown (never in our lines or the leaders' words, shown as written)
_PART_CODE = re.compile(r"(?:(问题|卖点卡|卖点|卡|修改|合规提示|部件)\s*)?(?<![A-Za-z0-9素])(?<!itamin )([MDKXRQS]\d+)(?:\.(\d+))?(?![0-9A-Za-z])")      # 维生素D3, vitamin D3
_FACT_LIST = r"F\d{1,3}(?:\s*note)?(?:\s*[、,，和]\s*F\d{1,3}(?:\s*note)?)*"
_FACTS = re.compile(rf"[（(]\s*(?:事实\s*)?(?<![A-Za-z0-9]){_FACT_LIST}\s*[）)]|(?:事实(?:编号)?\s*)?(?<![A-Za-z0-9]){_FACT_LIST}(?![0-9A-Za-z])")
_FILE_CODE = re.compile(r"\s*CX-[0-9a-fA-F]{4,}")
_CAPTURE = re.compile(r"_(main|detail)_(\d+)\.\w+$")
_CAPTURE_WORD = re.compile(r"(?<![A-Za-z0-9])(main|detail)_(\d+)(?:\.(?:jpe?g|png|webp|gif))?")      # issue 37: a capture file named inside a writer's sentence
_CAPTURE_LEFT = re.compile(r"(?<![A-Za-z0-9])(main|detail)_[A-Za-z0-9*?#-]*")                      # a file pattern left over (main_NN, detail_*): the kind alone

def _capture_name(kind: str, n: int) -> str:
    """The plain name of a capture file by its position: the capture numbers from 0, the page from 1 (issue 28's evidence links, issue 37's reasons)."""
    return f"主图{n + 1}" if kind == "main" else f"详情第{n + 1}张"

def _capture_plain(text: str) -> str:
    """Issue 37: no capture file name or file pattern reaches the reader; each is shown as the plain name evidence links already use."""
    text = _CAPTURE_WORD.sub(lambda m: _capture_name(m.group(1), int(m.group(2))), text)
    return _CAPTURE_LEFT.sub(lambda m: "主图" if m.group(1) == "main" else "详情图", text)

class _Names:
    """What the page calls each thing the advice file names by code: 主图N, 详情第N屏, 现有第N屏 by position, a card, fix, compliance note or question by
    its own words, and a listing by its brand (with 第N款 only where one brand has several listings). Fact numbers and knowledge-base file codes point
    into files the reader never opens, so they are left out of what is shown."""
    def __init__(self, a: dict):
        a = a if isinstance(a, dict) else {}
        listed = lambda key: [p for p in a.get(key) or [] if isinstance(p, dict)]
        self.parts = {p.get("id"): f"主图{n}" for n, p in enumerate(listed("main_images"), 1)}
        self.parts.update({p.get("id"): f"详情第{n}屏" for n, p in enumerate(listed("detail_screens"), 1)})
        self.named = {**self.parts, **{p.get("id"): f"现有第{n}屏" for n, p in enumerate(listed("current_screens"), 1)}}
        for key, kind, field in (("cards", "卖点", "point"), ("fixes", "修改", "location"), ("blockers", "合规提示", "where"), ("questions", "问题", "text")):
            self.named.update({p.get("id"): f"{kind}「{p.get(field)}」" for p in listed(key) if p.get("id")})
        brands: dict = {}
        for brand, item in self._pairs(a):
            brands.setdefault(str(item), str(brand))
        per_brand: dict = {}
        for item, brand in brands.items():
            per_brand.setdefault(brand, []).append(item)
        self.brand = brands
        self.ordinal = {item: (f"第{per_brand[b].index(item) + 1}款" if len(per_brand[b]) > 1 else "") for item, b in brands.items()}
        self._items = re.compile(r"(?<!\d)(" + "|".join(sorted(map(re.escape, brands), key=len, reverse=True)) + r")(?!\d)") if brands else None

    @staticmethod
    def _pairs(x):
        """(brand, item id) for the comparison's listings first, then every pointer or leader entry anywhere in the file, in order."""
        for l in ((x.get("comparison") or {}).get("listings") or []) if isinstance(x, dict) else []:
            if isinstance(l, dict) and l.get("brand") and l.get("item_id"):
                yield l["brand"], l["item_id"]
        stack = [x]
        while stack:
            y = stack.pop(0)
            if isinstance(y, dict):
                if y.get("brand") and y.get("item_id"):
                    yield y["brand"], y["item_id"]
                stack += list(y.values())
            elif isinstance(y, list):
                stack += y

    def label(self, item) -> str:
        item = str(item)
        return f"{self.brand.get(item, item)} {self.ordinal.get(item, '')}".strip()

    def _code(self, m) -> str:
        prefix, code, line = m.group(1), m.group(2), m.group(3)
        if code not in self.named:                # a screen or image an earlier draft had: its old code means nothing to the reader
            return {"D": "已删去的一屏", "M": "已删去的一张主图"}.get(code[0], m.group(0))
        return self.named[code] + (f"第{line}句" if line and code in self.parts else "")       # the plain name says what it is, so a 卡 or 问题 before the code goes

    def plain(self, text) -> str:
        s = "" if text is None else str(text)
        for item, brand in self.brand.items():
            s = s.replace(f"{brand}（{item}）", self.label(item)).replace(f"{brand} {item}", self.label(item))
        if self._items:
            s = self._items.sub(lambda m: self.label(m.group(1)), s)
        s = _FILE_CODE.sub("", _FACTS.sub("", s))
        s = _PART_CODE.sub(self._code, s)
        s = re.sub(r"[（(]\s*[）)]", "", s)
        s = re.sub(r"([；，、])\s*(?=[；，、）)])", "", s)
        s = re.sub(r"([（(])\s*[；，、]\s*", r"\1", s)
        return re.sub(r"^\s*[；，、]\s*", "", s)

_N = [_Names({})]                 # the names of the advice file the page is being built from; set by build_advice

def _plain(x) -> str:
    return _N[0].plain(x)

class _Raw(str):
    """Text that is already markup; everything else is escaped."""

def _e(x) -> str:
    """Escaped as written: attributes, and the words shown exactly as the file has them (our lines, the leaders' words, quotes)."""
    return html.escape("" if x is None else str(x))

def _t(x) -> str:
    """Escaped prose with its codes named in plain Chinese (issue 28)."""
    return html.escape(_plain(x))

def _dl(rows, cls="lead") -> str:
    """Labelled lines; `lead` lines explain the words being approved, `notes` lines are the production notes that follow, quieter."""
    shown = [(k, v) for k, v in rows if v not in (None, "", [], {})]
    return f"<dl class='{cls}'>" + "".join(f"<dt>{_e(k)}</dt><dd>{v if isinstance(v, _Raw) else _t(v)}</dd>" for k, v in shown) + "</dl>" if shown else ""

def _part(pid, title, rows, notes=(), head=None) -> str:
    """A part inside a fold. `head` is its heading when the part is named by a code (the code stays in data-part for the tools, never shown)."""
    heading = _t(head) if head is not None else f"{_t(pid)}　{_t(title)}"
    return f"<div class='part' data-part='{_e(pid)}'><h3>{heading}</h3>{_dl(rows)}{_dl(notes, 'notes')}</div>"

def _fold(summary: str, body: str, cls: str = "more") -> str:
    """Issue 27: closed until the owner clicks it."""
    return f"<details class='{cls}'><summary>{summary}</summary><div class='fold-body'>{body}</div></details>"

def _grid(cls, cells) -> str:
    return f"<div class='{cls}'>{cells}</div>" if cells else ""

class _NoteList(list):
    """The advisory notes of a part, to be shown by `_row`, which shows each warning once in the whole fold (issue 36)."""

def _note_items(notes, seen=None) -> str:
    """Each advisory note (issue 18) as one line: what it touches, where the rule comes from, and the safer wording. Advice, never a stop. A warning already
    shown (in `seen`, the fold's own list) is not shown again (issue 36)."""
    seen = set() if seen is None else seen
    out = []
    for n in notes or []:
        item = f"<li><b>提示：</b>{_t(n.get('rule'))}（来源：{_t(n.get('source'))}）　更稳的写法：{_t(n.get('safer'))}</li>"
        if item not in seen:
            seen.add(item); out.append(item)
    return "".join(out)

def _notes_block(notes, seen=None) -> _Raw:
    items = _note_items(notes, seen)
    return _Raw(f"<ul class='lnotes'>{items}</ul>" if items else "")

PLAIN_SOURCE = "知识库里的一份资料"           # a knowledge-base file with no readable title: named in plain words, never by its path (issue 36)
_HEADING = re.compile(r"(?m)^#{1,6}[ \t]+(\S.*?)[ \t#]*$")

def source_name(ref, evidence: dict):
    """Issue 36: a readable name for the knowledge-base file a quote cites: the catalog's "what it is" for it, else the file's first heading; None when it has neither."""
    ref = str(ref or "")
    rel = evidence["paths"].get(ref) or ref
    name = (evidence.get("titles") or {}).get(ref) or (evidence.get("titles") or {}).get(rel)
    if name or not evidence.get("brand_dir") or Path(rel).is_absolute() or ".." in Path(rel).parts:
        return name
    for candidate in (Path(evidence["brand_dir"]) / rel, Path(evidence["brand_dir"]) / "_text" / f"{rel}.md"):
        try:
            found = _HEADING.search(candidate.read_text(encoding="utf-8")[:4000]) if candidate.is_file() else None
        except (OSError, UnicodeDecodeError):
            continue
        if found:
            return found.group(1)
    return None

def _quotes(item: dict, attr: str, key, skip=frozenset()) -> str:
    """Issue 22: the source's own words and their rank, beside the line or card they back. The quotes of one source stand together and the source is named
    once beneath them: a listing by its brand, a file by its readable title (issue 36, never its path). `skip` holds the quotes already shown on a row, so a
    card does not say them a second time (issue 28)."""
    quotes = [q for q in item.get("source_quote") or [] if isinstance(q, dict) and q.get("text") not in skip]
    rank = item.get("source_rank")
    if not quotes and not rank:
        return ""
    groups: dict = {}
    for q in quotes:
        name = f"竞品 {_N[0].label(q['leader'])}" if q.get("leader") else (q.get("source_name") or PLAIN_SOURCE)
        groups.setdefault(name, []).append(q)
    code = lambda qs: " ".join(dict.fromkeys(str(q["ref"]) for q in qs if q.get("ref")))      # the reference stays in the attribute for the tools, as every code does (issue 28); it is never shown
    body = "".join(f"<span class='src' data-ref='{_e(code(qs))}'>" + "".join(f"<span class='quote'>「{_e(q.get('text'))}」</span>" for q in qs)
                   + f"<small>引自 {_e(name)}</small></span>" for name, qs in groups.items())
    return f"<div class='quotes' {attr}='{_e(key)}' data-source-rank='{_e(rank)}'><span class='rank'>来源等级：{_e(RANK_ZH.get(rank, rank))}</span>{body}</div>"

def _against(ln: dict) -> str:
    """Issue 29 addendum, issue 36: the leader line a line is measured against and, in a block of its own below it, our reason (the review's verdict and reason, and the
    text of why a smaller number still favours us); what the leader line gives the buyer that ours does not is a third block. One part of the fold."""
    ag, rv = ln.get("against"), ln.get("review") or {}
    if not isinstance(ag, dict):
        return ""
    verdict = ("不弱于" if rv.get("at_least_as_strong") else "弱于") if "at_least_as_strong" in rv else "未复核"
    lacks = [t for t in rv.get("theirs_has") or [] if isinstance(t, str) and t.strip()]      # issue 31: what the leader line gives the buyer that ours does not
    more = f"<p class='theirs-has'>对方有、我们没有：{_e('；'.join(lacks))}</p>" if lacks else ""
    why = f"<small class='why'>数字比领先者小，仍占优的原因：{_t(ln['why_still_favours'])}</small>" if ln.get("why_still_favours") else ""
    reason = f"：{_t(rv.get('reason'))}" if rv.get("reason") else ""
    return (f"<div class='fpart' data-fpart='review' data-against='{_e(ln.get('id'))}'><p class='against-leader'><span class='who'>对照 {_e(_N[0].label(ag.get('item_id')))}</span>"
            f" {_e(ag.get('text'))}</p><p class='against-reason'>我们的句子{verdict}它{reason}{why}</p>{more}</div>")

def _copy_lines(part: dict, cards, seen=None) -> _Raw:
    """Each of our lines, by its place (第N句) alone, then at most three short parts, each on its own row (issue 36): where the words came from (the quotes with
    the source named once, and the worked basis), the leader line it was held to and then our reason, and the warnings still open, each once. The line's slot, kind,
    tier and card are not shown: the layout above shows the slot and the line (issue 27, 28)."""
    seen = set() if seen is None else seen
    def one(n, ln):
        head = f"<div class='fline' data-fold-line='{_e(ln.get('id'))}'><p class='copyline'>第{n}句</p>"
        if tmall_advice._reserved(part, ln):
            return head + "<div class='fpart' data-fpart='reserved'>预留位（先占住位置，没有定下的价格或活动，不写字）</div></div>"
        basis = (ln.get("worked") or {}).get("basis")
        quotes = _quotes(ln, "data-quotes", ln.get("id"))
        said = ln.get("source") if isinstance(ln.get("source"), str) and ln["source"].strip() else None          # the writer's own words on where a number comes from: part of the source
        source = (f"<div class='fpart' data-fpart='source'>{quotes}" + (f"<span class='basis'>来源说明：{_t(said)}</span>" if said else "")
                  + (f"<span class='basis'>算法：{_t(basis)}</span>" if basis else "") + "</div>") if quotes or basis or said else ""
        review = _against(ln)
        if not review and ln.get("why_still_favours"):
            review = f"<div class='fpart' data-fpart='review'><p class='against-reason'>数字比领先者小，仍占优的原因：{_t(ln['why_still_favours'])}</p></div>"
        notes = _notes_block(ln.get("notes"), seen)
        return head + source + review + (f"<div class='fpart' data-fpart='warnings'>{notes}</div>" if notes else "") + "</div>"
    return _Raw("".join(one(n, ln) for n, ln in enumerate(part.get("copy", []), 1)))

def _text_of(entry) -> str:
    return str(entry.get("text") or "")

def _diagram(pid: str, lay: dict) -> str:
    """One layout as a slot diagram (issue 30): a frame the shape of the image, each slot a labelled box at its place and size (fractions of the image)."""
    boxes = "".join(f"<span class='slot{' reserved' if x.get('reserved') else ''}' data-slot='{_e(x.get('id'))}' "
                    f"style='left:{x['box'][0] * 100:.1f}%;top:{x['box'][1] * 100:.1f}%;width:{x['box'][2] * 100:.1f}%;height:{x['box'][3] * 100:.1f}%'>"
                    f"{_e(x.get('id'))} {_e(SLOT_ZH.get(x.get('role'), x.get('role')))}</span>"
                    for x in lay.get("slots") or [] if isinstance(x, dict) and tmall_advice._box_ok(x.get("box")))
    pack = lay.get("pack")                       # issue 31: where the pack sits, so no slot is drawn over it
    if tmall_advice._box_ok(pack):
        boxes += (f"<span class='pack' data-pack='{_e(pid)}-{_e(lay.get('id'))}' style='left:{pack[0] * 100:.1f}%;top:{pack[1] * 100:.1f}%;"
                  f"width:{pack[2] * 100:.1f}%;height:{pack[3] * 100:.1f}%'>包装</span>")
    return f"<div class='diagram' data-diagram='{_e(pid)}-{_e(lay.get('id'))}' role='img' aria-label='版面 {_e(lay.get('id'))} 的槽位图'>{boxes}</div>"

def _follows(pid: str, lay: dict) -> str:
    """Issue 31: the leader whose image arrangement a layout follows, with the line saying how, under the layout's heading."""
    arr = lay.get("arrangement")
    if not isinstance(arr, dict):
        return ""
    return f"<p class='follows' data-arrangement='{_e(pid)}-{_e(lay.get('id'))}'>版面参照：{_e(_N[0].label(arr.get('item_id')))}　{_t(arr.get('how'))}</p>"

def _uses(pid: str, layouts) -> str:
    """Issue 31: the recorded strengths of other leaders each layout takes, in the leaders' column beside what each leader's image does."""
    out = ""
    for lay in layouts or []:
        uses = lay.get("uses") if isinstance(lay, dict) else None
        if isinstance(uses, list) and uses:
            out += (f"<div class='uses' data-uses='{_e(pid)}-{_e(lay.get('id'))}'>版面{_e(lay.get('id'))}用了其他领先者的长处：" +
                    "；".join(f"{_e(_N[0].label(u.get('item_id')))}「{_e(u.get('text'))}」" for u in uses if isinstance(u, dict)) + "</div>")
    return out

def _line_note(ln) -> str:
    """Issue 33: what our line says, what it sells and what the buyer gets, set apart from the line as one small muted note that says it does not go on the image.
    Nothing here is copy for the image; the line's own element holds only the words that do."""
    if not ln:
        return ""
    rows = [(label, text) for label, text in (("说的是", tmall_advice.point_name(ln["point"]) if ln.get("point") else None),
                                               ("卖给买家", ln.get("sells") if tmall_advice._text(ln.get("sells")) else None),
                                               ("买家得到", ln.get("gets") if tmall_advice._text(ln.get("gets")) else None)) if text]
    if not rows:
        return ""
    return (f"<span class='linenote' data-line-note='{_e(ln.get('slot'))}'><b>{NOTE_LABEL}</b>"
            + "".join(f"<span>{label}：{_e(text)}</span>" for label, text in rows) + "</span>")

def _ours(part: dict) -> str:
    """Issue 30: each layout of the position (one, or two or three variations) as a slot diagram with its trade-off, then slot by slot: our line beside the leader
    line its slot takes. A reserved slot is shown as a slot, never as words."""
    out = []
    for lay in part.get("layouts") or []:
        if not isinstance(lay, dict):
            continue
        by_slot = {ln.get("slot"): ln for ln in part.get("copy", []) if ln.get("layout") == lay.get("id")}
        pairs = []
        for x in lay.get("slots") or []:
            ln, name = by_slot.get(x.get("id")), SLOT_ZH.get(x.get("role"), x.get("role"))
            if x.get("reserved"):
                pairs.append(f"<li class='reserved' data-reserved='{_e(x.get('id'))}'><span class='who'>{_e(name)}</span><span class='line'>预留位（不写字）</span></li>")
                continue
            found = tmall_advice._taken(part, ln) if ln else None
            theirs_point = f" 说的是：{_e(tmall_advice.point_name(found[1].get('point')))}" if found and found[1].get("point") else ""
            sells = lambda who: f"<small class='sells'>卖给买家：{_e(who['sells'])}</small>" if who and tmall_advice._text(who.get("sells")) else ""      # issue 31 gap 7
            theirs = (f"<span class='said'><small>{_e(_N[0].label(found[0].get('item_id')))}{theirs_point}</small> {_e(found[1]['text'])}{sells(found[1])}</span>" if found else
                      f"<span class='said none'>没有领先者讲这一点：{_t(x.get('no_leader_has'))}</span>" if x.get("no_leader_has") else "<span class='said none'>没有对应的领先者字</span>")
            mine = f"<div class='mine'><span class='line'>{_e(ln.get('text') if ln else '')}</span>{_line_note(ln)}</div>"
            pairs.append(f"<li data-slot='{_e(x.get('id'))}'><span class='who'>{_e(name)}<small>{_e(x.get('id'))}，最多 {_e(x.get('budget'))} 字</small></span>"
                         f"{mine}{theirs}</li>")
        trade = f"<p class='tradeoff'>取舍：{_t(lay.get('trade_off'))}</p>" if lay.get("trade_off") else ""
        title = f"版面 {_e(lay.get('id'))}" if len(part.get("layouts") or []) > 1 else "版面"
        out.append(f"<div class='layout' data-layout='{_e(part.get('id'))}' data-layout-id='{_e(lay.get('id'))}'><h4 class='group'>{title}</h4>{trade}"
                   f"{_follows(part.get('id'), lay)}{_diagram(part.get('id'), lay)}<ul class='pairs'>{''.join(pairs)}</ul></div>")
    return "<div class='ours'>" + "".join(out) + "</div>"

def _who(e) -> str:
    item = str(e.get("item_id"))
    nth = _N[0].ordinal.get(item, "")
    return f"<span>{_e(e.get('brand'))}" + (f"<small>{_e(nth)}</small>" if nth else "") + "</span>"

def _absence(pid, reason) -> str:
    """Issue 37: a leader with no image at a main-image position says so by the position's own number and nothing more (the writer's reason there is about files
    and counts); on a detail screen it says so, then gives the reason with any capture file named plainly."""
    name = _N[0].parts.get(pid, "")
    if name.startswith("主图"):
        return _e(f"这一家没有{name}")
    return "这一家详情里没有这一屏：" + html.escape(_capture_plain(_plain(reason)))

def _theirs(pid, entries, layouts=()) -> str:
    """Issue 30: what each leader's image at this position does: its picture, its job and what works and what does not, with the reason. Not every leader's
    words beside ours: the words of the slot a slot takes sit beside our line in the layout. A listing whose words were not recorded, or that has no such image,
    is named, never dropped; a screen no leader has says so with its reason (issue 28). Their evidence links sit in the fold."""
    gone = [e for e in entries if isinstance(e, dict) and e.get("no_leader")]
    entries = [e for e in entries if isinstance(e, dict) and not e.get("no_leader")]
    if gone:
        return f"<div class='theirs' data-leaders='{_e(pid)}'><p class='none'>没有领先者做这一步：{_t(gone[0].get('reason'))}</p></div>"
    cards, quiet = [], []
    screens = "、".join(f"{_e(_N[0].label(e.get('item_id')))} 第{e['screen']}屏" for e in entries if isinstance(e.get("screen"), int) and not isinstance(e.get("screen"), bool))
    screens = f"<div class='screens' data-screens='{_e(pid)}'>对照领先者的屏（只数内容屏）：{screens}</div>" if screens else ""
    for e in entries:
        if tmall_advice._leader_slots(e):
            judged = lambda key, mark: "".join(f"<li class='{key}'><b>{mark}</b>{_e(j.get('text'))}<small>{_e(j.get('reason'))}</small></li>"
                                               for j in e.get(key) or [] if isinstance(j, dict))
            cards.append(f"<div class='leader' data-listing='{_e(e.get('item_id'))}'><div class='who'>{_who(e)}<small>{_e(ROLE_ZH.get(e.get('job'), e.get('job')))}</small></div>"
                         f"{_evidence([e], brand=False)}<ul class='judged'>{judged('goods', '好：')}{judged('bads', '不好：')}</ul></div>")
        elif "none_here" in e:
            quiet.append(f"<li class='none' data-listing='{_e(e.get('item_id'))}'><span class='who'>{_e(_N[0].label(e.get('item_id')))}</span><span class='said'>{_absence(pid, e.get('none_here'))}</span></li>")
        else:
            quiet.append(f"<li class='none' data-leader-text='not_recorded' data-listing='{_e(e.get('item_id'))}'><span class='who'>{_e(_N[0].label(e.get('item_id')))}</span>"
                         "<span class='said'>未记录：竞品读取记录里没有这个位置上的字</span></li>")
    return f"<div class='theirs' data-leaders='{_e(pid)}'>{screens}{_uses(pid, layouts)}{''.join(cards)}<ul>{''.join(quiet)}</ul></div>"

def _leader_sources(entries) -> str:
    """Where each leader analysis comes from: the kind of line, which slots it is made of (issue 30) and the picture or file it was read from. The words are in the
    layout above beside our lines, so only the slot roles are named here (issue 28), each once with its count where it is more than one (issue 36: "价格或促销条 ×8")."""
    def one(e):
        counts: dict = {}
        for x in tmall_advice._leader_slots(e):
            counts[x["role"]] = counts.get(x["role"], 0) + 1
        roles = "、".join(SLOT_ZH[r] + (f" ×{n}" if n > 1 else "") for r, n in counts.items())
        about = f"{KIND_ZH.get(e.get('kind'), e.get('kind'))}" + (f"；{roles}" if roles else "")
        picture = "" if tmall_advice._leader_slots(e) else _evidence([e], brand=False)          # a recorded image's picture is shown with its analysis above, once
        return f"<li><span class='who'>{_e(_N[0].label(e.get('item_id')))}</span><small class='blocks'>{_e(about)}</small>{picture}</li>"
    entries = [e for e in entries if isinstance(e, dict) and e.get("ref")]
    return f"<h4 class='group'>领先者的出处</h4><ul class='sources'>{''.join(one(e) for e in entries)}</ul>" if entries else ""

def _row(part: dict, label: str, why: list, extra: str, production: list, cards: dict) -> str:
    """Issue 27 and 30: one full-width row for one main image or detail screen: its name, its layouts (slot diagram, trade-off, our line beside the leader line each
    slot takes), what each leader's image does there with its goods and bads; what explains them is folded underneath."""
    copy, leaders = part.get("copy", []), part.get("leaders") or []
    hints = sum(len(ln.get("notes") or []) for ln in copy) + len(part.get("notes") or [])
    seen: set = set()                              # issue 36: a warning is shown once in the whole fold, the part's own first
    why = [(k, _notes_block(v, seen) if isinstance(v, _NoteList) else v) for k, v in why]
    body = (f"<div class='fold-ours'>{_dl(why)}{_copy_lines(part, cards, seen)}</div><div class='fold-theirs'>{_leader_sources(leaders)}{extra}</div>"
            f"<div class='fold-notes'>{_dl(production, 'notes')}</div>")
    return (f"<div class='part' data-part='{_e(part['id'])}'><div class='label'>{label}</div>{_ours(part)}{_theirs(part['id'], leaders, part.get('layouts'))}"
            + _fold("展开：来源和制作说明" + (f"，{hints} 条提示" if hints else ""), body) + "</div>")

def _main_row(m: dict, n: int, cards: dict) -> str:
    b = m["brief"]
    production = [("任务", b["task"]), ("主张", b["claim"]), ("构图", b["structure"]), ("突出", b["stress"]), ("弱化", b["weaken"]), ("不放", b["leave_out"]),
                  ("包装角度", ANGLE_ZH.get(m.get("pack_angle"), m.get("pack_angle"))), ("这一张的变化", m.get("varies")), ("场景", m.get("scene")),
                  ("对比数据", "；".join(f"{x.get('value')}（事实 {x.get('fact_id')}）" for x in (m.get("comparison") or {}).get("numbers", []))),
                  ("验收", "；".join(m.get("checks", []))), ("头图三个方向", "；".join(m.get("directions", [])))]
    why = [("点击理由", m.get("click_reason")), ("解决的买家疑问", m["doubt"]), ("提示", _NoteList(m.get("notes") or []))]
    label = f"<h3><span class='name'>主图{n}</span></h3><p>{_e(ROLE_ZH.get(m['role'], m['role']))}</p>"
    return _row(m, label, why, "", production, cards)

def _screen_row(s: dict, n: int, cards: dict) -> str:
    production = [("来自现有页面", s.get("from_screen")), ("模块", s.get("module")), ("目标", s.get("goal")), ("要点", "；".join(s.get("body_points", []))),
                  ("配图", s.get("picture")), ("素材", "；".join(f"{x['need']}（{ASSET_ZH.get(x['status'], x['status'])}）" for x in s.get("assets", []))),
                  ("解决的买家疑问", s.get("doubt")), ("设计说明", s.get("design_note"))]
    why = [("原文", _Raw(_e(s.get("old_text"))) if s.get("old_text") else None), ("新增原因", s.get("reason")), ("提示", _NoteList(s.get("notes") or []))]
    first = (s.get("copy") or [{}])[0].get("text")
    title = f"<p class='headline'>{_e(s['headline'])}</p>" if s.get("headline") and s["headline"] != first else ""      # shown once: as our first line when the two match
    label = (f"<h3><span class='name'>详情第{n}屏</span></h3>"
             f"<p><span class='mark mk-{_e(s['mark'])}'>{MARK_ZH[s['mark']]}</span></p>{title}")
    return _row(s, label, why, "", production, cards)

def _section(sid: str, title: str, body: str, hint: str = "") -> str:
    """Issue 27: every section after the rows is folded; its heading is the fold's one line, with a short note of what is inside."""
    return f"<section id='{sid}'>" + _fold(f"<h2>{_e(title)}</h2>" + (f"<span class='hint'>{_e(hint)}</span>" if hint else ""), body, "fold") + "</section>"

def _where(p: dict) -> str:
    """Which picture or file a pointer opens, in words: a captured main image or detail image by its place, else a picture or a record."""
    name = Path(str(p.get("href") or p.get("ref") or "")).name
    m = _CAPTURE.search(name) or _CAPTURE.search(str(p.get("ref") or ""))
    if m:
        return _capture_name(m.group(1), int(m.group(2)))
    return "图片" if name.lower().endswith(IMAGE_SUFFIXES) else "原始记录"

def _evidence(pointers, brand=True) -> _Raw:
    """Each evidence pointer as a link the owner can open from the page, with a small picture where the evidence is an image; a picture opens in the
    page's own window (issue 28). A pointer the page command resolved carries its `href`; any other opens its reference as written."""
    def one(p):
        target = p.get("href") or quote(str(p["ref"]))
        full = f"{_N[0].label(p.get('item_id'))} {_where(p)}"
        label = full if brand else _where(p)
        image = str(p.get("href") or p["ref"]).lower().endswith(IMAGE_SUFFIXES)
        thumb = f"<img class='thumb' src='{_e(target)}' alt='{_e(full)}' loading='lazy'>" if image else ""
        shown = f" data-image='{_e(full)}'" if image else ""          # the window's caption names the listing even where the column already does
        return f"<a class='ev' href='{_e(target)}' data-item='{_e(p['item_id'])}'{shown}>{thumb}<span>{_e(label)}</span></a>"
    return _Raw(f"<div class='evidence'>{''.join(one(p) for p in pointers if isinstance(p, dict) and p.get('ref'))}</div>" if pointers else "")

def _claim_count(item: dict):
    claim = item.get("claim_count")
    return f"{claim['n']}/{claim['of']} 个竞品商品" if claim else None

def _coverage_line(c: dict) -> str:
    cov = c.get("coverage") or {}
    n = cov.get("listings", 0)
    dates = sorted({str(l.get("captured")) for l in c.get("listings") or [] if isinstance(l, dict) and l.get("captured")})
    when = f"，{dates[0]} 抓取" if len(dates) == 1 else ""
    part = "这一项只读了一部分，涉及评价和买家问题的结论只代表已读的商品。" if cov.get("reviews_and_questions", 0) < n else ""
    return f"<p class='coverage'>竞品读取范围：图片 {cov.get('images', 0)}/{n}，评价和问大家 {cov.get('reviews_and_questions', 0)}/{n}{when}。{part}</p>"

def _comparison(a: dict) -> str:
    """The head-to-head table (issue 17): our product beside each studied listing on the same rows, a verdict and the answering part per row,
    every competitor cell with its evidence or the plain words that the read does not hold it. Advice for the owner, never page copy."""
    c = a.get("comparison") or {}
    listings = c.get("listings") or []
    dates = {l.get("captured") for l in listings}
    head = ("<thead><tr><th scope='col' class='point'>对比点</th>"
            f"<th scope='col' class='ours' data-col='ours'>我们　{_e(a.get('product', ''))}</th>"
            + "".join(f"<th scope='col' data-listing='{_e(l['item_id'])}'>{_e(_N[0].label(l['item_id']))}"
                      + (f"<small>{_e(l['captured'])} 抓取</small>" if len(dates) > 1 else "") + "</th>" for l in listings)
            + "</tr></thead>")
    def competitor(cell, listing):
        shown = cell and not cell.get("not_recorded") and cell.get("text")
        body = f"<div>{_e(cell['text'])}</div>{_evidence(cell.get('evidence'), brand=False)}" if shown else "<div class='none'>未记录（竞品读取记录里没有这一项）</div>"
        return f"<td data-listing='{_e(listing['item_id'])}'>{body}</td>"
    def row(n, r):
        by_item = {x.get("item_id"): x for x in r.get("cells") or []}
        ours = r.get("ours") or {}
        verdict = r.get("verdict")
        basis = f"<small>算法：{_t(ours['worked']['basis'])}</small>" if (ours.get("worked") or {}).get("basis") else ""
        return (f"<tr data-row='{n}'><th scope='row' class='point'>{_t(r.get('point'))}<br>"
                f"<span class='verdict v-{_e(verdict)}' data-verdict='{_e(verdict)}'>{COMPARE_ZH.get(verdict, _e(verdict))}</span>"
                f"<small>由{_t(r.get('answered_by'))}回答</small></th>"
                f"<td class='ours' data-col='ours' data-facts='{_e(' '.join(ours.get('fact_ids') or []))}'><div>{_t(ours.get('text'))}</div>{basis}</td>"
                + "".join(competitor(by_item.get(l["item_id"]), l) for l in listings) + "</tr>")
    rows = "".join(row(n, r) for n, r in enumerate(c.get("rows") or [], 1))
    return ("<p class='internal'>内部建议，不放进商品页：竞品的名字和数据只给负责人看；商品页上的图和字写了竞品名，那一句旁边会有广告法提示。</p>"
            f"{_coverage_line(c)}<p class='swipe'>表格比屏幕宽，可以左右滑动看每个竞品。</p>"
            f"<div class='scrollbox' tabindex='0' role='region' aria-label='和竞品逐项对比'><table class='vs' data-note='{_e(c.get('note_id'))}'>{head}<tbody>{rows}</tbody></table></div>")

def build_advice(advice: dict, changed=None, colours=None) -> str:
    """The conversion page, in the order the owner reads it (issue 27): the rows to approve, then everything else folded. `changed` (the part ids a
    ruling changed) marks each of those parts with one small word where it sits (issue 28). `colours` are the brand's, from `brand_colours`; none
    gives the quiet neutral set."""
    _N[0] = _Names(advice)
    try:
        body = _advice_body(advice)
    finally:
        _N[0] = _Names({})
    for pid in changed or []:                    # a part a ruling changed carries the mark where it sits
        body = body.replace(f"<div class='part' data-part='{_e(pid)}'>", f"<div class='part changed' data-part='{_e(pid)}'>")
    return _shell(f"转化与改写方案：{advice.get('product', '')}", body + VIEWER + OPEN_LINKED, _palette_css(colours or NEUTRAL_COLOURS) + ADVICE_CSS)

def _advice_body(a: dict) -> str:
    qs = a.get("questions", [])
    nav = "<nav class='bar' aria-label='页面各部分'><div class='in'>" + "".join(f"<a href='#{sid}'>{_e(t)}</a>" for sid, t in (
        ("mains", "主图"), ("details", "详情页"), ("questions", "问题"), ("blockers", "合规提示"), ("diagnosis", "诊断"), ("dropoff", "流失"),
        ("cards", "卖点"), ("comparison", "对比"), ("gaps", "差距"), ("fixes", "修改"), ("calls", "取舍"))) + "</div></nav>"
    asks = f"<p class='asks'><a href='#questions'>{len(qs)} 个问题待负责人定</a>：批准文字而不回答，就按推荐答案。</p>" if qs else ""
    top = f"<header class='masthead'><div class='in'><h1>{_e(a.get('product', ''))}　转化与改写方案</h1>{asks}</div></header>" + nav
    cards_by_id = {c.get("id"): c.get("point") for c in a.get("cards", [])}
    d, read, attr, card = a["diagnosis"], a["page_read"], a["attribution"], a["strategy_card"]
    diagnosis = (f"<p class='sentence'>{_t(d['sentence'])}</p><ol>" + "".join(f"<li>{_t(x)}</li>" for x in d["top_dropoffs"]) + "</ol>")
    chain = "".join(f"<div class='cell g-{_e(c['grade'])}'>" + _part(CHAIN_ZH[c["stage"]], GRADE_ZH[c["grade"]], [("把握程度", CONFIDENCE_ZH.get(c["confidence"], c["confidence"])), ("核心问题", c.get("core_problem"))]) + "</div>"
                    for c in a["chain"])
    screens = "".join(_part(s["id"], "", [("现有页面这一屏", s.get("summary"))], head=f"{_plain(s['id'])}　{VERDICT_ZH[s['verdict']]}") for s in a.get("current_screens", []))
    dropoff = (_grid("auto", _part("读的是哪一版", read["label"], [("来源", {"live": "线上页面", "team_version": "团队版本"}[read["source"]])])
                     + _part("原因归属", attr["main_cause"], [("次要原因", "、".join(attr.get("secondary", []))), ("还不知道的", "、".join(attr.get("unknowns", [])))])
                     + _part("品类判断", TYPE_ZH.get(card["type"], card["type"]), [("买家嘴上要的", card["surface_need"]), ("买家真正要的", card["real_need"]), ("不买的代价", card["if_not_buy"]),
                                                         ("最大阻力", card["main_resistance"]), ("开场策略", card["opening_strategy"])]))
               + f"<h3 class='group'>转化五段</h3>{_grid('auto', chain)}<h3 class='group'>现有页面逐屏判断</h3>{_grid('auto', screens)}"
               + (f"<p class='data-line'>{_t(a.get('data_line'))}</p>" if a.get("data_line") else ""))
    on_rows = {q.get("text") for key in ("main_images", "detail_screens") for p in a.get(key, []) for ln in p.get("copy", []) for q in ln.get("source_quote") or [] if isinstance(q, dict)}
    cards = "".join(f"<h3 class='group'>{_e(QUESTION_ZH[q])}</h3>" + _grid("grid2", "".join(
        _part(c["id"], "", [], [("证据", CARD_ZH.get(c["grade"], c["grade"])), ("来源", c["source"]), ("来源原话", _Raw(_quotes(c, "data-card-quotes", c["id"], on_rows))),
                                ("竞品象限", QUADRANT_ZH.get(c["quadrant"], c["quadrant"])), ("放在", PLACEMENT_ZH.get(c["placement"], c["placement"])), ("需要的证明", c.get("proof_needed"))],
              head=c["point"] + ("（主打）" if c.get("headline") else ""))
        for c in a["cards"] if c["question"] == q)) for q in QUESTION_ZH if any(c["question"] == q for c in a["cards"]))      # no heading over an empty group
    gaps = _grid("grid2", "".join(_part(GAP_ZH[g["kind"]], g["text"], [("由这里回答", g.get("answered_by")), ("不写的原因", g.get("left_out_because")), ("涉及", _claim_count(g)),
                                                                     ("证据", _evidence(g.get("evidence")))]) for g in a.get("gaps", [])))
    by_level = {lv: sum(1 for f in a["fixes"] if f["level"] == lv) for lv in ("P0", "P1", "P2")}
    fixes = "".join(f"<div class='level l-{lv}' data-level='{lv}'><h3 class='group'><span class='lv'>{lv}</span><span class='lvword'>{LEVEL_ZH[lv]}</span></h3>" + _grid("grid2", "".join(
        _part(f["id"], "", [("改成", f["change_to"]), ("示例文案", _Raw(_e(f["sample_copy"])))],
              [("现状", f["current"]), ("配图建议", f["picture_advice"]), ("原因", f["reason"]), ("所属环节", CHAIN_ZH.get(f["chain_stage"], f["chain_stage"])), ("看什么指标", f["measure"]),
               ("涉及", _claim_count(f)), ("证据", _evidence(f.get("evidence")))], head=f["location"])
        for f in a["fixes"] if f["level"] == lv)) + "</div>" for lv in ("P0", "P1", "P2"))
    # the set's build settings are part of the text the owner approves (spec 3e): the images take their size and style lock from them
    size, lock = (a.get("build") or {}).get("main_size"), (a.get("build") or {}).get("style_lock") or {}
    settings = _dl([("主图尺寸", f"{size[0]}×{size[1]}" if size else None), ("配色", "、".join(lock.get("palette", []))), ("字体", lock.get("font")), ("版式", lock.get("layout")),
                    ("角度说明", (a.get("build") or {}).get("angle_note")),
                    ("不算重复的自家名称", "、".join(n for n in (a.get("build") or {}).get("own_names") or [] if isinstance(n, str)))])      # issue 21
    colhead = lambda theirs: f"<div class='colhead' aria-hidden='true'><span></span><span>我们的文案</span><span class='t'>{theirs}</span></div>"
    mains = ("<section id='mains'><h2>主图</h2><div class='setup'><div class='part' data-part='build'>"
             + _fold("整套设置：主图尺寸、配色、字体、版式", settings) + "</div></div>"
             + _grid("rows", colhead("领先者在这一张图上做了什么，好在哪里、差在哪里") + "".join(_main_row(m, n, cards_by_id) for n, m in enumerate(a["main_images"], 1))) + "</section>")
    gone = a.get("deleted_screens") or []
    deleted = ("<div class='deleted'>" + _fold(f"删除的屏（{len(gone)} 屏）：现有页面里不再要的屏和原因",
                                              "".join(_part("删除", "", [("原因", x["reason"])], head=_plain(x["from_screen"])) for x in gone)) + "</div>" if gone else "")
    details = ("<section id='details'><h2>详情页</h2>"
               + _grid("rows", colhead("领先者对应那一屏做了什么，好在哪里、差在哪里").replace("我们的文案", "") + "".join(_screen_row(s, n, cards_by_id) for n, s in enumerate(a["detail_screens"], 1)))
               + deleted + "</section>")
    blockers = _grid("grid2", "".join(_part(b["id"], "", [("提示的写法", b["wrong"]), ("为什么要留意", b["why"]), ("更安全的写法", b["safer"]),
                                                    ("法条", b.get("law_article")), ("规则文件条目", b.get("rule_entry"))], head=f"{BLOCKER_ZH[b['kind']]}　{b['where']}")
                                      for b in a.get("blockers", [])))
    loose = a.get("_page_notes") or []
    if loose:
        blockers += "<h3 class='group'>其他提示</h3><ul class='lnotes'>" + "".join(f"<li>{_t(n.get('where'))}：<b>提示：</b>{_t(n.get('rule'))}（来源：{_t(n.get('source'))}）　更稳的写法：{_t(n.get('safer'))}</li>" for n in loose) + "</ul>"
    calls = "".join(f"<p class='call'>{_t(c['text'])}" + (f"　{_e(_claim_count(c))}" if c.get("claim_count") else "") + f"{_evidence(c.get('evidence'))}</p>" for c in a.get("calls", []))
    questions = "".join(_part(q["id"], "", [("问的全文", q["full_text"]), ("选项", "；".join(q.get("options", []))), ("建议", _Raw(f"<strong class='rec'>{_t(q['recommended'])}</strong>"))], head=q["text"]) for q in qs)
    verdicts = {k: sum(1 for r in (a.get("comparison") or {}).get("rows") or [] if r.get("verdict") == k) for k in COMPARE_ZH}
    return top + "<main>" + mains + details + "".join((
        _section("questions", "请负责人定的问题", questions or "<p>没有要负责人定的问题。</p>"),
        _section("blockers", "上线前合规提示", "<p class='coverage'>只是提示，不拦截任何一句话：这些句子照常写在页面上，旁边是更安全的写法，换不换由负责人定。</p>" + (blockers or "<p>没有合规提示。</p>"),
                 f"{len(a.get('blockers', []))} 条"),
        _section("diagnosis", "一句话诊断", diagnosis, "页面为什么不转化，最前面的三个流失点"),
        _section("dropoff", "买家在哪里流失", dropoff, "原因归属、品类判断、转化五段、现有页面逐屏判断"),
        _section("cards", "卖点（买家的五个问题）", cards, f"{len(a['cards'])} 张卖点卡"),
        _section("comparison", "和竞品逐项对比", _comparison(a), f"{sum(verdicts.values())} 项：占优 {verdicts['win']}，持平 {verdicts['level']}，落后 {verdicts['lose']}"),
        _section("gaps", "竞品差距", gaps, f"{len(a.get('gaps', []))} 条"),
        _section("fixes", "优先修改", fixes, f"P0 {by_level['P0']} 项，P1 {by_level['P1']} 项，P2 {by_level['P2']} 项"),
        _section("calls", "我们的取舍", calls or "<p>没有额外的取舍。</p>", f"{len(a.get('calls', []))} 条"))) + "</main>"

def _file_uri(path: Path) -> str:
    """A link the owner's browser opens: a file under /mnt/<drive>/ (WSL) becomes the Windows drive's address."""
    m = re.match(r"^/mnt/([a-z])/(.*)$", path.as_posix())
    return f"file:///{m.group(1).upper()}:/{quote(m.group(2))}" if m else path.resolve().as_uri()

def with_links(advice: dict, folder: Path, evidence: dict) -> dict:
    """A copy of the advice file in which every evidence pointer that resolves carries the address of the file it opens: through the catalog to the
    knowledge-base file, or to a capture file in the product folder. The advice file itself is not changed."""
    linked = copy.deepcopy(advice)
    pointers = [p for key in ("gaps", "fixes", "calls") for item in linked.get(key, []) for p in item.get("evidence") or []]
    pointers += [e for key in ("main_images", "detail_screens") for part in linked.get(key, []) for e in part.get("leaders") or [] if isinstance(e, dict)]
    pointers += [p for r in (linked.get("comparison") or {}).get("rows", []) for c in r.get("cells", []) for p in c.get("evidence") or []]
    carriers = list(linked.get("cards", [])) + [ln for key in ("main_images", "detail_screens") for part in linked.get(key, []) for ln in part.get("copy", [])]
    for item in carriers:                       # issue 36: each knowledge-base quote carries the readable name of its file, so the page never shows a path
        for q in item.get("source_quote") or []:
            name = source_name(q["ref"], evidence) if isinstance(q, dict) and q.get("ref") else None
            if name:
                q["source_name"] = name
    for p in pointers:
        if not p.get("ref"):                     # a detail screen's no_leader entry (issue 28) points at nothing
            continue
        if p["ref"] in evidence["paths"]:
            p["href"] = _file_uri(Path(evidence["brand_dir"]) / evidence["paths"][p["ref"]])
        elif (Path(folder) / p["ref"]).is_file():
            p["href"] = _file_uri(Path(folder) / p["ref"])
    return linked

def with_notes(advice: dict, notes: list) -> dict:
    """A copy of the advice file in which each note the check computed (issue 18) sits on the line or part it concerns; notes with no part go to the
    list shown under the compliance advice. The notes the writer wrote are already on their lines. The advice file itself is not changed."""
    shown = copy.deepcopy(advice)
    parts = {p.get("id"): p for key in ("main_images", "detail_screens") for p in shown.get(key, [])}
    loose = []
    for n in notes:
        if n.get("origin") != "check":
            continue
        note = {k: n[k] for k in ("rule", "source", "safer")}
        part = parts.get(n.get("part"))
        line = next((ln for ln in (part or {}).get("copy", []) if ln.get("id") == n.get("line")), None)
        if line is not None:
            line.setdefault("notes", []).append(note)
        elif part is not None:
            part.setdefault("notes", []).append(note)
        else:
            loose.append({**note, "where": n["where"]})
    shown["_page_notes"] = loose
    return shown

def _advice_command(folder: Path) -> int:
    code, problems = tmall_advice.check_folder(folder)
    if code:
        print("\n".join(problems), file=sys.stderr); return 2
    if tmall_flow.ruling_open(folder):        # a change compare-ruling has not accepted goes back to Easel; the page is not reopened (spec, Contract — ruling)
        print(tmall_flow.RULING_OPEN, file=sys.stderr); return 2
    changes = folder / "ruling-changes.json"
    advice = common.read_json(folder / tmall_advice.ADVICE_FILE)
    evidence, _ = tmall_advice.read_evidence(folder, advice["comparison"]["note_id"])      # the check above passed, so these are reachable
    style = Path(evidence["brand_dir"]) / "profile" / "style.md"                            # issue 28: the brand's own colours, from its profile
    colours = brand_colours(style.read_text(encoding="utf-8")) if style.is_file() else None
    page = build_advice(with_notes(with_links(advice, folder, evidence), tmall_advice.notes_folder(folder)),
                        common.read_json(changes)["changed"] if changes.is_file() else None, colours)
    (folder / ADVICE_PAGE).write_text(page, encoding="utf-8"); print(folder / ADVICE_PAGE); return 0

def main(argv=None) -> int:
    import argparse, json
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("approval", "headline", "report", "advice"):
        sub.add_parser(name).add_argument("product_dir")
    a = ap.parse_args(argv)
    folder = Path(a.product_dir)
    if a.cmd == "advice":
        return _advice_command(folder)
    source, out = {"approval": ("approval-items.json", "approval.html"), "headline": ("headline-versions.json", "headline-versions.html"),
                   "report": ("check-reports.json", "check-report.html")}[a.cmd]
    if not (folder / source).is_file():
        print(f"{folder / source} is missing; write it first (shape: see the skill page)", file=sys.stderr); return 2
    data = json.loads((folder / source).read_text(encoding="utf-8"))
    try:
        page = (build_approval(folder, data["items"], data["reports"], data.get("not_confirmed", ())) if a.cmd == "approval"
                else build_headline(folder, data) if a.cmd == "headline"
                else build_check_report(data["reports"], data.get("not_confirmed", ())))
    except NotCheckedError as e:
        print(e, file=sys.stderr); return 2
    except KeyError as e:                 # a hand-written input missing a key is named, not a traceback (reviewed-plan audit pass 3)
        print(f"{folder / source} has no {e} entry; write it in the shape the skill page gives", file=sys.stderr); return 2
    (folder / out).write_text(page, encoding="utf-8"); print(folder / out); return 0

if __name__ == "__main__":
    sys.exit(main())
