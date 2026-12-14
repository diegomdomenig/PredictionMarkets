# Nowcast deep dive: pre-registered tests (written 2026-12-13, before looking at any price outcome)

Facts known when this was written: xtracker post history reproduces 114/115 resolved Polymarket Elon weekly
brackets (one 2026-05-19 week off by 120 posts: tracker outage); Trump xtracker export undercounts the resolved
count in 19/87 weeks (mostly by 1-4 posts, a few outages), so Trump is a secondary test. No Polymarket or Kalshi price
had been loaded or looked at.

## T1. Polymarket "Elon Musk # tweets" weekly brackets (primary), Trump Truth Social weekly (secondary)
- Sample: every resolved weekly (168 h) event whose window starts at least 1 day after xtracker coverage starts
  (Elon 2025-11-01, Trump 2026-01-16). Excluded a priori: none (the outage week stays in; it is a real risk).
- Split by time: **train** = windows ending before 2026-06-01; **test** = windows ending 2026-06-01 .. 2026-12-13.
- Decision times: H = 120, 96, 72, 48, 24, 12, 6 hours before window end (only those after the window start and
  after the event was listed).
- Information at t: posts with created < t **and** imported <= t (xtracker importedAt), Polymarket price at the last
  5-minute bucket at or before t.
- Model (fixed form): remaining count ~ NegBin(mean mu, dispersion k).
  mu = lambda_hat x (sum over remaining hours of an hour-of-day weight profile), where the profile is the share of
  posts by ET hour-of-day in the trailing 28 days before t, and lambda_hat (posts/day) =
  w x in-window daily rate + (1 - w) x trailing-7-day daily rate, w = elapsed / (elapsed + 48 h).
  k is fitted on train only, by maximum likelihood, separately for H <= 24 h and H > 24 h. Nothing else is fitted.
- Benchmark: the market price vector at t, normalised to sum to 1 across brackets.
- Scores: multi-class log loss of the realised bracket and the multi-class Brier score, model vs market, by horizon;
  also a 50/50 logit blend. Event-clustered bootstrap CIs (2,000 draws) on the per-event loss difference.
- Trading rule (taker): at each decision time, for each bracket, buy YES if model_p - (price + s) - fee >= 0.03,
  buy NO if (1 - model_p) - (1 - price + s) - fee >= 0.03, where s = assumed half-spread (0.005 unless live books
  show otherwise) and fee = 0.01 x p x (1 - p) (Polymarket Culture taker rate). One contract per signal, held to
  resolution. Report return per $ risked, event-clustered CI, by horizon, train and test separately.
- Verdict rule: "edge" only if the test-period log loss of the model (or blend) beats the market with the event
  bootstrap CI excluding zero AND the taker rule is positive in test with CI excluding zero.

## T2. Kalshi KXTRUTHSOCIAL (weekly) / KXTRUTHSOCIALD (daily), settlement source Roll Call Factbase
- Same model and decision times (weekly: H = 96, 72, 48, 24, 12, 6; daily: H = 12, 6, 3), counts from the Factbase
  API (point-in-time limited: Factbase has no import timestamp, so we assume a 10-minute ingestion lag, and flag it).
- Split: train = events closing before 2026-06-01; test after. Benchmark: Kalshi mid from 1-hour candles at t;
  taker at the ask with the Kalshi fee ceil(0.07 C p(1-p)); maker sim with H14 optimistic/pessimistic fills.

## T3. Carbon Arc (Kalshi company KPI ladders)
- Only point-in-time MTD data available historically: Wayback snapshots 2026-09-03 (August MTD to Aug 26),
  2026-10-12/14 (October MTD to Oct 7), 2026-10-24 (to Oct 21), 2026-11-05 (to Oct 28). Test: at each snapshot time,
  model P(final > strike) = Normal(MTD_d + drift, sigma_d), sigma_d from the dispersion of (final - MTD_d) across
  entities in the *other* months (August path used to calibrate October and vice versa); compare with the Kalshi
  mid at the snapshot time; score Brier/log loss and taker PnL at the ask. Small sample: treated as exploratory.

## T4. Rotten Tomatoes (KXRT) ladder calibration (no RT data)
- All settled KXRT strikes; implied P(score > K) from the mid at T-7d, T-3d, T-1d, T-6h, T-1h before close.
- Calibration by price bucket and by strike distance from the ladder median; favourite-longshot slope; taker and
  maker (H14) returns of "sell the tails" rules. Train = films closing before 2026-06-01, test after.

## Addendum (written after the runs, 2026-12-13): deviations from the plan above
- T1 market price: Polymarket price-history retention removed old 5-minute series, so the market price at t is the
  median of the last <= 10 trades in [t-60 min, t) (else the last trade <= 6 h old) from the full trade tape.
- T1 k fit: rows with mu < 1 or a trailing-7-day rate <= 1/day (tracker outages) are excluded from the MLE; the
  first run hit the lower bound of k because of them (bug, not a modelling choice).
- T1 data-quality filter: events where > 5% of the trailing week's posts were imported > 6 h late are dropped
  (18/115 Elon events, mostly the Nov 2025 xtracker backfill). The unfiltered result is reported alongside; the
  conclusion (no edge) is the same.
- T1 Trump half-spread s = 0.015 (live books 2-5c), as allowed by "unless live books show otherwise".
- T2 daily: the series starts 2026-10-02, so the pre-registered 2026-06-01 split leaves no train set; the split was
  moved to the median close date (2026-11-07). Weekly keeps the pre-registered split.
- T2 visibility: deleted posts count while visible; count scaled by (1 - train deletion rate) = 0.973. Robustness
  run with a 60-minute visibility lag added (`--lag-min 60`).
- T3: bias/sigma per metric category and month-half from other months (pooled fallback), instead of one pooled
  bias; window +-8 h around each snapshot; ladder-implied median comparison added.
