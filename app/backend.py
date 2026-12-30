"""Persistence, data cache and live synchronisation with Scryfall / mtgch."""

from __future__ import annotations

import concurrent.futures
import json
import logging
import os
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import requests

from . import APP_ID, APP_NAME, __version__
from .data_merge import CODE_RE, merge_sets, validate_sets

log = logging.getLogger(__name__)

SCRYFALL_URL = "https://api.scryfall.com/sets"
MTGCH_URL = "https://mtgch.com/api/v1/sets"
UA_APP = "MtgSetChecklist/1.0 (local desktop checklist)"
UA_BROWSER = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

SOURCE_LABELS = {"scryfall": "Scryfall", "mtgch": "大学院废墟 mtgch"}
# "digital" is a pseudo-type: it hides sets without physical cards (Arena / MTGO only).
EXCLUDABLE_TYPES = ("token", "memorabilia", "alchemy", "digital")


def _clean_marks(raw) -> dict[str, str]:
    """Normalise a {code: timestamp} mark map from untrusted JSON."""
    out: dict[str, str] = {}
    if not isinstance(raw, dict):
        return out
    stamp = now_iso()
    for code, value in raw.items():
        code = str(code).strip().lower()
        if not CODE_RE.match(code):
            continue
        if value is True:
            out[code] = stamp
        elif isinstance(value, str) and value:
            out[code] = value
        elif isinstance(value, dict) and (value.get("checked") or value.get("pending")):
            out[code] = str(value.get("at") or stamp)
    return out


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def resource_root() -> Path:
    """Directory containing bundled resources (handles PyInstaller one-file)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def _parse_iso(value):
    try:
        dt = datetime.fromisoformat(str(value))
        if dt.tzinfo is None:
            dt = dt.astimezone()
        return dt
    except (TypeError, ValueError):
        return None


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except Exception as exc:  # noqa: BLE001
        log.warning("Failed to read %s: %s", path, exc)
        return None


def _atomic_write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for attempt in range(4):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 3:
                raise
            time.sleep(0.08 * (attempt + 1))


class Backend:
    def __init__(self, data_dir: Path | None = None):
        self.resource_root = resource_root()
        self.web_dir = self.resource_root / "web"
        self.bundled_icons_dir = self.web_dir / "icons"
        self.bundled_snapshot_path = self.resource_root / "data" / "sets_snapshot.json"

        if data_dir is None:
            env_dir = os.environ.get("MTG_CHECKLIST_DATA_DIR")
            if env_dir:
                data_dir = Path(env_dir)
            else:
                base = os.environ.get("APPDATA") or str(Path.home())
                data_dir = Path(base) / APP_ID
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.user_icons_dir = self.data_dir / "icons"
        self.user_icons_dir.mkdir(parents=True, exist_ok=True)

        self.state_path = self.data_dir / "state.json"
        self.cache_path = self.data_dir / "sets_cache.json"
        # Optional overrides are useful for testing against a local mock server.
        self.scryfall_url = os.environ.get("MTG_CHECKLIST_SCRYFALL_URL") or SCRYFALL_URL
        self.mtgch_url = os.environ.get("MTG_CHECKLIST_MTGCH_URL") or MTGCH_URL

        self._lock = threading.RLock()          # guards state + sets
        self._save_lock = threading.Lock()      # serialises state file writes
        self._sync_lock = threading.Lock()

        self.state: dict = {"schema": 1, "checks": {}, "pending": {}, "settings": {}}
        self.sets: list[dict] = []
        self._sets_by_code: dict[str, dict] = {}
        self.sync_meta: dict = {
            "updated_at": None,
            "origin": "bundled",
            "sources_status": {},
            "last_error": None,
            "last_attempt_at": None,
            "icon_version": int(time.time()),
        }
        self._last_save_seq = 0

        self._load_state()
        self._load_sets()

    # ------------------------------------------------------------------ paths

    def bundled_icon(self, code: str) -> Path:
        return self.bundled_icons_dir / f"set_{code}.svg"

    def user_icon(self, code: str) -> Path:
        return self.user_icons_dir / f"set_{code}.svg"

    # ------------------------------------------------------------------ state

    def _load_state(self) -> None:
        raw = _read_json(self.state_path)
        if not isinstance(raw, dict):
            return
        clean_checks = _clean_marks(raw.get("checks"))
        clean_pending = _clean_marks(raw.get("pending"))
        # "done" always wins if a code somehow appears in both maps.
        for code in list(clean_pending):
            if code in clean_checks:
                del clean_pending[code]
        settings = raw.get("settings") if isinstance(raw.get("settings"), dict) else {}
        clean_settings = {"pinned": bool(settings.get("pinned", True))}
        if settings.get("theme") in ("dark", "light"):
            clean_settings["theme"] = settings["theme"]
        win = settings.get("window")
        if isinstance(win, dict) and isinstance(win.get("x"), (int, float)) and isinstance(win.get("y"), (int, float)):
            clean_settings["window"] = {"x": int(win["x"]), "y": int(win["y"])}
        excluded = settings.get("excluded_types")
        if isinstance(excluded, list):
            clean_settings["excluded_types"] = [t for t in EXCLUDABLE_TYPES if t in excluded]
        self.state = {
            "schema": 1,
            "checks": clean_checks,
            "pending": clean_pending,
            "settings": clean_settings,
        }

    def _save_state(self) -> None:
        with self._save_lock:
            with self._lock:
                payload = json.loads(json.dumps(self.state))
            try:
                _atomic_write_json(self.state_path, payload)
            except Exception:  # noqa: BLE001
                log.exception("Could not write state file")

    # ------------------------------------------------------------------ sets

    def _load_sets(self) -> None:
        snapshot = _read_json(self.bundled_snapshot_path)
        bundle_sets = snapshot.get("sets") if isinstance(snapshot, dict) else None
        bundle_at = snapshot.get("generated_at") if isinstance(snapshot, dict) else None
        bundle_at = _parse_iso(bundle_at) if bundle_at else None

        cache = _read_json(self.cache_path)
        cache_sets = cache.get("sets") if isinstance(cache, dict) else None
        cache_at = _parse_iso(cache.get("updated_at")) if isinstance(cache, dict) else None

        chosen, origin, updated_at, sources_status = None, "bundled", None, {}
        if validate_sets(cache_sets) and cache_at is not None:
            use_cache = True
            if validate_sets(bundle_sets) and bundle_at is not None and cache_at < bundle_at:
                use_cache = False
            if use_cache:
                chosen, origin, updated_at = cache_sets, "cache", cache_at.isoformat(timespec="seconds")
                sources_status = cache.get("sources_status") or {}
        if chosen is None and validate_sets(bundle_sets):
            chosen, origin = bundle_sets, "bundled"
            updated_at = bundle_at.isoformat(timespec="seconds") if bundle_at else None
            sources_status = {"scryfall": "bundled", "mtgch": "bundled"}

        if chosen is None:
            log.error("No usable set data found (snapshot=%s, cache=%s)", self.bundled_snapshot_path, self.cache_path)
            chosen = []
            updated_at = None

        with self._lock:
            self.sets = chosen
            self._sets_by_code = {item["code"]: item for item in chosen}
            self.sync_meta.update(
                {
                    "updated_at": updated_at,
                    "origin": origin,
                    "sources_status": sources_status,
                    "last_error": None,
                    "last_attempt_at": None,
                    "icon_version": int(time.time()),
                }
            )
        log.info("Loaded %d sets from %s (updated_at=%s)", len(chosen), origin, updated_at)

    def _icon_version(self) -> int:
        with self._lock:
            return int(self.sync_meta.get("icon_version") or 1)

    # ------------------------------------------------------------------ API used by frontend

    def get_pinned(self) -> bool:
        with self._lock:
            return bool(self.state["settings"].get("pinned", True))

    def set_pinned(self, pinned: bool) -> bool:
        with self._lock:
            self.state["settings"]["pinned"] = bool(pinned)
        self._save_state()
        return bool(pinned)

    def set_theme(self, theme: str) -> None:
        if theme not in ("dark", "light"):
            return
        with self._lock:
            self.state["settings"]["theme"] = theme
        self._save_state()

    def set_excluded_types(self, types) -> list[str]:
        clean: list[str] = []
        if isinstance(types, (list, tuple, set)):
            clean = [t for t in EXCLUDABLE_TYPES if t in types]
        with self._lock:
            self.state["settings"]["excluded_types"] = clean
        self._save_state()
        return clean

    def schedule_window_position_save(self, x: int, y: int) -> None:
        with self._lock:
            self.state["settings"]["window"] = {"x": int(x), "y": int(y)}
            old_timer = getattr(self, "_pos_timer", None)
            if old_timer is not None:
                old_timer.cancel()
            timer = threading.Timer(0.6, self._save_state)
            timer.daemon = True
            self._pos_timer = timer
        timer.start()

    def bootstrap(self) -> dict:
        with self._lock:
            # A fresh page session restarts its save sequence at 1, so reset the
            # stale-sequence guard here (otherwise saves after an F5 reload
            # could be ignored).
            self._last_save_seq = 0
            sets = list(self.sets)
            checks = dict(self.state["checks"])
            pending = dict(self.state.get("pending", {}))
            settings = {
                "pinned": bool(self.state["settings"].get("pinned", True)),
                "theme": self.state["settings"].get("theme", "dark"),
                "excluded_types": list(self.state["settings"].get("excluded_types", [])),
            }
            sync = dict(self.sync_meta)
        return {
            "ok": True,
            "version": __version__,
            "app_name": APP_NAME,
            "sets": sets,
            "checks": checks,
            "pending": pending,
            "settings": settings,
            "sync": sync,
            "data_dir": str(self.data_dir),
            "resource_root": str(self.resource_root),
        }

    def save_checks(self, checks, pending=None, seq: int = 0) -> dict:
        if not isinstance(checks, dict):
            return {"ok": False, "error": "invalid payload"}
        if pending is None:
            pending = {}
        if not isinstance(pending, dict):
            return {"ok": False, "error": "invalid payload"}
        # Larger payloads than the number of sets + orphans are rejected.
        if len(checks) > 30000 or len(pending) > 30000:
            return {"ok": False, "error": "too many entries"}
        with self._lock:
            try:
                seq_int = int(seq or 0)
            except (TypeError, ValueError):
                seq_int = 0
            if seq_int and seq_int < self._last_save_seq:
                return {
                    "ok": True,
                    "stale": True,
                    "count": len(self.state["checks"]),
                    "pending": len(self.state.get("pending", {})),
                }
            if seq_int:
                self._last_save_seq = seq_int

            clean = _clean_marks(checks)
            clean_pending = _clean_marks(pending)
            for code in list(clean_pending):
                if code in clean:
                    del clean_pending[code]
            self.state["checks"] = clean
            self.state["pending"] = clean_pending
        self._save_state()
        return {"ok": True, "count": len(clean), "pending": len(clean_pending)}

    # ------------------------------------------------------------------ sync

    def _fetch_scryfall(self):
        try:
            resp = requests.get(
                self.scryfall_url,
                headers={"User-Agent": UA_APP, "Accept": "application/json"},
                timeout=(6, 18),
            )
            resp.raise_for_status()
            payload = resp.json()
            data = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(data, list) or len(data) < 50:
                raise ValueError("unexpected Scryfall response")
            return data, None
        except Exception as exc:  # noqa: BLE001
            log.warning("Scryfall fetch failed: %s", exc)
            return None, self._friendly_error(exc)

    def _fetch_mtgch(self):
        try:
            resp = requests.get(
                self.mtgch_url,
                headers={"User-Agent": UA_BROWSER, "Accept": "application/json"},
                timeout=(6, 18),
            )
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, dict) and isinstance(data.get("data"), list):
                data = data["data"]
            if not isinstance(data, list) or len(data) < 50:
                raise ValueError("unexpected mtgch response")
            return data, None
        except Exception as exc:  # noqa: BLE001
            log.warning("mtgch fetch failed: %s", exc)
            return None, self._friendly_error(exc)

    @staticmethod
    def _friendly_error(exc: Exception) -> str:
        name = type(exc).__name__
        if isinstance(exc, requests.Timeout) or "timed out" in str(exc).lower():
            return "连接超时"
        if isinstance(exc, requests.ConnectionError):
            return "无法连接网络"
        status = getattr(getattr(exc, "response", None), "status_code", None)
        if status:
            return f"服务返回 HTTP {status}"
        if isinstance(exc, ValueError):
            return "返回数据格式异常"
        if name in ("SSLError", "JSONDecodeError"):
            return "安全连接或数据解析失败"
        return "网络请求失败"

    def _ensure_icons(self, sets: list[dict]) -> int:
        """Download icons for sets that have no bundled and no cached icon."""
        pending = []
        for item in sets:
            code = item["code"]
            if self.bundled_icon(code).exists() or self.user_icon(code).exists():
                continue
            url = item.get("icon_uri")
            if url:
                pending.append((code, url))
        if not pending:
            return 0
        pending = pending[:24]

        def _one(code_url):
            code, url = code_url
            try:
                resp = requests.get(
                    url,
                    headers={"User-Agent": UA_APP, "Accept": "image/svg+xml,*/*"},
                    timeout=(4, 8),
                )
                if resp.status_code == 200 and b"<svg" in resp.content[:600].lower():
                    self.user_icon(code).write_bytes(resp.content)
                    return True
            except Exception as exc:  # noqa: BLE001
                log.info("Icon download failed for %s: %s", code, exc)
            return False

        got = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            for ok in pool.map(_one, pending):
                got += 1 if ok else 0
        return got

    def sync_now(self) -> dict:
        with self._sync_lock:
            log.info("Sync started")
            started = time.time()
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                f_sf = pool.submit(self._fetch_scryfall)
                f_mc = pool.submit(self._fetch_mtgch)
                sf_data, sf_err = f_sf.result()
                mc_data, mc_err = f_mc.result()

            attempt_at = now_iso()
            with self._lock:
                current_sets = list(self.sets)

            if sf_data is None and mc_data is None:
                message = "无法更新数据，请检查网络连接后重试"
                with self._lock:
                    self.sync_meta["last_error"] = message
                    self.sync_meta["last_attempt_at"] = attempt_at
                    self.sync_meta["sources_status"] = {
                        "scryfall": sf_err or "error",
                        "mtgch": mc_err or "error",
                    }
                    sync_copy = dict(self.sync_meta)
                log.warning("Sync failed after %.1fs: %s / %s", time.time() - started, sf_err, mc_err)
                return {
                    "ok": False,
                    "error": message,
                    "detail": {"scryfall": sf_err, "mtgch": mc_err},
                    "sync": sync_copy,
                }

            try:
                merged = merge_sets(sf_data, mc_data, prior=current_sets)
            except Exception as exc:  # noqa: BLE001
                log.exception("Merge failed")
                return {"ok": False, "error": "数据合并失败", "detail": str(exc)}

            if not validate_sets(merged):
                return {"ok": False, "error": "数据源返回了无效内容，已保留本地清单"}

            old_codes = {item["code"] for item in current_sets}
            new_codes = {item["code"] for item in merged}
            added = sorted(new_codes - old_codes)
            removed = sorted(old_codes - new_codes)
            old_by = {item["code"]: item for item in current_sets}
            changed_zh = 0
            changed_parent = 0
            for item in merged:
                prev = old_by.get(item["code"])
                if not prev:
                    continue
                if (prev.get("name_zh") or "") != (item.get("name_zh") or ""):
                    changed_zh += 1
                if (prev.get("parent") or None) != (item.get("parent") or None):
                    changed_parent += 1

            icons_added = self._ensure_icons(merged)
            updated_at = now_iso()
            sources_status = {
                "scryfall": "ok" if sf_data is not None else f"error: {sf_err}",
                "mtgch": "ok" if mc_data is not None else f"error: {mc_err}",
            }
            cache_payload = {
                "schema": 1,
                "updated_at": updated_at,
                "sources_status": sources_status,
                "sets": merged,
            }
            try:
                _atomic_write_json(self.cache_path, cache_payload)
            except Exception:  # noqa: BLE001
                log.exception("Could not write set cache")

            icon_version = int(time.time() * 1000)
            with self._lock:
                self.sets = merged
                self._sets_by_code = {item["code"]: item for item in merged}
                self.sync_meta.update(
                    {
                        "updated_at": updated_at,
                        "origin": "live",
                        "sources_status": sources_status,
                        "last_error": None,
                        "last_attempt_at": attempt_at,
                        "icon_version": icon_version,
                    }
                )
                sync_copy = dict(self.sync_meta)

            partial = sf_data is None or mc_data is None
            log.info(
                "Sync done in %.1fs: %d sets, +%d/-%d, zh changes %d, icons +%d, partial=%s",
                time.time() - started,
                len(merged),
                len(added),
                len(removed),
                changed_zh,
                icons_added,
                partial,
            )
            return {
                "ok": True,
                "sets": merged,
                "added": added,
                "removed": removed,
                "changed": changed_zh + changed_parent + icons_added,
                "partial": partial,
                "sources": sources_status,
                "sync": sync_copy,
            }
