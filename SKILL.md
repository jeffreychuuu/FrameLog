---
name: framelog
description: Batch-tag scanned film rolls and digital photos with FilmTag-compatible EXIF, XMP, and GPS metadata using local exiftool. Supports visual GPS estimation (signpost-first + adjacent-frame fallback), multi-focal lens estimation, digital-photo UTC timeline matching, lossless jpegtran rotation, Google Photos multi-album auto-upload, and dual-track 10-point critiques. Use when the user asks to tag, geotag (--gps-only), rotate, upload, or critique a folder of film scans or digital photos.
---

# FrameLog Skill

Batch-writes FilmTag-compatible **EXIF**, **XMP**, and **GPS** metadata to scanned film JPEGs using local `exiftool`, matching the exact metadata format of [FilmTag](https://github.com/jeffreychuuu/filmtag).

## Bundled Assets

- `data.json` — Gear & film catalog (`artists`, `cameras`, `lenses`, `films`, `labs`, `processes`, `pushpulls`, `scanners`). Always look up camera `make`, `model`, `shutter`, lens `name`/`focal`/`aperture`, and film `iso` from this file.
- `templates/job.template.json` — Reusable per-roll job config schema.
- `scripts/make_sheets.py` — Builds labeled contact sheets of a film roll (automatically excluding lab index prints).
- `scripts/make_index_sheet.py` — Generates a FilmTag-compatible **Content Sheet / 索引樣片** JPEG (optional, default off), mirroring FilmTag's `generateContentSheet()`.
- `scripts/timeline_helper.py` — Extracts and aligns digital reference photos to UTC (supports camera timezone offset correction) and builds windowed reference contact sheets.
- `scripts/apply_filmtag.py` — Stages files on local SSD (`tempfile.mkdtemp`), writes all EXIF/XMP/GPS in a single `exiftool -@` batch invocation, copies tagged & renamed files to the output folder (default: `<inputDir>/FilmTag/`), and verifies sample outputs.
- `scripts/upload_gphotos.py` — Uploads tagged photos to Google Photos via official Library API (`photoslibrary.appendonly` + `photoslibrary.edit.appcreateddata`) and attaches them to multiple app-created albums.

## Requirements

- `exiftool` (e.g. `brew install exiftool`)
- Python 3.10+ with `Pillow` (`pip install Pillow`)

## Standard Workflow

### 1. Pre-Flight Checklist (MANDATORY — Ask & Confirm Before Starting!)
**NEVER start processing, writing EXIF, rotating, or uploading until all items below are explicitly confirmed by the user.**
1. List the target `inputDir` (read-only) to count frames and identify lab index prints (filenames containing `索引圖`, `索引图`, `index`, `contact_sheet`, or `content_sheet`) and non-image files (e.g. `Info_HD.txt`) to auto-exclude.
2. Pre-fill obvious guesses from the folder name/path and `data.json` (e.g. `Fiona` → lab `Fiona`, `NORITSU` → `Noritsu HS-1800`, `PT400` → `Kodak Portra 400`), then **ask the user to confirm every item in one concise checklist before beginning**:
   - **Camera + Lens** (and whether any lens switches or dual-focal estimation are needed)
   - **Film Stock, ISO, Process, Push/Pull** (e.g. `Kodak Portra 400`, `ISO 400`, `C-41`, `Normal`)
   - **Lab & Scanner** (e.g. `Fiona` + `Noritsu HS-1800`)
   - **Timeline / Date Reference** (whether to match against a digital photo library/manifest; if any frames cannot be matched or inferred, ask the user for a fallback date before proceeding)
   - **Auto Lossless Rotation** (**default: yes** — detect sideways portrait frames and rotate losslessly via `jpegtran`)
   - **Output Mode** (**default: `FrameLog/` subfolder** keeping originals + FilmTag filename renaming, vs. `in_place`)
   - **Content Sheet / Index Print** (whether to generate a FilmTag-compatible `content_sheet.jpg` 索引樣片 for the roll, and separately whether to upload that index sheet to Google Photos — **both default: no**)
   - **AI 10-Point Critique** (whether to write the 10-point dual-track critique into Google Photos descriptions and include the roll-wide blind-spot summary — **default: no**)
   - **Google Photos Upload & Albums** (whether to upload automatically, exact target album name(s), and post-upload local cleanup: **default `delete`** after verified upload, or `none` / `subfolder` / `trash`)
3. Wait for the user's explicit confirmation of all items before running any processing scripts.

### 2. Visual Inspection & Roll Direction
Run `scripts/make_sheets.py`:
```bash
python3 scripts/make_sheets.py --input-dir "<film_roll_dir>" --out-dir "<scratch_dir>"
```
Inspect the generated contact sheets to determine:
- **Frame order**: Normal (`#01` → `#36`) vs. reverse-order pre-wind cameras (e.g. `Fuji Cardia Travel mini op`, where `#36` was shot first and `#01` was shot last).
- **Orientation**: Check if any vertical/portrait frames were scanned sideways (or upside down) and set `rotate` (`90`, `180`, or `270` clockwise) on those frames:
  - Top (sky/head) on the **left** → `90` (90° clockwise).
  - Top (sky/head) on the **right** → `270` (270° clockwise / 90° counter-clockwise).
  - `apply_filmtag.py` performs lossless `jpegtran` rotation automatically.
  - **Mandatory post-rotation visual check**: After `apply_filmtag.py` finishes, visually verify all rotated output files before running `upload_gphotos.py`.
- **Multi-focal / multi-lens switches**: For dual-focal point-and-shoots (e.g. `Fujinon 28mm F/3.5` vs `45mm F/5.6`) or interchangeable-lens bodies (`Leica MP` 28mm vs 35mm), estimate each frame's lens from field of view and perspective compression.

### 3. Optional Digital Photo Timeline Alignment (UTC)
If the user provides digital reference photo folder(s) or manifest JSON(s), run `scripts/timeline_helper.py`:
```bash
python3 scripts/timeline_helper.py --manifest "<manifest.json>" --out-dir "<scratch_dir>"
```
- Map all timestamps via **UTC** (`OffsetTimeOriginal` set to the local shooting timezone, e.g. `+02:00` for Finland winter or `+08:00` for HK, so Apple Photos / Google Photos / Lightroom align film scans with digital photos seamlessly).
- Watch for digital cameras whose internal clock was left in home timezone (e.g. Ricoh GR IV left on UTC+8 while traveling in UTC+2) and apply `--camera-offset-hours` when aligning.
- Match film frames to digital shots by scene, clothing, lighting, and landmarks; interpolate timestamps for frames between matched anchors.
- If a roll or segment cannot be matched or inferred from context, ask the user for a fallback default date before writing.

### 4. Visual GPS Estimation (Strict Priority Order)
Always resolve each frame's `(lat, lng)` in the following strict priority order:
1. **Signposts & text signs (Highest Priority)**: Road signs, trail signposts, street names, bus stops, and shop/restaurant signs. **ALWAYS crop/zoom into the original photo to read the exact text** before looking up coordinates — never guess a nearby resort/city from generic scenery when a signpost is visible.
2. **Matched digital photo GPS / verified venue**: Exact GPS or verified location from a matched digital reference photo in the same moment.
3. **Recognizable landmarks & architecture**: Named buildings, cathedrals, ski lifts, waterfalls, or unmistakable landmarks.
4. **Adjacent-frame context fallback**: For close-ups, indoor shots, or unrecognizable frames, inherit coordinates from the nearest verified frame in the same sequence (`confidence: "inferred_from_adjacent"`).

### 5. Save Job JSON & Confirm Before Writing
Populate the job JSON (based on `templates/job.template.json`) with `defaults`, `excludeFiles`, and per-frame `overrides.frames` (date, time, lens, GPS, confidence, reason). Present a concise summary table to the user and wait for confirmation before writing.

### 6. Fast Local-SSD Batch Write & Verify
Run `scripts/apply_filmtag.py`:
```bash
python3 scripts/apply_filmtag.py --job "<path/to/job.json>"
```
- **Default safety**: Outputs to `<inputDir>/FilmTag/` subfolder, leaving original scans untouched (only overwrites in place if `output.mode` is explicitly `"in_place"`).
- **Filename format** (matches FilmTag `date.js`): `<FilmPascalCase>_<YYYYMMDDHHMM>_<NN>.jpg`, numbered chronologically (`01`..`NN`) by default.
- **Performance**: Always stages copies and runs a single `exiftool -@ argfile` batch on local SSD before copying finished files to cloud storage (Google Drive / iCloud Drive), avoiding FUSE per-file rewrite slowdowns.
### 6b. Optional Content Sheet / Index Print (`output.generateContentSheet`, default: false)
Only run when the user opted in during the Pre-Flight Checklist:
```bash
python3 scripts/make_index_sheet.py --job "<path/to/job.json>"
```
- Outputs `<outputDir>/content_sheet.jpg` following FilmTag's `generateContentSheet()`: 6774×4492 `#ebebeb` canvas, up to 40 frames, `calculateGrid()` layout, white cells with `#NN` labels, portrait frames rotated 90° clockwise, and footer with film (ISO), camera + resolved per-frame lenses, lab, and date range.
- **Not uploaded by default (`googlePhotos.uploadIndexSheet: false`)** — `upload_gphotos.py` automatically excludes index-sheet files from Google Photos upload. Only set `uploadIndexSheet: true` when the user explicitly opts in; it is then attached with a dedicated Content Sheet description instead of a critique.
- **Never delete the index sheet**: whenever `content_sheet.jpg` is generated, copy it to `~/Desktop/` (e.g. `~/Desktop/<Film>_<YYYYMMDD>_content_sheet.jpg`) before any post-upload cleanup, so `delete`/`subfolder` cleanup never loses it. Keep the Desktop copy permanently unless the user asks otherwise.

### 7. Digital Camera GPS-Only Mode (`--gps-only` / `output.gpsOnly: true`)
For digital cameras without built-in GPS (e.g. **Ricoh GR IV**, Leica M digital):
- Run `apply_filmtag.py --job <job.json> --gps-only` (or set `output.gpsOnly: true`).
- **Preserves 100% of original digital EXIF** (`Make`, `Model`, `LensModel`, `ExposureTime`, `FNumber`, `ISO`, `DateTimeOriginal`, `Software`) and original filenames.
### 8. Universal Film + Digital 10-Point Critique (Google Photos Description) & Roll-Wide Diagnosis
**Optional — only run when the user opted in during the Pre-Flight Checklist (default: no).** If not opted in, skip critiques and the roll-wide diagnosis entirely; do not write `critique` into job frames or Google Photos descriptions.
- Before uploading to Google Photos (works for both **Film** and **Digital** photos, including `--gps-only` digital batches), generate an honest, strict **10-point Traditional Chinese critique** (≤ 990 chars; typical good shots `5.5–7.2/10`, standout `7.8+/10`) and store it in `overrides.frames["NN"].critique`:
  ```text
  《作品標題》X.X/10｜媒介：[菲林／數碼]｜分級：[精選保留／後期可救／試片淘汰]

  1. 技術執行與媒介特性（X.X/10）：
  （對焦、快門穩定度、景深；[菲林]保暗部／色溫片匹配／掃描黑位與顆粒；[數碼]保高光／高ISO噪點銳化／白平衡與直出自然度）

  2. 構圖與視覺減法（X.X/10）：
  （主體比重、引導線、水平線、邊緣雜物／背景穿幫、留白有效性）

  3. 光影層次與色彩（X.X/10）：
  （光質方向、明暗反差、色彩對比與情緒統一性）

  4. 題材與決定性瞬間（X.X/10）：
  （故事感、人物神態／肢體時機、氣氛感染力）

  5. 改善建議：〈核心問題短題〉
  • 後期補救（含數碼過度修飾檢查）：...
  • 下次現場修正（構圖走位／機身設定／按快門時機）：...

  📷 <Camera> · <Lens> · <Film or Digital>
  ```
- **Batch Roll-Wide Diagnosis**: After inspecting the full batch, also present a concise **「整組相共通盲點總結」** in chat (2–4 repeating technical/composition habits + Top 2–3 Keep picks with reasons).
- Keep local JPEG `EXIF:ImageDescription` in standard FilmTag format (or untouched in `--gps-only` mode); `upload_gphotos.py` automatically writes `critique` into Google Photos `description` on upload (or backfills existing app-owned photos with `--patch-descriptions`).
