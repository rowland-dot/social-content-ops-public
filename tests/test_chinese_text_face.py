"""Chinese text drawn from a font collection file uses its Simplified Chinese face (issue 138).

A collection file (`.ttc`) holds several faces. Pillow, ffmpeg's drawtext and matplotlib all open the first one,
and for the Noto CJK collections the first face is the Japanese one, so Simplified Chinese text such as 复配 and
素颜出门 comes out in Japanese glyph shapes (the 门 above all). The face is chosen by family name (the family that
ends in "SC"), never by a fixed index; a single-font file and a collection with no such face load as before.

Seams (the issue's "Agreed seams"): each loader that draws text, observed through the font it hands back or the
pixels it draws, never through its internals. Expected values come from an independent source: the collection's
own face 2 loaded with an explicit index, and literal family names.

The Noto CJK collections are installed only in WSL (/usr/share/fonts/opentype/noto/); tests that need one skip
with a stated reason where it is missing (CI runners, Windows).
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SHARED = ROOT / "skills" / "shared" / "scripts"
NOTO_DIR = Path("/usr/share/fonts/opentype/noto")
NOTO_SANS = NOTO_DIR / "NotoSansCJK-Regular.ttc"
NOTO_SERIF_BOLD = NOTO_DIR / "NotoSerifCJK-Bold.ttc"
DEJAVU = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
WORDS = "复配 素颜出门"
SIZE = 48
SC_FACE = 2  # Noto CJK collections list JP, KR, SC, TC, HK (0 to 4), then the Mono faces

# (collection file, family its Simplified Chinese face must report)
COLLECTIONS = [
    pytest.param(NOTO_SANS, "Noto Sans CJK SC", id="NotoSansCJK-Regular.ttc"),
    pytest.param(NOTO_SERIF_BOLD, "Noto Serif CJK SC", id="NotoSerifCJK-Bold.ttc"),
]

needs_noto = pytest.mark.skipif(not NOTO_SANS.is_file() or not NOTO_SERIF_BOLD.is_file(),
                                reason="the Noto CJK collections are installed only in WSL")


def load_script(name: str, path: Path):
    sys.path.insert(0, str(SHARED))  # a script run from its folder finds its sibling scripts; an import by path does not
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pixels(font) -> bytes:
    image = Image.new("L", (640, 120), 0)
    ImageDraw.Draw(image).text((10, 10), WORDS, font=font, fill=255)
    return image.tobytes()


# ---- the loaders: each is (path, size) -> the font it draws with -------------------------------------------

def xhs_load_font(path, size):
    module = load_script("xhs_text_on_image", ROOT / "skills/builtin/xhs-note-creator/scripts/text_on_image.py")
    return module.load_font(str(path), size)


def image_ops_load_font(path, size):
    return load_script("image_ops", SHARED / "image_ops.py")._load_font(str(path), size)


def meme_ops_fit_font(path, size):
    module = load_script("meme_ops", SHARED / "meme_ops.py")
    _, draw_module, _ = module._require_pillow()
    draw = draw_module.Draw(Image.new("RGB", (640, 120)))
    font, _lines = module._fit_font(draw, WORDS, str(path), 10_000, size)  # a wide box: the start size is kept
    return font


def paper_explainer_label_font(path, size):
    module = load_script("paper_explainer_render_slides", ROOT / "skills/builtin/paper-explainer/scripts/render_slides.py")
    return module._label_font(size, str(path))


LOADERS = [
    pytest.param(xhs_load_font, id="xhs-note-creator load_font"),
    pytest.param(image_ops_load_font, id="shared image_ops _load_font"),
    pytest.param(meme_ops_fit_font, id="shared meme_ops _fit_font"),
    pytest.param(paper_explainer_label_font, id="paper-explainer slide renderer"),
]


@needs_noto
@pytest.mark.parametrize("loader", LOADERS)
@pytest.mark.parametrize("path, family", COLLECTIONS)
def test_a_noto_collection_is_drawn_with_its_simplified_chinese_face(loader, path, family):
    font = loader(path, SIZE)
    assert font.getname()[0] == family
    assert pixels(font) == pixels(ImageFont.truetype(str(path), SIZE, index=SC_FACE))
    assert pixels(font) != pixels(ImageFont.truetype(str(path), SIZE, index=0))  # the Japanese face draws 门 differently


@needs_noto
@pytest.mark.parametrize("path, family", COLLECTIONS)
def test_typed_words_are_set_in_the_simplified_chinese_face(path, family, tmp_path):
    module = load_script("xhs_text_on_image_typed", ROOT / "skills/builtin/xhs-note-creator/scripts/text_on_image.py")
    style = {"font_file": str(path), "fill": "#FFFFFF", "outline_width": 0, "outline_color": "#000000",
             "shadow": None, "sizes": {"main title": SIZE}}
    block = {"text": WORDS, "level": "main title", "at": [0.5, 0.5]}
    out, record = module.set_typed_words(Image.new("RGB", (640, 120), (0, 0, 0)), style, [block])
    assert record["font_file"] == str(path)  # the record keeps writing the styling's font_file as it is

    def reference(index):
        image = Image.new("RGB", (640, 120), (0, 0, 0))
        font = ImageFont.truetype(str(path), SIZE, index=index)
        ImageDraw.Draw(image).multiline_text((320, 60), WORDS, font=font, fill=(255, 255, 255), anchor="mm", align="center")
        return image.tobytes()

    assert out.tobytes() == reference(SC_FACE)
    assert out.tobytes() != reference(0)


needs_dejavu = pytest.mark.skipif(not DEJAVU.is_file(), reason="DejaVu Sans is not installed on this machine")


@needs_dejavu
@pytest.mark.parametrize("loader", LOADERS)
def test_a_single_font_file_loads_exactly_as_before(loader):
    font = loader(DEJAVU, SIZE)
    assert font.getname()[0] == "DejaVu Sans"
    assert pixels(font) == pixels(ImageFont.truetype(str(DEJAVU), SIZE))


@needs_dejavu
@pytest.mark.parametrize("loader", LOADERS)
def test_a_collection_with_no_simplified_chinese_face_keeps_its_first_face(loader, tmp_path):
    from fontTools.ttLib import TTCollection, TTFont

    plain = TTFont(str(DEJAVU))
    other = TTFont(str(DEJAVU))
    for record in other["name"].names:  # a second face that is not Chinese either: no family ends in "SC"
        if record.nameID in (1, 16):
            record.string = "Test Family TC"
    collection = TTCollection()
    collection.fonts = [plain, other]
    path = tmp_path / "NoSimplifiedChinese.ttc"
    collection.save(str(path))

    font = loader(path, SIZE)
    assert font.getname()[0] == "DejaVu Sans"  # face 0
    assert pixels(font) == pixels(ImageFont.truetype(str(path), SIZE))


# ---- ffmpeg drawtext: no face index exists, so the face is chosen by the font's family name ------------------------

import shutil
import subprocess

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                  reason="ffmpeg is not installed on this machine")


def make_inputs(folder: Path) -> dict[str, Path]:
    clip, audio, image = folder / "clip.mp4", folder / "tone.wav", folder / "photo.png"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=320x568:d=1",
                    "-pix_fmt", "yuv420p", str(clip)], check=True, timeout=60)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:d=1", str(audio)],
                   check=True, timeout=60)
    Image.new("RGB", (320, 568), (30, 30, 30)).save(image)
    return {"clip": clip, "audio": audio, "image": image}


def drawtext_filters(script: str, argv: list[str], monkeypatch) -> list[str]:
    """Run one command of a shared script for real; return every drawtext filter it handed to ffmpeg."""
    module = load_script(f"route_{script}", SHARED / f"{script}.py")
    handed: list[str] = []
    real_run = module._run

    def recording_run(cmd, *args, **kwargs):
        handed.extend(part for part in cmd if "drawtext=" in part)
        return real_run(cmd, *args, **kwargs)

    monkeypatch.setattr(module, "_run", recording_run)
    monkeypatch.setattr(sys, "argv", [f"{script}.py", *argv])
    assert module.main() in (0, None)
    return handed


def route_argv(route: str, inputs: dict[str, Path], out: Path, font: Path) -> tuple[str, list[str]]:
    if route == "intro_outro":
        return route, ["card", "--title", "复配", "--subtitle", "素颜出门", "--size", "320x568", "--duration", "1",
                       "-o", str(out), "--font", str(font)]
    if route == "audio_viz":
        return route, ["render", "-i", str(inputs["audio"]), "-o", str(out), "--mode", "bars", "--size", "320x568",
                       "--title", "复配素颜出门", "--font", str(font)]
    if route == "slideshow":
        return route, ["build", "-i", str(inputs["image"]), "-o", str(out), "--size", "320x568", "--per", "1",
                       "--no-kenburns", "--captions", "复配素颜出门", "--font", str(font)]
    return "video_ops", ["text", "-i", str(inputs["clip"]), "-o", str(out), "--text", "复配素颜出门", "--font", str(font)]


ROUTES = ["intro_outro", "audio_viz", "slideshow", "video_ops"]


@needs_noto
@needs_ffmpeg
@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("path, family", COLLECTIONS)
def test_drawtext_given_a_noto_collection_selects_the_simplified_chinese_family(route, path, family, tmp_path, monkeypatch):
    script, argv = route_argv(route, make_inputs(tmp_path), tmp_path / "out.mp4", path)
    filters = drawtext_filters(script, argv, monkeypatch)
    assert filters, "the command handed no drawtext filter to ffmpeg"
    for text_filter in filters:
        assert family in text_filter
        assert "fontfile=" not in text_filter  # the collection file itself would open its first (Japanese) face


@needs_ffmpeg
@needs_dejavu
@pytest.mark.parametrize("route", ROUTES)
def test_drawtext_given_a_single_font_file_keeps_the_font_file_path(route, tmp_path, monkeypatch):
    script, argv = route_argv(route, make_inputs(tmp_path), tmp_path / "out.mp4", DEJAVU)
    for text_filter in drawtext_filters(script, argv, monkeypatch):
        assert f"fontfile='{DEJAVU}'" in text_filter


def frame_through(clip: Path, video_filter: str, png: Path) -> bytes:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(clip), "-vf", video_filter, "-frames:v", "1",
                    "-update", "1", str(png)], check=True, timeout=60)
    return Image.open(png).convert("RGB").tobytes()


@needs_noto
@needs_ffmpeg
@pytest.mark.parametrize("path, family", COLLECTIONS)
def test_the_drawn_frame_differs_from_the_one_the_collection_file_gives_by_itself(path, family, tmp_path, monkeypatch):
    inputs = make_inputs(tmp_path)
    script, argv = route_argv("video_ops", inputs, tmp_path / "out.mp4", path)
    (handed,) = drawtext_filters(script, argv, monkeypatch)
    # the same filter drawn the way it was before: the collection as the font file, which opens face 0 (Japanese)
    first_face = f"drawtext=fontfile='{path}'" + handed[handed.index("':text=") + 1:]
    assert frame_through(inputs["clip"], handed, tmp_path / "sc.png") != frame_through(inputs["clip"], first_face, tmp_path / "jp.png")
    # the family and style the filter names are, for fontconfig, this file's Simplified Chinese face
    name = handed[handed.index("font='") + len("font='"):handed.index("':text=")].replace("\\:", ":")
    if shutil.which("fc-match"):
        found = subprocess.run(["fc-match", "-f", "%{file}|%{index}", name], capture_output=True, text=True).stdout
        assert found == f"{path}|{SC_FACE}"


@needs_noto
@needs_ffmpeg
def test_a_collection_that_fontconfig_does_not_know_keeps_the_font_file_path(tmp_path, monkeypatch):
    # a copy outside the system font folders: naming the family would draw the installed file's face, not this file's
    copy = tmp_path / "NotoSansCJK-Regular.ttc"
    shutil.copy(NOTO_SANS, copy)
    script, argv = route_argv("video_ops", make_inputs(tmp_path), tmp_path / "out.mp4", copy)
    for text_filter in drawtext_filters(script, argv, monkeypatch):
        assert f"fontfile='{copy}'" in text_filter


# ---- matplotlib: the family the file reports is the first face's, so the Simplified Chinese family is named --------

def chart_font_families(candidates, monkeypatch):
    module = load_script("infographic_gif_chart", ROOT / "skills/builtin/infographic/scripts/gif_chart.py")
    monkeypatch.setattr(module, "_CN_FONT_CANDIDATES", [str(path) for path in candidates])
    module._setup_font()
    return list(module.plt.rcParams["font.sans-serif"])


@needs_noto
@pytest.mark.parametrize("path, family", COLLECTIONS)
def test_the_chart_s_first_sans_serif_family_is_the_simplified_chinese_one(path, family, monkeypatch):
    # only the Noto CJK collection is available (no WenQuanYi), as on this PC
    assert chart_font_families([path], monkeypatch)[0] == family


@needs_dejavu
def test_the_chart_keeps_the_family_a_single_font_file_reports(monkeypatch):
    assert chart_font_families([DEJAVU], monkeypatch)[0] == "DejaVu Sans"
