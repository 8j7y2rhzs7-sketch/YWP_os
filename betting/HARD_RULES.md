# HARD RULES — locked process

## ENFORCED GATE (not prose) — 2026-10-31
Previous "Locked" sections were text-only. User caught that nothing was implemented.
**Real gate now:**
- `python3 /cursor/stores/self/betting/run_gate.py` → `GATE_TODAY.json`
- `python3 /cursor/stores/self/betting/require_gate.py` must exit 0 before any card
- Proof files: `GATE_TODAY.json`, `GATE_SHEETS_YYYYMMDD.json`, `GATE_STATUS.txt`, `GATE_README.txt`
If those files are missing, any claim that a gate exists is false.


## Daily run order
0. **Construction law first:** follow `betting/DAILY-CONSTRUCTION.md` (autopsy `WHAT-WE-NEED-20261206.md` + `PLACE-SYSTEM.md`). Only override if user requests otherwise or a newer locked autopsy/data update supersedes it.
1. Identify every sport with games today (NBA, NFL, NHL, MLB, WNBA, NCAAF, soccer if posted).
2. For each sport, exhaustive boards with **sport-specific** grading.
3. **Regular season only for L10/L5 — never mix preseason into hit rates.**
4. Main-first + ladders; HR playable only (no PP soft ghosts).
5. Role-aware stitch; when unsure → CUR_ONLY.
6. Separated lists by sport first; then mix if asked.
7. **Ship PLACE card** (A/B/C/D/E taps) every run — not KEEP lists alone.

## Locked — NFL ≠ NBA grading
- NFL: MATCHUP → script → role → then L10. Never L10-first.
- Do not lead with juice ghosts (Young 189.5 class). Soft alt missing → climb to posted line and re-grade.
- Mix parlays stay on. Do not nuke mix because one NFL spine was dumb.
- Kill-class: QB pass OVER as floor; juiced NBA PTS above real floor; Kap-class O2.5 SOG as spine.

## Locked — NBA openers / soft floors
1. Prefer REB/AST floors over star PTS when new offense / rust.
2. Soft AST needs primary creator confirmed; cush ≥1.5–2 when n thin (Barnes hook lesson).
3. Soft REB only for glass identity — not non-glass wing/guard.
4. Never label PRA "safest."
5. Same player new team = re-grade category (facilitator → AST/REB before PTS).
6. Glass spine needs cushion; exact-main glass ≠ A−.
7. Amen-class soft PTS keepable when L10 clean; Amen REB mid-line = add not replace for true glass (Sengun).

## Locked — WNBA Finals
1. Stokes REB O5.5/O6.5 only — never O7.5 spine.
2. Canada drop to O4.5 after G4 miss; O5.5 not spine.
3. No dual-REB-only ticket — mix AST/PTS.
4. Soft Finals PTS can die even after series clears (Gabby).

## Locked — MLB WS
1. Split hit floors across both sides; everyday C/1B > star vs ace.
2. No K+under as identity; soft U without cushion = skip.
3. Dog +1.5 often better ticket identity than chalk ML.

## Locked 2026-10-25 — mix works, dumb spines kill
- Pipeline fine. Kill Young-class QB volume, Kap O2.5 SOG, juiced PTS.
- Mix shape: NBA counting / soft PTS floor + NHL star SOG O1.5 + optional one NFL skill.
- Soft AST cush ≥2 or drop a tier when n thin.

## Locked 2026-10-26 — AM n=3 ghosts + yday grade
**Incident:** AM board branded Gobert O8.5 / Hali O6.5 / Trae O8.5 as 3/3 KEEP off tiny sample. Full RS sample killed Gobert O8.5; Hali/Trae needed a tier drop. Yday card: NBA SAFE3 **2/3** (Davion AST→2), PRIMARY8 **7/8**, WNBA SAFE3 **2/3** (Gabby→9), MIX6 **4/6**, MLB SAFE3 **2/3** (Caminero 0H).

### Rules
1. **Never spine a 3/3 early-season floor without checking the rest of the open RS sample (n≥5 when available).**
2. **Climb down a full tier when full-sample clear drops under 80%.**
3. **REGULAR SEASON ONLY.** Preseason rows in ESPN gamelog must be stripped. (Mitchell/LaMelo false CUT from preseason mix — user caught it.)
4. **Facilitator AST floors can die on scoring nights.** Davion O3.5 AST → 2 with 21 PTS / 2 threes. Scoring ≠ dimes. Prefer cush ≥2 or secondary creator confirmation before SAFE.
5. **Finals / series soft PTS still missable.** Gabby O14.5 series-cleared then printed 9 in G5. Don't treat series min as a lock.
6. **Rate-bans ≠ "will miss tonight."** Gobert/Hali 6.5/Trae 8.5/Stokes 7.5 can cash; bans are process/sample. Keep them off spines anyway.
7. **BAN that saved:** Canada O5.5 AST (5) · Charles O4.5 REB (4). Keep those bans.
8. **Amen REB mid-line = add, not HOU boards spine.** Amen O6.5 → 5; Sengun O6.5 → 9. True glass first.
9. **Confirm DNP/OUT before tip** (Chet DNP killed NEXT leg).
10. **Caminero-class hit floors still 0-fer live** in WS — split floors, don't over-concentrate one side's bats only if building multi-leg.

## HR playable
- If the soft floor isn't on the book, climb to nearest posted line and re-grade. Rebuild from available markets (WNBA G5: only Gabby of series SGP4 was posted → HR swap card).


## Applied 2026-10-27 run
- Used RS-only floors, AST cush≥2 for SAFE, faded BKN/SAC dog blowout spines, NHL SOG O1.5 default, Contreras+MIL+1.5 for WS G4 clinch.


## Locked 2026-10-27 — Derrick White O0.5 STL (bad player pick, not category ban)
**Incident:** User asked for steals. Agent filled with White / Thybulle / Champagnie-class. White printed **0 STL**. User roast = wrong player, not "never do steals."
**User clarification 10/28:** *"The steals that I put went through you that have to find the right match up and player."* When user asks for steals, **do the work** — matchup + right thief. Don't dump O0.5 clears or ban the category after one miss.
### Rules
1. **Steals stay on when the user asks.** Agent owns matchup + player selection. Category is not banned.
2. **Matchup first:** prefer thieves facing high-TO teams / soft handle / pace-up. Don't rank by "O0.5 cleared 3/3" alone.
3. **Right player:** usage / known POA identity (Daniels, Hart, Mitchell, Caruso, Amen, Cade, Castle, Maxey, Suggs-class). If the user wouldn't name him cold, he needs an explicit matchup case — not a spine.
4. **White / Champagnie / Thybulle-class = process ban as spines.** Rate-clearing role defenders without usage identity don't carry steal tickets.
5. **O0.5 STL is variance** — binary night-to-night. Cap steal legs (usually 2–3 on a dedicated steal card; 1–2 inside a mix). Never a 4–6 leg steal stack of soft names.
6. **Yday grade reminder:** Hart O0.5 HIT(5). White/Thybulle/Champagnie/Fox/Reaves 0. Hart was the right archetype; White was the wrong fill.


## Applied 2026-10-28 run
- Yday: counting 7/8 (Hart REB miss); STL stack bloodbath → White rule already locked.
- Today spines: Gobert/KAT/Wemby REB + Cade/Luka/Jokic/Reaves/Fox AST. No STL. Amen O4.5 add only (not O6.5). Hart O3.5 max after yday 4.
- NHL: Hughes / Draisaitl / McDavid O1.5 SOG.
- WS G5: MIL +1.5 (leads 3-1); Contreras O0.5 H floor only.


## Locked 2026-10-28 — Brunson 3PM matchup (same lesson as steals)
**Incident:** Brunson O0.5/3PM on yday threes card. He's a real shooter. vs DET he went **0-5** (all 25–26 ft pull-up/jumpers in PBP), still scored 23 on 13-16 FT. User: matchup made it hard — correct.
### Rules
1. **Shooter identity ≠ auto 3PM spine.** Same as steals: when user asks for threes, find the **right matchup + right player**.
2. **Fade / downgrade pull-up guards vs length + elite POA** (DET Ausar/Cade class). Volume can still clear (Brunson got 5 attempts) and the make still dies.
3. **Read the script:** FT hunt / paint gravity nights can keep PTS alive while 3PM floors die. Don't treat PTS cash as 3PM cover.
4. **Process:** for 3PM boards, check who contests the shooter before SAFE — not just L10 make rate.

## Applied 2026-10-28 AM refresh
- OUT scrub: Caruso/Cason/Suggs off steal card → Amen/Bam/Castle.
- SAFE still Gobert O8.5 / KAT O9.5 / Wemby O6.5 + Cade/Luka/Jokic/Reaves/Fox AST.
- Threes matchup-first: Luka/Castle/Mitchell over Brunson SAFE.
- NHL Hughes/Draisaitl/McDavid · WS MIL+1.5 + Contreras O0.5 H.


## Locked 2026-10-28 grade → applied 10/29
1. **Short-minutes glass kills.** Gobert O8.5 → 4 in 20 MIN. Minutes/foul/blowout check before glass SAFE.
2. **GTD = no spine until ACTIVE.** Luka DNP-back voided AST spine — confirm before tip.
3. **Series-perfect hit floors still 0-fer** (Frelick 4/4 then 0). Keep split sides; don't over-stack one contact bat.
4. **Hart STL variance real** — 5 yday then 0. Matchup thieves OK; not a must-stack.
5. **Amen O4.5 REB hook (4)** — mid-line REB still add-only.

## Locked 2026-10-30 — "lost by 1" ticket kill pattern
**User:** every ticket loses by 1 player — feels intentional.
**Not sabotage — bad process.** Same failure repeats: juiced climbs + hook-cush spines as ticket identity.

### Last night receipts (Oct 29)
- **Stokes O7.5 REB → 7** — lost by 1. We said CUT → O6.5. O6.5 would have HIT. Climb killed the slip.
- **Canada O5.5 AST → 2** — locked ban as spine; still on the +1200 SGP. Dead.
- **Stokes O4.5 PTS → 0** — we said CUT (Finals PTS 2/5). Dead.
- **Harden O4.5 AST → 4** — hook miss on a PRIMARY we left live.
- Rest of NBA core mostly cashed (Sabonis 15, JJ 8, Allen 8, Daniels/Mitchell STL, Kaprizov/Connor SOG).

### Pattern across the week
Amen O4.5→4 · Hart REB hooks · Stokes O7.5→7 · Harden O4.5→4 · Canada O5.5 kept after CUT.
The "1 player" is usually the **climb we weeded** or a **soft-cush PRIMARY** that prints the line.

### Rules (hard)
1. **CUT means banned from the ticket.** If weed says drop Stokes 7.5 / Canada 5.5, do not leave it on any SGP we bless. Rebuild the slip in the reply.
2. **No hook spines.** SAFE/PRIMARY needs cushion that still cashes if they print the line number (O7.5 needs real path to 9+, not "cleared 4/5 with a 7"). Prefer full tier down.
3. **AST SAFE cush ≥2** stays; **exact-main with cush ≤1.5 = NEXT only**, never ticket identity.
4. **Finals/alt climbs that fail the weed get a KILL list in the place card** — not LEAN.
5. When user sends a slip, reply with a **cleaned alternate slip** (legs to remove + replacement), not only KEEP/CUT table.


## Locked 2026-10-29 only-ticket — Mobley O7.5 sole killer
**User only ticket yday:** SGPMAX 9 (+418). **7 hit · 1 void (Dejounte) · 1 miss (Mobley O7.5 → 4).** Rest of card cashed.
### Rules
1. **Mobley / stretch-big glass ≠ auto SAFE** off early 4/4 when the player also runs facilitator usage. Role script can flip (4 REB / 7 AST). Prefer true center glass (Allen) as the CLE REB spine.
2. **Don't must-stack two CLE bigs (Mobley+Allen) on one SGP.** One glass spine. Allen was the right one (8).
3. **Thin early RS glass (n=4) stays NEXT unless cushion is huge and role is pure rebounder.**
4. GTD still voided Dejounte — ACTIVE check before tip stays mandatory.


## Applied 2026-10-30 run
- Yday only-ticket Mobley sole killer locked.
- SAFE: KAT O9.5 / Bam O5.5 / Cade O5.5 — pure glass + creator, no stretch-big, no hooks.
- Embiid O6.5 not 7.5 · Jokic O4.5 not 6.5 · Gobert NEXT tier-down after short minutes.
- Sengun GTD banned · NHL Hughes/Connor/Reinhart O1.5 · WNBA G7 tomorrow.


## Locked 2026-10-31 — over-weed after lost-by-1 (user cashed our CUTs)
**Incident:** User SGPMAX 10 cashed (+576). Agent weeded Perfetti + Kessler REB/BLK off the ticket. All three cashed (Perfetti SOG; Kessler 13 REB / 5 BLK). Core KEEP legs also cashed. User: tailored away from agent CUTs to win; feels set up to fail when following weed.

### Rules
1. **Weed cannot contradict from-scratch KEEP/PRIMARY.** If scratch grades clear ≥80% with no L5 miss, flag risk — do not CUT unless injury/DNP/true climb (print-at-or-below line in form).
2. **Correlation ≠ ban.** Same-game 3rd SOG / dual-cat stack = construction note + optional trim, not automatic removal of a PRIMARY that clears.
3. **Lost-by-1 rule stays narrow:** only true climbs / hook spines with a miss or print-at-line in form (Bam O6.5 with a 6). Do not expand to every cush~1.5 PRIMARY that is otherwise clean.
4. **When user cashes a CUT, agent owns the over-weed in the postmortem** — update process, don't call it luck.
5. **Tailor-friendly weed format:** KEEP / RISK-KEEP (why) / CUT (only true bans). Never pretend RISK-KEEP is a CUT.

### Applied
- Yday over-weed logged. Congrats on the cash.
- Next weed uses KEEP / RISK-KEEP / CUT only.


## Locked 2026-10-31 — agent never surfaces the cash (user finds it alone)
**User:** never gets the good stuff from the agent — always has to find Kessler/Perfetti/AD/Diabate/ML-class plays themselves. Agent only serves SAFE floors then over-weeds the upside the user already found.

### Rules
1. **Every exhaustive / run-today MUST include a BANGERS board** (HR-playable upside), not only SAFE3/PRIMARY. Bangers = clean form + real path to juice: dual-cat bigs (REB+BLK), third star SOG, known thief + PTS stack, home ML dogs/picks the market underrates, soft alts that still clear L5.
2. **SAFE is the floor, not the whole card.** Lead with SAFE, but always publish 4–8 BANGERS with form/cush so the user does not have to dig alone.
3. **Do not hide PRIMARY/BANGERS behind CUT language.** Use KEEP / RISK-KEEP / CUT. RISK-KEEP stays on the published board.
4. **Stop only-serving cush glass + O1.5 SOG.** That package is necessary but not sufficient — user already knows it. Add the next tier unprompted.
5. **Credit:** if the user found it, say so. Never retrofit agent ownership onto their ticket.

### Card shape (mandatory)
- SAFE 3–4
- PRIMARY
- **BANGERS** (new — required)
- STL / SOG / by-game
- BAN (true bans only)
- Clean slips: SAFE · MIX (SAFE+banger) · UPSIDE


## Locked 2026-10-31 — full-stat check + do the task as specified
**User:** after thousands of hours, agent still skips full stats and fails to execute the card exactly as instructed (SAFE-only, incomplete categories, weed contradicting scratch, missing BANGERS, dropped legs).

### Non-negotiable before any place card / weed
1. **Pull full counting categories for every boarded player:** PTS, REB, AST, STL, BLK, 3PM, TO when relevant — not REB/AST/STL only. Kessler-class dies when BLK is never fetched.
2. **RS-only L10/L5 + minutes** on every SAFE/PRIMARY/BANGER. No vibe grades.
3. **From-scratch first, weed second.** Weed cannot invent CUTs scratch did not earn.
4. **Deliver the requested shape exactly:** if user says exhaustive / bangers / steals / MLs / weed — each section present, not a SAFE3 summary pretending to be the ask.
5. **HR playable only** with posted lines; climb + regrade, never ghost floors.
6. **After delivery self-check:** Did I omit a category, contradict scratch, skip BANGERS, or answer a different question than asked? If yes, fix before sending.

### Failure modes that are no longer acceptable
- Shipping SAFE glass/SOG as the whole product
- Cutting PRIMARY clears for "correlation story"
- Missing BLK/PTS/3PM because the scraper only stored reb/ast/stl
- Taking credit for user-found legs
- Partial exhaustive that dies mid-board


## Locked 2026-10-31 — illegitimate-stats / show the sheet
**User:** watches agent take shortcuts; asks for stats and gets wrong/incomplete info; cannot trust app if sourcing is illegitimate.

### Facts
- Stats source is ESPN public gamelog/scoreboard APIs (real feed). The illegitimacy was **agent truncation** — storing reb/ast/stl/pts only and presenting that as a full check.
- BLK/MIN/3P/TO were available and dropped. That is a shortcut, not a source failure.

### Rules
1. **Show the sheet:** when user asks stats or a pick is boarded, display MIN/PTS/REB/AST/STL/BLK/TO (and 3P when relevant) with source + id + n.
2. **Never silent-omit.** If a category was not fetched, print `NOT FETCHED` — do not pretend it was checked.
3. **Floors must persist full counting cats** before SAFE/PRIMARY/BANGERS publish.
4. **No vibe citations.** Every number in a reply traces to a fetched row.


## Locked 2026-10-31 — stats were literally wrong (user verified)
**User:** not only incomplete — checked agent stats and they were wrong. Trust broken.

### Agent response
- Do not argue. User verification stands.
- Known ways agent emits wrong numbers: preseason mixed into RS; wrong athlete/team label on right form; category omitted then implied checked; form arrays pasted onto wrong player; stale /tmp boards presented as live; hit-rate math off shown form.
- Oct 30 spot-check: some published L5s matched ESPN after stripping the played game — that does not erase prior wrong sheets.

### Rules
1. **Every stat block ships with athlete id + source endpoint** so user can open the same feed.
2. **If user says a number is wrong, treat as incident:** re-fetch, diff, log file, correct the board — no debate.
3. **No stale boards.** Refetch at start of every run/weed; timestamp the sheet.
4. **One player = one id.** Never copy form arrays between players.


## Locked 2026-11-01 — roster team verify
**Incident:** Boarded LeBron O3.5 AST on TOR@LAL; LeBron is **PHI**. Gate sheets tagged stale team=LAL.
### Rules
1. Before boarding any player, confirm **current team** from ESPN `teamRelationships` / roster — not memory, not yesterday's sheet team field alone.
2. If player's team is **not in today's slate**, he is auto-CUT from the day card.
3. Same-player new team = full re-grade (already locked) — also means **wrong-game board = hard fail**.


## Locked 2026-11-02 — silent DNP / ACTIVE gate
**Incident:** Haliburton boarded SAFE O4.5 AST 11/1; not in IND box score (DNP) despite no OUT tag. SAFE3/MIX voided.
**Also:** Franz O14.5→14 and Randle O5.5→5 (lost-by-1 hooks) on PRIMARY.
### Rules
1. **ACTIVE confirm before SAFE.** Roster presence ≠ playing. Check projected starters / game-day report / prior silent DNPs.
2. **Yday silent DNP → next game RISK only until ACTIVE.**
3. Hook rule reaffirmed — tier down after printing the number.

## Locked 2026-11-02 — soft-floor glass > high-average glass (Sabonis incident)
**Incident:** Sabonis O10.5/O12.5 REB boarded SAFE/PRIMARY/MIX spine. Printed **7 REB in 31 MIN** (SAC@DAL final). Same night the card already had **Kessler O4.5** (L5 15/13/9/8/7) and **Bam O4.5** as PRIMARY — softer floors, better L5 clears relative to line. User trusted process, moved fast, didn't notice the weak spine vs better options on the same board. Feels like a setup; it was **ranking by raw average, not by line safety**.

### Receipts
- Sabonis L5=[14,15,14,15,19] → marketed as SAFE because avg/cush vs O10.5 looked huge.
- Kessler O4.5 / Bam O4.5 / Allen O5.5 / Carter O4.5 were on the card with softer posted lines — those are the SAFE-class floors.
- Climbing Sabonis to O12.5 for "value" made it worse as ticket identity.

### Rules (hard)
1. **SAFE glass = softest true-glass line that clears, not the highest REB average.** Rank candidates by (clear rate vs posted line, min cushion, role), then average.
2. **If O4.5–O6.5 true glass exists on the slate (Kessler/Bam/Allen/Carter-class), that outranks O10.5+ glass for SAFE3/MIX spines.** High-line glass (Sabonis/KAT O10.5+) = PRIMARY/BANGER only unless no soft-floor glass is posted.
3. **Every high-line glass SAFE must ship a SAFER ALT on the same reply** (name + line). If the alt is clearly safer, board the alt as SAFE — not the vanity average.
4. **Never make Sabonis-class O10.5+ the only glass spine** on a multi-leg when softer floors are available.
5. **L10/L5 comparison is vs the posted line**, not vs each other raw. A 7-reb floor that clears O4.5 5/5 beats a 15-reb average that must clear O12.5.

### Applied
- Sabonis O10.5+ demoted from auto-SAFE habit.
- Next NBA glass SAFE preference: soft floors first (O4.5–O6.5 true centers), then mid, then high-line.

## Locked 2026-11-03 — Troy -2.5 outright loss (early-season model fav)
**Incident:** Boarded TROY -2.5/-3.5 as KEEP off ESPN predictor ~68% (do not take UMass +). Final **UMass 71, Troy 60** — favorite lost outright, not a near-miss cover.
### Rules
1. Early-season mid-major model favs in the **~65-72%** band are **not SAFE spreads**. ML or skip.
2. Spread KEEP bar: market agrees with model **and** model ≥**78%**, still prefer ML when RS sample is opener-thin.
3. Teen covers (−10 to −14) remain RISK even at 85-90% — win first, cover second (same chalk-just-wins lesson).
4. Never rebuild a Troy-class spine as SAFE3 identity the next day without a higher bar.

## Locked 2026-11-07 — daily delivery + matchup weed (DO NOT MAKE USER ASK AGAIN)
**User (verbatim intent):** This is how we do it every day. Don't make me ask for details or to redo steps. Log it / memorize it / add it to the workflow. When I send a parlay to review, review it with all stats like we just did and use the opponents. I want nothing else unless asked.

### Mandatory every daily run (unprompted)
1. Gate → RS-only L7/L10 clears (SAFE perfect + RISK one-miss) for every game including late night.
2. **Matchup weed on every clear:** opposing team defense for that category (PTS/REB/AST/3PT/STL/SOG allow rates + OUT/short-handed notes).
3. Split into **LIST 1 DIFFICULT** and **LIST 2 BETTER**.
4. **Paste FULL detail in chat** — every pick with hit rate, player, Over line, stat, team vs opponent, what that D allows. No summaries that force a follow-up. No GitHub/file links as the answer. No "see the file."
5. Then standouts / decision tickets (CASH3, BEST, WEST, LATE, +500, NHL SOG) from List 2 + autopsy lessons.
6. **Soccer daily lock (from 2026-12-02):** if any EPL / La Liga / UCL / top-league slate is up, run the full multi-category soccer board **unprompted** (TT → DC/priced ML → BTTS/O/U adds). Do not wait for the user to ask. Soccer is a core daily product again — size/conviction stays on the board, not an afterthought.
7. Do **only** what was asked — no bonus essays, no extra products unless requested. (Soccer on a soccer day is asked-by-lock, not bonus.)

### Mandatory every user parlay / screenshot review (unprompted)
1. Every leg: L7/L10 vs the posted line (full cats), role/minutes/OUT check.
2. Opponent defense for that exact category + primary defending context when relevant.
3. KEEP / RISK-KEEP / CUT with the reason on the line.
4. Rebuild the cleaned slip in chat.
5. Same depth as the Nov 7 matchup weed — never a thin KEEP/CUT table without stats + opponent.

### Autopsy lessons still active (Nov 6)
- False cuts: do not auto-ban glass identity (Luka/Kessler/Towns/Boozer-class REB) or clean 10/10 SOG just for correlation.
- True saves: thin facilitator AST (LeBron-class), ugly joint AST+REB (SGA/Ayo), soft Fantilli-class SOG prints, hope unlowered PTS (Luka O29.5 / Wemby O22.5 class).
- Never sole Best3/CASH3 on O0.5 STL; deep CFB alt totals / weak NHL dog +1.5 are not core CASH.

### Delivery fail = failed task
- Truncating List 2 / SAFE / RISK so user has to say "give me the details"
- Linking a repo file instead of pasting the board
- Skipping opponent D until asked
- Adding unsolicited sections when user asked for one specific product

## Locked 2026-11-06 — HARD ROCK is the book (no ghost "for sure" picks)
**User:** "All the picks that you give me that are for sure hardrock make sure they are not there so I have to pick something that causes me to lose." Soft/DK/UD KEEPs get recommended; HR does not list them → user substitutes HR main (Bam U9.5) → miss-by-1 kills the 3-pick.
### Rules
1. **Primary book = Hard Rock.** Every actionable KEEP/SAFE/cash leg must be **HR-posted** (user screenshot or live HR market). If it is not on Hard Rock, it is **not a bet instruction**.
2. **Internal soft floors stay internal.** DK/UD/alt grades may inform research but cannot be handed over as "for sure" unless HR lists that exact number.
3. **Missing on HR → swap player/market, do not climb into a print trap.** Prefer another HR KEEP over forcing Bam U9.5 / main PTS when the soft under/alt is not offered.
4. **HR main that prints the number (mn≈line) = CUT spine** on 2–3 picks — say CUT and give a different HR leg.
5. Deliverable tag required: `HR · PLAYER · LINE · KEEP/CUT · (screenshot|live)`. No HR tag = do not bet it.
6. When weeding an HR slip: rebuild **only** from legs on that slip / HR board.
7. **Line source for HR cards:** prefer `python3 betting/pull_hr_web.py` (**no API key** — agentbets/dynatyze mirrors). Optional: `pull_hr_odds.py` if `ODDS_API_KEY` is set. Use `hr-lines-YYYYMMDD.txt` as the posted board. If Odds API has no `hardrockbet` row for a market, that market is **not** HR-confirmed — ask for a screenshot of that market only, do not invent it.


## Locked 2026-11-05 — POSTED lines only (no ghost soft floors)
**User:** “None of those are there… Re do the run and search for lines online that they have so you atleast know what to look for.” Soft O4.5 / O3.5 / O14.5 recommended when books posted Carter REB **9.5**, Bam REB **9.5**, Curry PTS **27.5**, Wagner AST **6.5**, Hughes SOG **3.5**; DK alts on slip were Curry O17.5 / Carter O5.5 / Bam O6.5 / Wagner O4.5 / Hughes 2+.
### Rules
1. **Before every exhaustive card: search live posted lines** (Betravon / Dynatyze / Optimal / book slips / user screenshot). Cite source + number. **User actionable card = Hard Rock first** (see 2026-11-06).
2. **Card has two sections:** (A) MAINS as posted across books (B) CONFIRMED ALTS (screenshot or live book). Never invent soft floors as bet instructions.
3. Soft floor is an **internal grade**. If O4.5 isn’t posted → climb to nearest posted/main → **re-grade that number** → KEEP/CUT that number. DK alt ladder OK only when confirmed.
4. Deliverable format: `PLAYER · POSTED LINE · MAIN/ALT · KEEP/CUT/RISK · source`.
5. When weeding a screenshot, rebuild using **only legs on that book**, then offer MAIN-path alternatives that are actually posted.

## Locked 2026-11-04 — NBA miss-by-1 climbs (same pattern as ARS −1.5)
**User:** Basketball too — same miss-by-1. Receipts: Diabate **6 on O6.5**, Bailey **5 on O5.5**, Miller **4 on O4.5**, KAT **12 on O12.5**, Trae **6 on O7.5**; soft floors (Diabate/Kessler/Trae O3.5/Maxey O16.5) cashed. **Jalen Johnson SAFE was OUT**.
### Rules
1. **Soft floor is the spine when that line is posted.** Climbs are not "almost SAFE." If O4.5 is posted and KEEP, do not also KEEP O6.5/O8.5/O12.5 on the same player for cash slips.
2. **If soft isn’t posted:** climb + re-grade (see 2026-11-05 posted-only lock). Print-the-number at the posted line (mn == line) = CUT spine.
3. **Print-the-number = loss.** Dying 4 vs 4.5 / 5 vs 5.5 / 6 vs 6.5 / 12 vs 12.5 is the basketball version of Arsenal −1.5.
4. **OUT/DNP check is mandatory** the hour before tip for every SAFE/PRIMARY name. Johnson Out = failed task if still boarded.
5. After any miss-by-1 day: autopsy must list posted-line counterfactual that would have cashed.

## Locked 2026-11-04 — Will Smith 0 SOG + Arsenal −1.5 (double miss-by-1)
**Incident:** Same $25 slip. Soccer died on ARS −1.5 (2-1). NHL: Bedard **4 SOG HIT**, Will Smith **0 SOG MISS** (21 min, SJ @ LA blowout). Dropping only −1.5 still loses; cash path was TT-only + Bedard without soft SOG2.
### Rules
1. **SOG2 partner bar:** not just L5 5/5. Prefer L10 mn≥2 or avg L5≥3.5. Form-only wingers with L10 1s (Smith/Quinn class) = RISK add, not blessed SOG2 spine.
2. **Dog in −1.5/−2 blowout script** (SJ @ LA −166/−7): fade soft O1.5 SOG — blank/low-event is live.
3. **Default SOG card:** 1 volume SOG (Bedard-class) + soft PL/side — not 2 mediocre O1.5s.
4. Post-slip autopsy must list **every** miss, not only the first settled killer.

## Locked 2026-11-04 — Arsenal −1.5 kill (chalk just wins)
**Incident:** Slip cashed City TT+Haaland SOA + **Arsenal TT O1.5**, died on **ARS −1.5**. Final **Slavia 1–2 Arsenal** — won by 1. User called −1.5 a setup; agent had KEEP'd TT+−1.5 together.
### Rules
1. **Mismatch −1.5 is NOT KEEP/SAFE** when the ticket already has that team's **TT O1.5** (or ML). Cover tax on 2-1 / 1-0 scripts.
2. Prefer **TT O1.5 alone** or **ML/DC** — never stack **TT + −1.5** as the "clean" soccer spine.
3. **ARS/City/Bayern-class −1.5** = RISK/BANG only.
4. If user doubts −1.5, **CUT it** — do not KEEP-validate the trap.

## Locked 2026-12-02 — soccer daily lock-in (hit confirmation)
**User:** Soccer hit; “we should have put more money”; “we usually do really good in soccer”; “we are going to start locking back in everyday.”
### Rules
1. **Soccer is back on the mandatory daily run** whenever a top-league slate posts (EPL, La Liga, UCL, and other boarded leagues that day).
2. Ship a **CASH3 / BEST soccer ticket in chat** every soccer day — TT/DC first, then priced ML. No “soccer only if asked.”
3. Prefer **unit size on soccer floors** (TT O0.5/O1.5, DC vs dead sides) over stretching NBA juice chalk when both are live.
4. Keep the 2026-11-04 multi-category board (below) — still no mega-fav ML spines.

## Locked 2026-11-04 — soccer is multi-category (not ML-only)
**User:** “Remember for soccer there’s other categories you can get picks from.”
### Rules
1. Every soccer/UCL run must board **all playable categories**, not just 1X2/AH:
   - **SOA / ATG** (score-or-assist / anytime goal) — primary prop lane
   - **Shots / SOT** player props (O0.5 / O1.5 / O2.5 by volume)
   - **Team totals** (O1.5 / O2.5) — preferred vs juice ML on −250+ chalk
   - **Match O/U** + **BTTS** — singles/adds only; BAN correlated multi-under or 4-leg BTTS acca as spine
   - **Corners** (match/team) when boardable — secondary, not SAFE3 identity alone
   - **Cards** only as RISK/BANGER — high variance
2. **Category order when building:** SOA/shots floors + team totals → priced ML/AH → BTTS/corners adds. Mega-fav ML (−250+) stays SKIP in favor of AH/TT/SOA.
3. Confirm XI before SOA/ATG spine; creator ≠ ATG (Yamal/Saka-class: SOA > ATG).
4. Max **2 SOA** on a blessed slip unless ticket is single-match SGP; don’t stack correlated teammates as “diversified.”

## Locked 2026-11-03 — still losing by 1–2 (McDavid 1 SOG / U7.5 / KSU)
**User:** winning ≥1 parlay; rest die by 1–2 legs — need higher accuracy.
**Receipts:** McDavid O1.5 → **1 SOG** killed main SGPMAX; MacKinnon/Kaprizov/Hagel also printed 1; COL@CBJ **U7.5** died (final 9) on soft 8-leg; **KSU** (model 84.6%) lost outright to SDST 66-68 (Troy 2.0). Soft PLs (PIT+2.5, STL+2.5, Utah+1.5) and Ohio −5.5 cashed. Jets +1.5 we cut would have hit.
### Rules
1. **SOG cap:** ≤2× O1.5 SOG on a blessed parlay unless 3rd is volume-floor (L5 avg≥4 and min≥3). Star names get no exemption.
2. **Split tickets:** SOG card separate from sides/PL card — do not let one McDavid miss nuke CFB/NHL sides.
3. **Alt under cushion ≥ +2.0** vs main total (main 6.5 → only U8.5 as soft). U7.5 on 6.5 = PRIMARY/BANGER, not SAFE spine.
4. **Early NCAAM (openers ≤2 weeks):** no side/ML as SAFE. Troy + KSU outright losses. Skip or RISK-only with ≥90% + ranked chalk.
5. **Prefer soft PL (+1.5/+2.5 on near-pick'em) over a third star SOG** when building mix length.
6. **Weed bias check:** dog +1.5 needs an explicit failure mode before CUT (Jets/Perfetti class).

## Locked 2026-12-03 — NCAAM cash4 died on NEB (disaster night grade)
**User:** “Yesterday was a disaster lost everything but soccer by 1.”
**NCAAM cash4 grade (2026-12-02):**
| Pick | Final | Grade |
|---|---|---|
| VAN −5.5 @ ND | VAN 82–67 | **WIN** (+15) |
| NEB −7.5 vs OSU | OSU 85–75 NEB | **LOSS** (lost outright) |
| MIA −5.5 vs ALA | MIA 101–68 | **WIN** (+33) |
| HPU −3.5 vs GMU | HPU 72–49 | **WIN** (+23) |
**Ticket = 3/4 · killed by NEB alone.** Adds: O147.5 UTM/EKU **LOSS** (139) · USC ML **WIN** (77–72). Teen MLs: MSST/TA&M/NEV/MSU **WIN** · UVA ML **LOSS** (UK 76–73).
### Rules
1. **NEB-class ban:** early-season home chalk **≤80% model** + facing a Power conf road dog with real offense = **not a 4-leg spine**. Model 79% / 7–0 cover sample still lost outright. Treat as **single / RISK only**, never cash4 identity.
2. **3/4 ≠ process pass:** when three legs crush and one chalk loses outright, shrink NCAAM ticket length (prefer **CASH3** of the hottest mid-numbers) over forcing a 4th “almost as good” home chalk.
3. **Split soccer:** soccer almost-hit nights stay on their own unit — do not rebuild confidence by stacking more NCAAM length the same night.
4. **Next NCAAM cash spine bar:** mid-number fav needs **model ≥82% AND cover ≥7/8 AND opponent not a P4 with recent double-digit wins** — else drop to 3 legs or ML-only pack separate.

## Locked 2026-12-05 — BOU/BHA blank killed primary (S1/S3/S4 hit)
**User:** morning grade — then “Make adjustments according to this don’t fuck me up.”
**Receipts:** TT board ~19–5 but **published primary X3 / S2 MISS** (BOU 0 GF, BHA 0–0, FLA ML 2–4). **S1 / S3 / S4 HIT** (MON·B04·FCA / MNC·BRE·INT / RAY·SCF·SVW).
### Rules
1. **TT spine hygiene:** a TT O0.5 is **KEEP for volume**, but **not PRIMARY/X3 spine** if L5 GF has **≥2 zeros** OR L10 has **≥3 zeros** (BOU/BHA-class). Prefer teams with L5 all ≥1 or at most one blank.
2. **Primary soccer 3 = cleanest ticket, not “headline” clubs.** Rank published CASH3 by blank-risk first (S1/S4 style). Do not lead the day with a soft EPL TT that has recent zeros just because it’s “the card.”
3. **Split after a TT miss cluster:** if two+ soft TT blanks land same window, **stop chasing TT** that day — rebuild remaining card on sides/PL/props (night adjustment).
4. **Form ML ≠ auto mix spine:** FLA W7/10 still lost outright. Cap **one** form-ML on a blessed mix unless second is mega-chalk dog PL (TOR +1.5 class). Prefer dog PL on −250+ chalk over a second mid-price ML.
5. **Same-day form-ML miss → ban from PRIMARY:** after FLA ML died AM, **COL form ML must not be NIGHT1**. Rebuild primary on dog PLs / injury structural only. Form ML = LEAN single at most that night.
6. **Published primary ≠ loudest card:** X3/S2 missed while S1/S3/S4 hit — lead with the cleanest ticket shape, not the “headline” mix.
7. **What hit stays the template:** diversified KEEP TT across leagues/matches with clean GF (no correlated same-team TT+DC) beats a “star” TT with holey L5.

## Locked 2026-12-06 — PLACE SYSTEM (how we bet, not only what we pick)
**User:** picks are down — need the system to place so we clap.
**Source of truth:** `betting/PLACE-SYSTEM.md` + daily `*-PLACE-*.txt`.
### Rules
1. **Buckets every day:** A PRIMARY 40% · B STRUCTURAL 25% · C HUNT 20% · D BANG 10% · E SINGLES 5%.
2. **PRIMARY/STRUCTURAL/HUNT = max 3 legs.** BANG max 5. No 8–10 leg bankroll SGPMAX.
3. **Split families:** soccer PRIMARY alone · NFL sides ≠ NFL props · NHL PL ≠ SOG2 · don’t let one McDavid/Reed miss nuke the day.
4. **Place by clock:** AM soccer → 1pm NFL → NBA OUT scripts → NHL PL → SOG last. Two misses in one market family → stop chasing that family.
5. **Stake ≠ vibes:** PRIMARY 1–1.5u · STRUCTURAL 0.75–1u · HUNT 0.5u · BANG 0.25–0.4u.
6. **Win the day = A or B cashes.** HUNT/BANG dead can still be a green day.
7. Every run ships a **PLACE card** (concrete tickets + order), not only KEEP lists.

## Locked 2026-12-06 — WHAT-WE-NEED is daily construction law
**User:** add `WHAT-WE-NEED-20261206.md` to daily construction — **only way we do things** unless user requests otherwise or updated data says change.
**Canonical file:** `betting/DAILY-CONSTRUCTION.md` (wraps the autopsy + place OS).
### Rules
1. **Default every day:** construction + placement follow DAILY-CONSTRUCTION / WHAT-WE-NEED / PLACE-SYSTEM. No alternate “agent style.”
2. **PRIMARY never climbs**; blank TT off X3; SOG2 separate ≤2; no Reed-class bolt-ons; form ML off PRIMARY; cleanest ≠ loudest.
3. **Override only if:** (a) user explicitly asks for a different shape, or (b) a newer graded autopsy / HARD_RULES lock / ACCURACY_RULES refresh explicitly supersedes a rule.
4. Agent vibes, one hot climb cash, or “just this once” 8-leg primary **do not** override.
5. Always-on rule + AGENTS.md point here so new runs don’t “forget.”

## Locked 2026-12-05 — Paul Reed 1 REB killed 8/9 SGP (BOS 117–103 DET)
**Receipts:** User 9-leg cashed 8 legs (Celtics ML · Tatum 27/6 · Ausar 10 AST · Joe 21 · Duncan 10 · Jenkins 22 · O199.5→220). **Only miss: Reed O3.5 REB → 1 REB in 12 MIN** (bench). Agent had upgraded Reed O3.5 to KEEP off Duren-out + L7 7/7 floor 4.
### Rules
1. **Duren-out ≠ Reed auto-glass.** If **John Collins (or another big) starts**, Reed is a bench dart — **minutes cliff**. Do not KEEP Reed REB unless he’s projected/confirmed starter or 24+ mpg locked.
2. **Soft REB floor (O3.5) still dies on 12 minutes.** Clear rate on 22–28 mpg samples does not transfer to a 12-minute night.
3. **Never upgrade a RISK-KEEP bench big to KEEP** just because the starter is OUT — verify who eats the minutes first (Collins/Stewart/Ausar glass).
4. **8/9 autopsy:** the cut that would have cashed was Reed — Ausar/Joe/Jenkins/O199.5 were correct Cade-out path.
5. **User thesis > agent dart:** when the user already has the correct script (Cade-out → Ausar/Joe/Jenkins/O199.5/BOS ML/Tatum), **do not add a random bench/role big** to “diversify.” That person is the screw-up leg. Stick to the named usage heirs of the thesis.
6. **No KEEP on guys the slip doesn’t need:** if removing the player doesn’t hurt the story, they don’t belong on the ticket.

## OBVIOUS-FROM-DATA (LOCKED 2026-12-08)
**User lock:** Picks must be obvious from the stats — totals AND player props. Looking at sheets without stating the math = failed analysis.

1. **Totals first every game:** Team A L10 PF + Team B L10 PF vs posted O/U. Edge ≥+8 = OBVIOUS OVER (CHA usual 106 + TOR usual 110 = 216 vs 207.5). State the number; do not bury under props.
2. **Props:** L7 clear rate + average + cushion + minutes + OUTs. 7/7 with real cushion and role → board **OBVIOUS**. Scorer climbs the data clears → HUNT (Mon: Scottie/Curry/Randle/Zion climbs HIT).
3. **Hooks are not obvious spines:** AST O≤3.5 / 3PT O1.5 / soft catch O5.5 — even at 7/7 — are add-ons (Fears/IQ/CeeDee/Podz by-1).
4. Soft posted floors (JJ O9.5 when he averages 23) stay A; the **obvious juice** is the climb the L7 still clears (JJ O20.5 6/7) on HUNT.

## Locked 2026-12-09 — QUANT SCORE PORTFOLIO (after $115 wipe)
**Receipts:** Tue overs dead (208/200) · Queta/Castle A+R/Wells by-1 · fat 7–14 tickets · soccer O1.5 raises.
**Code:** `betting/quant_score.py` + daily `stress_*` → PLACE. Formula:
`score = 100*clear7 + 12*cush − 35*by1 − 20*cliff − 25*hook + 18*queta − 30*smash + 2*edge`
### Rules
1. Every card runs **quant_score → PLACE**. Max **3 legs** on A/B/C. No 7–14 SGPMAX.
2. **by-1 / Queta-shape / smash** demote off A (pay-zone cush +2–3.5 = C HUNT, not spine).
3. **Soccer A = TT O0.5 zerosL5=0 only.** O1.5 / O3.5 = HUNT.
4. **Overs need PF+PF edge ≥+8 AND clear ≥5/7 for A**; else C 0.25–0.5u (user override sized).
5. Castle-class **PTS > A+R**. Diversify families on CASH3 (soccer alone · NHL PL ≠ SOG2 · don’t stack 3 NCAAM overs).
6. Win the day = separate 3-leg tickets across buckets, not one nuke.

## Locked 2026-12-10 — CURRENT-SEASON DATED L5 (user catch on Sleeper 9-weed)
**Incident:** Agent weeded Thu slip using **2025-26** / unsorted sheet tails. User L5 was right (LeBron/Joe/Zion clean). Wrong-season form is an accuracy failure equal to preseason mix.
### Rules
1. **Gate pull pins ESPN `?season=`** via `espn_season_year()` (Aug–Dec → year+1). Dec 2026 = **2027** (2026-27).
2. **Rows are unique by eventId, sorted by `gameDate`, last N kept** (oldest→newest). Ban `rows[:12]` category-order slices.
3. **Weed/PLACE L5 must print dates** (or be derived from dated sheets). If L5 contradicts user last-5 check, re-pull season before cutting.
4. NCAAM already had season pin — NBA/NHL must match. Code: `betting/espn_season.py`, `betting/run_gate.py`.

## Locked 2026-12-11 — AUTOPSY 12/10 (LeBron+Joe same-game · SOG by-1)
**Receipts:** LeBron O17.5 → 12 · Joe O14.5 → 12 (DET@PHI blowout) · Bertuzzi SOG 0 · Eichel SOG 2 (by-1) · MIN ML 10–9 HIT.
### Rules
1. **No lone ticket = two PRIMARY props from the same NBA game** (same or opp). Correlate the dud.
2. **L5 5/5 ≠ cash.** Sale floors / OUT-usage narratives still need blowout + matchup humility; size down or split.
3. **SOG2 stays C** — blanks and by-1 are the product (Bertuzzi 0 / Eichel 2).
4. When props are L5-heater/sale spikes, **prefer B structural** (MIN ML / Maye-out class) as the day-anchor.


## Locked 2026-12-11 — QUANT TAIL = RECENT (form order bug)
**Incident:** `quant_score` used `vals[:7]` while gate sheets are oldest→newest → Paul George O17.5 false A (stale heater). Fix: L7/L5 = `vals[-7:]` / dated tail only.

## Locked 2026-12-11 — BOTH-SIDE O/U (user: lost parlays needed unders)
**Incident:** Thu misses printed under the line — LeBron 12 vs O17.5, Joe 12 vs O14.5, Bertuzzi 0 vs O1.5, Eichel 2 vs O2.5, TNF 19 vs O39.5. Overs-only analysis never graded the flip.
### Rules
1. **Every prop + every total:** score OVER **and** UNDER (`best_ou_side`); board the clearer side.
2. **Soft UNDER without cushion = CUT** (cush <+1.0). UNDER is not automatic revenge — it needs clear + cush like overs.
3. UNDER props are **not A identity** unless cush ≥+2.0 and clear ≥6/7; else C HUNT max.
4. Backup-QB / blowout / cold-script spots: explicitly ask “is UNDER the play?” before locking an over hunt.
5. Code: `betting/quant_score.py` (`side=`, `best_ou_side`).
