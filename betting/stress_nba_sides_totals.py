#!/usr/bin/env python3
"""
Stress-test today's NBA slate for:
  - Moneyline (ML)
  - Game totals (O/U)
  - Implied team totals (from spread + total)
  - First-half totals (posted proxy ≈ 0.525 * FG total; graded vs L10 1H scores)

Sources:
  - Hard Rock game lines via hr-web-YYYYMMDD.json (agentbets) when present
  - ESPN DraftKings consensus for full slate + ML prices
  - ESPN team schedules + game summaries for L10 FG / 1H scoring
  - injuries-YYYYMMDD.json for OUT/GTD tags

Usage:
  python3 betting/stress_nba_sides_totals.py
"""

from __future__ import annotations

import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

OUT = Path(__file__).resolve().parent
ET = ZoneInfo("America/New_York")
UA = {"User-Agent": "Mozilla/5.0 (compatible; ywp-nba-sides-totals/1.0)"}

# NBA 1H totals typically sit ~52–53% of FG total (slight over full-game pace early).
H1_FRAC = 0.525

ABBR_FIX = {
    "NO": "NOP",
    "NY": "NYK",
    "SA": "SAS",
    "GS": "GSW",
    "UTAH": "UTA",
    "WSH": "WAS",
}


def get_json(url: str) -> dict | list:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.loads(r.read().decode())


def close_odds(blk: dict | None, side: str) -> tuple[str | None, float | None]:
    s = (blk or {}).get(side) or {}
    c = s.get("close") or {}
    odds = c.get("odds")
    line = c.get("line")
    if isinstance(line, str):
        m = re.search(r"([+-]?\d+(?:\.\d+)?)", line.replace("o", "").replace("u", ""))
        line = float(m.group(1)) if m else None
    return odds, float(line) if line is not None else None


def parse_hr_total(s: str) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)", s or "")
    return float(m.group(1)) if m else None


def parse_hr_spread(s: str) -> float | None:
    m = re.search(r"([+-]?\d+(?:\.\d+)?)", (s or "").replace("★", ""))
    return float(m.group(1)) if m else None


def ml_to_int(s: str | None) -> int | None:
    if not s or s in {"—", "-", "★"}:
        return None
    s = s.replace("★", "").replace("−", "-").strip()
    try:
        return int(s)
    except ValueError:
        return None


def tag_clear(hits: int, n: int) -> str:
    if n < 5:
        return "THIN"
    rate = hits / n
    if hits == n:
        return "KEEP"
    if hits >= n - 1 and rate >= 0.85:
        return "RISK-KEEP"
    if rate >= 0.70:
        return "LEAN"
    if rate <= 0.30:
        return "FADE"
    return "PASS"


def team_abbr(comp: dict) -> str:
    return comp["team"]["abbreviation"]


def load_injuries(stamp: str) -> dict[str, list[dict]]:
    path = OUT / f"injuries-{stamp}.json"
    by: dict[str, list[dict]] = {}
    if not path.exists():
        return by
    rows = json.loads(path.read_text())
    if not isinstance(rows, list):
        return by
    for r in rows:
        t = (r.get("team") or "").upper()
        by.setdefault(t, []).append(r)
    return by


def outs_for(inj_by: dict[str, list[dict]], abbr: str) -> list[str]:
    keys = {abbr, ABBR_FIX.get(abbr, abbr)}
    # reverse map common ESPN vs injury file
    rev = {v: k for k, v in ABBR_FIX.items()}
    keys.add(rev.get(abbr, abbr))
    out = []
    for k in keys:
        for r in inj_by.get(k, []):
            if r.get("out") or str(r.get("status", "")).lower() in {"out", "injured"}:
                out.append(f"{r.get('name')} OUT")
            elif r.get("gtd") or "gtd" in str(r.get("status", "")).lower() or "question" in str(r.get("status", "")).lower():
                out.append(f"{r.get('name')} GTD")
    # dedupe
    seen = set()
    clean = []
    for x in out:
        if x not in seen:
            seen.add(x)
            clean.append(x)
    return clean


def fetch_team_l10(team_id: str, cache: dict) -> dict:
    if team_id in cache:
        return cache[team_id]
    sched = get_json(
        f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{team_id}/schedule"
    )
    done = []
    for e in sched.get("events") or []:
        comps = e.get("competitions") or []
        if not comps:
            continue
        c = comps[0]
        st = (c.get("status") or {}).get("type") or {}
        if not st.get("completed"):
            continue
        me = next(x for x in c["competitors"] if x["team"]["id"] == str(team_id) or x["id"] == str(team_id) or x["team"].get("id") == team_id)
        opp = next(x for x in c["competitors"] if x is not me and x["team"]["id"] != me["team"]["id"])
        # score may be dict
        def score_of(x):
            sc = x.get("score")
            if isinstance(sc, dict):
                return float(sc.get("value") or sc.get("displayValue") or 0)
            return float(sc or 0)

        pf = score_of(me)
        pa = score_of(opp)
        won = pf > pa
        done.append(
            {
                "event_id": e["id"],
                "date": e.get("date"),
                "opp": opp["team"]["abbreviation"],
                "home": me.get("homeAway") == "home",
                "pf": pf,
                "pa": pa,
                "won": won,
                "margin": pf - pa,
            }
        )
    # chronological oldest→newest in ESPN; take last 10 completed
    done = done[-10:]
    # pull 1H for those events
    for g in done:
        try:
            sm = get_json(
                f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={g['event_id']}"
            )
            comps = ((sm.get("header") or {}).get("competitions") or [])
            if not comps:
                continue
            for x in comps[0].get("competitors") or []:
                if x["team"]["id"] == str(team_id) or x["team"].get("id") == team_id:
                    ls = x.get("linescores") or []
                    if len(ls) >= 2:
                        q1 = float(ls[0].get("displayValue") or 0)
                        q2 = float(ls[1].get("displayValue") or 0)
                        g["h1"] = q1 + q2
                    break
            # also grab opponent 1H for game total 1H later via pairing
            for x in comps[0].get("competitors") or []:
                if x["team"]["id"] != str(team_id) and x["team"].get("id") != team_id:
                    ls = x.get("linescores") or []
                    if len(ls) >= 2:
                        q1 = float(ls[0].get("displayValue") or 0)
                        q2 = float(ls[1].get("displayValue") or 0)
                        g["opp_h1"] = q1 + q2
                    break
        except Exception:
            continue
    cache[team_id] = {
        "games": done,
        "abbr": (sched.get("team") or {}).get("abbreviation"),
        "name": (sched.get("team") or {}).get("displayName"),
    }
    return cache[team_id]


def grade_side(vals: list[float], line: float, over: bool = True) -> tuple[int, int, list[float]]:
    hits = 0
    misses = []
    for v in vals:
        ok = v > line if over else v < line
        # push on exact half-lines rare for int scores vs .5
        if abs(v - line) < 1e-9:
            continue
        if ok:
            hits += 1
        else:
            misses.append(v)
    n = len([v for v in vals if abs(v - line) >= 1e-9])
    return hits, n, misses


def main() -> int:
    day = datetime.now(ET).date()
    stamp = day.strftime("%Y%m%d")
    iso = day.isoformat()

    sb = get_json(
        f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={stamp}"
    )
    events = sb.get("events") or []

    hr_path = OUT / f"hr-web-{stamp}.json"
    hr_by_game: dict[str, dict] = {}
    if hr_path.exists():
        hr = json.loads(hr_path.read_text())
        for r in hr.get("game_lines") or []:
            if r.get("sport") != "nba":
                continue
            # key by short names inside full names
            hr_by_game[r.get("game", "").lower()] = r

    inj_by = load_injuries(stamp)
    team_cache: dict = {}

    board: list[dict] = []

    for e in events:
        c = (e.get("competitions") or [None])[0]
        if not c:
            continue
        away = next(x for x in c["competitors"] if x["homeAway"] == "away")
        home = next(x for x in c["competitors"] if x["homeAway"] == "home")
        a_abbr = team_abbr(away)
        h_abbr = team_abbr(home)
        a_id = away["team"]["id"]
        h_id = home["team"]["id"]
        status = ((c.get("status") or {}).get("type") or {}).get("name")
        start = e.get("date")

        odds = (c.get("odds") or [{}])[0]
        ml = odds.get("moneyline") or {}
        tot = odds.get("total") or {}
        ps = odds.get("pointSpread") or {}
        a_ml, _ = close_odds(ml, "away")
        h_ml, _ = close_odds(ml, "home")
        _, a_spr = close_odds(ps, "away")
        _, h_spr = close_odds(ps, "home")
        o_price, o_line = close_odds(tot, "over")
        u_price, u_line = close_odds(tot, "under")
        espn_total = odds.get("overUnder")
        if espn_total is None:
            espn_total = o_line or u_line
        espn_spread_home = h_spr if h_spr is not None else odds.get("spread")
        # normalize: home spread negative if favorite
        if espn_spread_home is None and a_spr is not None:
            espn_spread_home = -a_spr

        # Match HR
        full = f"{away['team']['displayName']} @ {home['team']['displayName']}".lower()
        hr = hr_by_game.get(full)
        if not hr:
            # fuzzy
            for k, v in hr_by_game.items():
                if a_abbr.lower() in k or away["team"]["name"].lower() in k:
                    if h_abbr.lower() in k or home["team"]["name"].lower() in k:
                        hr = v
                        break

        source = "espn_dk"
        espn_total_raw = float(espn_total) if espn_total is not None else None
        espn_spread_raw = float(espn_spread_home) if espn_spread_home is not None else None
        if hr:
            source = "hr+espn"
            hr_total = parse_hr_total(hr.get("total") or "")
            hr_hspr = parse_hr_spread(hr.get("home_spread") or "")
            # Reject mirror garbage (e.g. NY@MIL total parsed as "+7.5")
            if hr_total is not None and 160 <= hr_total <= 280:
                espn_total = hr_total
            else:
                espn_total = espn_total_raw
                if hr_total is not None:
                    source = "espn_dk+hr_ml"
            if hr_hspr is not None and abs(hr_hspr) <= 30:
                # If mirror put away spread into home_spread field wrongly, cross-check ESPN
                if espn_spread_raw is not None and abs(hr_hspr - espn_spread_raw) <= 3.0:
                    espn_spread_home = hr_hspr
                elif espn_spread_raw is None:
                    espn_spread_home = hr_hspr
                else:
                    # Prefer ESPN when mismatch > 3 (broken row)
                    espn_spread_home = espn_spread_raw
                    source = "espn_dk+hr_ml"
            a_ml = hr.get("away_ml") or a_ml
            h_ml = hr.get("home_ml") or h_ml

        if espn_total is None or espn_spread_home is None:
            board.append(
                {
                    "game": f"{a_abbr} @ {h_abbr}",
                    "error": "missing lines",
                    "status": status,
                }
            )
            continue

        total = float(espn_total)
        home_spread = float(espn_spread_home)
        # implied team totals: home = total/2 - spread/2 ; away = total/2 + spread/2
        # when home_spread = -7.5 (home favored), home TT = total/2 - (-7.5)/2 = total/2 + 3.75
        home_tt = total / 2 - home_spread / 2
        away_tt = total / 2 + home_spread / 2
        h1_line = round(total * H1_FRAC * 2) / 2  # nearest .0/.5

        # fav ML
        if home_spread < 0:
            fav, dog, fav_ml, dog_ml, fav_is_home = h_abbr, a_abbr, h_ml, a_ml, True
            fav_spread = home_spread
        elif home_spread > 0:
            fav, dog, fav_ml, dog_ml, fav_is_home = a_abbr, h_abbr, a_ml, h_ml, False
            fav_spread = -home_spread
        else:
            fav, dog, fav_ml, dog_ml, fav_is_home = h_abbr, a_abbr, h_ml, a_ml, True
            fav_spread = 0.0

        a_l10 = fetch_team_l10(a_id, team_cache)
        h_l10 = fetch_team_l10(h_id, team_cache)
        a_games = a_l10["games"]
        h_games = h_l10["games"]

        a_pf = [g["pf"] for g in a_games]
        h_pf = [g["pf"] for g in h_games]
        a_pa = [g["pa"] for g in a_games]
        h_pa = [g["pa"] for g in h_games]
        # paired proxy game totals = own PF + opp PA? Better: own PF L10 avg + opp PF L10 avg (independent)
        # Strict L5/L10 "combo" used historically: sum of each team's own PF series (same-index pair of independent samples)
        n_pair = min(len(a_pf), len(h_pf), 10)
        combos = [a_pf[-n_pair:][i] + h_pf[-n_pair:][i] for i in range(n_pair)]
        # also defensive context: opponent allows
        a_avg_pf = sum(a_pf[-10:]) / max(1, len(a_pf[-10:]))
        h_avg_pf = sum(h_pf[-10:]) / max(1, len(h_pf[-10:]))
        a_avg_pa = sum(a_pa[-10:]) / max(1, len(a_pa[-10:]))
        h_avg_pa = sum(h_pa[-10:]) / max(1, len(h_pa[-10:]))
        pace_proxy = (a_avg_pf + h_avg_pf + a_avg_pa + h_avg_pa) / 2  # ≈ expected total

        o_hits, o_n, o_miss = grade_side(combos, total, over=True)
        u_hits, u_n, u_miss = grade_side(combos, total, over=False)

        # team totals vs implied
        att_o, att_n, att_miss = grade_side(a_pf[-10:], away_tt, over=True)
        att_u, _, _ = grade_side(a_pf[-10:], away_tt, over=False)
        htt_o, htt_n, htt_miss = grade_side(h_pf[-10:], home_tt, over=True)
        htt_u, _, _ = grade_side(h_pf[-10:], home_tt, over=False)

        # 1H team halves → game 1H total proxy
        a_h1 = [g["h1"] for g in a_games if "h1" in g][-10:]
        h_h1 = [g["h1"] for g in h_games if "h1" in g][-10:]
        n_h1 = min(len(a_h1), len(h_h1))
        h1_combos = [a_h1[-n_h1:][i] + h_h1[-n_h1:][i] for i in range(n_h1)]
        h1_o, h1_n, h1_miss = grade_side(h1_combos, h1_line, over=True)
        h1_u, _, _ = grade_side(h1_combos, h1_line, over=False)

        # ML form
        fav_games = h_games if fav_is_home else a_games
        dog_games = a_games if fav_is_home else h_games
        fav_w = sum(1 for g in fav_games[-10:] if g["won"])
        fav_n = len(fav_games[-10:])
        fav_margins = [g["margin"] for g in fav_games[-10:]]
        avg_margin = sum(fav_margins) / max(1, len(fav_margins))
        # cover rate vs today's spread magnitude
        cover_hits = sum(1 for m in fav_margins if m > abs(fav_spread))
        cover_n = len(fav_margins)

        a_outs = outs_for(inj_by, a_abbr)
        h_outs = outs_for(inj_by, h_abbr)
        fav_outs = h_outs if fav_is_home else a_outs
        dog_outs = a_outs if fav_is_home else h_outs

        # ML decision rules (hard gates style)
        juice = abs(ml_to_int(fav_ml) or 0)
        ml_tag = "PASS"
        ml_pick = None
        ml_note = []
        fav_star_out = any(
            any(
                star in x
                for star in (
                    "Cunningham",
                    "Edwards",
                    "Gilgeous",
                    "Joki",
                    "Doncic",
                    "Tatum",
                    "Wembanyama",
                    "Brown Out",
                    "Jaylen Brown",
                    "Haliburton",
                    "Banchero",
                    "Towns",
                    "Brunson",
                )
            )
            for x in fav_outs
            if x.endswith("OUT")
        )
        dog_star_out = any(
            any(
                star in x
                for star in (
                    "Cunningham",
                    "Edwards",
                    "Gilgeous",
                    "Joki",
                    "Doncic",
                    "Tatum",
                    "Wembanyama",
                    "Jaylen Brown",
                    "Haliburton",
                    "Banchero",
                    "Towns",
                    "Brunson",
                    "Williamson",
                    "Holmgren",
                    "Jalen Williams",
                    "LaVine",
                    "Leonard",
                )
            )
            for x in dog_outs
            if x.endswith("OUT")
        )

        dog_gtd_n = sum(1 for x in dog_outs if x.endswith("GTD"))
        if juice >= 400 or abs(fav_spread) >= 9.5:
            # mega chalk — prefer dog alt / skip ML spine
            ml_tag = "SKIP-JUICE"
            ml_note.append(f"fav ML {fav_ml} / spr {fav_spread} — juice chalk not SAFE ML spine")
            if abs(fav_spread) >= 9.5 and dog_gtd_n < 3 and not dog_star_out:
                ml_pick = f"{dog} +{abs(fav_spread):.1f}"
                ml_tag = "DOG-ALT"
                ml_note.append("big chalk → dog alt preferred over ML")
            elif abs(fav_spread) >= 9.5 and (dog_gtd_n >= 3 or dog_star_out):
                # chalk juice but dog is crippled — no dog-alt; still refuse mega-juice ML spine
                if juice >= 350:
                    ml_pick = f"{fav} -{abs(fav_spread):.1f}"
                    ml_tag = "PASS"
                    ml_note.append("dog depleted → skip juice ML; spread only if forced")
                else:
                    ml_pick = f"{fav} ML ({fav_ml})"
                    ml_tag = "RISK-KEEP"
                    ml_note.append("dog depleted/GTD-heavy → fav ML RISK only")
            else:
                ml_pick = f"{fav} ML ({fav_ml})"
        elif fav_star_out:
            ml_tag = "CUT"
            ml_pick = f"{fav} ML ({fav_ml})"
            ml_note.append("FAV star OUT — no ML spine")
        elif fav_w >= 8 and fav_n >= 10 and avg_margin >= 6 and juice < 350:
            ml_tag = "KEEP"
            ml_pick = f"{fav} ML ({fav_ml})"
        elif fav_w >= 7 and avg_margin >= 4:
            ml_tag = "RISK-KEEP"
            ml_pick = f"{fav} ML ({fav_ml})"
        elif fav_w <= 4:
            ml_tag = "FADE-FAV"
            ml_pick = f"{dog} ML ({dog_ml})"
            ml_note.append(f"fav only {fav_w}/{fav_n} L10")
        else:
            ml_tag = "PASS"
            ml_pick = f"{fav} ML ({fav_ml})"
            ml_note.append("coin / mid form")

        if dog_star_out and ml_tag in {"PASS", "FADE-FAV"} and juice < 350 and not fav_star_out:
            ml_tag = "RISK-KEEP"
            ml_pick = f"{fav} ML ({fav_ml})"
            ml_note.append("DOG star OUT supports fav ML")

        if fav_outs:
            ml_note.append("FAV outs: " + "; ".join(fav_outs[:6]))
            if ml_tag == "KEEP":
                ml_tag = "RISK-KEEP"
        if dog_outs:
            ml_note.append("DOG outs: " + "; ".join(dog_outs[:6]))

        # Totals decision
        margin_vs = pace_proxy - total
        if o_hits >= o_n - 0 and o_n >= 8 and margin_vs >= 3:
            tot_side, tot_tag = "OVER", tag_clear(o_hits, o_n)
        elif u_hits >= u_n - 0 and u_n >= 8 and margin_vs <= -3:
            tot_side, tot_tag = "UNDER", tag_clear(u_hits, u_n)
        elif o_hits / max(1, o_n) >= 0.7 and margin_vs > 0:
            tot_side, tot_tag = "OVER", tag_clear(o_hits, o_n)
        elif u_hits / max(1, u_n) >= 0.7 and margin_vs < 0:
            tot_side, tot_tag = "UNDER", tag_clear(u_hits, u_n)
        else:
            # pick stronger side
            if o_hits >= u_hits:
                tot_side, tot_tag = "OVER", tag_clear(o_hits, o_n)
            else:
                tot_side, tot_tag = "UNDER", tag_clear(u_hits, u_n)
            if tot_tag == "KEEP":
                tot_tag = "LEAN"

        # Team total picks (best clear per game)
        tt_cands = [
            (f"{a_abbr} TT O{away_tt:.1f}", att_o, att_n, att_miss, a_avg_pf - away_tt),
            (f"{a_abbr} TT U{away_tt:.1f}", att_u, att_n, [v for v in a_pf[-10:] if v > away_tt], away_tt - a_avg_pf),
            (f"{h_abbr} TT O{home_tt:.1f}", htt_o, htt_n, htt_miss, h_avg_pf - home_tt),
            (f"{h_abbr} TT U{home_tt:.1f}", htt_u, htt_n, [v for v in h_pf[-10:] if v > home_tt], home_tt - h_avg_pf),
        ]
        tt_cands.sort(key=lambda x: (x[1] / max(1, x[2]), x[4]), reverse=True)
        best_tt = tt_cands[0]
        tt_tag = tag_clear(best_tt[1], best_tt[2])

        # 1H
        if h1_o / max(1, h1_n) >= h1_u / max(1, h1_n):
            h1_side, h1_hits, h1_misses = "OVER", h1_o, h1_miss
        else:
            h1_side, h1_hits, h1_misses = "UNDER", h1_u, [v for v in h1_combos if v > h1_line]
        h1_tag = tag_clear(h1_hits, h1_n)
        # 1H is higher variance → demote KEEP to RISK-KEEP
        if h1_tag == "KEEP":
            h1_tag = "RISK-KEEP"

        row = {
            "game": f"{a_abbr} @ {h_abbr}",
            "start": start,
            "status": status,
            "source": source,
            "hr_confirmed": bool(hr),
            "spread": f"{h_abbr} {home_spread:+.1f}" if home_spread != 0 else "PK",
            "total": total,
            "ml": {"away": a_ml, "home": h_ml},
            "fav": fav,
            "dog": dog,
            "fav_spread": fav_spread,
            "implied_tt": {"away": round(away_tt, 1), "home": round(home_tt, 1)},
            "h1_line_proxy": h1_line,
            "h1_note": f"proxy {H1_FRAC:.3f}*FG; confirm HR 1H number before bet",
            "form": {
                "away_pf_l10": a_pf[-10:],
                "home_pf_l10": h_pf[-10:],
                "away_avg_pf": round(a_avg_pf, 1),
                "home_avg_pf": round(h_avg_pf, 1),
                "away_avg_pa": round(a_avg_pa, 1),
                "home_avg_pa": round(h_avg_pa, 1),
                "pace_proxy": round(pace_proxy, 1),
                "combos": combos,
                "fav_w_l10": f"{fav_w}/{fav_n}",
                "fav_avg_margin": round(avg_margin, 1),
                "fav_cover_abs_spread": f"{cover_hits}/{cover_n}",
                "h1_combos": h1_combos,
            },
            "injuries": {"away": a_outs, "home": h_outs},
            "markets": {
                "ml": {
                    "pick": ml_pick,
                    "tag": ml_tag,
                    "notes": ml_note,
                },
                "game_total": {
                    "pick": f"{tot_side} {total}",
                    "tag": tot_tag,
                    "over_hits": f"{o_hits}/{o_n}",
                    "under_hits": f"{u_hits}/{u_n}",
                    "misses": o_miss if tot_side == "OVER" else u_miss,
                    "pace_vs_line": round(margin_vs, 1),
                },
                "team_total": {
                    "pick": best_tt[0],
                    "tag": tt_tag,
                    "hits": f"{best_tt[1]}/{best_tt[2]}",
                    "misses": best_tt[3][:5],
                    "cushion_avg": round(best_tt[4], 1),
                    "all": [
                        {"pick": p, "hits": f"{h}/{n}", "tag": tag_clear(h, n), "edge": round(e, 1)}
                        for p, h, n, _, e in tt_cands
                    ],
                },
                "first_half_total": {
                    "pick": f"1H {h1_side} {h1_line}",
                    "tag": h1_tag,
                    "hits": f"{h1_hits}/{h1_n}",
                    "misses": h1_misses[:5],
                    "proxy": True,
                },
            },
        }
        board.append(row)
        print(f"graded {row['game']} source={source} tot={total} spr={home_spread}")

    # Rank actionable
    keep = []
    risk = []
    for r in board:
        if "markets" not in r:
            continue
        for mk, mv in r["markets"].items():
            entry = {
                "game": r["game"],
                "market": mk,
                "pick": mv["pick"],
                "tag": mv["tag"],
                "hr": r["hr_confirmed"],
                "extra": {k: v for k, v in mv.items() if k not in {"pick", "tag"}},
            }
            if mv["tag"] in {"KEEP", "DOG-ALT"}:
                keep.append(entry)
            elif mv["tag"] in {"RISK-KEEP", "LEAN"}:
                risk.append(entry)
            # CUT/SKIP still listed in game-by-game only

    payload = {
        "date": iso,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "method": "espn_l10_pf_h1 + hr-web lines + implied TT + 1H proxy",
        "n_games": len(board),
        "board": board,
        "keep": keep,
        "risk_keep": risk,
        "rules": [
            "Mega-fav ML (-400+) = SKIP / prefer dog alt",
            "Team totals implied from spread+total — confirm posted TT on HR",
            "1H line is PROXY (0.525*FG) — confirm HR 1H before betting",
            "Game total graded on paired L10 PF sums (independent samples)",
            "No SAFE spine on 1H (auto demote KEEP→RISK-KEEP)",
        ],
    }

    js = OUT / f"NBA-SIDES-TOTALS-STRESS-{stamp}.json"
    tx = OUT / f"NBA-SIDES-TOTALS-STRESS-{stamp}.txt"
    js.write_text(json.dumps(payload, indent=2))
    tx.write_text(render(payload))
    print(f"wrote {tx}")
    print(f"wrote {js}")
    return 0


def render(payload: dict) -> str:
    lines = [
        f"NBA SIDES / TOTALS STRESS — {payload['date']}",
        f"method: {payload['method']}",
        f"games: {payload['n_games']}",
        "Markets: ML · Game O/U · Team totals (implied) · 1H totals (proxy)",
        "HR = hardrockbet via agentbets mirror when present; else ESPN DK consensus research.",
        "",
        "=== RULES ===",
    ]
    for r in payload["rules"]:
        lines.append(f"  · {r}")
    lines.append("")
    lines.append("=== KEEP / DOG-ALT ===")
    if not payload["keep"]:
        lines.append("  (none cleared KEEP)")
    for k in payload["keep"]:
        hr = "HR" if k["hr"] else "ESPN"
        lines.append(f"  [{k['tag']}] {k['game']} · {k['pick']} · {k['market']} · {hr}")
        extra = k.get("extra") or {}
        if "hits" in extra:
            lines.append(f"         hits={extra['hits']} misses={extra.get('misses')}")
        if "over_hits" in extra:
            lines.append(
                f"         O={extra['over_hits']} U={extra['under_hits']} pace_vs={extra.get('pace_vs_line')} miss={extra.get('misses')}"
            )
        if "notes" in extra and extra["notes"]:
            lines.append(f"         notes={'; '.join(extra['notes'])}")
    lines.append("")
    lines.append("=== RISK-KEEP / LEAN ===")
    for k in payload["risk_keep"]:
        hr = "HR" if k["hr"] else "ESPN"
        lines.append(f"  [{k['tag']}] {k['game']} · {k['pick']} · {k['market']} · {hr}")
        extra = k.get("extra") or {}
        if "hits" in extra:
            lines.append(f"         hits={extra['hits']} cush={extra.get('cushion_avg')} miss={extra.get('misses')}")
        if "over_hits" in extra:
            lines.append(
                f"         O={extra['over_hits']} U={extra['under_hits']} pace_vs={extra.get('pace_vs_line')}"
            )
        if "notes" in extra and extra["notes"]:
            lines.append(f"         notes={'; '.join(extra['notes'])}")

    lines.append("")
    lines.append("=== GAME-BY-GAME ===")
    for r in payload["board"]:
        if "markets" not in r:
            lines.append(f"\n{r.get('game')} ERROR {r.get('error')}")
            continue
        lines.append("")
        lines.append(
            f"{r['game']} | {r['spread']} | O/U {r['total']} | ML {r['ml']['away']}/{r['ml']['home']} | src={r['source']} hr={r['hr_confirmed']}"
        )
        f = r["form"]
        lines.append(
            f"  form: {r['game'].split('@')[0].strip()} PF L10 avg {f['away_avg_pf']} (PA {f['away_avg_pa']}) · "
            f"{r['game'].split('@')[1].strip()} PF L10 avg {f['home_avg_pf']} (PA {f['home_avg_pa']}) · pace_proxy {f['pace_proxy']}"
        )
        lines.append(
            f"  fav {r['fav']} L10 {f['fav_w_l10']} avg_margin {f['fav_avg_margin']} cover_vs_|spr| {f['fav_cover_abs_spread']}"
        )
        lines.append(f"  implied TT: away {r['implied_tt']['away']} · home {r['implied_tt']['home']} · 1H proxy {r['h1_line_proxy']}")
        if r["injuries"]["away"] or r["injuries"]["home"]:
            lines.append(f"  outs A: {r['injuries']['away'][:8]}")
            lines.append(f"  outs H: {r['injuries']['home'][:8]}")
        m = r["markets"]
        lines.append(f"  ML     [{m['ml']['tag']}] {m['ml']['pick']} :: {'; '.join(m['ml']['notes']) or '-'}")
        gt = m["game_total"]
        lines.append(
            f"  TOTAL  [{gt['tag']}] {gt['pick']} :: O {gt['over_hits']} / U {gt['under_hits']} · pace_vs {gt['pace_vs_line']} · miss {gt['misses']}"
        )
        tt = m["team_total"]
        lines.append(
            f"  TT     [{tt['tag']}] {tt['pick']} :: {tt['hits']} cush {tt['cushion_avg']} miss {tt['misses']}"
        )
        for alt in tt["all"][1:3]:
            lines.append(f"         alt [{alt['tag']}] {alt['pick']} {alt['hits']} edge {alt['edge']}")
        h1 = m["first_half_total"]
        lines.append(
            f"  1H     [{h1['tag']}] {h1['pick']} :: {h1['hits']} miss {h1['misses']} · CONFIRM HR LINE"
        )
        lines.append(f"  PF L10 away {f['away_pf_l10']}")
        lines.append(f"  PF L10 home {f['home_pf_l10']}")
        lines.append(f"  combo L{len(f['combos'])} {f['combos']}")
        lines.append(f"  1H combo L{len(f['h1_combos'])} {f['h1_combos']}")

    lines.append("")
    lines.append("=== END ===")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
