#!/usr/bin/env python3
"""Upload FilmTag-processed photos to Google Photos and attach them to multiple albums via official API."""

import argparse
import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

SCOPES = [
    "https://www.googleapis.com/auth/photoslibrary.appendonly",
    "https://www.googleapis.com/auth/photoslibrary.edit.appcreateddata",
    "https://www.googleapis.com/auth/photoslibrary.readonly.appcreateddata",
]
API_BASE = "https://photoslibrary.googleapis.com/v1"
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
INDEX_PATTERNS = re.compile(r"(索引圖|索引图|index[_\-\s]?sheet|contact[_\-\s]?sheet|content[_\-\s]?sheet|FrameLog_index)", re.IGNORECASE)


def is_index_file(filename: str) -> bool:
    return bool(INDEX_PATTERNS.search(filename))


def index_description(cfg: dict) -> str:
    d = cfg.get("defaults") or {}
    film = (d.get("film") or {}).get("name", "")
    cam = (d.get("camera") or {}).get("model", "")
    lens = (d.get("lens") or {}).get("name", "")
    parts = [p for p in (film, cam, lens) if p]
    return " · ".join(parts) + ("\n\n菲林索引樣片 (Content Sheet)" if parts else "菲林索引樣片 (Content Sheet)")


def get_credentials(client_secret_path: Path, token_path: Path):
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as exc:
        raise SystemExit(
            "Missing Google Auth libraries. Install with:\n"
            "  pip install google-auth google-auth-oauthlib"
        ) from exc

    creds = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not client_secret_path.exists():
                raise SystemExit(f"OAuth client secret not found: {client_secret_path}")
            flow = InstalledAppFlow.from_client_secrets_file(str(client_secret_path), SCOPES)
            creds = flow.run_local_server(port=0)
        token_path.parent.mkdir(parents=True, exist_ok=True)
        token_path.write_text(creds.to_json(), encoding="utf-8")
    return creds


def api_json(method: str, url: str, token: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Google Photos API {e.code} on {url}: {err_body}") from e


def list_app_albums(token: str) -> dict[str, dict]:
    albums = {}
    page_token = None
    while True:
        url = f"{API_BASE}/albums?pageSize=50"
        if page_token:
            url += f"&pageToken={page_token}"
        res = api_json("GET", url, token)
        for alb in res.get("albums", []):
            albums[alb["title"]] = alb
        page_token = res.get("nextPageToken")
        if not page_token:
            break
    return albums


def ensure_albums(token: str, titles: list[str], cache: dict[str, str]) -> dict[str, dict]:
    existing = list_app_albums(token)
    by_id = {alb["id"]: alb for alb in existing.values()}
    result = {}
    for title in titles:
        cached_id = cache.get(title)
        if cached_id and cached_id in by_id:
            result[title] = by_id[cached_id]
            continue
        if title in existing:
            result[title] = existing[title]
            cache[title] = existing[title]["id"]
            continue
        created = api_json("POST", f"{API_BASE}/albums", token, {"album": {"title": title}})
        result[title] = created
        cache[title] = created["id"]
        print(f"Created app album: {title} ({created.get('id')})")
    return result


def upload_bytes(token: str, file_path: Path) -> str:
    data = file_path.read_bytes()
    req = urllib.request.Request(f"{API_BASE}/uploads", data=data, method="POST")
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Content-type", "application/octet-stream")
    req.add_header("X-Goog-Upload-Content-Type", "image/jpeg")
    req.add_header("X-Goog-Upload-Protocol", "raw")
    req.add_header("X-Goog-Upload-File-Name", file_path.name)
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.read().decode("utf-8").strip()
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Upload failed for {file_path.name} ({e.code}): {err_body}") from e


def resolve_upload_dir(cfg: dict) -> Path:
    input_dir = Path(cfg["inputDir"])
    out_cfg = cfg.get("output") or {}
    if out_cfg.get("mode") == "in_place":
        return input_dir
    if out_cfg.get("outputDir"):
        return Path(out_cfg["outputDir"])
    return input_dir / (out_cfg.get("outputSubfolder") or "FrameLog")


def build_critique_map(cfg: dict) -> dict[str, str]:
    """Map output filename -> critique text (truncated to Google Photos 1000-char limit)."""
    import re
    d = cfg.get("defaults") or {}
    film_name = (d.get("film") or {}).get("name", "")
    cam_model = (d.get("camera") or {}).get("model", "")
    default_lens = (d.get("lens") or {}).get("name", "")
    prefix = "".join(w.capitalize() for w in re.split(r"[^a-zA-Z0-9]+", film_name) if w)
    out_cfg = cfg.get("output") or {}
    rename_files = out_cfg.get("renameFiles", True)
    numbering = out_cfg.get("numbering", "chronological")
    frames = list((cfg.get("overrides") or {}).get("frames", {}).items())
    if numbering == "chronological":
        frames.sort(key=lambda kv: (kv[1]["date"], kv[1]["time"], -int(kv[0]) if kv[0].isdigit() else kv[0]))
    else:
        frames.sort(key=lambda kv: int(kv[0]) if kv[0].isdigit() else kv[0])
    cmap = {}
    for seq, (k, fr) in enumerate(frames, start=1):
        crit = (fr.get("critique") or "").strip()
        if not crit:
            continue
        lens_name = (fr.get("lens") or {}).get("name") or default_lens
        gear_line = " · ".join(p for p in (cam_model, lens_name, film_name) if p)
        if gear_line and "📷" not in crit:
            crit = f"{crit}\n\n📷 {gear_line}"
        ext = Path(fr["file"]).suffix.lower().lstrip(".")
        if rename_files:
            num = seq if numbering == "chronological" else int(k)
            fname = f"{prefix}_{fr['date'].replace('-', '')}{fr['time'].replace(':', '')}_{num:02d}.{ext}"
        else:
            fname = fr["file"]
        cmap[fname] = crit[:995]
    return cmap


def main():
    ap = argparse.ArgumentParser(description="Upload FilmTag photos to Google Photos and add to multiple albums.")
    ap.add_argument("--job", required=True, help="Path to filmtag job JSON")
    ap.add_argument("--albums", nargs="*", help="Override album titles from job.json")
    ap.add_argument("--cleanup", choices=["none", "subfolder", "trash", "delete"], help="Local cleanup mode after verified upload")
    ap.add_argument("--patch-descriptions", action="store_true", help="Patch descriptions on already-uploaded app-owned photos in the first album instead of re-uploading")
    ap.add_argument("--dry-run", action="store_true", help="List files and target albums without uploading")
    args = ap.parse_args()

    job_path = Path(args.job).resolve()
    cfg = json.loads(job_path.read_text(encoding="utf-8"))
    gp_cfg = cfg.get("googlePhotos") or {}

    upload_dir = resolve_upload_dir(cfg)
    if not upload_dir.exists():
        raise SystemExit(f"Output directory not found: {upload_dir}")

    include_index = bool(gp_cfg.get("uploadIndexSheet", False))
    files = sorted(
        p for p in upload_dir.iterdir()
        if p.is_file()
        and p.suffix.lower() in IMAGE_EXTS
        and (include_index or not is_index_file(p.name))
    )
    if not files:
        raise SystemExit(f"No image files found in {upload_dir}")

    albums = args.albums if args.albums is not None else gp_cfg.get("albums", [])
    if args.dry_run:
        print(f"[DRY RUN] Would upload {len(files)} files from {upload_dir}")
        print(f"[DRY RUN] Target Google Photos albums: {albums or '(library only, no album)'}")
        return

    client_secret = Path(os.path.expanduser(gp_cfg.get("clientSecretPath") or "~/.config/filmtag/client_secret.json"))
    token_path = Path(os.path.expanduser(gp_cfg.get("tokenPath") or "~/.config/filmtag/gphotos_token.json"))
    creds = get_credentials(client_secret, token_path)
    token = creds.token
    critique_map = build_critique_map(cfg)

    if args.patch_descriptions:
        if not albums:
            raise SystemExit("--patch-descriptions requires at least one album in googlePhotos.albums")
        cache = gp_cfg.get("albumIdCache") or {}
        alb_map = ensure_albums(token, [albums[0]], cache)
        alb_id = alb_map[albums[0]]["id"]
        all_items, pt = [], None
        while True:
            body = {"albumId": alb_id, "pageSize": 100}
            if pt:
                body["pageToken"] = pt
            res = api_json("POST", f"{API_BASE}/mediaItems:search", token, body)
            all_items.extend(res.get("mediaItems", []))
            pt = res.get("nextPageToken")
            if not pt:
                break
        patched = 0
        for item in all_items:
            fn = item.get("filename", "")
            if fn in critique_map:
                api_json("PATCH", f"{API_BASE}/mediaItems/{item['id']}?updateMask=description", token, {
                    "description": critique_map[fn]
                })
                patched += 1
        print(f"Patched descriptions on {patched} photos in '{albums[0]}'.")
        return

    # 1. Upload raw bytes -> uploadTokens
    new_items = []
    for i, fp in enumerate(files, start=1):
        print(f"[{i}/{len(files)}] Uploading {fp.name}...")
        up_token = upload_bytes(token, fp)
        if fp.name in critique_map:
            desc = critique_map[fp.name]
        elif is_index_file(fp.name):
            desc = index_description(cfg)
        else:
            desc = fp.stem
        new_items.append({
            "description": desc,
            "simpleMediaItem": {"fileName": fp.name, "uploadToken": up_token},
        })

    # 2. Ensure albums first, then batchCreate media items (passing first albumId directly)
    cache = gp_cfg.get("albumIdCache") or {}
    alb_map = ensure_albums(token, albums, cache) if albums else {}
    first_album_id = alb_map[albums[0]]["id"] if albums else None

    created_ids = []
    for start in range(0, len(new_items), 50):
        chunk = new_items[start : start + 50]
        payload = {"newMediaItems": chunk}
        if first_album_id:
            payload["albumId"] = first_album_id
        res = api_json("POST", f"{API_BASE}/mediaItems:batchCreate", token, payload)
        for r in res.get("newMediaItemResults", []):
            status = r.get("status", {})
            if status.get("code", 0) != 0 and status.get("message", "Success") != "Success":
                print("  WARN:", status)
            mi = r.get("mediaItem")
            if mi and mi.get("id"):
                created_ids.append(mi["id"])

    print(f"Created {len(created_ids)}/{len(files)} media items in Google Photos.")
    if first_album_id:
        print(f"Added {len(created_ids)} items to album '{albums[0]}' -> {alb_map[albums[0]].get('productUrl', first_album_id)}")

    # 3. Attach to remaining app-created albums
    # Fast path: batchAddMediaItems works for all app-owned items.
    # Fallback: if any items were deduplicated against pre-existing non-app items,
    # Google Photos rejects them in batchAddMediaItems (400), so fall back to batchCreate(albumId).
    if len(albums) > 1 and created_ids:
        for title in albums[1:]:
            alb = alb_map[title]
            alb_id = alb["id"]
            fast_ok = True
            for start in range(0, len(created_ids), 50):
                batch_ids = created_ids[start : start + 50]
                try:
                    api_json("POST", f"{API_BASE}/albums/{alb_id}:batchAddMediaItems", token, {
                        "mediaItemIds": batch_ids
                    })
                except RuntimeError as exc:
                    if "400" in str(exc):
                        fast_ok = False
                        break
                    raise
            if not fast_ok:
                print(f"  Some items were deduplicated (non-app-owned); adding via batchCreate to '{title}'...")
                fb_items = []
                for fp in files:
                    ut = upload_bytes(token, fp)
                    fb_items.append({
                        "description": fp.stem,
                        "simpleMediaItem": {"fileName": fp.name, "uploadToken": ut},
                    })
                for start in range(0, len(fb_items), 50):
                    api_json("POST", f"{API_BASE}/mediaItems:batchCreate", token, {
                        "albumId": alb_id,
                        "newMediaItems": fb_items[start : start + 50],
                    })
            print(f"Added {len(files)} items to album '{title}' -> {alb.get('productUrl', alb_id)}")

    if albums:
        gp_cfg["albumIdCache"] = cache
        cfg["googlePhotos"] = gp_cfg
        job_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 4. Optional local cleanup (ONLY if all files were created in Google Photos)
    cleanup_mode = args.cleanup or gp_cfg.get("cleanupAfterUpload", "delete")
    if cleanup_mode != "none":
        if len(created_ids) != len(files):
            print(f"SKIP cleanup: only {len(created_ids)}/{len(files)} items confirmed.")
            return
        input_dir = Path(cfg["inputDir"])
        if cleanup_mode == "subfolder":
            if upload_dir != input_dir and upload_dir.exists():
                shutil.rmtree(upload_dir)
                print(f"Cleanup (subfolder): removed {upload_dir}")
        elif cleanup_mode == "trash":
            trash_dir = Path.home() / ".Trash"
            target = input_dir
            dst = trash_dir / target.name
            if dst.exists():
                dst = trash_dir / f"{target.name}_{int(time.time())}"
            shutil.move(str(target), str(dst))
            print(f"Cleanup (trash): moved {target} -> {dst}")
        elif cleanup_mode == "delete":
            shutil.rmtree(input_dir)
            print(f"Cleanup (delete): permanently removed {input_dir}")


if __name__ == "__main__":
    main()
