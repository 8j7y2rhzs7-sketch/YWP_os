#!/usr/bin/env python3
"""NBA L10 picklist: 10/10 and 9/10 clears for today's slate, matchup-weeded."""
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
FIELDS = {
    "PTS": "points",
    "REB": "totalRebounds",
    "AST": "assists",
    "STL": "steals",
    "BLK": "blocks",
}
COMBO = {
    "PR": ("points", "totalRebounds"),
    "PA": ("points", "assists"),
    "RA": ("totalRebounds", "assists"),
}
# Soft floors users actually bet (N+) → line N-0.5
FLOOR_LINES = {
    "PTS": [4.5, 5.5, 6.5, 7.5, 8.5, 9.5, 10.5, 11.5, 12.5, 13.5, 14.5, 15.5, 16.5, 17.5, 18.5, 19.5, 20.5, 21.5, 22.5, 24.5, 25.5, 26.5],
    "REB": [2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5, 10.5, 11.5, 12.5, 13.5, 14.5],
    "AST": [1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5],
    "STL": [0.5, 1.5],
    "BLK": [0.5, 1.5],
    "3PT": [0.5, 1.5, 2.5, 3.5],
    "PR": [10.5, 12.5, 14.5, 16.5, 18.5, 20.5, 22.5, 24.5, 26.5, 28.5, 30.5],
    "PA": [10.5, 12.5, 14.5, 16.5, 18.5, 20.5, 22.5, 24.5, 26.5, 28.5, 30.5],
    "RA": [3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5, 10.5, 11.5, 12.5, 14.5],
}


def tnorm(t: str) -> str:
    t = (t or "").upper()
    return TEAM_NORM.get(t, t)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def get_val(row: dict, field: str):
    if field == "threes":
        raw = row.get("threePointFieldGoalsMade-threePointFieldGoalsAttempted")
        if not raw:
            return None
        return float(str(raw).split("-")[0])
    v = row.get(field)
    return None if v is None else float(v)


def l10_vals(sheet: dict, stat: str, n: int = 10) -> list[float]:
    vals: list[float] = []
    if stat in COMBO:
        f1, f2 = COMBO[stat]
        for r in sheet.get("rows") or []:
            if len(vals) >= n:
                break
            a, b = get_val(r, f1), get_val(r, f2)
            if a is None or b is None:
                continue
            vals.append(a + b)
        return vals
    field = "threes" if stat == "3PT" else FIELDS.get(stat)
    if not field:
        return vals
    for r in sheet.get("rows") or []:
        if len(vals) >= n:
            break
        v = get_val(r, field)
        if v is None:
            continue
        vals.append(v)
    return vals


def clears_at(vals: list[float], line: float):
    hits = sum(1 for v in vals if v > line)
    misses = [v for v in vals if v <= line]
    cush = min(v - line for v in vals)
    return hits, misses, cush


def max_line_for(vals: list[float], lines: list[float], miss_allow: int):
    best = None
    for line in lines:
        hits, misses, cush = clears_at(vals, line)
        if len(misses) <= miss_allow and hits + len(misses) == len(vals):
            best = (line, hits, misses, cush)
        else:
            if len(misses) > miss_allow:
                break
    return best


def fmt_vals(vals):
    return ",".join(str(int(v)) if float(v) == int(v) else str(v) for v in vals)


def main() -> None:
    sheets = json.loads((STORE / "GATE_SHEETS_20261129.json").read_text())
    mains = json.loads((OUT / "posted-mains-20261129.json").read_text())["rows"]
    inj_list = json.loads((OUT / "injuries-20261129.json").read_text())

    nba_mains = [r for r in mains if r.get("sport") == "nba"]
    slate: dict[str, dict] = {}
    for r in nba_mains:
        key = norm(r["player"])
        slate[key] = {
            "player": r["player"],
            "team": tnorm(r["team"]),
            "opp": tnorm(r["opponent"]),
            "home": r.get("is_home"),
        }

    slate_teams = {p["team"] for p in slate.values()} | {p["opp"] for p in slate.values()}

    inj: dict[str, dict] = {}
    team_out: dict[str, list] = defaultdict(list)
    team_gtd: dict[str, list] = defaultdict(list)
    for row in inj_list:
        team = tnorm(row.get("team"))
        if team not in slate_teams:
            continue
        inj[norm(row["name"])] = row
        if row.get("out") or row.get("tag") == "OUT":
            if row["name"] not in team_out[team]:
                team_out[team].append(row["name"])
        elif row.get("gtd") or row.get("tag") == "GTD":
            if row["name"] not in team_gtd[team]:
                team_gtd[team].append(row["name"])

    # thorough-card notables if missing
    for t, names in {
        "NY": ["OG Anunoby"],
        "NO": ["Ja Morant"],
    }.items():
        for n in names:
            if n not in team_out[t]:
                team_out[t].append(n)
            inj.setdefault(norm(n), {"name": n, "tag": "OUT", "out": True, "team": t})

    sheet_by = {norm(k): (k, v) for k, v in sheets.items()}
    posted_by = defaultdict(list)
    for r in nba_mains:
        posted_by[(norm(r["player"]), r["stat"])].append(float(r["line"]))

    picks = []
    for key, meta in slate.items():
        sp = sheet_by.get(key)
        if not sp:
            continue
        sname, sheet = sp
        status = "CLEAR"
        if key in inj:
            row = inj[key]
            status = (
                "OUT"
                if row.get("out") or row.get("tag") == "OUT"
                else ("GTD" if row.get("gtd") or row.get("tag") == "GTD" else row.get("tag") or "TAGGED")
            )

        for stat, lines in FLOOR_LINES.items():
            vals = l10_vals(sheet, stat, 10)
            if len(vals) < 10:
                continue
            for miss_allow, label in ((0, "10/10"), (1, "9/10")):
                best = max_line_for(vals, lines, miss_allow)
                if not best:
                    continue
                line, hits, misses, cush = best
                # drop worthless micros
                if stat in ("PTS",) and line < 4.5:
                    continue
                if stat in ("REB",) and line < 2.5:
                    continue
                if stat in ("STL", "BLK") and line > 0.5 and miss_allow == 0 and cush < 0:
                    pass
                posted_lines = sorted(posted_by.get((key, stat), []))
                fit = [p for p in posted_lines if p <= line]
                picks.append(
                    {
                        "label": label,
                        "player": sname,
                        "team": meta["team"],
                        "opp": meta["opp"],
                        "home": meta["home"],
                        "stat": stat,
                        "line": line,
                        "hits": hits,
                        "n": 10,
                        "misses": misses,
                        "cush": cush,
                        "vals": vals,
                        "status": status,
                        "binary": stat in ("STL", "BLK"),
                        "posted_main_fit": max(fit) if fit else None,
                        "posted_mains": posted_lines,
                        "opp_outs": team_out.get(meta["opp"], [])[:5],
                        "team_outs": team_out.get(meta["team"], [])[:5],
                        "opp_gtd": team_gtd.get(meta["opp"], [])[:4],
                    }
                )

    def weed(p):
        reasons = []
        call = "KEEP"
        if p["status"] == "OUT":
            return "BAN", ["OUT"]
        if p["status"] == "GTD":
            return "BAN", ["GTD hold"]
        if p["binary"]:
            call = "ADD-ONLY"
            reasons.append("binary")
        if p["cush"] is not None and p["cush"] < 1 and not p["binary"]:
            if call == "KEEP":
                call = "HOOK"
            reasons.append(f"hook cush={p['cush']:+.1f}")
        # soft juice tags
        if p["stat"] == "PTS" and p["line"] <= 5.5 and (p["cush"] or 0) >= 3:
            reasons.append("SOFT")
        if p["stat"] == "REB" and p["line"] <= 3.5 and (p["cush"] or 0) >= 2:
            reasons.append("SOFT")
        if p["stat"] == "AST" and p["line"] <= 1.5 and (p["cush"] or 0) >= 1:
            reasons.append("SOFT")
        if p["opp_outs"]:
            reasons.append("opp OUT: " + ", ".join(p["opp_outs"][:3]))
        if p["team_outs"]:
            reasons.append("mate OUT: " + ", ".join(p["team_outs"][:3]))
        if p["opp_gtd"]:
            reasons.append("opp GTD: " + ", ".join(p["opp_gtd"][:2]))
        if p["posted_main_fit"] is not None and p["posted_main_fit"] == p["line"]:
            reasons.append("POSTED MAIN")
        elif p["posted_main_fit"] is not None:
            reasons.append(f"posted≤{p['posted_main_fit']}")
        elif p["posted_mains"]:
            reasons.append(f"posted mains {p['posted_mains']} (above floor)")
        return call, reasons

    # Deduplicate: keep only max line per player/stat/label
    best_map = {}
    for p in picks:
        k = (p["player"], p["stat"], p["label"])
        if k not in best_map or p["line"] > best_map[k]["line"]:
            best_map[k] = p
    picks = list(best_map.values())

    def sk(p):
        call, _ = weed(p)
        rank = {"KEEP": 0, "HOOK": 1, "ADD-ONLY": 2, "BAN": 3}.get(call, 9)
        return (p["label"], rank, -p["line"], -p["cush"], p["player"], p["stat"])

    picks.sort(key=sk)

    lines_out = []
    lines_out.append("NBA L10 PICKLIST — 2026-11-29")
    lines_out.append(
        "Every slate player · max clear floor on PTS/REB/AST/3PT/STL/BLK/PR/PA/RA · L10 sheets"
    )
    lines_out.append(
        "Weed: OUT/GTD BAN · binary ADD-ONLY · hook cush<1 · matchup outs noted · SOFT = low juice"
    )
    lines_out.append("")

    for label, title in (("10/10", "PERFECT 10/10 (100% L10)"), ("9/10", "MISS BY 1 (9/10)")):
        bucket = [p for p in picks if p["label"] == label]
        lines_out.append("=" * 78)
        lines_out.append(title)
        lines_out.append("=" * 78)
        for section in ("KEEP", "HOOK", "ADD-ONLY", "BAN"):
            rows = [p for p in bucket if weed(p)[0] == section]
            lines_out.append(f"\n--- {section} ({len(rows)}) ---")
            for p in rows:
                call, reasons = weed(p)
                vs = "vs" if p["home"] else "@"
                why = "; ".join(reasons) if reasons else "clean"
                plus = int(p["line"] + 0.5)  # 9.5 -> 10+
                lines_out.append(
                    f"{call:8} {p['hits']}/10 {p['player']} {plus}+ {p['stat']} (O{p['line']}) — "
                    f"{p['team']} {vs} {p['opp']} — cush={p['cush']:+.1f} — {why} — "
                    f"L=[{fmt_vals(p['vals'])}]"
                    + (f" miss=[{fmt_vals(p['misses'])}]" if p["misses"] else "")
                )
        lines_out.append("")

    # Curated shortlist: KEEP non-binary, meaningful line, cush>=0.5, not ultra-soft only
    lines_out.append("=" * 78)
    lines_out.append("CURATED PICK-FROM LIST (KEEP · non-binary · useful juice)")
    lines_out.append("=" * 78)
    curated = []
    for p in picks:
        call, reasons = weed(p)
        if call != "KEEP":
            continue
        if p["binary"]:
            continue
        # skip ultra soft only
        if "SOFT" in ";".join(reasons) and p["line"] <= 3.5 and p["stat"] != "AST":
            continue
        if p["stat"] in ("PTS",) and p["line"] < 8.5 and "SOFT" in ";".join(reasons):
            # still include mid floors
            pass
        curated.append(p)

    # Prefer higher lines / 10/10 first
    curated.sort(key=lambda p: (0 if p["label"] == "10/10" else 1, -p["line"], p["stat"], p["player"]))
    # Cap display: top meaningful per category
    shown = set()
    for p in curated:
        key = (p["player"], p["stat"], p["label"])
        if key in shown:
            continue
        shown.add(key)
        call, reasons = weed(p)
        vs = "vs" if p["home"] else "@"
        plus = int(p["line"] + 0.5)
        why = "; ".join([r for r in reasons if not r.startswith("posted")]) or "clean"
        lines_out.append(
            f"[{p['label']}] {plus}+ {p['stat']}  {p['player']}  {p['team']} {vs} {p['opp']}  "
            f"cush={p['cush']:+.1f}  {why}"
        )

    text = "\n".join(lines_out) + "\n"
    out_path = OUT / "NBA-L10-PICKLIST-20261129.txt"
    out_path.write_text(text)
    print(text)
    print(f"\nWrote {out_path} ({len(picks)} max-floor rows, {len(curated)} curated KEEP)")


if __name__ == "__main__":
    main()
