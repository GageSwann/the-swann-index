# 05 – Prediction Engine & TSI Book

The goal is to make TSI work like a full bookmaker: for every game it should be able to price any market and say where it disagrees with the real market. This is all **analysis and paper trading**; TSI never handles real money.

## 1. Score distribution
Every game prediction is a **joint distribution of the two teams' scores**, not just a single number. Every market comes from that one distribution, so the lines are always consistent with each other.

**v1: bivariate normal**
- Means: `proj_home`, `proj_away` (from [04-model.md](04-model.md))
- Std devs and correlation `ρ` fit from backtest residuals (`model/distribution.py`, `distribution_fit.py`; decision #51):
  - margin σ = the win-probability σ (log loss at 0): **15.4** in production (v1.7 artifact)
  - total σ grows with the projected total: **16.4 + 0.12 × (total − 55)**, fit by log loss of P(total > projection + d) for d = ±3…±14
  - ρ(margin, total) = **0.0074 × projected home margin** (clipped ±0.5): ~0 in close games, ~+0.2 when a team is favored by 25+ (blowouts raise totals)
  - team totals follow: home = (total + margin)/2, away = (total − margin)/2, both normal
- Residuals are close to normal (kurtosis 3.0–3.5), so v1 is a reasonable start; key numbers wait for v2

**v2: key numbers (built, decision #118)**
- Margin and total become probability tables over whole numbers: the normal's mass on each number times a learned weight (`model/key_numbers.py`). Margins keep only the key-number spikes (3 and 7 about 2.25×, 10 and 14 about 1.5×, 9 about 0.4×, ties 0) so the tails stay normal; totals use full weights (41, 44, 51, 55 ...)
- Whole-number lines carry a **push** probability; each side's price is conditional on no push. Moneylines and team totals stay on the smooth distribution (win probability is unchanged)
- Validation 2023–25: margin log loss 4.168 → 4.027, total 4.194 → 4.149; Book picks unchanged (edges use the fitted trust on the smooth distribution). A score-event Monte Carlo was considered and not needed

## 2. Markets priced

| Market | Derived from |
|---|---|
| Win probability | P(margin > 0) |
| **Spread** (fair) | mean margin |
| **Total** (fair) | mean total |
| **Moneyline** | win prob → American odds |
| Team totals | each team's score distribution |
| Alt spreads / alt totals ladder | P(margin > x), P(total > x) for x across a range |
| Cover probability at any line | P(margin > −line) |
| First half (later) | needs half-level model from quarter scores |

### Odds conversion
```
fair American odds (p ≥ 0.5) = −100 · p / (1 − p)
fair American odds (p < 0.5) = +100 · (1 − p) / p
```
**Fair** lines have no vig. **TSI Book** lines add a configurable hold (default: spreads/totals at −110/−110, moneylines priced to ~4.5% hold) so they look like a real board. The UI shows both.

**Implementation** (`book/odds.py`, `book/pricing.py`, settings in `book/config.py`): a side TSI gives probability p is priced at implied p / (1 − hold), so −110/−110 is a hold of 1/22 (4.55%). Main spread/total/team-total lines = the nearest line ending in .5 by size (`half_point`, #187: −8.8 → −8.5, 9.0 → 9.5; so they never push, and the alt ladders around them are all .5 too; was the nearest half point with quarters rounding up), priced flat at −110 (`main_line_odds`; set `None` to price from probability). Moneylines and alt ladders (±10 pts in 1-pt steps around the main line) are priced from probability. Spread probabilities are home view: home covers spread s when margin + s > 0. v1 has no push probability on whole numbers (continuous distribution).

## 3. Market comparison & edges
For each game, using the consensus market line:
- **Market implied probability:** remove the vig from the two-way moneyline (normalize the implied probabilities)
- **Spread edge:** `P_TSI(cover at market spread) − 0.5238` (break-even at −110)
- **Total edge:** same for over/under
- **Moneyline edge:** `P_TSI(win) − market_no_vig_prob`, and expected value per unit
- **Points disagreement:** `TSI spread − market spread` (easy to read on cards)

**Implementation** (`book/consensus.py`, `book/edges.py`, `book/shrink_fit.py`; decisions #52, #53):
- **Consensus** = each sportsbook's latest line at or before the publish time (`db/queries/market.line_snapshots`; aggregator "providers" `consensus` and `teamrankings` excluded). Spread and total: median across books. Moneyline: each book's pair de-vigged, then averaged.
- **Shrunk probabilities:** the Book moves a fraction k from the market's number toward TSI's: P(home covers s) = Φ(k·(TSI margin + s)/σ_margin), P(over t) = Φ(k·(TSI total − t)/σ_total); moneyline uses the spread-implied margin moved by k_spread.
- **k** is fit by log loss on leave-one-season-out predictions against the **median opening line** (history has no publish-time snapshots; the opener is the closest proxy). Production (v1.7): **k_spread 0.136, k_total 0.309** (v1.3: 0.081 / 0.308; v1.2: 0.07 / 0.32). Backtest (train → validation): spread 0.00, total 0.24.
- **Edges:** spread/total = shrunk P − 0.5238 (−110 assumed: CFBD has no spread prices); moneyline = shrunk P − no-vig P, with EV per unit at the market price. The better side of each market is reported.
- Validation calibration at the opener (k from train): spreads 50.0% predicted / 49.9% observed; overs within ±0.5 pts in the bins holding 93% of games.

**TSI Plays:** a game becomes an official pick when its edge clears a threshold. Each pick gets a 1–3 ★ confidence tier based on edge size. Thresholds are tuned in backtest so that the tiers actually mean something.

## 4. Stake sizing (paper)
- Flat 1 unit by default
- Optional suggested stake: **fractional Kelly** (¼ Kelly), capped at 3 units
- Both are tracked, so the ledger can show flat vs. Kelly results

**Implementation** (`book/picks.py`, decision #54): the better side of each market becomes a pick when its edge reaches the 1★ threshold. Thresholds in probability points: spreads and totals **1.5 / 3 / 5** (1★/2★/3★), moneylines 3 / 5 / 8 and EV must be positive. With k_total ≈ 0.3 that means TSI about 5 / 7 / 10 points off the total; spreads need ~20+ points off the line (k_spread 0.07), so spread picks are rare by design. Kelly: f = (b·p − q)/b on a 100-unit bankroll, × ¼, capped at 3 units. Backtest at the median opener (k from train): validation totals 1★ 148 picks 56.1% (+8.4% ROI), 2★ 33 at 63.6%, 3★ 4 at 75%. Train has only ~126 picks (openers start in 2021), too few to tune thresholds on, so they stay at principled round values until live publish-time data accumulates.

## 5. Prediction lifecycle & integrity
1. **Generated** when lines are ingested (Tue/Thu)
2. **Published** as an immutable snapshot with a `published_at` timestamp
3. Re-runs create **new** snapshots and never overwrite old ones; the site shows the latest pre-kickoff snapshot
4. **Locked** at kickoff
5. **Graded** after the final: spread/total/ML result, units won, and **CLV** (closing line value: the line TSI picked vs. the closing line)

**Implementation** (decision #55): `tsi book publish` builds the board (`services/board.py`: forecast → prices → consensus as of now → edges → picks) and inserts a new snapshot + picks under a `live` model run for every game kicking off in the rest of the season (#226; the next 8 days until Dec 2026) whose forecast, Book prices or picks changed since its latest snapshot (unchanged games are skipped). `tsi book grade` grades picks on each game's locked snapshot only (latest `published_at` < kickoff, derived in `db/queries/predictions.py`), filling result, units and the closing consensus line; CLV is computed from those columns (`book/grading.py`). Live features match the walk-forward backtest exactly (checked on 2026 games: 0 difference). With manual adjustments (#104) a publish stores a `raw` and an `adjusted` row for that game; the adjusted one is official (prices, edges, picks, grading).

CLV is the best long-run skill signal. If TSI consistently beats the closing line, the model has real signal even when short-term results are noisy.

**FCS (#108, #112):** the live Book picks FBS-vs-FBS games only. `tsi backtest book` also replays the rules on games with an FCS team (report only). Validation 2023–25: CFBD has openers for only ~5% of FCS-vs-FCS games, so those can't be judged; FCS totals went 30-23 but with CLV −0.03 (28% beat the close), i.e. no real signal; FBS-vs-FCS spreads with an FCS-fit trust factor went 84-69 (+4.8%, CLV +0.91) on a trust fit from one season. FCS picks stay off until live 2026 snapshots can be graded.

## 6. TSI Book ledger (owner-only since #139)
The site no longer shows the Book (Phase 13.3): the ledger is served only to the owner (`/book/ledger` with `OWNER_API_KEY`) and read by the weekly review. It holds:
- Season and all-time record: ATS, O/U, ML, by ★ tier
- Units won, ROI, cumulative units chart
- Average CLV, % of picks that beat the close
- Filterable pick history with a link to each game center

**Book backtest** (`tsi backtest book`, decision #56): the picks the Book would have made at the median opener (2021+; shrink k fit on train), graded on the final, CLV vs. the closing consensus (median of sportsbooks, #59). Moneylines are not backtested (no historical opening prices); spreads produce no picks (k_spread = 0 on train).

| Totals | Bets | W-L-P | Win | ROI (flat) | CLV | Beat close |
|---|---|---|---|---|---|---|
| Train 2021–22 (k fit here) | 117 | 60-55-2 | 52.2% | −0.4% | +1.09 | 64% |
| **Validation 2023–25** | 179 | 110-68-1 | **61.8%** | **+17.9%** | +0.95 | 61% |
| 1★ / 2★ / 3★ (validation) | 139 / 35 / 5 | | 60.9% / 68.6% / 40% | +16.1% / +30.9% / −23.6% | | |
| 2026 to date (v1.2) | 22 | 10-12-0 | 45.5% | −13.2% | +0.91 | 64% |

v1.3 (#110) rates FCS teams individually, which moves FBS ratings slightly; v1.2 went 104-75-2 (+10.8%, CLV +0.93) over the same validation seasons.

CLV is positive in every season (+0.2 to +1.8 points): lines move toward TSI's totals picks, the most reliable sign of signal. Win rates are noisy at these sample sizes (train 2★ went 15-19). Checked and rejected: an intercept in the shrink (base rate of overs) improved log loss but turned the Book into an under-only bettor (503 of 508 validation bets) with lower ROI (+2.6%).

## 7. Season simulation
Using the same game distributions plus **rating uncertainty**:
- Projected win distribution per team (built: `tsi sim season`, decision #94)
- Conference title odds (standings + championship game; tiebreakers approximated; built: #96, §7.3)
- **CFP odds and projected bracket:** selection approximated with TSI Résumé as a committee proxy, using the 2026–27 format below (keep it configurable: the format has changed every year so far). Odds built (#100, §7.4); stored + bracket page next
- Futures-style fair odds (e.g. "TSI fair odds to win the national title: +450")

### 7.0 Stakes of single games (#141)
For each game in the next 8 days between two rated teams, the sim also reports what a win is worth (`sim/stakes.py`): across the simulated seasons, P(in the playoff field | win) − P(… | loss), and the same for the conference title, per team. No extra simulations: the field per simulated season comes out of the playoff projection (`PlayoffProjection.field`). Used only to explain the games of the week on the site (they are picked by ranks, #142); a failure there is logged and the sim is still saved.

### 7.1 Rating uncertainty (#94)
Every remaining regular-season game gets the published forecast (`services/predict.py`: same model, same mean margin, σ_margin 15.4). A simulated season (`sim/season.py`, 10,000 by default, fixed seed) draws one shift per team, d ~ N(0, τ), kept for all of its remaining games:

    margin = forecast + d_home − d_away + e,   sd(e) = √(σ² − 2τ²)

so each single game keeps the site's win probability, and a team that is better than its rating shows it in several games at once. **τ(week) = 7.15 − 0.114 × week** (regular-season week, held at week 15 for the postseason; `sim/uncertainty.py`).

Fit: fixed-cutoff forecasts of every remaining regular-season game from weeks 1, 4, 7, 10 and 13 of 2015–2025 (conference title games excluded); τ² = mean product of a team's side-signed residuals over pairs of its remaining games. Train estimates by cutoff: 7.0, 6.8, 6.3, 5.8, 5.8 (validation: 7.3, 6.2, 5.6, 5.4, 3.3). Scored by the mean log probability of each FBS team's actual remaining wins (20,000 sims per cutoff):

| τ multiplier | 0 (independent games) | 0.5 | 0.75 | **1.0** | 1.25 |
|---|---|---|---|---|---|
| Train 2015–22 | −1.584 | −1.544 | −1.523 | **−1.520** | −1.539 |
| Validate 2023–25 | −1.670 | −1.620 | −1.590 | **−1.579** | −1.589 |

The forecasts use the production artifact, so the stack weights are in-sample for these seasons; τ is a covariance across games and barely depends on them. Live check (dev, week 9 of 2026): each team's expected wins equal its wins so far plus the sum of its games' published win probabilities, within 0.014 wins at 40,000 sims.

### 7.2 CFP format, 2026–27 (owner, #95)
- **12 teams.** Automatic bids: the **ACC, Big Ten, Big 12 and SEC champions**; the **highest-ranked team from the American, Conference USA, MAC, Mountain West, Pac-12 or Sun Belt** (champion or not); **Notre Dame** if it ranks in the top 12. The rest are at-large by ranking.
- **Seeds 1–4** (first-round byes) = the four highest-ranked teams, champions or not. Seeds 5–12 follow the ranking.
- **First round** (Dec 18–19) at the higher seed's home: 5 v 12, 6 v 11, 7 v 10, 8 v 9.
- **Quarterfinals** (Fiesta Dec 30; Cotton, Rose, Peach Jan 1), **no re-seeding**: 1 v 8/9, 2 v 7/10, 3 v 6/11, 4 v 5/12. **Semifinals**: Orange (Jan 14) and Sugar (Jan 15). The 1 and 4 quarterfinals meet in one semifinal (the 1 seed picks which), the 2 and 3 quarterfinals in the other; for the projections only the pairing matters, not the bowl. **Title game**: Monday, Jan 25, 2027, Las Vegas.
- Neutral sites from the quarterfinals on; the first round has home field.
- Committee rankings: Nov 3, 10, 17, 24, Dec 1, selection Sunday Dec 6.

### 7.3 Conference titles (#96)
- **Standings** in each simulated season from conference games (finished results + simulated ones). **Simplified tiebreakers** (owner-approved): conference win %, then head-to-head among the teams tied on it (0.5 if they didn't meet), then the better rating in that simulation (`sim/standings.py`).
- **Finalists:** the top two, or each division's winner when the conference has divisions (`team_seasons.conference_division`, from CFBD's `division`; in 2026 only the Sun Belt: East/West). FBS Independents have no title game.
- **Title game:** neutral site; mean margin from the published model (antisymmetric: A vs B = −(B vs A), checked over 435 pairs), plus both teams' shifts and game noise from the same simulation. The champion gets the win, so projected wins include it. Once the real title game is on the schedule (CFBD marks it only in `notes`; 2025's weren't flagged as conference games), its finalists are fixed and it is simulated like any remaining game.
- Checks on dev (week 9, 40k sims): per conference, P(in title game) sums to 2.0000 and P(champion) to 1.0000; expected wins = wins + Σ published win probabilities + P(champion) within 0.014.

### 7.5 FCS season and playoff (#125)
FCS teams run in the same simulation. Conference champions come from the simulated standings (only the SWAC plays a title game). The 24-team FCS playoff (`sim/fcs_format.py`): automatic bids for the Big Sky, CAA, Ivy, MVFC, NEC, OVC, Patriot, Pioneer, Southern, Southland and UAC champions (the best-placed eligible team if the champion can't go), at-large by the simulated FCS Résumé, 16 seeds (1–8 with byes, 9–16 hosting the unseeded teams), the better seed hosting until the final in Nashville; SWAC and MEAC don't take part; teams in their first four FCS seasons after D-II/III and teams about to move to FBS are ineligible. As of selection day 2022–25 the FCS Résumé picked 88 of the 96 real playoff teams (Power 73). The FBS τ fits FCS teams too (× 1.0 best on FCS win totals). **Once the real field is scheduled** the FCS odds come from the official bracket (#157, `services/fcs_bracket_projection.py`): the 24 teams by position from `sim/fcs_brackets.py` (entered by hand on selection Sunday; the nightly run checks its first round against CFBD's games and ignores it on any mismatch), finished playoff games keep their winner, scheduled ones are played at their real site, later rounds at the better seed until the neutral final. It runs into the postseason, after the CFP's draws so FBS odds are unchanged, and the run's `params.sim.fcs_field = "official"` tells the page to draw the real bracket.

### 7.4 Playoff odds (#100)
In every simulated season (regular season only; once the real CFP field is entered, the official bracket takes over, §7.6; the FCS one likewise, §7.5):
1. **Committee stand-in = the Résumé ranking** on each team's simulated final record: SOR from a per-team lookup table over its full regular schedule (opponents' current ratings), plus the simulated conference title game (`sim/resume_sim.py`); ties broken like the stored ranking (more wins, then rating).
2. **Field and seeds** under the format config (`sim/cfp_format.py`, §7.2): the ACC/Big Ten/Big 12/SEC champions, the highest-ranked group-of-six team, Notre Dame if top 12, then at-large by rank; seeds by rank (`sim/cfp.py`).
3. **Bracket**: first round at the higher seed's home, then neutral sites; means from the published model (cached per pairing), plus the simulation's rating shifts and game noise (`sim/bracket.py`).

Why Résumé: as of the first bowl of 2014–2025, under each season's rules (top 4 through 2023; five conference champions + seven at-large in 2024–25), TSI's ranking selected these many of the real playoff teams:

| Stand-in | 4-team era (40) | 12-team era (24) |
|---|---|---|
| **Résumé** | **33** | **22** |
| Résumé + Power blend | 31 | 21 |
| Résumé ×2 + Power | 31 | 21 |
| Power | 26 | 18 |

Checks on dev (week 9): the field averages 12.0000 teams, byes 4.0000, quarterfinalists 8, semifinalists 4, finalists 2, champions 1; every seed is filled once per simulation; at least one group-of-six team is always in (1.13 on average).

### 7.6 The official CFP bracket (#213)
From the first run after the announcement, the odds come from the real field (`sim/cfp_brackets.py`, 12 slugs by seed, entered by hand on selection Sunday) instead of the simulated one: finished games keep their winner, scheduled games are played at their real site, the rest by the published model with the same rating shifts, through the title game. A bracket that can't be right (not 12 different FBS teams, or a first-round game CFBD lists that isn't in it) is ignored and logged; games CFBD hasn't listed yet are fine. Replayed on the real 2024 and 2025 playoffs.

## 8. Calibration checks (must pass before launch)
- Spread: TSI-predicted cover probabilities vs. observed cover rate by bin
- Totals: same for overs
- Win probability: reliability diagram within ±3 pts per bin
- If calibration is off, fix σ/ρ before touching anything else

**First run (2026-10-19, validation 2023–25):** win probability passes (4 of 5 bins within ±3; 80–90% bin +4.3). **Cover/over probabilities at the closing line fail badly**: TSI's 70%+ covers hit 45%, 65–70% overs hit 50%. This is not a σ problem: the closing line is more accurate than TSI, so TSI's disagreement with it is mostly noise (fitted shrink factor for spreads = 0.00 on train and validation; totals 0.07). Against **opening** lines TSI does predict where the line moves (corr +0.16 to +0.21, positive CLV at every edge size), and totals beat the opener in validation (53.0% at 3+ pts edge, 55.0% at 5+, 59.4% at 7+), spreads do not (~50%). How edges turn into probabilities is decided with item 4 (market comparison & edges).
