"""Build the bundled MTG set snapshot and local set icons.

Data sources:
  * Scryfall  https://api.scryfall.com/sets
  * 大学院废墟 https://mtgch.com/api/v1/sets  (Simplified Chinese names)

Usage:
  python tools/build_snapshot.py [--force-icons] [--skip-icons]
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.data_merge import merge_sets  # noqa: E402

DATA_DIR = ROOT / "data"
ICONS_DIR = ROOT / "web" / "icons"
SNAPSHOT_PATH = DATA_DIR / "sets_snapshot.json"

SCRYFALL_URL = "https://api.scryfall.com/sets"
MTGCH_URL = "https://mtgch.com/api/v1/sets"
UA_APP = "MtgSetChecklist/1.0 (local desktop checklist)"
UA_BROWSER = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
CODE_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


def fetch_json(url: str, headers: dict, timeout: int = 25):
    session = requests.Session()
    resp = session.get(url, headers=headers, timeout=timeout)
    resp.raise_for_status()
    payload = resp.json()
    if isinstance(payload, dict) and "data" in payload and isinstance(payload["data"], list):
        return payload["data"]
    if isinstance(payload, list):
        return payload
    raise ValueError(f"Unexpected payload from {url}")


def merge_sources(scryfall: list[dict], mtgch: list[dict]) -> list[dict]:
    return merge_sets(scryfall, mtgch)


def download_icon(code: str, url: str, force: bool) -> tuple[str, str | None]:
    target = ICONS_DIR / f"set_{code}.svg"
    if target.exists() and target.stat().st_size > 80 and not force:
        return code, None
    try:
        resp = requests.get(
            url,
            headers={"User-Agent": UA_APP, "Accept": "image/svg+xml,*/*"},
            timeout=20,
        )
        if resp.status_code != 200:
            return code, f"HTTP {resp.status_code}"
        body = resp.content
        if b"<svg" not in body[:600].lower():
            return code, "not an SVG"
        target.write_bytes(body)
        return code, None
    except Exception as exc:  # noqa: BLE001
        return code, str(exc)


def download_icons(sets: list[dict], force: bool) -> None:
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    todo = []
    for item in sets:
        code = item["code"]
        url = item.get("icon_uri") or ""
        if not CODE_RE.match(code) or not url:
            continue
        target = ICONS_DIR / f"set_{code}.svg"
        if target.exists() and target.stat().st_size > 80 and not force:
            continue
        todo.append((code, url))

    print(f"Downloading {len(todo)} icons …")
    failures = []
    done = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(download_icon, code, url, force) for code, url in todo]
        for fut in concurrent.futures.as_completed(futures):
            code, err = fut.result()
            done += 1
            if err:
                failures.append((code, err))
            if done % 100 == 0:
                print(f"  {done}/{len(todo)}")
                time.sleep(0.15)

    if failures:
        print(f"  {len(failures)} icon failures:")
        for code, err in failures[:25]:
            print(f"    {code}: {err}")
    else:
        print("  all icons downloaded")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force-icons", action="store_true")
    parser.add_argument("--skip-icons", action="store_true")
    parser.add_argument("--from-raw", action="store_true", help="Use research/*.json instead of the network")
    args = parser.parse_args()

    if args.from_raw:
        scryfall = json.loads((ROOT / "research" / "scryfall" / "sets.json").read_text("utf-8"))["data"]
        mtgch = json.loads((ROOT / "research" / "mtgch" / "sets.json").read_text("utf-8"))
    else:
        print("Fetching Scryfall sets …")
        scryfall = fetch_json(SCRYFALL_URL, {"User-Agent": UA_APP, "Accept": "application/json"})
        time.sleep(0.2)
        print("Fetching mtgch sets …")
        mtgch = fetch_json(MTGCH_URL, {"User-Agent": UA_BROWSER, "Accept": "application/json"})

    print(f"Scryfall: {len(scryfall)} sets, mtgch: {len(mtgch)} sets")
    sets = merge_sources(scryfall, mtgch)

    zh_missing = [s["code"] for s in sets if not s["name_zh"]]
    types = Counter(s["set_type"] for s in sets)
    print(f"Merged: {len(sets)} sets; types: {dict(types.most_common())}")
    print(f"Missing Chinese names: {len(zh_missing)} {zh_missing[:10]}")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now().astimezone().isoformat(timespec="seconds")
    snapshot = {
        "schema": 1,
        "generated_at": generated_at,
        "sources": {
            "scryfall": SCRYFALL_URL,
            "mtgch": MTGCH_URL,
        },
        "sets": sets,
    }
    SNAPSHOT_PATH.write_text(
        json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"Wrote {SNAPSHOT_PATH.relative_to(ROOT)} ({SNAPSHOT_PATH.stat().st_size:,} bytes)")

    if not args.skip_icons:
        download_icons(sets, args.force_icons)

    return 0


if __name__ == "__main__":
    sys.exit(main())
