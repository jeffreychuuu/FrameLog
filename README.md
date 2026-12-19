# FrameLog

**English** | [繁體中文](./README.zh.md)

An AI-powered **Film + Digital** photo workflow skill (`framelog`) for batch EXIF/XMP/GPS tagging (inheriting the metadata format of **[FilmTag](https://github.com/jeffreychuuu/filmtag)**), lossless rotation, Google Photos multi-album auto-upload, and dual-track 10-point photography critiques.

## Features

- **100% [FilmTag](https://github.com/jeffreychuuu/filmtag) Metadata Compatibility**: Inherits FilmTag's exact EXIF/XMP schema (`Make`, `Model`, `Artist`, `Software`, `DateTimeOriginal` + `OffsetTimeOriginal`, `ISO`, `LensModel`, `FocalLength`, `FNumber`, `MaxApertureValue`, `ApertureValue`, `ImageDescription`, `Copyright`, `UserComment`, `GPS`, and `XMP`).
- **Digital Camera GPS-Only Mode (`--gps-only`)**: Geotags digital cameras without built-in GPS (e.g. Ricoh GR IV) — writes only GPS EXIF while keeping 100% of original camera EXIF and filenames untouched.
- **Visual GPS (4-Tier Strict Priority)**: Resolves GPS in strict order: (1) zoomed-in road signs / trail signposts / shop signs, (2) matched digital reference photo GPS, (3) recognizable landmarks, (4) adjacent-frame context fallback.
- **Digital Photo UTC Timeline Alignment**: Matches film scans against digital reference albums (e.g. iPhone / Ricoh GR IV) to recover minute-accurate shooting timestamps (handling camera timezone offsets).
- **Multi-Focal / Multi-Lens Estimation**: Per-frame lens assignment for dual-focal point-and-shoots (e.g. `Fuji Cardia Travel mini op` 28mm vs 45mm) or interchangeable-lens cameras.
- **Lossless Orientation Rotation (`jpegtran`)**: Automatically detects sideways portrait scans and rotates losslessly (`90` / `180` / `270`) with `Orientation=1` reset and post-rotation visual verification.
- **Fast Local-SSD Staging**: Outputs to a `FrameLog/` subfolder by default (preserving originals) and stages all `exiftool` batch writes on local SSD before copying back to Google Drive / iCloud Drive.
- **FilmTag-Compatible Content Sheet / Index Print (Optional, default off)**: Generates `content_sheet.jpg` mirroring FilmTag's `generateContentSheet()` (6774×4492 canvas, grid layout, `#NN` labels, portrait rotation, film/camera/lens/lab/date footer). Asked during the Pre-Flight Checklist — generation and Google Photos upload are both default `false` (`output.generateContentSheet`, `googlePhotos.uploadIndexSheet`).
- **Google Photos Multi-Album Auto-Upload**: Uploads via official Library API and attaches photos to multiple app-created albums simultaneously (with `albumIdCache` for renamed albums and deduplication fallback).
- **Universal Film + Digital 10-Point Critique (Optional, default off; `--patch-descriptions`)**: Generates strict 10-point Traditional Chinese critiques (`Keep / Fix / Cut`, dual-track film vs digital exposure/post-processing advice, gear footer) into Google Photos descriptions, plus a roll-wide blind-spot diagnosis. Asked in the Pre-Flight Checklist, default `false`.
- **Post-Upload Local Cleanup**: Supports `delete` (default after verified upload), `trash` (macOS Trash), `subfolder` (remove `FilmTag/` only), or `none`.
- **Bundled Gear Catalog (`data.json`)**: Includes cameras, lenses, film stocks, labs, processes, push/pull options, and scanners.

## Repository Layout

```text
Filmtag-Skills/
├── SKILL.md                   # Agent skill instructions & workflow
├── data.json                  # FilmTag gear, film, lab & scanner catalog
├── README.md
├── templates/
│   └── job.template.json      # Reusable per-roll job config template
└── scripts/
    ├── make_sheets.py         # Generate labeled contact sheets (excludes index prints)
    ├── make_index_sheet.py    # Generate FilmTag-compatible Content Sheet (optional, default off)
    ├── timeline_helper.py     # Inspect & align digital photo timelines (UTC)
    ├── apply_filmtag.py       # Fast local-SSD batch EXIF/XMP/GPS writer & verifier
    └── upload_gphotos.py      # Multi-album Google Photos uploader
```

## Requirements

- macOS / Linux with Python 3.10+
- [`exiftool`](https://exiftool.org/) (`brew install exiftool`)
- `Pillow` (`pip install Pillow`)

## Quick Usage

1. Generate contact sheets for a scanned roll:
   ```bash
   python3 scripts/make_sheets.py --input-dir "/path/to/roll" --out-dir "/tmp/filmtag_preview"
   ```
2. Fill in a job JSON based on `templates/job.template.json` (or let your AI agent populate it automatically).
3. Batch-write EXIF, XMP, and GPS to `<inputDir>/FrameLog/`:
   ```bash
   python3 scripts/apply_filmtag.py --job "/path/to/job.json"
   ```
4. *(Optional, only if `output.generateContentSheet` is enabled)* Generate a FilmTag-compatible Content Sheet / 索引樣片:
   ```bash
   python3 scripts/make_index_sheet.py --job "/path/to/job.json"
   ```
5. *(Optional)* Upload tagged photos to Google Photos and attach them to multiple albums:
   ```bash
   python3 scripts/upload_gphotos.py --job "/path/to/job.json"
   ```

## Google Photos Auto-Upload Setup

1. Install Google Auth dependencies:
   ```bash
   pip install google-auth google-auth-oauthlib
   ```
2. In [Google Cloud Console](https://console.cloud.google.com/apis/library/photoslibrary.googleapis.com), enable **Photos Library API**, create a **Desktop app** OAuth 2.0 Client ID, and save the downloaded JSON to `~/.config/filmtag/client_secret.json`.
3. In your job JSON, set `googlePhotos.enabled: true` and list one or more album titles under `googlePhotos.albums`.
4. Run `python3 scripts/upload_gphotos.py --job "/path/to/job.json"`. On the first run, complete the browser OAuth consent; subsequent runs reuse `~/.config/filmtag/gphotos_token.json`.
   > **Note:** Due to Google Photos Library API restrictions (since March 2025), the API can only add photos to albums created by the same OAuth app (not pre-existing manual or shared albums).

## Job Configuration (`templates/job.template.json`)

| Section / Key | Type | Default | Description |
|---|---|---|---|
| `gearCatalogPath` | `string` | `"../data.json"` | Path to FilmTag gear/film catalog JSON. |
| `inputDir` | `string` | — | **Required.** Folder containing scanned film JPEGs. |
| `excludeFiles` | `string[]` | `[]` | Extra filenames to skip (lab index prints are auto-excluded). |
| `output.mode` | `string` | `"subfolder"` | `"subfolder"` (writes to `outputSubfolder`, keeps originals) or `"in_place"`. |
| `output.outputSubfolder` | `string` | `"FrameLog"` | Subfolder name under `inputDir` when `mode` is `"subfolder"`. |
| `output.outputDir` | `string \| null` | `null` | Optional custom absolute output folder path. |
| `output.renameFiles` | `boolean` | `true` | Rename outputs to `<FilmPascalCase>_<YYYYMMDDHHMM>_<NN>.jpg`. |
| `output.numbering` | `string` | `"chronological"` | `"chronological"` (order by shoot time) or `"frame"` (keep scan number). |
| `output.generateContentSheet` | `boolean` | `false` | Whether to generate a FilmTag-compatible Content Sheet / 索引樣片 (`content_sheet.jpg`) after tagging. Asked in the Pre-Flight Checklist, default `false`. |
| `output.contentSheetResolution` | `[width, height]` | `[6774, 4492]` | Optional Content Sheet canvas resolution (defaults to `contentSheetResolution` in `data.json`). |
| `defaults.artist` | `string` | `"Jeffrey Chu"` | Photographer name (`Artist` / `dc:creator`). |
| `defaults.camera` | `object` | `{make, model, shutter}` | Camera body; `make`/`shutter` auto-hydrate from `data.json` if `model` matches. |
| `defaults.lens` | `object` | `{name, focal, aperture}` | Default roll lens; auto-hydrates from `data.json` if omitted. |
| `defaults.film` | `object` | `{name, iso}` | Film stock name & ISO; `iso` auto-hydrates from `data.json`. |
| `defaults.lab` | `string` | `"Fiona"` | Developing lab name. |
| `defaults.process` | `string` | `"C-41"` | Film process (`C-41`, `ECN-2`, `E-6`, `D-76`). |
| `defaults.pushpull` | `string` | `"Normal"` | Exposure push/pull (`Normal`, `Push +1`, `Pull -1`, etc.). |
| `defaults.scanner` | `string` | `"Noritsu HS-1800"` | Film scanner model. |
| `defaults.publicDesc` | `boolean` | `true` | Prefix `ImageDescription` with `FilmTag by Jeffrey Chu`. |
| `defaults.startDate` / `startTime` | `string` | `""` / `"12:00"` | Fallback start date (`YYYY-MM-DD`) and time (`HH:MM`). |
| `defaults.timezone` | `string` | `"+08:00"` | Local shooting timezone offset (e.g. `"+02:00"` for Finland winter). |
| `inference.referenceDigitalDirs` | `string[]` | `[]` | Digital photo folder(s) for UTC timeline matching. |
| `inference.referenceManifests` | `string[]` | `[]` | Digital photo manifest JSON(s) for UTC timeline matching. |
| `inference.estimateLensFromImages` | `boolean` | `false` | Enable per-frame focal length estimation. |
| `inference.candidateLenses` | `object[]` | `[]` | Candidate lenses when estimating per frame (e.g. 28mm vs 45mm). |
| `gps.autoInferFromImages` | `boolean` | `true` | Visually estimate GPS coordinates from landmarks/signs. |
| `gps.fallbackToAdjacent` | `boolean` | `true` | Inherit GPS from adjacent frames for unrecognizable shots. |
| `gps.tripContextHint` | `string` | `""` | Optional location/trip hint to improve GPS accuracy. |
| `gps.defaultLocation` | `object \| null` | `null` | Fallback `{lat, lng, place}` if no frame can be geolocated. |
| `googlePhotos.enabled` | `boolean` | `false` | Enable Google Photos upload step. |
| `googlePhotos.albums` | `string[]` | `[]` | One or more app-created Google Photos album titles to attach uploaded photos to. |
| `googlePhotos.cleanupAfterUpload` | `string` | `"delete"` | Post-upload local cleanup: `"delete"` (default — permanently delete roll folder after verified upload), `"none"` (keep all), `"subfolder"` (remove `FrameLog/` only), or `"trash"` (move roll folder to macOS Trash). |
| `googlePhotos.uploadIndexSheet` | `boolean` | `false` | Whether to upload the generated Content Sheet / index sheet to Google Photos. Default `false` — index sheets are excluded from upload unless the user opts in. |
| `googlePhotos.clientSecretPath` | `string` | `"~/.config/filmtag/client_secret.json"` | Google Cloud OAuth 2.0 client secret JSON path. |
| `googlePhotos.tokenPath` | `string` | `"~/.config/filmtag/gphotos_token.json"` | Cached OAuth token JSON path. |
| `googlePhotos.albumIdCache` | `object` | `{}` | Auto-populated map of album title → Google Photos album ID. |
| `overrides.ranges` | `array` | `[]` | Optional range overrides for date/lens segments. |
| `overrides.frames` | `object` | `{}` | Per-frame overrides keyed by frame number (`"01"`, `"02"`, …) with `file`, `date`, `time`, `lens`, `gps`, and optional `rotate` (`90` / `180` / `270` lossless `jpegtran` rotation). |
