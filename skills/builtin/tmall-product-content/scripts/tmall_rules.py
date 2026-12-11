from __future__ import annotations
import json, re
from pathlib import Path

RULES_FILE = Path(__file__).resolve().parents[1] / "references" / "tmall-rules.md"
STATUSES = {"confirmed", "unconfirmed", "from-spec", "proposal"}

def walk(node, prefix=""):
    if isinstance(node, dict) and "value" in node and "status" in node:
        yield prefix, node
    elif isinstance(node, dict):
        for k, v in node.items():
            yield from walk(v, f"{prefix}.{k}" if prefix else k)

def load(path: Path = RULES_FILE) -> dict:
    block = re.search(r"```json\n(.*?)\n```", Path(path).read_text(encoding="utf-8"), re.S)
    if not block:
        raise ValueError("no json block in the rules file")
    data = json.loads(block.group(1))
    for p, rule in walk(data):
        if rule["status"] not in STATUSES or not rule.get("source"):
            raise ValueError(f"rule {p} needs a status and a source")
    return data

def value(rules: dict, path: str):
    node = rules
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            raise KeyError(f"no rule {path!r} in the Tmall rules file ({RULES_FILE.name}); stopped at {part!r}")
        node = node[part]
    return node["value"]

def for_width(rules: dict, path: str, width: int):
    """A number worked out from the image width (minimum type size) is a table keyed by the width as text; a plain number
    applies to every width. A width with no entry gets the strictest (largest) entry, never none."""
    v = value(rules, path)
    return v.get(str(width), max(v.values())) if isinstance(v, dict) else v

def not_confirmed(rules: dict) -> list[str]:
    return [p for p, r in walk(rules) if r["status"] in {"unconfirmed", "proposal"}]

def _hits(text: str, words) -> list[str]:
    return [w for w in words if w in text]

def _listed(rules: dict, path: str) -> list[str]:
    """Words a page names, plus the old leads no page names (`<path>_unlisted`): both lists give notes beside the line (issue 18), so reading
    the pages never drops a word the earlier list flagged."""
    try:
        extra = value(rules, path + "_unlisted")
    except KeyError:
        extra = []
    return value(rules, path) + extra

def banned_hits(text, rules): return _hits(text, _listed(rules, "words.banned"))
def after_state_hits(text, rules): return _hits(text, value(rules, "words.after_state"))
def bonded_hits(text, rules): return _hits(text, _listed(rules, "bonded.must_not"))

def allowed_main_sizes(rules: dict) -> list[list[int]]:
    """Every main-image size the work may use: the platform's confirmed sizes and the sizes the competitor cases use. `sizes_case` is
    optional, so a stand-in rules file that holds only `sizes` still works."""
    try:
        extra = value(rules, "main_image.sizes_case")
    except KeyError:
        extra = []
    return [list(s) for s in value(rules, "main_image.sizes") + extra]

def internal_hits(text, rules): return _hits(text, value(rules, "words.internal"))

# ---- notes (issue 18): every word rule is advice beside the line, never a reason the line is not written ----------------------------------------

def note(where: str, kind: str, rule: str, source: str, safer: str, **extra) -> dict:
    """One advisory note: what it touches (rule), where the rule comes from (source), a safer wording (safer), and where it sits (where)."""
    return {"where": where, "kind": kind, "rule": rule, "source": source, "safer": safer, **extra}

def _source(rules: dict, path: str, word: str) -> str:
    try:
        named = word in value(rules, path)
    except KeyError:
        named = False
    return f"tmall-rules.md {path}" if named else f"tmall-rules.md {path}_unlisted"

def word_notes(text: str, rules: dict, where: str = "", examples=()) -> list[dict]:
    """A note for each word of the four word lists found in `text`; `examples` are settled facts the safer wording can point at."""
    ex = f"，例如：{'；'.join(examples)}" if examples else ""
    out = [note(where, "banned", f"极限词或绝对化用语：{w}", _source(rules, "words.banned", w), "改写成有来源的具体事实，不用极限词" + ex, word=w)
           for w in banned_hits(text, rules)]
    out += [note(where, "after_state", f"暗示使用后的结果：{w}", "tmall-rules.md words.after_state", "写使用的时刻和用法，不写用后的变化" + ex, word=w)
            for w in after_state_hits(text, rules)]
    out += [note(where, "bonded", f"保税仓进口的措辞：{w}", _source(rules, "bonded.must_not", w), "写清发货方式和来源，例如从中国保税仓发货", word=w)
            for w in bonded_hits(text, rules)]
    try:                                      # a stand-in rules file may hold no internal list; the shipped one always does
        internal = internal_hits(text, rules)
    except KeyError:
        internal = []
    out += [note(where, "internal", f"内部制作用词：{w}", "tmall-rules.md words.internal", "删去内部用词，直接写它指的那条事实" + ex, word=w) for w in internal]
    return out
