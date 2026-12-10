# NBA pre-game model: log

Goal: a pre-game win-probability model for NBA games that is more accurate than Kalshi's price, judged on games the
model has never seen. NBA is the first sport; lessons about what information matters and how to avoid overfitting
carry over to the next sport (MLB), the model itself does not.

## Evaluation design (fixed before modelling)

| Role | Seasons | Use |
|---|---|---|
| Train | up to 2023-24 (scored from 2000-01 or 2003-04; earlier seasons warm up ratings) | fit model parameters |
| Tune | 2024-25 | choose between model variants by log loss on all games (Kalshi covers only its playoffs) |
| Validation vs market | 2025-26 | compare with Kalshi prices at T-24 h, T-2 h, T-30 min; looked at sparingly |
| Test | 2026-27 to date, then live paper trading | final holdout, used once per finished model |

- **Metric:** log loss (lower is better). Brier score and accuracy are reported alongside.
- **Comparison with Kalshi:** paired log-loss difference on the same games, with a bootstrap CI over games.
- **Kalshi benchmark price:** p(home) = the mean of the home market's mid and 1 − the away market's mid, from the
  last 1-minute candle at or before the snapshot time, at most 60 minutes old.
- **Trading check:** buy whichever side the model rates at least x above the Kalshi ask, after the fee.
- **Point-in-time rule:** every feature uses only information published before the prediction time.

## Data

- `scripts/nba_history.py`: team and player game logs from stats.nba.com via `nba_api`, 1996-97 to date.
  Regular season, play-in and playoffs: 38,354 games and 795,075 player-game rows.
- `scripts/nba_injuries.py`: official NBA injury reports (league PDFs). The archive starts in January 2019:
  3 reports per game day until 2020-21, hourly from 2021-22.
  - Parsed to one row per listed player: team, status (Out / Doubtful / Questionable / Probable / Available),
    reason.
  - The CDN blocks bursts of requests, so the script fetches one report at a time with a pause and stops by
    itself if it appears to be blocked.
- **Kalshi:** `KXNBAGAME` markets and candles from the main collection. 1,738 NBA games are matched to Kalshi
  prices (Apr 2025 to Dec 2026).

## Benchmarks

Kalshi's own accuracy on the 2025-26 games: log loss 0.5856 at T-24 h, 0.5765 at T-2 h and 0.5753 at T-30 min
(1,311 games). For reference, always predicting the home team's historical win rate scores 0.693.

## Models

| Version | Description | Tune log loss (2024-25) | vs Kalshi, 2025-26, T-2 h | Notes |
|---|---|---|---|---|
| B0 | Home win rate | 0.6929 | | |
| B1 | Margin-of-victory Elo (K = 20, home edge 70 Elo, 60% carry-over between seasons) | 0.6143 | | grid-searched on training seasons |
| B2 | B1 + rest: back-to-backs, 3+ days rest, 3 games in 4 days (logistic layer) | 0.6102 | +0.0230 [+0.011, +0.035] (model worse) | trading at the Kalshi ask loses 2-6% |

| P1 | B2 + player ratings: ridge plus-minus at game level (shrinkage 10, half-life 1 year), weighted by expected minutes | 0.6056 | | shrinkage 3-100 and half-life 180-730 days barely change it |
| P2 | B2 + box-score profiles: per-player rates over the last 40 games, weighted by expected minutes | 0.6021 | | |
| **V2** | **B2 + P1 + P2** | **0.5998** | **+0.0112 [+0.003, +0.020]**; at T-24 h **+0.0024 [−0.006, +0.011]** (a tie) | |
| V2-24h | V2, with every feature cut off at D−2 for teams on a back-to-back (leak-free day-before prediction) | | T-24 h: +0.0025 [−0.006, +0.011] | |
| Oracle | V2 with perfect knowledge of who plays (expected minutes of players who actually played) | 0.5955 | T-2 h: +0.0090 [+0.001, +0.018] | upper bound for injury information |

B2 coefficients: a home back-to-back costs −0.22 log-odds and an away back-to-back +0.29 (for the home team),
about 5-7 percentage points of win probability.

## Findings so far (2026-12-10)

1. **Player information matters most.** Player ratings and box profiles cut tune log loss from 0.6100 to 0.5998,
   about half the distance from Elo to Kalshi's closing price.
2. **A day ahead, V2 ties Kalshi; two hours before tip, Kalshi is ahead.** Kalshi's advantage grows from about 0
   to 0.011 log loss between T-24 h and T-2 h, as injury and rest news arrives.
3. **Kalshi's price moves toward V2.** In 2025-26, a model-minus-market gap at T-24 h predicts the price change to
   T-30 min:
   - slope 0.20 with the leak-free day-before model, i.e. about 20% of the gap closes before tip;
   - Elo's gap predicts nothing (slope 0.00 when spreads are tight), so this is not a noisy price reverting.
4. **Trading it (2025-26, buy at the T-24 h ask, hold to settlement, after fees):**

   | Edge threshold | Bets | Return per $ | 95% interval |
   |---|---|---|---|
   | 2¢ | 642 | +3.1% | [−4.2, +10.2] |
   | 4¢ | 423 | +6.7% | [−3.0, +16.1] |
   | 6¢ | 280 | +9.8% | [−2.3, +21.5] |
   | 8¢ | 160 | +7.6% | [−9.5, +25.8] |

   Promising but not significant, and 2025-26 has now been looked at several times. Selling before tip
   instead loses 3-5%: two taker fees plus two half-spreads exceed the 2-3¢ move.
5. **Leak found and fixed.** For back-to-back teams, games on D−1 end after a T-24 h prediction. Using them
   inflated the line-move slope (0.45 vs 0.20 in back-to-back games).
6. **Perfect availability information** (who plays) is worth about 0.004 tune log loss. Injury reports can
   capture part of that.

## Next

- Injury-report minutes (Out / Doubtful → 0, Questionable discounted) for a T-2 h model; compare with the oracle.
- Box-score prior inside the ridge ratings; travel and altitude; better early-season and new-player handling.
- Then a single look at the 2026-27 holdout, followed by live paper trading at T-24 h.
