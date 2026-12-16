#!/usr/bin/env python3
"""Batch-write FilmTag-compatible EXIF, XMP, and GPS via local-SSD staging and single exiftool batch."""

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def pascal_film(name: str) -> str:
    return "".join(w.capitalize() for w in re.split(r"[^a-zA-Z0-9]+", name) if w)


def load_catalog(cfg: dict, job_path: Path) -> dict:
    raw = cfg.get("gearCatalogPath")
    candidates = []
    if raw:
        p = Path(raw)
        candidates.append(p if p.is_absolute() else (job_path.parent / p))
    candidates.append(Path(__file__).resolve().parent.parent / "data.json")
    for c in candidates:
        if c.exists():
            return json.loads(c.read_text(encoding="utf-8"))
    return {}


def hydrate_defaults(d: dict, catalog: dict) -> dict:
    d = json.loads(json.dumps(d))
    cam_model = (d.get("camera") or {}).get("model", "")
    if cam_model and catalog.get("cameras"):
        for c in catalog["cameras"]:
            if c["model"].lower() == cam_model.lower():
                d["camera"]["make"] = d["camera"].get("make") or c["make"]
                if d["camera"].get("shutter") is None:
                    d["camera"]["shutter"] = c.get("shutter")
                if not (d.get("lens") or {}).get("name") and c.get("lenses"):
                    d["lens"] = c["lenses"][0]
                break
    film_name = (d.get("film") or {}).get("name", "")
    if film_name and catalog.get("films"):
        for f in catalog["films"]:
            if f["name"].lower() == film_name.lower():
                d["film"]["iso"] = d["film"].get("iso") or f["iso"]
                break
    return d


def resolve_output_dir(cfg: dict) -> tuple[Path, bool]:
    input_dir = Path(cfg["inputDir"])
    out_cfg = cfg.get("output") or {}
    mode = out_cfg.get("mode", "subfolder")
    if mode == "in_place":
        return input_dir, True
    if out_cfg.get("outputDir"):
        return Path(out_cfg["outputDir"]), False
    sub = out_cfg.get("outputSubfolder") or "FrameLog"
    return input_dir / sub, False


def main():
    ap = argparse.ArgumentParser(description="Write FilmTag EXIF/XMP/GPS metadata using local SSD staging.")
    ap.add_argument("--job", required=True, help="Path to filmtag job JSON")
    ap.add_argument("--gps-only", action="store_true", help="Only write GPS coordinates (preserving original digital camera EXIF)")
    ap.add_argument("--dry-run", action="store_true", help="Print planned filenames and metadata without writing")
    args = ap.parse_args()

    job_path = Path(args.job).resolve()
    cfg = json.loads(job_path.read_text(encoding="utf-8"))
    catalog = load_catalog(cfg, job_path)
    d = hydrate_defaults(cfg["defaults"], catalog)

    input_dir = Path(cfg["inputDir"])
    out_dir, is_in_place = resolve_output_dir(cfg)
    gps_only = args.gps_only or (cfg.get("output") or {}).get("gpsOnly", False)
    rename_files = False if gps_only else (cfg.get("output") or {}).get("renameFiles", True)
    numbering = (cfg.get("output") or {}).get("numbering", "chronological")

    artist = d["artist"]
    cam_make = d["camera"]["make"]
    cam_model = d["camera"]["model"]
    cam_shutter = d["camera"].get("shutter")
    film_name = d["film"]["name"]
    film_iso = str(d["film"]["iso"])
    lab = d["lab"]
    process = d["process"]
    pushpull = d["pushpull"]
    scanner = d["scanner"]
    public_desc = d.get("publicDesc", True)
    tz = d.get("timezone", "+08:00")

    film_prefix = pascal_film(film_name)
    software = f"{scanner} (FilmTag by Jeffrey Chu)"
    copyright_str = f"FilmTag by Jeffrey Chu | Processed by {lab} ({process}) | Scanned via {scanner}"
    credit_str = f"Processed by {lab} ({process}) | Scanned via {scanner}"
    xmp_label = f"{film_name} ({pushpull})"

    frames = list((cfg.get("overrides") or {}).get("frames", {}).items())
    if not frames:
        raise SystemExit("No frames found in overrides.frames")

    if numbering == "chronological":
        frames.sort(key=lambda kv: (kv[1]["date"], kv[1]["time"], -int(kv[0]) if kv[0].isdigit() else kv[0]))
    else:
        frames.sort(key=lambda kv: int(kv[0]) if kv[0].isdigit() else kv[0])

    plan = []
    for seq, (k, fr) in enumerate(frames, start=1):
        src = input_dir / fr["file"]
        if not src.exists():
            raise FileNotFoundError(f"Missing source file: {src}")
        ext = src.suffix.lower().lstrip(".")
        if rename_files:
            num = seq if numbering == "chronological" else int(k)
            new_name = f"{film_prefix}_{fr['date'].replace('-', '')}{fr['time'].replace(':', '')}_{num:02d}.{ext}"
        else:
            new_name = fr["file"]
        plan.append((seq, k, src, new_name, fr))

    if args.dry_run:
        print(f"[DRY RUN] Would write {len(plan)} files to {out_dir} (in_place={is_in_place}):")
        for seq, k, src, new_name, fr in plan:
            lens = (fr.get("lens") or d["lens"])["name"]
            print(f"  {seq:02d}. {src.name} -> {new_name} | {fr['date']} {fr['time']}{tz} | {lens}")
        return

    # Stage on local SSD temp dir for fast single-process exiftool batch execution
    tmp_dir = Path(tempfile.mkdtemp(prefix="filmtag_stage_"))
    try:
        argfile = tmp_dir / "exiftool_batch.args"
        arg_lines = []
        staged_pairs = []

        for seq, k, src, new_name, fr in plan:
            staged = tmp_dir / new_name
            shutil.copy2(src, staged)
            staged_pairs.append((staged, out_dir / new_name, src))

            rot = fr.get("rotate")
            jpegtran_bin = shutil.which("jpegtran")
            if rot in (90, 180, 270) and jpegtran_bin:
                rot_tmp = tmp_dir / f".rot_{new_name}"
                subprocess.run(
                    [jpegtran_bin, "-rotate", str(rot), "-copy", "all", "-outfile", str(rot_tmp), str(staged)],
                    check=True,
                )
                rot_tmp.replace(staged)

            lens = fr.get("lens") or d["lens"]
            lens_name = lens["name"]
            focal = str(lens["focal"])
            aperture = str(lens["aperture"])

            exif_dt = f"{fr['date'].replace('-', ':')} {fr['time']}:00"
            xmp_dt = f"{fr['date']}T{fr['time']}:00{tz}"

            desc_parts = []
            if public_desc:
                desc_parts.append("FilmTag by Jeffrey Chu")
            desc_parts.append(f"Photo by {artist}")
            desc_parts.append(f"Camera: {cam_model} ({lens_name})")
            desc_parts.append(f"Film: {film_name} (ISO {film_iso})")
            if cam_shutter:
                desc_parts.append(f"Shutter: {cam_shutter}")
            desc_parts.append(f"Lab: {lab}")
            desc_parts.append(f"Process: {process} ({pushpull})")
            desc_parts.append(f"Scanner: {scanner}")
            img_desc = " | ".join(desc_parts)

            uc = (
                f"Artist: {artist} | Camera: {cam_model} | Lens: {lens_name}"
                f" | Film Stock: {film_name} (ISO {film_iso})"
                f" | Lab: {lab} | Process: {process} | Exposure: {pushpull}"
            )
            if cam_shutter:
                uc += f" | Shutter: {cam_shutter}"
            uc += f" | Scanner: {scanner}"

            if gps_only:
                file_args = ["-overwrite_original", "-charset", "utf8"]
            else:
                file_args = [
                    "-overwrite_original",
                    "-charset", "utf8",
                    f"-EXIF:Make={cam_make}",
                    f"-EXIF:Model={cam_model}",
                    f"-EXIF:Artist={artist}",
                    f"-EXIF:Software={software}",
                    f"-EXIF:ModifyDate={exif_dt}",
                    f"-EXIF:DateTimeOriginal={exif_dt}",
                    f"-EXIF:CreateDate={exif_dt}",
                    f"-EXIF:OffsetTime={tz}",
                    f"-EXIF:OffsetTimeOriginal={tz}",
                    f"-EXIF:OffsetTimeDigitized={tz}",
                    f"-EXIF:ISO={film_iso}",
                    f"-EXIF:LensModel={lens_name}",
                    f"-EXIF:FocalLength={focal}",
                    f"-EXIF:FNumber={aperture}",
                    f"-EXIF:MaxApertureValue={aperture}",
                    f"-EXIF:ApertureValue={aperture}",
                    f"-EXIF:ImageDescription={img_desc}",
                    f"-EXIF:Copyright={copyright_str}",
                    f"-EXIF:UserComment={uc}",
                    f"-XMP-xmp:Label={xmp_label}",
                    f"-XMP-dc:Creator={artist}",
                    f"-XMP-photoshop:Credit={credit_str}",
                    f"-XMP-photoshop:Instructions={process} ({pushpull})",
                    f"-XMP-xmp:CreateDate={xmp_dt}",
                    f"-XMP-photoshop:DateCreated={xmp_dt}",
                    f"-XMP-dc:Description={img_desc}",
                ]
                if cam_shutter:
                    file_args.extend([
                        f"-EXIF:ExposureTime={cam_shutter}",
                        f"-EXIF:ShutterSpeedValue={cam_shutter}",
                    ])
            if rot in (90, 180, 270):
                if jpegtran_bin:
                    file_args.append("-EXIF:Orientation#=1")
                else:
                    orient_map = {90: 6, 180: 3, 270: 8}
                    file_args.append(f"-EXIF:Orientation#={orient_map[rot]}")

            gps = fr.get("gps")
            if gps and gps.get("lat") is not None and gps.get("lng") is not None:
                lat = float(gps["lat"])
                lng = float(gps["lng"])
                file_args.extend([
                    f"-EXIF:GPSLatitude={abs(lat)}",
                    f"-EXIF:GPSLatitudeRef={'N' if lat >= 0 else 'S'}",
                    f"-EXIF:GPSLongitude={abs(lng)}",
                    f"-EXIF:GPSLongitudeRef={'E' if lng >= 0 else 'W'}",
                ])

            file_args.append(str(staged))
            file_args.append("-execute")
            arg_lines.extend(file_args)

        argfile.write_text("\n".join(arg_lines) + "\n", encoding="utf-8")
        print(f"Running single-process exiftool batch on {len(staged_pairs)} staged files...")
        res = subprocess.run(["exiftool", "-@", str(argfile)], capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"exiftool batch failed:\n{res.stderr}\n{res.stdout}")

        out_dir.mkdir(parents=True, exist_ok=True)
        for staged, dst, src in staged_pairs:
            shutil.copy2(staged, dst)
            if is_in_place and dst != src and src.exists():
                src.unlink()

        print(f"SUCCESS: wrote {len(staged_pairs)} files to {out_dir}")
        # Verify first and last file
        samples = [str(staged_pairs[0][1])]
        if len(staged_pairs) > 1:
            samples.append(str(staged_pairs[-1][1]))
        ver = subprocess.run(
            ["exiftool", "-Make", "-Model", "-LensModel", "-FocalLength", "-FNumber", "-ISO", "-DateTimeOriginal", "-OffsetTimeOriginal", "-GPSPosition", "-Software"] + samples,
            capture_output=True, text=True
        )
        print(ver.stdout.strip())
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
