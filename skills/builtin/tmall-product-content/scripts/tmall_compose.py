"""Stage 5: lay the real pack and set the Chinese text over a text-free scene. The pack is scaled and positioned only.

Issue 29: main image 1 is a designed layout like the leaders' first images. Besides the scene, the pack and the text, `compose` lays code-drawn
layout elements, each its own named layer: colour fields (behind the pack), icons, seals and the brand mark (over it). Colours come from the style
lock's palette (stage 6 checks it), the words in a seal or on the mark are typeset text with a licensed font (never drawn into the scene), and a brought-in
brand mark is scaled and moved only, like the pack.

Issue 30: an image is made to its picked layout (`layout`, a plan item's layout: slots with fractional boxes). Every text names its `slot` and is set in that slot's
box (optionally `inset` pixels from its left edge, where an icon sits), scaled to the image (the main size or the 790-wide slice); a field, icon, seal or mark that names a `slot` is drawn in that slot's box. The manifest records the
layout's slot boxes in pixels and each text's slot, which is what the stage 6 check `text_slots` reads."""
from __future__ import annotations
import html, io, json, re, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageOps
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tmall_common as common, tmall_fonts as fonts

RENDER = Path(__file__).resolve().parents[3] / "shared" / "scripts" / "render_card.py"
ICONS_LICENSED = Path(__file__).resolve().parents[1] / "references" / "icons-licensed.json"
SHAPES = {"field": ("rect", "round"), "icon": ("tick", "dot"), "seal": ("circle", "ribbon"), "mark": ("plate",)}     # the first of each is the default
BELOW_PACK = ("field",)
SUPERSAMPLE = 4
HEX = re.compile(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?$")

class PackNeedsCutout(ValueError):
    """The pack photo has a solid background. Removing it edits pack pixels, so the owner decides first."""

class IconNotLicensed(RuntimeError):
    """An icon file needs an open licence recorded in references/icons-licensed.json, the way a font's is in fonts-licensed.json."""

def _pack_layer(src, height: int, cx: int, bottom: int):
    im = Image.open(src)
    if im.mode != "RGBA" or im.getpixel((0, 0))[3] != 0 or im.getpixel((im.width - 1, 0))[3] != 0:
        raise PackNeedsCutout(f"{src}: not a transparent cut-out")
    w = round(im.width * height / im.height)
    return im.resize((w, height), Image.LANCZOS), (round(cx - w / 2), bottom - height)

def _shadow(pack_w: int, pack_h: int):
    w, h = round(pack_w * 1.1), max(8, round(pack_h * 0.12))
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((w * .05, h * .2, w * .95, h * .8), fill=(0, 0, 0, 150))
    return img.filter(ImageFilter.GaussianBlur(h * .12))

# ---- layout elements (issue 29) ----------------------------------------------------------------------------------------------------------

def _licensed_icon(file) -> None:
    listed = json.loads(ICONS_LICENSED.read_text(encoding="utf-8")) if ICONS_LICENSED.is_file() else []
    entry = next((e for e in listed if e.get("file") == Path(file).name), None)
    if entry is None or not any(k.lower() in str(entry.get("licence", "")).lower() for k in fonts.OK):
        raise IconNotLicensed(f"{Path(file).name}: an icon file needs an open licence recorded in references/icons-licensed.json (draw the icon in code instead)")

def _check_elements(elements: list[dict]) -> None:
    seen = set()
    for e in elements:
        eid = str(e.get("id"))
        if not re.fullmatch(r"[A-Za-z0-9_]+", eid):      # it becomes a PSD layer name, which must be ASCII
            raise ValueError(f"element id {e.get('id')!r} must be ASCII letters, digits and underscores")
        if eid in seen: raise ValueError(f"element id {eid} is used twice")
        seen.add(eid)
        if e.get("kind") not in SHAPES: raise ValueError(f"element {eid}: kind {e.get('kind')!r} is not one of {', '.join(SHAPES)}")
        shape = e.get("shape") or SHAPES[e["kind"]][0]
        if shape not in SHAPES[e["kind"]]: raise ValueError(f"element {eid}: shape {shape!r} is not one of {', '.join(SHAPES[e['kind']])} for a {e['kind']}")
        box = e.get("box")
        if not (isinstance(box, (list, tuple)) and len(box) == 4 and all(isinstance(v, int) for v in box) and box[2] > 0 and box[3] > 0):
            raise ValueError(f"element {eid}: box must be [x, y, width, height] in whole pixels")
        if e.get("file"):
            if e["kind"] == "icon": _licensed_icon(e["file"])
            elif e["kind"] != "mark": raise ValueError(f"element {eid}: only an icon (licensed) or the brand mark can be a file")
            continue
        for key in ("color", "line"):
            if e.get(key) is not None and not HEX.match(str(e[key])): raise ValueError(f"element {eid}: {key} {e[key]!r} is not a hex colour")
        if not e.get("color"): raise ValueError(f"element {eid}: needs its colour (from the style lock's palette)")
        if shape == "tick" and not e.get("line"): raise ValueError(f"element {eid}: a tick needs `line`, the colour it is drawn in")

def _draw(e: dict) -> Image.Image:
    """One drawn element at its box size: supersampled shapes, so the edges are smooth."""
    _x, _y, w, h = e["box"]; S = SUPERSAMPLE
    img = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    shape, fill, line = e.get("shape") or SHAPES[e["kind"]][0], e["color"], e.get("line")
    W, H = w * S - 1, h * S - 1
    if shape == "rect":
        d.rectangle((0, 0, W, H), fill=fill)
    elif shape in ("round", "plate"):
        d.rounded_rectangle((0, 0, W, H), radius=min(w, h) * S // 6, fill=fill)
    elif shape in ("circle", "dot", "tick"):
        d.ellipse((0, 0, W, H), fill=fill)
        if shape == "circle" and line:                     # a seal: an inner ring in the second colour
            m = min(w, h) * S // 10
            d.ellipse((m, m, W - m, H - m), outline=line, width=max(2, S * 2))
        if shape == "tick":
            d.line([(W * .27, H * .52), (W * .44, H * .70), (W * .76, H * .32)], fill=line, width=max(3, min(w, h) * S // 8), joint="curve")
    elif shape == "ribbon":                                # a banner with notched ends
        n = min(w, h) * S // 4
        d.polygon([(0, 0), (W, 0), (W - n, H / 2), (W, H), (0, H), (n, H / 2)], fill=fill)
    return img.resize((w, h), Image.LANCZOS)

def _fit_file(e: dict) -> tuple[Image.Image, list[int]]:
    """A brought-in file (the brand's own mark, or a licensed icon) scaled to fit its box and centred in it: scaled and moved only."""
    x, y, w, h = e["box"]
    im = Image.open(e["file"]).convert("RGBA")
    k = min(w / im.width, h / im.height)
    nw, nh = max(1, round(im.width * k)), max(1, round(im.height * k))
    return im.resize((nw, nh), Image.LANCZOS), [x + (w - nw) // 2, y + (h - nh) // 2]

def _slot_boxes(layout: dict | None, size) -> dict:
    """Issue 30: the picked layout's slot boxes in pixels for an image of this size: slot id -> [x, y, width, height]."""
    w, h = size
    return {s["id"]: [round(s["box"][0] * w), round(s["box"][1] * h), round(s["box"][2] * w), round(s["box"][3] * h)] for s in (layout or {}).get("slots", [])}

def _label_text(e: dict) -> dict | None:
    """The words of a seal or the mark as a text block centred in the element's box: typeset by the same code as every other text, so the font licence,
    the size, the contrast and the claim checks read it."""
    lab = e.get("label")
    if not lab:
        return None
    x, y, w, h = e["box"]
    px = lab["px"]
    return {"id": f"{e['id']}_label", "text": lab["text"], "tier": lab.get("tier", "needed"), "x": x, "y": lab.get("y", y + (h - round(px * 1.25)) // 2), "w": w,
            "px": px, "color": lab["color"], "font": lab["font"], "weight": lab.get("weight", 700), "claims": lab.get("claims", []), "align": "center",
            "element": e["id"], "slot": e.get("slot")}

def _style(t: dict) -> str:
    return (f"left:{t['x']}px;top:{t['y']}px;width:{t['w']}px;font:{t['weight']} {t['px']}px/1.25 "
            f"'{t['font']}',sans-serif;color:{t['color']}" + (";text-align:center" if t.get("align") else ""))

def _page(size, folder: str, layers: dict, texts: list[dict], transparent=False) -> str:
    """`layers` maps a layer name to its `xy` and `size`, in stacking order: the scene is the page's own background, the rest are laid in that order."""
    w, h = size
    bg = "transparent" if transparent else f"url('{folder}/scene.png') center/cover"
    parts = []
    if not transparent:
        for name, lay in layers.items():
            if name == "scene":
                continue
            x, y = lay["xy"]; iw, ih = lay["size"]
            parts.append(f"<img style='position:absolute;left:{x}px;top:{y}px;width:{iw}px;height:{ih}px' src='{folder}/{name}.png'>")
    # double-quoted attribute: the font name inside _style is single-quoted, and a single-quoted attribute ended there, dropping font and colour
    parts += [f'<div style="position:absolute;white-space:pre-wrap;{_style(t)}">{html.escape(t["text"])}</div>' for t in texts]
    return (f"<!doctype html><meta charset='utf-8'><style>*{{margin:0;padding:0;box-sizing:border-box}}"
            f"body{{background:transparent}}.frame{{position:relative;width:{w}px;height:{h}px;overflow:hidden;"
            f"background:{bg}}}</style><div class='frame'>{''.join(parts)}</div>")

def _render(html_path: Path, png: Path, size) -> None:
    r = subprocess.run([sys.executable, str(RENDER), "--html", str(html_path), "--out", str(png), "--selector", ".frame",
                        "--width", str(size[0]), "--height", str(size[1]), "--scale", "1", "--wait", "300"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"rendering {html_path.name} to {png} failed (the layers and page are written, the manifest is not; "
                           f"running compose again replaces them): {(r.stderr or r.stdout).strip()[:800]}")

def _text_layers(size, texts):
    from playwright.sync_api import sync_playwright
    out = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": size[0], "height": size[1]})
        for t in texts:
            page.set_content(_page(size, "", {}, [t], transparent=True)); page.wait_for_timeout(150)
            im = Image.open(io.BytesIO(page.screenshot(omit_background=True))).convert("RGBA")
            box = im.getchannel("A").getbbox()
            # the screenshot stops at the frame; the element's own rectangle does not, so text running off the frame can be seen
            full = page.eval_on_selector(".frame > div", "e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map(Math.round); }")
            out[t["id"]] = (im.crop(box), box, full) if box else (None, None, full)
        browser.close()
    return out

def _lay_elements(elements: list[dict], layers_dir: Path, folder: str) -> tuple[dict, list[dict]]:
    """Draw (or fit) each element and save it as its own layer: (layer name -> `xy` and `size`, the manifest records)."""
    placed, records = {}, []
    for e in elements:
        img, (ex, ey) = _fit_file(e) if e.get("file") else (_draw(e), e["box"][:2])
        lname = f"{e['kind']}_{e['id']}"
        img.save(layers_dir / f"{lname}.png")
        placed[lname] = {"xy": (ex, ey), "size": img.size}
        rec = {"id": e["id"], "kind": e["kind"], "box": [ex, ey, ex + img.width, ey + img.height], "layer": f"{folder}/{lname}.png"}
        if e.get("file"):
            rec.update(source=str(e["file"]), source_sha256=common.sha256(e["file"]))        # the brand's own pixels, scaled and moved only
        else:
            rec.update(shape=e.get("shape") or SHAPES[e["kind"]][0], color=e["color"], **({"line": e["line"]} if e.get("line") else {}))
        records.append(rec)
    return placed, records

def compose(out_dir, name: str, *, scene, size, texts: list[dict], pack: dict | None = None, style_lock_version=None, elements: list[dict] | None = None,
            layout: dict | None = None) -> dict:
    """`elements` (issue 29): layout elements, each `{id, kind, box: [x, y, w, h], color, ...}` with kind field, icon, seal or mark (see SHAPES); a seal or the
    mark may carry `label` (the words typeset over it: text, px, color, font). A field is laid under the pack, every other element over it. `layout` (issue 30) is the
    picked layout: a text or element naming a `slot` is set in that slot's box."""
    boxes = _slot_boxes(layout, size)
    for item in list(texts) + list(elements or []):
        if item.get("slot") is not None and item["slot"] not in boxes:
            raise ValueError(f"{item.get('id')}: slot {item['slot']} is not a slot of the layout ({', '.join(boxes) or 'no layout was given'})")
    elements = [{**e, "box": boxes[e["slot"]]} if e.get("slot") is not None else e for e in elements or []]
    texts = [{**t, "x": boxes[t["slot"]][0] + t.get("inset", 0), "y": boxes[t["slot"]][1], "w": boxes[t["slot"]][2] - t.get("inset", 0)}
             if t.get("slot") is not None else t for t in texts]
    _check_elements(elements)
    texts = list(texts) + [t for t in map(_label_text, elements) if t]
    for t in texts:
        if t["weight"] not in (400, 700):      # checked first, so it holds on a machine without the font files (CI): the licence list reads the regular and bold files only; another weight renders from a file nobody checked
            raise fonts.FontNotLicensed(f"{t['font']} weight {t['weight']}: only 400 and 700 are set, the weights whose files' licence is read")
        fonts.assert_allowed(t["font"])
        if not str(t["id"]).isascii():      # it becomes a PSD layer name, which must be ASCII: refused here, not at handover after the owner approved
            raise ValueError(f"text id {t['id']!r} must be ASCII")
    out_dir = Path(out_dir); folder = f"{name}.layers"; layers_dir = out_dir / folder
    layers_dir.mkdir(parents=True, exist_ok=True)
    ImageOps.fit(Image.open(scene).convert("RGB"), size, Image.LANCZOS).save(layers_dir / "scene.png")   # crop to cover, never stretch
    layers = {"scene": {"xy": (0, 0), "size": size}}
    manifest = {"name": name, "size": list(size), "pack": None, "style_lock_version": style_lock_version,
                "layout": {"id": layout.get("id"), "slots": boxes} if layout else None}
    placed, manifest["elements"] = _lay_elements(elements, layers_dir, folder)
    under = [n for n in placed if n.startswith(tuple(f"{k}_" for k in BELOW_PACK))]
    layers.update({n: placed[n] for n in under})
    if pack:
        layer, (x, y) = _pack_layer(pack["file"], pack["height"], pack["cx"], pack["bottom"])
        layer.save(layers_dir / "pack.png")
        sh = _shadow(*layer.size); sx, sy = round(x + layer.width / 2 - sh.width / 2), pack["bottom"] - sh.height // 2
        sh.save(layers_dir / "pack_shadow.png")
        layers["pack_shadow"] = {"xy": (sx, sy), "size": sh.size}; layers["pack"] = {"xy": (x, y), "size": layer.size}
        manifest["pack"] = {"source": str(pack["file"]), "source_sha256": common.sha256(pack["file"]), "rotation": 0,
                            "box": [x, y, x + layer.width, y + layer.height], "layer": f"{folder}/pack.png"}
        manifest["shadow"] = {"box": [sx, sy, sx + sh.width, sy + sh.height], "layer": f"{folder}/pack_shadow.png"}
    layers.update({n: placed[n] for n in placed if n not in under})
    measured = _text_layers(size, texts) if texts else {}
    manifest["texts"] = []
    for t in texts:
        img, box, full = measured[t["id"]]
        if img is not None:
            img.save(layers_dir / f"text_{t['id']}.png")
        manifest["texts"].append({**t, "box": list(box) if box else None, "full_box": full, "layer": f"{folder}/text_{t['id']}.png"})
    (out_dir / f"{name}.html").write_text(_page(size, folder, layers, texts), encoding="utf-8")
    (out_dir / f"{name}.base.html").write_text(_page(size, folder, layers, []), encoding="utf-8")
    _render(out_dir / f"{name}.html", out_dir / f"{name}.png", size)
    _render(out_dir / f"{name}.base.html", out_dir / f"{name}.base.png", size)
    manifest["layer_names"] = list(layers) + [f"text_{t['id']}" for t in texts]
    manifest["files"] = {"final": f"{name}.png", "base": f"{name}.base.png", "layout": f"{name}.layout.json"}
    common.write_json(out_dir / f"{name}.manifest.json", manifest)
    return manifest
