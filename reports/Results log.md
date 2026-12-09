# Results log: Kalshi sports markets

Running record of every hypothesis tested on our own data, including the ones that failed. The aim is a
write-up where each claim traces back to a script and an output file. Status as of 2026-12-09.

## Data

- **Kalshi:** every settled game-winner market in 15 leagues (NBA, NFL, NHL, MLB, NCAAF, NCAAMB, WNBA, EPL,
  La Liga, Serie A, Bundesliga, Ligue 1, MLS, UCL, UEL). Covers Apr 2025 to Dec 2026: about 301 million trades
  with the taker side, plus 1-minute bid/ask candles. Collected by `scripts/kalshi_backfill.py`.
- **ESPN:** schedules, final scores and play-by-play with wall-clock timestamps. 23,163 of 23,445 Kalshi games
  (98.8%) are matched. The settled winner agrees with ESPN in 98–100% of matched games; the remaining
  disagreements are name-alias failures in the check itself, not wrong matches.
- **Conventions:**
  - Returns are per $ invested, held to settlement.
  - "Net" means after Kalshi's taker fee of 0.07·p·(1−p) per contract.
  - All 95% CIs are bootstraps over games, because trades in the same game share one outcome.
  - Out-of-sample split: train = games before 2026-01-01, test = 2026 games.

## Pitfalls found along the way (methodology)

1. **Kalshi `close_time` is not the end of the game.** By ESPN play-by-play, the median gap from the final
   whistle to close ranges from 2 min (NFL) to 26 min (NHL). The end of a game also depends on its outcome:
   overtime starts when the underdog equalises, and the bottom of the 9th is skipped when the home team leads.
   So any horizon measured "minutes before close" leaks the outcome. This invalidated our first late-game
   result (see H2/H5/H6).
2. **ESPN lists only goals that stood.** VAR-overturned goals are absent. Conditioning on ESPN goals therefore
   biases toward "buying the scorer pays". On top of that, ESPN's wall-clock runs a median 16 s behind the
   market reaction.
3. **Late in games the book is often one-sided** (99¢ bid, no ask). The "latest two-sided quote" can then be
   about 25 minutes old, so quotes must be required to be fresh.

## Results

| # | Hypothesis | Result | Status |
|---|---|---|---|
| H1 | Takers lose to makers | All leagues: takers lose after fees in every phase. Before fees they are close to break-even; the loss is mostly the fee. | Replicated (weakly) |
| H1a | Pre-game favourite-longshot bias, taker side | Takers buying <20¢ pre-game: −38% train, −19% test (test CI includes 0) | Replicated, noisy |
| H1b | **Pre-game takers overpay for moderate favourites (50–80¢)** | −10.2% [−15.5, −4.8] train; **−6.8% [−10.1, −3.5] test**. About $3B of volume; about −8% whether <1 h, 1–6 h or >6 h before the start; concentrated in US leagues (NBA, NFL, MLB, NCAAMB). | **Survives out-of-sample** |
| H2 | Calibration vs time before the start | Pre-game mids are well calibrated (Platt slope ≈ 1 in all leagues from 24 h to 2 min before the start) | Efficient |
| H2-late | Late-game favourites underpriced (slope 1.5–3 measured "before close") | **Artifact of pitfall 1.** | Void |
| H5 | Late favourites with an elapsed-time trigger | No edge (pooled test −1.4% to −2.8%) | Rejected |
| H6 | Late favourites with real game state (last 10% of regulation, 80–97¢) | −0.8% [−3.4, +1.5] train, −2.4% [−4.5, −0.8] test | Rejected |
| H6b | Stale orders after the final whistle | Small (about $97M in total) and no systematic profit | Rejected |
| H7 | Taker flow mean-reverts (pre-game) | Takers pay about 0.6¢ half-spread, then the mid drifts +0.1 to +0.3¢ in their favour within 30 min; trades ≥1,000 contracts are the most informed (+0.3¢). No short-term reversal. The H1b loss appears only at settlement. | Rejected (no reversal) |
| H8 | Soccer: price under-reacts to goals (ESPN-anchored) | Looked like +8% to +33% for buying the scorer within 2 min. **Artifact of pitfall 2** plus the reaction time being detected from prices. | Void |
| H8b | **Soccer: in-play jumps (real-time trigger ≥8¢), momentum or overshoot** | 35,091 jumps. Buying with the jump: −3% to −4% at every delay from 0 s to 5 min; buying against it: −2% to −4%. Jumps matching an ESPN goal: ≈0%; non-goal jumps (e.g. VAR, cards) revert. | **Efficient within about 5 s** |
| H9a | Soccer draws underpriced pre-game | Draws are fair at the mid (residual ≈ 0); only draws under 22¢ lose at the ask (−20%) | Rejected |
| H9b | Home/away bias | None (residuals < 0.4¢, not significant) | Rejected |
| H9c | **Popular-team favourites overpriced** (popularity from 2025 volume, tested on 2026) | Mid is 2.1¢ [0.7, 3.5] too high, but buying NO at the bid ≈ +0.4% (not significant) after spread and fee | Real but below taker cost |
| H9d | US favourites overpriced at the mid, weekday and primetime | Favourites 1.0–1.6¢ too high (significant on weekdays and in primetime), underdogs about 1¢ too low. Below taker cost. | Real but small |

### What this adds up to so far

- **For a taker,** the main Kalshi game markets are hard to beat. Every taker strategy tested so far is at or
  below zero after fees.
- **A consistent small pre-game bias exists:**
  - favourites, especially popular teams in US leagues, are priced 1–2¢ too high at the mid;
  - takers buying moderate favourites lose about 7–10%.
- **Who can capture it:** probably only a maker, i.e. resting orders on the underdog side or selling
  favourites. Whether that is profitable depends on fill rates and adverse selection. That needs order-book or
  queue data, which we do not have historically; a live recorder or a small paper-trading test would answer it.
- **In play,** prices absorb shocks within seconds. ESPN's feed is too slow to trade on.

## Queue: hypotheses not yet tested

From `research_notes/.../additional_research_round2.md` (R2-H1 to R2-H19) and the original plan:

- R2-H2: heavy favourites in play. Note: Backhoff-Veraguas et al. (arXiv 2612.13313, Dec 2026, not yet
  verified) report the in-play slope 1.06–1.08 is driven by heavy favourites.
- R2-H9: Kalshi taker share as a "betting percentage"; sentiment-driven pre-game moves should reverse by the
  start.
- R2-H8: overreaction to a team's recent results and streaks.
- R2-H13: end-of-season and tanking effects.
- R2-H18: longshot bias stronger in thinner markets.
- R2-H19: NFL ties and regulation-time settlement (data check).
- Original plan: H3 (Kalshi parlays/combos), H4 (Polymarket on-chain flow), cross-venue Kalshi vs Polymarket
  vs Novig (needs a few more weeks of the daily Polymarket archive).

## Scripts and outputs

| Test | Script | Outputs (`analysis/output/`) |
|---|---|---|
| H1 | `analysis/h1_maker_taker.py` | `h1_*_all.csv`, `h1_all.log` |
| H2 | `analysis/h2_late_calibration.py` | `h2_calibration_all.csv` |
| H5 | `analysis/h5_late_favorite_oos.py` | `h5_*.csv` |
| H6 | `analysis/h6_game_state.py` | `h6_*.csv` |
| H7 | `analysis/h7_markouts.py` | `h7_*.csv` (25% game sample) |
| H8 | `analysis/h8_soccer_goals.py` | `h8_*.csv` |
| H8b | `analysis/h8b_soccer_jumps.py` | `h8b_*_08c.csv` |
| H9 | `analysis/h9_pregame_biases.py` | `h9_*.csv` |
| H1b | `analysis/h1b_pregame_oos.py` | `h1b_*.csv` |
