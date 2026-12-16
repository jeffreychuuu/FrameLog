#!/usr/bin/env python3
"""Align digital reference photos to UTC/local time and optionally build windowed contact sheets."""

import argparse
import json
import subprocess
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from PIL import Image, ImageDraw


def parse_camera_offsets(specs: list[str]) -> list[tuple[str, float]]:
    out = []
    for s in specs or []:
        if "=" not in s:
            continue
        substr, hrs = s.rsplit("=", 1)
        out.append((substr.strip().lower(), float(hrs)))
    return out


def adjust_time(dt_utc: datetime, cam: str, target_tz_hours: float, cam_offsets: list[tuple[str, float]]) -> datetime:
    cam_l = (cam or "").lower()
    for substr, shift in cam_offsets:
        if substr in cam_l:
            return dt_utc + timedelta(hours=shift)
    return dt_utc + timedelta(hours=target_tz_hours)


def load_from_manifest(manifest_path: Path, base_dir: Path | None, target_tz: float, cam_offsets: list[tuple[str, float]]):
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    events = []
    for x in data:
        ct = x.get("createTime") or ""
        if not ct:
            continue
        try:
            dt_utc = datetime.fromisoformat(ct.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            continue
        cam = (x.get("cameraModel") or x.get("cam") or "").strip()
        dt_local = adjust_time(dt_utc, cam, target_tz, cam_offsets)
        raw_p = x.get("path") or x.get("previewPath") or ""
        img_path = Path(raw_p)
        if raw_p and not img_path.is_absolute() and base_dir:
            img_path = base_dir / raw_p
        label_id = x.get("index") or x.get("idx") or x.get("filename") or ""
        events.append((dt_local, str(label_id), cam or x.get("type", ""), img_path))
    return events


def load_from_dir(photo_dir: Path, target_tz: float, cam_offsets: list[tuple[str, float]]):
    cmd = ["exiftool", "-j", "-DateTimeOriginal", "-OffsetTimeOriginal", "-Model", "-GPSLatitude", "-GPSLongitude", str(photo_dir)]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    rows = json.loads(res.stdout)
    events = []
    for r in rows:
        dto = r.get("DateTimeOriginal")
        if not dto:
            continue
        try:
            dt_naive = datetime.strptime(dto[:19], "%Y:%m:%d %H:%M:%S")
        except ValueError:
            continue
        cam = (r.get("Model") or "").strip()
        # If OffsetTimeOriginal is present, convert to UTC first then to target_tz
        off = r.get("OffsetTimeOriginal")
        if off and len(off) >= 6 and off[0] in "+-":
            sign = 1 if off[0] == "+" else -1
            oh, om = int(off[1:3]), int(off[4:6])
            dt_utc = dt_naive - timedelta(minutes=sign * (oh * 60 + om))
            dt_local = adjust_time(dt_utc, cam, target_tz, cam_offsets)
        else:
            dt_local = adjust_time(dt_naive, cam, 0.0, cam_offsets)
        p = Path(r["SourceFile"])
        events.append((dt_local, p.stem, cam, p))
    return events


def build_window_sheet(events, out_path: Path, max_n: int = 28):
    if len(events) > max_n:
        step = len(events) / max_n
        events = [events[int(i * step)] for i in range(max_n)]
    cols = 4
    rows = (len(events) + cols - 1) // cols
    tw, th, pad, lh = 360, 250, 10, 24
    canvas = Image.new("RGB", (cols * (tw + pad) + pad, max(1, rows) * (th + lh + pad) + pad), (20, 20, 20))
    draw = ImageDraw.Draw(canvas)
    for i, (dt_local, idx, cam, p) in enumerate(events):
        r, c = divmod(i, cols)
        x, y = pad + c * (tw + pad), pad + r * (th + lh + pad)
        if p and p.exists():
            try:
                with Image.open(p) as im:
                    im.thumbnail((tw, th))
                    canvas.paste(im.convert("RGB"), (x + (tw - im.width) // 2, y + (th - im.height) // 2))
            except Exception:
                pass
        draw.text((x + 2, y + th + 2), f"{dt_local.strftime('%m-%d %H:%M')} #{idx} {cam[:10]}", fill=(255, 255, 255))
    canvas.save(out_path, quality=82)
    print(f"Saved reference sheet: {out_path} ({len(events)} items)")


def main():
    ap = argparse.ArgumentParser(description="Inspect and align digital reference photo timelines.")
    ap.add_argument("--manifest", nargs="*", default=[], help="Manifest JSON path(s)")
    ap.add_argument("--base-dir", help="Base directory for relative previewPath entries in manifest")
    ap.add_argument("--photo-dir", nargs="*", default=[], help="Digital photo directory path(s)")
    ap.add_argument("--tz-hours", type=float, default=0.0, help="Target local timezone offset from UTC (e.g. 2 for UTC+2)")
    ap.add_argument("--camera-offset-hours", nargs="*", default=[], help="Override shift from manifest UTC for specific camera, e.g. 'GR IV=-4'")
    ap.add_argument("--start", help="Optional filter start ISO datetime (YYYY-MM-DDTHH:MM:SS)")
    ap.add_argument("--end", help="Optional filter end ISO datetime (YYYY-MM-DDTHH:MM:SS)")
    ap.add_argument("--sheet-out", help="Optional output path for windowed contact sheet JPG")
    ap.add_argument("--max-items", type=int, default=28, help="Max items on contact sheet")
    args = ap.parse_args()

    cam_offsets = parse_camera_offsets(args.camera_offset_hours)
    base_dir = Path(args.base_dir) if args.base_dir else None
    events = []
    for mp in args.manifest:
        events.extend(load_from_manifest(Path(mp), base_dir, args.tz_hours, cam_offsets))
    for pd in args.photo_dir:
        events.extend(load_from_dir(Path(pd), args.tz_hours, cam_offsets))

    events.sort(key=lambda e: e[0])
    if args.start:
        t0 = datetime.fromisoformat(args.start)
        events = [e for e in events if e[0] >= t0]
    if args.end:
        t1 = datetime.fromisoformat(args.end)
        events = [e for e in events if e[0] <= t1]

    print(f"Matched {len(events)} digital events")
    buckets = defaultdict(list)
    for e in events:
        k = e[0].strftime("%Y-%m-%d %H:") + f"{(e[0].minute // 15) * 15:02d}"
        buckets[k].append(e)
    for k in sorted(buckets):
        cams = sorted(set(e[2] for e in buckets[k]))
        sample_ids = ", ".join(e[1] for e in buckets[k][:5])
        print(f"  {k} ({len(buckets[k]):2d}) {cams} -> {sample_ids}")

    if args.sheet_out and events:
        out_p = Path(args.sheet_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        build_window_sheet(events, out_p, args.max_items)


if __name__ == "__main__":
    main()
