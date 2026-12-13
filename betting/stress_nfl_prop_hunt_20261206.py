#!/usr/bin/env python3
"""Sunday 2026-12-06 NFL prop hunt — soft floors, OUT cut, identity volume only."""
from __future__ import annotations

import json
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

STAMP = "20261206"
UA = {"User-Agent": "Mozilla/5.0"}
OUT_PATH = Path(__file__).resolve().parent / "SUNDAY-NFL-PROP-HUNT-20261206.txt"
BEARS_PATH = Path(__file__).resolve().parent / "SUNDAY-NFL-HUNT-BEARS-20261206.txt"

PASS_YDS = [199.5, 224.5, 249.5]
PASS_TD = [0.5, 1.5]
RUSH_YDS = [39.5, 49.5, 59.5, 69.5]
RUSH_CAR = [9.5, 11.5, 14.5, 17.5]
REC = [2.5, 3.5, 4.5, 5.5]
REC_YDS = [29.5, 39.5, 49.5, 59.5, 69.5]


def get(url: str):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.load(r)


def last7(arr):
    return arr[-7:]


def grade(arr, line):
    a = last7(arr)
    if len(a) < 6:
        return None
    hits = sum(1 for x in a if x > line)
    n = len(a)
    if hits == n:
        return "KEEP", hits, n, a
    if hits >= n - 1:
        return "RISK-KEEP", hits, n, a
    if hits >= 5 and n >= 7:
        return "LEAN", hits, n, a
    return None


def num(x):
    try:
        return float(x)
    except Exception:
        return None


def main():
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates={STAMP}")
    games = []
    team_ids = {}
    outs_by_team = defaultdict(set)
    for e in sb["events"]:
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odds = (c.get("odds") or [{}])[0]
        outs = []
        try:
            gp = get(f"https://cdn.espn.com/core/nfl/game?xhr=1&gameId={e['id']}")["gamepackageJSON"]
            for block in gp.get("injuries") or []:
                team = (block.get("team") or {}).get("abbreviation")
                for inj in block.get("injuries") or []:
                    st = (inj.get("status") or "").lower()
                    nm = inj["athlete"]["displayName"]
                    if "out" in st:
                        outs.append(f"{team}: {nm}")
                        outs_by_team[team].add(nm)
        except Exception:
            pass
        games.append(
            {
                "away": away["team"]["abbreviation"],
                "home": home["team"]["abbreviation"],
                "details": odds.get("details") or "",
                "ou": odds.get("overUnder"),
                "outs": outs,
            }
        )
        team_ids[away["team"]["abbreviation"]] = away["team"]["id"]
        team_ids[home["team"]["abbreviation"]] = home["team"]["id"]
        time.sleep(0.1)

    box_cache = {}

    def team_recent_event_ids(tid, n=8):
        sch = get(f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams/{tid}/schedule")
        done = []
        for e in sch.get("events") or []:
            c = e["competitions"][0]
            if c["status"]["type"].get("completed"):
                done.append(e["id"])
        return done[-n:]

    def parse_box(gid):
        if gid in box_cache:
            return box_cache[gid]
        try:
            box = get(f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={gid}")
        except Exception:
            box_cache[gid] = {}
            return {}
        out = defaultdict(lambda: defaultdict(dict))
        for t in (box.get("boxscore") or {}).get("players") or []:
            ab = t["team"]["abbreviation"]
            for s in t.get("statistics") or []:
                cat = s["name"]
                labels = s.get("labels") or []
                for ath in s.get("athletes") or []:
                    nm = ath["athlete"]["displayName"]
                    stats = ath.get("stats") or []
                    d = {labels[i]: stats[i] for i in range(min(len(labels), len(stats)))}
                    out[ab][nm][cat] = d
        box_cache[gid] = out
        time.sleep(0.08)
        return out

    player_series = defaultdict(
        lambda: {
            "pass_yds": [],
            "pass_td": [],
            "rush_yds": [],
            "rush_car": [],
            "rec": [],
            "rec_yds": [],
            "tgt": [],
            "team": None,
        }
    )
    for ab, tid in team_ids.items():
        for eid in team_recent_event_ids(tid, 8):
            box = parse_box(eid)
            if ab not in box:
                continue
            for nm, cats in box[ab].items():
                ps = player_series[nm]
                ps["team"] = ab
                if "passing" in cats:
                    y = num(cats["passing"].get("YDS"))
                    td = num(cats["passing"].get("TD"))
                    if y is not None:
                        ps["pass_yds"].append(y)
                    if td is not None:
                        ps["pass_td"].append(td)
                if "rushing" in cats:
                    y = num(cats["rushing"].get("YDS"))
                    car = num(cats["rushing"].get("CAR"))
                    if y is not None:
                        ps["rush_yds"].append(y)
                    if car is not None:
                        ps["rush_car"].append(car)
                if "receiving" in cats:
                    r = num(cats["receiving"].get("REC"))
                    y = num(cats["receiving"].get("YDS"))
                    tg = num(cats["receiving"].get("TGTS"))
                    if r is not None:
                        ps["rec"].append(r)
                    if y is not None:
                        ps["rec_yds"].append(y)
                    if tg is not None:
                        ps["tgt"].append(tg)

    cands = []
    for nm, ps in player_series.items():
        team = ps["team"]
        if nm in outs_by_team.get(team, set()):
            continue
        py, rc, tg = last7(ps["pass_yds"]), last7(ps["rush_car"]), last7(ps["tgt"])
        if len(py) >= 6 and sum(py) / len(py) >= 180:
            for line in PASS_YDS:
                g = grade(ps["pass_yds"], line)
                if g:
                    cands.append((g[0], team, nm, "PASS YDS", line, g[1], g[2], g[3]))
            for line in PASS_TD:
                g = grade(ps["pass_td"], line)
                if g:
                    cands.append((g[0], team, nm, "PASS TD", line, g[1], g[2], g[3]))
        if len(rc) >= 6 and sum(rc) / len(rc) >= 9:
            for line in RUSH_YDS:
                g = grade(ps["rush_yds"], line)
                if g:
                    cands.append((g[0], team, nm, "RUSH YDS", line, g[1], g[2], g[3]))
            for line in RUSH_CAR:
                g = grade(ps["rush_car"], line)
                if g:
                    cands.append((g[0], team, nm, "RUSH ATT", line, g[1], g[2], g[3]))
        if len(tg) >= 6 and sum(tg) / len(tg) >= 4.5:
            for line in REC:
                g = grade(ps["rec"], line)
                if g:
                    cands.append((g[0], team, nm, "REC", line, g[1], g[2], g[3]))
            for line in REC_YDS:
                g = grade(ps["rec_yds"], line)
                if g:
                    cands.append((g[0], team, nm, "REC YDS", line, g[1], g[2], g[3]))

    by_key = defaultdict(list)
    for row in cands:
        by_key[(row[1], row[2], row[3])].append(row)
    final = {}
    for key, items in by_key.items():
        keeps = [i for i in items if i[0] == "KEEP"]
        risks = [i for i in items if i[0] == "RISK-KEEP"]
        leans = [i for i in items if i[0] == "LEAN"]
        if keeps:
            # highest KEEP still clear
            final[key] = max(keeps, key=lambda x: x[4])
        elif risks:
            # safest RISK floor (lowest line)
            final[key] = min(risks, key=lambda x: x[4])
        elif leans:
            final[key] = min(leans, key=lambda x: x[4])

    order = {"KEEP": 0, "RISK-KEEP": 1, "LEAN": 2}
    rows = []
    for (team, nm, mkt), row in final.items():
        tag, _t, _n, _m, line, hits, n, arr = row
        rows.append((order[tag], team, nm, mkt, tag, line, hits, n, arr))
    rows.sort()

    lines = [
        "SUNDAY 2026-12-06 NFL PROP HUNT — soft floors · OUT players cut · identity volume only",
        "KEEP=clear all L6/L7 · RISK-KEEP=miss≤1 · LEAN=5/7 · confirm HR posted number",
        "User directive: hunt Bears props hard — not ML-only safety.",
        "",
        "========== JAX @ CHI 1:00 PM ET — BEARS PRIORITY ==========",
    ]
    for g in games:
        if g["away"] == "JAX" and g["home"] == "CHI":
            lines.append(f"LINE: {g['details']} O/U {g['ou']}")
            lines.append(f"OUTS: {', '.join(g['outs']) or 'none'}")
    lines += ["", "-- CHI KEEP / RISK-KEEP --"]
    for _, team, nm, mkt, tag, line, hits, n, arr in rows:
        if team == "CHI" and tag != "LEAN":
            extra = ""
            if nm == "Caleb Williams" and mkt == "PASS YDS" and line == 199.5:
                extra = " (climb O224.5 same 5/6)"
            lines.append(f"[{tag}] {nm} O{line} {mkt} — L{n} {hits}/{n} {arr}{extra}")
    lines += ["", "-- JAX KEEP / RISK-KEEP --"]
    for _, team, nm, mkt, tag, line, hits, n, arr in rows:
        if team == "JAX" and tag != "LEAN":
            lines.append(f"[{tag}] {nm} O{line} {mkt} — L{n} {hits}/{n} {arr}")
    lines += [
        "",
        "BEARS TICKETS:",
        "  CASH3: Rome Odunze O2.5 REC · Odunze O29.5+ YDS · Luther Burden III O2.5 REC",
        "  MIX: CHI ML · Odunze O2.5 REC · Caleb Williams O199.5 PASS YDS",
        "  HUNT/BANG: Burden O39.5 YDS · Caleb O0.5 PASS TD · Swift O39.5 RUSH · Tuten O9.5 ATT · Trev O199.5",
        "  CUT: Loveland (OUT) · Kmet/Raymond floors · BTJ spine · Hunter floors · Parker Washington boom/bust LEAN only",
        "",
        "========== REST OF SLATE (KEEP + RISK-KEEP only) ==========",
    ]
    for g in games:
        if g["away"] == "JAX" and g["home"] == "CHI":
            continue
        lines.append(f"\n--- {g['away']} @ {g['home']} · {g['details']} O/U {g['ou']} ---")
        if g["outs"]:
            lines.append("OUTS: " + ", ".join(g["outs"][:10]))
        anyp = False
        for _, team, nm, mkt, tag, line, hits, n, arr in rows:
            if team in (g["away"], g["home"]) and tag in ("KEEP", "RISK-KEEP"):
                lines.append(f"[{tag}] {team} · {nm} O{line} {mkt} — {hits}/{n} {arr}")
                anyp = True
        if not anyp:
            lines.append("(no clear identity hunt)")

    seen = set()
    picks = []
    for _, team, nm, mkt, tag, line, hits, n, arr in rows:
        if tag != "KEEP" or team in ("CHI", "JAX") or nm in seen:
            continue
        if mkt in ("REC", "REC YDS", "PASS YDS", "RUSH YDS", "PASS TD", "RUSH ATT"):
            seen.add(nm)
            picks.append(f"{nm} O{line} {mkt} ({team})")
    lines += [
        "",
        "========== SLATE HUNT TICKETS (non-Bears KEEP spines) ==========",
        "Top KEEP identities: " + " · ".join(picks[:18]),
        "BAN still: DEN -16.5 cover · Reed-class bench darts · soft floors without volume filter",
    ]
    OUT_PATH.write_text("\n".join(lines) + "\n")

    b = [
        "SUNDAY NFL HUNT — JAX @ CHI 1:00 PM ET",
        "User: if the Bears are playing you hunt props — not just safe MLs",
    ]
    for g in games:
        if g["away"] == "JAX":
            b.append(f"LINE: {g['details']} O/U {g['ou']}")
            b.append(f"OUTS: {', '.join(g['outs']) or 'none'}")
    b.append("")
    b.append("CHI KEEPS")
    for _, team, nm, mkt, tag, line, hits, n, arr in rows:
        if team == "CHI" and tag == "KEEP":
            b.append(f"[{tag}] {nm} O{line} {mkt} — {hits}/{n} {arr}")
    b.append("CHI RISK-KEEP (hunt)")
    for _, team, nm, mkt, tag, line, hits, n, arr in rows:
        if team == "CHI" and tag == "RISK-KEEP":
            b.append(f"[{tag}] {nm} O{line} {mkt} — {hits}/{n} {arr}")
    b.append("JAX KEEPS / RISK")
    for _, team, nm, mkt, tag, line, hits, n, arr in rows:
        if team == "JAX" and tag in ("KEEP", "RISK-KEEP"):
            b.append(f"[{tag}] {nm} O{line} {mkt} — {hits}/{n} {arr}")
    b += [
        "",
        "TICKETS",
        "CASH3: Odunze O2.5 REC · Odunze O29.5 YDS · Burden O2.5 REC",
        "MIX: CHI ML · Odunze O2.5 REC · Caleb O199.5 PASS YDS",
        "BANG: Burden O39.5 YDS · Caleb pass TD O0.5 · Swift O39.5 · Tuten O9.5 · Trev O199.5",
        "CUT: Loveland OUT · TE2/WR4 · BTJ",
    ]
    BEARS_PATH.write_text("\n".join(b) + "\n")
    print(f"wrote {OUT_PATH}")
    print(f"wrote {BEARS_PATH}")


if __name__ == "__main__":
    main()
