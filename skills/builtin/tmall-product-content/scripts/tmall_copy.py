"""Stage 4 copy rules: three tiers per screen, and every word traced to a claim or a worked-out price."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tmall_prices, tmall_rules

def fit_screen(blocks: list[dict], capacity: int, slots: dict | None = None) -> dict:
    """Three tiers per screen: what does not fit is dropped (extras) or moved to the next screen (needed lines). With `slots` (issue 30: slot id -> word budget of the
    chosen layout) the tiers do not apply: no line is dropped or moved, a line over its slot's budget is named in `too_long` and is rewritten shorter, never shrunk."""
    if slots is not None:
        over = [b for b in blocks if len(b["text"]) > slots.get(b.get("slot"), 0)]
        return {"kept": list(blocks), "dropped_extras": [], "moved": [], "overflow": bool(over), "too_long": over}
    kept, dropped, moved = list(blocks), [], []
    size = lambda: sum(len(b["text"]) for b in kept)
    for tier, bucket in (("extra", dropped), ("needed", moved)):
        for b in reversed([b for b in blocks if b["tier"] == tier]):
            if size() <= capacity: break
            kept.remove(b); bucket.insert(0, b)
    return {"kept": kept, "dropped_extras": dropped, "moved": moved, "overflow": size() > capacity}

def closing_problem(blocks: list[dict], capacity: int, min_fill: float) -> str:
    fill = sum(len(b["text"]) for b in blocks) / capacity
    return "" if fill >= min_fill else f"closing screen is only {fill:.0%} full; it must not be left half empty"

def _examples(examples) -> str:
    return f"，例如：{'；'.join(examples)}" if examples else ""

def example_facts(sheet: dict, n: int = 2) -> list[str]:
    """Up to n settled facts (never a price) that a safer wording can point at."""
    return [f["text"] for f in sheet.get("facts", []) if f.get("status") == "settled" and f.get("kind") != "price"][:n]

def forbidden_notes(where: str, text: str, forbidden: list[dict], examples=()) -> list[dict]:
    return [tmall_rules.note(where, "forbidden", f"品牌红线的说法：{f['text']}", f"品牌资料：{f.get('source', '')}",
                             "换成品牌资料允许的说法，写事实表里已定的事实" + _examples(examples)) for f in forbidden if f["text"] in text]

def price_hint(allowed_prices) -> str:
    if isinstance(allowed_prices, dict) and allowed_prices:
        return "用价格表里的价格：" + "；".join(f"{p} = {b}" for p, b in allowed_prices.items())
    if allowed_prices:
        return "用价格表里的价格：" + "、".join(str(p) for p in sorted(allowed_prices))
    return "价格只写价格表里的价格，或写明算法、由价格代码算出"

def price_note(where: str, price, allowed_prices) -> dict:
    return tmall_rules.note(where, "price", f"价格 {price} 和价格表对不上", "价格表（事实表里已定的价格）", price_hint(allowed_prices))

def bundle_note(where: str, text: str, bundle_rows: list) -> list[dict]:
    if not tmall_prices.bundle_problem(text, bundle_rows):
        return []
    return [tmall_rules.note(where, "bundle", "套装或买几送几的写法，价格表里没有对应的套装行", "价格表", "只写价格表里有的套装，或改写成单品的事实")]

def trace(blocks: list[dict], sheet: dict, allowed_prices, bundle_rows: list) -> tuple[list[str], list[dict]]:
    """(problems, notes). A claim the fact sheet lacks is a problem: an evidence pointer that leads nowhere. Everything about wording is a note
    beside the block and never a refusal (issue 18): a forbidden phrase, a price that is not on the price list (the note shows the worked-out basis
    when `allowed_prices` is a dict of price -> basis), a bundle offer the price list has no row for, and a block with no claim and no price behind it."""
    problems, notes, claims, examples = [], [], {c["id"] for c in sheet["claims"]}, example_facts(sheet)
    for b in blocks:
        prices = tmall_prices.extract_prices(b["text"])
        problems += [f"{b['id']}: claim {cid} is not in the fact sheet" for cid in b.get("claims", []) if cid not in claims]
        notes += forbidden_notes(b["id"], b["text"], sheet["forbidden"], examples)
        notes += [price_note(b["id"], p, allowed_prices) for p in tmall_prices.check_printed(b["text"], allowed_prices)]
        notes += bundle_note(b["id"], b["text"], bundle_rows)
        if not b.get("claims") and not prices:
            notes.append(tmall_rules.note(b["id"], "no_claim", "这段字没有对应的卖点卡，也没有算出的价格", "卖点卡和事实表",
                                          "给这段字配上一张卖点卡，或改写成事实表里已定的事实" + _examples(examples)))
    return problems, notes
