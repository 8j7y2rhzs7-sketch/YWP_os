#!/usr/bin/env python3
"""Saturday 2026-12-05 thorough all-sports board — no skips."""

from __future__ import annotations

import json
import re
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

OUT = Path(__file__).resolve().parent
ET = ZoneInfo("America/New_York")
UA = {"User-Agent": "Mozilla/5.0 ywp-saturday/20261205"}
STAMP = "20261205"
SHEETS = Path("/cursor/stores/self/betting/GATE_SHEETS_20261205.json")


def get(url: str):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=50) as r:
        return json.loads(r.read().decode())


def tip(iso: str) -> str:
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(ET)
    return dt.strftime("%I:%M %p ET").lstrip("0")


def score_of(x) -> float:
    s = x.get("score")
    if isinstance(s, dict):
        return float(s.get("value") or s.get("displayValue") or 0)
    try:
        return float(s or 0)
    except Exception:
        return 0.0


def team_form(path: str, tid: str, n: int = 10) -> list[dict]:
    d = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/teams/{tid}/schedule")
    done = []
    for e in d.get("events") or []:
        c = (e.get("competitions") or [None])[0]
        if not c:
            continue
        if not (c.get("status") or {}).get("type", {}).get("completed"):
            continue
        me = next(x for x in c["competitors"] if x["team"]["id"] == str(tid))
        opp = next(x for x in c["competitors"] if x["team"]["id"] != str(tid))
        pf, pa = score_of(me), score_of(opp)
        done.append(
            {
                "pf": pf,
                "pa": pa,
                "m": pf - pa,
                "w": pf > pa,
                "d": pf == pa,
                "total": pf + pa,
                "home": me.get("homeAway") == "home",
            }
        )
    return done[-n:]


def parse_fav(details):
    if not details:
        return None, None
    m = re.match(r"(\S+)\s+([+-]?\d+(?:\.\d+)?)", str(details).strip())
    if not m:
        return None, None
    return m.group(1), float(m.group(2))


def close_ml(odds, side):
    ml = odds.get("moneyline") or {}
    return ((ml.get(side) or {}).get("close") or {}).get("odds")


def predictor(path: str, eid: str):
    try:
        sm = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/summary?event={eid}")
        pred = sm.get("predictor") or {}
        h = float((pred.get("homeTeam") or {}).get("gameProjection") or 0)
        a = float((pred.get("awayTeam") or {}).get("gameProjection") or 0)
        return h, a, sm
    except Exception:
        return 0.0, 0.0, {}


def load_sheets():
    if not SHEETS.exists():
        return {}
    return json.loads(SHEETS.read_text())


def prop_floors(sheets, sport, teams, stat_map, exclude_names=None):
    exclude_names = exclude_names or set()
    by = defaultdict(list)
    for name, s in sheets.items():
        if s.get("sport") != sport:
            continue
        if name in exclude_names:
            continue
        by[s.get("team")].append((name, s))
    out = []
    for t in teams:
        for name, s in by.get(t) or []:
            rows = (s.get("rows") or [])[:10]
            for kind, key, lines in stat_map:
                vals = []
                for row in rows:
                    v = row.get(key)
                    if v is None:
                        continue
                    try:
                        vals.append(float(str(v).split("-")[0]))
                    except Exception:
                        continue
                if len(vals) < 5:
                    continue
                sample = vals[:7] if len(vals) >= 7 else vals
                n = len(sample)
                for line in lines:
                    hits = sum(1 for v in sample if v > line)
                    if hits >= 6 and hits / n >= 0.85:
                        out.append(
                            {
                                "player": name,
                                "team": t,
                                "stat": kind,
                                "line": line,
                                "hits": f"{hits}/{n}",
                                "l": sample,
                                "miss": [v for v in sample if v <= line],
                                "tag": "KEEP" if hits == n else "RISK-KEEP",
                                "aid": s.get("athlete_id"),
                            }
                        )
    best = {}
    for p in sorted(out, key=lambda x: (0 if x["tag"] == "KEEP" else 1, -x["line"] if x["stat"] != "SOG" else x["line"])):
        # prefer highest KEEP line for counting stats
        k = (p["player"], p["stat"])
        if k not in best:
            best[k] = p
        elif p["tag"] == "KEEP" and best[k]["tag"] != "KEEP":
            best[k] = p
        elif p["tag"] == best[k]["tag"] and p["line"] > best[k]["line"] and p["stat"] != "SOG":
            best[k] = p
        elif p["tag"] == best[k]["tag"] and p["stat"] == "SOG" and p["line"] < best[k]["line"]:
            best[k] = p
    return list(best.values())


def soccer_league(league_id: str, label: str):
    path = f"soccer/{league_id}"
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={STAMP}")
    games = []
    for e in sb.get("events") or []:
        if e["status"]["type"].get("state") not in ("pre", "in"):
            # still grade if post later; for AM board only pre/in
            if e["status"]["type"].get("state") != "post":
                continue
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odds = (c.get("odds") or [None])[0] or {}
        a, h = away["team"], home["team"]
        state = e["status"]["type"].get("state")

        def gf_rows(tid):
            d = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/teams/{tid}/schedule")
            rows = []
            for ev in d.get("events") or []:
                comp = (ev.get("competitions") or [None])[0]
                if not comp or not (comp.get("status") or {}).get("type", {}).get("completed"):
                    continue
                me = next(x for x in comp["competitors"] if x["team"]["id"] == str(tid))
                rows.append({"gf": score_of(me), "w": score_of(me) > score_of(next(x for x in comp["competitors"] if x["team"]["id"] != str(tid))), "d": score_of(me) == score_of(next(x for x in comp["competitors"] if x["team"]["id"] != str(tid)))})
            return rows[-10:]

        a_rows, h_rows = gf_rows(a["id"]), gf_rows(h["id"])
        a_gf = [int(r["gf"]) for r in a_rows]
        h_gf = [int(r["gf"]) for r in h_rows]
        plays = []
        for abbr, gfs in ((a["abbreviation"], a_gf), (h["abbreviation"], h_gf)):
            if not gfs:
                continue
            n = len(gfs)
            tt05 = sum(1 for g in gfs if g >= 1)
            tt15 = sum(1 for g in gfs if g >= 2)
            if tt05 >= 8:
                l5 = gfs[-5:]
                zeros_l5 = sum(1 for g in l5 if g == 0)
                zeros_l10 = sum(1 for g in gfs if g == 0)
                # Locked 2026-12-05: ≥2 zeros in L5 (or ≥3 in L10) = not KEEP spine (BOU/BHA)
                tag = "KEEP" if tt05 >= 9 else "RISK-KEEP"
                if zeros_l5 >= 2 or zeros_l10 >= 3:
                    tag = "LEAN"
                plays.append(
                    {
                        "pick": f"{abbr} TT O0.5",
                        "tag": tag,
                        "kind": "team_total",
                        "why": f"TT0.5 {tt05}/{n} GF={l5} zerosL5={zeros_l5}",
                    }
                )
            if tt15 >= 8:
                plays.append(
                    {
                        "pick": f"{abbr} TT O1.5",
                        "tag": "RISK-KEEP" if tt15 >= 9 else "LEAN",
                        "kind": "team_total",
                        "why": f"TT1.5 {tt15}/{n} GF={gfs[-5:]}",
                    }
                )
        h_w = sum(1 for r in h_rows if r["w"])
        a_w = sum(1 for r in a_rows if r["w"])
        h_tt05 = sum(1 for g in h_gf if g >= 1)
        a_tt05 = sum(1 for g in a_gf if g >= 1)
        # DC for in-form sides; cut cold chalk
        if h_w >= 6 and h_tt05 >= 7:
            plays.append(
                {
                    "pick": f"{h['abbreviation']} DC (1X)",
                    "tag": "RISK-KEEP",
                    "kind": "dc",
                    "why": f"home L10 W{h_w} TT0.5 {h_tt05}/10",
                }
            )
        if a_w >= 6 and a_tt05 >= 7:
            plays.append(
                {
                    "pick": f"{a['abbreviation']} DC (X2)",
                    "tag": "LEAN",
                    "kind": "dc",
                    "why": f"away L10 W{a_w} TT0.5 {a_tt05}/10",
                }
            )
        if h_tt05 <= 5:
            plays.append(
                {
                    "pick": f"PASS {h['abbreviation']} ML/DC",
                    "tag": "PASS",
                    "kind": "cold_chalk",
                    "why": f"home TT0.5 only {h_tt05}/10 GF={h_gf[-5:]}",
                }
            )
        # mega-fav from details like BAR -550 → prefer TT
        details = odds.get("details") or ""
        if re.search(r"-\d{3,}", details):
            m = re.search(r"(\S+)\s+([+-]\d+)", details)
            if m and int(m.group(2)) <= -250:
                plays.append(
                    {
                        "pick": f"SKIP {m.group(1)} ML juice",
                        "tag": "PASS",
                        "kind": "mega_ml",
                        "why": f"{details} — prefer TT/AH",
                    }
                )
        games.append(
            {
                "league": label,
                "sport": "SOCCER",
                "game": f"{a['abbreviation']} @ {h['abbreviation']}",
                "names": f"{a['displayName']} @ {h['displayName']}",
                "start": e["date"],
                "tip": tip(e["date"]),
                "state": state,
                "details": details,
                "ou": odds.get("overUnder"),
                "form": {"away_gf": a_gf, "home_gf": h_gf, "away_w": a_w, "home_w": h_w},
                "plays": plays,
            }
        )
    return games


def process_nba(sheets):
    path = "basketball/nba"
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={STAMP}")
    games = []
    for e in sb.get("events") or []:
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odds = (c.get("odds") or [None])[0] or {}
        a, h = away["team"], home["team"]
        a_form = team_form(path, a["id"], 10)
        h_form = team_form(path, h["id"], 10)
        h_proj, a_proj, sm = predictor(path, e["id"])
        details, ou = odds.get("details"), odds.get("overUnder")
        fav, line = parse_fav(details)
        abs_line = abs(line) if line is not None else None
        model_fav = h["abbreviation"] if h_proj >= a_proj else a["abbreviation"]
        model_pct = max(h_proj, a_proj)
        inj = []
        outs = set()
        for block in sm.get("injuries") or []:
            team = (block.get("team") or {}).get("abbreviation")
            for x in block.get("injuries") or []:
                nm = (x.get("athlete") or {}).get("displayName")
                st = x.get("status")
                inj.append(f"{team}: {nm} — {st}")
                if st and "out" in st.lower():
                    outs.add(nm)
        fav_is_home = True
        if fav and fav.upper() in a["abbreviation"].upper():
            fav_is_home = False
        fav_rows = h_form if fav_is_home else a_form
        dog_rows = a_form if fav_is_home else h_form
        dog = a["abbreviation"] if fav_is_home else h["abbreviation"]
        fc = sum(1 for r in fav_rows if abs_line and r["m"] > abs_line)
        plays = []
        if abs_line and abs_line >= 7.5:
            alt = 15.5
            dog_alt = sum(1 for r in dog_rows if r["m"] > -alt)
            plays.append(
                {
                    "pick": f"{dog} +{alt}",
                    "tag": "RISK-KEEP" if dog_alt >= 7 else "LEAN",
                    "kind": "dog_alt",
                    "why": f"posted {details}; +{alt} cover {dog_alt}/{len(dog_rows)}",
                }
            )
        if abs_line and abs_line <= 6.5 and model_pct >= 60:
            plays.append(
                {
                    "pick": f"{model_fav} ML",
                    "tag": "RISK-KEEP" if model_pct >= 70 else "LEAN",
                    "kind": "small_ml",
                    "why": f"model {model_pct:.0f}% on {abs_line} — ML not cover-first",
                }
            )
            if abs_line <= 4.5 and model_pct >= 65:
                plays.append(
                    {
                        "pick": f"{model_fav} {details.split()[-1] if details else line}",
                        "tag": "LEAN",
                        "kind": "spread",
                        "why": f"short number model {model_pct:.0f}% cover {fc}/{len(fav_rows)} — RISK",
                    }
                )
        n = min(10, len(a_form), len(h_form))
        ou_f = float(ou) if ou is not None else None
        if ou_f and n >= 7:
            combos = [a_form[-n:][i]["pf"] + h_form[-n:][i]["pf"] for i in range(n)]
            o_hits = sum(1 for x in combos if x > ou_f)
            u_hits = sum(1 for x in combos if x < ou_f)
            pace = sum(r["pf"] for r in a_form) / len(a_form) + sum(r["pf"] for r in h_form) / len(h_form)
            if o_hits >= 8:
                plays.append({"pick": f"OVER {ou_f}", "tag": "LEAN", "kind": "total", "why": f"O {o_hits}/{n} pace≈{pace:.1f}"})
            if u_hits >= 8:
                plays.append({"pick": f"UNDER {ou_f}", "tag": "LEAN", "kind": "total", "why": f"U {u_hits}/{n} pace≈{pace:.1f}"})
        props = prop_floors(
            sheets,
            "nba",
            [a["abbreviation"], h["abbreviation"]],
            [
                ("PTS", "points", [9.5, 12.5, 14.5, 16.5, 18.5, 20.5, 22.5, 24.5, 26.5, 28.5]),
                ("REB", "totalRebounds", [4.5, 5.5, 6.5, 7.5, 8.5, 9.5, 10.5, 11.5]),
                ("AST", "assists", [2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5]),
            ],
            exclude_names=outs,
        )
        # climb: keep highest KEEP line already in prop_floors
        games.append(
            {
                "sport": "NBA",
                "game": f"{a['abbreviation']} @ {h['abbreviation']}",
                "names": f"{a['displayName']} @ {h['displayName']}",
                "tip": tip(e["date"]),
                "details": details,
                "ou": ou,
                "model": {"fav": model_fav, "pct": model_pct, "home": h_proj, "away": a_proj},
                "form": {
                    "fav_cover": f"{fc}/{len(fav_rows)}",
                    "away_l5": [int(r["m"]) for r in a_form[-5:]],
                    "home_l5": [int(r["m"]) for r in h_form[-5:]],
                },
                "injuries": inj,
                "plays": plays,
                "props": sorted(props, key=lambda p: (0 if p["tag"] == "KEEP" else 1, p["player"]))[:16],
            }
        )
    return games


def process_nhl(sheets):
    path = "hockey/nhl"
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={STAMP}")
    games = []
    goalie_words = ("Daccord", "Grubauer", "Husso", "Dostal", "Gibson", "Sorokin", "Shesterkin", "Saros", "Hellebuyck", "Vasilevskiy", "Markstrom", "Ullmark", "Swayman", "Skinner", "Fleury", "Kuemper", "Andersen", "Stolarz", "Rittich", "Wedgewood", "DeSmith", "Hill", "Thompson", "Oettinger", "Binnington", "Georgiev", "Wolf", "Ingram", "Pickard", "Quick", "Murray", "Samsonov", "Knight", "Bobrovsky", "Daccord")
    for e in sb.get("events") or []:
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odds = (c.get("odds") or [None])[0] or {}
        a, h = away["team"], home["team"]
        a_form = team_form(path, a["id"], 10)
        h_form = team_form(path, h["id"], 10)
        a_w = sum(1 for r in a_form if r["w"])
        h_w = sum(1 for r in h_form if r["w"])
        a_ml, h_ml = close_ml(odds, "away"), close_ml(odds, "home")
        plays = []
        try:
            am = float(a_ml) if a_ml is not None else None
            hm = float(h_ml) if h_ml is not None else None
        except Exception:
            am = hm = None
        if am is not None and hm is not None:
            chalk_home = hm < am
            chalk = h["abbreviation"] if chalk_home else a["abbreviation"]
            dog = a["abbreviation"] if chalk_home else h["abbreviation"]
            chalk_price = hm if chalk_home else am
            cw = h_w if chalk_home else a_w
            dw = a_w if chalk_home else h_w
            if chalk_price <= -250:
                plays.append(
                    {
                        "pick": f"{dog} +1.5",
                        "tag": "RISK-KEEP",
                        "kind": "soft_pl",
                        "why": f"mega chalk {chalk} {chalk_price:.0f}; chalk L10 {cw}/10 dog {dw}/10",
                    }
                )
            elif chalk_price <= -175:
                plays.append(
                    {
                        "pick": f"{dog} +1.5",
                        "tag": "RISK-KEEP" if dw >= 4 else "LEAN",
                        "kind": "soft_pl",
                        "why": f"juice chalk {chalk} {chalk_price:.0f} — dog PL",
                    }
                )
                plays.append(
                    {
                        "pick": f"{chalk} ML",
                        "tag": "LEAN",
                        "kind": "priced_ml",
                        "why": f"{chalk_price:.0f} L10 {cw}/10 — not SAFE spine",
                    }
                )
            else:
                if abs(a_w - h_w) >= 3 and max(a_w, h_w) >= 6:
                    side = a["abbreviation"] if a_w > h_w else h["abbreviation"]
                    plays.append(
                        {
                            "pick": f"{side} ML",
                            "tag": "RISK-KEEP",
                            "kind": "form_ml",
                            "why": f"form edge away W{a_w}/10 home W{h_w}/10",
                        }
                    )
                plays.append(
                    {
                        "pick": f"{dog} +1.5",
                        "tag": "LEAN",
                        "kind": "soft_pl",
                        "why": f"near-pickem dog {dog} +1.5",
                    }
                )
        props = []
        for name, s in sheets.items():
            if s.get("sport") != "nhl":
                continue
            if s.get("team") not in (a["abbreviation"], h["abbreviation"]):
                continue
            if any(g.lower() in name.lower() for g in goalie_words):
                continue
            rows = (s.get("rows") or [])[:7]
            vals = []
            for row in rows:
                v = row.get("shots")
                if v is None:
                    continue
                try:
                    vals.append(float(v))
                except Exception:
                    continue
            if len(vals) < 5:
                continue
            for line in (1.5, 2.5, 3.5):
                hits = sum(1 for v in vals if v > line)
                if hits >= 6:
                    props.append(
                        {
                            "player": name,
                            "team": s.get("team"),
                            "stat": "SOG",
                            "line": line,
                            "hits": f"{hits}/{len(vals)}",
                            "miss": [v for v in vals if v <= line],
                            "tag": "KEEP" if hits == len(vals) else "RISK-KEEP",
                            "aid": s.get("athlete_id"),
                        }
                    )
        best = {}
        for p in sorted(props, key=lambda x: (0 if x["tag"] == "KEEP" else 1, x["line"])):
            if p["player"] not in best:
                best[p["player"]] = p
        games.append(
            {
                "sport": "NHL",
                "game": f"{a['abbreviation']} @ {h['abbreviation']}",
                "names": f"{a['displayName']} @ {h['displayName']}",
                "tip": tip(e["date"]),
                "details": odds.get("details"),
                "ou": odds.get("overUnder"),
                "ml": {"away": a_ml, "home": h_ml},
                "form": {
                    "away_w": a_w,
                    "home_w": h_w,
                    "away_l5": [int(r["m"]) for r in a_form[-5:]],
                    "home_l5": [int(r["m"]) for r in h_form[-5:]],
                },
                "plays": plays,
                "props": list(best.values())[:8],
            }
        )
    return games


def process_ncaaf():
    path = "football/college-football"
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={STAMP}&groups=80&limit=200")
    games = []
    for e in sb.get("events") or []:
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odds = (c.get("odds") or [None])[0] or {}
        a, h = away["team"], home["team"]
        a_form = team_form(path, a["id"], 10)
        h_form = team_form(path, h["id"], 10)
        h_proj, a_proj, sm = predictor(path, e["id"])
        details, ou = odds.get("details"), odds.get("overUnder")
        fav, line = parse_fav(details)
        abs_line = abs(line) if line is not None else None
        model_fav = h["abbreviation"] if h_proj >= a_proj else a["abbreviation"]
        model_pct = max(h_proj, a_proj)
        fav_is_home = True
        if fav and fav.upper() in a["abbreviation"].upper():
            fav_is_home = False
        fav_rows = h_form if fav_is_home else a_form
        dog_rows = a_form if fav_is_home else h_form
        fc = sum(1 for r in fav_rows if abs_line and r["m"] > abs_line)
        fw = sum(1 for r in fav_rows if r["w"])
        plays = []
        # CFB: matchup first; soft dog PL on big spreads; ML on elite
        if abs_line is not None:
            if abs_line >= 14:
                dog = a["abbreviation"] if fav_is_home else h["abbreviation"]
                plays.append(
                    {
                        "pick": f"{model_fav} ML",
                        "tag": "RISK-KEEP" if model_pct >= 85 else "LEAN",
                        "kind": "cfb_ml",
                        "why": f"big number {details} model {model_pct:.0f}% — ML not −{abs_line}",
                    }
                )
                if model_pct < 90:
                    plays.append(
                        {
                            "pick": f"{dog} +{abs_line}",
                            "tag": "LEAN",
                            "kind": "cfb_dog",
                            "why": f"cover tax on −{abs_line}; fav cover {fc}/{len(fav_rows)}",
                        }
                    )
            elif abs_line <= 7.5 and model_pct >= 70 and fw >= 6:
                side = h["abbreviation"] if fav_is_home else a["abbreviation"]
                plays.append(
                    {
                        "pick": f"{side} {line}",
                        "tag": "RISK-KEEP" if model_pct >= 75 and fc >= 5 else "LEAN",
                        "kind": "cfb_spread",
                        "why": f"model {model_pct:.0f}% cover {fc}/{len(fav_rows)} W{fw}/{len(fav_rows)}",
                    }
                )
            else:
                plays.append(
                    {
                        "pick": f"{model_fav} ML",
                        "tag": "LEAN",
                        "kind": "cfb_ml",
                        "why": f"model {model_pct:.0f}% — win first",
                    }
                )
        games.append(
            {
                "sport": "NCAAF",
                "game": f"{a['abbreviation']} @ {h['abbreviation']}",
                "names": f"{a['displayName']} @ {h['displayName']}",
                "tip": tip(e["date"]),
                "details": details,
                "ou": ou,
                "model": {"fav": model_fav, "pct": model_pct, "home": h_proj, "away": a_proj},
                "form": {
                    "fav_w": fw,
                    "fav_cover": f"{fc}/{len(fav_rows)}",
                    "away_l5": [int(r["m"]) for r in a_form[-5:]],
                    "home_l5": [int(r["m"]) for r in h_form[-5:]],
                },
                "plays": plays,
            }
        )
    return games


def _ncaam_one(e):
    path = "basketball/mens-college-basketball"
    if e["status"]["type"].get("state") != "pre":
        return None
    c = e["competitions"][0]
    odds = (c.get("odds") or [None])[0] or {}
    details, ou = odds.get("details"), odds.get("overUnder")
    if not details and ou is None:
        return None
    away = next(t for t in c["competitors"] if t["homeAway"] == "away")
    home = next(t for t in c["competitors"] if t["homeAway"] == "home")
    a, h = away["team"], home["team"]
    a_form = team_form(path, a["id"], 10)
    h_form = team_form(path, h["id"], 10)
    h_proj, a_proj, _ = predictor(path, e["id"])
    fav, line = parse_fav(details)
    abs_line = abs(line) if line is not None else None
    model_fav = h["abbreviation"] if h_proj >= a_proj else a["abbreviation"]
    model_pct = max(h_proj, a_proj)
    fav_is_home = None
    if fav:
        fu = fav.upper()
        fav_is_home = fu == h["abbreviation"].upper() or h["abbreviation"].upper().startswith(fu[:3])
        if fu == a["abbreviation"].upper() or a["abbreviation"].upper().startswith(fu[:3]):
            fav_is_home = False
    market_fav = (h["abbreviation"] if fav_is_home else a["abbreviation"]) if fav_is_home is not None else None
    agree = market_fav == model_fav if market_fav else None
    fav_rows = h_form if fav_is_home else a_form
    if fav_is_home is None:
        fav_rows = h_form
    fc = sum(1 for r in fav_rows if abs_line and r["m"] > abs_line)
    fn = len(fav_rows)
    fw = sum(1 for r in fav_rows if r["w"])
    plays = []
    if agree is False and model_pct >= 62 and abs_line is not None and abs_line <= 3.5:
        plays.append(
            {
                "pick": f"{model_fav} +{abs_line}",
                "tag": "LEAN",
                "kind": "model_dog",
                "why": f"model {model_pct:.0f}% ≠ market {details} — thin / not spine",
            }
        )
    if agree and abs_line is not None:
        if abs_line >= 20.5:
            if model_pct >= 95:
                plays.append({"pick": f"{model_fav} ML", "tag": "LEAN", "kind": "monster_ml", "why": f"model {model_pct:.0f}% — no ≥20.5 spine"})
        elif abs_line >= 10.5:
            if model_pct >= 85:
                plays.append(
                    {
                        "pick": f"{model_fav} ML",
                        "tag": "RISK-KEEP" if model_pct >= 88 else "LEAN",
                        "kind": "teen_ml",
                        "why": f"model {model_pct:.0f}% — ML not −{abs_line}",
                    }
                )
        elif 2.5 <= abs_line <= 9.5:
            if model_pct >= 82 and fc >= 7 and fw >= 7 and fn >= 7 and abs_line <= 7.5:
                plays.append(
                    {
                        "pick": f"{market_fav} {line}",
                        "tag": "KEEP",
                        "kind": "cash_spread",
                        "why": f"post-NEB bar: model {model_pct:.0f}% cover {fc}/{fn} W{fw}/{fn}",
                    }
                )
            elif model_pct >= 80 and fc >= 6 and fw >= 6 and abs_line <= 8.5:
                plays.append(
                    {
                        "pick": f"{market_fav} {line}",
                        "tag": "RISK-KEEP",
                        "kind": "form_spread",
                        "why": f"RISK mid-number model {model_pct:.0f}% cover {fc}/{fn} — CASH3 max",
                    }
                )
            elif model_pct >= 70:
                plays.append(
                    {
                        "pick": f"{model_fav} ML",
                        "tag": "LEAN",
                        "kind": "win_first",
                        "why": f"model {model_pct:.0f}% cover {fc}/{fn}",
                    }
                )
        elif abs_line <= 2.0:
            plays.append({"pick": "PASS", "tag": "PASS", "kind": "coin", "why": f"coin {details} model {model_pct:.0f}%"})
    n = min(10, len(a_form), len(h_form))
    if ou is not None and n >= 7:
        ou_f = float(ou)
        combos = [a_form[-n:][i]["pf"] + h_form[-n:][i]["pf"] for i in range(n)]
        o_hits = sum(1 for x in combos if x > ou_f)
        u_hits = sum(1 for x in combos if x < ou_f)
        pace = sum(r["pf"] for r in a_form) / len(a_form) + sum(r["pf"] for r in h_form) / len(h_form)
        if o_hits >= 9 and pace >= ou_f + 8:
            plays.append({"pick": f"OVER {ou_f}", "tag": "RISK-KEEP", "kind": "total", "why": f"O {o_hits}/{n} pace≈{pace:.1f}"})
        elif u_hits >= 9 and pace <= ou_f - 5:
            plays.append({"pick": f"UNDER {ou_f}", "tag": "RISK-KEEP", "kind": "total", "why": f"U {u_hits}/{n} pace≈{pace:.1f}"})
    return {
        "sport": "NCAAM",
        "game": f"{a['abbreviation']} @ {h['abbreviation']}",
        "names": f"{a['displayName']} @ {h['displayName']}",
        "tip": tip(e["date"]),
        "details": details,
        "ou": ou,
        "model": {"fav": model_fav, "pct": model_pct, "home": h_proj, "away": a_proj},
        "market": {"fav": market_fav, "agree": agree, "abs": abs_line},
        "form": {
            "fav_w": fw,
            "fav_cover": f"{fc}/{fn}" if fn else None,
            "away_l5": [int(r["m"]) for r in a_form[-5:]],
            "home_l5": [int(r["m"]) for r in h_form[-5:]],
        },
        "plays": plays,
    }


def process_ncaam():
    path = "basketball/mens-college-basketball"
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={STAMP}&groups=50&limit=300")
    events = sb.get("events") or []
    games = []
    with ThreadPoolExecutor(12) as ex:
        futs = [ex.submit(_ncaam_one, e) for e in events]
        for f in as_completed(futs):
            try:
                row = f.result()
            except Exception as e:
                print("NCAAM err", e)
                continue
            if row:
                games.append(row)
    games.sort(key=lambda g: g["tip"])
    return games


def build_tickets(soccer, nba, nhl, ncaaf, ncaam):
    tickets = {}
    # Soccer KEEP TT
    s_keeps = []
    for g in soccer:
        for p in g["plays"]:
            if p["tag"] in ("KEEP", "RISK-KEEP") and "TT" in p["pick"]:
                s_keeps.append((g, p))
    s_keeps.sort(key=lambda x: (0 if x[1]["tag"] == "KEEP" else 1, 0 if "O0.5" in x[1]["pick"] else 1))
    tickets["SOCCER"] = s_keeps[:8]

    nba_sides = [(g, p) for g in nba for p in g["plays"] if p["tag"] in ("KEEP", "RISK-KEEP")]
    nba_props = []
    for g in nba:
        for p in g.get("props") or []:
            if p["tag"] == "KEEP":
                nba_props.append((g, p))
    tickets["NBA_SIDES"] = nba_sides
    tickets["NBA_PROPS"] = nba_props[:10]

    nhl_sides = [(g, p) for g in nhl for p in g["plays"] if p["tag"] in ("KEEP", "RISK-KEEP")]
    nhl_sog = []
    for g in nhl:
        for p in g.get("props") or []:
            if p["tag"] in ("KEEP", "RISK-KEEP"):
                nhl_sog.append((g, p))
    nhl_sog.sort(key=lambda x: (0 if x[1]["tag"] == "KEEP" else 1, x[1]["line"]))
    tickets["NHL_SIDES"] = nhl_sides[:6]
    tickets["NHL_SOG"] = nhl_sog[:2]

    cfb = [(g, p) for g in ncaaf for p in g["plays"] if p["tag"] in ("KEEP", "RISK-KEEP")]
    tickets["NCAAF"] = cfb[:5]

    ncaam_cash = []
    for g in ncaam:
        for p in g["plays"]:
            if p["tag"] == "KEEP" and p["kind"] == "cash_spread":
                ncaam_cash.append((100 + g["model"]["pct"], g, p))
            elif p["tag"] == "RISK-KEEP" and p["kind"] in ("form_spread", "teen_ml", "total"):
                sc = 80 if p["kind"] == "form_spread" else 70
                ncaam_cash.append((sc + g["model"]["pct"] / 10, g, p))
    ncaam_cash.sort(key=lambda x: -x[0])
    used = set()
    cash3 = []
    for sc, g, p in ncaam_cash:
        if g["game"] in used:
            continue
        cash3.append((g, p))
        used.add(g["game"])
        if len(cash3) >= 3:
            break
    tickets["NCAAM_CASH3"] = cash3

    # Ultimate mix — short, diversified
    ult = []
    for g, p in s_keeps:
        if p["tag"] == "KEEP" and "O0.5" in p["pick"]:
            ult.append(("SOCCER", g, p))
            break
    if not ult and s_keeps:
        ult.append(("SOCCER", s_keeps[0][0], s_keeps[0][1]))
    if nba_sides:
        ult.append(("NBA", nba_sides[0][0], nba_sides[0][1]))
    if nhl_sides:
        # prefer soft PL over form if mega
        ranked = sorted(nhl_sides, key=lambda gp: (0 if gp[1]["kind"] == "soft_pl" else 1, 0 if "mega" in gp[1].get("why", "") else 1))
        ult.append(("NHL", ranked[0][0], ranked[0][1]))
    if cfb:
        ult.append(("NCAAF", cfb[0][0], cfb[0][1]))
    if cash3 and len(ult) < 4:
        ult.append(("NCAAM", cash3[0][0], cash3[0][1]))
    tickets["ULTIMATE"] = ult[:5]
    return tickets


def render(soccer, nba, nhl, ncaaf, ncaam, tickets) -> str:
    now = datetime.now(ET).strftime("%Y-%m-%d %I:%M %p ET")
    lines = [
        f"SATURDAY THOROUGH BOARD — {STAMP} ({now})",
        "No skips. Gate PASS. Soccer TT/DC first · NBA dog-alts · NHL soft PL · NCAAM CASH3 max (post-NEB) · CFB matchup-first",
        "",
        "========== THE WIN TICKET ==========",
    ]
    for i, (sp, g, p) in enumerate(tickets.get("ULTIMATE") or [], 1):
        lines.append(f"{i}. [{sp}] {p['pick']} | {g['tip']} {g['names']}")
        lines.append(f"     board {g.get('details')} O/U {g.get('ou')} [{p['tag']}] {p.get('why','')}")

    lines.append("")
    lines.append("=== SOCCER CASH (TT first) ===")
    for g, p in tickets.get("SOCCER") or []:
        lines.append(f"  [{p['tag']}] {g.get('league')} {g['tip']} {g['names']} · {p['pick']} — {p['why']}")

    lines.append("")
    lines.append("=== SOCCER FULL ===")
    for g in soccer:
        lines.append(f"{g.get('league')} | {g['tip']} | {g['names']} | {g.get('details')} O/U {g.get('ou')}")
        lines.append(f"  GF A{g['form']['away_gf'][-5:]} H{g['form']['home_gf'][-5:]} W A{g['form']['away_w']}/H{g['form']['home_w']}")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")

    lines.append("")
    lines.append("=== NBA ===")
    for g in nba:
        lines.append(f"{g['tip']} | {g['names']} | {g['details']} O/U {g['ou']}")
        lines.append(f"  model {g['model']['fav']} {g['model']['pct']:.0f}% · cover {g['form']['fav_cover']}")
        lines.append(f"  L5 A{g['form']['away_l5']} H{g['form']['home_l5']}")
        for inj in g.get("injuries") or []:
            lines.append(f"  INJ {inj}")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")
        for p in g.get("props") or []:
            lines.append(f"  PROP [{p['tag']}] {p['hits']} {p['player']} O{p['line']} {p['stat']} miss={p['miss']} id={p.get('aid')}")

    lines.append("")
    lines.append("=== NHL ===")
    for g in nhl:
        lines.append(f"{g['tip']} | {g['names']} | {g.get('details')} O/U {g.get('ou')} ML A{g['ml']['away']}/H{g['ml']['home']}")
        lines.append(f"  form W A{g['form']['away_w']}/10 H{g['form']['home_w']}/10 L5 A{g['form']['away_l5']} H{g['form']['home_l5']}")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")
        for p in g.get("props") or []:
            lines.append(f"  SOG [{p['tag']}] {p['hits']} {p['player']} O{p['line']} miss={p['miss']}")

    lines.append("")
    lines.append("=== NCAAF ===")
    for g in ncaaf:
        lines.append(f"{g['tip']} | {g['names']} | {g['details']} O/U {g['ou']}")
        lines.append(f"  model {g['model']['fav']} {g['model']['pct']:.0f}% cover {g['form']['fav_cover']}")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")

    lines.append("")
    lines.append("=== NCAAM LIST 2 (KEEP / RISK-KEEP) ===")
    edged = [g for g in ncaam if any(p["tag"] in ("KEEP", "RISK-KEEP") for p in g["plays"])]
    edged.sort(key=lambda g: -g["model"]["pct"])
    for g in edged:
        lines.append(f"{g['tip']} | {g['names']} | {g['details']} O/U {g['ou']} model {g['model']['fav']} {g['model']['pct']:.0f}%")
        for p in g["plays"]:
            if p["tag"] in ("KEEP", "RISK-KEEP"):
                lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")
    lines.append("")
    lines.append("NCAAM CASH3:")
    for g, p in tickets.get("NCAAM_CASH3") or []:
        lines.append(f"  · {p['pick']} | {g['tip']} {g['names']} [{p['tag']}] model {g['model']['pct']:.0f}%")

    lines.append("")
    lines.append("=== NCAAM TRAPS / PASS (sample) ===")
    traps = [g for g in ncaam if any(p["tag"] == "PASS" or p["kind"] == "monster_ml" for p in g["plays"])]
    for g in traps[:25]:
        for p in g["plays"]:
            if p["tag"] == "PASS" or p["kind"] == "monster_ml":
                lines.append(f"  [{p['tag']}] {g['game']} {p['pick']} — {p['why']}")

    lines.append("")
    lines.append("=== HARD PASSES ===")
    lines.append("  · NCAAM coins ≤2.5 · ≥20.5 as spread spines")
    lines.append("  · Soccer mega-fav ML (−250+) — TT/AH only")
    lines.append("  · 3rd NHL SOG O1.5 on blessed slip")
    lines.append("  · Stack soccer TT + −1.5")
    lines.append("  · OUT player props")
    return "\n".join(lines) + "\n"


def main() -> int:
    sheets = load_sheets()
    print("sheets", len(sheets))
    print("SOCCER...")
    soccer = []
    for lid, lab in [
        ("eng.1", "EPL"),
        ("esp.1", "LaLiga"),
        ("ita.1", "SerieA"),
        ("ger.1", "Bundesliga"),
    ]:
        soccer.extend(soccer_league(lid, lab))
        print(f"  {lab} {sum(1 for g in soccer if g.get('league')==lab)}")
    print("NBA...")
    nba = process_nba(sheets)
    print("NHL...")
    nhl = process_nhl(sheets)
    print("NCAAF...")
    ncaaf = process_ncaaf()
    print("NCAAM...")
    ncaam = process_ncaam()
    print(f"ncaam with odds: {len(ncaam)}")
    tickets = build_tickets(soccer, nba, nhl, ncaaf, ncaam)

    def ser_list(items):
        rows = []
        for item in items:
            if len(item) == 3 and isinstance(item[0], str):
                sp, g, p = item
            else:
                g, p = item
                sp = g.get("sport") or g.get("league")
            pick = p.get("pick")
            if not pick and "player" in p:
                pick = f"{p['player']} O{p['line']} {p['stat']}"
            rows.append(
                {
                    "sport": sp,
                    "game": g["game"],
                    "tip": g["tip"],
                    "names": g["names"],
                    "pick": pick,
                    "tag": p.get("tag"),
                    "why": p.get("why") or p.get("hits"),
                }
            )
        return rows

    payload = {
        "date": "2026-12-05",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "method": "Saturday thorough: soccer+NBA+NHL+NCAAF+NCAAM CASH3",
        "counts": {
            "soccer": len(soccer),
            "nba": len(nba),
            "nhl": len(nhl),
            "ncaaf": len(ncaaf),
            "ncaam": len(ncaam),
        },
        "soccer": soccer,
        "nba": nba,
        "nhl": nhl,
        "ncaaf": ncaaf,
        "ncaam": ncaam,
        "tickets": {k: ser_list(v) for k, v in tickets.items()},
    }
    txt = render(soccer, nba, nhl, ncaaf, ncaam, tickets)
    (OUT / f"SATURDAY-THOROUGH-{STAMP}.txt").write_text(txt)
    (OUT / f"SATURDAY-THOROUGH-{STAMP}.json").write_text(json.dumps(payload, indent=2))
    # short card
    card = [
        f"SATURDAY WIN CARD — {STAMP}",
        f"Generated {datetime.now(ET).strftime('%I:%M %p ET')}",
        "",
        "THE MIX (play):",
    ]
    for i, row in enumerate(payload["tickets"].get("ULTIMATE") or [], 1):
        card.append(f"  {i}. {row['pick']} | {row['tip']} {row['names']} [{row['tag']}]")
    card.append("")
    card.append("SOCCER floors:")
    for row in (payload["tickets"].get("SOCCER") or [])[:5]:
        card.append(f"  · {row['pick']} | {row['tip']} {row['names']}")
    card.append("")
    card.append("NCAAM CASH3:")
    for row in payload["tickets"].get("NCAAM_CASH3") or []:
        card.append(f"  · {row['pick']} | {row['tip']} {row['names']}")
    card.append("")
    card.append("NBA props (confirm HR):")
    for row in (payload["tickets"].get("NBA_PROPS") or [])[:6]:
        card.append(f"  · {row['pick']} | {row['names']}")
    card.append("")
    card.append("NHL SOG2:")
    for row in payload["tickets"].get("NHL_SOG") or []:
        card.append(f"  · {row['pick']} | {row['names']}")
    (OUT / f"SATURDAY-CARD-{STAMP}.txt").write_text("\n".join(card) + "\n")
    print(txt[:12000])
    print("\n... [truncated for console] ...\n")
    print("\n".join(card))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
