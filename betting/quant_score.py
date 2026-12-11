#!/usr/bin/env python3
"""Quant portfolio scorer — locked 2026-12-09 after $115 wipe autopsy.

Score every candidate on clear rate, cushion, by-1 risk, pay-zone fit,
and ticket construction risk. PLACE A–E is derived from scores, not vibes.

Formulas (all markets):
  clear7   = hits_L7 / n_L7
  cush     = mean(L7) - line
  by1      = share of L7 prints in (line-0.5, line]  (miss-by-1 / print-at-line)
  cliff    = share of season with thin minutes / zero-shot games
  queta    = 1 if cush in [2.0, 3.5] and clear7 in [6/7, 7/7] else 0  (pay-zone)
  smash    = 1 if cush > 4.8 and clear7 == 1.0  (dead juice — skip A)
  hook     = 1 if market in {AST≤3.5, 3PT≤1.5, STL 0.5, SOG 1.5 soft}

  base = 100*clear7 + 12*cush - 35*by1 - 20*cliff - 25*hook
  base += 18 if queta else 0
  base -= 30 if smash else 0
  base += min(15, 2*edge) for totals (PF+PF - posted)

  place_tier from score + hard locks:
    A: score≥78, by1≤0.20, not hook, not smash, soccer=TT O0.5 zeros0 only
    B: structural / OUT / dog PL
    C: score≥62 or Queta hunt / climbs / SOG2
    D: bang
    E: singles
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from statistics import mean
from typing import Iterable, Optional


@dataclass
class QuantResult:
    pick: str
    market: str
    line: float
    score: float
    clear7: float
    cush: float
    by1: float
    cliff: float
    queta: bool
    smash: bool
    hook: bool
    tier: str
    unit: float
    why: str
    vals_l7: list
    edge: Optional[float] = None

    def to_dict(self):
        return asdict(self)


def _safe_mean(xs: Iterable[float]) -> float:
    xs = [float(x) for x in xs]
    return mean(xs) if xs else 0.0


def quant_score(
    *,
    pick: str,
    market: str,
    line: float,
    vals: list[float],
    season: Optional[list[float]] = None,
    minutes: Optional[list[float]] = None,
    edge: Optional[float] = None,
    is_soccer_tt: bool = False,
    zeros_l5: Optional[int] = None,
    structural: bool = False,
    force_hunt: bool = False,
    side: str = "OVER",
) -> QuantResult:
    """Score one posted-line candidate.

    vals / minutes / season are **oldest→newest** (gate dated order, LOCKED 2026-12-11).
    L7/L5 = the **tail** (most recent). Prior bug used vals[:7] and graded stale games
    as live form (Paul George O17.5 false A on 12/11).

    side = OVER | UNDER (LOCKED 2026-12-11 — lost parlays flipped). Always score both
    sides on props/totals; pick the clearer side. Soft UNDER without cushion = CUT.
    """
    side_u = (side or "OVER").upper().strip()
    if side_u not in ("OVER", "UNDER"):
        side_u = "OVER"

    vals = [float(v) for v in vals if v is not None]
    season = [float(v) for v in (season or vals) if v is not None]
    l7 = vals[-7:]
    n = len(l7)
    if n < 5:
        return QuantResult(
            pick=pick,
            market=market,
            line=line,
            score=0.0,
            clear7=0.0,
            cush=0.0,
            by1=1.0,
            cliff=1.0,
            queta=False,
            smash=False,
            hook=True,
            tier="CUT",
            unit=0.0,
            why="n<5",
            vals_l7=l7,
            edge=edge,
        )

    mean7 = _safe_mean(l7)
    if side_u == "UNDER":
        # UNDER clears when print is strictly below the line
        hits = sum(1 for v in l7 if v < line)
        cush = line - mean7
        # by-1: print at/just over line (miss under by ≤1)
        by1_n = sum(1 for v in l7 if line <= v < (line + 1.0))
    else:
        hits = sum(1 for v in l7 if v > line)
        cush = mean7 - line
        # by-1: print at floor or miss by ≤1 (classic Queta/Wells/Castle A+R kill)
        by1_n = sum(1 for v in l7 if (line - 1.0) < v <= line)
    clear7 = hits / n
    by1 = by1_n / n

    if minutes:
        recent_m = [m for m in minutes[-10:] if m is not None]
        cliff = sum(1 for m in recent_m if m < 22) / max(1, len(recent_m))
    else:
        # NHL / soccer proxy: blank rate in recent season window
        recent_s = season[-10:]
        cliff = sum(1 for v in recent_s if v <= 0) / max(1, len(recent_s))

    mkt_u = market.upper()
    is_game_total = mkt_u in ("OVER", "UNDER")
    hook = False
    if "AST" in mkt_u and line <= 3.5:
        hook = True
    if "3PT" in mkt_u or "THREE" in mkt_u:
        if line <= 1.5:
            hook = True
    if "STL" in mkt_u and line <= 0.5:
        hook = True
    if "SOG" in mkt_u and line <= 1.5 and cush < 1.2:
        hook = True
    if "A+R" in mkt_u or "AST+REB" in mkt_u or "RA" in mkt_u:
        # Castle-class combo — demote vs PTS
        hook = True

    # Queta pay-zone is a PLAYER-PROP shape only (not TT / totals / ML / PL)
    prop_like = any(
        k in mkt_u
        for k in ("PTS", "REB", "AST", "3PT", "STL", "BLK", "SOG", "A+R", "PASS", "RUSH", "REC")
    )
    # smash = dead-juice floor (huge cush). Full 7/7 or cush>4.8 on props.
    # Applies to BOTH sides — U24.5 on a 5-ppg bench is not a hunt, it's noise.
    smash = prop_like and ((cush > 4.8 and hits == n) or (cush > 6.0 and hits >= 6))
    queta = prop_like and (2.0 <= cush <= 3.5) and (hits >= 6) and (not smash)

    # Soft UNDER without real cushion = skip (not an identity play)
    if side_u == "UNDER" and prop_like and cush < 1.0:
        force_hunt = True
        if clear7 < (5 / 7):
            smash = False
            queta = False

    score = 100.0 * clear7 + 12.0 * cush - 35.0 * by1 - 20.0 * cliff - (25.0 if hook else 0.0)
    if queta:
        score += 18.0
    if smash:
        score -= 30.0
        # absurd soft unders (cush≥8) are CUT — not C HUNT noise
        if side_u == "UNDER" and cush >= 8.0:
            score -= 80.0
    if edge is not None:
        score += max(-20.0, min(20.0, 2.0 * edge))
        # hard totals lock: < +8 cannot be A spine (OVER or UNDER)
        if is_game_total and edge < 8:
            force_hunt = True
        if is_game_total and edge >= 8 and clear7 >= 0.8:
            score += 10.0

    # soccer TT hard lock (OVER only — TT under is not A spine)
    if is_soccer_tt:
        z = zeros_l5 if zeros_l5 is not None else sum(1 for v in l7[-5:] if v <= 0)
        if side_u == "UNDER":
            force_hunt = True
            score -= 20.0
        if line > 0.5:
            force_hunt = True  # O1.5 = HUNT only
            score -= 8.0
        if z >= 1 and line <= 0.5:
            score -= 40.0  # blank risk on PRIMARY TT
        if z == 0 and line <= 0.5 and hits >= 5 and side_u == "OVER":
            score += 12.0

    # tier assignment
    tier = "CUT"
    unit = 0.0
    if structural and score >= 55:
        tier, unit = "B", 0.85
    elif force_hunt and score >= 55:
        tier, unit = "C", 0.35
    elif (
        score >= 78
        and by1 <= 0.20
        and not hook
        and not smash
        and not force_hunt
        and (not is_soccer_tt or (line <= 0.5 and (zeros_l5 or 0) == 0 and side_u == "OVER"))
    ):
        tier, unit = "A", 1.25
    elif score >= 70 and by1 <= 0.35:
        # Queta-shape / smash / soft climb — never A spine after 12/08
        if queta or smash or by1 > 0.15 or hook:
            tier, unit = "C", 0.5
        else:
            tier, unit = "A", 1.0
    elif score >= 62:
        tier, unit = "C", 0.5
    elif score >= 50:
        tier, unit = "D", 0.3
    elif score >= 40:
        tier, unit = "E", 0.25
    else:
        tier, unit = "CUT", 0.0

    # by-1 / Queta / smash demotion: never A
    if tier == "A" and (by1 > 0.20 or queta or smash):
        tier, unit = "C", 0.5

    # Totals with edge≥+8 can stay A only if clear≥5/7 (not 4/7 thin)
    if tier == "A" and edge is not None and is_game_total and clear7 < (5 / 7):
        tier, unit = "C", 0.4

    # Soft UNDER props never A identity (need real cush + clear; still HUNT OK)
    if side_u == "UNDER" and prop_like and tier == "A":
        if cush < 2.0 or clear7 < (6 / 7):
            tier, unit = "C", 0.5

    # Dead-juice smash UNDER (U24.5 on bench) = CUT, not hunt filler
    if side_u == "UNDER" and prop_like and smash and cush >= 8.0:
        tier, unit = "CUT", 0.0

    # NHL SOG never PRIMARY (PLACE-SYSTEM: SOG2 separate ≤2, never on A)
    if "SOG" in mkt_u and tier == "A":
        tier, unit = "C", 0.5

    why_bits = [
        f"side={side_u[0]}",
        f"clr{hits}/{n}",
        f"cush{cush:+.1f}",
        f"by1={by1:.0%}",
        f"cliff={cliff:.0%}",
        f"Q={int(queta)}",
        f"H={int(hook)}",
        f"S={int(smash)}",
        f"sc={score:.0f}",
    ]
    if edge is not None:
        why_bits.append(f"edge{edge:+.1f}")
    if zeros_l5 is not None:
        why_bits.append(f"zL5={zeros_l5}")

    out_market = market
    if prop_like and side_u == "UNDER" and not str(market).upper().startswith("U"):
        out_market = f"U {market}"
    elif is_game_total:
        out_market = side_u

    return QuantResult(
        pick=pick,
        market=out_market,
        line=float(line),
        score=round(score, 2),
        clear7=round(clear7, 3),
        cush=round(cush, 2),
        by1=round(by1, 3),
        cliff=round(cliff, 3),
        queta=queta,
        smash=smash,
        hook=hook,
        tier=tier,
        unit=unit,
        why=" ".join(why_bits),
        vals_l7=l7,
        edge=edge,
    )


def best_ou_side(**kwargs) -> QuantResult:
    """Score OVER and UNDER on the same line; return the clearer side.

    Callers must not default to OVER. Autopsy 12/10: LeBron/Joe/Bertuzzi/Eichel
    and TNF O39.5 all printed under the line — overs-only analysis missed the flip.
    """
    pick_base = kwargs.pop("pick", "")
    line = kwargs.get("line")
    edge = kwargs.get("edge")
    market = str(kwargs.get("market", "")).upper()

    over_pick = pick_base
    under_pick = pick_base
    if line is not None and f" O{line} " in pick_base:
        under_pick = pick_base.replace(f" O{line} ", f" U{line} ", 1)
    elif pick_base.startswith("OVER "):
        under_pick = "UNDER " + pick_base[len("OVER ") :]
    elif line is not None and f" U{line} " in pick_base:
        over_pick = pick_base.replace(f" U{line} ", f" O{line} ", 1)
    elif pick_base.startswith("UNDER "):
        over_pick = "OVER " + pick_base[len("UNDER ") :]

    kw_o = dict(kwargs)
    kw_u = dict(kwargs)
    if edge is not None and market in ("OVER", "UNDER"):
        # edge arg is always OVER-signed (pfpf - ou). Flip for UNDER.
        kw_o["market"] = "OVER"
        kw_o["edge"] = float(edge)
        kw_u["market"] = "UNDER"
        kw_u["edge"] = -float(edge)

    q_o = quant_score(pick=over_pick, side="OVER", **kw_o)
    q_u = quant_score(pick=under_pick, side="UNDER", **kw_u)
    if (q_u.score, q_u.clear7, q_u.cush) > (q_o.score, q_o.clear7, q_o.cush):
        return q_u
    return q_o


def portfolio_risk(legs: list[QuantResult]) -> dict:
    """Construction risk for a proposed ticket. Caps fat tickets."""
    n = len(legs)
    fat = n > 3
    by1_mean = _safe_mean(l.by1 for l in legs) if legs else 1.0
    hook_n = sum(1 for l in legs if l.hook)
    queta_n = sum(1 for l in legs if l.queta)
    joint = 1.0
    for l in legs:
        joint *= max(0.05, l.clear7 * (1.0 - 0.5 * l.by1))
    # Kelly-ish unit: bank fraction shrinks with joint miss risk
    kelly_u = max(0.15, min(1.5, 2.2 * joint))
    if fat:
        kelly_u = 0.0
    ok = (not fat) and hook_n <= 1 and n >= 1
    return {
        "legs": n,
        "fat": fat,
        "by1_mean": round(by1_mean, 3),
        "hook_n": hook_n,
        "queta_n": queta_n,
        "joint_clear_proxy": round(joint, 3),
        "kelly_u": round(kelly_u, 2),
        "ok": ok,
        "ban_reason": "max 3 legs" if fat else ("too many hooks" if hook_n > 1 else ""),
    }


def _family(pick: str) -> str:
    p = pick.upper()
    if "TT O" in p:
        return "soccer_tt"
    if "SOG" in p:
        return "nhl_sog"
    if "+1.5" in p:
        return "nhl_pl"
    if p.startswith("OVER") or p.startswith("UNDER") or " OVER " in f" {p}" or " UNDER " in f" {p}":
        if any(x in p for x in ("UCL", "CHAMP", "LALIGA", "EPL", "UEL")):
            return "soccer_ou"
        return "ncaam_ou"
    if " ML" in f" {p}" or p.endswith("ML") or "FORM ML" in p:
        return "ml"
    if any(x in p for x in ("PTS", "REB", "AST", "3PT")):
        return "ncaam_prop"
    return "other"


def build_cash3(pool: list[QuantResult], *, max_tickets: int = 6) -> list[dict]:
    """Greedy CASH3 from highest-score A/B/C legs. Cap 1 family per slip when possible."""
    ranked = sorted(
        [p for p in pool if p.tier in ("A", "B", "C") and p.unit > 0],
        key=lambda x: (-x.score, x.by1),
    )
    used = set()
    tickets = []
    i = 0
    while len(tickets) < max_tickets and i < len(ranked):
        seed = ranked[i]
        i += 1
        if seed.pick in used:
            continue
        legs = [seed]
        fams = {_family(seed.pick)}
        for cand in ranked:
            if cand.pick in {l.pick for l in legs} or cand.pick in used:
                continue
            fam = _family(cand.pick)
            # soccer TT slips stay soccer-only; otherwise diversify families
            if "soccer_tt" in fams and fam != "soccer_tt":
                continue
            if fam == "soccer_tt" and fams - {"soccer_tt"}:
                continue
            if fam in fams and fam in ("ncaam_ou", "nhl_sog"):
                continue  # don't stack 3 overs or 3 SOG
            trial = legs + [cand]
            risk = portfolio_risk(trial)
            if not risk["ok"]:
                continue
            legs.append(cand)
            fams.add(fam)
            if len(legs) == 3:
                break
        if len(legs) < 2:
            continue
        risk = portfolio_risk(legs)
        if not risk["ok"]:
            continue
        for l in legs:
            used.add(l.pick)
        tickets.append(
            {
                "legs": [l.pick for l in legs],
                "tiers": [l.tier for l in legs],
                "scores": [l.score for l in legs],
                "risk": risk,
                "bucket": legs[0].tier,
                "families": sorted(fams),
            }
        )
    return tickets
