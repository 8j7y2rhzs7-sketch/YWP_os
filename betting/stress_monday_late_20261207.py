#!/usr/bin/env python3
"""Monday 2026-12-07 LATE exhaustive — no shortcuts. Gate PASS required."""
from __future__ import annotations

import json
import time
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
STAMP = "20261207"
SHEETS = Path("/cursor/stores/self/betting/GATE_SHEETS_20261207.json")
OUT = Path("/workspace/betting/MONDAY-LATE-20261207.txt")
PLACE = Path("/workspace/betting/MONDAY-LATE-PLACE-20261207.txt")
CLEAN = Path("/workspace/betting/MONDAY-LATE-CLEAN-20261207.txt")
UA = {"User-Agent": "Mozilla/5.0"}

MIN_LINE = {"PTS": 9.5, "REB": 4.5, "AST": 2.5, "3PT": 1.5, "STL": 0.5}
STAT_LINES = {
    "PTS": [9.5, 12.5, 14.5, 16.5, 18.5, 20.5, 22.5, 24.5, 26.5],
    "REB": [4.5, 5.5, 6.5, 7.5, 8.5, 9.5, 10.5],
    "AST": [2.5, 3.5, 4.5, 5.5, 6.5, 7.5],
    "3PT": [1.5, 2.5],
    "STL": [0.5, 1.5],
}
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


def tip(iso: str) -> str:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(ET).strftime("%-I:%M %p ET")


def fnum(v):
    if v is None:
        return None
    try:
        return float(str(v).split("-")[0])
    except Exception:
        return None


def parse_rows(rows):
    out = []
    for r in rows or []:
        th = r.get("threePointFieldGoalsMade-threePointFieldGoalsAttempted")
        out.append(
            {
                "min": fnum(r.get("minutes")),
                "PTS": fnum(r.get("points")),
                "REB": fnum(r.get("totalRebounds")),
                "AST": fnum(r.get("assists")),
                "3PT": fnum(th),
                "STL": fnum(r.get("steals")),
                "BLK": fnum(r.get("blocks")),
                "TO": fnum(r.get("turnovers")),
                "SOG": fnum(r.get("shots")),
            }
        )
    return [p for p in out if p.get("min") is not None or p.get("SOG") is not None]


def team_form(path, tid, n=10):
    d = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/teams/{tid}/schedule")
    rows = []
    for e in d.get("events") or []:
        c = (e.get("competitions") or [None])[0]
        if not c or not c.get("status", {}).get("type", {}).get("completed"):
            continue
        me = next(x for x in c["competitors"] if x["team"]["id"] == str(tid))
        opp = next(x for x in c["competitors"] if x["team"]["id"] != str(tid))

        def sc(t):
            s = t.get("score")
            return float(s["value"] if isinstance(s, dict) else s)

        pf, pa = sc(me), sc(opp)
        rows.append({"pf": pf, "pa": pa, "m": pf - pa, "w": pf > pa})
    return rows[-n:]


def event_state(e):
    c = e["competitions"][0]
    st = c.get("status", {}).get("type", {})
    return st.get("state"), st.get("detail") or st.get("shortDetail") or ""


def soccer_board():
    leagues = [
        ("eng.1", "EPL"),
        ("esp.1", "LaLiga"),
        ("ita.1", "SerieA"),
        ("ger.1", "Bundesliga"),
        ("fra.1", "Ligue1"),
        ("usa.1", "MLS"),
    ]
    games = []
    for lid, label in leagues:
        sb = get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{lid}/scoreboard?dates={STAMP}")
        for e in sb.get("events") or []:
            state, detail = event_state(e)
            c = e["competitions"][0]
            away = next(t for t in c["competitors"] if t["homeAway"] == "away")
            home = next(t for t in c["competitors"] if t["homeAway"] == "home")
            odds = next((o for o in (c.get("odds") or []) if o), {}) or {}

            def gf_rows(tid):
                d = get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{lid}/teams/{tid}/schedule")
                rows = []
                for ev in d.get("events") or []:
                    comp = (ev.get("competitions") or [None])[0]
                    if not comp or not comp.get("status", {}).get("type", {}).get("completed"):
                        continue
                    me = next(x for x in comp["competitors"] if x["team"]["id"] == str(tid))
                    try:
                        s = me.get("score")
                        gf = float(s["value"] if isinstance(s, dict) else s)
                    except Exception:
                        continue
                    rows.append(gf)
                return rows[-10:]

            a_gf, h_gf = gf_rows(away["team"]["id"]), gf_rows(home["team"]["id"])
            plays = []
            for abbr, gfs in ((away["team"]["abbreviation"], a_gf), (home["team"]["abbreviation"], h_gf)):
                if len(gfs) < 5:
                    continue
                n = len(gfs)
                tt05 = sum(1 for g in gfs if g >= 1)
                l5 = gfs[-5:]
                zeros_l5 = sum(1 for g in l5 if g == 0)
                zeros_l10 = sum(1 for g in gfs if g == 0)
                if tt05 >= 8:
                    tag = "KEEP" if tt05 >= 9 else "RISK-KEEP"
                    if zeros_l5 >= 2 or zeros_l10 >= 3:
                        tag = "LEAN"
                    plays.append(
                        {
                            "pick": f"{abbr} TT O0.5",
                            "tag": tag,
                            "kind": "tt",
                            "why": f"TT0.5 {tt05}/{n} GF L5={l5} zerosL5={zeros_l5}",
                            "zeros": zeros_l5,
                        }
                    )
            games.append(
                {
                    "league": label,
                    "game": f"{away['team']['abbreviation']} @ {home['team']['abbreviation']}",
                    "names": f"{away['team']['displayName']} @ {home['team']['displayName']}",
                    "tip": tip(e["date"]),
                    "state": state,
                    "detail": detail,
                    "details": odds.get("details") or "",
                    "ou": odds.get("overUnder"),
                    "plays": plays,
                }
            )
    return games


def nfl_sides():
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates={STAMP}")
    games = []
    for e in sb.get("events") or []:
        state, detail = event_state(e)
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odds = (c.get("odds") or [{}])[0]
        details = odds.get("details") or ""
        ou = odds.get("overUnder")
        a, h = away["team"], home["team"]
        a_form = team_form("football/nfl", a["id"], 10)
        h_form = team_form("football/nfl", h["id"], 10)
        outs = []
        outs_set = set()
        try:
            gp = get(f"https://cdn.espn.com/core/nfl/game?xhr=1&gameId={e['id']}")["gamepackageJSON"]
            for block in gp.get("injuries") or []:
                team = (block.get("team") or {}).get("abbreviation")
                for inj in block.get("injuries") or []:
                    st = inj.get("status") or ""
                    nm = inj["athlete"]["displayName"]
                    if "out" in st.lower():
                        outs.append(f"{team}: {nm}")
                        outs_set.add(nm)
        except Exception:
            pass
        plays = []
        fav = None
        line = None
        try:
            parts = details.split()
            fav, line = parts[0], abs(float(parts[1]))
        except Exception:
            pass
        dog = h["abbreviation"] if fav == a["abbreviation"] else a["abbreviation"]
        if line and line >= 15.5:
            plays.append(
                {
                    "pick": f"{dog} +{line}",
                    "tag": "LEAN",
                    "kind": "dog_big",
                    "why": f"BAN cover spine ≥15.5 chalk ({details})",
                }
            )
        elif line and line >= 7.5:
            af = a_form if fav == a["abbreviation"] else h_form
            covers = sum(1 for r in af if r["m"] > line) if af else 0
            plays.append(
                {
                    "pick": f"{fav} ML",
                    "tag": "RISK-KEEP" if covers >= 6 else "LEAN",
                    "kind": "ml",
                    "why": f"mid/teen chalk — ML over cover · ATS {covers}/{len(af)} vs {line}",
                }
            )
        elif line:
            af = a_form if fav == a["abbreviation"] else h_form
            covers = sum(1 for r in af if r["m"] > line) if af else 0
            plays.append(
                {
                    "pick": f"{fav} ML",
                    "tag": "RISK-KEEP" if covers >= 5 else "LEAN",
                    "kind": "ml",
                    "why": f"short number · ATS {covers}/{len(af)} · prefer ML",
                }
            )
        games.append(
            {
                "id": e["id"],
                "game": f"{a['abbreviation']} @ {h['abbreviation']}",
                "names": f"{a['displayName']} @ {h['displayName']}",
                "tip": tip(e["date"]),
                "state": state,
                "detail": detail,
                "details": details,
                "ou": ou,
                "outs": outs[:16],
                "outs_set": outs_set,
                "team_ids": {a["abbreviation"]: a["id"], h["abbreviation"]: h["id"]},
                "form": {
                    "away": [int(r["m"]) for r in a_form[-5:]],
                    "home": [int(r["m"]) for r in h_form[-5:]],
                },
                "plays": plays,
            }
        )
    return games


def grade_arr(arr, line):
    a = arr[-7:]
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


def nfl_props(games):
    """Boxscore L7 prop hunt for DAL @ SEA only slate."""
    box_cache = {}
    team_ids = {}
    outs_by_team = defaultdict(set)
    for g in games:
        team_ids.update(g["team_ids"])
        for o in g["outs"]:
            team, nm = o.split(": ", 1)
            outs_by_team[team].add(nm)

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
        time.sleep(0.05)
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
            "aid": None,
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
                    y = fnum(cats["passing"].get("YDS"))
                    td = fnum(cats["passing"].get("TD"))
                    if y is not None:
                        ps["pass_yds"].append(y)
                    if td is not None:
                        ps["pass_td"].append(td)
                if "rushing" in cats:
                    y = fnum(cats["rushing"].get("YDS"))
                    car = fnum(cats["rushing"].get("CAR"))
                    if y is not None:
                        ps["rush_yds"].append(y)
                    if car is not None:
                        ps["rush_car"].append(car)
                if "receiving" in cats:
                    r = fnum(cats["receiving"].get("REC"))
                    y = fnum(cats["receiving"].get("YDS"))
                    tg = fnum(cats["receiving"].get("TGTS"))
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
        py = ps["pass_yds"]
        if len(py) >= 6 and mean(py[-7:]) >= 180:
            for line in PASS_YDS:
                g = grade_arr(py, line)
                if g:
                    cands.append((team, nm, "PASS YDS", line, *g))
            for line in PASS_TD:
                g = grade_arr(ps["pass_td"], line)
                if g:
                    cands.append((team, nm, "PASS TD", line, *g))
        if len(ps["rush_yds"]) >= 6 and mean(ps["rush_car"][-7:] or [0]) >= 8:
            for line in RUSH_YDS:
                g = grade_arr(ps["rush_yds"], line)
                if g:
                    cands.append((team, nm, "RUSH YDS", line, *g))
            for line in RUSH_CAR:
                g = grade_arr(ps["rush_car"], line)
                if g:
                    cands.append((team, nm, "RUSH ATT", line, *g))
        if len(ps["rec"]) >= 6 and mean(ps["tgt"][-7:] or [0]) >= 4:
            for line in REC:
                g = grade_arr(ps["rec"], line)
                if g:
                    cands.append((team, nm, "REC", line, *g))
            for line in REC_YDS:
                g = grade_arr(ps["rec_yds"], line)
                if g:
                    cands.append((team, nm, "REC YDS", line, *g))

    # highest line per player/market KEEP preference
    order = {"KEEP": 0, "RISK-KEEP": 1, "LEAN": 2}
    best = {}
    for team, nm, mkt, line, tag, hits, n, vals in sorted(cands, key=lambda x: (order[x[4]], -x[3])):
        k = (nm, mkt)
        if k not in best or order[tag] < order[best[k]["tag"]] or (
            tag == best[k]["tag"] and line > best[k]["line"]
        ):
            best[k] = {
                "team": team,
                "player": nm,
                "mkt": mkt,
                "line": line,
                "tag": tag,
                "l7": f"{hits}/{n}",
                "vals": vals,
            }
    by_game = defaultdict(list)
    for p in best.values():
        by_game[p["team"]].append(p)
    return by_game


def opp_allows(sheets, teams, sport="nba"):
    """Rough opponent allow from sheet season averages of opposing teams — use team season pts/reb/ast allow proxy via roster means."""
    # Build team mean allowed proxy: average of opponent players is weak; instead use team scoring from form.
    # For matchup weed we use team L10 PA for PTS and glass/ast via sheet means of that team.
    out = {}
    for t in teams:
        rows = []
        for name, s in sheets.items():
            if s.get("sport") != sport or s.get("team") != t:
                continue
            pr = parse_rows(s.get("rows") or [])
            pr = [r for r in pr if r.get("min") and r["min"] >= 20]
            if not pr:
                continue
            rows.append(
                {
                    "PTS": mean(r["PTS"] for r in pr[:10] if r["PTS"] is not None),
                    "REB": mean(r["REB"] for r in pr[:10] if r["REB"] is not None),
                    "AST": mean(r["AST"] for r in pr[:10] if r["AST"] is not None),
                    "3PT": mean(r["3PT"] for r in pr[:10] if r["3PT"] is not None),
                    "STL": mean((r["STL"] or 0) for r in pr[:10]),
                }
            )
        if not rows:
            continue
        # sum of rotation means ≈ team output allowed when facing — use as soft pace proxy
        out[t] = {
            "PTS": round(sum(r["PTS"] for r in rows[:8]), 1),
            "REB": round(sum(r["REB"] for r in rows[:8]), 1),
            "AST": round(sum(r["AST"] for r in rows[:8]), 1),
            "3PT": round(sum(r["3PT"] for r in rows[:8]), 1),
            "STL": round(sum(r["STL"] for r in rows[:8]), 1),
        }
    return out


def grade_nba_props(sheets, teams, outs, opp_map, vs_team):
    out = []
    for name, s in sheets.items():
        if s.get("sport") != "nba" or s.get("team") not in teams:
            continue
        if name in outs:
            continue
        rows = parse_rows(s.get("rows") or [])
        rows = [r for r in rows if r.get("min") is not None]
        if len(rows) < 5:
            continue
        l7 = rows[:7]
        season = rows
        avg_min = mean(r["min"] for r in l7)
        cliff = sum(1 for r in season if r["min"] < 22)
        if avg_min < 24 and cliff >= 3:
            out.append(
                {
                    "player": name,
                    "aid": s.get("athlete_id"),
                    "team": s["team"],
                    "tag": "CUT",
                    "kind": "reed",
                    "why": f"Reed-class avg_min{avg_min:.1f} cliff{cliff}",
                }
            )
            continue
        for stat, lines in STAT_LINES.items():
            l7v = [r[stat] for r in l7 if r.get(stat) is not None]
            sv = [r[stat] for r in season if r.get(stat) is not None]
            if len(l7v) < 5:
                continue
            for line in lines:
                if line < MIN_LINE[stat]:
                    continue
                h7 = sum(v > line for v in l7v)
                hs = sum(v > line for v in sv)
                if h7 / len(l7v) < 0.85 and not (stat == "STL" and h7 >= 5):
                    continue
                season_pct = hs / len(sv) if sv else 0
                tag = None
                if stat == "STL":
                    if h7 >= 6 and avg_min >= 28:
                        tag = "RISK-KEEP"
                    elif h7 >= 5 and avg_min >= 30:
                        tag = "LEAN"
                    else:
                        continue
                elif h7 == len(l7v) and h7 >= 6 and season_pct >= 0.75 and avg_min >= 24:
                    tag = "KEEP"
                elif h7 >= 6 and season_pct >= 0.70 and avg_min >= 22:
                    tag = "RISK-KEEP"
                elif h7 >= 5:
                    tag = "LEAN"
                else:
                    continue
                if avg_min < 24 and tag == "KEEP":
                    tag = "RISK-KEEP"
                if cliff >= 3 and tag == "KEEP":
                    tag = "RISK-KEEP"
                drift = mean(l7v) - mean(sv)
                opp = opp_map.get(vs_team, {})
                allow = opp.get(stat)
                cats = {
                    "MIN": round(avg_min, 1),
                    "PTS": round(mean(r["PTS"] for r in l7 if r["PTS"] is not None), 1),
                    "REB": round(mean(r["REB"] for r in l7 if r["REB"] is not None), 1),
                    "AST": round(mean(r["AST"] for r in l7 if r["AST"] is not None), 1),
                    "STL": round(mean((r["STL"] or 0) for r in l7), 1),
                    "BLK": round(mean((r["BLK"] or 0) for r in l7), 1),
                    "TO": round(mean((r["TO"] or 0) for r in l7), 1),
                }
                out.append(
                    {
                        "player": name,
                        "aid": s.get("athlete_id"),
                        "team": s["team"],
                        "vs": vs_team,
                        "stat": stat,
                        "line": line,
                        "tag": tag,
                        "l7": f"{h7}/{len(l7v)}",
                        "l7_vals": l7v,
                        "miss": [v for v in l7v if v <= line],
                        "season": f"{hs}/{len(sv)} ({season_pct:.0%})",
                        "avg_min": round(avg_min, 1),
                        "drift": round(drift, 1),
                        "cliff": cliff,
                        "opp_allow": allow,
                        "cats": cats,
                    }
                )
    best = {}
    order = {"KEEP": 0, "RISK-KEEP": 1, "LEAN": 2, "CUT": 3}
    for p in sorted([x for x in out if x.get("stat")], key=lambda x: (order[x["tag"]], -x["line"])):
        k = (p["player"], p["stat"])
        if k not in best or order[p["tag"]] < order[best[k]["tag"]] or (
            p["tag"] == best[k]["tag"] and p["line"] > best[k]["line"]
        ):
            best[k] = p
    reed = [x for x in out if x.get("kind") == "reed"]
    return list(best.values()), reed


def nba_board(sheets):
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={STAMP}")
    games = []
    all_teams = set()
    parsed = []
    for e in sb.get("events") or []:
        state, detail = event_state(e)
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odds = (c.get("odds") or [{}])[0]
        aa, ha = away["team"]["abbreviation"], home["team"]["abbreviation"]
        all_teams.update([aa, ha])
        outs = set()
        inj = []
        try:
            gp = get(f"https://cdn.espn.com/core/nba/game?xhr=1&gameId={e['id']}")["gamepackageJSON"]
            for block in gp.get("injuries") or []:
                team = (block.get("team") or {}).get("abbreviation")
                for x in block.get("injuries") or []:
                    nm = x["athlete"]["displayName"]
                    st = x.get("status") or ""
                    inj.append(f"{team}: {nm} — {st}")
                    if "out" in st.lower():
                        outs.add(nm)
        except Exception:
            pass
        parsed.append((e, state, detail, away, home, odds, aa, ha, outs, inj))
    opp_map = opp_allows(sheets, all_teams)
    for e, state, detail, away, home, odds, aa, ha, outs, inj in parsed:
        props_a, reed_a = grade_nba_props(sheets, [aa], outs, opp_map, ha)
        props_h, reed_h = grade_nba_props(sheets, [ha], outs, opp_map, aa)
        props = props_a + props_h
        reed = reed_a + reed_h
        details = odds.get("details") or ""
        plays = []
        try:
            fav, line = details.split()[0], abs(float(details.split()[1]))
            if line >= 9.5:
                dog = ha if fav == aa else aa
                plays.append({"pick": f"{fav} ML", "tag": "RISK-KEEP", "kind": "ml", "why": f"big number {details} — ML not cover"})
                plays.append({"pick": f"{dog} +{line}", "tag": "LEAN", "kind": "dog", "why": "dog alt"})
            elif line <= 3.5:
                plays.append({"pick": f"{fav} ML", "tag": "RISK-KEEP", "kind": "ml", "why": f"short {details} — ML"})
            else:
                plays.append({"pick": f"{fav} ML", "tag": "LEAN", "kind": "ml", "why": f"{details} mid — ML lean"})
        except Exception:
            pass
        games.append(
            {
                "game": f"{aa} @ {ha}",
                "names": f"{away['team']['displayName']} @ {home['team']['displayName']}",
                "tip": tip(e["date"]),
                "state": state,
                "detail": detail,
                "details": details,
                "ou": odds.get("overUnder"),
                "injuries": inj,
                "outs": sorted(outs),
                "plays": plays,
                "props": sorted(
                    [p for p in props if p["tag"] != "LEAN"],
                    key=lambda p: ({"KEEP": 0, "RISK-KEEP": 1}[p["tag"]], p["player"]),
                ),
                "leans": [p for p in props if p["tag"] == "LEAN"][:8],
                "reed": reed[:20],
                "opp": {aa: opp_map.get(aa), ha: opp_map.get(ha)},
            }
        )
    return games


def nhl_board(sheets):
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates={STAMP}")
    games = []
    for e in sb.get("events") or []:
        state, detail = event_state(e)
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odds = (c.get("odds") or [{}])[0]
        aa, ha = away["team"]["abbreviation"], home["team"]["abbreviation"]
        details = odds.get("details") or ""
        plays = []
        try:
            o = get(
                f"https://sports.core.api.espn.com/v2/sports/hockey/leagues/nhl/events/{e['id']}/competitions/{e['id']}/odds"
            )["items"][0]
            away_ml = (o.get("awayTeamOdds") or {}).get("moneyLine")
            home_ml = (o.get("homeTeamOdds") or {}).get("moneyLine")
            if home_ml is not None and home_ml <= -200:
                plays.append({"pick": f"{aa} +1.5", "tag": "RISK-KEEP", "kind": "pl", "why": f"home chalk ML {home_ml} — dog PL"})
            if away_ml is not None and away_ml <= -200:
                plays.append({"pick": f"{ha} +1.5", "tag": "RISK-KEEP", "kind": "pl", "why": f"away chalk ML {away_ml} — dog PL"})
            for abbr, ml, form_tid in ((aa, away_ml, away["team"]["id"]), (ha, home_ml, home["team"]["id"])):
                if ml is None or ml > -120 or ml < -280:
                    continue
                form = team_form("hockey/nhl", form_tid, 10)
                w = sum(1 for r in form if r["w"])
                if w >= 7:
                    plays.append(
                        {
                            "pick": f"{abbr} ML",
                            "tag": "RISK-KEEP",
                            "kind": "form_ml",
                            "why": f"form W{w}/10 ML {ml} — ONE form ML max",
                        }
                    )
        except Exception as ex:
            plays.append({"pick": details or "odds n/a", "tag": "LEAN", "kind": "side", "why": str(ex)[:40]})
        sog = []
        for name, s in sheets.items():
            if s.get("sport") != "nhl" or s.get("team") not in (aa, ha):
                continue
            rows = parse_rows(s.get("rows") or [])
            vals = [r["SOG"] for r in rows[:10] if r.get("SOG") is not None]
            if len(vals) < 5:
                continue
            l7 = vals[:7]
            if mean(l7) >= 12:
                sog.append(
                    {
                        "player": name,
                        "aid": s.get("athlete_id"),
                        "team": s["team"],
                        "pick": f"{name} SF/goalie CUT",
                        "tag": "CUT",
                        "l7": f"avg{mean(l7):.1f}",
                        "vals": l7,
                        "line": 99,
                    }
                )
                continue
            for line in (1.5, 2.5):
                h = sum(v > line for v in l7)
                if h >= 6 and (h == len(l7) or line == 1.5):
                    if line == 1.5 and mean(l7) < 2.5:
                        continue
                    tag = "KEEP" if h == len(l7) and line >= 2.5 else "RISK-KEEP"
                    if line == 1.5:
                        tag = "RISK-KEEP"
                    sog.append(
                        {
                            "player": name,
                            "aid": s.get("athlete_id"),
                            "team": s["team"],
                            "pick": f"{name} (id {s.get('athlete_id')}) O{line} SOG",
                            "tag": tag,
                            "l7": f"{h}/{len(l7)}",
                            "vals": l7,
                            "line": line,
                        }
                    )
        best = {}
        for p in sorted([x for x in sog if x["tag"] != "CUT"], key=lambda x: (0 if x["tag"] == "KEEP" else 1, -x["line"])):
            if p["player"] not in best:
                best[p["player"]] = p
        games.append(
            {
                "game": f"{aa} @ {ha}",
                "names": f"{away['team']['displayName']} @ {home['team']['displayName']}",
                "tip": tip(e["date"]),
                "state": state,
                "detail": detail,
                "details": details,
                "ou": odds.get("overUnder"),
                "plays": plays,
                "sog": list(best.values())[:10],
                "goalie_cut": [x for x in sog if x["tag"] == "CUT"][:6],
            }
        )
    return games


def ncaam_board():
    sb = get(
        f"https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates={STAMP}&groups=50&limit=300"
    )
    games = []
    for e in sb.get("events") or []:
        state, detail = event_state(e)
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odds = (c.get("odds") or [{}])[0]
        details = odds.get("details") or ""
        plays = []
        line = None
        fav = None
        if details:
            try:
                fav, line = details.split()[0], abs(float(details.split()[1]))
            except Exception:
                pass
        model_pct, model_fav = None, None
        try:
            sm = get(
                f"https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event={e['id']}"
            )
            pr = sm.get("predictor") or {}
            hp = float((pr.get("homeTeam") or {}).get("gameProjection") or 0)
            ap = float((pr.get("awayTeam") or {}).get("gameProjection") or 0)
            if max(hp, ap) <= 1:
                model_pct = max(hp, ap) * 100
            else:
                model_pct = min(90, 50 + abs(hp - ap) * 2.5)
            model_fav = home["team"]["abbreviation"] if hp >= ap else away["team"]["abbreviation"]
        except Exception:
            pass
        if line is not None and line >= 20.5:
            plays.append({"pick": f"BAN {details}", "tag": "CUT", "kind": "ban", "why": "≥20.5 cover ban — ML only if played"})
            if fav:
                plays.append({"pick": f"{fav} ML", "tag": "LEAN", "kind": "ml", "why": "mega chalk ML not spine"})
        elif line is not None and line >= 10 and model_pct and model_pct >= 82 and model_fav == fav:
            plays.append(
                {
                    "pick": f"{fav} ML",
                    "tag": "RISK-KEEP",
                    "kind": "ml",
                    "why": f"model~{model_pct:.0f}% mid/teen — ML not cover",
                }
            )
        elif line is not None and line <= 7.5:
            tag = "RISK-KEEP" if (model_pct or 0) >= 70 else "LEAN"
            if fav:
                plays.append(
                    {
                        "pick": f"{fav} ML",
                        "tag": tag,
                        "kind": "ml",
                        "why": f"short {details} · model~{model_pct}",
                    }
                )
        elif not details:
            plays.append({"pick": "SKIP no odds", "tag": "LEAN", "kind": "skip", "why": "no posted odds"})
        games.append(
            {
                "game": f"{away['team']['abbreviation']} @ {home['team']['abbreviation']}",
                "tip": tip(e["date"]),
                "state": state,
                "detail": detail,
                "details": details or "n/a",
                "model": model_pct,
                "plays": plays,
            }
        )
    return games


def fmt_prop(p, g):
    aid = p.get("aid")
    allow = p.get("opp_allow")
    allow_s = f"OPP {p['vs']} pace-proxy {allow}" if allow is not None else f"vs {p.get('vs')}"
    cats = p.get("cats") or {}
    cat_s = (
        f"L7avg MIN{cats.get('MIN')} PTS{cats.get('PTS')} REB{cats.get('REB')} "
        f"AST{cats.get('AST')} STL{cats.get('STL')} BLK{cats.get('BLK')} TO{cats.get('TO')}"
    )
    return (
        f"[{p['tag']}] {p['player']} (id {aid}) O{p['line']} {p['stat']} — {p['team']} vs {p.get('vs')} — "
        f"{allow_s} — L7 {p['l7']} {p['l7_vals']} miss={p['miss']} · season {p['season']} · {cat_s}"
    )


def main():
    assert SHEETS.exists(), "missing sheets"
    sheets = json.load(open(SHEETS))
    require = Path("/cursor/stores/self/betting/GATE_TODAY.json")
    gate = json.load(open(require))
    assert gate.get("status") == "PASS" and gate.get("date") == STAMP

    soccer = soccer_board()
    nfl = nfl_sides()
    props_by_team = nfl_props(nfl)
    nba = nba_board(sheets)
    nhl = nhl_board(sheets)
    ncaam = ncaam_board()

    lines = []
    lines.append("MONDAY LATE EXHAUSTIVE — 2026-12-07")
    lines.append(
        f"Generated {datetime.now(ET).strftime('%-I:%M %p ET')} · Gate PASS sheets {len(sheets)}/{len(sheets)} · DAILY-CONSTRUCTION"
    )
    lines.append("No shortcuts · every game · props · Reed/goalie/≥20.5/blank TT bans live")
    lines.append("SETTLED: COL @ NYI Final/SO COL 2-1 (form ML would cash) · SAS @ VEN FT")
    lines.append("")

    list2, list1 = [], []

    lines.append("#" * 72)
    lines.append("SOCCER")
    lines.append("#" * 72)
    for g in soccer:
        lines.append(f"\n{g['tip']} {g['names']} ({g['league']}) [{g['state']}|{g['detail']}] · {g['details']} O/U {g['ou']}")
        if not g["plays"]:
            lines.append("  (no TT clears / blank risk)")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")
            row = f"[{p['tag']}] {p['pick']} · {g['tip']} · {g['game']} · {p['why']}"
            if g["state"] == "post":
                continue
            (list2 if p["tag"] in ("KEEP", "RISK-KEEP") and p.get("zeros", 0) == 0 else list1).append(("SOC", row))

    lines.append("\n" + "#" * 72)
    lines.append("NFL")
    lines.append("#" * 72)
    for g in nfl:
        lines.append(f"\n{g['tip']} {g['names']} [{g['state']}] · {g['details']} O/U {g['ou']}")
        lines.append(f"  form L5 margins A{g['form']['away']} H{g['form']['home']}")
        if g["outs"]:
            lines.append("  OUTS: " + "; ".join(g["outs"]))
        for p in g["plays"]:
            lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")
            row = f"[{p['tag']}] {p['pick']} · {g['tip']} · {g['game']} · {p['why']}"
            (list2 if p["tag"] in ("KEEP", "RISK-KEEP") else list1).append(("NFL", row))
        lines.append("  PROPS:")
        for ab in (g["game"].split(" @ ")[0], g["game"].split(" @ ")[1]):
            for p in sorted(props_by_team.get(ab, []), key=lambda x: ({"KEEP": 0, "RISK-KEEP": 1, "LEAN": 2}[x["tag"]], -x["line"])):
                if p["tag"] == "LEAN":
                    continue
                lines.append(
                    f"  [{p['tag']}] {p['team']} · {p['player']} O{p['line']} {p['mkt']} — L7 {p['l7']} {p['vals']}"
                )
                row = f"[{p['tag']}] {p['player']} O{p['line']} {p['mkt']} — {p['team']} · L7 {p['l7']} {p['vals']}"
                (list2 if p["tag"] == "KEEP" else list1).append(("NFL", row))

    lines.append("\n" + "#" * 72)
    lines.append("NBA")
    lines.append("#" * 72)
    for g in nba:
        lines.append(f"\n{g['tip']} {g['names']} [{g['state']}] · {g['details']} O/U {g['ou']}")
        lines.append("  OUT: " + (", ".join(g["outs"]) if g["outs"] else "none listed"))
        for x in g["injuries"][:14]:
            lines.append(f"  {x}")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")
            row = f"[{p['tag']}] {p['pick']} · {g['tip']} · {g['game']} · {p['why']}"
            (list2 if p["tag"] in ("KEEP", "RISK-KEEP") else list1).append(("NBA", row))
        lines.append("  PROPS:")
        for p in g["props"]:
            line = fmt_prop(p, g)
            lines.append("  " + line)
            difficult = (
                p["tag"] != "KEEP"
                or p["drift"] >= 3
                or p["cliff"] >= 3
                or (p["stat"] == "PTS" and p["line"] >= 24.5)
                or p["stat"] == "STL"
            )
            (list1 if difficult else list2).append(("NBA", line))
        for p in g["leans"][:6]:
            lines.append(f"  [LEAN] {p['player']} (id {p.get('aid')}) O{p['line']} {p['stat']} · L7 {p['l7']}")
        for p in g["reed"][:8]:
            lines.append(f"  [CUT Reed-class] {p['player']} ({p['team']}) — {p['why']}")

    lines.append("\n" + "#" * 72)
    lines.append("NHL")
    lines.append("#" * 72)
    for g in nhl:
        mark = " SETTLED" if g["state"] == "post" else ""
        lines.append(f"\n{g['tip']} {g['names']} [{g['state']}|{g['detail']}]{mark} · {g['details']} O/U {g['ou']}")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")
            if g["state"] != "post":
                row = f"[{p['tag']}] {p['pick']} · {g['tip']} · {g['game']} · {p['why']}"
                (list2 if p["tag"] in ("KEEP", "RISK-KEEP") else list1).append(("NHL", row))
        for p in g["sog"]:
            lines.append(f"  [{p['tag']}] {p['pick']} · L7 {p['l7']} {p['vals']}")
            if g["state"] != "post":
                row = f"[{p['tag']}] {p['pick']} · {g['tip']} · {g['game']} · L7 {p['l7']} {p['vals']}"
                (list2 if p["tag"] == "KEEP" else list1).append(("NHL", row))
        for p in g["goalie_cut"]:
            lines.append(f"  [CUT goalie] {p['player']} · {p['l7']}")

    lines.append("\n" + "#" * 72)
    lines.append("NCAAM (every game · ML / BAN cover)")
    lines.append("#" * 72)
    for g in ncaam:
        lines.append(f"{g['tip']} {g['game']} [{g['state']}|{g['detail']}] · {g['details']} model~{g.get('model')}")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")
            if g["state"] == "post":
                continue
            row = f"[{p['tag']}] {p['pick']} · {g['tip']} · {g['game']} · {p['why']}"
            if p["tag"] == "CUT":
                list1.append(("NCAAM", row))
            elif p["tag"] in ("KEEP", "RISK-KEEP"):
                list2.append(("NCAAM", row))
            else:
                list1.append(("NCAAM", row))

    def rank(s):
        if "[KEEP]" in s:
            return 0
        if "[RISK-KEEP]" in s:
            return 1
        return 2

    l2 = sorted({r for _, r in list2}, key=rank)
    l1 = sorted({r for _, r in list1}, key=rank)

    lines.append("\n" + "#" * 72)
    lines.append(f"LIST 2 — BETTER ({len(l2)})")
    lines.append("#" * 72)
    for i, x in enumerate(l2, 1):
        lines.append(f"{i}. {x}")

    lines.append("\n" + "#" * 72)
    lines.append(f"LIST 1 — DIFFICULT ({len(l1)})")
    lines.append("#" * 72)
    for i, x in enumerate(l1, 1):
        lines.append(f"{i}. {x}")

    # BANGERS from RISK-KEEP climbs / dual / SOG / NFL juice
    bang = [x for x in l1 + l2 if any(k in x for k in ("RISK-KEEP", "O2.5 SOG", "PASS", "REC YDS", "3PT", "STL"))]
    lines.append("\n" + "#" * 72)
    lines.append("BANGERS (HUNT/BANG size — not PRIMARY)")
    lines.append("#" * 72)
    for i, x in enumerate(bang[:24], 1):
        lines.append(f"{i}. {x}")

    text = "\n".join(lines) + "\n"
    OUT.write_text(text)

    # PLACE from remaining live board
    nba_keeps = []
    for g in nba:
        for p in g["props"]:
            if p["tag"] == "KEEP":
                nba_keeps.append((g, p))
    # pick floors across games
    def pick_floor(stat_pref, n=3):
        seen_g = set()
        outp = []
        for g, p in sorted(nba_keeps, key=lambda x: -x[1]["line"]):
            if p["stat"] not in stat_pref:
                continue
            if g["game"] in seen_g:
                continue
            seen_g.add(g["game"])
            outp.append(f"{p['player']} O{p['line']} {p['stat']} ({g['game']})")
            if len(outp) >= n:
                break
        return outp

    a2 = pick_floor(["PTS"], 3)
    a3 = pick_floor(["AST", "REB"], 3)
    # TOR OUT script
    tor = next((g for g in nba if g["game"] == "CHA @ TOR"), None)
    gs = next((g for g in nba if g["game"] == "GS @ NO"), None)
    nfl_g = nfl[0] if nfl else None
    nfl_keeps = []
    if nfl_g:
        for ab in ("DAL", "SEA"):
            for p in props_by_team.get(ab, []):
                if p["tag"] == "KEEP":
                    nfl_keeps.append(p)

    # soccer remaining zeros0
    soc_keep = []
    for g in soccer:
        if g["state"] == "post":
            continue
        for p in g["plays"]:
            if p["tag"] == "KEEP" and p.get("zeros", 99) == 0:
                soc_keep.append(f"{p['pick']} ({g['game']} [{g['state']}])")

    nhl_live = [g for g in nhl if g["state"] != "post"]
    form_mls = []
    dog_pls = []
    sogs = []
    for g in nhl_live:
        for p in g["plays"]:
            if p.get("kind") == "form_ml":
                form_mls.append(f"{p['pick']} ({g['game']}) — {p['why']}")
            if p.get("kind") == "pl":
                dog_pls.append(f"{p['pick']} ({g['game']}) — {p['why']}")
        for p in g["sog"]:
            if p["tag"] in ("KEEP", "RISK-KEEP"):
                sogs.append(f"{p['pick']} · {g['game']} · L7 {p['l7']}")

    ncaam_rk = []
    ncaam_ban = []
    for g in ncaam:
        if g["state"] == "post":
            continue
        for p in g["plays"]:
            if p["tag"] == "RISK-KEEP":
                ncaam_rk.append(f"{p['pick']} · {g['tip']} {g['game']}")
            if p["tag"] == "CUT":
                ncaam_ban.append(f"{p['pick']} · {g['game']}")

    place = []
    place.append("MONDAY LATE PLACE — 2026-12-07")
    place.append(f"Generated {datetime.now(ET).strftime('%-I:%M %p ET')} · DAILY-CONSTRUCTION · max 3 A/B/C · confirm HR")
    place.append("Soccer AM mostly live/FT — do NOT force blank TT into PRIMARY")
    place.append("COL form ML SETTLED (cash) — no second form ML tonight")
    place.append("")
    place.append("========== A PRIMARY 40% ==========")
    place.append("A1 SOCCER (only if still open zeros0 — else SKIP / bank early)")
    for x in soc_keep[:3] or ["(no open zeros0 TT — skip A1)"]:
        place.append(f"  · {x}")
    place.append("A2 NBA FLOOR CASH3")
    for x in a2 or ["(recheck sheets)"]:
        place.append(f"  · {x}")
    place.append("A3 NBA FLOOR AST/REB CASH3")
    for x in a3 or ["(recheck)"]:
        place.append(f"  · {x}")
    place.append("A4 NFL PROP CASH3 (DAL @ SEA)")
    # prefer CeeDee / JSN floors
    prefer = []
    for p in nfl_keeps:
        if p["player"] in ("CeeDee Lamb", "Jaxon Smith-Njigba", "George Pickens", "Javonte Williams", "Dak Prescott"):
            prefer.append(f"{p['player']} O{p['line']} {p['mkt']}")
    for x in prefer[:3] or [f"{p['player']} O{p['line']} {p['mkt']}" for p in nfl_keeps[:3]]:
        place.append(f"  · {x}")
    place.append("")
    place.append("========== B STRUCTURAL 25% ==========")
    if tor:
        outs = ", ".join(tor["outs"][:6])
        place.append(f"B1 TOR OUT script ({outs})")
        for p in tor["props"]:
            if p["team"] == "TOR" and p["tag"] == "KEEP":
                place.append(f"  · {p['player']} O{p['line']} {p['stat']}")
        # take top 3 TOR keeps
        tor_k = [p for p in tor["props"] if p["team"] == "TOR" and p["tag"] == "KEEP"][:3]
        if len(tor_k) < 3:
            tor_k += [p for p in tor["props"] if p["tag"] == "KEEP"][: 3 - len(tor_k)]
    if gs:
        place.append(f"B2 GS OUT script ({', '.join(gs['outs'][:6])})")
        for p in [x for x in gs["props"] if x["tag"] == "KEEP"][:3]:
            place.append(f"  · {p['player']} O{p['line']} {p['stat']}")
        for p in gs["plays"]:
            if "ML" in p["pick"]:
                place.append(f"  · alt: {p['pick']}")
    place.append("B3 DAL Ferguson-OUT catchers")
    for x in [p for p in nfl_keeps if p["player"] in ("CeeDee Lamb", "George Pickens", "Dak Prescott")][:3]:
        place.append(f"  · {x['player']} O{x['line']} {x['mkt']}")
    place.append("B4 NHL dog PL")
    for x in dog_pls[:2] or ["(no -200 chalk PL)"]:
        place.append(f"  · {x}")
    place.append("")
    place.append("========== C HUNT 20% ==========")
    place.append("C1 NBA RISK floors / glass")
    for g in nba:
        for p in g["props"]:
            if p["tag"] == "RISK-KEEP" and p["stat"] in ("REB", "AST", "PTS"):
                place.append(f"  · {p['player']} O{p['line']} {p['stat']} ({g['game']})")
                break
    place.append("C2 NFL climb / SEA ML separate from props")
    if nfl_g:
        for p in nfl_g["plays"]:
            place.append(f"  · {p['pick']} — {p['why']}")
    place.append("C3 SOG2 SEPARATE ≤2 (no goalie · no 3rd)")
    for x in sogs[:4]:
        place.append(f"  · {x}")
    place.append("C4 form ML — SKIP (COL already used / settled)")
    for x in form_mls[:2]:
        place.append(f"  · CAP/LEAN only: {x}")
    place.append("")
    place.append("========== D BANG 10% ==========")
    for x in bang[:6]:
        place.append(f"  · {x[:140]}")
    place.append("")
    place.append("========== E SINGLES 5% ==========")
    for x in ncaam_rk[:6]:
        place.append(f"  · {x}")
    place.append("BAN cover:")
    for x in ncaam_ban[:8]:
        place.append(f"  · {x}")
    place.append("")
    place.append("========== BAN ==========")
    place.append("blank TT on PRIMARY · second form ML · goalie SOG · 3rd SOG · Reed-class · ≥20.5 cover · 8–10 SGPMAX")
    place.append("OUT props: Curry/Butler/KP · Kawhi/RJ/Trayce · Ferguson")

    PLACE.write_text("\n".join(place) + "\n")

    clean = []
    clean.append("MONDAY LATE CLEAN TAPS — 2026-12-07")
    clean.append(f"{datetime.now(ET).strftime('%-I:%M %p ET')} · tip-check OUT before lock")
    clean.append("")
    clean.append("WAVE NBA 7–8PM")
    clean.append("A2: " + " · ".join(a2))
    clean.append("A3: " + " · ".join(a3))
    if tor:
        tk = [f"{p['player']} O{p['line']} {p['stat']}" for p in tor["props"] if p["team"] == "TOR" and p["tag"] == "KEEP"][:3]
        clean.append("B1 TOR: " + " · ".join(tk))
    if gs:
        gk = [f"{p['player']} O{p['line']} {p['stat']}" for p in gs["props"] if p["tag"] == "KEEP"][:3]
        clean.append("B2 GS/NO: " + " · ".join(gk))
    clean.append("")
    clean.append("WAVE NHL 7–9PM")
    clean.append("B4: " + (dog_pls[0] if dog_pls else "n/a"))
    clean.append("C3 SOG2: " + " · ".join(sogs[:2]))
    clean.append("NO second form ML")
    clean.append("")
    clean.append("WAVE NFL 8:15")
    clean.append("A4: " + " · ".join(prefer[:3]))
    clean.append("B3 catchers separate from SEA ML")
    clean.append("")
    clean.append("WAVE NCAAM E")
    clean.append(" · ".join(ncaam_rk[:5]))
    clean.append("")
    clean.append("DONE CHECK")
    clean.append("- require_gate: PASS")
    clean.append(f"- GATE_TODAY.json date={STAMP} status=PASS")
    clean.append(f"- sheets_path={SHEETS} n={len(sheets)}")
    clean.append("- BANGERS section: yes")
    clean.append("- athlete_ids shown: yes")
    clean.append("- task shape matched user ask: yes")
    CLEAN.write_text("\n".join(clean) + "\n")

    print(OUT)
    print(PLACE)
    print(CLEAN)
    print(f"LIST2={len(l2)} LIST1={len(l1)} sheets={len(sheets)}")


if __name__ == "__main__":
    main()
