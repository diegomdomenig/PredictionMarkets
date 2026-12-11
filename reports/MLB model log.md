# MLB pre-game model: log

Goal: a pre-game win-probability model for MLB, judged against Kalshi prices. Second sport after the NBA
(see `NBA model log.md`, "Lessons to carry to other sports").

## Evaluation design (fixed before modelling, 2026-12-11)

| Role | Seasons | Use |
|---|---|---|
| Warm-up | 2006-2007 | player ratings only, not scored |
| Train | 2008-2023 | fit all parameters |
| Tune | 2024 | choose between model variants (no Kalshi prices) |
| Validation | 2025 | compare with Kalshi (2,204 games from mid-April; markets open ~11 h before first pitch) |
| Holdout | 2026 | looked at once per finished model (2,481 Kalshi games; markets open ~72 h ahead) |

- **Metric:** log loss; paired bootstrap of model minus Kalshi on the same games.
- **Kalshi price:** mean of the home market's mid and 1 − the away market's mid, last 1-minute candle at or before
  T (≤ 60 min old), T = scheduled first pitch (MLB Stats API) minus 6 h, 2 h, 30 min (and 24 h in 2026).
- **Information set:** the starting pitchers and starting lineups as played. Lineups are posted 2-4 h before first
  pitch, so the model is a T-2 h model. Comparisons at T-6 h are flattering to the model (lineups not yet out).
  The probable pitcher occasionally changes late (a scratch); the historical data shows the actual starter.
- **Lessons applied from the NBA:** benchmark against the market from the start; shrink with published
  stabilisation points rather than tuned constants; few strong features in a logistic layer; check every oracle
  for leaks; tune decides, validation confirms, holdout once.

## Data

- **MLB Stats API** (statsapi.mlb.com, free, no key), `scripts/mlb_history.py`: schedule (start time, venue,
  day/night, doubleheaders, probable pitchers) and box scores (every player's batting and pitching line, batting
  order slot, pitcher order) for 2006-2026, regular season and postseason; ~2,460 games per season.
- **Kalshi:** `KXMLBGAME` markets and 1-minute candles from the main collection, matched to MLB games by team
  names and start time (within 6 h; nearest for doubleheaders).

## Models (2026-12-11)

Player ratings (`models/mlb/players.py`): per-PA rates of strikeouts, walks + HBP, singles, extra-base hits and
home runs from all earlier games, decayed with a 1-year half-life, each shrunk toward the previous season's league
rate with its published stabilisation point (batters 60 / 120 / 500 / 600 / 170 PA; pitchers 70 / 170 / 800 /
1000 / 1300 BF). Features (`models/mlb/features.py`): starter rating × his expected share of the game (expected outs
/ 27), lineup rating (slot-weighted), bullpen rating (team relief, 90-day half-life) and fatigue (relief pitches
on the two previous days). Logistic layer fitted on 2008-2023.

| Version | Features | Tune log loss (2024) | Validation 2025 vs Kalshi, T-2 h |
|---|---|---|---|
| — | constant (home win rate) | 0.6928 | |
| B1 | team Elo (K 3, home edge 24, 67% carry-over; grid on train) | 0.6811 | |
| | + starting pitchers | 0.6793 | |
| | + lineups | 0.6784 | |
| **V0** | **+ bullpen and fatigue** | **0.6781** | **−0.0013 [−0.0045, +0.0019]**; T-30 m −0.0006 [−0.004, +0.003] |
| V1 | V0 with the starter split into a FIP-like part and a contact part | 0.6768 | −0.0010 [−0.0035, +0.0015]; T-30 m −0.0004 |
| | V1 + platoon share of the lineup | 0.6785 (worse) | |
| | V0 + starter rest (≤ 4 days, ≥ 10 days) | 0.6781 (no change) | |
| | half-lives 2 years (batters and/or pitchers) | ±0.0002 | |

Kalshi's own log loss on 2025: 0.6796 at T-2 h, 0.6792 at T-30 m (2,164 games).

## Findings so far

- **The box-score model already ties Kalshi.** Unlike the NBA (0.011 behind at tip-off), the first MLB model is
  level with the market at T-2 h and T-30 m. MLB outcomes are noisy (log loss ~0.68), and the market is not
  better informed than a starter + lineup + bullpen model.
- **No trading edge is detectable.** Buying at the T-2 h ask when the model's edge is ≥ 1-5¢: V0 returns +3% to
  +9%, V1 −8% to +29%, all with intervals spanning zero. Kalshi drifts toward the model from T-6 h to T-30 m by
  9-13% of the logit gap (T-2 h: 3-4%).
- **Model and market carry mostly the same information.** A logistic blend of the two gives each about half the
  weight, neither clearly above zero; fitted on the first half of 2025, the blend scores 0.6820 on the second half,
  against market 0.6837 and model alone 0.6813.
- **Power is the constraint.** With ~2,200 games a season the standard error of a log-loss difference is ~0.0013;
  real edges in MLB are of that size. Validation plus holdout (~4,600 games) gives ~0.0009.

## Statcast (2026-12-11)

- **Data:** Baseball Savant pitch-level CSV search (`scripts/mlb_statcast.py`), 2015-2026, 8.2 M pitches, every game.
- **Features** (`models/mlb/statcast.py`, `models/mlb/run_sc.py`): starter xwOBA allowed, called-strike-plus-whiff
  rate and fastball velocity; lineup xwOBA and whiff rate. Same decay as the box ratings, shrunk to the league.
- **Result (train 2016-2023, tune 2024):** no gain. V0 0.6777 → 0.6774 with starter and lineup Statcast; V1 0.6762 →
  0.6765. Statcast without the box-score ratings scores 0.6779, the same as the box model: the information is the
  same, already captured by shrunk box-score rates.

## Early model, before lineups (2026-12-11)

- `models/mlb/early.py`: lineup rating = team's mean over its previous 5 games. Tune 2024: V0 0.6791, V1 0.6777
  (actual lineups: 0.6781 / 0.6768).
- **2025 vs Kalshi at T-6 h** (1,858 games): V1-early +0.0014 [−0.0014, +0.0041] (tie). Price drift T-6 h → T-30 m
  toward the model: 0.10 [0.07, 0.13]. Taker returns −13% to +9% across edges, all intervals spanning zero.

## Holdout plan (written before looking, 2026-12-11)

Finished model: **V1** (Elo + starter FIP-like and contact parts + lineup + bullpen), with actual lineups for T-2 h
and T-30 m, and the early version (projected lineups) for T-24 h and T-6 h. Looked at once on 2026:
1. log loss minus Kalshi at T-24 h (early), T-6 h (early), T-2 h, T-30 m;
2. price drift toward the model from T-24 h and T-6 h to T-30 m;
3. **pre-registered trading rule:** buy at the T-24 h ask when the early model's edge after the taker fee is ≥ 2¢,
   hold to settlement; secondary: the same at T-2 h with the full model.

## Holdout 2026 (looked at once, 2026-12-11)

| Horizon | Model | Model minus Kalshi | Kalshi drift toward the model by T-30 m |
|---|---|---|---|
| T-24 h | V1-early | −0.0000 [−0.0025, +0.0025] | **0.43 [0.39, 0.47]** |
| T-6 h | V1-early | +0.0014 [−0.0009, +0.0038] | 0.10 [0.06, 0.13] |
| T-2 h | V1 | +0.0013 [−0.0009, +0.0035] | 0.01 |
| T-30 m | V1 | +0.0011 [−0.0011, +0.0034] | |

- **Pre-registered rule fails:** buy at the T-24 h ask with edge ≥ 2¢, hold: 369 bets, **−2.4% [−12.5%, +8.3%]**.
  Secondary (T-2 h, 2¢): −5.5% [−16.7%, +5.4%].
- **The day-before market under-prices the starters and lineups.** The T-24 h → T-30 m move loads on the model's
  pitcher/lineup information (joint regression: model gap 0.45, Elo-only gap −0.04). Kalshi improves from 0.6810 at
  T-24 h to 0.6794 at T-30 m; the model ties the T-24 h price because the market also learns things the model
  does not have (news, scratches, weather).
- **Leak check:** the announced probable starters equal the actual starters in 99.6% of games, and the drift is the
  same without the changed ones (0.427). Caveat: the API may overwrite probables after the fact.
- **Taker round trip (exploratory, after seeing the holdout):** buy at T-24 h ask, sell at T-30 m bid, both taker
  fees: edge ≥ 1¢ −4.9%, 2¢ −3.9%, 3¢ −2.3%, 5¢ +2.1% [−0.5%, +4.7%] (46 trades). The model calls the direction of
  the move (+0.9¢ to +4.3¢ after the spread), but two taker fees (~1.75¢ each near 50¢) cost more than the move.

## Lessons (adding to the NBA list)

- **Same pattern in both sports:** the model ties or trails the market at game time, and the day-before market
  drifts toward the model (NBA 0.20, MLB 0.43). The value of a model is as an early-price signal, not a
  hold-to-settlement bet.
- **The binding constraint is execution cost.** The move is 1-4¢; round-trip taker fees are ~3.5¢. Only maker
  execution (fees ~0.4¢) could capture it, and the NBA simulation showed adverse selection in maker fills.
- **More data types did not add information.** Statcast duplicated shrunk box-score rates; injury reports
  duplicated missed-game streaks. Shrinkage toward published stabilisation points did most of the work.

## Next

- ~~Statcast~~: no gain. ~~Holdout check~~: done (above).
- Maker simulation of the day-before drift on the 2026 trade tape (exploratory), then live paper trading from
  opening day 2027 as the real test.
