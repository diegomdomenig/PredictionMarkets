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
| V3 | V2 + start-of-season roster prior (last season's minutes, by each player's last team) + context: travel, time-zone shift, altitude, trailing home-court strength, 2020 bubble | 0.5957 | | season openers were the weak spot (0.74 log loss in 2024-25) |
| V3-24h | V3 with the day-before cut-off | | T-24 h, 2025-26: +0.0028 [−0.006, +0.010]; **2026-27 holdout: +0.0197 [+0.003, +0.035]** | see "Holdout" below |
| V4 | V3 with box-prior player ratings (rating = box-score profile × weights fitted jointly + ridge-shrunk deviation; shrinkage 10, half-life 1 year) | 0.5943 | +0.0111 [+0.003, +0.019]; T-24 h (day-before cut-off): +0.0023 [−0.006, +0.010] | shrinkage 3 / 30 / 100 and half-life 180 d were worse on tune |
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

## Other things tried (tune season, 2024-25)

- **Learner:** gradient boosting (LightGBM) is worse than the logistic layer (0.6005-0.6035 vs 0.5957), and
  weighting recent seasons more changes log loss by at most 0.0003. The signal looks close to linear in these
  features.
- **P(plays) × minutes when playing, without injury reports:** 0.5971, slightly worse than recent minutes
  (0.5957). It is built to work with injury reports; that test is pending the download.
- **Injury reports, how often listed players actually play** (training seasons): Out 0.5%, Doubtful 4%,
  Questionable 49%, Probable 88%, Available 75%. An unlisted player who missed the team's last game plays 45%
  of the time.

## Holdout: 2026-27, day-before model (looked at once, 2026-12-10)

Rules fixed before looking: model V3-24h, Kalshi at T-24 h, 4¢ edge as the primary trading threshold.

| Measure | 2025-26 (validation) | 2026-27 (holdout, 341 games) |
|---|---|---|
| Log loss, model minus Kalshi | +0.0028 [−0.006, +0.010] | +0.0197 [+0.003, +0.035] |
| Price move to T-30 min: share of the gap that closes | 0.20 [0.15, 0.26] | **0.23 [0.15, 0.30]** |
| Buy at the ask, 4¢ edge, hold to settlement | +6.7% [−4.3, +17.2] (357 bets) | **−14.4% [−32.3, +3.4]** (96 bets) |

- **The price-move signal replicates; the trading result does not.** Kalshi's price reliably moves toward the
  model, but holding to settlement loses in the holdout. The likely reading: the model shares information that
  other traders bring in later, but the price at tip-off is still better than the model.
- **The holdout gap is concentrated in October 2026:** the model trails Kalshi by 0.045 over 88 games, against
  being 0.022 *better* in October 2025. Most likely off-season roster moves, which the start-of-season prior
  (last team played for) misses. November 2026 is +0.008, similar to November 2025 (+0.015).
- **Preseason rosters do not fix October.** Putting players on the team they played for in the preseason
  changed nothing (2024-25: 0.5959 vs 0.5957; Octobers 2010-23: 0.6159 vs 0.6152). The October 2026 excess
  error is spread over many teams and looks like noise over 88 games.
- **Maker version, simulated on the trade tape** (`models/nba/maker_sim.py`):
  - At T-24 h, bid 1¢ above the best bid on the model's side.
  - Filled at the first later trade in which a taker sells at or below that price.
  - Held to settlement, maker fee paid.

  | Season | Edge | Orders | Filled | Return per $ | 95% interval |
  |---|---|---|---|---|---|
  | 2025-26 | 4¢ | 647 | 92% | +5.0% | [−2.9, +13.6] |
  | 2025-26 | 6¢ | 414 | 92% | +9.8% | [−0.7, +20.5] |
  | 2026-27 | 4¢ | 146 | 90% | −8.7% | [−23.7, +5.6] |
  | 2026-27 | 6¢ | 99 | 91% | −9.4% | [−27.4, +8.3] |

  Unfilled bids are on teams that win more often, i.e. adverse selection.
- **Verdict:** no taker edge from the day-before model. Capturing the price move would need cheap execution
  (maker orders; round-trip taker fees exceed the move). That can only be tested live.

## Injury reports at T-2 h (2026-12-11)

- **Data:** 9,208 official injury reports, 2019-2026, 794k rows; more than 98% of games have a report published
  at least 2 h before tip-off (median age at tip 2-2.5 h).
- **Statuses are informative and stable across seasons.** Share of listed players who then play: Out 0-1%,
  Doubtful 0-5%, Questionable 48-54%, Probable 88-93%.
- **But they barely improve the model.** Log loss of the full model (elo + ratings + box + context) per season,
  with minutes from the missed-game streak only, from the 2 h report, and from knowing who actually played:

  | Season | Streak only | + 2 h report | Who played (oracle) |
  |---|---|---|---|
  | 2021-22 | 0.6187 | 0.6172 | 0.6178 |
  | 2022-23 | 0.6340 | 0.6342 | 0.6335 |
  | 2023-24 | 0.5937 | 0.5930 | 0.5942 |
  | 2024-25 (tune) | 0.5975 | 0.5949 | 0.5943 |
  | 2025-26 (validation) | 0.5890 | 0.5893 | 0.5847 |

  On 2025-26 against Kalshi at T-2 h: streak only +0.0118 [+0.004, +0.020], with reports +0.0119
  [+0.004, +0.020], oracle +0.0076 [−0.001, +0.016].
- **Reading:** who plays is mostly known from the missed-game streak. Even perfect knowledge of who plays is worth
  only 0.001-0.004 of log loss, and the oracle still trails Kalshi. The model's gap to the market is in how
  strong players and teams are, not in who is available.

## Box-score prior in the player ratings (2026-12-11)

- **Model** (`models/nba/ratings_box.py`): at each weekly refit, player rating = box-score profile · weights + a
  player-specific deviation. The profile is decayed per-48 rates of 12 box stats plus minutes per game, shrunk to
  the league rate with 250 pseudo-minutes. The weights are fitted jointly with the deviations on games before the
  refit date; the deviation is ridge-shrunk to 0. Low-minute players are rated by their box score instead of a
  league-wide constant. Fitted weights look sensible (turnovers −2 to −3 per 48, steals +1 to +2, three-pointers made
  +0.8 to +1, assists, blocks and offensive rebounds positive).
- **Tune grid (V3 features, recent minutes):** shrinkage 3 → 0.5952, 10 → **0.5943**, 30 → 0.5952, 100 → 0.5973;
  half-life 180 d at 10 → 0.5946. Previous V3: 0.5959. The ratings-only model gains more (0.6045 → 0.6017).
- **Validation 2025-26:** 0.5880 vs 0.5887 at T-24 h, 0.5876 vs 0.5883 at T-2 h. Same direction as tune, but small.
  Against Kalshi: T-24 h +0.0023 [−0.006, +0.010] (tie), T-2 h +0.0111 [+0.003, +0.019], T-30 m +0.0123.
  Day-before trading on validation is not better than before (4¢ edge: +2.7%, CI −7% to +12%).
- **The earlier availability "oracle" leaked.** Knowing that a deep-bench player appeared is a hint of a blowout.
  Restricted to rotation players (expected minutes ≥ 15), knowing who played gives 0.587 on validation, the same as
  the last injury report before tip-off (0.5872, report ≤ 30 min before tip). The reports therefore already carry
  essentially all the legitimate who-plays information.
- **Injury news weight:** giving the report-driven change in team strength its own coefficient (fitted on
  2019-2023) puts it 35% above the normal strength coefficient, but tune is unchanged (0.5930 either way) while
  validation improves (0.5872 → 0.5850). Not adopted: tune decides. Kalshi's price moves only 0.42× the model's
  report-driven change from T-24 h to T-30 m (correlation 0.26): most report news is already priced a day ahead.
- **Not looked at:** the 2026-27 holdout. V4 does not beat Kalshi on validation, so there is nothing to confirm.

## Lessons to carry to other sports

1. **The market is the benchmark, not a naive baseline.** A model that clearly beats Elo can still be 0.01 log loss
   behind the market at game time. Score against market prices on the same games from the start.
2. **The day-before market is the soft spot.** The NBA model ties Kalshi at T-24 h and loses at tip-off; the market
   learns about 0.01 of log loss in the last day, and partly moves toward the model (slope 0.2). Edges, if any, are
   early, and capturing them needs cheap execution (maker orders), not taker trades.
3. **Rating quality is the lever; availability is mostly a solved input.** Missed-game streaks get most of the
   who-plays information; official reports add a little; even perfect lineup knowledge is worth only ~0.002-0.004.
4. **Oracles leak in subtle ways.** "Who played" leaks the score through garbage-time appearances; "actual minutes"
   leaks through blowout rotations; day-before features leak through back-to-back games. Check every upper bound.
5. **Tune decides; validation confirms; the holdout is looked at once.** Several ideas helped on one season and
   not the other (preseason rosters, injury-news weight). Small consistent gains (box prior) are the real ones.
6. **Simple learners win at this sample size.** A logistic layer on a few strong features beat gradient boosting.

## Next

- ~~Injury-report minutes for a T-2 h model~~: done, no gain (above).
- ~~Box-score prior inside the ridge ratings~~: done, small gain (V4), still behind Kalshi at tip-off.
- NBA pre-game: no edge from free data at present. Options: live maker paper trading at T-24 h (weak evidence), or
  move to MLB with the lessons above.
