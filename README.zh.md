# Filmtag-Skills

[English](./README.md) | **繁體中文**

可重用的 AI Agent Skill（`filmtag-batch`），透過本機 `exiftool` 批量為掃描菲林照片寫入與 **[FilmTag](https://github.com/jeffreychuuu/filmtag)** 完全相容的 EXIF、XMP 及 GPS 中繼資料。

## 功能特色

- **100% 相容 FilmTag 中繼資料格式**：完整寫入 `Make`、`Model`、`Artist`、`Software`、`DateTimeOriginal`（含 `OffsetTimeOriginal`）、`ISO`、`LensModel`、`FocalLength`、`FNumber`、`MaxApertureValue`、`ApertureValue`、`ImageDescription`、`Copyright`、`UserComment`、`GPS` 以及 `XMP`（`Label`、`Creator`、`Credit`、`Instructions`、`DateCreated`、`Description`）。
- **內建器材與菲林目錄（`data.json`）**：直接收錄常用相機、鏡頭、菲林型號、沖掃店（Lab）、沖洗工藝（Process）、增減感（Push/Pull）及掃描機資料。
- **視覺估算 GPS＋相鄰照片自動補完**：透過辨識地標、招牌與場景估算經緯度；遇上室內、特寫或無法辨識的照片，自動根據前後張上下文補完相鄰 GPS。
- **數碼相 UTC 時間軸精準對齊**：可配合同場數碼相簿（如 iPhone、Ricoh GR IV）自動配對至分鐘級拍攝時間，並支援修正相機時區偏移。
- **多焦段／多鏡頭逐張估算**：支援雙焦段傻瓜機（如 `Fuji Cardia Travel mini op` 28mm / 45mm）或可換鏡相機按視角與透視逐張指定鏡頭參數。
- **安全且高速的雲端硬碟輸出**：預設輸出至原資料夾內的 `FilmTag/` 子資料夾（保留原檔不動），所有 `exiftool` 批量寫入均先於本機 SSD 暫存區單一程序完成，再一次過複製回 Google Drive / iCloud Drive，大幅縮短寫入時間。

## 檔案結構

```text
Filmtag-Skills/
├── SKILL.md                   # Agent Skill 觸發與標準作業流程（SOP）
├── data.json                  # FilmTag 器材、菲林、沖掃店與掃描機目錄
├── README.md                  # 英文說明文件
├── README.zh.md               # 繁體中文說明文件
├── templates/
│   └── job.template.json      # 可重用單卷設定檔模板
└── scripts/
    ├── make_sheets.py         # 生成帶編號縮圖聯絡表（自動排除索引圖）
    ├── timeline_helper.py     # 讀取與對齊數碼相 UTC 時間軸
    └── apply_filmtag.py       # 本機 SSD 暫存極速批量寫入 EXIF/XMP/GPS 並驗證
```

## 環境需求

- macOS / Linux，Python 3.10+
- [`exiftool`](https://exiftool.org/)（`brew install exiftool`）
- `Pillow`（`pip install Pillow`）

## 快速使用

1. 為掃描好的菲林資料夾生成縮圖聯絡表：
   ```bash
   python3 scripts/make_sheets.py --input-dir "/path/to/roll" --out-dir "/tmp/filmtag_preview"
   ```
2. 參考 `templates/job.template.json` 填寫單卷設定檔（或交由 AI Agent 透過本 Skill 自動填入日期、鏡頭與 GPS）。
3. 批量寫入 EXIF、XMP 與 GPS 並輸出至 `<inputDir>/FilmTag/`：
   ```bash
   python3 scripts/apply_filmtag.py --job "/path/to/job.json"
   ```
