import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import os
import re
import pytest
from easel import persona

GUARD = Path(__file__).resolve()
# constraint 4: nothing from a Lovart file enters the repository; plus real shop addresses and item ids
ADDRESS_PATTERNS = [re.compile(p, re.I) for p in (r"lovart", r"(?:img|gw|gtd)\.alicdn\.com",
                                                  r"item\.htm\?id=\d{9,}", r"[?&]id=\d{9,}")]


def brand_patterns(settings=None):
    """One pattern per brand name this machine maps in EASEL_PROFILE_DIRS (git-ignored), so no brand name is written here."""
    return [re.compile(re.escape(name), re.I) for name in persona.external_profile_dirs(settings)]


def hits(files, patterns):
    return [(p.name, pat.pattern) for p in files
            for pat in patterns if pat.search(p.read_text(encoding="utf-8", errors="ignore"))]


def _files():
    for base in (SCRIPTS.parent, ):
        yield from (p for p in base.rglob("*") if p.is_file() and p.suffix in {".py", ".md", ".json", ".html"})
    yield from SHARED.glob("tmall_*.py")
    yield from (p for p in (ROOT / "tests").glob("test_tmall_*.py") if p != GUARD)
    yield from (ROOT / "tests").glob("tmall_*.py")                 # the stand-in data the advice tests share


def test_no_client_name_real_cdn_address_or_real_item_id_is_committed():
    assert hits(list(_files()), ADDRESS_PATTERNS + brand_patterns()) == []


def test_a_mapped_brand_name_planted_in_a_tmall_file_is_caught(tmp_path):
    planted = tmp_path / "page.md"
    planted.write_text("This page was made for Northwind Foods.", encoding="utf-8")
    patterns = brand_patterns({"EASEL_PROFILE_DIRS": "northwind=/somewhere/profile"})
    assert hits([planted], patterns) == [("page.md", "northwind")]
    assert hits([planted], brand_patterns({"EASEL_PROFILE_DIRS": ""})) == []


# ---- the method packs' text stays in the private folder: the markers come from the packs' own licence files, never from this file ----

# TMALL_PACKS_ROOT points the guard at another copy of the packs (read only), for a run on a copy of the project whose work/ holds none
PACKS_ROOT = Path(os.environ.get("TMALL_PACKS_ROOT") or ROOT / "work" / "team-packages" / "xiaobai-ecommerce")

def licence_markers(packs_root):
    """The author's name and contact handle and each toolkit's product name, read from every pack's licence file (TERMS.txt)."""
    markers = []
    for terms in sorted(Path(packs_root).glob("*/*/TERMS.txt")):
        lines = [l.strip() for l in terms.read_text(encoding="utf-8", errors="ignore").splitlines() if l.strip()]
        if lines:
            title = re.split(r"\s+v\d", lines[0])[0]
            markers += [title] + [part.strip() for part in title.split("\uff5c")]
        for n, line in enumerate(lines):
            m = re.match(r"联系方式[:：]\s*(?:微信\s*)?(\S+)", line)
            if m and n:
                markers += [m.group(1), re.sub(r"[（(].*$", "", re.split(r"[:：]", lines[n - 1])[-1]).strip()]
    return [m for m in dict.fromkeys(markers) if len(m) >= 4]

def _packs(tmp_path):
    for name, author_line, title in (("a-v1.0", "方法论设计：Acme Author（acme_handle）", "Acme Toolkit｜Demo Helper v1.0 授权说明"),
                                     ("b-v2.0", "Acme Author", "Acme Toolkit｜Other Helper v2.0-private")):
        inner = tmp_path / name / f"pack-{name}"; inner.mkdir(parents=True)
        (inner / "TERMS.txt").write_text(f"\n{title}\n\n{author_line}\n联系方式：微信 acme_handle\n", encoding="utf-8")
    return tmp_path

def test_the_markers_are_read_from_each_packs_own_licence_file(tmp_path):
    assert licence_markers(_packs(tmp_path)) == ["Acme Toolkit｜Demo Helper", "Acme Toolkit", "Demo Helper", "acme_handle", "Acme Author",
                                                 "Acme Toolkit｜Other Helper", "Other Helper"]
    assert licence_markers(tmp_path / "nowhere") == []

def test_a_marker_planted_in_a_tmall_file_is_caught(tmp_path):
    planted = tmp_path / "page.md"
    planted.write_text("Method by Acme Author, see acme_handle.", encoding="utf-8")
    patterns = [re.compile(re.escape(m)) for m in licence_markers(_packs(tmp_path / "packs"))]
    assert hits([planted], patterns) == [("page.md", "acme_handle"), ("page.md", "Acme\\ Author")]
    clean = tmp_path / "clean.md"; clean.write_text("Rules only, no names.", encoding="utf-8")
    assert hits([clean], patterns) == []

def test_no_xiaobai_licence_marker_is_in_a_tracked_tmall_file():
    markers = licence_markers(PACKS_ROOT)
    if not markers:
        pytest.skip("the method packs are not under work/team-packages/xiaobai-ecommerce on this copy (no work/ folder, or none of the packs; "
                    "TMALL_PACKS_ROOT can point at another copy), "
                    "so their licence markers cannot be read: this part of the guard did not run")
    assert hits(list(_files()), [re.compile(re.escape(m)) for m in markers]) == []
