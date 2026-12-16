# Filmtag-Skills

**English** | [繁體中文](./README.zh.md)

Reusable AI Agent Skill (`filmtag-batch`) for batch-tagging scanned film rolls with **[FilmTag](https://github.com/jeffreychuuu/filmtag)**-compatible EXIF, XMP, and GPS metadata using local `exiftool`.

## Features

- **100% FilmTag Metadata Compatibility**: Writes `Make`, `Model`, `Artist`, `Software`, `DateTimeOriginal` (+ `OffsetTimeOriginal`), `ISO`, `LensModel`, `FocalLength`, `FNumber`, `MaxApertureValue`, `ApertureValue`, `ImageDescription`, `Copyright`, `UserComment`, `GPS`, and `XMP` (`Label`, `Creator`, `Credit`, `Instructions`, `DateCreated`, `Description`).
- **Bundled Gear Catalog (`data.json`)**: Includes your cameras, lenses, film stocks, labs, processes, push/pull options, and scanners.
- **Visual GPS + Adjacent-Frame Fallback**: Visually estimates shooting locations from landmarks/signs and automatically infers unrecognizable frames from surrounding frames.
- **Digital Photo UTC Timeline Alignment**: Matches film scans against digital reference albums (e.g., iPhone / Ricoh GR IV) to recover minute-accurate shooting timestamps (handling camera timezone offsets).
- **Multi-Focal Lens Estimation**: Supports per-frame lens assignment for dual-focal point-and-shoots (e.g., `Fuji Cardia Travel mini op` 28mm vs 45mm) or interchangeable-lens cameras.
- **Safe & Fast Cloud-Drive Output**: Outputs to a `FilmTag/` subfolder by default (never mutating originals) and stages all `exiftool` batch writes on local SSD before copying back to Google Drive / iCloud Drive.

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
    ├── timeline_helper.py     # Inspect & align digital photo timelines (UTC)
    └── apply_filmtag.py       # Fast local-SSD batch EXIF/XMP/GPS writer & verifier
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
3. Batch-write EXIF, XMP, and GPS to `<inputDir>/FilmTag/`:
   ```bash
   python3 scripts/apply_filmtag.py --job "/path/to/job.json"
   ```
