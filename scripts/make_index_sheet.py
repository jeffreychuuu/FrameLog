#!/usr/bin/env python3
"""Generate a FilmTag-compatible Content Sheet (索引樣片) JPEG from processed frames.

Mirrors FilmTag's src/modules/process.js generateContentSheet():
- Canvas 6774x4492 (#ebebeb), up to 40 frames, grid chosen by calculateGrid()
- White cells with `#NN` top-left labels; portrait frames rotated 90° clockwise
- Footer with film (ISO), camera + resolved lenses, lab, and date range
"""

import argparse
import json
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

INDEX_PATTERNS = re.compile(
    r"(索引圖|索引图|index[_\-\s]?sheet|contact[_\-\s]?sheet|content[_\-\s]?sheet|FrameLog_index)",
    re.IGNORECASE,
)
IMAGE_EXTS = {".jpg", ".jpeg", ".tif", ".tiff", ".png"}
DEFAULT_RESOLUTION = [6774, 4492]


def is_index_file(filename: str) -> bool:
    return bool(INDEX_PATTERNS.search(filename))


def load_font(size: int, bold: bool = False):
    candidates = (
        ["/System/Library/Fonts/Helvetica.ttc", "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"]
        if bold
        else ["/System/Library/Fonts/Helvetica.ttc", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    )
    for p in candidates:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default()


def measure(draw: ImageDraw.ImageDraw, text: str, font) -> float:
    return draw.textlength(text, font=font)


def calculate_grid(n: int, cw: int, ch: int, mx: int, my_t: int, my_b: int, cg: int, rg: int):
    n = min(n, 40)
    if n <= 0:
        return 1, 1
    uw = max(cw - 2 * mx, 1)
    uh = max(ch - my_t - my_b, 1)
    min_cell = 120
    best = (1, 1, float("inf"))
    for cols in range(1, 21):
        rows = (n + cols - 1) // cols
        cell_w = (uw - (cols - 1) * cg) / cols
        cell_h = (uh - (rows - 1) * rg) / rows
        if cell_w < min_cell or cell_h < min_cell:
            continue
        aspect = cw / ch
        score = abs(cell_w / cell_h - aspect) + 0.05 * (cols * rows - n)
        if score < best[2]:
            best = (cols, rows, score)
    return best[0], best[1]


def resolve_output_dir(cfg: dict) -> Path:
    input_dir = Path(cfg["inputDir"])
    out_cfg = cfg.get("output") or {}
    if out_cfg.get("mode") == "in_place":
        return input_dir
    if out_cfg.get("outputDir"):
        return Path(out_cfg["outputDir"])
    return input_dir / (out_cfg.get("outputSubfolder") or "FrameLog")


def load_catalog(cfg: dict, job_path: Path) -> dict:
    raw = cfg.get("gearCatalogPath")
    candidates = []
    if raw:
        p = Path(raw)
        candidates.append(p if p.is_absolute() else (job_path.parent / p))
    candidates.append(Path(__file__).resolve().parent.parent / "data.json")
    for c in candidates:
        if c.exists():
            try:
                return json.loads(c.read_text(encoding="utf-8"))
            except Exception:
                pass
    return {}


def collect_roll_meta(cfg: dict, catalog: dict):
    d = cfg.get("defaults") or {}
    cam = d.get("camera") or {}
    film = d.get("film") or {}
    default_lens = d.get("lens") or {}
    lab = d.get("lab", "")

    cam_make = cam.get("make", "")
    cam_model = cam.get("model", "")
    if cam_model and catalog.get("cameras"):
        for c in catalog["cameras"]:
            if c.get("model", "").lower() == cam_model.lower():
                cam_make = cam_make or c.get("make", "")
                break
    film_name = film.get("name", "")
    film_iso = film.get("iso", "")
    if film_name and catalog.get("films"):
        for f in catalog["films"]:
            if f.get("name", "").lower() == film_name.lower():
                film_iso = film_iso or f.get("iso", "")
                break

    frames = list((cfg.get("overrides") or {}).get("frames", {}).items())
    frames.sort(key=lambda kv: kv[0])
    lens_names = []
    dates = []
    for _, fr in frames:
        fl = fr.get("lens") or default_lens
        name = fl.get("name", "") if isinstance(fl, dict) else ""
        if name and name not in lens_names:
            lens_names.append(name)
        if fr.get("date"):
            dates.append(fr["date"])
    if not lens_names and default_lens.get("name"):
        lens_names.append(default_lens["name"])
    date_range = f"{min(dates)} ~ {max(dates)}" if dates else "--"
    return cam_make, cam_model, film_name, film_iso, lens_names, lab, date_range


def generate_content_sheet(frames: list[Path], out_path: Path, params: dict, resolution):
    cw, ch = int(resolution[0]), int(resolution[1])
    n = min(len(frames), 40)
    mx = round(cw * 0.025)
    my_t = round(ch * 0.04)
    my_b = round(ch * 0.1)
    cg = round(cw * 0.01)
    rg = round(ch * 0.015)
    cols, rows = calculate_grid(n, cw, ch, mx, my_t, my_b, cg, rg)
    uw = cw - 2 * mx
    uh = ch - my_t - my_b
    cell_w = (uw - (cols - 1) * cg) / cols
    cell_h = (uh - (rows - 1) * rg) / rows

    canvas = Image.new("RGB", (cw, ch), "#ebebeb")
    draw = ImageDraw.Draw(canvas)

    num_size = max(14, round(min(cell_w, cell_h) * 0.09))
    f_num = load_font(num_size, bold=True)

    for i in range(n):
        r, c = divmod(i, cols)
        cx = mx + c * (cell_w + cg)
        cy = my_t + r * (cell_h + rg)
        x0, y0 = round(cx), round(cy)
        x1, y1 = round(cx + cell_w), round(cy + cell_h)
        draw.rectangle((x0, y0, x1, y1), fill="#ffffff")
        try:
            with Image.open(frames[i]) as im:
                im = im.convert("RGB")
                w, h = im.size
                is_portrait = h > w
                fitW, fitH = (h, w) if is_portrait else (w, h)
                scale = min(cell_w / fitW, cell_h / fitH) * 0.8
                if is_portrait:
                    rot = im.rotate(-90, expand=True)
                    pw, ph = round(w * scale), round(h * scale)
                    rot = rot.resize((ph, pw), Image.LANCZOS)
                    px = round(cx + (cell_w - ph) / 2)
                    py = round(cy + (cell_h - pw) / 2)
                    canvas.paste(rot, (px, py))
                else:
                    pw, ph = round(w * scale), round(h * scale)
                    im2 = im.resize((pw, ph), Image.LANCZOS)
                    px = round(cx + (cell_w - pw) / 2)
                    py = round(cy + (cell_h - ph) / 2)
                    canvas.paste(im2, (px, py))
        except Exception:
            pass
        # `#NN` label on translucent white box at top-left, matching FilmTag styling
        text = f"#{i + 1}"
        text_w = round(measure(draw, text, f_num))
        tx, ty = x0 + 8, y0 + 8
        draw.rectangle((tx, ty, tx + text_w + 8, ty + num_size + 8), fill="#ffffff")
        draw.text((tx + 4, ty + num_size + 2), text, fill=(70, 70, 70), font=f_num)

    # Footer
    footer_h = max(80, round(ch * 0.08))
    footer_y = ch - footer_h
    draw.rectangle((0, footer_y, cw, ch), fill="#ebebeb")
    f_size = max(13, round(footer_h * 0.24))
    lp = round(cw * 0.02)
    font = load_font(f_size, bold=True)
    max_w = cw - 2 * lp

    line1 = f"{params['film']} (ISO {params['iso']})"
    cam_lens = f"{params['make']} {params['model']} + " + (" · ".join(params["lenses"]) if params["lenses"] else "—")
    line2 = cam_lens
    fit_sz = f_size
    while measure(draw, line2, font) > max_w and fit_sz > 11:
        fit_sz -= 1
        font = load_font(fit_sz, bold=True)
    line3 = f"{params['lab']}  |  {params['date_range']}"

    y1 = footer_y + f_size + 4
    y2 = footer_y + f_size * 2 + 10
    y3 = footer_y + f_size * 3 + 16
    f_footer = load_font(f_size, bold=True)
    draw.text((lp, y1), line1, fill="#444444", font=f_footer, anchor="ls")
    draw.text((lp, y2), line2, fill="#444444", font=font, anchor="ls")
    draw.text((lp, y3), line3, fill="#444444", font=f_footer, anchor="ls")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, "JPEG", quality=92)
    return cols, rows


def main():
    ap = argparse.ArgumentParser(description="Generate a FilmTag-compatible Content Sheet (索引樣片) JPEG.")
    ap.add_argument("--job", help="Path to FilmTag job JSON (resolves output dir and roll metadata)")
    ap.add_argument("--input-dir", help="Directory of processed images (when not using --job)")
    ap.add_argument("--out", help="Output JPG path (default: <outputDir>/content_sheet.jpg)")
    args = ap.parse_args()

    if args.job:
        job_path = Path(args.job).resolve()
        cfg = json.loads(job_path.read_text(encoding="utf-8"))
        catalog = load_catalog(cfg, job_path)
        in_dir = resolve_output_dir(cfg)
        out_cfg = cfg.get("output") or {}
        out_path = Path(args.out) if args.out else in_dir / "content_sheet.jpg"
        extra_exclude = set(cfg.get("excludeFiles") or [])
        resolution = out_cfg.get("contentSheetResolution") or catalog.get("contentSheetResolution") or DEFAULT_RESOLUTION
        make, model, film, iso, lenses, lab, date_range = collect_roll_meta(cfg, catalog)
        params = {"film": film, "iso": iso, "make": make, "model": model, "lenses": lenses, "lab": lab, "date_range": date_range}
    else:
        if not args.input_dir:
            raise SystemExit("Provide --job or --input-dir")
        in_dir = Path(args.input_dir)
        out_path = Path(args.out) if args.out else in_dir / "content_sheet.jpg"
        extra_exclude = set()
        resolution = DEFAULT_RESOLUTION
        params = {"film": "", "iso": "", "make": "", "model": in_dir.name, "lenses": [], "lab": "", "date_range": "--"}

    if not in_dir.exists():
        raise SystemExit(f"Input directory not found: {in_dir}")

    frames = [
        p for p in sorted(in_dir.iterdir())
        if p.is_file()
        and p.suffix.lower() in IMAGE_EXTS
        and p.name not in extra_exclude
        and not is_index_file(p.name)
        and p.resolve() != out_path.resolve()
    ]
    if not frames:
        raise SystemExit(f"No frames found in {in_dir}")

    cols, rows = generate_content_sheet(frames, out_path, params, resolution)
    print(f"Saved content sheet: {out_path} ({min(len(frames), 40)} frames, {cols}x{rows} grid)")


if __name__ == "__main__":
    main()
