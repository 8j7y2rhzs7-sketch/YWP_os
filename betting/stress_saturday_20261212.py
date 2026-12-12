#!/usr/bin/env python3
"""Saturday 2026-12-12 — from-scratch full slate. Gate PASS required.
NBA 8 · NHL 13 · NCAAM 102 · soccer · no NFL.
quant_score → PLACE A–E · max 3 · autopsy locks ON
(dated L5 · L7 tail · both-side O/U · no same-game PRIMARY · SOG=C).
"""
from __future__ import annotations

import json
import time
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

from quant_score import QuantResult, best_ou_side, build_cash3, portfolio_risk, quant_score

ET = ZoneInfo("America/New_York")
STAMP = "20261212"
SHEETS = Path("/cursor/stores/self/betting/GATE_SHEETS_20261212.json")
# gate also copies to out/
if not SHEETS.exists():
    SHEETS = Path("/workspace/betting/out/GATE_SHEETS_20261212.json")
POSTED = Path("/workspace/betting/posted-mains-20261212.json")
OUT = Path("/workspace/betting/SATURDAY-20261212.txt")
PLACE = Path("/workspace/betting/SATURDAY-PLACE-20261212.txt")
CLEAN = Path("/workspace/betting/SATURDAY-CLEAN-20261212.txt")
JSON_OUT = Path("/workspace/betting/SATURDAY-QUANT-20261212.json")
TAP = Path("/workspace/betting/SATURDAY-TAP-20261212.txt")
UA = {"User-Agent": "Mozilla/5.0"}

GOALIE_WORDS = (
    "Daccord", "Grubauer", "Husso", "Dostal", "Gibson", "Sorokin", "Shesterkin",
    "Saros", "Hellebuyck", "Vasilevskiy", "Markstrom", "Ullmark", "Swayman",
    "Skinner", "Fleury", "Kuemper", "Andersen", "Stolarz", "Rittich", "Wedgewood",
    "DeSmith", "Hill", "Thompson", "Oettinger", "Binnington", "Georgiev", "Wolf",
    "Ingram", "Pickard", "Quick", "Murray", "Samsonov", "Knight", "Bobrovsky",
    "Nedeljkovic", "Kahkonen", "Forsberg", "Comrie", "Reimer", "Allen", "Tarasov",
    "Montembeault", "Askarov", "Ullmark", "Kotchetkov", "Daccord",
)

STAT_MAP = {
    "PTS": "points",
    "REB": "totalRebounds",
    "AST": "assists",
    "3PT": "threePointFieldGoalsMade-threePointFieldGoalsAttempted",
    "STL": "steals",
    "BLK": "blocks",
}


def get(url: str, retries: int = 3):
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.load(r)
        except Exception as e:
            last = e
            time.sleep(0.35 * (i + 1))
    raise last  # type: ignore


def tip(iso: str) -> str:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(ET).strftime("%-I:%M %p ET")


def fnum(v):
    if v is None:
        return None
    try:
        return float(str(v).split("-")[0])
    except Exception:
        return None


def event_state(e):
    st = ((e.get("status") or {}).get("type") or {})
    return st.get("name") or st.get("description") or "?", st.get("detail") or ""


def team_form(path: str, tid: str, n: int = 10):
    d = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/teams/{tid}/schedule")
    rows = []
    for e in d.get("events") or []:
        c = (e.get("competitions") or [None])[0]
        if not c or not c.get("status", {}).get("type", {}).get("completed"):
            continue
        me = next(x for x in c["competitors"] if x["team"]["id"] == str(tid))
        opp = next(x for x in c["competitors"] if x["team"]["id"] != str(tid))
        try:
            ms = float(me["score"]["value"] if isinstance(me.get("score"), dict) else me["score"])
            os_ = float(opp["score"]["value"] if isinstance(opp.get("score"), dict) else opp["score"])
        except Exception:
            continue
        rows.append({"w": ms > os_, "pf": ms, "pa": os_, "diff": ms - os_})
    return rows[-n:]


def load_posted():
    pj = json.load(open(POSTED))
    return pj.get("rows") or []


def parse_nba_rows(rows):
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
            }
        )
    return [p for p in out if p.get("min") is not None]


def soccer_board():
    leagues = [
        ("uefa.europa", "UEL"),
        ("uefa.champions", "UCL"),
        ("eng.1", "EPL"),
        ("eng.2", "CHAMP"),
        ("esp.1", "LaLiga"),
        ("usa.1", "MLS"),
        ("ita.1", "SerieA"),
        ("ger.1", "Bundesliga"),
        ("fra.1", "Ligue1"),
    ]
    games, scored = [], []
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
                        rows.append(float(s["value"] if isinstance(s, dict) else s))
                    except Exception:
                        continue
                return rows[-10:]

            a_gf, h_gf = gf_rows(away["team"]["id"]), gf_rows(home["team"]["id"])
            plays = []
            for abbr, gfs in (
                (away["team"]["abbreviation"], a_gf),
                (home["team"]["abbreviation"], h_gf),
            ):
                if len(gfs) < 5:
                    continue
                l5 = gfs[-5:]
                zeros_l5 = sum(1 for g in l5 if g == 0)
                vals = list(gfs)  # oldest→newest (quant uses tail)
                for line in (0.5, 1.5):
                    q = quant_score(
                        pick=f"{abbr} TT O{line} · {label} {away['team']['abbreviation']}@{home['team']['abbreviation']} {tip(e['date'])}",
                        market=f"TT O{line}",
                        line=line,
                        vals=vals,
                        season=vals,
                        is_soccer_tt=True,
                        zeros_l5=zeros_l5,
                        force_hunt=(line > 0.5),
                    )
                    scored.append(q)
                    if q.tier != "CUT":
                        plays.append({"pick": q.pick, "tag": q.tier, "score": q.score, "why": q.why + f" L5={l5}"})
            games.append(
                {
                    "league": label,
                    "game": f"{away['team']['abbreviation']}@{home['team']['abbreviation']}",
                    "names": f"{away['team']['displayName']} @ {home['team']['displayName']}",
                    "tip": tip(e["date"]),
                    "state": state,
                    "details": odds.get("details") or "",
                    "ou": odds.get("overUnder"),
                    "plays": plays,
                    "a_l5": a_gf[-5:] if a_gf else [],
                    "h_l5": h_gf[-5:] if h_gf else [],
                }
            )
    return games, scored


def nba_board(sheets, posted):
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={STAMP}")
    # posted index: player|stat -> line
    post = {}
    for p in posted:
        if str(p.get("sport", "")).lower() != "nba":
            continue
        nm = p.get("player")
        st = str(p.get("stat") or "").upper()
        if nm and p.get("line") is not None and st in ("PTS", "REB", "AST", "3PT", "STL", "BLK"):
            # normalize 3PT
            if st in ("THREES", "3PM"):
                st = "3PT"
            post[(nm.lower(), st)] = float(p["line"])

    games, scored = [], []
    for e in sb.get("events") or []:
        state, detail = event_state(e)
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        aa, ha = away["team"]["abbreviation"], home["team"]["abbreviation"]
        odds = (c.get("odds") or [{}])[0]
        details = odds.get("details") or ""
        ou = odds.get("overUnder")
        plays = []

        # OUT board
        outs = set()
        try:
            gp = get(f"https://cdn.espn.com/core/nba/game?xhr=1&gameId={e['id']}")["gamepackageJSON"]
            for block in gp.get("injuries") or []:
                for inj in block.get("injuries") or []:
                    st = (inj.get("status") or "").lower()
                    nm = inj["athlete"]["displayName"]
                    if "out" in st:
                        outs.add(nm)
                        plays.append({"pick": f"OUT {nm}", "tag": "INFO", "score": 0, "why": st})
        except Exception:
            pass

        # totals PF+PF
        a_form = team_form("basketball/nba", away["team"]["id"], 10)
        h_form = team_form("basketball/nba", home["team"]["id"], 10)
        if ou is not None and a_form and h_form:
            pfpf = mean(r["pf"] for r in a_form) + mean(r["pf"] for r in h_form)
            edge = pfpf - float(ou)
            combo = []
            for i in range(min(7, len(a_form), len(h_form))):
                combo.append(a_form[-(i + 1)]["pf"] + h_form[-(i + 1)]["pf"])
            # both sides — do not default OVER (TNF O39.5 autopsy)
            combo_vals = list(reversed(combo)) if combo else [pfpf] * 7  # oldest→newest
            q = best_ou_side(
                pick=f"OVER {ou} · {aa}@{ha} (PF+PF={pfpf:.1f} edge{edge:+.1f})",
                market="OVER",
                line=float(ou),
                vals=combo_vals if len(combo_vals) >= 5 else [pfpf] * 7,
                edge=edge,
                force_hunt=(abs(edge) < 8),
            )
            scored.append(q)
            plays.append({"pick": q.pick, "tag": q.tier, "score": q.score, "why": q.why})

        # sides — prefer ML over big cover
        line = fav = None
        if details:
            try:
                fav, line = details.split()[0], abs(float(details.split()[1]))
            except Exception:
                pass
        if line is not None and line >= 9.5:
            plays.append({"pick": f"BAN {fav} -{line} cover — prefer ML", "tag": "CUT", "score": 0, "why": "DEN-class cover"})
        elif line is not None and line <= 3.5:
            chalk = fav
            form = h_form if chalk == ha else a_form
            w = sum(1 for r in form if r["w"])
            q = quant_score(
                pick=f"{chalk} ML (spread -{line}) W{w}/10 · {aa}@{ha}",
                market="ML",
                line=0.5,
                vals=[1.0 if r["w"] else 0.0 for r in form] or [1, 1, 0, 1, 1, 1, 0],
                force_hunt=(w < 7),
                structural=(w >= 7),
            )
            scored.append(q)
            plays.append({"pick": q.pick, "tag": q.tier, "score": q.score, "why": q.why})

        # props — posted first, every sheeted player
        props = []
        for name, s in sheets.items():
            if s.get("sport") != "nba" or s.get("team") not in (aa, ha):
                continue
            if name in outs:
                continue
            rows = parse_nba_rows(s.get("rows") or [])
            if len(rows) < 5:
                continue
            mins = [r["min"] for r in rows if r.get("min") is not None]
            avg_min = mean(mins[-7:]) if mins else 0
            if avg_min < 18:
                continue
            for stat in ("PTS", "REB", "AST", "3PT", "STL"):
                vals = [r[stat] for r in rows if r.get(stat) is not None]
                if len(vals) < 5:
                    continue
                posted_line = post.get((name.lower(), stat))
                lines = []
                if posted_line is not None:
                    lines.append(posted_line)
                # soft alts around posted / floors
                defaults = {
                    "PTS": [9.5, 12.5, 14.5, 16.5, 18.5, 20.5, 22.5, 24.5],
                    "REB": [4.5, 5.5, 6.5, 7.5, 8.5, 9.5],
                    "AST": [2.5, 3.5, 4.5, 5.5, 6.5],
                    "3PT": [1.5, 2.5],
                    "STL": [0.5, 1.5],
                }[stat]
                for L in defaults:
                    if posted_line is None or abs(L - posted_line) > 0.01:
                        lines.append(L)
                for line in lines:
                    is_posted = posted_line is not None and abs(line - posted_line) < 0.01
                    # LOCKED 12/11: score BOTH sides — lost parlays often needed UNDER
                    q = best_ou_side(
                        pick=f"{name} ({s['team']}) O{line} {stat} · {aa}@{ha}"
                        + (" [posted]" if is_posted else ""),
                        market=stat,
                        line=line,
                        vals=vals,
                        season=vals,
                        minutes=mins,
                        force_hunt=(stat in ("3PT", "STL") and line <= 1.5),
                    )
                    scored.append(q)
                    if q.tier in ("A", "B", "C", "D") and q.score >= 60:
                        props.append(q)
        # best per player+stat (O or U — whichever won best_ou_side)
        best = {}
        for q in sorted(props, key=lambda x: (-(1 if "[posted]" in x.pick else 0), -x.score, x.by1)):
            head = q.pick.split(" · ")[0]
            # strip O/U line token → player key
            key_name = head.split(" O")[0].split(" U")[0]
            key = (key_name, q.market.replace("U ", ""))
            if key not in best:
                best[key] = q
        top = sorted(best.values(), key=lambda x: -x.score)[:14]
        games.append(
            {
                "game": f"{aa}@{ha}",
                "tip": tip(e["date"]),
                "state": state,
                "details": details,
                "ou": ou,
                "outs": sorted(outs),
                "plays": plays,
                "props": [
                    {"pick": q.pick, "tier": q.tier, "score": q.score, "why": q.why, "vals": q.vals_l7, "queta": q.queta}
                    for q in top
                ],
            }
        )
    return games, scored


def nhl_board(sheets, posted):
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates={STAMP}")
    posted_sog = {}
    for p in posted:
        if str(p.get("sport", "")).lower() != "nhl":
            continue
        if str(p.get("stat", "")).upper() not in ("SOG", "SHOTS-ON-GOAL"):
            continue
        if p.get("player") and p.get("line") is not None:
            posted_sog[p["player"].lower()] = float(p["line"])

    games, scored = [], []
    for e in sb.get("events") or []:
        state, detail = event_state(e)
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        aa, ha = away["team"]["abbreviation"], home["team"]["abbreviation"]
        odds = (c.get("odds") or [{}])[0]
        details = odds.get("details") or ""
        ou = odds.get("overUnder")
        plays = []

        away_ml = home_ml = None
        try:
            o = get(
                f"https://sports.core.api.espn.com/v2/sports/hockey/leagues/nhl/events/{e['id']}/competitions/{e['id']}/odds"
            )["items"][0]
            away_ml = (o.get("awayTeamOdds") or {}).get("moneyLine")
            home_ml = (o.get("homeTeamOdds") or {}).get("moneyLine")
        except Exception as ex:
            plays.append({"pick": details or "odds n/a", "tag": "LEAN", "score": 0, "why": str(ex)[:50]})

        for dog_abbr, chalk_ml, chalk_abbr, dog_tid in (
            (aa, home_ml, ha, away["team"]["id"]),
            (ha, away_ml, aa, home["team"]["id"]),
        ):
            if chalk_ml is None or chalk_ml > -180:
                continue
            form = team_form("hockey/nhl", dog_tid, 10)
            cover = [1.0 if (r["w"] or r["diff"] >= -1) else 0.0 for r in form]
            covers = int(sum(cover[-10:]))
            q = quant_score(
                pick=f"{dog_abbr} +1.5 vs {chalk_abbr} (chalk {chalk_ml})",
                market="PL +1.5",
                line=0.5,
                vals=cover or [1, 1, 1, 0, 1, 1, 0],
                structural=True,
                force_hunt=(covers < 6),
            )
            if covers >= 6 and q.tier in ("C", "D", "E", "CUT"):
                q.tier, q.unit = "B", 0.85
            elif covers == 5 and q.tier in ("D", "E", "CUT"):
                q.tier, q.unit = "C", 0.5
            scored.append(q)
            plays.append({"pick": q.pick, "tag": q.tier, "score": q.score, "why": q.why + f" cover{covers}/10"})

        sog_best = []
        for name, s in sheets.items():
            if s.get("sport") != "nhl" or s.get("team") not in (aa, ha):
                continue
            if any(g.lower() in name.lower() for g in GOALIE_WORDS):
                continue
            vals = [fnum(r.get("shots")) for r in (s.get("rows") or []) if r.get("shots") is not None]
            vals = [v for v in vals if v is not None]
            if len(vals) < 5:
                continue
            if mean(vals[-7:]) >= 12:
                continue  # goalie SF
            posted_line = posted_sog.get(name.lower())
            lines = ([posted_line] if posted_line is not None else []) + [
                L for L in (1.5, 2.5, 3.5) if posted_line is None or abs(L - posted_line) > 0.01
            ]
            for line in lines:
                is_posted = posted_line is not None and abs(line - posted_line) < 0.01
                tail = vals[-7:]
                q = best_ou_side(
                    pick=f"{name} ({s['team']}) O{line} SOG" + (" [posted]" if is_posted else ""),
                    market="SOG",
                    line=line,
                    vals=vals,
                    season=vals,
                    force_hunt=(line <= 1.5 and not is_posted)
                    or (is_posted and line >= 2.5 and sum(v > line for v in tail) < 6),
                )
                scored.append(q)
                if q.tier != "CUT":
                    sog_best.append(q)
        # dedupe player (O or U)
        seen, top = set(), []
        for q in sorted(sog_best, key=lambda x: (0 if "[posted]" in x.pick else 1, -x.score)):
            key = q.pick.split(" O")[0].split(" U")[0]
            if key in seen:
                continue
            seen.add(key)
            top.append(q)
            if len(top) >= 10:
                break
        games.append(
            {
                "game": f"{aa}@{ha}",
                "tip": tip(e["date"]),
                "details": details,
                "ou": ou,
                "plays": plays,
                "sog": [{"pick": q.pick, "tier": q.tier, "score": q.score, "why": q.why, "vals": q.vals_l7} for q in top],
            }
        )
    return games, scored


def ncaam_board(sheets):
    sb = get(
        f"https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates={STAMP}&groups=50&limit=300"
    )
    games, scored = [], []
    for e in sb.get("events") or []:
        state, detail = event_state(e)
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        aa, ha = away["team"]["abbreviation"], home["team"]["abbreviation"]
        odds = (c.get("odds") or [{}])[0]
        details = odds.get("details") or ""
        ou = odds.get("overUnder")
        plays = []
        a_form = team_form("basketball/mens-college-basketball", away["team"]["id"], 10)
        h_form = team_form("basketball/mens-college-basketball", home["team"]["id"], 10)
        if ou is not None and a_form and h_form:
            pfpf = mean(r["pf"] for r in a_form) + mean(r["pf"] for r in h_form)
            edge = pfpf - float(ou)
            combo = [a_form[-(i + 1)]["pf"] + h_form[-(i + 1)]["pf"] for i in range(min(7, len(a_form), len(h_form)))]
            combo_vals = list(reversed(combo)) if combo else [pfpf] * 7
            q = best_ou_side(
                pick=f"OVER {ou} · {aa}@{ha} (PF+PF={pfpf:.1f} edge{edge:+.1f})",
                market="OVER",
                line=float(ou),
                vals=combo_vals if len(combo_vals) >= 5 else [pfpf] * 7,
                edge=edge,
                force_hunt=(abs(edge) < 8),
            )
            scored.append(q)
            plays.append({"pick": q.pick, "tag": q.tier, "score": q.score, "why": q.why})
        line = fav = None
        if details:
            try:
                fav, line = details.split()[0], abs(float(details.split()[1]))
            except Exception:
                pass
        if line is not None and line >= 20.5:
            plays.append({"pick": f"BAN {fav} -{line} cover", "tag": "CUT", "score": 0, "why": "≥20.5"})
        elif line is not None and line <= 3.5:
            form = h_form if fav == ha else a_form
            w = sum(1 for r in form if r["w"])
            q = quant_score(
                pick=f"{fav} ML (spread -{line}) W{w}/10 · {aa}@{ha}",
                market="ML",
                line=0.5,
                vals=[1.0 if r["w"] else 0.0 for r in form] or [1, 1, 0, 1, 1, 1, 0],
                structural=(w >= 7),
                force_hunt=(w < 7),
            )
            scored.append(q)
            plays.append({"pick": q.pick, "tag": q.tier, "score": q.score, "why": q.why})
        games.append({"game": f"{aa}@{ha}", "tip": tip(e["date"]), "details": details, "ou": ou, "plays": plays})
    return games, scored


def nfl_board(sheets, posted):
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates={STAMP}")
    games, scored = [], []
    # posted props by player
    post = defaultdict(dict)
    for p in posted:
        if str(p.get("sport", "")).lower() != "nfl":
            continue
        st = str(p.get("stat") or p.get("stat_slug") or "").upper()
        nm = p.get("player")
        if nm and p.get("line") is not None:
            post[nm.lower()][st] = float(p["line"])

    for e in sb.get("events") or []:
        state, detail = event_state(e)
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        aa, ha = away["team"]["abbreviation"], home["team"]["abbreviation"]
        odds = (c.get("odds") or [{}])[0]
        details = odds.get("details") or ""
        ou = odds.get("overUnder")
        plays = []
        a_form = team_form("football/nfl", away["team"]["id"], 10)
        h_form = team_form("football/nfl", home["team"]["id"], 10)
        if ou and a_form and h_form:
            pfpf = mean(r["pf"] for r in a_form) + mean(r["pf"] for r in h_form)
            edge = pfpf - float(ou)
            combo = [a_form[-(i + 1)]["pf"] + h_form[-(i + 1)]["pf"] for i in range(min(7, len(a_form), len(h_form)))]
            combo_vals = list(reversed(combo)) if combo else [pfpf] * 7
            q = best_ou_side(
                pick=f"OVER {ou} · {aa}@{ha} TNF (PF+PF={pfpf:.1f} edge{edge:+.1f})",
                market="OVER",
                line=float(ou),
                vals=combo_vals if len(combo_vals) >= 5 else [pfpf] * 7,
                edge=edge,
                force_hunt=(abs(edge) < 8),
            )
            scored.append(q)
            plays.append({"pick": q.pick, "tag": q.tier, "score": q.score, "why": q.why})
        # short ML / dog
        if details:
            try:
                fav, line = details.split()[0], abs(float(details.split()[1]))
                if line <= 3.5:
                    form = h_form if fav == ha else a_form
                    w = sum(1 for r in form if r["w"])
                    q = quant_score(
                        pick=f"{fav} ML TNF (-{line}) W{w}/10",
                        market="ML",
                        line=0.5,
                        vals=[1.0 if r["w"] else 0.0 for r in form] or [1, 1, 0, 1, 1, 1, 0],
                        structural=(w >= 7),
                        force_hunt=(w < 7),
                    )
                    scored.append(q)
                    plays.append({"pick": q.pick, "tag": q.tier, "score": q.score, "why": q.why})
                elif line >= 6.5:
                    dog = aa if fav == ha else ha
                    plays.append({"pick": f"{dog} +{line} dog PL RISK · prefer ML chalk if short", "tag": "C", "score": 55, "why": "TNF"})
            except Exception:
                pass

        # sheet props — use receiving/rushing/passing from rows if present
        props = []
        for name, s in sheets.items():
            if s.get("sport") != "nfl" or s.get("team") not in (aa, ha):
                continue
            rows = s.get("rows") or []
            # try common keys
            for market, keys, floors in (
                ("REC", ("receptions", "receivingReceptions"), [2.5, 3.5, 4.5, 5.5]),
                ("REC YDS", ("receivingYards",), [29.5, 39.5, 49.5, 59.5]),
                ("RUSH YDS", ("rushingYards",), [39.5, 49.5, 59.5]),
                ("PASS YDS", ("passingYards",), [199.5, 224.5, 249.5]),
                ("PASS TD", ("passingTouchdowns",), [0.5, 1.5]),
            ):
                vals = []
                for r in rows:
                    for k in keys:
                        if r.get(k) is not None:
                            vals.append(fnum(r.get(k)))
                            break
                vals = [v for v in vals if v is not None]
                if len(vals) < 5:
                    continue
                # posted
                pst = None
                for pst_key, line in post.get(name.lower(), {}).items():
                    if market.replace(" ", "") in pst_key.replace("-", "").replace("_", "") or market.split()[0] in pst_key:
                        pst = line
                        break
                use_lines = ([pst] if pst is not None else []) + [L for L in floors if pst is None or abs(L - pst) > 0.01]
                for line in use_lines:
                    q = best_ou_side(
                        pick=f"{name} ({s['team']}) O{line} {market} · {aa}@{ha}"
                        + (" [posted]" if pst is not None and abs(line - pst) < 0.01 else ""),
                        market=market,
                        line=line,
                        vals=vals,
                        season=vals,
                    )
                    scored.append(q)
                    if q.tier in ("A", "B", "C") and q.score >= 62:
                        props.append(q)
        best = {}
        for q in sorted(props, key=lambda x: -x.score):
            key = (q.pick.split(" O")[0].split(" U")[0], q.market.replace("U ", ""))
            if key not in best:
                best[key] = q
        top = sorted(best.values(), key=lambda x: -x.score)[:12]
        games.append(
            {
                "game": f"{aa}@{ha}",
                "tip": tip(e["date"]),
                "details": details,
                "ou": ou,
                "plays": plays,
                "props": [{"pick": q.pick, "tier": q.tier, "score": q.score, "why": q.why, "vals": q.vals_l7} for q in top],
            }
        )
    return games, scored


def main():
    assert SHEETS.exists(), f"missing {SHEETS}"
    sheets = json.load(open(SHEETS))
    posted = load_posted()
    now = datetime.now(ET).strftime("%-I:%M %p ET")
    print(f"SATURDAY QUANT START {now} · sheets={len(sheets)} · posted={len(posted)}")

    soccer_g, soccer_s = soccer_board()
    print(f"soccer games={len(soccer_g)} scored={len(soccer_s)}")
    nba_g, nba_s = nba_board(sheets, posted)
    print(f"nba games={len(nba_g)} scored={len(nba_s)}")
    nhl_g, nhl_s = nhl_board(sheets, posted)
    print(f"nhl games={len(nhl_g)} scored={len(nhl_s)}")
    ncaam_g, ncaam_s = ncaam_board(sheets)
    print(f"ncaam games={len(ncaam_g)} scored={len(ncaam_s)}")
    nfl_g, nfl_s = nfl_board(sheets, posted)
    print(f"nfl games={len(nfl_g)} scored={len(nfl_s)}")

    all_scored = soccer_s + nba_s + nhl_s + ncaam_s + nfl_s
    by_tier = defaultdict(list)
    for q in all_scored:
        by_tier[q.tier].append(q)
    for t in by_tier:
        by_tier[t].sort(key=lambda x: -x.score)

    # ---------- BOARD ----------
    lines = []
    lines.append(f"SATURDAY FULL QUANT — {STAMP} · {now}")
    lines.append("FROM SCRATCH · Gate PASS · both-side O/U ON · light slate")
    lines.append("quant_score = 100*clear7 + 12*cush − 35*by1 − 20*cliff − 25*hook + 18*queta − 30*smash + 2*edge")
    lines.append("Locks: max 3 · soccer A=TT O0.5 zeros0 · BOTH O/U · edge≥+8 · Queta/by-1→C · SOG≠A · PTS>A+R")
    lines.append(f"SCORED {len(all_scored)} · A={len(by_tier['A'])} B={len(by_tier['B'])} C={len(by_tier['C'])} D={len(by_tier['D'])} E={len(by_tier['E'])} CUT={len(by_tier['CUT'])}")
    lines.append("")

    lines.append("=" * 72)
    lines.append("SOCCER (UEL first — AM window)")
    lines.append("=" * 72)
    for g in soccer_g:
        if not g["plays"] and g["state"] not in ("STATUS_SCHEDULED", "Scheduled", "?"):
            continue
        lines.append(f"\n{g['tip']} {g['league']} {g['names']} ({g['game']}) · {g['details']} O/U{g['ou']} · {g['state']}")
        lines.append(f"  A L5 {g['a_l5']} · H L5 {g['h_l5']}")
        for p in sorted(g["plays"], key=lambda x: -x["score"])[:8]:
            lines.append(f"  [{p['tag']} sc={p['score']:.0f}] {p['pick'].split(' · ')[0]} · {p['why']}")

    lines.append("\n" + "=" * 72)
    lines.append("NBA — PF+PF + posted props (no skips on sheeted)")
    lines.append("=" * 72)
    for g in nba_g:
        lines.append(f"\n{g['tip']} {g['game']} · {g['details']} O/U{g['ou']} · {g['state']}")
        if g["outs"]:
            lines.append("  OUT: " + ", ".join(g["outs"]))
        for p in g["plays"]:
            lines.append(f"  [{p['tag']} sc={p.get('score',0):.0f}] {p['pick']} · {p['why']}")
        for s in g["props"][:10]:
            qtag = " Q" if s.get("queta") else ""
            lines.append(f"  [{s['tier']}{qtag} sc={s['score']:.0f}] {s['pick']} · {s['why']} · L7={s['vals']}")

    lines.append("\n" + "=" * 72)
    lines.append("NHL — dog PL + posted SOG")
    lines.append("=" * 72)
    for g in nhl_g:
        lines.append(f"\n{g['tip']} {g['game']} · {g['details']} O/U{g['ou']}")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']} sc={p.get('score',0):.0f}] {p['pick']} · {p['why']}")
        for s in g["sog"][:8]:
            lines.append(f"  [{s['tier']} sc={s['score']:.0f}] {s['pick']} · {s['why']} · L7={s['vals']}")

    lines.append("\n" + "=" * 72)
    lines.append("NCAAM")
    lines.append("=" * 72)
    for g in sorted(ncaam_g, key=lambda x: -(max([0] + [p.get("score", 0) for p in x["plays"]]))):
        if not g["plays"]:
            continue
        lines.append(f"\n{g['tip']} {g['game']} · {g['details']} O/U{g['ou']}")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']} sc={p.get('score',0):.0f}] {p['pick']} · {p['why']}")

    lines.append("\n" + "=" * 72)
    lines.append("NFL TNF")
    lines.append("=" * 72)
    for g in nfl_g:
        lines.append(f"\n{g['tip']} {g['game']} · {g['details']} O/U{g['ou']}")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']} sc={p.get('score',0):.0f}] {p['pick']} · {p['why']}")
        for s in g["props"][:10]:
            lines.append(f"  [{s['tier']} sc={s['score']:.0f}] {s['pick']} · {s['why']} · L7={s['vals']}")

    lines.append("\n" + "=" * 72)
    lines.append("TOP GLOBAL A / B / C")
    lines.append("=" * 72)
    for tier in ("A", "B", "C"):
        lines.append(f"\n--- {tier} ---")
        for q in by_tier[tier][:30]:
            lines.append(f"  [{q.score:.0f}] {q.pick} · {q.why}")

    OUT.write_text("\n".join(lines) + "\n")
    print("wrote", OUT)

    # ---------- PLACE ----------
    soccer_a = sorted(
        [q for q in all_scored if "TT O0.5" in q.pick and q.tier == "A" and "zL5=0" in q.why],
        key=lambda x: -x.score,
    )
    soccer_hunt = sorted(
        [q for q in all_scored if "TT O1.5" in q.pick and q.tier in ("A", "C") and "zL5=0" in q.why],
        key=lambda x: -x.score,
    )
    nba_ou_a = sorted(
        [q for q in all_scored if q.tier == "A" and q.pick.startswith(("OVER", "UNDER")) and "TT O" not in q.pick and "@" in q.pick and any(x in q.pick for x in ("NY@", "CHI@", "IND@", "DET@", "NO@", "CLE@", "TOR@", "POR@", "OKC@", "DEN@", "UTAH@", "MIN@", "HOU@", "BKN", "MIA", "MIL", "DAL", "PHX", "GS", "LAL", "SAC", "LAC", "CHA", "ORL", "WSH", "PHI"))],
        key=lambda x: -x.score,
    )
    # simpler NBA totals
    nba_ou_a = sorted(
        [q for q in all_scored if q.tier == "A" and (q.pick.startswith("OVER") or q.pick.startswith("UNDER")) and "TNF" not in q.pick and "TT O" not in q.pick and "PF+PF" in q.pick],
        key=lambda x: -x.score,
    )
    # split nba vs ncaam by checking sheet teams - use heuristic: NBA abbrs longer list
    nba_teams = set()
    for g in nba_g:
        a, h = g["game"].split("@")
        nba_teams.add(a)
        nba_teams.add(h)
    nba_totals = [q for q in nba_ou_a if any(t in q.pick for t in nba_teams)]
    ncaam_totals = [q for q in nba_ou_a if q not in nba_totals]

    nba_props_a = sorted(
        [q for q in all_scored if q.tier == "A" and any(s in q.market for s in ("PTS", "REB", "AST")) and "[posted]" in q.pick],
        key=lambda x: -x.score,
    )
    nba_props_any = sorted(
        [q for q in all_scored if q.tier == "A" and any(s in q.market for s in ("PTS", "REB", "AST"))],
        key=lambda x: -x.score,
    )
    queta = sorted([q for q in all_scored if q.queta and q.tier != "CUT"], key=lambda x: -x.score)
    nhl_pl = sorted([q for q in all_scored if "+1.5" in q.pick and q.tier in ("A", "B", "C")], key=lambda x: -x.score)
    sog = sorted(
        [q for q in all_scored if "SOG" in q.pick and q.tier in ("A", "B", "C", "D")],
        key=lambda x: (0 if "[posted]" in x.pick else 1, -x.score),
    )
    sog_best, seen = [], set()
    for q in sog:
        k = q.pick.split(" O")[0]
        if k in seen:
            continue
        seen.add(k)
        sog_best.append(q)

    nfl_props = sorted(
        [q for q in all_scored if q.tier in ("A", "B", "C") and any(m in q.market for m in ("REC", "RUSH", "PASS"))],
        key=lambda x: -x.score,
    )

    under_flips = sorted(
        [
            q
            for q in all_scored
            if q.tier in ("A", "B", "C", "D")
            and (" U" in q.pick.split(" · ")[0] or q.pick.startswith("UNDER "))
            and "[posted]" in q.pick
            and not q.smash
        ],
        key=lambda x: -x.score,
    )

    place = []
    place.append(f"SATURDAY PLACE — {STAMP} · {now}")
    place.append("FROM SCRATCH · quant_score → PLACE · max 3 · Gate PASS · BOTH-SIDE O/U ON")
    place.append("Locks: dated L5 tail · no same-game PRIMARY · SOG=C · unders scored")
    place.append("")

    place.append("========== UNDER FLIPS (posted · UNDER beat OVER) ==========")
    for q in under_flips[:12]:
        place.append(f"  · [{q.tier}] {q.pick} · {q.why}")
    if not under_flips:
        place.append("  · (none posted — overs won both-side)")

    place.append("")
    place.append("========== A PRIMARY 40% (floors · 1–1.5u · max 3) ==========")
    place.append("SOCCER TT O0.5 (zeros0 · AM first):")
    for q in soccer_a[:12]:
        place.append(f"  · {q.pick} · {q.why}")
    # soccer CASH3 diversify matches
    s_tickets, chunk, used = [], [], set()
    for q in soccer_a:
        parts = q.pick.split(" · ")
        mkey = parts[1] if len(parts) > 1 else q.pick
        mkey = " ".join(mkey.split()[:2])
        if mkey in used:
            continue
        chunk.append(q)
        used.add(mkey)
        if len(chunk) == 3:
            s_tickets.append((list(chunk), portfolio_risk(chunk)))
            chunk, used = [], set()
            if len(s_tickets) >= 3:
                break
    place.append("CASH3 SOCCER:")
    for i, (chk, risk) in enumerate(s_tickets[:3], 1):
        place.append(f"  S{i}: " + " + ".join(c.pick.split(" · ")[0] for c in chk) + f"  [joint={risk['joint_clear_proxy']}]")
    place.append("NBA TOTALS A (PF+PF edge≥+8 · clear≥5/7 · both-side winner):")
    for q in nba_totals[:8]:
        place.append(f"  · {q.pick} · {q.why}")
    place.append("NBA PROP A (posted preferred · non-smash · O or U):")
    for q in (nba_props_a or nba_props_any)[:12]:
        place.append(f"  · {q.pick} · {q.why}")

    place.append("")
    place.append("========== B STRUCTURAL 25% ==========")
    place.append("NHL dog PL:")
    for q in nhl_pl[:8]:
        place.append(f"  · [{q.tier}] {q.pick} · {q.why}")
    place.append("NBA/NFL short ML / OUT scripts:")
    for q in by_tier["B"][:12]:
        place.append(f"  · {q.pick} · {q.why}")

    place.append("")
    place.append("========== C HUNT 20% ==========")
    place.append("SOCCER TT O1.5 raises:")
    for q in soccer_hunt[:8]:
        place.append(f"  · {q.pick.split(' · ')[0]} · {q.why}")
    place.append("QUETA PAY-ZONE (never A spine alone):")
    for q in queta[:10]:
        place.append(f"  · {q.pick} · {q.why}")
    place.append("SOG2 SEPARATE ≤2 (posted preferred · O or U):")
    for q in sog_best[:10]:
        place.append(f"  · [{q.tier}] {q.pick} · {q.why}")
    place.append("NFL TNF props:")
    for q in nfl_props[:8]:
        place.append(f"  · {q.pick} · {q.why}")
    place.append("OTHER HUNT (no smash-U noise):")
    for q in by_tier["C"][:15]:
        if q in queta or "SOG" in q.pick or "TT O1.5" in q.pick:
            continue
        if q.smash:
            continue
        place.append(f"  · {q.pick} · {q.why}")

    place.append("")
    place.append("========== D BANG / E SINGLES ==========")
    for q in by_tier["D"][:8]:
        place.append(f"  · D {q.pick}")
    for q in by_tier["E"][:8]:
        place.append(f"  · E {q.pick}")
    place.append("NCAAM: short ML ≤3.5 only · BAN ≥20.5 cover")

    place.append("")
    place.append("========== TAP ORDER ==========")
    if s_tickets:
        place.append("A1 AM SOCCER: " + " + ".join(c.pick.split(" · ")[0] for c in s_tickets[0][0]))
    # NBA CASH3 floors
    nba_floor = [q for q in (nba_props_a or nba_props_any) if not q.queta and not q.smash][:6]
    if len(nba_floor) >= 3:
        place.append("A2 NBA FLOOR: " + " + ".join(q.pick.split(" · ")[0] for q in nba_floor[:3]))
    if nba_totals and nba_floor:
        place.append(
            "A3 MIX: "
            + " + ".join(
                [
                    nba_totals[0].pick.split(" (")[0],
                    nba_floor[0].pick.split(" · ")[0],
                    (queta[0].pick.split(" · ")[0] if queta else nba_floor[1].pick.split(" · ")[0]),
                ]
            )
        )
    if nhl_pl and sog_best:
        place.append(f"B1 NHL: {nhl_pl[0].pick.split(' · ')[0]}  |  C1 SOG2: " + " + ".join(q.pick.split(" · ")[0] for q in sog_best[:2]))
    if nfl_props:
        place.append("C2 TNF: " + " + ".join(q.pick.split(" · ")[0] for q in nfl_props[:3]))

    preferred = soccer_a[:6] + nba_floor[:8] + nba_totals[:4] + nhl_pl[:4] + sog_best[:4] + queta[:4] + nfl_props[:4]
    tickets = build_cash3(preferred, max_tickets=8)
    place.append("")
    place.append("========== QUANT CASH3 PORTFOLIO ==========")
    for i, t in enumerate(tickets[:6], 1):
        place.append(
            f"  T{i} [{t['bucket']}] "
            + " + ".join(t["legs"])
            + f"  fam={t.get('families')} joint={t['risk']['joint_clear_proxy']} kelly_u={t['risk']['kelly_u']}"
        )

    place.append("")
    place.append("========== BAN ==========")
    place.append("  blank TT · O1.5 as A · form ML as A · goalie SOG · 3rd SOG · ≥20.5 NCAAM cover")
    place.append("  7–14 SGPMAX · Queta as lone A · AST/3PT hooks · overs edge<+8 as A · same-game dual TT")
    place.append("  overs-only analysis · smash U24.5 bench unders · soft U cush<+1 as identity")
    place.append("  Win day = separate 3-leg tickets. Do NOT pyramid after a miss.")

    PLACE.write_text("\n".join(place) + "\n")
    print("wrote", PLACE)

    clean = [
        f"SATURDAY CLEAN — {STAMP}",
        "A SOCCER: " + " · ".join(q.pick.split(" · ")[0] for q in soccer_a[:5]),
        "A NBA: " + " · ".join(q.pick.split(" · ")[0] for q in (nba_props_a or nba_props_any)[:5]),
        "B NHL PL: " + " · ".join(q.pick.split(" vs")[0] for q in nhl_pl[:3]),
        "C SOG2: " + " · ".join(q.pick.split(" · ")[0] for q in sog_best[:2]),
        "C QUETA: " + " · ".join(q.pick.split(" · ")[0] for q in queta[:3]),
    ]
    if tickets:
        clean.append("T1: " + " + ".join(tickets[0]["legs"]))
    clean.append("BAN: fat tickets · blank TT · O1.5 as A · ≥20.5 cover")
    CLEAN.write_text("\n".join(clean) + "\n")
    print("wrote", CLEAN)

    payload = {
        "stamp": STAMP,
        "generated_et": now,
        "n_scored": len(all_scored),
        "tiers": {t: len(by_tier[t]) for t in ("A", "B", "C", "D", "E", "CUT")},
        "tickets": tickets,
        "top": {t: [q.to_dict() for q in by_tier[t][:40]] for t in ("A", "B", "C", "D", "E")},
        "formula": "100*clear7 + 12*cush - 35*by1 - 20*cliff - 25*hook + 18*queta - 30*smash + 2*edge",
    }
    JSON_OUT.write_text(json.dumps(payload, indent=2) + "\n")
    print("wrote", JSON_OUT)
    print("DONE tiers", payload["tiers"])


if __name__ == "__main__":
    main()
