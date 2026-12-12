#!/usr/bin/env python3
"""Wednesday 2026-12-09 — full slate quant run. No NBA/NFL. NHL + NCAAM + soccer.
Gate PASS required. Uses quant_score → PLACE A–E (max 3). Autopsy 12/08 locks on.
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

from quant_score import QuantResult, build_cash3, portfolio_risk, quant_score

ET = ZoneInfo("America/New_York")
STAMP = "20261209"
SHEETS = Path("/cursor/stores/self/betting/GATE_SHEETS_20261209.json")
POSTED = Path("/workspace/betting/posted-mains-20261209.json")
OUT = Path("/workspace/betting/WEDNESDAY-20261209.txt")
PLACE = Path("/workspace/betting/WEDNESDAY-PLACE-20261209.txt")
CLEAN = Path("/workspace/betting/WEDNESDAY-CLEAN-20261209.txt")
JSON_OUT = Path("/workspace/betting/WEDNESDAY-QUANT-20261209.json")
UA = {"User-Agent": "Mozilla/5.0"}

GOALIE_WORDS = (
    "Daccord", "Grubauer", "Husso", "Dostal", "Gibson", "Sorokin", "Shesterkin",
    "Saros", "Hellebuyck", "Vasilevskiy", "Markstrom", "Ullmark", "Swayman",
    "Skinner", "Fleury", "Kuemper", "Andersen", "Stolarz", "Rittich", "Wedgewood",
    "DeSmith", "Hill", "Thompson", "Oettinger", "Binnington", "Georgiev", "Wolf",
    "Ingram", "Pickard", "Quick", "Murray", "Samsonov", "Knight", "Bobrovsky",
    "Nedeljkovic", "Kahkonen", "Forsberg", "Comrie", "Reimer", "Martin",
)


def get(url: str, retries: int = 3):
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.load(r)
        except Exception as e:
            last = e
            time.sleep(0.4 * (i + 1))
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
        if not c:
            continue
        if not c.get("status", {}).get("type", {}).get("completed"):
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
    if not POSTED.exists():
        return []
    d = json.load(open(POSTED))
    # support list or dict-of-lists shapes
    if isinstance(d, list):
        return d
    out = []
    for k, v in d.items():
        if isinstance(v, list):
            out.extend(v)
        elif isinstance(v, dict) and "player" in v:
            out.append(v)
    return out


def soccer_board():
    leagues = [
        ("uefa.champions", "UCL"),
        ("uefa.europa", "UEL"),
        ("eng.2", "CHAMP"),
        ("esp.1", "LaLiga"),
        ("eng.1", "EPL"),
        ("usa.1", "MLS"),
    ]
    games = []
    scored: list[QuantResult] = []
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
                ga_rows = []
                for ev in d.get("events") or []:
                    comp = (ev.get("competitions") or [None])[0]
                    if not comp or not comp.get("status", {}).get("type", {}).get("completed"):
                        continue
                    me = next(x for x in comp["competitors"] if x["team"]["id"] == str(tid))
                    opp = next(x for x in comp["competitors"] if x["team"]["id"] != str(tid))
                    try:
                        s = me.get("score")
                        gf = float(s["value"] if isinstance(s, dict) else s)
                        so = opp.get("score")
                        ga = float(so["value"] if isinstance(so, dict) else so)
                    except Exception:
                        continue
                    rows.append(gf)
                    ga_rows.append(ga)
                return rows[-10:], ga_rows[-10:]

            a_gf, a_ga = gf_rows(away["team"]["id"])
            h_gf, h_ga = gf_rows(home["team"]["id"])
            plays = []
            for abbr, gfs, gas, side in (
                (away["team"]["abbreviation"], a_gf, a_ga, "away"),
                (home["team"]["abbreviation"], h_gf, h_ga, "home"),
            ):
                if len(gfs) < 5:
                    continue
                l5 = gfs[-5:]
                zeros_l5 = sum(1 for g in l5 if g == 0)
                for line in (0.5, 1.5):
                    # vals most-recent-first for scorer
                    vals = list(reversed(gfs))
                    q = quant_score(
                        pick=f"{abbr} TT O{line}",
                        market=f"TT O{line}",
                        line=line,
                        vals=vals,
                        season=vals,
                        is_soccer_tt=True,
                        zeros_l5=zeros_l5,
                        force_hunt=(line > 0.5),
                    )
                    q.pick = f"{abbr} TT O{line} · {label} {away['team']['abbreviation']}@{home['team']['abbreviation']} {tip(e['date'])}"
                    scored.append(q)
                    if q.tier != "CUT":
                        plays.append(
                            {
                                "pick": f"{abbr} TT O{line}",
                                "tag": q.tier,
                                "score": q.score,
                                "why": q.why + f" L5={l5}",
                                "zeros": zeros_l5,
                            }
                        )
            # goal env / OU edge
            ou = odds.get("overUnder")
            edge = None
            if ou is not None and a_gf and h_gf:
                sum_l5 = mean(a_gf[-5:]) + mean(h_gf[-5:])
                edge = sum_l5 - float(ou)
                q_ou = quant_score(
                    pick=f"OVER {ou} · {label} {away['team']['abbreviation']}@{home['team']['abbreviation']}",
                    market="OVER",
                    line=float(ou),
                    vals=[mean(a_gf[-5:]) + mean(h_gf[-5:])] * 7,  # proxy window
                    edge=edge,
                    force_hunt=(edge < 8),
                )
                # weaken proxy clears — totals need real PF; mark hunt/lean only
                if edge >= 1.5:
                    q_ou.tier = "C" if edge < 8 else "C"
                    q_ou.unit = 0.35 if edge < 8 else 0.5
                    scored.append(q_ou)
            games.append(
                {
                    "league": label,
                    "game": f"{away['team']['abbreviation']} @ {home['team']['abbreviation']}",
                    "names": f"{away['team']['displayName']} @ {home['team']['displayName']}",
                    "tip": tip(e["date"]),
                    "state": state,
                    "detail": detail,
                    "details": odds.get("details") or "",
                    "ou": ou,
                    "edge": round(edge, 2) if edge is not None else None,
                    "plays": plays,
                    "a_l5": a_gf[-5:] if a_gf else [],
                    "h_l5": h_gf[-5:] if h_gf else [],
                }
            )
    return games, scored


def nhl_board(sheets: dict, posted: list):
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates={STAMP}")
    # index posted SOG by (fuzzy name)
    posted_sog = {}
    for p in posted:
        if str(p.get("sport", "")).lower() != "nhl":
            continue
        stat = str(p.get("stat") or p.get("market") or p.get("stat_slug") or "").upper()
        if stat not in ("SOG", "SHOTS-ON-GOAL", "SHOTS") and "SHOT" not in stat:
            continue
        nm = p.get("player") or p.get("name")
        ln = p.get("line") if p.get("line") is not None else p.get("point")
        if nm and ln is not None:
            posted_sog[nm.lower()] = float(ln)

    games = []
    scored: list[QuantResult] = []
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

        # sides / dog PL / form ML
        away_ml = home_ml = None
        try:
            o = get(
                f"https://sports.core.api.espn.com/v2/sports/hockey/leagues/nhl/events/{e['id']}/competitions/{e['id']}/odds"
            )["items"][0]
            away_ml = (o.get("awayTeamOdds") or {}).get("moneyLine")
            home_ml = (o.get("homeTeamOdds") or {}).get("moneyLine")
        except Exception as ex:
            plays.append({"pick": details or "odds n/a", "tag": "LEAN", "score": 0, "why": str(ex)[:60]})
        # chalk ≤ -198 counts (DAL -198 tonight)
        for dog_abbr, chalk_ml, chalk_abbr, dog_tid in (
            (aa, home_ml, ha, away["team"]["id"]),
            (ha, away_ml, aa, home["team"]["id"]),
        ):
            if chalk_ml is None or chalk_ml > -198:
                continue
            form = team_form("hockey/nhl", dog_tid, 10)
            cover_proxy = [1.0 if (r["w"] or r["diff"] >= -1) else 0.0 for r in form]
            covers = int(sum(cover_proxy[-10:]))
            q = quant_score(
                pick=f"{dog_abbr} +1.5 vs {chalk_abbr} (chalk {chalk_ml})",
                market="PL +1.5",
                line=0.5,
                vals=(cover_proxy[::-1] or [1, 1, 1, 0, 1, 1, 0]),
                structural=True,
                force_hunt=(covers < 6),
            )
            if covers >= 6 and q.tier in ("C", "D", "E", "CUT"):
                q.tier, q.unit = "B", 0.85
            elif covers == 5 and q.tier in ("D", "E", "CUT"):
                q.tier, q.unit = "C", 0.5  # RISK dog PL
            scored.append(q)
            plays.append(
                {
                    "pick": q.pick,
                    "tag": q.tier,
                    "score": q.score,
                    "why": q.why + f" cover+1.5~{covers}/10",
                }
            )
        for abbr, ml, tid in (
            (aa, away_ml, away["team"]["id"]),
            (ha, home_ml, home["team"]["id"]),
        ):
            if ml is None or ml > -120 or ml < -280:
                continue
            form = team_form("hockey/nhl", tid, 10)
            w = sum(1 for r in form if r["w"])
            if w >= 7:
                q = quant_score(
                    pick=f"{abbr} form ML ({ml}) W{w}/10",
                    market="form ML",
                    line=0.5,
                    vals=[1.0 if r["w"] else 0.0 for r in form][::-1],
                    force_hunt=True,
                )
                scored.append(q)
                plays.append({"pick": q.pick, "tag": q.tier, "score": q.score, "why": q.why})

        # OU PF+PF style: L10 GF+GA
        try:
            a_form = team_form("hockey/nhl", away["team"]["id"], 10)
            h_form = team_form("hockey/nhl", home["team"]["id"], 10)
            if ou is not None and a_form and h_form:
                pfpf = mean(r["pf"] for r in a_form) + mean(r["pf"] for r in h_form)
                edge = pfpf - float(ou)
                q = quant_score(
                    pick=f"{'OVER' if edge >= 0 else 'UNDER'} {ou} · {aa}@{ha} (PF+PF={pfpf:.1f} edge{edge:+.1f})",
                    market="OVER" if edge >= 0 else "UNDER",
                    line=float(ou),
                    vals=[pfpf] * 7,
                    edge=edge if edge >= 0 else -edge,
                    force_hunt=(abs(edge) < 8),
                )
                # NHL totals rarely +8 — keep as C/E
                if abs(edge) >= 0.8:
                    scored.append(q)
                    plays.append({"pick": q.pick, "tag": q.tier, "score": q.score, "why": q.why})
        except Exception:
            pass

        # SOG — every skater on both teams, no skips
        sog_rows = []
        for name, s in sheets.items():
            if s.get("sport") != "nhl" or s.get("team") not in (aa, ha):
                continue
            if any(g.lower() in name.lower() for g in GOALIE_WORDS):
                continue
            rows = s.get("rows") or []
            vals = [fnum(r.get("shots")) for r in rows if r.get("shots") is not None]
            vals = [v for v in vals if v is not None]
            if len(vals) < 5:
                continue
            # posted line preferred
            posted_line = posted_sog.get(name.lower())
            lines = []
            if posted_line is not None:
                lines.append(posted_line)
            for L in (1.5, 2.5, 3.5):
                if posted_line is None or abs(L - posted_line) > 0.01:
                    lines.append(L)
            for line in lines:
                is_posted = posted_line is not None and abs(line - posted_line) < 0.01
                q = quant_score(
                    pick=f"{name} ({s['team']}) O{line} SOG"
                    + (" [posted]" if is_posted else ""),
                    market="SOG",
                    line=line,
                    vals=vals,
                    season=vals,
                    # O1.5 soft default = hunt; posted pay-zone can still be C/A via score
                    force_hunt=(line <= 1.5 and not is_posted)
                    or (is_posted and line >= 2.5 and sum(v > line for v in vals[:7]) < 6),
                )
                # goalie SF cut already handled; smash O1.5 with huge cush = skip A (handled)
                if mean(vals[:7]) >= 12:
                    q.tier = "CUT"
                    q.why += " goalieSF"
                scored.append(q)
                sog_rows.append(q)

        # best per player (highest score non-CUT, prefer posted)
        best = {}
        for q in sorted(sog_rows, key=lambda x: -x.score):
            key = q.pick.split(" O")[0]
            if key not in best and q.tier != "CUT":
                best[key] = q
        games.append(
            {
                "game": f"{aa} @ {ha}",
                "names": f"{away['team']['displayName']} @ {home['team']['displayName']}",
                "tip": tip(e["date"]),
                "state": state,
                "detail": detail,
                "details": details,
                "ou": ou,
                "plays": plays,
                "sog_top": [
                    {"pick": q.pick, "tier": q.tier, "score": q.score, "why": q.why, "vals": q.vals_l7}
                    for q in sorted(best.values(), key=lambda x: -x.score)[:12]
                ],
            }
        )
    return games, scored


def ncaam_board(sheets: dict):
    sb = get(
        f"https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates={STAMP}&groups=50&limit=300"
    )
    games = []
    scored: list[QuantResult] = []
    STAT_LINES = {
        "PTS": [9.5, 12.5, 14.5, 16.5, 18.5, 20.5],
        "REB": [4.5, 5.5, 6.5, 7.5, 8.5],
        "AST": [2.5, 3.5, 4.5, 5.5],
        "3PT": [1.5, 2.5],
    }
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

        # form + spread
        a_form = team_form("basketball/mens-college-basketball", away["team"]["id"], 10)
        h_form = team_form("basketball/mens-college-basketball", home["team"]["id"], 10)
        a_w = sum(1 for r in a_form if r["w"])
        h_w = sum(1 for r in h_form if r["w"])
        line = None
        fav = None
        if details:
            try:
                parts = details.split()
                fav, line = parts[0], abs(float(parts[1]))
            except Exception:
                pass

        # PF+PF totals
        if ou is not None and a_form and h_form:
            pfpf = mean(r["pf"] for r in a_form) + mean(r["pf"] for r in h_form)
            edge = pfpf - float(ou)
            side = "OVER" if edge >= 0 else "UNDER"
            q = quant_score(
                pick=f"{side} {ou} · {aa}@{ha} (PF+PF={pfpf:.1f} edge{edge:+.1f})",
                market=side,
                line=float(ou),
                vals=[1.0 if (r["pf"] + (mean(x["pf"] for x in h_form) if False else 0)) else 1 for r in a_form][:7]
                or [pfpf] * 7,
                edge=abs(edge) if side == "UNDER" else edge,
                force_hunt=(abs(edge) < 8),
            )
            # replace vals with synthetic clears based on combined scoring vs ou
            combo = []
            # use each team's last games vs ou/2 as weak proxy — better: use pfpf series
            for i in range(min(7, len(a_form), len(h_form))):
                combo.append(a_form[-(i + 1)]["pf"] + h_form[-(i + 1)]["pf"])
            if len(combo) >= 5:
                q = quant_score(
                    pick=f"{side} {ou} · {aa}@{ha} (PF+PF={pfpf:.1f} edge{edge:+.1f})",
                    market=side,
                    line=float(ou),
                    vals=combo,
                    edge=edge if side == "OVER" else -edge,
                    force_hunt=(abs(edge) < 8),
                )
            scored.append(q)
            plays.append({"pick": q.pick, "tag": q.tier, "score": q.score, "why": q.why})

        # short ML / BAN big cover
        if line is not None:
            if line >= 20.5:
                plays.append({"pick": f"BAN {fav} -{line} cover", "tag": "CUT", "score": 0, "why": "≥20.5 cover ban"})
            elif line <= 3.5:
                # short chalk / dog fight — ML only
                chalk = fav
                form = h_form if chalk == ha else a_form
                w = sum(1 for r in form if r["w"])
                q = quant_score(
                    pick=f"{chalk} ML (spread -{line}) W{w}/10 · {aa}@{ha}",
                    market="ML",
                    line=0.5,
                    vals=[1.0 if r["w"] else 0.0 for r in form][::-1] or [1, 1, 0, 1, 1, 1, 0],
                    force_hunt=(w < 7),
                    structural=(w >= 7 and line <= 3.5),
                )
                scored.append(q)
                plays.append({"pick": q.pick, "tag": q.tier, "score": q.score, "why": q.why})
            elif 3.5 < line <= 10.5:
                chalk = fav
                form = h_form if chalk == ha else a_form
                w = sum(1 for r in form if r["w"])
                q = quant_score(
                    pick=f"{chalk} ML over cover -{line} · {aa}@{ha} W{w}/10",
                    market="ML",
                    line=0.5,
                    vals=[1.0 if r["w"] else 0.0 for r in form][::-1] or [1, 1, 0, 1, 1, 1, 0],
                    force_hunt=True,
                )
                scored.append(q)
                plays.append({"pick": q.pick, "tag": q.tier, "score": q.score, "why": q.why})

        # props — every sheet player on these teams, no skips
        prop_best = []
        for name, s in sheets.items():
            if s.get("sport") != "ncaam" or s.get("team") not in (aa, ha):
                continue
            rows = s.get("rows") or []
            parsed = []
            for r in rows:
                th = r.get("threePointFieldGoalsMade-threePointFieldGoalsAttempted")
                parsed.append(
                    {
                        "min": fnum(r.get("minutes")),
                        "PTS": fnum(r.get("points")),
                        "REB": fnum(r.get("totalRebounds")),
                        "AST": fnum(r.get("assists")),
                        "3PT": fnum(th),
                    }
                )
            parsed = [p for p in parsed if p.get("min") is not None]
            if len(parsed) < 5:
                continue
            mins = [p["min"] for p in parsed]
            if mean(mins[:7]) < 18:
                continue
            for stat, lines in STAT_LINES.items():
                vals = [p[stat] for p in parsed if p.get(stat) is not None]
                if len(vals) < 5:
                    continue
                for line in lines:
                    q = quant_score(
                        pick=f"{name} ({s['team']}) O{line} {stat} · {aa}@{ha}",
                        market=stat,
                        line=line,
                        vals=vals,
                        season=vals,
                        minutes=mins,
                    )
                    scored.append(q)
                    if q.tier in ("A", "B", "C", "D") and q.score >= 62:
                        prop_best.append(q)
        prop_best.sort(key=lambda x: -x.score)
        # dedupe player+stat keep best line
        seen = set()
        top_props = []
        for q in prop_best:
            key = (q.pick.split(" O")[0], q.market)
            if key in seen:
                continue
            seen.add(key)
            top_props.append(q)
            if len(top_props) >= 8:
                break

        games.append(
            {
                "game": f"{aa} @ {ha}",
                "tip": tip(e["date"]),
                "state": state,
                "details": details,
                "ou": ou,
                "form": f"away W{a_w}/10 home W{h_w}/10",
                "plays": plays,
                "props": [
                    {"pick": q.pick, "tier": q.tier, "score": q.score, "why": q.why, "vals": q.vals_l7}
                    for q in top_props
                ],
            }
        )
    return games, scored


def main():
    assert SHEETS.exists(), f"missing {SHEETS}"
    sheets = json.load(open(SHEETS))
    pj = json.load(open(POSTED)) if POSTED.exists() else {}
    if isinstance(pj, dict) and "rows" in pj:
        posted = pj["rows"]
    elif isinstance(pj, dict) and "mains" in pj:
        posted = pj["mains"]
    elif isinstance(pj, list):
        posted = pj
    else:
        posted = load_posted() if isinstance(load_posted(), list) else []

    now = datetime.now(ET).strftime("%-I:%M %p ET")
    print(f"WEDNESDAY QUANT START {now} · sheets={len(sheets)} · posted={len(posted)}")

    soccer_games, soccer_scored = soccer_board()
    print(f"soccer games={len(soccer_games)} scored={len(soccer_scored)}")
    nhl_games, nhl_scored = nhl_board(sheets, posted)
    print(f"nhl games={len(nhl_games)} scored={len(nhl_scored)}")
    ncaam_games, ncaam_scored = ncaam_board(sheets)
    print(f"ncaam games={len(ncaam_games)} scored={len(ncaam_scored)}")

    all_scored = soccer_scored + nhl_scored + ncaam_scored
    by_tier = defaultdict(list)
    for q in all_scored:
        by_tier[q.tier].append(q)

    for t in ("A", "B", "C", "D", "E", "CUT"):
        by_tier[t].sort(key=lambda x: -x.score)

    tickets = build_cash3(
        [q for q in all_scored if q.tier in ("A", "B", "C")],
        max_tickets=8,
    )

    # ---------- BOARD TEXT ----------
    lines = []
    lines.append(f"WEDNESDAY FULL QUANT — {STAMP} · {now}")
    lines.append("Gate PASS · no NBA/NFL slate · NHL 3 + NCAAM 54 + soccer (UCL/CHAMP/LaLiga)")
    lines.append("Algorithm: quant_score = 100*clear7 + 12*cush − 35*by1 − 20*cliff − 25*hook + 18*queta − 30*smash + 2*edge")
    lines.append("Locks: max 3 legs · soccer A=TT O0.5 zeros0 · overs need edge≥+8 for A · Queta/by-1 → C not A · PTS>A+R")
    lines.append("")
    lines.append(f"SCORED {len(all_scored)} candidates · A={len(by_tier['A'])} B={len(by_tier['B'])} C={len(by_tier['C'])} D={len(by_tier['D'])} E={len(by_tier['E'])} CUT={len(by_tier['CUT'])}")
    lines.append("")

    lines.append("=" * 72)
    lines.append("SOCCER — TT floors first (PRIMARY = zerosL5=0 O0.5 only)")
    lines.append("=" * 72)
    for g in soccer_games:
        lines.append(f"\n{g['tip']} {g['league']} {g['names']} ({g['game']}) · {g['state']}")
        lines.append(f"  odds: {g['details']} O/U {g['ou']} · L5-sum edge {g['edge']}")
        lines.append(f"  A L5 GF {g['a_l5']} · H L5 GF {g['h_l5']}")
        if not g["plays"]:
            lines.append("  (no TT clears)")
        for p in sorted(g["plays"], key=lambda x: -x.get("score", 0)):
            lines.append(f"  [{p['tag']} sc={p['score']:.0f}] {p['pick']} · {p['why']}")

    lines.append("\n" + "=" * 72)
    lines.append("NHL — dog PL + SOG (posted line when available) · every skater scored")
    lines.append("=" * 72)
    for g in nhl_games:
        lines.append(f"\n{g['tip']} {g['names']} ({g['game']}) · {g['details']} O/U{g['ou']} · {g['state']}")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']} sc={p.get('score', 0):.0f}] {p['pick']} · {p['why']}")
        lines.append("  SOG TOP:")
        for s in g["sog_top"]:
            lines.append(f"    [{s['tier']} sc={s['score']:.0f}] {s['pick']} · {s['why']} · L7={s['vals']}")

    lines.append("\n" + "=" * 72)
    lines.append("NCAAM — PF+PF totals · short ML · props (no skips on sheeted players)")
    lines.append("=" * 72)
    # only print games with something actionable or first 20 + any with A/C props
    ranked_g = sorted(
        ncaam_games,
        key=lambda g: -(max([0] + [p.get("score", 0) for p in g["plays"] + g["props"]])),
    )
    for g in ranked_g:
        if not g["plays"] and not g["props"]:
            continue
        lines.append(f"\n{g['tip']} {g['game']} · {g['details']} O/U{g['ou']} · {g['form']} · {g['state']}")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']} sc={p.get('score', 0):.0f}] {p['pick']} · {p['why']}")
        for s in g["props"][:6]:
            lines.append(f"  [{s['tier']} sc={s['score']:.0f}] {s['pick']} · {s['why']} · L7={s['vals']}")

    lines.append("\n" + "=" * 72)
    lines.append("TOP QUANT A / B / C (global)")
    lines.append("=" * 72)
    for tier in ("A", "B", "C"):
        lines.append(f"\n--- {tier} ---")
        for q in by_tier[tier][:25]:
            lines.append(f"  [{q.score:.0f} u={q.unit}] {q.pick} · {q.why}")

    OUT.write_text("\n".join(lines) + "\n")
    print("wrote", OUT)

    # ---------- PLACE ----------
    place = []
    place.append(f"WEDNESDAY PLACE — {STAMP} · {now}")
    place.append("quant_score → PLACE · max 3 A/B/C · autopsy 12/08 locks ON")
    place.append("Slate: NO NBA · NHL 3 · NCAAM 54 · UCL/CHAMP/LaLiga")
    place.append("")

    soccer_a = sorted(
        [q for q in all_scored if "TT O0.5" in q.pick and q.tier == "A" and "zL5=0" in q.why],
        key=lambda x: -x.score,
    )
    ncaam_ou_a = sorted(
        [
            q
            for q in all_scored
            if q.tier == "A"
            and ("OVER" in q.pick or "UNDER" in q.pick)
            and "TT O" not in q.pick  # exclude soccer TT (not team names like PITT)
        ],
        key=lambda x: -x.score,
    )
    prop_a = sorted(
        [q for q in all_scored if q.tier == "A" and any(s in q.market for s in ("PTS", "REB", "AST"))],
        key=lambda x: -x.score,
    )
    b_pool = by_tier["B"]
    nhl_pl = sorted(
        [q for q in all_scored if "+1.5" in q.pick and q.tier in ("A", "B", "C")],
        key=lambda x: -x.score,
    )
    queta = sorted([q for q in all_scored if q.queta and q.tier != "CUT"], key=lambda x: -x.score)
    # prefer posted-line SOG (match posted mains) then score
    posted_names = {str(p.get("player", "")).lower() for p in posted if str(p.get("stat", "")).upper() == "SOG"}
    sog_all = sorted(
        [q for q in all_scored if "SOG" in q.pick and q.tier in ("A", "B", "C", "D")],
        key=lambda x: (
            0 if "[posted]" in x.pick else 1,
            0 if any(n and n in x.pick.lower() for n in posted_names) else 1,
            -x.score,
        ),
    )
    # dedupe player keep best
    sog_best = []
    seen_sog = set()
    for q in sog_all:
        key = q.pick.split(" O")[0]
        if key in seen_sog:
            continue
        seen_sog.add(key)
        sog_best.append(q)

    place.append("========== A PRIMARY 40% (floors · 1–1.5u · max 3) ==========")
    place.append("SOCCER TT O0.5 (zeros0 only — cleanest ≠ loudest):")
    for q in soccer_a[:12]:
        place.append(f"  · {q.pick} · {q.why}")
    place.append("NCAAM TOTALS A (PF+PF edge ≥+8 AND clear ≥5/7):")
    for q in ncaam_ou_a[:8]:
        place.append(f"  · {q.pick} · {q.why}")
    place.append("NCAAM PROP A (non-smash floors):")
    for q in prop_a[:8]:
        place.append(f"  · {q.pick} · {q.why}")

    # soccer CASH3 — prefer different matches
    s_tickets = []
    used_match = set()
    chunk: list = []
    for q in soccer_a:
        # match key = part after first ·
        parts = q.pick.split(" · ")
        match = parts[1] if len(parts) > 1 else q.pick
        # strip tip time variance — use league+fixture token
        mkey = " ".join(match.split()[:2]) if match else q.pick
        if mkey in used_match and chunk:
            # allow only one TT per match on a ticket
            continue
        chunk.append(q)
        used_match.add(mkey)
        if len(chunk) == 3:
            s_tickets.append((chunk, portfolio_risk(chunk)))
            chunk = []
            used_match = set()
            if len(s_tickets) >= 3:
                break
    if chunk and len(chunk) >= 2 and len(s_tickets) < 3:
        s_tickets.append((chunk, portfolio_risk(chunk)))
    place.append("CASH3 SOCCER (separate matches):")
    if not s_tickets:
        place.append("  (thin zeros0 board — take best 2–3 TT O0.5 as singles / MIX)")
    for i, (chk, risk) in enumerate(s_tickets[:3], 1):
        place.append(
            f"  S{i}: "
            + " + ".join(c.pick.split(" · ")[0] for c in chk)
            + f"  [joint={risk['joint_clear_proxy']} kelly_u={risk['kelly_u']}]"
        )

    place.append("")
    place.append("========== B STRUCTURAL 25% (dog PL / short ML · 0.75–1u) ==========")
    for q in b_pool[:10]:
        place.append(f"  · {q.pick} · {q.why}")
    place.append("NHL dog PL board:")
    for q in nhl_pl[:6]:
        place.append(f"  · [{q.tier}] {q.pick} · {q.why}")

    place.append("")
    place.append("========== C HUNT 20% (Queta/by-1 · climbs · SOG2 · 0.5u) ==========")
    place.append("QUETA PAY-ZONE (cush +2–3.5 · ≥6/7 · NEVER A spine alone):")
    for q in queta[:8]:
        place.append(f"  · {q.pick} · {q.why}")
    place.append("SOG2 SEPARATE ≤2 (posted line preferred · no goalie · no 3rd):")
    for q in sog_best[:8]:
        place.append(f"  · [{q.tier}] {q.pick} · {q.why}")
    place.append("OTHER HUNT (edge<+8 overs / smash props):")
    other_c = [
        q
        for q in by_tier["C"]
        if not q.queta and "SOG" not in q.pick and "+1.5" not in q.pick
    ][:12]
    for q in other_c:
        place.append(f"  · {q.pick} · {q.why}")

    place.append("")
    place.append("========== D BANG 10% ==========")
    for q in by_tier["D"][:10]:
        place.append(f"  · {q.pick} · {q.why}")

    place.append("")
    place.append("========== E SINGLES 5% ==========")
    for q in by_tier["E"][:10]:
        place.append(f"  · {q.pick} · {q.why}")
    place.append("NCAAM: short MLs ≤3.5 only · BAN ≥20.5 cover")

    # Preferred taps — soccer first, then MIX, then NHL PL, SOG2
    place.append("")
    place.append("========== TAP ORDER (do these) ==========")
    if s_tickets:
        place.append("A1 SOCCER: " + " + ".join(c.pick.split(" · ")[0] for c in s_tickets[0][0]))
    if nhl_pl:
        best_pl = nhl_pl[0]
        mix_legs = []
        if soccer_a:
            mix_legs.append(soccer_a[0].pick.split(" · ")[0])
        mix_legs.append(best_pl.pick.split(" vs")[0].strip() if " vs" in best_pl.pick else best_pl.pick)
        if ncaam_ou_a:
            mix_legs.append(ncaam_ou_a[0].pick.split(" (")[0])
        place.append("A2 MIX3: " + " + ".join(mix_legs[:3]))
    if len(nhl_pl) >= 1 and sog_best:
        place.append(
            f"B1 NHL: {nhl_pl[0].pick.split(' · ')[0]}  |  C1 SOG2: "
            + " + ".join(q.pick.split(" · ")[0] for q in sog_best[:2])
        )
    if ncaam_ou_a and prop_a:
        place.append(
            "C2 NCAAM: "
            + " + ".join(
                [
                    ncaam_ou_a[0].pick.split(" (")[0],
                    prop_a[0].pick.split(" · ")[0],
                    (queta[0].pick.split(" · ")[0] if queta else prop_a[1].pick.split(" · ")[0]),
                ]
            )
        )

    place.append("")
    place.append("========== QUANT CASH3 PORTFOLIO (max 3 · diversified families) ==========")
    # rebuild tickets preferring soccer + nhl + ncaam mix
    preferred_pool = soccer_a[:6] + nhl_pl[:3] + ncaam_ou_a[:6] + prop_a[:6] + sog_best[:4] + queta[:4]
    tickets2 = build_cash3(preferred_pool, max_tickets=6)
    use_tickets = tickets2 or tickets
    for i, t in enumerate(use_tickets[:6], 1):
        place.append(
            f"  T{i} [{t['bucket']}] "
            + " + ".join(t["legs"])
            + f"  fam={t.get('families')} joint={t['risk']['joint_clear_proxy']} kelly_u={t['risk']['kelly_u']}"
        )

    place.append("")
    place.append("========== BAN ==========")
    place.append("  blank TT on PRIMARY · TT O1.5 as A · form ML as A · goalie SOG · 3rd SOG")
    place.append("  ≥20.5 NCAAM cover · 7–14 SGPMAX · Queta-shape as lone A spine · AST hooks")
    place.append("  overs with PF+PF edge <+8 as A · Castle-class A+R over PTS")

    place.append("")
    place.append("========== IF LOW UNITS — FIRE MANY ==========")
    place.append("  Separate: soccer S1 · NHL PL · SOG2 · NCAAM short ML · Queta C singles")
    place.append("  Win the day = A or B cashes. Do NOT pyramid after a miss.")

    PLACE.write_text("\n".join(place) + "\n")
    print("wrote", PLACE)

    clean = []
    clean.append(f"WEDNESDAY CLEAN — {STAMP}")
    clean.append("A SOCCER: " + " · ".join(q.pick.split(" · ")[0] for q in soccer_a[:5]))
    clean.append("B NHL PL: " + " · ".join(q.pick.split(" vs")[0] for q in nhl_pl[:3]))
    clean.append("C SOG2: " + " · ".join(q.pick.split(" · ")[0] for q in sog_best[:2]))
    clean.append("C QUETA: " + " · ".join(q.pick.split(" · ")[0] for q in (queta[:3] or [])))
    if use_tickets:
        clean.append("T1: " + " + ".join(use_tickets[0]["legs"]))
    clean.append("BAN: fat tickets · blank TT · O1.5 as A · ≥20.5 cover")
    CLEAN.write_text("\n".join(clean) + "\n")
    print("wrote", CLEAN)

    payload = {
        "stamp": STAMP,
        "generated_et": now,
        "n_scored": len(all_scored),
        "tiers": {t: len(by_tier[t]) for t in ("A", "B", "C", "D", "E", "CUT")},
        "tickets": use_tickets,
        "top": {
            t: [q.to_dict() for q in by_tier[t][:30]] for t in ("A", "B", "C", "D", "E")
        },
        "formula": "100*clear7 + 12*cush - 35*by1 - 20*cliff - 25*hook + 18*queta - 30*smash + 2*edge",
    }
    JSON_OUT.write_text(json.dumps(payload, indent=2) + "\n")
    print("wrote", JSON_OUT)
    print("DONE tiers", dict(payload["tiers"]))


if __name__ == "__main__":
    main()
