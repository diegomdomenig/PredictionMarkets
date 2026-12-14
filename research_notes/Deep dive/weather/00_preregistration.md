# Weather deep dive: pre-registration (written 2026-12-13, before looking at price outcomes)

Area: Kalshi daily temperature ladders (KXHIGH*, KXHIGHT*, KXLOWT*). Settlement data checked first
(settlement forensics is descriptive, not a trading test, so it is not pre-registered).

## Data and split
- Events: daily high ladders for NY, CHI, MIA, AUS, LAX, DEN, PHIL (2025-01-01 onward, every 2nd calendar day
  sampled for price data), plus thinner KXHIGHT*/KXLOWT* cities where price data is pulled.
- **Train = event dates 2025-01-01 .. 2025-12-31. Test = 2026-01-01 .. 2026-12-12.** Anything fitted
  (forecast bias correction, spread scaling, calibration maps, thresholds) is fitted on train only.
- Kalshi hourly candles: `ts` is the END of the hour; the quote at decision time t is the candle with
  ts == t (bid/ask close at t). Mid = (bid+ask)/2; require bid>0 and ask<1 and ask-bid <= 0.20 for "two-sided".

## Decision times (station-local standard time, LST, on target day D)
- T1 = D-1 16:00 LST (day before, afternoon), T2 = D 07:00 LST, T3 = D 11:00 LST, T4 = D 14:00 LST,
  T5 = D 17:00 LST (late; high usually set).
- Forecast information allowed at t: NBM text (NBS) runs with runtime + 2 h <= t (IEM archive, runtimes 00/06/12/18Z);
  METAR observations with valid time <= t - 10 min. CLI preliminary report not used (conservative).

## Tests
1. **H-W1 settlement offset**: Kalshi expiration_value vs IEM CLI, pre/post 2026-08-14. Descriptive.
2. **H-W2 market calibration**: by price bucket and decision time, train and test, clustered bootstrap by event.
   Benchmark: perfect calibration. Report Platt slope (logit y on logit mid).
3. **H-W3 model vs market**: our distribution (NBM TXN/XND bias-corrected on train, plus observed running max
   intraday, gradient-boosted on train) vs mid at each decision time. Metrics: Brier and log loss per bracket and
   ladder log score; test period only for the verdict.
   - Taker rule: buy YES at ask if p_model - ask >= 0.05 + fee; buy NO at (1-bid) if bid - p_model >= 0.05 + fee.
     One contract per signal; return per $ at settlement; bootstrap by event.
   - Blend: does adding the model to the mid reduce test log loss (logistic regression on logit(mid), logit(p))?
4. **H-W4 maker simulation (H14 method)**: one-contract resting orders around our fair value
   (bid at min(fair-2c, best bid+1c), offer symmetric) from decision time to close; optimistic fill = first trade
   at our price, pessimistic = first trade through our price; maker fee 0.0175 p(1-p) if the series charges it
   (all weather series show fee_type=quadratic, multiplier 1); markouts at +1h and at settlement.
5. **H-W5 DST/LST window**: in daylight time the CLI day is 01:00-00:59 local clock. Count events where the
   max/min falls in 00:00-00:59 local (belongs to previous CLI day) or 00:00-00:59 next day (belongs to this
   day), and check whether the market at T5 (17:00 LST) priced the "late" hour correctly. Low markets most exposed.

Verdict rule: an edge is "promising" only if its test-period return at realistic (pessimistic for maker)
fills is positive with a 95% CI excluding zero or a clear model-vs-market log-loss gain in test.

## Addendum (2026-12-13, ~19:30 local), written BEFORE looking at the holdout series
Exploratory finding on the 1-minute live tier (Oct 15-Dec 12 2026) for KXHIGHNY/CHI/MIA/LAX only:
after 16:00 LST, cheap brackets (mid 2-10c) settle YES more often than priced (16-19 LST, mid 2-5c: 15.5%
realised vs 3.4% mid, 58 snapshots / 31 events), while midday longshots are overpriced.
**H-W6 (holdout test):** on the series NOT used above (KXHIGHAUS, DEN, PHIL, TATL, THOU, TSEA, TSFO and the
other KXHIGHT* cities as they arrive), same period, rule = for each bracket, the first snapshot (30-min grid,
16:00-23:30 LST) with two-sided mid in (0.02, 0.10]; buy YES at the ask, hold to settlement, taker fee.
Success = mean P&L per contract > 0 with event-clustered 95% CI excluding 0. Secondary: same for
low ladders (KXLOWT*), mid in (0.02, 0.10], 16:00-23:30 LST.
Also pre-registered: H-W7 cross-venue basis (basis_market.py) evaluated only after the Polymarket download
completes, using the rule "taker at Kalshi touch when fair_from_poly - ask - fee >= 5c (or NO side)".
