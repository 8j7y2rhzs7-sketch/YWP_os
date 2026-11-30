#!/usr/bin/env python3
"""Clean NBA L10 PTS/REB/AST picklist with real NBA outs only."""
from __future__ import annotations

import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

STORE = Path("/cursor/stores/self/betting")
OUT = Path("/workspace/betting")

TEAM_NORM = {
    "GSW": "GS",
    "NOP": "NO",
    "NYK": "NY",
    "SAS": "SA",
    "UTA": "UTAH",
    "WAS": "WSH",
}
FIELDS = {"PTS": "points", "REB": "totalRebounds", "AST": "assists"}
LINES = {
    "PTS": [x + 0.5 for x in range(5, 36)],
    "REB": [x + 0.5 for x in range(3, 18)],
    "AST": [x + 0.5 for x in range(1, 14)],
}


def tnorm(t: str) -> str:
    t = (t or "").upper()
    return TEAM_NORM.get(t, t)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def vals10(sheet: dict, field: str) -> list[float]:
    out: list[float] = []
    for r in sheet.get("rows") or []:
        if len(out) >= 10:
            break
        v = r.get(field)
        if v is None:
            continue
        out.append(float(v))
    return out


def max_clear(vals: list[float], lines: list[float], miss_allow: int):
    best = None
    for line in lines:
        misses = [v for v in vals if v <= line]
        if len(misses) <= miss_allow:
            cush = min(v - line for v in vals)
            best = (line, 10 - len(misses), misses, cush)
        else:
            break
    return best


def call_of(r: dict) -> str:
    if r["status"] in ("OUT", "GTD"):
        return "BAN"
    if r["cush"] < 1:
        return "HOOK"
    return "KEEP"


def matchup_note(r: dict) -> str:
    notes = []
    if r["opp_out"]:
        notes.append("opp OUT: " + ", ".join(r["opp_out"][:4]))
    if r["team_out"]:
        notes.append("mate OUT: " + ", ".join(r["team_out"][:3]))
    if r["opp_gtd"]:
        notes.append("opp GTD: " + ", ".join(r["opp_gtd"][:3]))
    if r["team_gtd"]:
        notes.append("mate GTD: " + ", ".join(r["team_gtd"][:2]))
    return "; ".join(notes) if notes else "clean"


def main() -> None:
    sheets = json.loads((STORE / "GATE_SHEETS_20261129.json").read_text())
    mains = [
        r
        for r in json.loads((OUT / "posted-mains-20261129.json").read_text())["rows"]
        if r["sport"] == "nba"
    ]
    inj_list = json.loads((OUT / "injuries-20261129.json").read_text())

    slate: dict[str, dict] = {}
    for r in mains:
        slate[norm(r["player"])] = {
            "player": r["player"],
            "team": tnorm(r["team"]),
            "opp": tnorm(r["opponent"]),
            "home": r.get("is_home"),
        }
    slate_teams = {p["team"] for p in slate.values()} | {p["opp"] for p in slate.values()}
    nba_sheet_names = {
        norm(k) for k, v in sheets.items() if (v.get("sport") or "").lower() == "nba"
    }
    sheet_by = {norm(k): (k, v) for k, v in sheets.items()}

    real_out: dict[str, list] = defaultdict(list)
    real_gtd: dict[str, list] = defaultdict(list)
    for row in inj_list:
        team = tnorm(row.get("team"))
        if team not in slate_teams:
            continue
        if norm(row["name"]) not in nba_sheet_names:
            continue
        if row.get("out") or row.get("tag") == "OUT":
            if row["name"] not in real_out[team]:
                real_out[team].append(row["name"])
        elif row.get("gtd") or row.get("tag") == "GTD":
            if row["name"] not in real_gtd[team]:
                real_gtd[team].append(row["name"])
    for n, t in (("OG Anunoby", "NY"), ("Ja Morant", "NO")):
        if n not in real_out[t]:
            real_out[t].append(n)

    print("REAL NBA OUT:", dict(real_out))
    print("REAL NBA GTD:", dict(real_gtd))

    posted: dict[tuple, list] = defaultdict(list)
    for r in mains:
        if r["stat"] in FIELDS:
            posted[(norm(r["player"]), r["stat"])].append(float(r["line"]))

    rows = []
    for key, meta in slate.items():
        sp = sheet_by.get(key)
        if not sp:
            continue
        sname, sheet = sp
        status = "CLEAR"
        for names in real_out.values():
            if any(norm(n) == key for n in names):
                status = "OUT"
        for names in real_gtd.values():
            if any(norm(n) == key for n in names):
                status = "GTD"
        for stat, field in FIELDS.items():
            vals = vals10(sheet, field)
            if len(vals) < 10:
                continue
            for miss_allow, label in ((0, "10/10"), (1, "9/10")):
                best = max_clear(vals, LINES[stat], miss_allow)
                if not best:
                    continue
                line, hits, misses, cush = best
                if stat == "PTS" and line < 5.5:
                    continue
                if stat == "REB" and line < 3.5:
                    continue
                rows.append(
                    {
                        **meta,
                        "name": sname,
                        "stat": stat,
                        "label": label,
                        "line": line,
                        "hits": hits,
                        "misses": misses,
                        "cush": cush,
                        "vals": vals,
                        "status": status,
                        "posted": sorted(posted.get((key, stat), [])),
                        "opp_out": real_out.get(meta["opp"], []),
                        "team_out": real_out.get(meta["team"], []),
                        "opp_gtd": real_gtd.get(meta["opp"], []),
                        "team_gtd": real_gtd.get(meta["team"], []),
                    }
                )

    best_map = {}
    for r in rows:
        k = (r["name"], r["stat"], r["label"])
        if k not in best_map or r["line"] > best_map[k]["line"]:
            best_map[k] = r
    rows = list(best_map.values())

    board = []
    for r in rows:
        if call_of(r) == "BAN":
            continue
        if r["label"] == "9/10" and r["stat"] == "PTS" and r["line"] < 12.5:
            continue
        if r["label"] == "9/10" and r["stat"] == "REB" and r["line"] < 7.5:
            continue
        if r["label"] == "9/10" and r["stat"] == "AST" and r["line"] < 3.5:
            continue
        if r["stat"] == "PTS" and r["line"] < 8.5:
            continue
        if r["stat"] == "REB" and r["line"] < 5.5:
            continue
        if r["stat"] == "AST" and r["line"] < 2.5:
            continue
        board.append(r)

    board.sort(
        key=lambda r: (
            0 if r["label"] == "10/10" else 1,
            0 if call_of(r) == "KEEP" else 1,
            -r["line"],
            r["stat"],
            r["name"],
        )
    )

    def emit(title: str, pred):
        print("\n" + title)
        n = 0
        for r in board:
            if not pred(r):
                continue
            n += 1
            plus = int(r["line"] + 0.5)
            vs = "vs" if r["home"] else "@"
            miss = ""
            if r["misses"]:
                miss = " miss=[" + ",".join(str(int(x)) for x in r["misses"]) + "]"
            soft = ""
            if (r["stat"] == "PTS" and r["line"] <= 9.5) or (
                r["stat"] == "REB" and r["line"] <= 6.5
            ):
                soft = " [softish]"
            print(
                f"  {plus}+ {r['stat']:3} {r['name']:28} {r['team']:3} {vs} {r['opp']:4} "
                f"cush={r['cush']:+.1f}{soft}{miss} | {matchup_note(r)}"
            )
        print(f"  ({n} plays)")

    emit("=== TIER A · 10/10 · cush≥1 · PICK THESE ===", lambda r: r["label"] == "10/10" and call_of(r) == "KEEP")
    emit("=== TIER B · 10/10 · hook cush=0.5 ===", lambda r: r["label"] == "10/10" and call_of(r) == "HOOK")
    emit("=== TIER C · 9/10 miss-by-1 ===", lambda r: r["label"] == "9/10")

    # BAN that would have cleared
    print("\n=== BAN OUT/GTD (would-be clears — do not play) ===")
    bans = [r for r in rows if call_of(r) == "BAN" and r["label"] == "10/10"]
    bans.sort(key=lambda r: (-r["line"], r["name"]))
    for r in bans:
        if r["stat"] == "PTS" and r["line"] < 8.5:
            continue
        if r["stat"] == "REB" and r["line"] < 5.5:
            continue
        plus = int(r["line"] + 0.5)
        vs = "vs" if r["home"] else "@"
        print(f"  BAN_{r['status']} {plus}+ {r['stat']} {r['name']} — {r['team']} {vs} {r['opp']}")

    # Write artifact
    lines = [
        "NBA L10 CLEAN PICKLIST — 2026-11-29",
        "PTS/REB/AST only · max L10 clear floor · real NBA outs scrubbed",
        "Tier A = 10/10 cush>=1 · Tier B = 10/10 hook · Tier C = 9/10",
        "",
    ]
    for title, pred in (
        ("TIER A", lambda r: r["label"] == "10/10" and call_of(r) == "KEEP"),
        ("TIER B", lambda r: r["label"] == "10/10" and call_of(r) == "HOOK"),
        ("TIER C", lambda r: r["label"] == "9/10"),
    ):
        lines.append(f"=== {title} ===")
        for r in board:
            if not pred(r):
                continue
            plus = int(r["line"] + 0.5)
            vs = "vs" if r["home"] else "@"
            L = ",".join(str(int(x)) for x in r["vals"])
            miss = ""
            if r["misses"]:
                miss = " miss=" + str([int(x) for x in r["misses"]])
            lines.append(
                f"{plus}+ {r['stat']} {r['name']} — {r['team']} {vs} {r['opp']} — "
                f"cush={r['cush']:+.1f} — {matchup_note(r)} — L=[{L}]{miss}"
            )
        lines.append("")
    path = OUT / "NBA-L10-CLEAN-PICKLIST-20261129.txt"
    path.write_text("\n".join(lines) + "\n")
    print(f"\nWrote {path}")


if __name__ == "__main__":
    main()
