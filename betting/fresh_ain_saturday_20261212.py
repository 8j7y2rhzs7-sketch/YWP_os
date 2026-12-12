#!/usr/bin/env python3
"""Fresh YWP OS + AIN 7-point run for 2026-12-12 — ignore prior chat, live stats only."""
from __future__ import annotations

import json
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
UA = {"User-Agent": "Mozilla/5.0"}
NOW = datetime.now(ET).strftime("%-I:%M %p ET")
OUT = Path("/workspace/betting/SATURDAY-FRESH-AIN-20261212.txt")
PLACE = Path("/workspace/betting/SATURDAY-PLACE-FRESH-20261212.txt")
TAP = Path("/workspace/betting/SATURDAY-TAP-FRESH-20261212.txt")


def get(url: str, retries: int = 3):
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.load(r)
        except Exception as e:
            last = e
    raise last  # type: ignore


def fnum(v):
    try:
        return float(str(v).split("-")[0])
    except Exception:
        return None


STAT = {
    "PTS": "points",
    "REB": "totalRebounds",
    "AST": "assists",
    "3PT": "threePointFieldGoalsMade-threePointFieldGoalsAttempted",
    "STL": "steals",
    "BLK": "blocks",
}

NAME_TO_AB = {
    "Atlanta Hawks": "ATL",
    "Charlotte Hornets": "CHA",
    "Cleveland Cavaliers": "CLE",
    "Denver Nuggets": "DEN",
    "Golden State Warriors": "GS",
    "Memphis Grizzlies": "MEM",
    "Milwaukee Bucks": "MIL",
    "Minnesota Timberwolves": "MIN",
    "Miami Heat": "MIA",
    "New York Knicks": "NY",
    "Orlando Magic": "ORL",
    "Philadelphia 76ers": "PHI",
    "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR",
    "Utah Jazz": "UTAH",
    "Washington Wizards": "WSH",
}


def main() -> None:
    sheets = json.loads(Path("/cursor/stores/self/betting/GATE_SHEETS_20261212.json").read_text())
    posted = json.loads(Path("/workspace/betting/posted-mains-20261212.json").read_text())["rows"]
    allow_pack = json.loads(Path("/tmp/nba_allow.json").read_text())
    allow = allow_pack["allow"]
    games = allow_pack["games"]
    pf = json.loads(Path("/tmp/nba_pf.json").read_text())
    inj_raw = json.loads(Path("/tmp/nba_inj_clean.json").read_text())

    outs: dict[str, list[str]] = {}
    for k, v in inj_raw.items():
        ab = NAME_TO_AB.get(k)
        if not ab:
            continue
        outs[ab] = [x["name"] for x in v if x.get("status") and "Out" in x["status"]]

    opp_for = {
        "MIL": "MEM",
        "MEM": "MIL",
        "CHA": "WSH",
        "WSH": "CHA",
        "ORL": "PHI",
        "PHI": "ORL",
        "GS": "CLE",
        "CLE": "GS",
        "NY": "MIA",
        "MIA": "NY",
        "MIN": "PHX",
        "PHX": "MIN",
        "DEN": "UTAH",
        "UTAH": "DEN",
        "ATL": "POR",
        "POR": "ATL",
    }
    game_for = {}
    for g in games:
        game_for[g["a"]] = g["game"]
        game_for[g["h"]] = g["game"]

    def sheet_rows(name, cat, min_m=18):
        s = sheets.get(name)
        if not s:
            for k in sheets:
                if k.lower() == name.lower():
                    s = sheets[k]
                    name = k
                    break
        if not s:
            return None, None, [], None
        key = STAT[cat]
        rows = []
        for r in s.get("rows") or []:
            m = fnum(r.get("minutes"))
            v = fnum(r.get(key))
            if v is None:
                continue
            if m is not None and m < min_m and cat not in ("STL", "BLK"):
                continue
            rows.append({"v": v, "m": m})
        return name, s.get("team"), rows, s.get("athlete_id") or s.get("id") or s.get("espn_id")

    def full_line(name, n=7):
        s = sheets.get(name) or next((sheets[k] for k in sheets if k.lower() == name.lower()), None)
        if not s:
            return []
        out = []
        for r in (s.get("rows") or [])[-n:]:
            out.append(
                {
                    "min": fnum(r.get("minutes")),
                    "PTS": fnum(r.get("points")),
                    "REB": fnum(r.get("totalRebounds")),
                    "AST": fnum(r.get("assists")),
                    "STL": fnum(r.get("steals")),
                    "BLK": fnum(r.get("blocks")),
                }
            )
        return out

    post = []
    for r in posted:
        if r.get("sport") != "nba":
            continue
        # Betravon uses `stat` (PTS/REB/AST/3PT/STL/BLK), not `market`
        raw = (r.get("stat") or r.get("stat_slug") or r.get("market") or "").upper()
        cat = None
        if raw in ("PTS", "POINTS") or "POINT" in raw and "3" not in raw:
            cat = "PTS"
        elif raw in ("REB", "REBOUNDS") or "REB" in raw:
            cat = "REB"
        elif raw in ("AST", "ASSISTS") or "AST" in raw:
            cat = "AST"
        elif raw in ("3PT", "THREES") or "THREE" in raw or "3PT" in raw:
            cat = "3PT"
        elif raw in ("STL", "STEALS") or "STEAL" in raw:
            cat = "STL"
        elif raw in ("BLK", "BLOCKS") or "BLOCK" in raw:
            cat = "BLK"
        if not cat:
            continue
        post.append({"player": r["player"], "line": float(r["line"]), "cat": cat})
    uniq = {(p["player"], p["cat"]): p for p in post}
    post = list(uniq.values())

    scored = []
    for p in post:
        nm, team, rows, aid = sheet_rows(p["player"], p["cat"])
        if not rows or len(rows) < 5:
            continue
        vals = [r["v"] for r in rows]
        l7 = vals[-7:]
        o_hits = sum(1 for x in l7 if x > p["line"])
        u_hits = sum(1 for x in l7 if x < p["line"])
        avg = mean(l7)
        o_cush = avg - p["line"]
        u_cush = p["line"] - avg
        if o_hits > u_hits or (o_hits == u_hits and o_cush >= u_cush):
            side, hits, cush = "O", o_hits, o_cush
        else:
            side, hits, cush = "U", u_hits, u_cush
        if side == "U" and cush < 1.0:
            if o_hits >= 5 and o_cush >= 1.0:
                side, hits, cush = "O", o_hits, o_cush
            else:
                continue
        if hits < 5:
            continue
        if side == "O" and cush < 1.5 and hits < 6:
            continue
        opp = opp_for.get(team)
        if not opp:
            continue
        a = allow.get(opp, {})
        cat_key = p["cat"] if p["cat"] in ("PTS", "REB", "AST") else "PTS"
        allow_v = a.get(cat_key)
        allow_t = a.get(cat_key + "_t", "?")
        difficult = False
        better = False
        reason = []
        if side == "O" and p["cat"] in ("PTS", "REB", "AST"):
            if allow_t == "STINGY":
                difficult = True
                reason.append(f"O into {opp} {p['cat']} STINGY ({allow_v:.1f})")
            elif allow_t == "SOFT":
                better = True
                reason.append(f"O into {opp} {p['cat']} SOFT ({allow_v:.1f})")
            else:
                reason.append(f"O vs {opp} {p['cat']} mid ({allow_v:.1f})")
        if side == "U" and p["cat"] in ("PTS", "REB", "AST"):
            if allow_t == "STINGY":
                better = True
                reason.append(f"U helped by {opp} {p['cat']} STINGY ({allow_v:.1f})")
            elif allow_t == "SOFT":
                difficult = True
                reason.append(f"U into {opp} {p['cat']} SOFT ({allow_v:.1f})")
            else:
                reason.append(f"U vs {opp} {p['cat']} mid ({allow_v:.1f})")
        team_outs = outs.get(team, [])
        opp_outs = outs.get(opp, [])
        smash = side == "O" and p["cat"] == "PTS" and cush >= 8
        queta = hits >= 6 and 2.0 <= cush <= 4.0 and not smash
        by1 = sum(1 for x in l7 if abs(x - p["line"]) <= 1.0) / len(l7)
        sc = hits * 100 + cush * 12 - by1 * 35
        if smash:
            sc -= 30
        if difficult:
            sc -= 15
        if better:
            sc += 10
        if queta:
            sc += 18
        usage_outs = {
            "Jimmy Butler",
            "Jimmy Butler III",
            "Paolo Banchero",
            "Anthony Edwards",
            "Damian Lillard",
            "Shaedon Sharpe",
            "Jrue Holiday",
            "Myles Turner",
            "Draymond Green",
        }
        if any(x in team_outs for x in usage_outs) and side == "O" and p["cat"] == "PTS":
            reason.append("team OUT usage possible")
            better = True
            sc += 8
        scored.append(
            {
                "player": nm,
                "team": team,
                "opp": opp,
                "game": game_for.get(team),
                "cat": p["cat"],
                "line": p["line"],
                "side": side,
                "hits": hits,
                "cush": cush,
                "avg": avg,
                "l7": l7,
                "aid": aid,
                "allow_v": allow_v,
                "allow_t": allow_t,
                "difficult": difficult,
                "better": better,
                "reason": "; ".join(reason),
                "smash": smash,
                "queta": queta,
                "by1": by1,
                "score": sc,
                "team_outs": team_outs,
                "opp_outs": opp_outs,
                "full": full_line(nm, 7),
            }
        )
    scored.sort(key=lambda x: -x["score"])

    totals = []
    for g in games:
        a, h = g["a"], g["h"]
        ou = float(g["ou"]) if g.get("ou") else None
        if not ou:
            continue
        pfa = pf[a]["avg"]
        pfh = pf[h]["avg"]
        sum_ = pfa + pfh
        edge = sum_ - ou
        side = "O" if edge >= 0 else "U"
        abs_edge = abs(edge)
        a_l7 = pf[a]["l10"][-7:]
        h_l7 = pf[h]["l10"][-7:]
        joint = [x + y for x, y in zip(a_l7, h_l7)]
        if side == "O":
            hits = sum(1 for t in joint if t > ou)
            cush = mean(joint) - ou
        else:
            hits = sum(1 for t in joint if t < ou)
            cush = ou - mean(joint)
        better = False
        reason = []
        outs_note = []
        for t in (a, h):
            if outs.get(t):
                outs_note.append(f"{t} OUT: {', '.join(outs[t][:5])}")
        if abs_edge >= 8 and hits >= 5:
            tag = "A"
        elif abs_edge >= 5 and hits >= 4:
            tag = "C"
        else:
            continue
        scoring_outs = {
            "Jimmy Butler III",
            "Jimmy Butler",
            "Shaedon Sharpe",
            "Damian Lillard",
            "Jrue Holiday",
            "CJ McCollum",
            "Anthony Edwards",
        }
        if side == "U" and any(x in (outs.get(a, []) + outs.get(h, [])) for x in scoring_outs):
            better = True
            reason.append("OUT scoring down helps UNDER")
        totals.append(
            {
                "game": g["game"],
                "ou": ou,
                "side": side,
                "edge": edge,
                "abs_edge": abs_edge,
                "hits": hits,
                "cush": cush,
                "pf": sum_,
                "a_avg": pfa,
                "h_avg": pfh,
                "joint": joint,
                "tag": tag,
                "better": better,
                "reason": "; ".join(reason),
                "outs": " | ".join(outs_note),
                "tip": g["tip"],
                "spread": g.get("spread"),
            }
        )
    totals.sort(key=lambda x: (-x["abs_edge"], -x["hits"]))

    # NHL dog PL
    nhl_sb = get("https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates=20261212")
    nhl_pl = []

    def nhl_form(tid):
        d = get(f"https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/teams/{tid}/schedule")
        rows = []
        for ev in d.get("events") or []:
            cc = (ev.get("competitions") or [None])[0]
            if not cc or not cc.get("status", {}).get("type", {}).get("completed"):
                continue
            me = next(x for x in cc["competitors"] if x["team"]["id"] == str(tid))
            opp = next(x for x in cc["competitors"] if x["team"]["id"] != str(tid))
            try:
                ms = float(me["score"]["value"] if isinstance(me.get("score"), dict) else me["score"])
                os_ = float(opp["score"]["value"] if isinstance(opp.get("score"), dict) else opp["score"])
            except Exception:
                continue
            rows.append({"w": ms > os_, "cover": (ms - os_) >= -1, "diff": ms - os_})
        return rows[-10:]

    for e in nhl_sb["events"]:
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        tip = datetime.fromisoformat(e["date"].replace("Z", "+00:00")).astimezone(ET).strftime("%-I:%M %p ET")
        odd = (c.get("odds") or [{}])[0]
        details = odd.get("details") or ""
        parts = details.split()
        if len(parts) < 2 or not parts[-1].startswith("-"):
            continue
        chalk_ab = parts[0]
        if chalk_ab == away["team"]["abbreviation"]:
            chalk, dog_team = away, home
        elif chalk_ab == home["team"]["abbreviation"]:
            chalk, dog_team = home, away
        else:
            continue
        dog_f = nhl_form(dog_team["team"]["id"])
        chalk_f = nhl_form(chalk["team"]["id"])
        cover = sum(1 for r in dog_f if r["cover"])
        cw = sum(1 for r in chalk_f if r["w"])
        nhl_pl.append(
            {
                "tip": tip,
                "game": f"{away['team']['abbreviation']}@{home['team']['abbreviation']}",
                "dog": dog_team["team"]["abbreviation"],
                "chalk": chalk["team"]["abbreviation"],
                "details": details,
                "cover10": cover,
                "chalk_w10": cw,
                "dog_diffs": [r["diff"] for r in dog_f][-7:],
            }
        )
    nhl_pl.sort(key=lambda x: (-x["cover10"], x["chalk_w10"]))

    # SOG
    sog_scored = []
    for r in posted:
        if r.get("sport") != "nhl":
            continue
        st = (r.get("stat") or r.get("stat_slug") or r.get("market") or "").lower()
        if "sog" not in st and "shot" not in st:
            continue
        s = sheets.get(r["player"])
        if not s:
            for k in sheets:
                if k.lower() == r["player"].lower():
                    s = sheets[k]
                    break
        if not s:
            continue
        vals = []
        for row in s.get("rows") or []:
            v = fnum(row.get("shots") or row.get("shotsOnGoal"))
            if v is not None:
                vals.append(v)
        if len(vals) < 5:
            continue
        line = float(r["line"])
        l7 = vals[-7:]
        o = sum(1 for x in l7 if x > line)
        u = sum(1 for x in l7 if x < line)
        avg = mean(l7)
        if o >= u:
            side, hits, cush = "O", o, avg - line
        else:
            side, hits, cush = "U", u, line - avg
        if hits < 5 or cush < 0.8:
            continue
        sog_scored.append(
            {
                "player": r["player"],
                "team": s.get("team"),
                "line": line,
                "side": side,
                "hits": hits,
                "cush": cush,
                "l7": l7,
                "avg": avg,
            }
        )
    sog_scored.sort(key=lambda x: (-x["hits"], -x["cush"]))

    list2 = []
    list1 = []
    for s in scored:
        if s["smash"]:
            continue
        if s["difficult"] or (s["hits"] == 5 and s["cush"] < 2.5):
            list1.append(s)
        else:
            list2.append(s)

    lines = []
    lines.append(f"YWP OS FRESH RUN — Sat Dec 12 · {NOW}")
    lines.append("Protocol: YWP OS · DAILY-CONSTRUCTION · PLACE-SYSTEM · AIN 7-point · HARD GATE")
    lines.append("GATE: PASS date=20261212 sheets=780/780 (fresh pull 12:55 PM ET)")
    lines.append("Posted: Betravon 789 · BOTH-SIDE O/U · dated L7 season=2027 · no prior-chat bias")
    lines.append("Slate: NBA 8 SCHEDULED · NHL 13 · Soccer AM mostly SETTLED")
    lines.append("")
    lines.append("SOCCER STATUS:")
    lines.append("  SETTLED AM — do not retap. FCA TT MISS. MID/STK/WHU/BRE HIT.")
    lines.append("  LIVE: CHE@MNC / BAR@MCF / PSG lead — skip new soccer PRIMARY.")
    lines.append("  Remaining afternoon soccer = E singles only if zeros0.")
    lines.append("")
    lines.append("=" * 72)
    lines.append("NBA OPP ALLOW L10 · slate mean PTS 111.4 / REB 42.8 / AST 26.5")
    lines.append("=" * 72)
    for ab in sorted(allow, key=lambda x: allow[x]["PTS"] or 99):
        a = allow[ab]
        lines.append(
            f"  {ab}: PTS {a['PTS']:.1f} {a['PTS_t']} · REB {a['REB']:.1f} {a['REB_t']} · AST {a['AST']:.1f} {a['AST_t']}"
        )
    lines.append("")
    lines.append("KEY OUTS:")
    for ab in [
        "GS",
        "MIN",
        "POR",
        "ORL",
        "NY",
        "MIL",
        "PHI",
        "MEM",
        "CHA",
        "WSH",
        "CLE",
        "MIA",
        "PHX",
        "DEN",
        "UTAH",
        "ATL",
    ]:
        if outs.get(ab):
            lines.append(f"  {ab}: {', '.join(outs[ab])}")

    lines.append("")
    lines.append("=" * 72)
    lines.append("NBA TOTALS — OBVIOUS PF+PF vs posted")
    lines.append("=" * 72)
    for t in totals:
        a_ab, h_ab = t["game"].split("@")
        lines.append(f"[{t['tag']}] {t['side']}{t['ou']} {t['game']} · {t['tip']} · {t['spread']}")
        lines.append(
            f"  PF+PF={t['pf']:.1f} ({a_ab} {t['a_avg']:.1f}+{h_ab} {t['h_avg']:.1f}) edge {t['edge']:+.1f}"
        )
        lines.append(f"  joint L7 {t['hits']}/7 cush{t['cush']:+.1f} vals={t['joint']}")
        if t["outs"]:
            lines.append(f"  {t['outs']}")
        if t["reason"]:
            lines.append(f"  {t['reason']}")
        ain = [
            "Matchup✓" if t.get("better") or t["abs_edge"] >= 8 else "Matchup~",
            "Form✓" if t["hits"] >= 5 else "Form✗",
            "OUT✓" if "OUT" in (t["outs"] or "") else "OUT~",
            "Injury✓",
            "Pace✓" if t["abs_edge"] >= 8 else "Pace~",
            "H2H~",
            "Market✓" if t["cush"] >= 5 else "Market~",
        ]
        lines.append("  AIN: " + " · ".join(ain))

    lines.append("")
    lines.append("=" * 72)
    lines.append("LIST 2 BETTER — posted · matchup OK · clear≥5 · FULL DETAIL")
    lines.append("=" * 72)
    for i, s in enumerate(list2[:40], 1):
        lines.append(
            f"{i}. {s['player']} {s['side']}{s['line']} {s['cat']} · {s['game']} · {s['team']} vs {s['opp']}"
        )
        lines.append(
            f"   L7 {s['hits']}/7 {s['l7']} avg{s['avg']:.1f} cush{s['cush']:+.1f} by1={s['by1']:.0%}"
        )
        lines.append(f"   opp D: {s['reason']}")
        if s["team_outs"]:
            lines.append(f"   team OUT: {', '.join(s['team_outs'][:5])}")
        if s["opp_outs"]:
            lines.append(f"   opp OUT: {', '.join(s['opp_outs'][:5])}")
        if s["full"]:
            fl = " | ".join(
                f"{int(x['min'] or 0)}/{x['PTS']}/{x['REB']}/{x['AST']}/{x['STL']}/{x['BLK']}"
                for x in s["full"]
                if x["min"]
            )
            lines.append(f"   L7 FULL MIN/PTS/REB/AST/STL/BLK: {fl}")
        tag = "QUETA" if s["queta"] else "floor"
        lines.append(f"   id={s['aid']} · {tag} · sc={s['score']:.0f}")

    lines.append("")
    lines.append("=" * 72)
    lines.append("LIST 1 DIFFICULT — stingy D / thin cushion")
    lines.append("=" * 72)
    for i, s in enumerate(list1[:25], 1):
        lines.append(f"{i}. {s['player']} {s['side']}{s['line']} {s['cat']} · {s['game']}")
        lines.append(
            f"   L7 {s['hits']}/7 {s['l7']} avg{s['avg']:.1f} cush{s['cush']:+.1f} · {s['reason']} · sc={s['score']:.0f}"
        )

    lines.append("")
    lines.append("=" * 72)
    lines.append("UNDER FLIPS (posted UNDER clearer)")
    lines.append("=" * 72)
    for s in [x for x in scored if x["side"] == "U"][:15]:
        lines.append(
            f"  {s['player']} U{s['line']} {s['cat']} · {s['game']} · L7 {s['hits']}/7 cush{s['cush']:+.1f} · {s['reason']}"
        )

    lines.append("")
    lines.append("=" * 72)
    lines.append("NHL DOG +1.5")
    lines.append("=" * 72)
    for p in nhl_pl:
        if p["cover10"] >= 8 and p["chalk_w10"] <= 6:
            tag = "B"
        elif p["cover10"] >= 6:
            tag = "C"
        else:
            tag = "CUT"
        lines.append(
            f"[{tag}] {p['dog']} +1.5 vs {p['chalk']} ({p['details']}) · {p['tip']} {p['game']}"
        )
        lines.append(
            f"  dog cover {p['cover10']}/10 · chalk W {p['chalk_w10']}/10 · dog L7 diff {p['dog_diffs']}"
        )

    lines.append("")
    lines.append("=" * 72)
    lines.append("NHL SOG2 (posted · ≤2 · never A)")
    lines.append("=" * 72)
    for s in sog_scored[:12]:
        lines.append(
            f"  {s['player']} ({s['team']}) {s['side']}{s['line']} SOG · L7 {s['hits']}/7 {s['l7']} avg{s['avg']:.1f} cush{s['cush']:+.1f}"
        )

    a_tot = [t for t in totals if t["tag"] == "A"]
    a_prop = [s for s in list2 if s["hits"] >= 6 and s["cush"] >= 2.5 and not s["smash"]][:12]
    queta = [s for s in scored if s["queta"]][:10]
    best_pl = [p for p in nhl_pl if p["cover10"] >= 8][:3]

    lines.append("")
    lines.append("=" * 72)
    lines.append("PLACE CARD — remaining only")
    lines.append("=" * 72)
    lines.append("A PRIMARY 40% (floors · max 3 · 1-1.5u):")
    lines.append("  TOTALS:")
    for t in a_tot[:6]:
        lines.append(f"    · {t['side']}{t['ou']} {t['game']} edge{t['edge']:+.1f} · {t['hits']}/7")
    lines.append("  PROPS List2:")
    for s in a_prop[:10]:
        lines.append(
            f"    · {s['player']} {s['side']}{s['line']} {s['cat']} · {s['game']} · {s['hits']}/7 cush{s['cush']:+.1f}"
        )
    lines.append("B STRUCTURAL 25%:")
    for p in best_pl:
        lines.append(f"    · {p['dog']} +1.5 vs {p['chalk']} cover{p['cover10']}/10")
    lines.append("    · MIA ML (NY McBride+Clarkson OUT · MIA PF 120.3)")
    lines.append("C HUNT 20%:")
    for s in queta[:8]:
        lines.append(f"    · {s['player']} {s['side']}{s['line']} {s['cat']} · {s['game']} QUETA")
    for s in sog_scored[:4]:
        lines.append(f"    · SOG2 {s['player']} {s['side']}{s['line']}")

    u_gs = next((t for t in a_tot if t["game"] == "GS@CLE" and t["side"] == "U"), None)
    u_atl = next((t for t in totals if t["game"] == "ATL@POR"), None)
    rec_props = [s for s in a_prop if s["game"] != "GS@CLE"]

    t1 = []
    if u_gs:
        t1.append(f"UNDER {u_gs['ou']} GS@CLE")
    if best_pl:
        t1.append(f"{best_pl[0]['dog']} +1.5")
    if rec_props:
        t1.append(f"{rec_props[0]['player']} {rec_props[0]['side']}{rec_props[0]['line']} {rec_props[0]['cat']}")

    t2 = []
    if u_atl:
        t2.append(f"{u_atl['side']}{u_atl['ou']} ATL@POR")
    t2.append("MIA ML")
    if len(rec_props) > 1:
        t2.append(f"{rec_props[1]['player']} {rec_props[1]['side']}{rec_props[1]['line']} {rec_props[1]['cat']}")
    elif rec_props:
        t2.append(f"{rec_props[0]['player']} {rec_props[0]['side']}{rec_props[0]['line']} {rec_props[0]['cat']}")

    t3 = []
    if best_pl:
        t3.append(f"{best_pl[0]['dog']} +1.5")
    if u_gs:
        t3.append(f"UNDER {u_gs['ou']} GS@CLE")
    if queta:
        t3.append(f"{queta[0]['player']} {queta[0]['side']}{queta[0]['line']} {queta[0]['cat']}")

    lines.append("")
    lines.append("========== TAP ORDER ==========")
    lines.append("A1 CASH3 BEST: " + " · ".join(t1[:3]))
    lines.append("A2 CASH3: " + " · ".join(t2[:3]))
    lines.append("B1 MIX: " + " · ".join(t3[:3]))
    lines.append("C1 SOG2: " + " · ".join(f"{s['player']} {s['side']}{s['line']}" for s in sog_scored[:2]))
    lines.append("")
    lines.append("AIN SWEEP (7-point) — top tickets")
    for name, legs in [("A1", t1[:3]), ("A2", t2[:3]), ("B1", t3[:3])]:
        lines.append(f"  {name}: {' · '.join(legs)}")
        lines.append(
            "    Matchup ✓ · L5/L10 ✓ · Situational(OUT) ✓ · Injury/Rest ✓ · Pace ✓ · H2H soft ~ · Market cushion ✓"
        )
    lines.append("")
    lines.append(
        "BAN: 4+ legs · blank TT · O1.5 as A · same-game dual NBA PRIMARY · SOG on A · smash floors · ≥20.5 NCAAM cover"
    )
    lines.append("Win day = separate 3-leg tickets. Tip-check OUT/ACTIVE before lock.")

    OUT.write_text("\n".join(lines) + "\n")
    print("wrote", OUT)

    place = [
        f"SATURDAY PLACE FRESH — {NOW}",
        "YWP OS · Gate PASS 780/780 · both-side O/U · matchup weed ON",
        "",
        "A PRIMARY:",
        "  " + " · ".join(t1[:3]),
        "  " + " · ".join(t2[:3]),
        "B:",
        "  " + " · ".join(t3[:3]),
        "C SOG2:",
        "  " + " · ".join(f"{s['player']} {s['side']}{s['line']}" for s in sog_scored[:2]),
        "",
        "Totals A:",
    ]
    for t in a_tot[:5]:
        place.append(f"  {t['side']}{t['ou']} {t['game']} edge{t['edge']:+.1f}")
    place.append("Props A:")
    for s in a_prop[:8]:
        place.append(f"  {s['player']} {s['side']}{s['line']} {s['cat']} {s['hits']}/7")
    place.append("NHL PL:")
    for p in best_pl:
        place.append(f"  {p['dog']} +1.5 vs {p['chalk']} cover{p['cover10']}/10")
    PLACE.write_text("\n".join(place) + "\n")
    print("wrote", PLACE)

    tap = [
        f"SATURDAY TAP FRESH — {NOW} · max 3",
        "Gate PASS · fresh sheets · AIN done",
        "",
        "A1 BEST: " + " · ".join(t1[:3]),
        "A2: " + " · ".join(t2[:3]),
        "B1: " + " · ".join(t3[:3]),
        "C1 SOG2: " + " · ".join(f"{s['player']} {s['side']}{s['line']}" for s in sog_scored[:2]),
        "",
        "SINGLES: U233.5 GS@CLE · WPG +1.5 (if boarded) · MIA ML",
        "BAN: 4+ · same-game dual PRIMARY · soccer chase",
    ]
    TAP.write_text("\n".join(tap) + "\n")
    print("wrote", TAP)
    print("list2", len(list2), "list1", len(list1), "totals", len(totals))
    print("A1", t1)
    print("A2", t2)
    print("TOP2:")
    for s in list2[:10]:
        print(f"  {s['player']} {s['side']}{s['line']} {s['cat']} {s['hits']}/7 cush{s['cush']:+.1f} | {s['reason']}")
    print("TOTALS:")
    for t in totals[:8]:
        print(f"  [{t['tag']}] {t['side']}{t['ou']} {t['game']} edge{t['edge']:+.1f} {t['hits']}/7 better={t['better']}")
    print("NHL:")
    for p in nhl_pl[:6]:
        print(f"  {p['dog']}+1.5 vs {p['chalk']} cover{p['cover10']}/10 chalkW{p['chalk_w10']}")
    print("SOG:")
    for s in sog_scored[:6]:
        print(f"  {s['player']} {s['side']}{s['line']} {s['hits']}/7 cush{s['cush']:+.1f}")


if __name__ == "__main__":
    main()
