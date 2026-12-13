#!/usr/bin/env python3
"""NFL Sunday 2026-12-13 — YWP OS / PLACE-SYSTEM / AIN.
Sides ≠ props (separate tickets) · max 3 · both-side O/U · ML over huge cover.
Gate sheets have no NFL rows — ESPN boxscores + Betravon posted mains.
"""
from __future__ import annotations

import json
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
STAMP = "20261213"
UA = {"User-Agent": "Mozilla/5.0"}
POSTED = Path("/workspace/betting/posted-mains-20261213.json")
OUT = Path("/workspace/betting/SUNDAY-NFL-20261213.txt")
PLACE = Path("/workspace/betting/SUNDAY-NFL-PLACE-20261213.txt")
TAP = Path("/workspace/betting/SUNDAY-NFL-TAP-20261213.txt")
CLEAN = Path("/workspace/betting/SUNDAY-NFL-CLEAN-20261213.txt")


def get(url: str, retries: int = 3):
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.load(r)
        except Exception as e:
            last = e
            time.sleep(0.3 * (i + 1))
    raise last  # type: ignore


def fnum(v):
    if v is None:
        return None
    try:
        return float(str(v).replace(",", "").split("-")[0])
    except Exception:
        return None


def tip(iso: str) -> str:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(ET).strftime("%-I:%M %p ET")


def team_form(tid: str, n: int = 10):
    d = get(f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams/{tid}/schedule")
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
        rows.append(
            {
                "w": ms > os_,
                "pf": ms,
                "pa": os_,
                "diff": ms - os_,
                "tot": ms + os_,
                "cover1": (ms - os_) >= -1,
                "cover3": (ms - os_) >= -3,
                "cover6": (ms - os_) >= -6,
                "cover7": (ms - os_) >= -7,
            }
        )
    return rows[-n:]


def box_cats(summary: dict) -> dict:
    """athlete_id/name -> {passing/rushing/receiving: {YDS,TD,CAR,REC,TGTS}}"""
    out = {}
    for blk in (summary.get("boxscore") or {}).get("players") or []:
        for st in blk.get("statistics") or []:
            name = (st.get("name") or "").lower()
            labels = st.get("labels") or []
            cat = None
            if "pass" in name or "C/ATT" in labels:
                cat = "passing"
            elif "rush" in name or labels[:1] == ["CAR"]:
                cat = "rushing"
            elif "receiv" in name or "REC" in labels:
                cat = "receiving"
            if not cat:
                continue
            for ath in st.get("athletes") or []:
                nm = ath.get("athlete", {}).get("displayName") or ""
                aid = str(ath.get("athlete", {}).get("id") or "")
                stats = ath.get("stats") or []

                def grab(*labs):
                    for lab in labs:
                        if lab in labels:
                            try:
                                return stats[labels.index(lab)]
                            except Exception:
                                return None
                    return None

                key = nm
                out.setdefault(key, {"team": (blk.get("team") or {}).get("abbreviation")})
                if cat == "passing":
                    out[key]["pass_yds"] = fnum(grab("YDS"))
                    out[key]["pass_td"] = fnum(grab("TD", "TDS"))
                elif cat == "rushing":
                    out[key]["rush_yds"] = fnum(grab("YDS"))
                    out[key]["rush_car"] = fnum(grab("CAR", "ATT"))
                elif cat == "receiving":
                    out[key]["rec"] = fnum(grab("REC"))
                    out[key]["rec_yds"] = fnum(grab("YDS"))
                    out[key]["tgt"] = fnum(grab("TGTS", "TARGETS"))
                out[key]["id"] = aid
    return out


def recent_player_logs(tid: str, team_ab: str, n_games: int = 10) -> dict:
    """name -> lists of stats oldest→newest (own-team athletes only)."""
    sch = get(f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams/{tid}/schedule")
    eids = []
    for e in sch.get("events") or []:
        c = (e.get("competitions") or [None])[0]
        if not c or not c.get("status", {}).get("type", {}).get("completed"):
            continue
        eids.append(e["id"])
    eids = eids[-n_games:]
    logs: dict[str, dict] = {}
    for eid in eids:
        try:
            s = get(f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={eid}")
        except Exception:
            continue
        cats = box_cats(s)
        for nm, st in cats.items():
            if (st.get("team") or "").upper() != team_ab.upper():
                continue  # never pollute with opponent boxscore rows
            ps = logs.setdefault(
                nm,
                {
                    "team": team_ab,
                    "pass_yds": [],
                    "pass_td": [],
                    "rush_yds": [],
                    "rush_car": [],
                    "rec": [],
                    "rec_yds": [],
                    "tgt": [],
                },
            )
            if st.get("pass_yds") is not None:
                ps["pass_yds"].append(st["pass_yds"])
            if st.get("pass_td") is not None:
                ps["pass_td"].append(st["pass_td"])
            if st.get("rush_yds") is not None:
                ps["rush_yds"].append(st["rush_yds"])
            if st.get("rush_car") is not None:
                ps["rush_car"].append(st["rush_car"])
            if st.get("rec") is not None:
                ps["rec"].append(st["rec"])
            if st.get("rec_yds") is not None:
                ps["rec_yds"].append(st["rec_yds"])
            if st.get("tgt") is not None:
                ps["tgt"].append(st["tgt"])
    return logs


def load_injury_map() -> dict[str, str]:
    """displayName -> status string (Out/Doubtful/Questionable/Active/...)."""
    out: dict[str, str] = {}
    try:
        inj = get("https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries")
    except Exception:
        return out
    for t in inj.get("injuries") or []:
        for a in t.get("injuries") or []:
            nm = (a.get("athlete") or {}).get("displayName")
            if not nm:
                continue
            st = a.get("status") or ((a.get("type") or {}).get("description") or "")
            out[nm] = str(st)
    return out


def find_player_log(logs_ab: dict, name: str, team: str | None):
    """Exact name on posted team only; no opponent fuzzy bleed."""
    if team and team in logs_ab and name in logs_ab[team]:
        return logs_ab[team][name], name
    # case-insensitive exact on posted team
    if team and team in logs_ab:
        for nm, st in logs_ab[team].items():
            if nm.lower() == name.lower():
                return st, nm
    return None, name


def both_side(vals: list[float], line: float):
    if len(vals) < 5:
        return None
    l7 = vals[-7:]
    o_hits = sum(1 for x in l7 if x > line)
    u_hits = sum(1 for x in l7 if x < line)
    avg = mean(l7)
    o_cush = avg - line
    u_cush = line - avg
    by1 = sum(1 for x in l7 if abs(x - line) <= 1) / len(l7)
    # prefer clearer
    o_sc = o_hits * 100 + o_cush * 12 - by1 * 35
    u_sc = u_hits * 100 + u_cush * 12 - by1 * 35
    if o_sc >= u_sc:
        side, hits, cush, sc = "O", o_hits, o_cush, o_sc
    else:
        side, hits, cush, sc = "U", u_hits, u_cush, u_sc
    if side == "U" and cush < 1.0:
        if o_hits >= 5 and o_cush >= 1.5:
            side, hits, cush, sc = "O", o_hits, o_cush, o_sc
        else:
            return None
    if hits < 5:
        return None
    if side == "O" and cush < 1.5 and hits < 6:
        return None
    # dead-juice smash floors: fat relative cushion vs the posted line
    rel = cush / max(abs(line), 1.0)
    smash = (cush >= 18.0 and rel >= 0.16) or (side == "U" and cush >= 28.0 and rel >= 0.40)
    tier = "KEEP"
    if hits == 5 and cush < 2.5:
        tier = "RISK"
    elif cush < 2.0 and hits == 6:
        tier = "RISK"
    if smash:
        tier = "RISK"
    return {
        "side": side,
        "hits": hits,
        "cush": cush,
        "avg": avg,
        "l7": l7,
        "by1": by1,
        "score": sc,
        "tier": tier,
        "smash": smash,
    }


def main() -> None:
    now = datetime.now(ET).strftime("%-I:%M %p ET")
    posted = json.loads(POSTED.read_text()).get("rows") or []
    nfl_post = [r for r in posted if r.get("sport") == "nfl"]

    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates={STAMP}")
    # also late window Dec 14 1:20Z is on 13 ET evening — already in 1213 board
    games = []
    for e in sb.get("events") or []:
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odd = (c.get("odds") or [{}])[0]
        games.append(
            {
                "id": e["id"],
                "tip": tip(e["date"]),
                "game": f"{away['team']['abbreviation']}@{home['team']['abbreviation']}",
                "a": away["team"]["abbreviation"],
                "h": home["team"]["abbreviation"],
                "aid": away["team"]["id"],
                "hid": home["team"]["id"],
                "an": away["team"]["displayName"],
                "hn": home["team"]["displayName"],
                "spread": odd.get("details"),
                "ou": odd.get("overUnder"),
                "state": c["status"]["type"].get("name"),
                "detail": c["status"]["type"].get("detail"),
            }
        )

    print(f"SUNDAY NFL START {now} · games={len(games)} · posted={len(nfl_post)}")
    injury = load_injury_map()
    print(f"  injury tags loaded={len(injury)}")

    # cache team forms + player logs
    forms = {}
    logs = {}
    for g in games:
        for tid, ab in [(g["aid"], g["a"]), (g["hid"], g["h"])]:
            if ab not in forms:
                forms[ab] = team_form(tid, 10)
                print(f"  form {ab} W{sum(1 for r in forms[ab] if r['w'])}/10")
            if ab not in logs:
                logs[ab] = recent_player_logs(tid, ab, 10)
                print(f"  logs {ab} players={len(logs[ab])}")

    lines_out = []
    lines_out.append(f"YWP OS — NFL SUNDAY {STAMP} · {now}")
    lines_out.append("Protocol: DAILY-CONSTRUCTION · PLACE-SYSTEM · AIN 7-point · HARD GATE")
    lines_out.append("GATE: PASS date=20261213 sheets=597/597 (NFL via ESPN+posted; sheet sport bags nhl/nba/ncaam)")
    lines_out.append(f"Slate: {len(games)} NFL · posted props {len(nfl_post)} · injury tags {len(injury)}")
    lines_out.append("Locks: max 3 · sides ≠ props · ML over ≥9.5/10.5 cover · both-side O/U · no 12-leg SGPMAX")
    lines_out.append("")

    side_plays = []
    total_plays = []
    prop_plays = []

    lines_out.append("=" * 72)
    lines_out.append("BY GAME — sides / totals / posted props")
    lines_out.append("=" * 72)

    for g in games:
        af, hf = forms[g["a"]], forms[g["h"]]
        a_pf = mean([r["pf"] for r in af]) if af else 0
        h_pf = mean([r["pf"] for r in hf]) if hf else 0
        a_w = sum(1 for r in af if r["w"])
        h_w = sum(1 for r in hf if r["w"])
        pfpf = a_pf + h_pf
        ou = float(g["ou"]) if g.get("ou") is not None else None
        spread = g.get("spread") or ""

        lines_out.append(f"\n{g['tip']} {g['game']} · {spread} O/U{g['ou']} · {g['detail']}")
        lines_out.append(
            f"  FORM: {g['a']} W{a_w}/10 PF{a_pf:.1f} · {g['h']} W{h_w}/10 PF{h_pf:.1f} · PF+PF={pfpf:.1f}"
        )

        # ----- TOTALS -----
        if ou:
            edge = pfpf - ou
            joint = [x + y for x, y in zip([r["pf"] for r in af][-7:], [r["pf"] for r in hf][-7:])]
            if edge >= 0:
                side, hits, cush = "O", sum(1 for t in joint if t > ou), mean(joint) - ou
            else:
                side, hits, cush = "U", sum(1 for t in joint if t < ou), ou - mean(joint)
            abs_edge = abs(edge)
            tag = "CUT"
            if abs_edge >= 8 and hits >= 5:
                tag = "KEEP"
            elif abs_edge >= 5 and hits >= 4:
                tag = "RISK"
            why = f"PF+PF={pfpf:.1f} edge{edge:+.1f} joint L7 {hits}/7 cush{cush:+.1f} {joint}"
            lines_out.append(f"  [{tag}] {side}{ou} · {why}")
            if tag != "CUT":
                total_plays.append(
                    {
                        "tag": tag,
                        "pick": f"{side}{ou} {g['game']}",
                        "game": g["game"],
                        "family": "nfl_ou",
                        "score": abs_edge * 10 + hits * 20 + cush,
                        "why": why,
                        "ain": f"Matchup{'✓' if abs_edge>=8 else '~'} · Form{'✓' if hits>=5 else '~'} · Pace{'✓' if abs_edge>=8 else '~'} · Market{'✓' if cush>=3 else '~'}",
                    }
                )

        # ----- SIDES -----
        # parse favorite from details like "KC -2.5"
        parts = spread.split()
        fav = parts[0] if len(parts) >= 2 and parts[-1].startswith("-") else None
        try:
            line = abs(float(parts[-1])) if fav else None
        except Exception:
            line = None
        if fav and line is not None:
            dog = g["h"] if fav == g["a"] else g["a"]
            # chalk cover vs dog +line
            chalk_f = forms[fav]
            dog_f = forms[dog]
            chalk_w = sum(1 for r in chalk_f if r["w"])
            # dog cover proxy for +line
            if line <= 1.5:
                dog_cov = sum(1 for r in dog_f if r["cover1"])
            elif line <= 3.5:
                dog_cov = sum(1 for r in dog_f if r["cover3"])
            elif line <= 6.5:
                dog_cov = sum(1 for r in dog_f if r["cover6"])
            else:
                dog_cov = sum(1 for r in dog_f if r["cover7"])
            chalk_diffs = [r["diff"] for r in chalk_f][-7:]
            dog_diffs = [r["diff"] for r in dog_f][-7:]

            # ML over huge cover
            if line >= 9.5:
                lines_out.append(
                    f"  [BAN cover] {fav} -{line} — prefer {fav} ML (cover tax) · chalk W{chalk_w}/10"
                )
                side_plays.append(
                    {
                        "tag": "RISK",
                        "pick": f"{fav} ML (not -{line})",
                        "game": g["game"],
                        "family": "nfl_side",
                        "score": chalk_w * 12,
                        "why": f"huge cover BAN · chalk W{chalk_w}/10 L7diff{chalk_diffs}",
                        "ain": "Matchup~ · Form✓ · Situational✓ · Market✓ (ML>cover)",
                    }
                )
            # dog +line
            dog_tag = "CUT"
            if dog_cov >= 8 and chalk_w <= 6:
                dog_tag = "KEEP"
            elif dog_cov >= 7:
                dog_tag = "RISK"
            elif dog_cov >= 6 and chalk_w <= 5:
                dog_tag = "RISK"
            # soft plus on chalk (favorite listed but user-style +cushion when board is -3 and we board dog)
            lines_out.append(
                f"  [{dog_tag}] {dog} +{line} · dog cover~{dog_cov}/10 · chalk {fav} W{chalk_w}/10 · dog L7diff{dog_diffs}"
            )
            if dog_tag != "CUT":
                side_plays.append(
                    {
                        "tag": dog_tag,
                        "pick": f"{dog} +{line}",
                        "game": g["game"],
                        "family": "nfl_side",
                        "score": dog_cov * 15 - chalk_w * 3 + (5 if dog_tag == "KEEP" else 0),
                        "why": f"dog cover {dog_cov}/10 · chalk W{chalk_w}/10 · {spread}",
                        "ain": f"Matchup{'✓' if dog_cov>=8 else '~'} · Form{'✓' if dog_cov>=7 else '~'} · H2H~ · Market✓",
                    }
                )

            # soft favorite getting fictional plus isn't on board — board chalk ML when chalk rolling
            if chalk_w >= 8 and line <= 3.5:
                side_plays.append(
                    {
                        "tag": "RISK",
                        "pick": f"{fav} ML",
                        "game": g["game"],
                        "family": "nfl_side",
                        "score": chalk_w * 10,
                        "why": f"hot chalk W{chalk_w}/10 vs short number -{line}",
                        "ain": "Matchup~ · Form✓ · Injury~ · Market✓",
                    }
                )
                lines_out.append(f"  [RISK] {fav} ML · hot chalk W{chalk_w}/10 short number")

        # ----- TEAM TOTALS (offense floor) -----
        for ab, frm in [(g["a"], af), (g["h"], hf)]:
            pfs = [r["pf"] for r in frm]
            for tt_line in (20.5, 23.5, 16.5, 13.5):
                gres = both_side(pfs, tt_line)
                if not gres or gres["side"] != "O":
                    continue
                if gres["hits"] < 6:
                    continue
                # only board if team is home favorite or big chalk context
                tag = "KEEP" if gres["hits"] >= 7 and gres["cush"] >= 4 else "RISK"
                pick = f"{ab} TT O{tt_line}"
                why = f"L7 {gres['hits']}/7 {gres['l7']} avg{gres['avg']:.1f} cush{gres['cush']:+.1f}"
                # avoid junk low TT on bad teams
                if mean(pfs[-7:]) < tt_line + 2:
                    continue
                lines_out.append(f"  [{tag}] {pick} · {why}")
                side_plays.append(
                    {
                        "tag": tag,
                        "pick": pick,
                        "game": g["game"],
                        "family": "nfl_tt",
                        "score": gres["score"],
                        "why": why,
                        "ain": f"Form✓ · Pace✓ · Market{'✓' if gres['cush']>=4 else '~'}",
                    }
                )
                break  # one TT per team

        # ----- POSTED PROPS for this game -----
        g_props = [
            r
            for r in nfl_post
            if r.get("team") in (g["a"], g["h"])
        ]
        # map stat
        for r in g_props:
            name = r["player"]
            stat = (r.get("stat") or "").upper()
            line = float(r["line"])
            team = r.get("team")
            if team not in (g["a"], g["h"]):
                continue
            # tip OUT / IR / Doubtful hard ban
            ist = injury.get(name) or ""
            ist_l = ist.lower()
            if any(x in ist_l for x in ("out", "injured reserve", "doubtful", "ir")) and "active" not in ist_l:
                lines_out.append(f"  [BAN tip] {name} · ESPN status={ist} — skip prop")
                continue
            ps, name = find_player_log(logs, name, team)
            if not ps:
                continue
            key = None
            if "PASS" in stat and "TD" not in stat:
                key = "pass_yds"
            elif "PASS" in stat and "TD" in stat:
                key = "pass_td"
            elif "RUSH" in stat:
                key = "rush_yds"
            elif "REC" in stat and "YARD" in (r.get("stat_slug") or "").upper() or stat in (
                "REC_YDS",
                "RECEIVING_YARDS",
                "RECYDS",
                "REC_YD",
            ):
                key = "rec_yds"
            elif stat in ("REC", "RECEPTIONS") or "reception" in (r.get("stat_slug") or ""):
                key = "rec"
            else:
                slug = (r.get("stat_slug") or "").lower()
                if "passing-yard" in slug:
                    key = "pass_yds"
                elif "rushing-yard" in slug:
                    key = "rush_yds"
                elif "receiving-yard" in slug:
                    key = "rec_yds"
                elif "reception" in slug:
                    key = "rec"
                elif "passing" in slug and "td" in slug:
                    key = "pass_td"
            if not key:
                continue
            vals = ps.get(key) or []
            # role filters
            if key == "rush_yds" and mean((ps.get("rush_car") or [0])[-5:] or [0]) < 8:
                continue
            if key == "rec" and mean((ps.get("tgt") or [0])[-5:] or [0]) < 4:
                continue
            if key == "rec_yds" and mean((ps.get("tgt") or [0])[-5:] or [0]) < 4:
                continue
            if key == "pass_yds" and len(vals) < 5:
                continue
            gres = both_side(vals, line)
            if not gres:
                continue
            # low game total flag for pass yards
            note = ""
            if key == "pass_yds" and ou and ou <= 40 and gres["side"] == "O":
                note = f" · LOW TOTAL {ou} risk"
                if gres["tier"] == "KEEP":
                    gres["tier"] = "RISK"
            # Shedeur-class: many zeros
            if key == "pass_yds" and sum(1 for x in vals[-7:] if x < 10) >= 2:
                gres["tier"] = "CUT"
                note += " · not locked passer"
            # Questionable → never A PRIMARY
            if "questionable" in ist_l:
                note += f" · Q-tag {ist}"
                if gres["tier"] == "KEEP":
                    gres["tier"] = "RISK"
            if gres["tier"] == "CUT":
                lines_out.append(
                    f"  [CUT] {name} {gres['side']}{line} {key} · L7 {gres['hits']}/7 {gres['l7']}{note}"
                )
                continue
            pick = f"{name} {gres['side']}{line} {key.replace('_', ' ').upper()}"
            why = f"L7 {gres['hits']}/7 {gres['l7']} avg{gres['avg']:.1f} cush{gres['cush']:+.1f} by1={gres['by1']:.0%} · posted{note}"
            lines_out.append(f"  [{gres['tier']}] {pick} · {why}")
            prop_plays.append(
                {
                    "tag": gres["tier"],
                    "pick": pick,
                    "game": g["game"],
                    "family": "nfl_prop",
                    "score": gres["score"] + (10 if gres["tier"] == "KEEP" else 0),
                    "why": why,
                    "player": name,
                    "inj": ist or "Active/none",
                    "ain": f"Form{'✓' if gres['hits']>=6 else '~'} · Market{'✓' if gres['cush']>=3 else '~'} · Injury{'✓' if 'questionable' not in ist_l else '~'} · Script{'~' if note else '✓'}",
                }
            )

    # rank
    side_plays.sort(key=lambda x: -x["score"])
    total_plays.sort(key=lambda x: -x["score"])
    prop_plays.sort(key=lambda x: -x["score"])

    lines_out.append("\n" + "=" * 72)
    lines_out.append("RANKED SIDES / TT")
    lines_out.append("=" * 72)
    for i, p in enumerate(side_plays[:20], 1):
        lines_out.append(f"{i}. [{p['tag']}] {p['pick']} · {p['game']} · {p['why']}")
        lines_out.append(f"   AIN: {p['ain']}")

    lines_out.append("\n" + "=" * 72)
    lines_out.append("RANKED TOTALS")
    lines_out.append("=" * 72)
    for i, p in enumerate(total_plays[:12], 1):
        lines_out.append(f"{i}. [{p['tag']}] {p['pick']} · {p['why']}")
        lines_out.append(f"   AIN: {p['ain']}")

    lines_out.append("\n" + "=" * 72)
    lines_out.append("RANKED PROPS (posted)")
    lines_out.append("=" * 72)
    for i, p in enumerate(prop_plays[:25], 1):
        lines_out.append(f"{i}. [{p['tag']}] {p['pick']} · {p['game']} · {p['why']}")
        lines_out.append(f"   AIN: {p['ain']}")

    # PLACE construction — A KEEP-first · B RISK/structure · C hunt · max 3 · sides≠props
    keep_sides = [p for p in side_plays if p["tag"] == "KEEP"]
    risk_sides = [p for p in side_plays if p["tag"] == "RISK"]
    keep_props = [p for p in prop_plays if p["tag"] == "KEEP"]
    risk_props = [p for p in prop_plays if p["tag"] == "RISK"]
    keep_tot = [p for p in total_plays if p["tag"] == "KEEP"]
    risk_tot = [p for p in total_plays if p["tag"] == "RISK"]

    def diversify(plays, n=3, used_g=None, used_p=None):
        out = []
        used_g = set(used_g or [])
        used_p = set(used_p or [])
        local_g = set()
        local_p = set()
        for p in plays:
            if p["game"] in used_g or p["game"] in local_g:
                continue
            pl = p.get("player")
            if pl and (pl in used_p or pl in local_p):
                continue
            out.append(p)
            local_g.add(p["game"])
            if pl:
                local_p.add(pl)
            if len(out) >= n:
                break
        return out

    a_sides = diversify(keep_sides, 3)
    if len(a_sides) < 3:
        a_sides += diversify(risk_sides, 3 - len(a_sides), used_g={p["game"] for p in a_sides})

    # pin user-confirmed research into A props when present (Nix / Burrow pass yds)
    pin_names = {"Bo Nix", "Joe Burrow"}
    pinned = []
    for p in keep_props + risk_props:
        if p.get("player") in pin_names and "PASS YDS" in p["pick"]:
            if p not in pinned:
                pinned.append(p)
    pinned.sort(key=lambda x: (0 if x["tag"] == "KEEP" else 1, -x["score"]))

    def prop_priority(p):
        pk = p["pick"]
        # A identity: pass yds > rush yds > rest
        if "PASS YDS" in pk:
            band = 0
        elif "RUSH YDS" in pk:
            band = 1
        else:
            band = 2
        return (band, 0 if p["tag"] == "KEEP" else 1, -p["score"])

    keep_props_a = sorted(keep_props, key=prop_priority)
    a_props = diversify(pinned + keep_props_a, 3)
    if len(a_props) < 3:
        a_props += diversify(
            risk_props,
            3 - len(a_props),
            used_g={p["game"] for p in a_props},
            used_p={p.get("player") for p in a_props if p.get("player")},
        )
    a_tot = diversify(keep_tot, 3)

    used_side_g = {p["game"] for p in a_sides}
    used_prop_g = {p["game"] for p in a_props}
    used_prop_p = {p.get("player") for p in a_props if p.get("player")}
    used_tot_g = {p["game"] for p in a_tot}

    b_sides = diversify(keep_sides + risk_sides, 3, used_g=used_side_g)
    b_props = diversify(keep_props + risk_props, 3, used_g=used_prop_g, used_p=used_prop_p)
    b_tot = diversify(keep_tot + risk_tot, 3, used_g=used_tot_g)

    used_side_g |= {p["game"] for p in b_sides}
    used_prop_g |= {p["game"] for p in b_props}
    used_prop_p |= {p.get("player") for p in b_props if p.get("player")}
    used_tot_g |= {p["game"] for p in b_tot}

    c_sides = diversify(risk_sides, 3, used_g=used_side_g)
    c_props = diversify(risk_props, 3, used_g=used_prop_g, used_p=used_prop_p)
    c_tot = diversify(risk_tot, 3, used_g=used_tot_g)

    # research lane: surface Nix / Burrow if scored
    research = []
    for p in prop_plays:
        if p.get("player") in ("Bo Nix", "Joe Burrow") and "PASS YDS" in p["pick"]:
            research.append(p)

    lines_out.append("\n" + "=" * 72)
    lines_out.append("PLACE CARD")
    lines_out.append("=" * 72)
    lines_out.append("A PRIMARY 40% — sides OR props OR totals (separate tickets · max 3)")
    lines_out.append("A1 SIDES: " + " · ".join(p["pick"] for p in a_sides[:3]))
    lines_out.append("A2 PROPS: " + " · ".join(p["pick"] for p in a_props[:3]))
    lines_out.append("A3 TOTALS: " + " · ".join(p["pick"] for p in a_tot[:3] or ["—"]))
    lines_out.append("B STRUCTURAL 25% — RISK / dog cover / secondary KEEP")
    lines_out.append("B1 SIDES: " + " · ".join(p["pick"] for p in b_sides[:3] or ["—"]))
    lines_out.append("B2 PROPS: " + " · ".join(p["pick"] for p in b_props[:3] or ["—"]))
    lines_out.append("B3 TOTALS: " + " · ".join(p["pick"] for p in b_tot[:3] or ["—"]))
    lines_out.append("C HUNT 20% — climbs only · not identity")
    lines_out.append("C1 SIDES: " + " · ".join(p["pick"] for p in c_sides[:3] or ["—"]))
    lines_out.append("C2 PROPS: " + " · ".join(p["pick"] for p in c_props[:3] or ["—"]))
    if research:
        lines_out.append(
            "RESEARCH KEEP: " + " · ".join(f"{p['pick']} [{p['tag']}]" for p in research)
        )
    lines_out.append("")
    lines_out.append("BAN: 4+ legs · SGPMAX · sides+props same PRIMARY wallet · DEN-class ≥12.5 cover as spine")
    lines_out.append("     Pass TD O1.5 as A · Shedeur-class zeros · smash floors as lone A · tip OUT")
    lines_out.append("Win day = separate ≤3-leg tickets · sides ≠ props.")

    OUT.write_text("\n".join(lines_out) + "\n")
    print("wrote", OUT)

    def bag_line(label, plays):
        return f"{label}: " + (" · ".join(p["pick"] for p in plays[:3]) if plays else "—")

    place = [
        f"SUNDAY NFL PLACE — {STAMP} · {now}",
        "YWP OS · Gate PASS · sides ≠ props · max 3 · both-side O/U · tip OUT check",
        "",
        "========== A PRIMARY 40% ==========",
        bag_line("SIDES CASH3", a_sides),
        bag_line("PROPS CASH3", a_props),
        bag_line("TOTALS CASH3", a_tot),
        "",
        "========== B STRUCTURAL 25% ==========",
        bag_line("SIDES", b_sides),
        bag_line("PROPS", b_props),
        bag_line("TOTALS", b_tot),
        "",
        "========== C HUNT 20% ==========",
        bag_line("SIDES", c_sides),
        bag_line("PROPS", c_props),
        "",
    ]
    if research:
        place.append(
            "RESEARCH: " + " · ".join(f"{p['pick']} [{p['tag']}]" for p in research)
        )
        place.append("")
    place.append("========== TOP SIDES ==========")
    for p in (keep_sides + risk_sides)[:10]:
        place.append(f"  [{p['tag']}] {p['pick']} · {p['why']}")
    place.append("")
    place.append("========== TOP PROPS ==========")
    for p in (keep_props + risk_props)[:12]:
        place.append(f"  [{p['tag']}] {p['pick']} · {p['why']}")
    place.append("")
    place.append("========== TOP TOTALS ==========")
    for p in total_plays[:8]:
        place.append(f"  [{p['tag']}] {p['pick']} · {p['why']}")
    place.append("")
    place.append("========== TAP ORDER ==========")
    place.append("A1) " + " · ".join(p["pick"] for p in a_sides[:3]))
    place.append("A2) " + " · ".join(p["pick"] for p in a_props[:3]))
    if a_tot:
        place.append("A3) " + " · ".join(p["pick"] for p in a_tot[:3]))
    if b_sides:
        place.append("B1) " + " · ".join(p["pick"] for p in b_sides[:3]))
    if b_props:
        place.append("B2) " + " · ".join(p["pick"] for p in b_props[:3]))
    if b_tot:
        place.append("B3) " + " · ".join(p["pick"] for p in b_tot[:3]))
    place.append("")
    place.append("AIN: Matchup · L5/L10 · Situational · Injury/Rest · Pace · H2H · Market cushion")
    place.append("BAN: fat SGPMAX · mix sides+props on one A ticket · O1.5 pass TD spine · tip OUT")
    PLACE.write_text("\n".join(place) + "\n")
    print("wrote", PLACE)

    tap = [
        f"SUNDAY NFL TAP — {now} · max 3 · sides≠props",
        "Gate PASS 597/597 · ESPN+posted · tip OUT checked",
        "",
        "A1 SIDES: " + " · ".join(p["pick"] for p in a_sides[:3]),
        "A2 PROPS: " + " · ".join(p["pick"] for p in a_props[:3]),
        "A3 TOTALS: " + (" · ".join(p["pick"] for p in a_tot[:3]) if a_tot else "—"),
        "B1 SIDES: " + (" · ".join(p["pick"] for p in b_sides[:3]) if b_sides else "—"),
        "B2 PROPS: " + (" · ".join(p["pick"] for p in b_props[:3]) if b_props else "—"),
        "B3 TOTALS: " + (" · ".join(p["pick"] for p in b_tot[:3]) if b_tot else "—"),
        "C1 SIDES: " + (" · ".join(p["pick"] for p in c_sides[:3]) if c_sides else "—"),
        "C2 PROPS: " + (" · ".join(p["pick"] for p in c_props[:3]) if c_props else "—"),
        "",
        "User-confirmed KEEP lane: Bo Nix O199.5 posted · Burrow O268.5 · CHI TT O20.5",
        "BAN: 12-leg · Shedeur · BAL cold cover · sides+props same slip as A · tip OUT",
    ]
    TAP.write_text("\n".join(tap) + "\n")
    CLEAN.write_text(
        "\n".join(
            [
                f"SUNDAY NFL CLEAN — {STAMP}",
                "A SIDES: " + " · ".join(p["pick"] for p in a_sides[:3]),
                "A PROPS: " + " · ".join(p["pick"] for p in a_props[:3]),
                "A TOTALS: " + (" · ".join(p["pick"] for p in a_tot[:3]) if a_tot else "—"),
                "B SIDES: " + (" · ".join(p["pick"] for p in b_sides[:3]) if b_sides else "—"),
                "B PROPS: " + (" · ".join(p["pick"] for p in b_props[:3]) if b_props else "—"),
                "B TOTALS: " + (" · ".join(p["pick"] for p in b_tot[:3]) if b_tot else "—"),
            ]
        )
        + "\n"
    )
    print("wrote", TAP, CLEAN)
    print("DONE sides", len(side_plays), "props", len(prop_plays), "totals", len(total_plays))
    print("A1", [p["pick"] for p in a_sides[:3]])
    print("A2", [p["pick"] for p in a_props[:3]])
    print("A3", [p["pick"] for p in a_tot[:3]])
    print("B1", [p["pick"] for p in b_sides[:3]])
    print("B2", [p["pick"] for p in b_props[:3]])


if __name__ == "__main__":
    main()
