"""plan_page.py pdf: the plan page's PDF carries small copies of the images, never the originals (issue 145).

Seam: the `pdf` command line of skills/builtin/xhs-reference-visual/scripts/plan_page.py, run on a small HTML page written
for these tests (two big noisy PNGs shown about 700 px wide). It needs Microsoft Edge or Chrome to print; without one the
tests are skipped. Expected values are the literals below, never read back from the script.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "builtin" / "xhs-reference-visual" / "scripts" / "plan_page.py"
BROWSERS = (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe")
pytestmark = pytest.mark.skipif(not any(Path(b).exists() for b in BROWSERS), reason="no Edge or Chrome to print with")

ORIGINAL_SIZE = 1600


@pytest.fixture
def page(tmp_path):
    (tmp_path / "refs").mkdir()
    for name in ("pack-front.png", "lettering one.png"):  # noisy on purpose: a photo does not compress as a PNG
        Image.frombytes("RGB", (ORIGINAL_SIZE, ORIGINAL_SIZE), os.urandom(ORIGINAL_SIZE * ORIGINAL_SIZE * 3)).save(tmp_path / "refs" / name)
    html = tmp_path / "计划页.html"
    html.write_text('<html><body><h1>计划页</h1>'
                    '<img src="refs/pack-front.png" style="width:700px"><img loading="lazy" src="refs/lettering%20one.png" style="width:700px">'
                    '</body></html>', encoding="utf-8")
    return html


def run(page: Path, *extra: str):
    return subprocess.run([sys.executable, str(SCRIPT), "pdf", "--page", str(page), *extra], capture_output=True, text=True, timeout=180)


def test_the_pdf_carries_small_copies_and_the_originals_stay_untouched(page):
    originals = {p: p.read_bytes() for p in (page.parent / "refs").iterdir()}
    proc = run(page)
    assert proc.returncode == 0, proc.stderr
    pdf = page.with_suffix(".pdf")
    assert pdf.is_file()
    assert pdf.stat().st_size < 4_000_000  # two ~7.5 MB originals (15 MB of noise) went in; noise is the worst case for JPEG
    assert {p: p.read_bytes() for p in (page.parent / "refs").iterdir()} == originals
    assert str(pdf.stat().st_size // 1024) in proc.stdout or "KB" in proc.stdout or "MB" in proc.stdout  # reports the size


def test_a_pdf_over_the_limit_stops_the_command_and_names_the_largest_images(page):
    proc = run(page, "--limit-mb", "0.001")
    assert proc.returncode != 0
    assert "pack-front.png" in proc.stderr or "lettering one.png" in proc.stderr
    assert "limit" in proc.stderr.lower()

