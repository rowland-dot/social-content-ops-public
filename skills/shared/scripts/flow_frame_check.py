#!/usr/bin/env python3
"""flow_frame_check.py — the frame-by-frame check on a Flow draft, before the owner sees it (plan .scratch/flow-video-skill, issue 12).

Writes the draft's frames at 8 a second into the video's folder (frames/<shot>/frame-0001.png ...) and one contact sheet,
<shot>-contact-sheet.png: the real product photo and the approved still first, then the frames, one second a row. Easel
looks at the sheet to see whether the pack in the clip is still the real, unaltered pack and has not drifted, flipped or
been redrawn. The check compares the pack's look only; nothing here reads, quotes or reports wording printed on a pack
(project rule of 2026-10-23), and no picture is resized or hidden because of it.

It uses ffmpeg (the composer's tool) and Pillow (already a dependency). It never calls the Flow helper or any generator:
a draft that fails is reported, never redone.

Usage:
    flow_frame_check.py <draft.mp4> --product-photo <real product photo> --still <the approved still>
    flow_frame_check.py <draft.mp4> --product-photo ... --still ... --failed --reason "<what drifted, and from which frame>"

--failed (Easel's verdict after looking at the sheet) also writes <shot>-failed.md beside the clip: the reason, every frame
and the sheet, and the owner's three choices. It is printed for the owner. Exit 2 is a refusal, exit 1 an unreadable clip.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

FRAMES_PER_SECOND = 8
THUMB = (144, 256)  # the box a frame, the photo and the still each fit in
GAP = 8


def _die(msg: str, code: int = 2) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


def extract_frames(clip: Path, folder: Path) -> list[Path]:
    """Every move of the clip at 8 frames a second, as PNG files in `folder` (cleared of an earlier check's frames)."""
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("frame-*.png"):
        old.unlink()
    done = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(clip), "-vf", f"fps={FRAMES_PER_SECOND}",
                           str(folder / "frame-%04d.png")], capture_output=True, text=True)
    if done.returncode != 0:
        _die(f"ffmpeg 没能读出 {clip.name} 的画面。 ffmpeg could not read {clip.name}: {done.stderr.strip()}", 1)
    return sorted(folder.glob("frame-*.png"))


def contact_sheet(photo: Path, still: Path, frames: list[Path], out: Path) -> None:
    """One page: the real product photo and the approved still on the first row, then 8 frames (one second) to a row."""
    cols = FRAMES_PER_SECOND
    rows = 1 + -(-len(frames) // cols)
    sheet = Image.new("RGB", (cols * (THUMB[0] + GAP) + GAP, rows * (THUMB[1] + GAP) + GAP), "white")
    draw = ImageDraw.Draw(sheet)

    def place(path: Path, slot: int, label: str | None = None) -> None:
        with Image.open(path) as picture:
            picture = picture.convert("RGB")
            picture.thumbnail(THUMB)
        x, y = GAP + (slot % cols) * (THUMB[0] + GAP), GAP + (slot // cols) * (THUMB[1] + GAP)
        sheet.paste(picture, (x, y))
        if label:
            draw.text((x + 2, y + 2), label, fill="black")

    place(photo, 0, "real product photo")
    place(still, 1, "approved still")
    for n, frame in enumerate(frames):
        place(frame, cols + n)
    sheet.save(out)


def failed_report(clip: Path, frames: list[Path], sheet: Path, reason: str) -> str:
    listing = "\n".join(f"- {f.relative_to(clip.parent).as_posix()}" for f in frames)
    return (f"# {clip.stem}: the draft failed the frame check\n\n"
            f"Clip: {clip.name}\nReason: {reason}\nContact sheet: {sheet.name}\n\n"
            f"## Frames ({len(frames)} at {FRAMES_PER_SECOND} a second)\n\n{listing}\n\n"
            "No credit was spent and nothing was re-rendered. The owner decides: approve this draft, drop the shot, "
            "or say yes to a re-render (a re-render spends credits).\n")


def main() -> int:
    ap = argparse.ArgumentParser(description="Frame-by-frame check of a Flow draft")
    ap.add_argument("clip", help="the draft clip, e.g. outputs/<brand>/<month>/<video>/shot-01.mp4")
    ap.add_argument("--product-photo", required=True, help="the real product photo")
    ap.add_argument("--still", required=True, help="the approved still the clip was made from")
    ap.add_argument("--failed", action="store_true", help="mark the draft failed and write its report")
    ap.add_argument("--reason", help="why the draft failed (required with --failed)")
    args = ap.parse_args()
    if args.failed and not (args.reason or "").strip():
        _die("--failed 需要 --reason。 --failed needs --reason: say what drifted and from which frame.")
    clip, photo, still = Path(args.clip), Path(args.product_photo), Path(args.still)
    for path in (clip, photo, still):
        if not path.is_file():
            _die(f"找不到 {path}。 Not a file: {path}.")
    frames = extract_frames(clip, clip.parent / "frames" / clip.stem)
    sheet = clip.parent / f"{clip.stem}-contact-sheet.png"
    contact_sheet(photo, still, frames, sheet)
    print(f"{clip.stem}: {len(frames)} frames at {FRAMES_PER_SECOND} a second · contact sheet {sheet}")
    if args.failed:
        report = failed_report(clip, frames, sheet, args.reason.strip())
        (clip.parent / f"{clip.stem}-failed.md").write_text(report, encoding="utf-8")
        print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
