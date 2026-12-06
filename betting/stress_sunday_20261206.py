#!/usr/bin/env python3
"""Sunday 2026-12-06 thorough run — Gate PASS required. No Reed-class bench darts."""
from __future__ import annotations

import json
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
STAMP = "20261206"
SHEETS = Path("/cursor/stores/self/betting/GATE_SHEETS_20261206.json")
OUT = Path("/workspace/betting/SUNDAY-20261206.txt")
UA = {"User-Agent": "Mozilla/5.0"}

MIN_LINE = {"PTS": 9.5, "REB": 4.5, "AST": 2.5, "3PT": 1.5}
STAT_LINES = {
    "PTS": [9.5, 12.5, 14.5, 16.5, 18.5, 20.5, 22.5, 24.5, 26.5],
    "REB": [4.5, 5.5, 6.5, 7.5, 8.5, 9.5, 10.5],
    "AST": [2.5, 3.5, 4.5, 5.5, 6.5, 7.5],
    "3PT": [1.5, 2.5],
}


def get(url: str):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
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
            if e["status"]["type"].get("state") == "post":
                continue
            c = e["competitions"][0]
            away = next(t for t in c["competitors"] if t["homeAway"] == "away")
            home = next(t for t in c["competitors"] if t["homeAway"] == "home")
            odds = (c.get("odds") or [{}])[0]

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
                tt15 = sum(1 for g in gfs if g >= 2)
                l5 = gfs[-5:]
                zeros_l5 = sum(1 for g in l5 if g == 0)
                zeros_l10 = sum(1 for g in gfs if g == 0)
                if tt05 >= 8:
                    tag = "KEEP" if tt05 >= 9 else "RISK-KEEP"
                    if zeros_l5 >= 2 or zeros_l10 >= 3:
                        tag = "LEAN"  # BOU/BHA lock
                    plays.append(
                        {
                            "pick": f"{abbr} TT O0.5",
                            "tag": tag,
                            "kind": "tt",
                            "why": f"TT0.5 {tt05}/{n} GF L5={l5} zerosL5={zeros_l5}",
                        }
                    )
                if tt15 >= 8:
                    tag = "RISK-KEEP" if tt15 == n else "LEAN"
                    if zeros_l5 >= 2:
                        tag = "LEAN"
                    plays.append(
                        {
                            "pick": f"{abbr} TT O1.5",
                            "tag": tag,
                            "kind": "tt15",
                            "why": f"TT1.5 {tt15}/{n} L5={l5}",
                        }
                    )
            # DC vs soft away / priced ML
            details = odds.get("details") or ""
            games.append(
                {
                    "league": label,
                    "game": f"{away['team']['abbreviation']} @ {home['team']['abbreviation']}",
                    "names": f"{away['team']['displayName']} @ {home['team']['displayName']}",
                    "tip": tip(e["date"]),
                    "details": details,
                    "ou": odds.get("overUnder"),
                    "plays": plays,
                }
            )
    return games


def nfl_board():
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates={STAMP}")
    games = []
    for e in sb.get("events") or []:
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odds = (c.get("odds") or [{}])[0]
        details = odds.get("details") or ""
        ou = odds.get("overUnder")
        a, h = away["team"], home["team"]
        a_form = team_form("football/nfl", a["id"], 10)
        h_form = team_form("football/nfl", h["id"], 10)
        # injuries
        outs = []
        try:
            gp = get(f"https://cdn.espn.com/core/nfl/game?xhr=1&gameId={e['id']}")["gamepackageJSON"]
            for block in gp.get("injuries") or []:
                team = (block.get("team") or {}).get("abbreviation")
                for inj in block.get("injuries") or []:
                    st = inj.get("status") or ""
                    if "out" in st.lower():
                        outs.append(f"{team}: {inj['athlete']['displayName']}")
        except Exception:
            gp = {}
        plays = []
        fav = None
        line = None
        try:
            parts = details.split()
            fav, line = parts[0], abs(float(parts[1]))
        except Exception:
            pass
        dog = h["abbreviation"] if fav == a["abbreviation"] else a["abbreviation"]
        # hard bans
        if line and line >= 15.5:
            plays.append(
                {
                    "pick": f"{dog} +{line}",
                    "tag": "LEAN",
                    "kind": "dog_big",
                    "why": f"BAN cover spine ≥15.5 chalk ({details}) — dog PL only / skip fav cover",
                }
            )
            plays.append(
                {
                    "pick": f"{fav} ML",
                    "tag": "LEAN",
                    "kind": "juice_ml",
                    "why": "mega chalk ML not spine",
                }
            )
        elif line and line >= 7.5:
            # prefer ML over cover for teen/mid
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
            plays.append(
                {
                    "pick": f"{dog} +{line}",
                    "tag": "LEAN",
                    "kind": "dog",
                    "why": "dog number live · not primary",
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
            if line <= 3.5:
                plays.append(
                    {
                        "pick": details,
                        "tag": "LEAN",
                        "kind": "spread",
                        "why": f"short spread cover {covers}/{len(af)} — RISK",
                    }
                )
        games.append(
            {
                "game": f"{a['abbreviation']} @ {h['abbreviation']}",
                "names": f"{a['displayName']} @ {h['displayName']}",
                "tip": tip(e["date"]),
                "details": details,
                "ou": ou,
                "outs": outs[:12],
                "form": {
                    "away": [int(r["m"]) for r in a_form[-5:]],
                    "home": [int(r["m"]) for r in h_form[-5:]],
                },
                "plays": plays,
            }
        )
    return games


def grade_nba_props(sheets, teams, outs):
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
        # skip bench cliff identity (Reed lock)
        if avg_min < 24 and cliff >= 3:
            continue
        for stat, lines in STAT_LINES.items():
            l7v = [r[stat] for r in l7 if r[stat] is not None]
            sv = [r[stat] for r in season if r[stat] is not None]
            if len(l7v) < 5:
                continue
            for line in lines:
                if line < MIN_LINE[stat]:
                    continue
                h7 = sum(v > line for v in l7v)
                hs = sum(v > line for v in sv)
                if h7 / len(l7v) < 0.85:
                    continue
                season_pct = hs / len(sv)
                tag = None
                if h7 == len(l7v) and h7 >= 6 and season_pct >= 0.75 and avg_min >= 24:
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
                out.append(
                    {
                        "player": name,
                        "team": s["team"],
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
                    }
                )
    # highest line per player/stat
    best = {}
    order = {"KEEP": 0, "RISK-KEEP": 1, "LEAN": 2}
    for p in sorted(out, key=lambda x: (order[x["tag"]], -x["line"])):
        k = (p["player"], p["stat"])
        if k not in best or order[p["tag"]] < order[best[k]["tag"]] or (
            p["tag"] == best[k]["tag"] and p["line"] > best[k]["line"]
        ):
            best[k] = p
    return list(best.values())


def nba_board(sheets):
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={STAMP}")
    games = []
    for e in sb.get("events") or []:
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odds = (c.get("odds") or [{}])[0]
        aa, ha = away["team"]["abbreviation"], home["team"]["abbreviation"]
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
        props = grade_nba_props(sheets, [aa, ha], outs)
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
                "details": details,
                "ou": odds.get("overUnder"),
                "injuries": inj,
                "plays": plays,
                "props": sorted(props, key=lambda p: ({"KEEP": 0, "RISK-KEEP": 1, "LEAN": 2}[p["tag"]], p["player"])),
            }
        )
    return games


def nhl_board(sheets):
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates={STAMP}")
    games = []
    for e in sb.get("events") or []:
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odds = (c.get("odds") or [{}])[0]
        aa, ha = away["team"]["abbreviation"], home["team"]["abbreviation"]
        details = odds.get("details") or ""
        # moneyline style details like PIT -135
        plays = []
        try:
            # odds core for PL
            o = get(
                f"https://sports.core.api.espn.com/v2/sports/hockey/leagues/nhl/events/{e['id']}/competitions/{e['id']}/odds"
            )["items"][0]
            away_ml = (o.get("awayTeamOdds") or {}).get("moneyLine")
            home_ml = (o.get("homeTeamOdds") or {}).get("moneyLine")
            # dog +1.5 on -200+ chalk
            if home_ml is not None and home_ml <= -200:
                plays.append({"pick": f"{aa} +1.5", "tag": "RISK-KEEP", "kind": "pl", "why": f"home chalk ML {home_ml} — dog PL"})
            if away_ml is not None and away_ml <= -200:
                plays.append({"pick": f"{ha} +1.5", "tag": "RISK-KEEP", "kind": "pl", "why": f"away chalk ML {away_ml} — dog PL"})
            # form ML one only later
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
                            "why": f"form W{w}/10 ML {ml} — ONE form ML max on mix (FLA lock)",
                        }
                    )
        except Exception as ex:
            plays.append({"pick": details or "odds n/a", "tag": "LEAN", "kind": "side", "why": str(ex)[:40]})
        # SOG from sheets
        sog = []
        for name, s in sheets.items():
            if s.get("sport") != "nhl" or s.get("team") not in (aa, ha):
                continue
            rows = parse_rows(s.get("rows") or [])
            vals = [r["SOG"] for r in rows[:10] if r.get("SOG") is not None]
            if len(vals) < 5:
                continue
            l7 = vals[:7]
            # Goalie SF ban — saves look like huge SOG in sheets
            if mean(l7) >= 12:
                continue
            for line in (1.5, 2.5):
                h = sum(v > line for v in l7)
                if h >= 6 and (h == len(l7) or line == 1.5):
                    # prefer O2.5 if clears; O1.5 only if strong
                    if line == 1.5 and mean(l7) < 2.5:
                        continue  # soft Fantilli-class skip as spine
                    tag = "KEEP" if h == len(l7) and line >= 2.5 else "RISK-KEEP"
                    if line == 1.5:
                        tag = "RISK-KEEP"
                    sog.append(
                        {
                            "player": name,
                            "team": s["team"],
                            "pick": f"{name} O{line} SOG",
                            "tag": tag,
                            "l7": f"{h}/{len(l7)}",
                            "vals": l7,
                            "line": line,
                        }
                    )
        # best SOG per player lowest line that clears? prefer highest line KEEP
        best = {}
        for p in sorted(sog, key=lambda x: (0 if x["tag"] == "KEEP" else 1, -x["line"])):
            if p["player"] not in best:
                best[p["player"]] = p
        games.append(
            {
                "game": f"{aa} @ {ha}",
                "names": f"{away['team']['displayName']} @ {home['team']['displayName']}",
                "tip": tip(e["date"]),
                "details": details,
                "ou": odds.get("overUnder"),
                "plays": plays,
                "sog": list(best.values())[:8],
            }
        )
    return games


def ncaam_board():
    """Featured only — CASH3 max, no ≥20.5 covers."""
    sb = get(
        f"https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates={STAMP}&groups=50&limit=300"
    )
    games = []
    for e in sb.get("events") or []:
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odds = (c.get("odds") or [{}])[0]
        details = odds.get("details") or ""
        if not details:
            continue
        try:
            fav, line = details.split()[0], abs(float(details.split()[1]))
        except Exception:
            continue
        # predictor
        try:
            sm = get(
                f"https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event={e['id']}"
            )
            pr = sm.get("predictor") or {}
            hp = float((pr.get("homeTeam") or {}).get("gameProjection") or 0)
            ap = float((pr.get("awayTeam") or {}).get("gameProjection") or 0)
            if hp < 2 and ap < 2:
                # win% style
                model_pct = max(hp, ap) * 100 if max(hp, ap) <= 1 else max(hp, ap)
            else:
                # score proj → rough
                model_pct = min(90, 50 + abs(hp - ap) * 2.5)
            model_fav = home["team"]["abbreviation"] if hp >= ap else away["team"]["abbreviation"]
        except Exception:
            model_pct, model_fav = None, None
        plays = []
        if line >= 20.5:
            plays.append({"pick": f"BAN {details}", "tag": "CUT", "kind": "ban", "why": "≥20.5 cover ban"})
        elif line >= 10 and model_pct and model_pct >= 82 and model_fav == fav:
            plays.append(
                {
                    "pick": f"{fav} ML",
                    "tag": "RISK-KEEP",
                    "kind": "ml",
                    "why": f"model~{model_pct:.0f}% mid/teen — ML not cover (NCAAM bar)",
                }
            )
        elif line <= 7.5 and model_pct and model_pct >= 70:
            plays.append(
                {
                    "pick": f"{fav} ML",
                    "tag": "RISK-KEEP" if model_pct >= 78 else "LEAN",
                    "kind": "ml",
                    "why": f"model~{model_pct:.0f}% short — ML",
                }
            )
        if not plays:
            continue
        games.append(
            {
                "game": f"{away['team']['abbreviation']} @ {home['team']['abbreviation']}",
                "tip": tip(e["date"]),
                "details": details,
                "model": model_pct,
                "plays": plays,
            }
        )
    return games


def main():
    sheets = json.load(open(SHEETS))
    lines = []
    lines.append("SUNDAY THOROUGH — 2026-12-06")
    lines.append(f"Generated {datetime.now(ET).strftime('%-I:%M %p ET')} · Gate PASS 20261206 · sheets 702")
    lines.append("Locks live: no BOU-class TT spine · one form ML · no Reed-class bench dart · SOG≤2 · no ≥20.5 NCAAM · user thesis > dart")
    lines.append("")

    soccer = soccer_board()
    nfl = nfl_board()
    nba = nba_board(sheets)
    nhl = nhl_board(sheets)
    ncaam = ncaam_board()

    list2, list1 = [], []

    # --- SOCCER ---
    lines.append("#" * 72)
    lines.append("SOCCER")
    lines.append("#" * 72)
    for g in soccer:
        lines.append(f"\n{g['tip']} {g['names']} ({g['league']}) · {g['details']} O/U {g['ou']}")
        if not g["plays"]:
            lines.append("  (no TT clears / blank risk)")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")
            row = f"[{p['tag']}] {p['pick']} · {g['tip']} · {g['game']} · {p['why']}"
            (list2 if p["tag"] in ("KEEP", "RISK-KEEP") else list1).append(("SOC", row))

    # --- NFL ---
    lines.append("\n" + "#" * 72)
    lines.append("NFL")
    lines.append("#" * 72)
    for g in nfl:
        lines.append(f"\n{g['tip']} {g['names']} · {g['details']} O/U {g['ou']}")
        lines.append(f"  form L5 margins A{g['form']['away']} H{g['form']['home']}")
        if g["outs"]:
            lines.append("  OUTS: " + "; ".join(g["outs"][:8]))
        for p in g["plays"]:
            lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")
            row = f"[{p['tag']}] {p['pick']} · {g['tip']} · {g['game']} · {p['why']}"
            (list2 if p["tag"] in ("KEEP", "RISK-KEEP") else list1).append(("NFL", row))

    # --- NBA ---
    lines.append("\n" + "#" * 72)
    lines.append("NBA")
    lines.append("#" * 72)
    for g in nba:
        lines.append(f"\n{g['tip']} {g['names']} · {g['details']} O/U {g['ou']}")
        for x in g["injuries"][:10]:
            lines.append(f"  {x}")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")
            row = f"[{p['tag']}] {p['pick']} · {g['tip']} · {g['game']} · {p['why']}"
            (list2 if p["tag"] in ("KEEP", "RISK-KEEP") else list1).append(("NBA", row))
        lines.append("  PROPS:")
        for p in g["props"]:
            if p["tag"] == "LEAN":
                continue
            # skip soft high-line PTS into unknown D as KEEP if drift
            difficult = p["tag"] != "KEEP" or p["drift"] >= 3 or p["cliff"] >= 3 or (p["stat"] == "PTS" and p["line"] >= 24.5)
            lines.append(
                f"  [{p['tag']}] {p['player']} ({p['team']}) O{p['line']} {p['stat']} · L7 {p['l7']} {p['l7_vals']} miss={p['miss']} · season {p['season']} · MIN {p['avg_min']} drift {p['drift']}"
            )
            row = f"[{p['tag']}] {p['player']} ({p['team']}) O{p['line']} {p['stat']} · {g['tip']} · {g['game']} · L7 {p['l7']} {p['l7_vals']} · season {p['season']} · MIN {p['avg_min']}"
            if difficult:
                list1.append(("NBA", row))
            else:
                list2.append(("NBA", row))

    # --- NHL ---
    lines.append("\n" + "#" * 72)
    lines.append("NHL")
    lines.append("#" * 72)
    for g in nhl:
        lines.append(f"\n{g['tip']} {g['names']} · {g['details']} O/U {g['ou']}")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")
            row = f"[{p['tag']}] {p['pick']} · {g['tip']} · {g['game']} · {p['why']}"
            (list2 if p["tag"] in ("KEEP", "RISK-KEEP") else list1).append(("NHL", row))
        for p in g["sog"]:
            lines.append(f"  [{p['tag']}] {p['pick']} · L7 {p['l7']} {p['vals']}")
            row = f"[{p['tag']}] {p['pick']} · {g['tip']} · {g['game']} · L7 {p['l7']} {p['vals']}"
            (list2 if p["tag"] == "KEEP" else list1).append(("NHL", row))

    # --- NCAAM ---
    lines.append("\n" + "#" * 72)
    lines.append("NCAAM (featured board — ML/CASH3 only)")
    lines.append("#" * 72)
    for g in ncaam[:40]:
        lines.append(f"{g['tip']} {g['game']} · {g['details']} model~{g.get('model')}")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")
            row = f"[{p['tag']}] {p['pick']} · {g['tip']} · {g['game']} · {p['why']}"
            if p["tag"] == "CUT":
                list1.append(("NCAAM", row))
            elif p["tag"] in ("KEEP", "RISK-KEEP"):
                list2.append(("NCAAM", row))
            else:
                list1.append(("NCAAM", row))

    # lists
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

    # standouts
    keeps = [x for x in l2 if x.startswith("[KEEP]")]
    risks = [x for x in l2 if x.startswith("[RISK-KEEP]")]
    lines.append("\n" + "=" * 72)
    lines.append("STAND OUTS / TICKETS (no bench darts)")
    lines.append("=" * 72)
    lines.append("SOCCER CASH3 (cleanest TT — blank hygiene):")
    soc = [x for x in keeps + risks if "TT O0.5" in x][:3]
    for x in soc:
        lines.append(f"  · {x}")
    lines.append("NFL CASH3:")
    nf = [x for x in risks if "NFL" in x or "ML ·" in x]  # rough
    nf = [x for x in keeps + risks if any(t in x for t in ("DET", "CHI", "CIN", "WSH", "GB", "SF", "TB", "DEN", "PHI", "MIN", "BUF", "HOU", "ATL", "CLE", "TEN", "NO", "NYG", "LAC", "MIA", "ARI", "CAR", "NE", "PIT")) and "ML" in x][:6]
    for x in nf[:3]:
        lines.append(f"  · {x}")
    lines.append("NBA CASH3:")
    for x in (keeps + risks)[:20]:
        if any(k in x for k in ("PTS", "REB", "AST")) and "(" in x:
            pass
    nba_k = [x for x in keeps if any(s in x for s in ("PTS", "REB", "AST"))][:3]
    for x in nba_k:
        lines.append(f"  · {x}")
    lines.append("NHL: max 1 form ML + dog PLs; SOG≤2 on separate ticket")
    lines.append("NCAAM: CASH3 MLs only — no ≥20.5")
    lines.append("\nCUT: DEN -16.5 cover · any ≥20.5 · Reed-class bench REB · 3rd SOG · BOU-class TT spine · second form ML")

    text = "\n".join(lines) + "\n"
    OUT.write_text(text)
    print(OUT)
    print(f"LIST2={len(l2)} LIST1={len(l1)}")
    # print key sections for agent
    print(text)


if __name__ == "__main__":
    main()
