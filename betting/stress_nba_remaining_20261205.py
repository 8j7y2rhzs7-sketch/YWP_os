#!/usr/bin/env python3
"""Thorough NBA remaining slate — 2026-12-05 BOS@DET + MEM@POR. Gate sheets + live ESPN."""
from __future__ import annotations

import json
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
STAMP = "20261205"
SHEETS = Path("/cursor/stores/self/betting/GATE_SHEETS_20261205.json")
OUT = Path("/workspace/betting/SATURDAY-NBA-REMAINING-20261205.txt")

# Soft floors banned (ACCURACY_RULES)
MIN_LINE = {"PTS": 9.5, "REB": 4.5, "AST": 2.5, "3PT": 1.5}
STAT_LINES = {
    "PTS": [9.5, 12.5, 14.5, 16.5, 18.5, 20.5, 22.5, 24.5, 26.5, 28.5, 30.5],
    "REB": [4.5, 5.5, 6.5, 7.5, 8.5, 9.5, 10.5, 11.5, 12.5],
    "AST": [2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5],
    "3PT": [1.5, 2.5, 3.5],
}
STAT_KEY = {
    "PTS": "points",
    "REB": "totalRebounds",
    "AST": "assists",
    "3PT": "threes",
}


def get(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def et_tip(iso: str) -> str:
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(ET)
    return dt.strftime("%-I:%M %p ET")


def fnum(v):
    if v is None:
        return None
    try:
        return float(str(v).split("-")[0])
    except Exception:
        return None


def parse_row(row: dict) -> dict:
    th = row.get("threePointFieldGoalsMade-threePointFieldGoalsAttempted") or row.get("threePointFieldGoalsMade")
    return {
        "min": fnum(row.get("minutes")),
        "PTS": fnum(row.get("points")),
        "REB": fnum(row.get("totalRebounds")),
        "AST": fnum(row.get("assists")),
        "STL": fnum(row.get("steals")),
        "BLK": fnum(row.get("blocks")),
        "3PT": fnum(th),
    }


def hit_rate(vals, line):
    if not vals:
        return 0, 0
    hits = sum(1 for v in vals if v is not None and v > line)
    return hits, len(vals)


def grade_player(name, team, rows, outs):
    """rows newest-first. Dual-window + minutes gate."""
    if name in outs:
        return []
    parsed = [parse_row(r) for r in rows]
    parsed = [p for p in parsed if p["min"] is not None]
    if len(parsed) < 5:
        return []
    l7 = parsed[:7]
    season = parsed  # sheet often ~12-22; treat full sheet as season window
    avg_min = sum(p["min"] for p in l7) / len(l7)
    cliff = sum(1 for p in season if p["min"] < 22)
    plays = []
    for stat, lines in STAT_LINES.items():
        if stat in ("STL", "BLK"):
            continue
        l7_vals = [p[stat] for p in l7 if p[stat] is not None]
        s_vals = [p[stat] for p in season if p[stat] is not None]
        if len(l7_vals) < 5 or len(s_vals) < 5:
            continue
        for line in lines:
            if line < MIN_LINE[stat]:
                continue
            h7, n7 = hit_rate(l7_vals, line)
            hs, ns = hit_rate(s_vals, line)
            if h7 / n7 < 0.85:
                continue
            season_pct = hs / ns
            # dual-window KEEP
            tag = None
            if h7 >= 6 and h7 == n7 and season_pct >= 0.75 and avg_min >= 24:
                tag = "KEEP"
            elif h7 >= 6 and season_pct >= 0.70 and avg_min >= 22:
                tag = "RISK-KEEP"
            elif h7 >= 5 and h7 / n7 >= 0.85:
                tag = "LEAN"
            else:
                continue
            if avg_min < 24 and tag == "KEEP":
                tag = "RISK-KEEP"
            if cliff >= 3 and tag == "KEEP":
                tag = "RISK-KEEP"
            # hot drift shave note
            l7_mean = sum(l7_vals) / len(l7_vals)
            s_mean = sum(s_vals) / len(s_vals)
            drift = l7_mean - s_mean
            plays.append(
                {
                    "player": name,
                    "team": team,
                    "stat": stat,
                    "line": line,
                    "tag": tag,
                    "l7": f"{h7}/{n7}",
                    "season": f"{hs}/{ns} ({season_pct:.0%})",
                    "l7_vals": l7_vals,
                    "avg_min": round(avg_min, 1),
                    "drift": round(drift, 1),
                    "cliff": cliff,
                    "miss_l7": [v for v in l7_vals if v <= line],
                }
            )
    # keep highest line per (player,stat,tag-tier)
    best = {}
    order = {"KEEP": 0, "RISK-KEEP": 1, "LEAN": 2}
    for p in sorted(plays, key=lambda x: (order[x["tag"]], -x["line"])):
        k = (p["player"], p["stat"])
        if k not in best:
            best[k] = p
        elif order[p["tag"]] < order[best[k]["tag"]]:
            best[k] = p
        elif p["tag"] == best[k]["tag"] and p["line"] > best[k]["line"]:
            best[k] = p
    return list(best.values())


def opp_allow(sheets, opp_abbr, stat, n=10):
    """Average opponent category allowed = sum of that team's players' prints... 
    Better: use opposing team game totals from schedule box approximations via sheets of that team.
    Proxy: mean of top-rotation players' opponents... Simpler proxy from team schedule PF against.
    Use ESPN team stats if available; else mean REB/AST/PTS of opp's recent games from scoreboard logs.
    """
    # Aggregate from all sheeted players on opp in each shared event is hard.
    # Use team schedule scores + approximate via roster means of opp facing...
    # Practical: average of opp players' own production is NOT allow rate.
    # Fetch last games opponents scored against via team schedule + competitor scores only for PTS.
    # For REB/AST allow: average sum of sheeted opp players is wrong.
    # Use ESPN team leaders opponent... fallback: league-ish from recent opp game totals.
    path = "basketball/nba"
    # find team id from any sheeted player
    tid = None
    for s in sheets.values():
        if s.get("sport") == "nba" and s.get("team") == opp_abbr:
            # get from athlete — skip
            pass
    # schedule by abbreviation lookup
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/teams")
    for t in (sb.get("sports") or [{}])[0].get("leagues", [{}])[0].get("teams", []):
        team = t.get("team") or {}
        if team.get("abbreviation") == opp_abbr:
            tid = team.get("id")
            break
    if not tid:
        return None
    sched = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/teams/{tid}/schedule")
    # For PTS allow: points scored by opponents
    allowed_pts = []
    margins = []
    for e in sched.get("events") or []:
        c = (e.get("competitions") or [None])[0]
        if not c or not c.get("status", {}).get("type", {}).get("completed"):
            continue
        me = next(x for x in c["competitors"] if x["team"]["id"] == str(tid))
        opp = next(x for x in c["competitors"] if x["team"]["id"] != str(tid))
        try:
            allowed_pts.append(float(opp.get("score") or opp.get("score", {}).get("value") or 0))
            # score may be string
        except Exception:
            sc = opp.get("score")
            if isinstance(sc, dict):
                allowed_pts.append(float(sc.get("value") or 0))
            else:
                try:
                    allowed_pts.append(float(sc))
                except Exception:
                    pass
        try:
            ms = float(me.get("score") if not isinstance(me.get("score"), dict) else me["score"]["value"])
            os_ = allowed_pts[-1]
            margins.append(ms - os_)
        except Exception:
            pass
    allowed_pts = allowed_pts[-10:]
    if not allowed_pts:
        return None
    return {
        "pts_allowed_l10": round(sum(allowed_pts) / len(allowed_pts), 1),
        "pts_allowed_list": [int(x) for x in allowed_pts],
        "record_margin_l10": margins[-10:],
    }


def game_odds(event_id, sport="nba"):
    url = f"https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{event_id}/competitions/{event_id}/odds"
    d = get(url)
    items = d.get("items") or []
    if not items:
        return {}
    it = items[0]
    return {
        "provider": (it.get("provider") or {}).get("name"),
        "details": it.get("details"),
        "ou": it.get("overUnder"),
        "away_ml": (it.get("awayTeamOdds") or {}).get("moneyLine"),
        "home_ml": (it.get("homeTeamOdds") or {}).get("moneyLine"),
        "away_spread_odds": (it.get("awayTeamOdds") or {}).get("spreadOdds"),
        "home_spread_odds": (it.get("homeTeamOdds") or {}).get("spreadOdds"),
        "spread": it.get("spread"),
    }


def injuries(event_id):
    gp = get(f"https://cdn.espn.com/core/nba/game?xhr=1&gameId={event_id}")["gamepackageJSON"]
    outs = set()
    detail = []
    for block in gp.get("injuries") or []:
        team = (block.get("team") or {}).get("abbreviation") or (block.get("team") or {}).get("displayName")
        for inj in block.get("injuries") or []:
            nm = inj["athlete"]["displayName"]
            st = inj.get("status")
            typ = (inj.get("details") or {}).get("type", "")
            detail.append(f"{team}: {nm} — {st} ({typ})")
            if st and "out" in st.lower():
                outs.add(nm)
    pred = (gp.get("predictor") or {}).get("homeTeam") or {}
    # predictor structure varies
    predictor = gp.get("predictor") or {}
    return outs, detail, predictor, gp


def roster_abbrs(event_id):
    """Return away/home abbrev + display + roster athlete names from summary."""
    sm = get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={event_id}")
    return sm


def main():
    sheets = json.load(open(SHEETS))
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={STAMP}")
    lines_out = []
    lines_out.append("NBA REMAINING — THOROUGH FROM SCRATCH — 2026-12-05")
    lines_out.append(f"Generated {datetime.now(ET).strftime('%-I:%M %p ET')} · Gate PASS · sheets {SHEETS.name}")
    lines_out.append("Rules: dual-window KEEP (L7 perfect + season≥75%) · MIN≥24 · soft floors banned · STL/BLK research only")
    lines_out.append("LIST 1 = DIFFICULT (thin / cliff / matchup / juice) · LIST 2 = BETTER (clear + matchup OK)")
    lines_out.append("")

    all_list1 = []
    all_list2 = []
    sides = []

    for e in sb.get("events") or []:
        if e["status"]["type"].get("state") == "post":
            continue
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        aa, ha = away["team"]["abbreviation"], home["team"]["abbreviation"]
        tip = et_tip(e["date"])
        eid = e["id"]
        odds = game_odds(eid)
        outs, inj, predictor, gp = injuries(eid)
        # ESPN predictor win %
        h_proj = a_proj = None
        try:
            # from summary
            sm = get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={eid}")
            pr = sm.get("predictor") or {}
            h_proj = float((pr.get("homeTeam") or {}).get("gameProjection") or 0)
            a_proj = float((pr.get("awayTeam") or {}).get("gameProjection") or 0)
            # sometimes it's win percentage
            if h_proj < 1.5 and a_proj < 1.5:
                # might already be percent 0-100 stored differently
                pass
            hw = (pr.get("homeTeam") or {}).get("teamChanceLoss")
            # prefer header.competitions predictor
        except Exception:
            sm = {}
            pr = {}
        # try gp predictor
        if predictor:
            try:
                h_proj = float((predictor.get("homeTeam") or {}).get("gameProjection") or h_proj or 0)
                a_proj = float((predictor.get("awayTeam") or {}).get("gameProjection") or a_proj or 0)
            except Exception:
                pass
        # convert score projection to rough win% via logistic-ish vs total
        model_note = ""
        if h_proj and a_proj and h_proj > 5:
            # score projections
            model_fav = ha if h_proj >= a_proj else aa
            # rough: use pickcenter or leave score proj
            model_note = f"ESPN proj score {aa} {a_proj:.0f} – {ha} {h_proj:.0f}"
            model_pct = None
        else:
            # win probability fields
            try:
                hp = float((pr.get("homeTeam") or {}).get("gameProjection") or 0)
                ap = float((pr.get("awayTeam") or {}).get("gameProjection") or 0)
                if hp > 1 or ap > 1:
                    model_fav = ha if hp >= ap else aa
                    model_pct = max(hp, ap)
                    model_note = f"model {model_fav} {model_pct:.0f}%"
                else:
                    model_fav, model_pct, model_note = None, None, "no model"
            except Exception:
                model_fav, model_pct, model_note = None, None, "no model"

        # win % from header sometimes
        try:
            for comp in (sm.get("header") or {}).get("competitions", []) or []:
                for t in comp.get("competitors", []):
                    pass
        except Exception:
            pass

        # Fetch team chance from predictor differently
        try:
            pr2 = get(f"https://site.web.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={eid}").get("predictor") or {}
            # homeTeam.teamChanceWin or similar
            ht = pr2.get("homeTeam") or {}
            at = pr2.get("awayTeam") or {}
            for key in ("teamChanceLoss", "gameProjection"):
                pass
            # ESPN uses homeTeam.score / awayTeam.score as projected points sometimes
            if "gameProjection" in ht:
                h_proj = float(ht["gameProjection"])
                a_proj = float(at["gameProjection"])
                model_note = f"ESPN proj {aa} {a_proj:.1f} – {ha} {h_proj:.1f}"
                model_fav = ha if h_proj >= a_proj else aa
                # approximate win% from projected margin
                margin = abs(h_proj - a_proj)
                model_pct = min(85, 50 + margin * 3.2)
        except Exception:
            pass

        allow_vs_away = opp_allow(sheets, ha, "PTS")  # what home allows (away attacks)
        allow_vs_home = opp_allow(sheets, aa, "PTS")

        lines_out.append("=" * 72)
        lines_out.append(f"{away['team']['displayName']} @ {home['team']['displayName']}")
        lines_out.append(f"TIP {tip} · {e['name']} · id {eid}")
        lines_out.append(
            f"BOARD {odds.get('details')} · O/U {odds.get('ou')} · "
            f"ML {aa} {odds.get('away_ml')} / {ha} {odds.get('home_ml')} · {odds.get('provider')}"
        )
        lines_out.append(f"MODEL {model_note}")
        lines_out.append(f"TV/Venue: check local · injuries:")
        for x in inj:
            lines_out.append(f"  {x}")
        if not inj:
            lines_out.append("  (none listed)")
        if allow_vs_away:
            lines_out.append(
                f"MATCHUP PTS: {ha} allows L10 avg {allow_vs_away['pts_allowed_l10']} → {allow_vs_away['pts_allowed_list']}"
            )
        if allow_vs_home:
            lines_out.append(
                f"MATCHUP PTS: {aa} allows L10 avg {allow_vs_home['pts_allowed_l10']} → {allow_vs_home['pts_allowed_list']}"
            )

        # side plays
        details = odds.get("details") or ""
        ou = odds.get("ou")
        spread_abs = None
        fav = None
        try:
            # e.g. BOS -5.5
            parts = details.split()
            fav = parts[0]
            spread_abs = abs(float(parts[1]))
        except Exception:
            pass

        side_plays = []
        # BOS ML structural if DET outs
        if aa == "BOS" and ha == "DET":
            det_big_outs = {"Cade Cunningham", "Jalen Duren", "Taurean Prince"} & outs
            side_plays.append(
                {
                    "pick": "BOS ML",
                    "tag": "KEEP" if len(det_big_outs) >= 2 else "RISK-KEEP",
                    "why": f"DET outs {sorted(det_big_outs)} · board {details} · ML ~{odds.get('away_ml')} (prefer ML over -5.5 cover)",
                    "list": 2,
                }
            )
            side_plays.append(
                {
                    "pick": "BOS -5.5",
                    "tag": "LEAN",
                    "why": "Cover second — teen/mid chalk cover not spine after chalk-just-wins lessons",
                    "list": 1,
                }
            )
            side_plays.append(
                {
                    "pick": "DET +5.5",
                    "tag": "LEAN",
                    "why": "Home dog + outs still live for cover if BOS wins ugly — not primary",
                    "list": 1,
                }
            )
        if aa == "MEM" and ha == "POR":
            side_plays.append(
                {
                    "pick": "POR ML",
                    "tag": "LEAN",
                    "why": f"Home chalk {details} · short number — ML over cover if model leans home; coin risk",
                    "list": 1,
                }
            )
            side_plays.append(
                {
                    "pick": "MEM +3.5",
                    "tag": "LEAN",
                    "why": "Dog +3.5 on short road number — cover path without ML juice; thin roster both ways → DIFFICULT",
                    "list": 1,
                }
            )
            side_plays.append(
                {
                    "pick": f"UNDER {ou}" if ou else "UNDER",
                    "tag": "LEAN",
                    "why": "Only if pace/injuries compress — not dual-window boarded; research",
                    "list": 1,
                }
            )

        for sp in side_plays:
            sides.append((f"{aa}@{ha}", tip, sp))
            bucket = all_list2 if sp["list"] == 2 else all_list1
            bucket.append(("SIDE", f"{aa}@{ha}", tip, sp))

        # props from sheets for both teams — verify team tag matches game
        # Also re-key players whose sheet team might be wrong by filtering names on each side from ESPN injuries/rosters
        team_players = defaultdict(list)
        for name, s in sheets.items():
            if s.get("sport") != "nba":
                continue
            if s.get("team") in (aa, ha):
                team_players[s["team"]].append((name, s))

        # Live roster check via athlete team — trust sheet team for BOS/DET/MEM/POR labels
        prop_clears = []
        for team in (aa, ha):
            opp = ha if team == aa else aa
            opp_pts = allow_vs_away if team == aa else allow_vs_home
            for name, s in team_players[team]:
                plays = grade_player(name, team, s.get("rows") or [], outs)
                for p in plays:
                    # matchup weed
                    matchup = ""
                    if opp_pts:
                        avg_a = opp_pts["pts_allowed_l10"]
                        if p["stat"] == "PTS":
                            if avg_a >= 118:
                                matchup = f"OPP {opp} soft PTS allow L10 {avg_a}"
                            elif avg_a <= 108:
                                matchup = f"OPP {opp} stingy PTS allow L10 {avg_a}"
                            else:
                                matchup = f"OPP {opp} mid PTS allow L10 {avg_a}"
                        else:
                            matchup = f"OPP {opp} PTS-allow context L10 {avg_a} (cat D proxy)"
                    # difficulty rank
                    difficult = False
                    reasons = []
                    if p["tag"] == "LEAN":
                        difficult = True
                        reasons.append("LEAN only")
                    if p["drift"] >= 3:
                        difficult = True
                        reasons.append(f"hot drift +{p['drift']} → shave")
                    if p["cliff"] >= 3:
                        difficult = True
                        reasons.append(f"minutes cliff {p['cliff']}x <22")
                    if p["stat"] == "PTS" and opp_pts and opp_pts["pts_allowed_l10"] <= 108:
                        difficult = True
                        reasons.append("stingy PTS D")
                    if p["line"] >= 24.5 and p["stat"] == "PTS":
                        difficult = True
                        reasons.append("high PTS juice line")
                    if p["stat"] == "AST" and p["line"] >= 6.5:
                        # facilitator variance
                        if "miss_l7" in p and p["miss_l7"]:
                            difficult = True
                            reasons.append("AST miss already in L7")
                    p["matchup"] = matchup
                    p["diff_reasons"] = reasons
                    p["opp"] = opp
                    p["tip"] = tip
                    p["game"] = f"{aa}@{ha}"
                    prop_clears.append(p)
                    if difficult or p["tag"] != "KEEP":
                        if p["tag"] == "KEEP" and not difficult:
                            all_list2.append(("PROP", f"{aa}@{ha}", tip, p))
                        elif p["tag"] == "KEEP" and difficult:
                            all_list1.append(("PROP", f"{aa}@{ha}", tip, p))
                        elif p["tag"] == "RISK-KEEP" and not difficult:
                            all_list2.append(("PROP", f"{aa}@{ha}", tip, p))
                        else:
                            all_list1.append(("PROP", f"{aa}@{ha}", tip, p))
                    else:
                        all_list2.append(("PROP", f"{aa}@{ha}", tip, p))

        # de-dupe list assignment properly
        # reprint game section props
        lines_out.append("")
        lines_out.append("--- CLEARS THIS GAME (all tags) ---")
        prop_clears.sort(key=lambda p: ({"KEEP": 0, "RISK-KEEP": 1, "LEAN": 2}[p["tag"]], p["player"], p["stat"]))
        if not prop_clears:
            lines_out.append("  (no dual-window clears)")
        for p in prop_clears:
            diff = "DIFFICULT" if p["diff_reasons"] else ("BETTER" if p["tag"] in ("KEEP", "RISK-KEEP") else "DIFFICULT")
            lines_out.append(
                f"  [{p['tag']}] {p['player']} ({p['team']}) O{p['line']} {p['stat']} · L7 {p['l7']} · season {p['season']} · "
                f"MIN {p['avg_min']} · drift {p['drift']} · vs {p['opp']} · {p['matchup']} · L7={p['l7_vals']} · "
                f"miss={p['miss_l7']} · {diff}{(' · ' + ', '.join(p['diff_reasons'])) if p['diff_reasons'] else ''}"
            )

        lines_out.append("")
        lines_out.append("--- SIDES THIS GAME ---")
        for sp in side_plays:
            lines_out.append(f"  [{sp['tag']}] {sp['pick']} — {sp['why']}")
        lines_out.append("")

    # Rebuild clean LIST1 / LIST2 without dup weirdness
    # Re-run classification simply from file content — rewrite lists cleanly
    # Actually rebuild from scratch in second pass below by parsing prop_clears stored — store globally
    # Simpler: regenerate lists from a collected structure
    # I'll collect during loop into game_props
    # Fix: refactor — for now rebuild by re-reading... 
    # Overwrite approach: store in `collected`

    # The loop above already filled all_list1/2 but with possible double logic bugs.
    # Clear and rebuild from OUT game sections is messy. Re-exec classification:

    text_body = "\n".join(lines_out)
    # We'll append clean LIST1/LIST2 by re-scanning sheets quickly again
    list1, list2 = [], []

    for e in sb.get("events") or []:
        if e["status"]["type"].get("state") == "post":
            continue
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        aa, ha = away["team"]["abbreviation"], home["team"]["abbreviation"]
        tip = et_tip(e["date"])
        eid = e["id"]
        outs, inj, _, _ = injuries(eid)
        odds = game_odds(eid)
        allow_vs_away = opp_allow(sheets, ha, "PTS")
        allow_vs_home = opp_allow(sheets, aa, "PTS")

        if aa == "BOS":
            det_big = {"Cade Cunningham", "Jalen Duren", "Taurean Prince"} & outs
            list2.append(
                f"[KEEP] BOS ML · {tip} · BOS@DET · DET outs {sorted(det_big)} · ML ~{odds.get('away_ml')} · "
                f"board {odds.get('details')} · MATCHUP: prefer ML not -5.5 · opp allow L10 {allow_vs_home and allow_vs_home['pts_allowed_l10']}"
            )
            list1.append(
                f"[LEAN] BOS -5.5 · {tip} · cover-second on injury edge · DIFFICULT"
            )

        if aa == "MEM":
            list1.append(
                f"[LEAN] POR ML · {tip} · MEM@POR · board {odds.get('details')} · short home chalk · coin · DIFFICULT"
            )
            list1.append(
                f"[LEAN] MEM +3.5 · {tip} · MEM@POR · dog cover path · DIFFICULT"
            )

        for team, opp, allow in ((aa, ha, allow_vs_away), (ha, aa, allow_vs_home)):
            for name, s in sheets.items():
                if s.get("sport") != "nba" or s.get("team") != team:
                    continue
                for p in grade_player(name, team, s.get("rows") or [], outs):
                    reasons = []
                    if p["drift"] >= 3:
                        reasons.append(f"drift+{p['drift']}")
                    if p["cliff"] >= 3:
                        reasons.append(f"cliff{p['cliff']}")
                    if p["stat"] == "PTS" and allow and allow["pts_allowed_l10"] <= 108:
                        reasons.append(f"stingyD{allow['pts_allowed_l10']}")
                    if p["line"] >= 24.5 and p["stat"] == "PTS":
                        reasons.append("highPTS")
                    if p["tag"] == "LEAN":
                        reasons.append("LEAN")
                    matchup = ""
                    if allow:
                        matchup = f"OPP {opp} PTS-allow L10 {allow['pts_allowed_l10']} {allow['pts_allowed_list']}"
                    line = (
                        f"[{p['tag']}] {p['player']} ({team}) O{p['line']} {p['stat']} · {tip} · {aa}@{ha} · "
                        f"L7 {p['l7']} vals={p['l7_vals']} miss={p['miss_l7']} · season {p['season']} · "
                        f"MIN {p['avg_min']} · drift {p['drift']} · {matchup}"
                    )
                    if p["tag"] == "KEEP" and not reasons:
                        list2.append(line)
                    elif p["tag"] == "RISK-KEEP" and not reasons:
                        list2.append(line + " · RISK one-miss OK")
                    else:
                        list1.append(line + (f" · DIFFICULT ({', '.join(reasons)})" if reasons else " · DIFFICULT"))

    # Sort list2 KEEP first
    def rank(s):
        if s.startswith("[KEEP]"):
            return 0
        if s.startswith("[RISK-KEEP]"):
            return 1
        return 2

    list2 = sorted(set(list2), key=rank)
    list1 = sorted(set(list1), key=rank)

    final = []
    final.append("NBA REMAINING — THOROUGH FROM SCRATCH — 2026-12-05")
    final.append(f"Generated {datetime.now(ET).strftime('%-I:%M %p ET')} · Gate PASS · RS sheets only")
    final.append("Dual-window KEEP = L7 perfect (≥6/6 or 7/7) + season ≥75% + MIN≥24 · soft floors banned · STL/BLK research-only")
    final.append("")
    # include per-game headers from first pass briefly
    final.append(text_body.split("LIST 1")[0] if False else "")
    # Better: keep game detail from lines_out then lists
    # lines_out already has game sections — use it + replace trailing with clean lists
    core = [ln for ln in lines_out if not ln.startswith("LIST")]
    final = core
    final.append("")
    final.append("#" * 72)
    final.append(f"LIST 2 — BETTER ({len(list2)})")
    final.append("#" * 72)
    for i, x in enumerate(list2, 1):
        final.append(f"{i}. {x}")
    final.append("")
    final.append("#" * 72)
    final.append(f"LIST 1 — DIFFICULT ({len(list1)})")
    final.append("#" * 72)
    for i, x in enumerate(list1, 1):
        final.append(f"{i}. {x}")
    final.append("")
    final.append("=" * 72)
    final.append("STAND OUT / CASH IDEAS (from LIST 2)")
    final.append("=" * 72)
    keeps = [x for x in list2 if x.startswith("[KEEP]")]
    risks = [x for x in list2 if x.startswith("[RISK-KEEP]")]
    final.append("CASH3:")
    for x in (keeps + risks)[:3]:
        final.append(f"  · {x}")
    final.append("BEST NBA floor:")
    for x in keeps[:5]:
        final.append(f"  · {x}")
    final.append("")
    final.append("CUT / OFF SPINE: BOS -5.5 as must · POR -3.5 · any Cade/Duren prop · STL/BLK parlays · ghost soft O1.5 REB/AST")
    final.append("CONFIRM HR floor on every prop before locking (THREE_GATES G3).")

    OUT.write_text("\n".join(final) + "\n")
    print(OUT)
    print(f"LIST2={len(list2)} LIST1={len(list1)}")
    # also print lists to stdout for agent
    print("\n".join(final))


if __name__ == "__main__":
    main()
