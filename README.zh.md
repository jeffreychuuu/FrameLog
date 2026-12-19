# FrameLog

[English](./README.md) | **繁體中文**

專為**菲林＋數碼相片**打造的全流程 AI Agent Skill（`framelog`），繼承 **[FilmTag](https://github.com/jeffreychuuu/filmtag)** 的中繼資料格式，支援批量 EXIF／XMP／GPS 寫入、無損旋轉、Google Photos 多相簿自動上傳，以及可選的雙軌 10 分制攝影點評（預設關閉）。

## 功能特色

- **100% 相容 [FilmTag](https://github.com/jeffreychuuu/filmtag) 中繼資料格式**：完整繼承並寫入 FilmTag 規格的 `Make`、`Model`、`Artist`、`Software`、`DateTimeOriginal`（含 `OffsetTimeOriginal`）、`ISO`、`LensModel`、`FocalLength`、`FNumber`、`MaxApertureValue`、`ApertureValue`、`ImageDescription`、`Copyright`、`UserComment`、`GPS` 及 `XMP`。
- **數碼相機純寫入 GPS 模式（`--gps-only`）**：支援為沒有內建 GPS 的數碼相機（例如 Ricoh GR IV）補寫 GPS EXIF，同時 100% 保留原有相機 EXIF 與原始檔名。
- **視覺估算 GPS（4 層嚴格優先次序）**：（1）放大原圖讀取路牌／步道指示牌／街名／店舖招牌、（2）同場配對數碼相 GPS、（3）可辨識地標與建築、（4）無法辨識的照片自動繼承前後張相鄰 GPS。
- **數碼相 UTC 時間軸精準對齊**：配合同場數碼相簿自動配對至分鐘級拍攝時間，並支援修正相機時區偏移。
- **多焦段／多鏡頭逐張估算**：支援雙焦段傻瓜機（如 `Fuji Cardia` 28mm / 45mm）或可換鏡相機逐張指定鏡頭參數。
- **無損方向旋轉（`jpegtran`）**：自動偵測打橫掃描的直度相並進行 DCT 無損旋轉（`90` / `180` / `270`），重設 `Orientation=1` 並做旋轉後視覺複檢。
- **本機 SSD 暫存極速寫入**：預設輸出至 `FrameLog/` 子資料夾（保留原檔），所有 `exiftool` 批量寫入先於本機 SSD 單一程序完成，再複製回雲端硬碟。
- **FilmTag 相容索引樣片（Content Sheet，可選，預設關閉）**：依照 FilmTag `generateContentSheet()` 規格生成 `content_sheet.jpg`（6774×4492 畫布、自動網格、`#NN` 標籤、直度相順時針轉 90°、底部菲林／相機／鏡頭／沖曬店／日期 footer）。開始前 Pre-Flight Checklist 會分別詢問「要唔要生成」同「要唔要上傳到 Google Photos」，兩者預設都係 `false`（`output.generateContentSheet`、`googlePhotos.uploadIndexSheet`）。
- **Google Photos 多相簿自動上傳**：透過官方 Library API 一次加入多個相簿（支援 `albumIdCache` 追蹤手動改名相簿與去重備援）。
- **菲林＋數碼通用 10 分制點評（可選，預設關閉；`--patch-descriptions`）**：啟用時生成結構化點評（含 `Keep / Fix / Cut` 分級、雙軌曝光與後期檢查、器材尾行備註）寫入 Google Photos 說明，並附整組共通盲點總結。Pre-Flight Checklist 會詢問，預設 `false`。
- **上傳後本機自動清理**：支援 `delete`（預設，確認全部成功後刪除）、`trash`（移至 macOS 垃圾桶）、`subfolder`（只刪 `FilmTag/`）及 `none`。
- **內建器材與菲林目錄（`data.json`）**：收錄常用相機、鏡頭、菲林型號、沖掃店、沖洗工藝與掃描機資料。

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
    ├── make_index_sheet.py    # 生成 FilmTag 相容索引樣片（可選，預設關閉）
    ├── timeline_helper.py     # 讀取與對齊數碼相 UTC 時間軸
    ├── apply_filmtag.py       # 本機 SSD 暫存極速批量寫入 EXIF/XMP/GPS 並驗證
    └── upload_gphotos.py      # Google Photos 多相簿上傳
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
3. 批量寫入 EXIF、XMP 與 GPS 並輸出至 `<inputDir>/FrameLog/`：
   ```bash
   python3 scripts/apply_filmtag.py --job "/path/to/job.json"
   ```
4. *（可選，只在 `output.generateContentSheet` 啟用時）* 生成 FilmTag 相容索引樣片（Content Sheet）：
   ```bash
   python3 scripts/make_index_sheet.py --job "/path/to/job.json"
   ```
5. *（可選）* 自動上傳已寫入標籤的照片至 Google Photos 並加入多個相簿：
   ```bash
   python3 scripts/upload_gphotos.py --job "/path/to/job.json"
   ```

## Google Photos 自動上傳設定

1. 安裝 Google 授權套件：
   ```bash
   pip install google-auth google-auth-oauthlib
   ```
2. 前往 [Google Cloud Console](https://console.cloud.google.com/apis/library/photoslibrary.googleapis.com) 開啟 **Photos Library API**，建立 **Desktop app** 類型的 OAuth 2.0 Client ID，並將下載的 JSON 存至 `~/.config/filmtag/client_secret.json`。
3. 在單卷設定檔中將 `googlePhotos.enabled` 設為 `true`，並在 `googlePhotos.albums` 填入一個或多個相簿名稱。
4. 執行 `python3 scripts/upload_gphotos.py --job "/path/to/job.json"`。首次執行會開啟瀏覽器進行 OAuth 授權，之後會自動重用 `~/.config/filmtag/gphotos_token.json`。
   > **注意：** 因應 Google Photos Library API 政策限制（2025 年 3 月起），API 僅可存取及加入由同一個 OAuth App 建立的相簿，無法直接寫入先前手動建立的舊相簿或共享相簿。

## 設定檔欄位說明（`templates/job.template.json`）

| 區塊 / 欄位 | 類型 | 預設值 | 說明 |
|---|---|---|---|
| `gearCatalogPath` | `string` | `"../data.json"` | FilmTag 器材與菲林目錄 JSON 路徑。 |
| `inputDir` | `string` | — | **必填。** 掃描菲林照片所在的資料夾路徑。 |
| `excludeFiles` | `string[]` | `[]` | 額外略過的檔案名稱（沖掃店索引圖會自動排除）。 |
| `output.mode` | `string` | `"subfolder"` | `"subfolder"`（輸出至子資料夾，保留原檔）或 `"in_place"`（原地覆寫）。 |
| `output.outputSubfolder` | `string` | `"FrameLog"` | `mode` 為 `"subfolder"` 時的子資料夾名稱。 |
| `output.outputDir` | `string \| null` | `null` | 自訂輸出資料夾絕對路徑（可選）。 |
| `output.renameFiles` | `boolean` | `true` | 是否依 `<FilmPascalCase>_<YYYYMMDDHHMM>_<NN>.jpg` 格式重新命名。 |
| `output.numbering` | `string` | `"chronological"` | `"chronological"`（依實際拍攝時間排序編號）或 `"frame"`（依原掃描編號）。 |
| `output.generateContentSheet` | `boolean` | `false` | 是否在寫入標籤後生成 FilmTag 相容索引樣片（`content_sheet.jpg`）。Pre-Flight Checklist 會詢問，預設 `false`。 |
| `output.contentSheetResolution` | `[width, height]` | `[6774, 4492]` | 可選索引樣片畫布解析度（預設讀 `data.json` 的 `contentSheetResolution`）。 |
| `defaults.artist` | `string` | `"Jeffrey Chu"` | 攝影師名稱（寫入 `Artist` / `dc:creator`）。 |
| `defaults.camera` | `object` | `{make, model, shutter}` | 相機型號；只要 `model` 符合 `data.json`，會自動補齊 `make` 與 `shutter`。 |
| `defaults.lens` | `object` | `{name, focal, aperture}` | 整卷預設鏡頭；留空時會自動由 `data.json` 帶入。 |
| `defaults.film` | `object` | `{name, iso}` | 菲林名稱與 ISO；`iso` 可自動由 `data.json` 帶入。 |
| `defaults.lab` | `string` | `"Fiona"` | 沖掃店名稱。 |
| `defaults.process` | `string` | `"C-41"` | 沖洗工藝（`C-41`、`ECN-2`、`E-6`、`D-76`）。 |
| `defaults.pushpull` | `string` | `"Normal"` | 增減感設定（`Normal`、`Push +1`、`Pull -1` 等）。 |
| `defaults.scanner` | `string` | `"Noritsu HS-1800"` | 掃描機型號。 |
| `defaults.publicDesc` | `boolean` | `true` | 是否在 `ImageDescription` 開頭加上 `FilmTag by Jeffrey Chu`。 |
| `defaults.startDate` / `startTime` | `string` | `""` / `"12:00"` | 無法配對時使用的預設起始日期（`YYYY-MM-DD`）與時間（`HH:MM`）。 |
| `defaults.timezone` | `string` | `"+08:00"` | 拍攝當地時區偏移（例如芬蘭冬令時間為 `"+02:00"`）。 |
| `inference.referenceDigitalDirs` | `string[]` | `[]` | 用於 UTC 時間軸配對的數碼相簿資料夾路徑。 |
| `inference.referenceManifests` | `string[]` | `[]` | 用於 UTC 時間軸配對的數碼相清單 JSON 路徑。 |
| `inference.estimateLensFromImages` | `boolean` | `false` | 是否依照片視角逐張估算鏡頭焦段。 |
| `inference.candidateLenses` | `object[]` | `[]` | 逐張估算時使用的候選鏡頭清單（例如 28mm 與 45mm）。 |
| `gps.autoInferFromImages` | `boolean` | `true` | 是否根據地標與招牌視覺估算 GPS 座標。 |
| `gps.fallbackToAdjacent` | `boolean` | `true` | 無法辨識的照片是否自動沿用前後張相鄰 GPS。 |
| `gps.tripContextHint` | `string` | `""` | 旅程或地點大範圍提示（可提升 GPS 估算準確率）。 |
| `gps.defaultLocation` | `object \| null` | `null` | 整卷皆無法辨識時的預設 `{lat, lng, place}`。 |
| `googlePhotos.enabled` | `boolean` | `false` | 是否啟用 Google Photos 自動上傳步驟。 |
| `googlePhotos.albums` | `string[]` | `[]` | 要同時加入的一個或多個 Google Photos 相簿名稱（由本 App 建立）。 |
| `googlePhotos.cleanupAfterUpload` | `string` | `"delete"` | 上傳完成並確認全部成功後的本機清理方式：`"delete"`（預設，永久刪除整個菲林資料夾）、`"none"`（全部保留）、`"subfolder"`（只刪 `FrameLog/` 子資料夾）、`"trash"`（整個菲林資料夾移至 macOS 垃圾桶）。 |
| `googlePhotos.uploadIndexSheet` | `boolean` | `false` | 是否將生成的索引樣片上傳至 Google Photos。預設 `false` — 除非用家明確選擇，上傳時會自動排除索引樣片。 |
| `googlePhotos.clientSecretPath` | `string` | `"~/.config/filmtag/client_secret.json"` | Google Cloud OAuth 2.0 `client_secret.json` 路徑。 |
| `googlePhotos.tokenPath` | `string` | `"~/.config/filmtag/gphotos_token.json"` | OAuth 授權 Token 暫存路徑。 |
| `googlePhotos.albumIdCache` | `object` | `{}` | 自動記錄「相簿名稱 → Google Photos Album ID」的快取。 |
| `overrides.ranges` | `array` | `[]` | 分段覆寫日期或鏡頭的設定（可選）。 |
| `overrides.frames` | `object` | `{}` | 逐張覆寫設定，以格數為鍵（`"01"`、`"02"`…），包含 `file`、`date`、`time`、`lens`、`gps`，以及可選 `rotate`（`90` / `180` / `270` 無損 `jpegtran` 旋轉）。 |
