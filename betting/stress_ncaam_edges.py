#!/usr/bin/env python3
"""From-scratch NCAAM edge board: ESPN predictor vs market + L10 cover/totals."""

from __future__ import annotations

import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

OUT = Path(__file__).resolve().parent
ET = ZoneInfo("America/New_York")
UA = {"User-Agent": "Mozilla/5.0 ywp-ncaam-edges/2.0"}


def get(url: str):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=50) as r:
        return json.loads(r.read().decode())


def score_of(x) -> float:
    s = x.get("score")
    if isinstance(s, dict):
        return float(s.get("value") or s.get("displayValue") or 0)
    try:
        return float(s or 0)
    except Exception:
        return 0.0


def team_form(tid: str, n: int = 10) -> list[dict]:
    d = get(
        f"https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/teams/{tid}/schedule"
    )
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
                "date": (e.get("date") or "")[:10],
                "opp": opp["team"]["abbreviation"],
                "pf": pf,
                "pa": pa,
                "m": pf - pa,
                "w": pf > pa,
                "home": me.get("homeAway") == "home",
                "total": pf + pa,
            }
        )
    return done[-n:]


def close_ml(ml: dict, side: str):
    return ((ml.get(side) or {}).get("close") or {}).get("odds")


def parse_fav(details: str | None):
    if not details:
        return None, None
    m = re.match(r"(\S+)\s+([+-]?\d+(?:\.\d+)?)", details.strip())
    if not m:
        return None, None
    return m.group(1), float(m.group(2))


def is_home_fav(fav_abbr: str, a_abbr: str, h_abbr: str) -> bool | None:
    fu, au, hu = fav_abbr.upper(), a_abbr.upper(), h_abbr.upper()
    if fu == hu or hu.startswith(fu[:3]):
        return True
    if fu == au or au.startswith(fu[:3]):
        return False
    if fu in hu or hu in fu:
        return True
    if fu in au or au in fu:
        return False
    return None


def main() -> int:
    day = datetime.now(ET).date()
    stamp = day.strftime("%Y%m%d")
    sb = get(
        f"https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates={stamp}&groups=50&limit=300"
    )
    events = [
        e
        for e in (sb.get("events") or [])
        if e["status"]["type"].get("state") == "pre"
    ]
    print(f"OPEN pregame: {len(events)}")

    rows = []
    for i, e in enumerate(events):
        c = e["competitions"][0]
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        odds = (c.get("odds") or [{}])[0]
        details = odds.get("details")
        ou = odds.get("overUnder")
        if not details and ou is None:
            continue
        ml = odds.get("moneyline") or {}
        a_ml, h_ml = close_ml(ml, "away"), close_ml(ml, "home")
        a, h = away["team"], home["team"]
        a_rec = (away.get("records") or [{}])[0].get("summary")
        h_rec = (home.get("records") or [{}])[0].get("summary")
        fav_abbr, fav_line = parse_fav(details)

        a_form = team_form(a["id"], 10)
        h_form = team_form(h["id"], 10)

        try:
            sm = get(
                f"https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event={e['id']}"
            )
            pred = sm.get("predictor") or {}
        except Exception:
            pred = {}
        h_proj = float((pred.get("homeTeam") or {}).get("gameProjection") or 0)
        a_proj = float((pred.get("awayTeam") or {}).get("gameProjection") or 0)

        fav_is_home = (
            is_home_fav(fav_abbr, a["abbreviation"], h["abbreviation"])
            if fav_abbr
            else None
        )
        abs_line = abs(fav_line) if fav_line is not None else None
        model_home_fav = h_proj >= a_proj
        model_fav_abbr = h["abbreviation"] if model_home_fav else a["abbreviation"]
        model_dog_abbr = a["abbreviation"] if model_home_fav else h["abbreviation"]
        model_fav_pct = max(h_proj, a_proj)

        market_fav_abbr = None
        market_dog_abbr = None
        if fav_is_home is not None:
            market_fav_abbr = h["abbreviation"] if fav_is_home else a["abbreviation"]
            market_dog_abbr = a["abbreviation"] if fav_is_home else h["abbreviation"]
        agree = (
            market_fav_abbr == model_fav_abbr if market_fav_abbr is not None else None
        )

        fav_rows = h_form if fav_is_home else a_form
        dog_rows = a_form if fav_is_home else h_form
        if fav_is_home is None:
            fav_rows, dog_rows = h_form, a_form

        fc = dc = fn = dn = 0
        if abs_line is not None and fav_rows:
            fc = sum(1 for r in fav_rows if r["m"] > abs_line)
            fn = len(fav_rows)
            dc = sum(1 for r in dog_rows if r["m"] > -abs_line)
            dn = len(dog_rows)
        fw = sum(1 for r in fav_rows if r["w"])
        dw = sum(1 for r in dog_rows if r["w"])

        n = min(10, len(a_form), len(h_form))
        combos = (
            [a_form[-n:][j]["pf"] + h_form[-n:][j]["pf"] for j in range(n)]
            if n
            else []
        )
        ou_f = float(ou) if ou is not None else None
        o_hits = u_hits = 0
        if ou_f and combos:
            o_hits = sum(1 for x in combos if x > ou_f)
            u_hits = sum(1 for x in combos if x < ou_f)
        pace = None
        if a_form and h_form:
            pace = sum(r["pf"] for r in a_form) / len(a_form) + sum(
                r["pf"] for r in h_form
            ) / len(h_form)

        edges: list[str] = []
        plays: list[dict] = []

        # Model disagrees with market — model side getting points
        if agree is False and model_fav_pct >= 55 and abs_line is not None:
            plays.append(
                {
                    "pick": f"{model_fav_abbr} +{abs_line}",
                    "tag": "EDGE",
                    "kind": "model_dog_gets_pts",
                    "why": (
                        f"model {model_fav_pct:.0f}% on {model_fav_abbr} but market "
                        f"favors {market_fav_abbr} {fav_line}"
                    ),
                }
            )
            edges.append("MODEL≠MARKET")

        if agree and model_fav_pct >= 78 and abs_line is not None:
            if abs_line >= 20.5:
                plays.append(
                    {
                        "pick": f"{model_fav_abbr} ML",
                        "tag": "RISK-KEEP",
                        "kind": "monster_ml",
                        "why": f"model {model_fav_pct:.0f}% · no ≥20.5 spine",
                    }
                )
            elif abs_line >= 10.5:
                plays.append(
                    {
                        "pick": f"{model_fav_abbr} ML",
                        "tag": "RISK-KEEP",
                        "kind": "teen_ml",
                        "why": f"model {model_fav_pct:.0f}% · prefer ML over -{abs_line}",
                    }
                )
                if fn and fc / fn <= 0.45 and model_fav_pct < 88:
                    plays.append(
                        {
                            "pick": f"{model_dog_abbr} +{abs_line}",
                            "tag": "LEAN",
                            "kind": "soft_teen",
                            "why": f"fav cover only {fc}/{fn}",
                        }
                    )
            elif abs_line <= 8.5 and fc >= 6 and fw >= 6:
                plays.append(
                    {
                        "pick": f"{market_fav_abbr} {fav_line}",
                        "tag": "RISK-KEEP",
                        "kind": "cover_ok",
                        "why": f"model {model_fav_pct:.0f}% · cover {fc}/{fn} · W {fw}/{fn}",
                    }
                )
                edges.append("COVER+MODEL")
            else:
                plays.append(
                    {
                        "pick": f"{model_fav_abbr} ML",
                        "tag": "LEAN",
                        "kind": "win_first",
                        "why": f"model {model_fav_pct:.0f}% · win then cover",
                    }
                )

        if (
            agree
            and model_fav_pct >= 70
            and abs_line is not None
            and 2.5 <= abs_line <= 7.5
            and fw >= 7
            and fc >= 6
        ):
            tag = (
                "KEEP"
                if (model_fav_pct >= 80 and fc >= 7 and fw >= 7)
                else "RISK-KEEP"
            )
            plays.append(
                {
                    "pick": f"{market_fav_abbr} {fav_line}",
                    "tag": tag,
                    "kind": "form_spread",
                    "why": f"hot fav W{fw}/{fn} cover {fc}/{fn} model {model_fav_pct:.0f}%",
                }
            )
            edges.append("HOT_FAV")

        if ou_f and n >= 7:
            if o_hits >= 8 and pace and pace >= ou_f + 8:
                plays.append(
                    {
                        "pick": f"OVER {ou_f}",
                        "tag": "RISK-KEEP" if o_hits >= 9 else "LEAN",
                        "kind": "total",
                        "why": f"O {o_hits}/{n} pacePF≈{pace:.1f}",
                    }
                )
                edges.append("OVER")
            elif u_hits >= 8 and pace and pace <= ou_f - 5:
                plays.append(
                    {
                        "pick": f"UNDER {ou_f}",
                        "tag": "RISK-KEEP" if u_hits >= 9 else "LEAN",
                        "kind": "total",
                        "why": f"U {u_hits}/{n} pacePF≈{pace:.1f}",
                    }
                )
                edges.append("UNDER")

        seen: set[str] = set()
        uniq = []
        for p in plays:
            if p["pick"] in seen:
                continue
            seen.add(p["pick"])
            uniq.append(p)

        row = {
            "id": e["id"],
            "game": f"{a['abbreviation']} @ {h['abbreviation']}",
            "names": f"{a['displayName']} @ {h['displayName']}",
            "start": e["date"],
            "details": details,
            "ou": ou,
            "ml": {"away": a_ml, "home": h_ml},
            "records": {"away": a_rec, "home": h_rec},
            "model": {
                "home": h_proj,
                "away": a_proj,
                "fav": model_fav_abbr,
                "fav_pct": model_fav_pct,
            },
            "market": {
                "fav": market_fav_abbr,
                "dog": market_dog_abbr,
                "line": fav_line,
                "abs": abs_line,
                "agree": agree,
            },
            "form": {
                "fav_w": fw,
                "dog_w": dw,
                "fav_n": fn or len(fav_rows),
                "dog_n": dn or len(dog_rows),
                "fav_cover": f"{fc}/{fn}" if fn else None,
                "dog_cover": f"{dc}/{dn}" if dn else None,
                "away_l5_m": [int(r["m"]) for r in a_form[-5:]],
                "home_l5_m": [int(r["m"]) for r in h_form[-5:]],
            },
            "total_stats": {
                "O": o_hits,
                "U": u_hits,
                "n": n,
                "pace": pace,
                "combos": combos,
            },
            "edges": edges,
            "plays": uniq,
        }
        rows.append(row)
        if uniq:
            bits = "; ".join(f"{p['tag']} {p['pick']}" for p in uniq)
            print(
                f"EDGE {row['game']:16} {details} model {model_fav_abbr} "
                f"{model_fav_pct:.0f}% | {bits}"
            )
        elif i % 20 == 0:
            print(f"... {i+1}/{len(events)} scanned, boardable={len(rows)}")

    # Props for teams on edged games
    sheets_path = Path("/cursor/stores/self/betting/GATE_SHEETS_20261202.json")
    props: list[dict] = []
    if sheets_path.exists():
        sheets = json.loads(sheets_path.read_text())
        teams_needed = set()
        for r in rows:
            if not r["plays"]:
                continue
            if any(p["tag"] in ("EDGE", "KEEP", "RISK-KEEP") for p in r["plays"]):
                a_ab, h_ab = r["game"].split(" @ ")
                teams_needed.add(a_ab.strip())
                teams_needed.add(h_ab.strip())
        by = {}
        for name, s in sheets.items():
            if s.get("sport") != "ncaam":
                continue
            by.setdefault(s.get("team"), []).append((name, s))
        for t in sorted(teams_needed):
            for name, s in by.get(t) or []:
                for kind, key, lines in (
                    ("PTS", "points", [10.5, 12.5, 14.5, 16.5, 18.5]),
                    ("REB", "totalRebounds", [5.5, 6.5, 7.5, 8.5]),
                    ("AST", "assists", [3.5, 4.5, 5.5]),
                ):
                    vals = []
                    for row in (s.get("rows") or [])[:7]:
                        v = row.get(key)
                        if v is None:
                            continue
                        vals.append(float(v))
                    if len(vals) < 7:
                        continue
                    for line in lines:
                        hits = sum(1 for v in vals if v > line)
                        if hits >= 6:
                            props.append(
                                {
                                    "player": name,
                                    "team": t,
                                    "stat": kind,
                                    "line": line,
                                    "hits": f"{hits}/7",
                                    "miss": [v for v in vals if v <= line],
                                    "l7": vals,
                                    "tag": "KEEP" if hits == 7 else "RISK-KEEP",
                                }
                            )

    props.sort(
        key=lambda p: (
            0 if p["tag"] == "KEEP" else 1,
            -int(p["hits"].split("/")[0]),
            p["team"],
            p["player"],
        )
    )
    # de-dupe player to best line per stat
    prop_keep = []
    seen_ps = set()
    for p in props:
        key = (p["player"], p["stat"])
        if key in seen_ps:
            continue
        # prefer softest KEEP line
        seen_ps.add(key)
        prop_keep.append(p)

    payload = {
        "date": day.isoformat(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "method": "from-scratch NCAAM edges: predictor vs market + L10 cover/totals + props",
        "n_open_pre": len(events),
        "n_with_odds": len(rows),
        "board": rows,
        "props": prop_keep[:80],
    }
    js = OUT / f"NCAAM-EDGES-{stamp}.json"
    js.write_text(json.dumps(payload, indent=2))

    # Render
    lines = [
        f"NCAAM EDGES FROM SCRATCH — {payload['date']} ({datetime.now(ET).strftime('%H:%M ET')})",
        f"Open pregame: {len(events)} · with odds: {len(rows)}",
        "Method: model vs market · L10 cover · totals · props · matchup-first · no ≥20.5 spines",
        "",
        "=== LIST 2 BETTER ===",
    ]
    flat = []
    for r in rows:
        for p in r["plays"]:
            if p["tag"] not in ("EDGE", "KEEP", "RISK-KEEP", "LEAN"):
                continue
            score = {"EDGE": 100, "KEEP": 90, "RISK-KEEP": 70, "LEAN": 40}[p["tag"]]
            if p["kind"] == "model_dog_gets_pts":
                score += 20
            if p["kind"] == "form_spread":
                score += 12
            if p["kind"] == "cover_ok":
                score += 10
            if p["kind"] == "total":
                score += 6
            if p["kind"] == "monster_ml":
                score -= 25
            if p["kind"] == "teen_ml":
                score += 4
            flat.append((score, r, p))
    flat.sort(key=lambda x: (-x[0], -x[1]["model"]["fav_pct"]))

    for score, r, p in flat:
        if p["tag"] == "LEAN":
            continue
        lines.append(f"[{p['tag']}] {r['game']} · {p['pick']} · {p['kind']}")
        lines.append(
            f"         model {r['model']['fav']} {r['model']['fav_pct']:.0f}% "
            f"(H{r['model']['home']:.0f}/A{r['model']['away']:.0f}) · "
            f"market {r['details']} · agree={r['market']['agree']}"
        )
        lines.append(
            f"         form fav W{r['form']['fav_w']}/{r['form']['fav_n']} "
            f"cover {r['form']['fav_cover']} · dog cover {r['form']['dog_cover']} · "
            f"rec {r['records']}"
        )
        lines.append(f"         why: {p['why']}")
        lines.append(
            f"         L5 m away {r['form']['away_l5_m']} · home {r['form']['home_l5_m']}"
        )

    lines.append("")
    lines.append("=== LEANS ===")
    for score, r, p in flat:
        if p["tag"] != "LEAN":
            continue
        lines.append(
            f"[LEAN] {r['game']} · {p['pick']} · {p['why']} · model {r['model']['fav_pct']:.0f}%"
        )

    lines.append("")
    lines.append("=== PROP FLOORS (edged-game teams, L7) ===")
    for p in prop_keep[:35]:
        lines.append(
            f"  [{p['tag']}] {p['hits']} {p['player']} ({p['team']}) "
            f"O{p['line']} {p['stat']} miss={p['miss']}"
        )

    # Build suggested tickets from top unique games
    lines.append("")
    lines.append("=== SUGGESTED TICKETS ===")
    cash = []
    used_games = set()
    for score, r, p in flat:
        if p["tag"] not in ("EDGE", "KEEP", "RISK-KEEP"):
            continue
        if p["kind"] == "monster_ml":
            continue
        if r["game"] in used_games:
            continue
        if p["kind"] == "total":
            continue  # sides first for cash
        cash.append((r, p))
        used_games.add(r["game"])
        if len(cash) >= 6:
            break
    lines.append("CASH sides:")
    for r, p in cash:
        lines.append(f"  · {p['pick']} ({r['game']}) [{p['tag']}] model {r['model']['fav_pct']:.0f}%")

    totals = []
    for score, r, p in flat:
        if p["kind"] == "total" and p["tag"] in ("RISK-KEEP", "LEAN"):
            totals.append((r, p))
    if totals:
        lines.append("Totals adds:")
        for r, p in totals[:4]:
            lines.append(f"  · {p['pick']} ({r['game']}) [{p['tag']}] {p['why']}")

    prop_adds = [p for p in prop_keep if p["tag"] == "KEEP"][:4]
    if prop_adds:
        lines.append("Prop adds (confirm HR):")
        for p in prop_adds:
            lines.append(
                f"  · {p['player']} O{p['line']} {p['stat']} ({p['team']}) {p['hits']}"
            )

    txt = "\n".join(lines) + "\n"
    tx = OUT / f"NCAAM-EDGES-{stamp}.txt"
    tx.write_text(txt)
    print(f"wrote {tx}")
    print(f"wrote {js}")
    print(txt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
