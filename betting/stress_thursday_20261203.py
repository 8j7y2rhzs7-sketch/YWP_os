#!/usr/bin/env python3
"""Thursday 2026-12-03 full-slate stress — win-first after NEB disaster."""

from __future__ import annotations

import json
import re
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

OUT = Path(__file__).resolve().parent
ET = ZoneInfo("America/New_York")
CT = ZoneInfo("America/Chicago")
UA = {"User-Agent": "Mozilla/5.0 ywp-thursday/20261203"}
STAMP = "20261203"
SHEETS = Path("/cursor/stores/self/betting/GATE_SHEETS_20261203.json")


def get(url: str):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=50) as r:
        return json.loads(r.read().decode())


def et_str(iso: str) -> str:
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


def team_form(sport_path: str, tid: str, n: int = 10) -> list[dict]:
    d = get(f"https://site.api.espn.com/apis/site/v2/sports/{sport_path}/teams/{tid}/schedule")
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


def predictor(sport_path: str, eid: str):
    try:
        sm = get(f"https://site.api.espn.com/apis/site/v2/sports/{sport_path}/summary?event={eid}")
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


def prop_floors(sheets, sport, teams, stat_map):
    """Return KEEP/RISK floors for teams in play."""
    by = defaultdict(list)
    for name, s in sheets.items():
        if s.get("sport") != sport:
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
                    rate = hits / n
                    if rate >= 0.85 and hits >= 5:
                        tag = "KEEP" if rate >= 0.95 or hits == n else "RISK-KEEP"
                        out.append(
                            {
                                "player": name,
                                "team": t,
                                "stat": kind,
                                "line": line,
                                "hits": f"{hits}/{n}",
                                "l": sample,
                                "miss": [v for v in sample if v <= line],
                                "tag": tag,
                            }
                        )
    # best line per player/stat (softest KEEP preferred)
    best = {}
    for p in sorted(out, key=lambda x: (0 if x["tag"] == "KEEP" else 1, x["line"])):
        k = (p["player"], p["stat"])
        if k not in best:
            best[k] = p
    return list(best.values())


def nba_board(sheets):
    path = "basketball/nba"
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={STAMP}")
    games = []
    for e in sb.get("events") or []:
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odds = (c.get("odds") or [{}])[0]
        details, ou = odds.get("details"), odds.get("overUnder")
        a, h = away["team"], home["team"]
        a_form = team_form(path, a["id"], 10)
        h_form = team_form(path, h["id"], 10)
        h_proj, a_proj, _ = predictor(path, e["id"])
        fav_abbr, fav_line = parse_fav(details)
        abs_line = abs(fav_line) if fav_line is not None else None
        model_fav = h["abbreviation"] if h_proj >= a_proj else a["abbreviation"]
        model_pct = max(h_proj, a_proj)

        # cover rates vs posted abs line
        fav_is_home = None
        if fav_abbr:
            fu = fav_abbr.upper()
            fav_is_home = fu in h["abbreviation"].upper() or h["abbreviation"].upper() in fu
            if fu in a["abbreviation"].upper():
                fav_is_home = False
        fav_rows = h_form if fav_is_home else a_form
        dog_rows = a_form if fav_is_home else h_form
        fc = sum(1 for r in fav_rows if abs_line and r["m"] > abs_line)
        dc = sum(1 for r in dog_rows if abs_line and r["m"] > -abs_line)
        fw = sum(1 for r in fav_rows if r["w"])
        dw = sum(1 for r in dog_rows if r["w"])

        n = min(10, len(a_form), len(h_form))
        combos = [a_form[-n:][i]["pf"] + h_form[-n:][i]["pf"] for i in range(n)] if n else []
        ou_f = float(ou) if ou is not None else None
        o_hits = sum(1 for x in combos if ou_f and x > ou_f)
        u_hits = sum(1 for x in combos if ou_f and x < ou_f)
        pace = None
        if a_form and h_form:
            pace = sum(r["pf"] for r in a_form) / len(a_form) + sum(r["pf"] for r in h_form) / len(h_form)

        plays = []
        # Dog alt pad for double-digit chalk (yesterday lesson: MIL/NO/BKN +15.5)
        if abs_line and abs_line >= 9.5:
            dog = a["abbreviation"] if fav_is_home else h["abbreviation"]
            alt = 15.5
            # dog cover vs alt
            dog_alt = sum(1 for r in dog_rows if r["m"] > -alt)
            fav_blow = sum(1 for r in fav_rows if r["m"] > alt)
            tag = "RISK-KEEP" if dog_alt >= 7 else "LEAN"
            plays.append(
                {
                    "pick": f"{dog} +{alt}",
                    "tag": tag,
                    "kind": "dog_alt",
                    "why": f"posted {details}; L10 dog would cover +{alt} in {dog_alt}/{len(dog_rows)}; fav blew +{alt} only {fav_blow}/{len(fav_rows)}",
                }
            )
            # ML on chalk only if model elite
            if model_pct >= 75 and model_fav == (h["abbreviation"] if fav_is_home else a["abbreviation"]):
                plays.append(
                    {
                        "pick": f"{model_fav} ML",
                        "tag": "LEAN",
                        "kind": "chalk_ml",
                        "why": f"model {model_pct:.0f}% — ML over −{abs_line}",
                    }
                )
        elif abs_line and abs_line <= 4.5:
            # coin / small number — need model edge
            if model_pct >= 60:
                plays.append(
                    {
                        "pick": f"{model_fav} ML",
                        "tag": "LEAN",
                        "kind": "small_ml",
                        "why": f"model {model_pct:.0f}% on {abs_line} board — ML not spread",
                    }
                )
            else:
                plays.append(
                    {
                        "pick": "PASS",
                        "tag": "PASS",
                        "kind": "coin",
                        "why": f"coin {details} model {model_pct:.0f}%",
                    }
                )

        if ou_f and n >= 7:
            if o_hits >= 8 and pace and pace >= ou_f + 6:
                plays.append(
                    {
                        "pick": f"OVER {ou_f}",
                        "tag": "RISK-KEEP" if o_hits >= 9 else "LEAN",
                        "kind": "total",
                        "why": f"O {o_hits}/{n} pace≈{pace:.1f}",
                    }
                )
            elif u_hits >= 8 and pace and pace <= ou_f - 4:
                plays.append(
                    {
                        "pick": f"UNDER {ou_f}",
                        "tag": "RISK-KEEP" if u_hits >= 9 else "LEAN",
                        "kind": "total",
                        "why": f"U {u_hits}/{n} pace≈{pace:.1f}",
                    }
                )

        props = prop_floors(
            sheets,
            "nba",
            [a["abbreviation"], h["abbreviation"]],
            [
                ("PTS", "points", [9.5, 10.5, 12.5, 14.5, 16.5, 18.5, 19.5, 20.5, 22.5, 24.5]),
                ("REB", "totalRebounds", [4.5, 5.5, 6.5, 7.5, 8.5, 9.5]),
                ("AST", "assists", [2.5, 3.5, 4.5, 5.5, 6.5, 7.5]),
            ],
        )
        games.append(
            {
                "sport": "NBA",
                "game": f"{a['abbreviation']} @ {h['abbreviation']}",
                "names": f"{a['displayName']} @ {h['displayName']}",
                "start": e["date"],
                "tip": et_str(e["date"]),
                "details": details,
                "ou": ou,
                "ml": {"away": close_ml(odds, "away"), "home": close_ml(odds, "home")},
                "model": {"home": h_proj, "away": a_proj, "fav": model_fav, "pct": model_pct},
                "form": {
                    "fav_w": fw,
                    "dog_w": dw,
                    "fav_cover": f"{fc}/{len(fav_rows)}",
                    "dog_cover": f"{dc}/{len(dog_rows)}",
                    "away_l5": [int(r["m"]) for r in a_form[-5:]],
                    "home_l5": [int(r["m"]) for r in h_form[-5:]],
                },
                "total_stats": {"O": o_hits, "U": u_hits, "n": n, "pace": pace},
                "plays": plays,
                "props": sorted(props, key=lambda p: (0 if p["tag"] == "KEEP" else 1, p["player"]))[:12],
            }
        )
    return games


def nhl_board(sheets):
    path = "hockey/nhl"
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={STAMP}")
    games = []
    for e in sb.get("events") or []:
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odds = (c.get("odds") or [{}])[0]
        details, ou = odds.get("details"), odds.get("overUnder")
        a, h = away["team"], home["team"]
        a_form = team_form(path, a["id"], 10)
        h_form = team_form(path, h["id"], 10)
        # NHL predictor often empty — use L10 W and goal diff
        a_w = sum(1 for r in a_form if r["w"])
        h_w = sum(1 for r in h_form if r["w"])
        a_gd = sum(r["m"] for r in a_form) / max(1, len(a_form))
        h_gd = sum(r["m"] for r in h_form) / max(1, len(h_form))
        # moneyline from details like "FLA -155" sometimes is ML not spread
        a_ml, h_ml = close_ml(odds, "away"), close_ml(odds, "home")
        # parse PL if present in details like "CAR -1.5"
        fav_abbr, line = parse_fav(details)
        plays = []
        # Prefer soft PL on near-pickem; skip mega-fav ML spines
        if h_ml and a_ml:
            # determine chalk
            try:
                hm, am = float(h_ml), float(a_ml)
            except Exception:
                hm = am = None
            if hm is not None:
                chalk_home = hm < am  # more negative
                chalk = h["abbreviation"] if chalk_home else a["abbreviation"]
                dog = a["abbreviation"] if chalk_home else h["abbreviation"]
                chalk_price = hm if chalk_home else am
                dog_price = am if chalk_home else hm
                chalk_form = h_form if chalk_home else a_form
                dog_form = a_form if chalk_home else h_form
                cw = sum(1 for r in chalk_form if r["w"])
                dw = sum(1 for r in dog_form if r["w"])
                if chalk_price <= -250:
                    plays.append(
                        {
                            "pick": f"{dog} +1.5",
                            "tag": "LEAN",
                            "kind": "soft_pl",
                            "why": f"mega chalk {chalk} {chalk_price:.0f} — prefer dog PL; chalk L10 {cw}/10 dog {dw}/10",
                        }
                    )
                elif chalk_price <= -180:
                    plays.append(
                        {
                            "pick": f"{chalk} ML",
                            "tag": "LEAN",
                            "kind": "priced_ml",
                            "why": f"{chalk} {chalk_price:.0f} L10 {cw}/10 — RISK only, not SAFE spine",
                        }
                    )
                    plays.append(
                        {
                            "pick": f"{dog} +1.5",
                            "tag": "RISK-KEEP" if dw >= 4 else "LEAN",
                            "kind": "soft_pl",
                            "why": f"dog PL vs {chalk_price:.0f}; dog L10 {dw}/10",
                        }
                    )
                else:
                    # near pickem — form edge
                    if abs(cw - dw) >= 3 and max(cw, dw) >= 6:
                        side = chalk if cw > dw else dog
                        # actually use better form
                        side = h["abbreviation"] if h_w >= a_w + 3 else (a["abbreviation"] if a_w >= h_w + 3 else None)
                        if side:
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
                            "why": f"near-pickem board dog {dog} +1.5",
                        }
                    )

        # totals
        ou_f = float(ou) if ou is not None else None
        if ou_f and a_form and h_form:
            n = min(10, len(a_form), len(h_form))
            combos = [a_form[-n:][i]["total"] / 2 + h_form[-n:][i]["total"] / 2 for i in range(n)]
            # better: average of each team's game totals
            avg = (
                sum(r["total"] for r in a_form[-n:]) / n + sum(r["total"] for r in h_form[-n:]) / n
            ) / 2
            o_hits = sum(
                1
                for i in range(n)
                if (a_form[-n:][i]["total"] + h_form[-n:][i]["total"]) / 2 > ou_f
            )
            # use combined average of both teams' recent game totals
            team_avgs = [
                (a_form[-n:][i]["total"] + h_form[-n:][i]["total"]) / 2 for i in range(n)
            ]
            o_hits = sum(1 for x in team_avgs if x > ou_f)
            u_hits = sum(1 for x in team_avgs if x < ou_f)
            if u_hits >= 8:
                plays.append(
                    {
                        "pick": f"UNDER {ou_f}",
                        "tag": "LEAN",
                        "kind": "total",
                        "why": f"proxy U {u_hits}/{n} avg≈{avg:.2f}",
                    }
                )
            elif o_hits >= 8:
                plays.append(
                    {
                        "pick": f"OVER {ou_f}",
                        "tag": "LEAN",
                        "kind": "total",
                        "why": f"proxy O {o_hits}/{n} avg≈{avg:.2f}",
                    }
                )

        props = prop_floors(
            sheets,
            "nhl",
            [a["abbreviation"], h["abbreviation"]],
            [
                ("SOG", "shotsOnGoal" if False else "shots", [1.5, 2.5, 3.5]),
            ],
        )
        # sheets may use shotsOnGoal or sog — try multiple keys
        props = []
        by = defaultdict(list)
        for name, s in sheets.items():
            if s.get("sport") != "nhl":
                continue
            if s.get("team") not in (a["abbreviation"], h["abbreviation"]):
                continue
            by[s.get("team")].append((name, s))
        for t, plist in by.items():
            for name, s in plist:
                rows = (s.get("rows") or [])[:10]
                vals = []
                for row in rows:
                    v = None
                    for k in ("shotsOnGoal", "sog", "shots", "shotsOnGoalAgainst"):
                        if k in row and row[k] is not None:
                            v = row[k]
                            break
                    # also nested
                    if v is None:
                        continue
                    try:
                        vals.append(float(v))
                    except Exception:
                        continue
                if len(vals) < 5:
                    continue
                sample = vals[:7] if len(vals) >= 7 else vals
                for line in (1.5, 2.5, 3.5):
                    hits = sum(1 for v in sample if v > line)
                    if hits >= 6 and hits / len(sample) >= 0.85:
                        props.append(
                            {
                                "player": name,
                                "team": t,
                                "stat": "SOG",
                                "line": line,
                                "hits": f"{hits}/{len(sample)}",
                                "l": sample,
                                "miss": [v for v in sample if v <= line],
                                "tag": "KEEP" if hits == len(sample) else "RISK-KEEP",
                            }
                        )
        # dedupe softest KEEP per player
        best = {}
        for p in sorted(props, key=lambda x: (0 if x["tag"] == "KEEP" else 1, x["line"])):
            if p["player"] not in best:
                best[p["player"]] = p
        props = list(best.values())

        games.append(
            {
                "sport": "NHL",
                "game": f"{a['abbreviation']} @ {h['abbreviation']}",
                "names": f"{a['displayName']} @ {h['displayName']}",
                "start": e["date"],
                "tip": et_str(e["date"]),
                "details": details,
                "ou": ou,
                "ml": {"away": a_ml, "home": h_ml},
                "form": {
                    "away_w": a_w,
                    "home_w": h_w,
                    "away_gd": round(a_gd, 2),
                    "home_gd": round(h_gd, 2),
                    "away_l5": [int(r["m"]) for r in a_form[-5:]],
                    "home_l5": [int(r["m"]) for r in h_form[-5:]],
                },
                "plays": plays,
                "props": sorted(props, key=lambda p: (0 if p["tag"] == "KEEP" else 1, -p["line"]))[:8],
            }
        )
    return games


def soccer_board():
    path = "soccer/eng.1"
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={STAMP}")
    games = []
    for e in sb.get("events") or []:
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odds = (c.get("odds") or [None])[0] or {}
        a, h = away["team"], home["team"]
        state = (e.get("status") or {}).get("type", {}).get("state")
        # recent GF from schedule
        def gf_ga(tid):
            d = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/teams/{tid}/schedule")
            rows = []
            for ev in d.get("events") or []:
                comp = (ev.get("competitions") or [None])[0]
                if not comp or not (comp.get("status") or {}).get("type", {}).get("completed"):
                    continue
                me = next(x for x in comp["competitors"] if x["team"]["id"] == str(tid))
                opp = next(x for x in comp["competitors"] if x["team"]["id"] != str(tid))
                rows.append({"gf": score_of(me), "ga": score_of(opp), "w": score_of(me) > score_of(opp), "d": score_of(me) == score_of(opp)})
            return rows[-10:]

        a_rows, h_rows = gf_ga(a["id"]), gf_ga(h["id"])
        a_gf = [int(r["gf"]) for r in a_rows]
        h_gf = [int(r["gf"]) for r in h_rows]
        plays = []
        for label, abbr, gfs in (("away", a["abbreviation"], a_gf), ("home", h["abbreviation"], h_gf)):
            if not gfs:
                continue
            n = len(gfs)
            tt05 = sum(1 for g in gfs if g >= 1)
            tt15 = sum(1 for g in gfs if g >= 2)
            if tt05 >= 8:
                plays.append(
                    {
                        "pick": f"{abbr} TT O0.5",
                        "tag": "KEEP" if tt05 >= 9 else "RISK-KEEP",
                        "kind": "team_total",
                        "why": f"TT0.5 {tt05}/{n} GF={gfs[-5:]}",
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
        # DC / ML — only if home form actually supports; Spurs ice-cold GF gets CUT
        h_w = sum(1 for r in h_rows if r["w"])
        a_w = sum(1 for r in a_rows if r["w"])
        h_tt05 = sum(1 for g in h_gf if g >= 1)
        if h_w >= 6 and h_tt05 >= 7:
            plays.append(
                {
                    "pick": f"{h['abbreviation']} DC (1X)",
                    "tag": "RISK-KEEP",
                    "kind": "dc",
                    "why": f"home L10 W{h_w} TT0.5 {h_tt05}/10 — DC over 3-way ML",
                }
            )
        elif h_tt05 <= 6:
            plays.append(
                {
                    "pick": f"PASS {h['abbreviation']} ML/DC",
                    "tag": "PASS",
                    "kind": "cold_chalk",
                    "why": f"home TT0.5 only {h_tt05}/10 GF={h_gf[-5:]} — no Spurs-class cold chalk",
                }
            )
        # if already final, grade TT O0.5 and skip new plays
        final = None
        if state == "post":
            final = {
                "away": int(float(away.get("score") or 0)),
                "home": int(float(home.get("score") or 0)),
            }
            plays = []
            for abbr, sc in ((a["abbreviation"], final["away"]), (h["abbreviation"], final["home"])):
                plays.append(
                    {
                        "pick": f"{abbr} TT O0.5",
                        "tag": "GRADED-WIN" if sc >= 1 else "GRADED-LOSS",
                        "kind": "team_total",
                        "why": f"FT {final['away']}-{final['home']}",
                    }
                )
        games.append(
            {
                "sport": "EPL",
                "game": f"{a['abbreviation']} @ {h['abbreviation']}",
                "names": f"{a['displayName']} @ {h['displayName']}",
                "start": e["date"],
                "tip": et_str(e["date"]),
                "details": odds.get("details"),
                "ou": odds.get("overUnder"),
                "state": state,
                "final": final,
                "form": {"away_gf": a_gf, "home_gf": h_gf, "away_w": a_w, "home_w": h_w},
                "plays": plays,
            }
        )
    return games


def ncaam_board(sheets):
    path = "basketball/mens-college-basketball"
    sb = get(
        f"https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={STAMP}&groups=50&limit=300"
    )
    games = []
    for e in sb.get("events") or []:
        if e["status"]["type"].get("state") != "pre":
            continue
        c = e["competitions"][0]
        odds = (c.get("odds") or [{}])[0]
        details, ou = odds.get("details"), odds.get("overUnder")
        if not details and ou is None:
            continue
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        a, h = away["team"], home["team"]
        a_form = team_form(path, a["id"], 10)
        h_form = team_form(path, h["id"], 10)
        h_proj, a_proj, _ = predictor(path, e["id"])
        fav_abbr, fav_line = parse_fav(details)
        abs_line = abs(fav_line) if fav_line is not None else None
        model_fav = h["abbreviation"] if h_proj >= a_proj else a["abbreviation"]
        model_pct = max(h_proj, a_proj)
        fav_is_home = None
        if fav_abbr:
            fu = fav_abbr.upper()
            fav_is_home = fu == h["abbreviation"].upper() or h["abbreviation"].upper().startswith(fu[:3])
            if fu == a["abbreviation"].upper() or a["abbreviation"].upper().startswith(fu[:3]):
                fav_is_home = False
        market_fav = (h["abbreviation"] if fav_is_home else a["abbreviation"]) if fav_is_home is not None else None
        agree = market_fav == model_fav if market_fav else None
        fav_rows = h_form if fav_is_home else a_form
        dog_rows = a_form if fav_is_home else h_form
        if fav_is_home is None:
            fav_rows, dog_rows = h_form, a_form
        fc = sum(1 for r in fav_rows if abs_line and r["m"] > abs_line)
        fn = len(fav_rows)
        fw = sum(1 for r in fav_rows if r["w"])
        plays = []
        # NEB lesson: early season ≤80% model home chalk NOT cash spine
        # Spine bar: model ≥82% AND cover ≥7/8 AND abs_line ≤7.5 OR ML if teen
        if agree and abs_line is not None:
            if abs_line >= 20.5:
                if model_pct >= 95:
                    plays.append(
                        {
                            "pick": f"{model_fav} ML",
                            "tag": "LEAN",
                            "kind": "monster_ml",
                            "why": f"model {model_pct:.0f}% — ML only, no ≥20.5 spine",
                        }
                    )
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
                # cash spine bar after NEB (mid-number incl 8.5/9.5)
                if model_pct >= 82 and fc >= 7 and fw >= 7 and fn >= 7 and abs_line <= 7.5:
                    plays.append(
                        {
                            "pick": f"{market_fav} {fav_line}",
                            "tag": "KEEP",
                            "kind": "cash_spread",
                            "why": f"PASSES post-NEB bar: model {model_pct:.0f}% cover {fc}/{fn} W{fw}/{fn}",
                        }
                    )
                elif model_pct >= 80 and fc >= 6 and fw >= 6 and abs_line <= 8.5:
                    plays.append(
                        {
                            "pick": f"{market_fav} {fav_line}",
                            "tag": "RISK-KEEP",
                            "kind": "form_spread",
                            "why": f"RISK mid-number: model {model_pct:.0f}% cover {fc}/{fn} — CASH3 max, not 4-leg",
                        }
                    )
                elif model_pct >= 70:
                    plays.append(
                        {
                            "pick": f"{model_fav} ML",
                            "tag": "LEAN",
                            "kind": "win_first",
                            "why": f"model {model_pct:.0f}% — ML not spread spine",
                        }
                    )
            elif abs_line <= 2.0:
                plays.append(
                    {
                        "pick": "PASS",
                        "tag": "PASS",
                        "kind": "coin",
                        "why": f"coin {details} model {model_pct:.0f}% — NEB-night: no coins",
                    }
                )

        # totals
        n = min(10, len(a_form), len(h_form))
        ou_f = float(ou) if ou is not None else None
        if ou_f and n >= 7:
            combos = [a_form[-n:][i]["pf"] + h_form[-n:][i]["pf"] for i in range(n)]
            o_hits = sum(1 for x in combos if x > ou_f)
            u_hits = sum(1 for x in combos if x < ou_f)
            pace = sum(r["pf"] for r in a_form) / len(a_form) + sum(r["pf"] for r in h_form) / len(h_form)
            if o_hits >= 9 and pace >= ou_f + 8:
                plays.append(
                    {
                        "pick": f"OVER {ou_f}",
                        "tag": "RISK-KEEP",
                        "kind": "total",
                        "why": f"O {o_hits}/{n} pace≈{pace:.1f}",
                    }
                )
            elif u_hits >= 9 and pace <= ou_f - 5:
                plays.append(
                    {
                        "pick": f"UNDER {ou_f}",
                        "tag": "RISK-KEEP",
                        "kind": "total",
                        "why": f"U {u_hits}/{n} pace≈{pace:.1f}",
                    }
                )

        games.append(
            {
                "sport": "NCAAM",
                "game": f"{a['abbreviation']} @ {h['abbreviation']}",
                "names": f"{a['displayName']} @ {h['displayName']}",
                "start": e["date"],
                "tip": et_str(e["date"]),
                "details": details,
                "ou": ou,
                "model": {"home": h_proj, "away": a_proj, "fav": model_fav, "pct": model_pct},
                "market": {"fav": market_fav, "line": fav_line, "abs": abs_line, "agree": agree},
                "form": {
                    "fav_w": fw,
                    "fav_cover": f"{fc}/{fn}" if fn else None,
                    "away_l5": [int(r["m"]) for r in a_form[-5:]],
                    "home_l5": [int(r["m"]) for r in h_form[-5:]],
                },
                "plays": plays,
            }
        )
    return games


def build_tickets(nba, nhl, soccer, ncaam):
    """Win-first: short CASH tickets after disaster night."""
    tickets = {}

    # Soccer first (mandatory) — skip already graded finals
    soccer_keeps = []
    soccer_graded = []
    for g in soccer:
        for p in g["plays"]:
            if str(p["tag"]).startswith("GRADED"):
                soccer_graded.append((g, p))
            elif p["tag"] in ("KEEP", "RISK-KEEP") and g.get("state") != "post":
                soccer_keeps.append((g, p))
    tickets["SOCCER_CASH"] = soccer_keeps[:3]
    tickets["SOCCER_GRADED"] = soccer_graded

    # NBA dog alts + best props
    nba_sides = []
    nba_props = []
    for g in nba:
        for p in g["plays"]:
            if p["tag"] in ("KEEP", "RISK-KEEP") and p["pick"] != "PASS":
                nba_sides.append((g, p))
        for p in g.get("props") or []:
            if p["tag"] == "KEEP":
                nba_props.append((g, p))
    tickets["NBA_SIDES"] = nba_sides
    tickets["NBA_PROPS"] = nba_props[:6]

    # NHL: soft PLs + max 2 SOG
    nhl_sides = []
    nhl_sog = []
    for g in nhl:
        for p in g["plays"]:
            if p["tag"] in ("KEEP", "RISK-KEEP"):
                nhl_sides.append((g, p))
        for p in g.get("props") or []:
            if p["tag"] in ("KEEP", "RISK-KEEP") and p["stat"] == "SOG":
                nhl_sog.append((g, p))
    nhl_sog = sorted(nhl_sog, key=lambda x: (0 if x[1]["tag"] == "KEEP" else 1, x[1]["line"]))
    tickets["NHL_SIDES"] = nhl_sides[:4]
    tickets["NHL_SOG"] = nhl_sog[:2]  # SOG cap

    # NCAAM CASH3 max — only KEEP or best RISK under bar
    ncaam_cash = []
    for g in ncaam:
        for p in g["plays"]:
            if p["tag"] == "KEEP" and p["kind"] == "cash_spread":
                ncaam_cash.append((100, g, p))
            elif p["tag"] == "RISK-KEEP" and p["kind"] in ("form_spread", "teen_ml", "total"):
                score = 80 if p["kind"] == "form_spread" else 70
                if p["kind"] == "teen_ml":
                    score = 75 + (g["model"]["pct"] / 10)
                ncaam_cash.append((score, g, p))
    ncaam_cash.sort(key=lambda x: -x[0])
    used = set()
    cash3 = []
    for score, g, p in ncaam_cash:
        if g["game"] in used:
            continue
        if p["kind"] == "form_spread" and g["model"]["pct"] < 82:
            # allowed as RISK in CASH3 but prefer true KEEP first
            pass
        cash3.append((g, p))
        used.add(g["game"])
        if len(cash3) >= 3:
            break
    tickets["NCAAM_CASH3"] = cash3

    # ULTIMATE WIN3 / WIN4 — diversify sports, prefer best alt covers
    ultimate = []
    # 1 soccer TT
    for g, p in soccer_keeps:
        if "TT O0.5" in p["pick"]:
            ultimate.append(("EPL", g, p))
            break
    if not any(x[0] == "EPL" for x in ultimate) and soccer_keeps:
        ultimate.append(("EPL", soccer_keeps[0][0], soccer_keeps[0][1]))
    # Prefer dog alt with highest L10 cover proxy (UTAH 10/10 > WSH 7/10)
    if nba_sides:
        ranked = sorted(
            nba_sides,
            key=lambda gp: (
                0 if "15.5" in gp[1]["pick"] else 1,
                0 if "10/10" in gp[1].get("why", "") else 1,
                0 if "7/10" in gp[1].get("why", "") else 1,
            ),
        )
        ultimate.append(("NBA", ranked[0][0], ranked[0][1]))
        # second NBA dog alt as optional 5th later
        tickets["NBA_BEST_ALT"] = ranked[:2]
    elif nba_props:
        g, p = nba_props[0]
        ultimate.append(
            (
                "NBA",
                g,
                {
                    "pick": f"{p['player']} O{p['line']} {p['stat']}",
                    "tag": p["tag"],
                    "kind": "prop",
                    "why": p["hits"],
                },
            )
        )
    # NHL: prefer form ML with biggest W gap (COL 8 vs 3, FLA 7 vs 3)
    if nhl_sides:
        ranked_nhl = sorted(
            nhl_sides,
            key=lambda gp: (
                0 if gp[1]["kind"] == "form_ml" else 1,
                0 if "W8/10" in gp[1].get("why", "") else 1,
                0 if "W7/10" in gp[1].get("why", "") else 1,
            ),
        )
        ultimate.append(("NHL", ranked_nhl[0][0], ranked_nhl[0][1]))
        tickets["NHL_BEST"] = ranked_nhl[:3]
    # NCAAM CASH3 first leg only on ultimate (keep ticket short)
    if cash3:
        ultimate.append(("NCAAM", cash3[0][0], cash3[0][1]))
    tickets["ULTIMATE"] = ultimate
    return tickets


def render(nba, nhl, soccer, ncaam, tickets) -> str:
    now = datetime.now(CT).strftime("%Y-%m-%d %I:%M %p CT")
    lines = [
        f"THURSDAY WIN BOARD — {STAMP} ({now})",
        "Post-NEB rules: NCAAM CASH3 max · model≥82% for spread spines · soccer daily · SOG≤2 · dog alts on ≥9.5 NBA chalk",
        "",
        "========== THE WIN TICKET ==========",
    ]
    for i, (sport, g, p) in enumerate(tickets.get("ULTIMATE") or [], 1):
        lines.append(f"{i}. [{sport}] {p['pick']}  |  {g['tip']}  {g['names']}")
        lines.append(f"      board {g.get('details')} O/U {g.get('ou')}  [{p['tag']}] {p.get('why','')}")

    lines.append("")
    lines.append("=== SOCCER (mandatory) ===")
    for g in soccer:
        lines.append(f"{g['tip']} | {g['names']} | {g.get('details')} O/U {g.get('ou')}")
        lines.append(f"  GF away {g['form']['away_gf'][-5:]} home {g['form']['home_gf'][-5:]}")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")

    lines.append("")
    lines.append("=== NBA ===")
    for g in nba:
        lines.append(f"{g['tip']} | {g['names']} | {g['details']} O/U {g['ou']}")
        lines.append(
            f"  model {g['model']['fav']} {g['model']['pct']:.0f}% (H{g['model']['home']:.0f}/A{g['model']['away']:.0f}) · "
            f"fav cover {g['form']['fav_cover']} dog {g['form']['dog_cover']}"
        )
        lines.append(f"  L5 away {g['form']['away_l5']} home {g['form']['home_l5']}")
        for p in g["plays"]:
            lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")
        for p in (g.get("props") or [])[:6]:
            lines.append(f"  PROP [{p['tag']}] {p['hits']} {p['player']} O{p['line']} {p['stat']} miss={p['miss']}")

    lines.append("")
    lines.append("=== NHL ===")
    for g in nhl:
        lines.append(f"{g['tip']} | {g['names']} | {g.get('details')} O/U {g.get('ou')} ML A{g['ml']['away']}/H{g['ml']['home']}")
        lines.append(
            f"  form W away {g['form']['away_w']}/10 home {g['form']['home_w']}/10 · "
            f"GD {g['form']['away_gd']}/{g['form']['home_gd']}"
        )
        for p in g["plays"]:
            if p["tag"] in ("KEEP", "RISK-KEEP", "LEAN"):
                lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")
        for p in (g.get("props") or [])[:4]:
            lines.append(f"  SOG [{p['tag']}] {p['hits']} {p['player']} O{p['line']} miss={p['miss']}")

    lines.append("")
    lines.append("=== NCAAM (CASH3 MAX) ===")
    # only games with plays
    edged = [g for g in ncaam if any(p["tag"] in ("KEEP", "RISK-KEEP") for p in g["plays"])]
    edged.sort(key=lambda g: -g["model"]["pct"])
    for g in edged:
        lines.append(f"{g['tip']} | {g['names']} | {g['details']} O/U {g['ou']}")
        lines.append(
            f"  model {g['model']['fav']} {g['model']['pct']:.0f}% agree={g['market']['agree']} · "
            f"cover {g['form']['fav_cover']} W{g['form']['fav_w']}"
        )
        for p in g["plays"]:
            if p["tag"] != "PASS":
                lines.append(f"  [{p['tag']}] {p['pick']} — {p['why']}")
    lines.append("")
    lines.append("NCAAM CASH3:")
    for g, p in tickets.get("NCAAM_CASH3") or []:
        lines.append(f"  · {p['pick']} | {g['tip']} {g['names']} [{p['tag']}]")

    lines.append("")
    lines.append("=== PASSES / TRAPS ===")
    lines.append("  · Any NCAAM coin ≤2.5 — PASS (disaster night)")
    lines.append("  · NCAAM ≥20.5 spreads — ML only / skip")
    lines.append("  · NBA −10.5 chalk spreads as spines — use +15.5 dog alt or ML")
    lines.append("  · 3rd NHL SOG O1.5 on main ticket — BAN")
    lines.append("  · Stack soccer TT + −1.5 — BAN")
    return "\n".join(lines) + "\n"


def main() -> int:
    sheets = load_sheets()
    print("sheets", len(sheets))
    print("NBA...")
    nba = nba_board(sheets)
    print("NHL...")
    nhl = nhl_board(sheets)
    print("SOCCER...")
    soccer = soccer_board()
    print("NCAAM...")
    ncaam = ncaam_board(sheets)
    tickets = build_tickets(nba, nhl, soccer, ncaam)
    ser = {}
    for k, v in tickets.items():
        rows = []
        for item in v:
            if len(item) == 3 and isinstance(item[0], str):
                sport, g, p = item
            else:
                g, p = item
                sport = g.get("sport")
            pick = p.get("pick")
            if not pick and "player" in p:
                pick = f"{p['player']} O{p['line']} {p['stat']}"
            rows.append(
                {
                    "sport": sport,
                    "game": g["game"],
                    "tip": g["tip"],
                    "names": g["names"],
                    "pick": pick,
                    "tag": p.get("tag"),
                    "why": p.get("why") or p.get("hits"),
                }
            )
        ser[k] = rows
    payload = {
        "date": "2026-12-03",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "method": "post-NEB win board: NBA+NHL+EPL+NCAAM CASH3",
        "nba": nba,
        "nhl": nhl,
        "soccer": soccer,
        "ncaam": ncaam,
        "tickets": ser,
    }

    txt = render(nba, nhl, soccer, ncaam, tickets)
    (OUT / f"THURSDAY-WIN-{STAMP}.txt").write_text(txt)
    (OUT / f"THURSDAY-WIN-{STAMP}.json").write_text(json.dumps(payload, indent=2))
    print(txt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
