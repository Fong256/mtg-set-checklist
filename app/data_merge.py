"""Merge Scryfall and mtgch set lists into the normalized checklist format."""

from __future__ import annotations

import re

CODE_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,23}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def normalize_code(value) -> str:
    return str(value or "").strip().lower()


def _index(items) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for item in items or []:
        if not isinstance(item, dict):
            continue
        code = normalize_code(item.get("code"))
        if code and CODE_RE.match(code):
            out[code] = item
    return out


def _int(value, default=0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _fix_hierarchy(sets: list[dict]) -> None:
    """Drop invalid parent links and break cycles."""
    by_code = {item["code"]: item for item in sets}
    for item in sets:
        parent = item.get("parent")
        if parent and (parent == item["code"] or parent not in by_code):
            item["parent"] = None

    for item in sets:
        code = item["code"]
        seen = {code}
        cur = item.get("parent")
        while cur:
            if cur in seen:
                item["parent"] = None
                break
            seen.add(cur)
            cur = by_code[cur].get("parent")


def merge_sets(scryfall=None, mtgch=None, prior=None) -> list[dict]:
    """Build normalized sets from live sources.

    Pass ``None`` for a source that failed / is unavailable: data from the other
    source is used, falling back to ``prior`` (the last known good sets) for the
    missing fields (Chinese names, parent links, icons).
    """
    sf = _index(scryfall) if scryfall is not None else None
    mc = _index(mtgch) if mtgch is not None else None
    prior_map = _index(prior)

    if sf is not None and mc is not None:
        codes = sorted(set(sf) | set(mc))
    elif sf is not None:
        codes = sorted(sf)
    elif mc is not None:
        codes = sorted(mc)
    else:
        raise ValueError("no source available")

    merged: list[dict] = []
    for code in codes:
        s = sf.get(code) if sf is not None else None
        m = mc.get(code) if mc is not None else None
        p = prior_map.get(code, {})
        base = s or m or p
        if not base:
            continue

        name = str(base.get("name") or p.get("name") or "").strip()
        released_at = str(base.get("released_at") or p.get("released_at") or "").strip()
        if not name or not DATE_RE.match(released_at):
            continue

        # Chinese name: mtgch is authoritative whenever it is available.
        if m is not None:
            name_zh = str(m.get("translated_name") or "").strip()
        else:
            name_zh = str(p.get("name_zh") or "").strip()

        # Parent: Scryfall first, mtgch as supplement/fallback.
        candidates = []
        if s is not None:
            candidates.append(s.get("parent_set_code"))
        if m is not None:
            candidates.append(m.get("parent_set_code"))
        if s is None and m is None:
            candidates.append(p.get("parent"))
        if s is not None and m is None:
            # Keep mtgch-only parent links (e.g. Commander 2020 -> Ikoria) intact
            # while mtgch is temporarily unreachable.
            candidates.append(p.get("parent"))
        parent = next((normalize_code(c) for c in candidates if normalize_code(c)), None)

        if s is not None:
            icon_uri = s.get("icon_svg_uri") or (m or {}).get("icon_svg_uri") or p.get("icon_uri") or ""
        elif m is not None:
            icon_uri = m.get("icon_svg_uri") or p.get("icon_uri") or ""
        else:
            icon_uri = p.get("icon_uri") or ""

        merged.append(
            {
                "code": code,
                "name": name,
                "name_zh": name_zh,
                "released_at": released_at,
                "set_type": str(base.get("set_type") or p.get("set_type") or "unknown").strip(),
                "parent": parent,
                "card_count": _int(base.get("card_count"), _int(p.get("card_count"), 0)),
                "digital": bool(base.get("digital", p.get("digital", False))),
                "icon_uri": icon_uri,
            }
        )

    _fix_hierarchy(merged)
    return merged


def validate_sets(sets) -> bool:
    if not isinstance(sets, list) or not sets:
        return False
    for item in sets:
        if not isinstance(item, dict):
            return False
        if not CODE_RE.match(str(item.get("code") or "")):
            return False
        if not DATE_RE.match(str(item.get("released_at") or "")):
            return False
        if not item.get("name"):
            return False
    return True
