"""Finished Flow clips go through Easel's composer to each platform's size (plan .scratch/flow-video-skill, issue 13).

Seam: the `flow-finish` command line of skills/builtin/auto-short-video/scripts/assemble.py, run for real (ffmpeg) on
short clips this file makes itself, named the way the Flow draft and upscale passes save them (shot-<n>.mp4,
shot-<n>-1080p.mp4). Easel reads a brand's profile and passes the platform's shape and caption size as
command-line values; the two brands here are made up and differ only in the values passed. No real brand appears here.
What a user sees is what is checked: the finished file's folder and size, the product still in the cropped picture,
the voice-over, music and captions in the file. Expected sizes are literals (3:4 of 270 wide is 360 high,
4:5 is 338), never recomputed from the composer.
Needs ffmpeg and ffprobe; skipped where they are not installed.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/builtin/auto-short-video/scripts/assemble.py"

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg/ffprobe not installed")

VOICE_HZ, MUSIC_HZ = 1000, 200
CLIP_W, CLIP_H = 270, 480  # a 9:16 clip, as Flow returns (small so the test is quick)
PRODUCT_BOX = (110, 20, 50, 80)  # x, y, w, h of the red "product" near the top of the clip


def _ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


def _clip(path: Path, w: int = CLIP_W, h: int = CLIP_H, seconds: float = 2.0, box=None) -> Path:
    """A silent black clip with an optional red box standing for the product (Flow clips are silent)."""
    vf = "null" if box is None else "drawbox=x={}:y={}:w={}:h={}:color=red:t=fill".format(*box)
    _ff("-f", "lavfi", "-i", f"color=c=black:s={w}x{h}:r=25:d={seconds}", "-vf", vf,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(path))
    return path


def _tone(path: Path, hz: int, seconds: float) -> Path:
    _ff("-f", "lavfi", "-i", f"sine=frequency={hz}:duration={seconds}", str(path))
    return path


def _probe(path: Path, entries: str, stream: str = "v:0") -> list[str]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", stream, "-show_entries", entries,
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout
    return out.strip().split(",")


def _size(path: Path) -> tuple[int, int]:
    w, h = _probe(path, "stream=width,height")
    return int(w), int(h)


def _frame(path: Path, at: float) -> np.ndarray:
    """One picture of the file as rows of RGB pixels."""
    w, h = _size(path)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(at), "-i", str(path), "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.uint8).reshape(h, w, 3)


def _band_db(path: Path, hz: int, start: float, length: float = 1.0) -> float:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-ss", str(start), "-t", str(length), "-i", str(path), "-vn",
                        "-af", f"bandpass=f={hz}:width_type=h:w=20,volumedetect", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"mean_volume: (-?[\d.]+|-inf) dB", r.stderr)
    return float("-inf") if not m or m.group(1) == "-inf" else float(m.group(1))


@pytest.fixture
def video(tmp_path):
    """A video's folder: storyboard.json as storyboard_page.py writes it, and the saved clips in flow/."""
    folder = tmp_path / "outputs" / "madeup-brand" / "jar-video"
    (folder / "flow").mkdir(parents=True)
    (folder / "storyboard.json").write_text(json.dumps({"shots": [
        {"number": 1, "seconds": 2, "voice_over": "Slow push-in on the jar"},
        {"number": 2, "seconds": 2, "voice_over": "Then a gentle orbit"}]}), encoding="utf-8")
    _clip(folder / "flow" / "shot-1.mp4", w=136, h=240)  # the 360p draft
    _clip(folder / "flow" / "shot-1-1080p.mp4", box=PRODUCT_BOX)  # the upscaled copy of shot 1: the one to use
    _clip(folder / "flow" / "shot-2.mp4")  # shot 2 was never upscaled: its draft is used
    folder_media = {"voice": _tone(tmp_path / "voice.wav", VOICE_HZ, 2.0),
                    "music": _tone(tmp_path / "music.wav", MUSIC_HZ, 6.0)}
    return folder, folder_media


def _finish(folder: Path, platform: str, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "flow-finish", "--storyboard", str(folder / "storyboard.json"),
         "--clips-dir", str(folder / "flow"), "--platform", platform, *extra],
        capture_output=True, text=True, cwd=ROOT)


# --- Seam 1: saved clips named by shot become a finished video with voice-over, music and captions ----------

def test_saved_flow_clips_become_a_finished_video_with_voice_over_music_and_captions_in_the_videos_folder(video):
    folder, media = video
    done = _finish(folder, "Douyin", "--narration", str(media["voice"]), "--bgm", str(media["music"]))
    assert done.returncode == 0, done.stderr[-800:]
    final = folder / "final-Douyin.mp4"
    assert final.is_file(), "the finished file lands in the video's own folder"
    assert float(_probe(final, "format=duration", stream="v:0")[0]) == pytest.approx(4.0, abs=0.3)
    assert _size(final) == (270, 480), "no shape given: the clip's own 9:16 size, from shot 1's upscaled clip, not its 360p draft"
    assert _band_db(final, VOICE_HZ, 0.3) > -50, "voice-over is in the file"
    assert _band_db(final, VOICE_HZ, 2.8) < -50, "and ends where the voice-over ends"
    assert _band_db(final, MUSIC_HZ, 2.8) > -50, "music keeps playing after the voice-over"
    captions = _frame(final, 0.5)[int(480 * 0.7):, :, :].min(axis=2)  # the lower part of a black picture
    assert (captions > 200).sum() > 30, "captions are burned in: white pixels where the picture was black"


# --- Seam 2: 3:4 and 4:5 feed versions are cropped from the 9:16 clip; a 9:16 platform keeps the clip's size -------

def _product_rows(final: Path, at: float = 0.5) -> int:
    """How many picture rows still show the red product."""
    frame = _frame(final, at).astype(int)
    red = (frame[:, :, 0] > 180) & (frame[:, :, 1] < 80) & (frame[:, :, 2] < 80)
    return int(red.any(axis=1).sum())


@pytest.mark.parametrize("ratio, size", [("4:5", (270, 338)), ("3:4", (270, 360)), ("9:16", (270, 480))])
def test_feed_versions_are_cropped_from_the_9_16_clip_and_a_9_16_platform_gets_the_clips_own_size(video, ratio, size):
    folder, _ = video
    done = _finish(folder, "Feed", "--aspect", ratio)
    assert done.returncode == 0, done.stderr[-800:]
    assert _size(folder / "final-Feed.mp4") == size


def test_the_crop_keeps_the_product_in_frame_when_it_is_off_centre(video):
    folder, _ = video
    assert _finish(folder, "Feed", "--aspect", "4:5").returncode == 0
    assert _product_rows(folder / "final-Feed.mp4") == pytest.approx(29, abs=2), "a centred crop of a product near the top loses most of it"
    done = _finish(folder, "Feed", "--aspect", "4:5", "--focus", "1=0.5,0.15", "-o", str(folder / "final-focused.mp4"))
    assert done.returncode == 0, done.stderr[-800:]
    assert _product_rows(folder / "final-focused.mp4") == pytest.approx(80, abs=2), "with the product's place given, all of it stays in frame"


# --- Seam 3: shape and caption size are the values passed in; two brands that pass different ones get different videos ---

BRAND_A = ("Aurelia Tea", ["--aspect", "4:5", "--sub-size", "24"])
BRAND_B = ("Northwind Gear", ["--aspect", "3:4", "--sub-size", "40"])


def _caption_rows(final: Path) -> int:
    """How many picture rows in the lower part of the (black) picture carry white caption pixels."""
    lower = _frame(final, 0.5)[int(_size(final)[1] * 0.6):].min(axis=2)
    return int((lower > 200).any(axis=1).sum())


def test_two_brands_passing_different_shapes_and_caption_sizes_get_different_videos(video):
    folder, _ = video
    for name, values in (BRAND_A, BRAND_B):
        done = _finish(folder, "小红书", *values, "-o", str(folder / f"final-{name}.mp4"))
        assert done.returncode == 0, done.stderr[-800:]
    a, b = folder / "final-Aurelia Tea.mp4", folder / "final-Northwind Gear.mp4"
    assert (_size(a), _size(b)) == ((270, 338), (270, 360)), "4:5 for one brand, 3:4 for the other"
    assert _caption_rows(b) > 1.5 * _caption_rows(a), "40 px captions against 24 px"


def test_a_shape_that_is_not_a_width_to_height_pair_is_refused_and_nothing_is_written(video):
    folder, _ = video
    done = _finish(folder, "Feed", "--aspect", "square")
    assert done.returncode != 0 and "square" in done.stderr
    assert not list(folder.glob("final-*"))


def test_no_brand_name_is_written_into_the_composer():
    engine = SCRIPT.read_text(encoding="utf-8").casefold()
    for name in (BRAND_A[0], BRAND_B[0]):
        assert name.casefold() not in engine and name.split()[0].casefold() not in engine
