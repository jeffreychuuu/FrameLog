#!/usr/bin/env python3
"""Generate labeled contact sheets for a scanned film roll (auto-excluding index prints)."""

import argparse
import os
import re
from pathlib import Path
from PIL import Image, ImageDraw

INDEX_PATTERNS = re.compile(r"(索引圖|索引图|index|contact[_\-\s]?sheet|content[_\-\s]?sheet)", re.IGNORECASE)
IMAGE_EXTS = {".jpg", ".jpeg", ".tif", ".tiff", ".png"}


def is_index_file(filename: str) -> bool:
    return bool(INDEX_PATTERNS.search(filename))


def collect_frames(input_dir: Path, extra_exclude: set[str]):
    frames = []
    excluded = []
    for p in sorted(input_dir.iterdir()):
        if not p.is_file() or p.suffix.lower() not in IMAGE_EXTS:
            continue
        if p.name in extra_exclude or is_index_file(p.name):
            excluded.append(p.name)
            continue
        frames.append(p)
    return frames, excluded


def make_sheet(batch: list[Path], start_idx: int, out_path: Path, cols: int = 4, tw: int = 480, th: int = 340):
    rows = (len(batch) + cols - 1) // cols
    pad, label_h = 12, 28
    canvas = Image.new("RGB", (cols * (tw + pad) + pad, max(1, rows) * (th + label_h + pad) + pad), (24, 24, 24))
    draw = ImageDraw.Draw(canvas)
    for i, path in enumerate(batch):
        r, c = divmod(i, cols)
        x = pad + c * (tw + pad)
        y = pad + r * (th + label_h + pad)
        try:
            with Image.open(path) as im:
                im.thumbnail((tw, th))
                ox = x + (tw - im.width) // 2
                oy = y + (th - im.height) // 2
                canvas.paste(im.convert("RGB"), (ox, oy))
        except Exception as exc:
            draw.text((x + 8, y + 8), f"ERR: {exc}", fill=(255, 80, 80))
        num = start_idx + i
        draw.text((x + 4, y + th + 4), f"#{num:02d}  {path.name}", fill=(255, 255, 255))
    canvas.save(out_path, quality=85)


def main():
    ap = argparse.ArgumentParser(description="Build labeled contact sheets for a film roll.")
    ap.add_argument("--input-dir", required=True, help="Path to scanned film roll folder")
    ap.add_argument("--out-dir", required=True, help="Directory to save contact sheets")
    ap.add_argument("--per-sheet", type=int, default=20, help="Frames per contact sheet (default: 20)")
    ap.add_argument("--exclude", nargs="*", default=[], help="Extra filenames to exclude")
    args = ap.parse_args()

    in_dir = Path(args.input_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    frames, excluded = collect_frames(in_dir, set(args.exclude))
    print(f"Found {len(frames)} film frames in {in_dir}")
    if excluded:
        print(f"Auto-excluded {len(excluded)} index/sheet files: {', '.join(excluded)}")

    for start in range(0, len(frames), args.per_sheet):
        batch = frames[start : start + args.per_sheet]
        end = start + len(batch)
        out_path = out_dir / f"film_sheet_{start + 1:02d}_{end:02d}.jpg"
        make_sheet(batch, start + 1, out_path)
        print(f"Saved {out_path}")


if __name__ == "__main__":
    main()
