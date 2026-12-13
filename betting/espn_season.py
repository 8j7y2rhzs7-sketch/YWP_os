"""ESPN season year + dated RS gamelog rows.

LOCKED 2026-12-10 — user catch: weed/PLACE graded 2025-26 L5 while slate was 2026-27.
Default ESPN gamelog without ?season= and without date-sort will lie.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Iterable
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")


def espn_season_year(when: datetime | None = None) -> int:
    """ESPN season param for NBA/NHL/NCAAM.

    Aug–Dec calendar year Y → season Y+1 (e.g. Dec 2026 → 2027 = 2026-27).
    Jan–Jul calendar year Y → season Y (e.g. Jun 2026 → 2026 = 2025-26).
    """
    when = when or datetime.now(ET)
    if when.tzinfo is None:
        when = when.replace(tzinfo=ET)
    else:
        when = when.astimezone(ET)
    return when.year + 1 if when.month >= 8 else when.year


def is_preseason_label(label: str) -> bool:
    return "pre" in (label or "").lower()


def is_regular_season_label(label: str) -> bool:
    lab = (label or "").lower()
    if "pre" in lab:
        return False
    # Keep RS; drop postseason / play-in unless caller wants them
    if "post" in lab or "playoff" in lab or "play in" in lab or "play-in" in lab:
        return False
    return "regular" in lab or lab == "" or "season" in lab


def dated_rs_rows(
    gamelog: dict,
    cat_names: Iterable[str],
    *,
    keep: int = 12,
    before: datetime | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Build unique RS rows oldest→newest, truncated to most recent `keep`.

    Attaches gameDate when ESPN events meta provides it.
    Returns (rows, meta) where meta has season labels / counts.
    """
    names = list(gamelog.get("names") or [])
    idx = {c: names.index(c) for c in cat_names if c in names}
    evmeta = gamelog.get("events") or {}
    if not isinstance(evmeta, dict):
        evmeta = {}

    before_et = None
    if before is not None:
        before_et = before if before.tzinfo else before.replace(tzinfo=ET)
        before_et = before_et.astimezone(ET)

    by_eid: dict[str, dict[str, Any]] = {}
    season_labels: list[str] = []

    for st in gamelog.get("seasonTypes") or []:
        label = st.get("displayName") or ""
        if is_preseason_label(label):
            continue
        if not is_regular_season_label(label):
            continue
        season_labels.append(label)
        for cat in st.get("categories") or []:
            for ev in cat.get("events") or []:
                eid = str(ev.get("eventId") or "")
                if not eid:
                    continue
                vals = ev.get("stats") or []
                row: dict[str, Any] = {"eventId": eid}
                for c, i in idx.items():
                    row[c] = vals[i] if i < len(vals) else "NOT_FETCHED"
                meta = evmeta.get(eid) or {}
                dt = meta.get("gameDate") or meta.get("date")
                if dt:
                    try:
                        when = datetime.fromisoformat(str(dt).replace("Z", "+00:00"))
                        row["gameDate"] = when.astimezone(ET).isoformat()
                        row["_sort"] = when.astimezone(ET)
                    except Exception:
                        row["gameDate"] = str(dt)
                        row["_sort"] = None
                else:
                    row["gameDate"] = None
                    row["_sort"] = None
                # Prefer row that has a date if we see eid twice
                prev = by_eid.get(eid)
                if prev is None or (prev.get("_sort") is None and row.get("_sort") is not None):
                    by_eid[eid] = row

    dated = [r for r in by_eid.values() if r.get("_sort") is not None]
    undated = [r for r in by_eid.values() if r.get("_sort") is None]

    if before_et is not None:
        dated = [r for r in dated if r["_sort"] < before_et]

    dated.sort(key=lambda r: r["_sort"])
    # Undated appended only if we have nothing dated (should be rare)
    rows = dated if dated else undated

    # Most recent N, chronological oldest→newest
    if keep and len(rows) > keep:
        rows = rows[-keep:]

    for r in rows:
        r.pop("_sort", None)

    meta = {
        "season_labels": season_labels,
        "n_unique": len(by_eid),
        "n_dated": len(dated) if dated else 0,
        "n_kept": len(rows),
        "order": "oldest_to_newest_by_gameDate",
        "window": f"last_{keep}_RS",
    }
    return rows, meta
