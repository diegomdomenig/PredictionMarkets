# Results log: Kalshi sports markets

Running record of every hypothesis tested on our own data, including the ones that failed. The aim is a
write-up where each claim traces back to a script and an output file. Status as of 2026-12-10.

## Data

- **Kalshi:** every settled game-winner market in 15 leagues (NBA, NFL, NHL, MLB, NCAAF, NCAAMB, WNBA, EPL,
  La Liga, Serie A, Bundesliga, Ligue 1, MLS, UCL, UEL). Covers Apr 2025 to Dec 2026: about 301 million trades
  with the taker side, plus 1-minute bid/ask candles. Collected by `scripts/kalshi_backfill.py`.
- **ESPN:** schedules, final scores and play-by-play with wall-clock timestamps. 23,163 of 23,445 Kalshi games
  (98.8%) are matched. The settled winner agrees with ESPN in 98–100% of matched games; the remaining
  disagreements are name-alias failures in the check itself, not wrong matches.
- **Polymarket:** 1-minute price history (one price series per token, no bid/ask) for Dec 1–10 2026, plus daily
  market metadata snapshots. Collected by `scripts/polymarket_daily.py`.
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
| H8c | In-play jumps (≥8¢) in US leagues: NBA, NFL, NHL, MLB, NCAAMB, NCAAF, WNBA | 189,000 jumps in 16,900 games. Same picture as soccer. Buying with a jump that matches a real score ≈ 0 (e.g. NBA −0.6% test, +0.1% train). Jumps with no matching score revert, so buying with them loses (−3% to −14%). The only cell positive in both periods is MLB "with jump, run scored" (+4.4% [−0.1, 8.2] train, +1.6% [−0.8, 4.0] test); significant in neither. | Efficient |
| H10 | Pre-game covariates the price may ignore: recent results vs expectation (surprise over last 1/3/5/10 games), streaks, small- vs large-trader order imbalance, rest days, back-to-backs | Holding Kalshi's price fixed, surprise_3/5 and streak predict wins in train (+0.05 log-odds per SD, CI excludes 0) but **flip to ≈0 or negative in test**. Order imbalance, rest and back-to-backs are null in both. No quintile is profitable at the ask. | Rejected (does not replicate) |
| H10b (R2-H18) | Favourite-longshot bias stronger in thin, wide-spread markets | Platt slope b ≈ 0.96–1.01 in every spread tercile, train and test | Rejected |
| H11 (R2-H2) | In-play calibration by pre-game strength | US leagues, 25–50% elapsed: prices too compressed for teams that were heavy favourites (>80¢, b = 1.17 [1.05, 1.31]) or heavy underdogs (<20¢, b = 1.15–1.17) before the game. Soccer and MLB are calibrated. Buying in-play favourites at an 80–95¢ ask: about −2% to +2%, never significant in both periods. | Real but not tradable as a taker |
| H12 | YES vs NO side asymmetry (do NO takers do better at the same price?) | No difference. Pre-game 50–80¢: YES −6.9% / NO −6.4% (test), −10.2% / −10.6% (train). The H1b favourite loss is the same whichever contract expresses the bet. | Rejected |
| R2-H19 | Ties and regulation-time settlement | NFL ties (7, mostly preseason) settle 50/50 ("scalar"); soccer settles on regulation time. 98 scalar markets are excluded from all analyses. | Data check |
| H13 | **Cross-venue: Kalshi vs Polymarket on the same games** (Dec 1–10 2026, 575 games, 1,123 markets, 490,000 matched minutes) | Prices agree almost exactly. |Kalshi mid − Polymarket| median 0, 90th percentile 1¢, 99th percentile 2¢, both pre-game and in play. Kalshi bid above or ask below Polymarket by more than 3¢: 0% of pre-game minutes and 0.3% of in-play minutes; every in-play episode closed within 2 minutes (fast moves sampled at slightly different times). 1-minute lead-lag: changes move together in the same minute (β = 0.98); Kalshi leads only marginally (β = 0.017 vs 0.002). Accuracy 30 min before the start is the same (Brier 0.1957 Kalshi vs 0.1955 Polymarket). Polymarket charges taker fees on all matched markets. | **No cross-venue arbitrage at 1-minute resolution** |
| H14 | **Maker side of H1b** (`analysis/h14_maker.py`, 2026-12-12) | (A) Makers who bought US underdogs at 20–50¢ pre-game, after the maker fee: +12.8% [+2.3, +23.2] train, **+6.1% [+0.4, +11.6] test**; makers on favourites −7.0% / −4.7%. (B) Our own simulated one-contract resting orders on the underdog (bid on the 20–50¢ market or offer on the 50–80¢ market), US, test: **about +2–3% with optimistic fills, about −2% to +1% with pessimistic fills** (train +6–9%); long favourite −1.5% to −5.4%. Adverse selection costs about 4 points at T-24 h. Soccer: nothing. | Real for resting liquidity; our share depends on queue position |

### What this adds up to so far

- **For a taker,** the main Kalshi game markets are hard to beat. Every taker strategy tested so far is at or
  below zero after fees.
- **A consistent small pre-game bias exists:**
  - favourites, especially popular teams in US leagues, are priced 1–2¢ too high at the mid;
  - takers buying moderate favourites lose about 7–10%.
- **Who can capture it:** probably only a maker, i.e. resting orders on the underdog side or selling
  favourites. Whether that is profitable depends on fill rates and adverse selection. That needs order-book or
  queue data, which we do not have historically; a live recorder or a small paper-trading test would answer it.
- **In play,** prices absorb shocks within seconds, in soccer and in all seven US leagues. ESPN's feed is too slow
  to trade on. Pre-game heavy favourites and underdogs stay slightly too close to 50% in the first half of
  US games, but not by enough to buy at the ask.
- **Kalshi and Polymarket price the same games identically** (within 1¢ 90% of the time). Neither venue is the
  sharper one, and there is no cross-venue arbitrage visible in minute data. Faster data (second-level order
  books on both venues) would be needed to look for brief gaps.
- **Simple stories do not survive out of sample:** recent form, streaks, rest, order flow, YES vs NO, thin
  markets. Train-period effects of recent results disappeared in 2026.

## H14: being the maker (2026-12-12)

**Setup (part B).**
- For every settled pre-game market at T0 = 24 h, 6 h and 1 h before the first ESPN play: one contract, bid at
  best bid + 1¢ (or at the bid if the spread is 1¢) and offer at ask − 1¢ (or at the ask).
- Resting until the first play; held to settlement; maker fee 0.0175·p(1−p).
- Optimistic fill = first later trade at our price. Pessimistic fill = first trade through our price.
- **The median spread is 1¢,** so most of the time we cannot improve the price and would join the back of the
  queue. For those orders the pessimistic rule is the realistic one.

**US leagues, long the underdog, return per $ (2026 test; train in brackets)**

| T0 | Bid on 20–50¢ team: optimistic / pessimistic | Offer on 50–80¢ team: optimistic / pessimistic | If every order had filled |
|---|---|---|---|
| 24 h | +1.8% / −2.0% (+7.6 / +4.1) | **+2.9% [+0.2, +5.6]** / +0.7% (+9.4 / +8.4) | +6.2 to +7.1% |
| 6 h | +0.5% / +1.1% (+5.9 / +6.2) | +2.1% / +1.0% (+6.9 / +5.5) | +1.9 to +2.3% |
| 1 h | +2.0% / −1.3% (+8.0 / +8.4) | **+2.5% [+0.1, +5.0]** / +0.9% (+6.8 / +5.5) | +2.2 to +2.7% |

- **The favourite side is the mirror image.** Long the favourite (bid on 50–80¢ or offer on 20–50¢):
  −1.0% to −5.4% in test, −3.1% to −6.8% in train.
- **Adverse selection is large far from the start.** At T-24 h every order filling at its price would earn
  +6–7%, but the orders that actually fill earn +2–3%: fills happen when the price moves against us. By T-1 h,
  99% of offers fill and the gap almost disappears.
- **Markouts to the first play are tiny:** +0.3 to +0.5¢ optimistic, −0.3 to −0.8¢ pessimistic. The gain is
  the settlement bias, not a price move.
- **By league** (T-1 h, test, optimistic): NCAAMB +7.4% [+2.9, +12.1] (pessimistic +5.6%); NFL +11.5% (wide
  interval); NBA +2.2%; MLB −0.8%; NHL −1.7%; WNBA −1.3%. MLB, NBA and WNBA were strongly positive in train,
  so the league pattern is not stable.
- **Soccer:** nothing in either period.
- **Practical:** Kalshi rounds fees up per order, so 1-lots pay 1¢ (2% at 50¢). Orders need to be about
  50+ contracts. Bigger orders fill partially, which this simulation does not model.

**MLB model as a maker** (`models/mlb/maker_sim.py`, exploratory, 2026 already seen)
- Bid on the model's side at T-24 h, edge ≥ 2¢: optimistic +5.0% [−0.7, +11.3], pessimistic +3.3%
  [−5.1, +11.4]; markout +1.6¢ / +0.7¢.
- Edge ≥ 4¢: −3.1% / −12.3%. The T-6 h results are similar, with wide intervals.
- 2025: markets were mostly not open at T-24 h.
- Not distinguishable from zero, as in the NBA.

## Queue: hypotheses not yet tested

- R2-H9: Kalshi taker share as a "betting percentage"; sentiment-driven pre-game moves should reverse by the
  start.
- R2-H13: end-of-season and tanking effects; R2-H15: promoted teams early in the season; R2-H16: second legs
  of two-legged ties.
- Maker-side test of H1b/H9: historical part done (H14, details below). The queue-position question needs a
  live order-book recorder or paper trading.
- Original plan: H3 (Kalshi parlays/combos), H4 (Polymarket on-chain flow), Novig. H13 should be rerun once
  the Polymarket archive covers more weeks, and at second resolution if a live recorder is added.

## Scripts and outputs

| Test | Script | Outputs (`analysis/output/`) |
|---|---|---|
| H1 | `analysis/h1_maker_taker.py` | `h1_*_all.csv`, `h1_all.log` |
| H14 | `analysis/h14_maker.py`, `models/mlb/maker_sim.py` | `h14_*.csv`, `h14_orders.parquet`, `h14.log`, `mlb_maker.log` |
| H2 | `analysis/h2_late_calibration.py` | `h2_calibration_all.csv` |
| H5 | `analysis/h5_late_favorite_oos.py` | `h5_*.csv` |
| H6 | `analysis/h6_game_state.py` | `h6_*.csv` |
| H7 | `analysis/h7_markouts.py` | `h7_*.csv` (25% game sample) |
| H8 | `analysis/h8_soccer_goals.py` | `h8_*.csv` |
| H8b | `analysis/h8b_soccer_jumps.py` | `h8b_*_08c.csv` |
| H9 | `analysis/h9_pregame_biases.py` | `h9_*.csv` |
| H1b | `analysis/h1b_pregame_oos.py` | `h1b_*.csv` |
| H8c | `analysis/h8b_soccer_jumps.py --series KX…GAME --tag _KX…GAME` | `h8b_*_08c_KX*GAME.csv`, `h8b_us.log` |
| H10 | `analysis/h10_pregame_covariates.py` | `h10_*.csv`, `h10.log` |
| H11 | `analysis/h11_inplay_favorites.py` | `h11_*.csv`, `h11.log` |
| H12 | `analysis/h12_yes_no_side.py` | `h12_yes_no.csv`, `h12.log` |
| H13 | `analysis/h13_cross_venue.py` | `h13_*.csv`, `h13.log` |
