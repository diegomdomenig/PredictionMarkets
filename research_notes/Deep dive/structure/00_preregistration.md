# Pre-registration: horizon and maker structure (written 2026-12-13, before looking at outcomes)

## Data
- Universe: every non-sports series with lifetime volume ≥ 50k contracts plus sports futures (annual / one_off /
  weekly / monthly, ≥ 1M); MVE combos excluded (`models/structure/universe.py`).
- Sample: settled binary markets, `close_time` 2024-01-01 … 2026-12-12, lifetime volume ≥ 100 contracts,
  at most 4 markets per event (random), capped events per series, stratified by category, long-lived markets
  over-sampled (`models/structure/sample.py`). Hourly candles over each market's life; trades (taker side) for a
  sub-sample, newest first, capped at 10k trades per market (truncation recorded).
- Lifetime volume ≥ 100 is a mild post-decision filter; reported as a caveat.

## Point-in-time anchor (important)
`close_time` moves to the actual close when a market closes early (e.g. "by date X" markets that resolve YES early,
KXEOWEEK), so "h before close" leaks the outcome (same trap as sports pitfall 1). **Horizon is measured from
`expected_expiration_time` (E), which is not updated by an early close.** Decision time t = E − h. A market enters
horizon h only if it was open at t and had not closed (t < close_time). Robustness: same test anchored on
close_time, reported only to show the size of the artefact.

Quote at t: last hourly candle whose period END ≤ t (so it is fully known at t), bid > 0, ask < 1, age ≤ 2 h
(h < 1 d) or ≤ 24 h (h ≥ 1 d). mid = (bid + ask)/2.

Horizons h: 1h, 6h, 1d, 3d, 1w, 2w, 1m (30d), 3m (91d), 6m (182d), 12m (365d).

## Test 1: calibration by category × horizon
logit P(yes) = a + b·logit(mid) (mid clipped to [0.01, 0.99]) per category × horizon; b > 1 = prices too
compressed toward 50% (Le's convention). CIs: bootstrap over events (500 reps). Split by close date:
train = close < 2026-01-01, test = 2026. Benchmark: mid at t (Brier/log-loss of the recalibrated vs raw mid,
out of sample: fit on train, score on test).

## Test 2: favourite side as a taker (at the ask), held to settlement
At each horizon, buy the side with mid ≥ 0.5 at its ask (YES ask, or NO ask = 1 − YES bid), taker fee
0.07·p(1−p) per contract (large-order approximation, no per-order rounding). Bands of the favourite's price:
50–70, 70–85, 85–95, 95–99¢. Also the mirror (longshot side). Return per $ held to settlement; holding period
d = settlement_ts − t; annualised simple = r·365/d.
**Carry:** Kalshi pays 3.50% APY on cash *and* on position value (last traded price), so a position earns
roughly what the cash would have; excess return over cash ≈ r. Report r and r·365/d; no carry deduction,
plus a sensitivity of −(r_outside − 3.5%) for an outside T-bill rate.

## Test 3: maker simulation (H14 method)
At t for h ∈ {1d, 1w, 1m, 3m}: rest one order to buy the favourite side (and separately the longshot side) at
best bid + 1¢ if that is inside the spread, else at the best bid. Rest for W = min(h/2, 7 d), then cancel.
Optimistic fill = first later trade at our price or better for the taker; pessimistic = first trade through our
price. Held to settlement. Maker fee 0.0175·fee_multiplier·p(1−p) only if the series `fee_type` includes maker
fees. Orders whose window starts before the oldest fetched trade of a truncated market are dropped.
Report fill rate, return per $ (opt / pes), return if every order had filled (adverse-selection gap), CIs by event.

## Test 4: who makes money (population, trade tape)
Every sampled trade: maker price q = 1 − taker price; maker return = (win − q − maker fee)/q; taker return =
(win − p − taker fee)/p. Cells: category, horizon (E − trade time), maker price band, trade size, hour of day
(ET), weekend, market lifetime volume tercile. Markouts at 1h / 1d / 1w from the hourly-candle mid, signed for the
maker. Event-clustered CIs. Train/test as above.

## Decision rule for "promising"
A cell is a candidate edge only if (i) its return is positive in train AND test with the test CI excluding 0
(or the pooled CI excluding 0 and the sign the same in both periods), (ii) after fees, (iii) with a pessimistic
maker fill ≥ 0, and (iv) capacity ≥ ~$10k per year of deployable risk.
