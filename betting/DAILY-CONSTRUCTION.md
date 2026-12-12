# DAILY CONSTRUCTION — DEFAULT LAW

**Status: LOCKED 2026-12-06**  
**Source autopsy:** `WHAT-WE-NEED-20261206.md`  
**Place OS:** `PLACE-SYSTEM.md`  
**Sport rules:** `HARD_RULES.md` · `ACCURACY_RULES.md`

This is **the only way we construct and place tickets every day** unless:
1. The user **explicitly requests** a different shape, or  
2. **Updated graded data / a new locked autopsy** replaces this file (same authority as HARD_RULES locks).

Agent preference, “juice looks good,” or one hot night does **not** override this.

---

## Non-negotiables (every card)

1. **Hole is construction, not picks.** Ship PLACE buckets, not only KEEP lists.
2. **PRIMARY = floors only** — soccer TT zerosL5=0 · NBA soft floors dual-window · dog PL on −200 chalk · OUT-script usage heirs. **No climbs on A.**
3. **Publish cleanest, not loudest.** X3 / NIGHT1 = lowest blank-risk / cleanest thesis — not the headline club or juiciest climb.
4. **Max 3 legs per A/B/C slip** (BANG max 5). **Ticket count is free** when unit size is low — fire more separate 3-leg tickets across buckets. Never one fat 8–10 leg bankroll SGPMAX.
5. **Split families:** soccer alone · NFL sides ≠ NFL props · NHL PL ≠ SOG2 · don’t let one miss nuke the day.
6. **Buckets / stakes:** A 40% (1–1.5u) · B 25% (0.75–1u) · C 20% (0.5u) · D 10% (0.25–0.4u) · E 5% (0.25u).
7. **Win the day = A or B cashes.** HUNT/BANG dead can still be green.
8. **User thesis > agent dart.** No Reed-class bolt-ons on a working script.
9. **Kill list stays cut:** climb/cover-by-1 as spine · blank TT on X3 · star SOG stacks as identity · form ML on PRIMARY · goalie SF · 3rd SOG · DEN-class cover spine · soft Fantilli SOG.
10. **Cash template stays boarded:** clean TT · soft floors · dog PL · OUT heirs · ML over cover · split tickets.
11. **OBVIOUS-FROM-DATA (LOCKED 2026-12-08 — user).** Before every total AND every prop: show the math that makes it clear or say it is not clear.  
    - **Totals:** Team A usual PF (L10) + Team B usual PF (L10) vs posted total. Edge ≥+8 = OBVIOUS OVER (CHA 106+TOR 110=216 vs 207.5). Do not bury this under prop lists.  
    - **Props:** L7 clear rate + average + cushion + minutes + OUTs. If 7/7 with real cushion and role, board **OBVIOUS** — do not waffle.  
    - **Scorer climbs** that data clears belong on HUNT (Mon autopsy: Scottie/Curry/Randle/Zion climbs HIT).  
    - **Hook add-ons** (AST O3.5 / 3PT O1.5 / catch O5.5 on a stack) are not “safe” spines even at 7/7 (Fears/IQ/CeeDee/Podz by-1).  
    Looking at a sheet without stating the obvious math = failed analysis.

---

## Daily run order (construction)

1. `require_gate.py` PASS  
2. Exhaustive sport boards (existing HARD_RULES order)  
3. **Build PLACE card** from this law + `PLACE-SYSTEM.md`:
   - A PRIMARY (floors / zeros0 / dog PL)  
   - B STRUCTURAL (OUT scripts only)  
   - C HUNT (climbs / props / SOG2 separate)  
   - D BANG optional · E singles  
4. Paste **PLACE taps in chat** (not file-link only)  
5. Tip check: OUT / ACTIVE before lock  
6. Night grade by **bucket** (A/B/C HIT-MISS) — if data contradicts this law, lock a new autopsy before changing process  

---

## Change control

| Allowed to change this | Not allowed |
|------------------------|-------------|
| User says “do X instead” | Agent vibes / one cash on a climb |
| New postmortem locked into HARD_RULES that supersedes a rule | “Just this once” 8-leg primary |
| Graded season scan (`ACCURACY_RULES` refresh) with explicit update | Soft floors invented when HR doesn’t post |

When updated data forces a change: write `WHAT-WE-NEED-YYYYMMDD.md` (or amend), bump the lock date here, and note the superseding receipt in HARD_RULES.

12. **User scoring override (LOCKED 2026-12-08 · sized 2026-12-09).** When the user calls OVER/UNDER from tape, **show** L10 PF+PF first. If edge ≥+8, A-spine OK. If edge <+8 (neutral/lean), board as **C HUNT 0.25–0.5u only** — not A identity. Autopsy 12/08: CHA/TOR override hit; BOS@ATL (−0.7) + SA@MEM (+4.3) overrides as A spines wiped the night (208 / 200).

13. **Posted-line Queta hunt (LOCKED 2026-12-08 — user).** Do not invent soft floors. Pull real mains (`pull_posted_mains.py` / `pull_hr_web.py` / `pull_hr_odds.py`), then rank props whose L7 clear+cushion best match the Queta shape vs that **posted** line (target ~6/7, cush ~+2–3.5). Smash floors with huge cushion = dead juice — skip.

14. **Quant portfolio lock (LOCKED 2026-12-09 — autopsy $115 wipe).** Every card runs `quant_score` → PLACE. Hard caps: **max 3 legs / ticket**, **by-1 risk score** demotes Queta-shape/hooks from A, **soccer A = TT O0.5 only**, Castle-class **PTS > A+R**, never 7–14 leg SGPMAX. Win the day = separate 3-leg tickets, not one nuke.

15. **Current-season dated L5/L10 (LOCKED 2026-12-10 — user catch).** Daily pull / gate / weed MUST use ESPN `?season=` for the **active** year (Dec 2026 → `season=2027` = 2026-27) and **date-sort** rows oldest→newest before taking last 5/7/10.  
    - Never grade on the prior season’s April form.  
    - Never `rows[:12]` from unsorted category walk.  
    - Print L5 with dates when weeding a user slip.  
    - Code: `betting/espn_season.py` + `run_gate.py` (`nba_gamelog` / `nhl_gamelog` / `ncaam_gamelog`).

16. **Quant L7 = tail (LOCKED 2026-12-11).** `quant_score` reads `vals[-7:]` on oldest→newest sheets. Using `vals[:7]` graded stale heaters as live (Paul George O17.5 false A). Stress callers must not reverse form into most-recent-first.

17. **Both-side O/U (LOCKED 2026-12-11 — user).** Lost parlays often needed the **UNDER**, not a worse over. Every posted prop and every game total must run `best_ou_side` (OVER + UNDER) before PLACE.
    - Board the clearer side (score / clear / cush). Do not default OVER.
    - Soft UNDER without cushion (≥+1.0 cush, preferably ≥+2.0 for A) = CUT / not identity.
    - Autopsy 12/10 flips that would have cashed: LeBron U17.5 · Joe U14.5 · Bertuzzi U1.5 · Eichel U2.5 · TNF UNDER 39.5.
    - Code: `quant_score(side=)` + `best_ou_side()` in `betting/quant_score.py`; stress boards call it on props/SOG/totals.
