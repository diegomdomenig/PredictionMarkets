# Deep dive: horizon and maker structure on Kalshi (2026-12-13)

**Area:** cross-category horizon effects and the maker side, across all of Kalshi. Code in `models/structure/`,
data in `data/structure/`, outputs in `analysis/output/structure_*`, notes and pre-registration in
`research_notes/Deep dive/structure/`. Everything is public, unauthenticated API data.

## Executive summary

**Main finding.** The money on Kalshi is on the maker side, in one specific form: **resting liquidity that ends up
holding the favourite or "No" side.**
- **Population tape.** 1.38M sampled trades across 12 categories. Makers holding the 50–95¢ side earn +8% to +22%
  per $ held to settlement, in both periods. Overall maker returns are positive in 10 of 12 categories; the
  exceptions are Science/Tech and Weather. Makers holding the longshot side lose 46–94%.
- **Robustness.** Equal-weighting events shrinks the numbers but keeps every sign: +15%, +8%, +4% and +1.2% for the
  50–70, 70–85, 85–95 and 95¢+ bands.
- **Simulation.** Our own resting orders (H14 method) on the favourite side earn about +6% at a one-week horizon
  (optimistic and pessimistic fills both have CIs above 0). They earn +2.7% per fill in the 95¢+ band at every
  horizon, with essentially no losses in 548 orders.
- **Caveat.** In the simulation the effect is concentrated in 2026; the 2024–25 train period is about zero.

**The surprise is the Liquidity Incentive Program (LIP).**
- **Size.** Kalshi scheduled about **$28M** of liquidity rewards between June and December 2026 (346k of 382k
  programs already paid out), across 4,493 series. About $110k/day is live today across 5,699 markets.
- **Naive quoting loses.** A two-sided touch quoter is run over by adverse selection. It needs 52–59% of each pool to
  break even, versus a typical achievable share of about 16%.
- **But the losses are concentrated.** In about 75% of incentivised markets fills are rare or harmless (break-even
  share ≤ 5%), so the reward is close to free money. The losses sit in Politics weeklies, Truth Social, Mentions and
  Sports.
- **Rough size.** A selective, inventory-capped quoter in low-toxicity series is the most promising edge in this
  study: order of $100–300/day on $10–40k of collateral. That is conjecture until a forward log confirms the
  competing depth.
- **Key risk.** The program's filed end date is **2027-01-01**.

**Not tradable / dead:**
- the long-dated favourite as a *taker* (spreads of 4–9¢ eat the 1–3¢ mispricing);
- ladder and bracket arbitrage;
- trade-size, hour-of-day and weekend effects in sports.

Le's "longshots overpriced at 1 month+" is **partly confirmed**:
- slope 1.16–1.24 at 1 week to 1 month;
- not above 1 at 3–12 months;
- but at long horizons **YES is overpriced by about 4–5 points on average** (intercept −0.35 to −0.43). That is a
  "nothing happens" premium, not a symmetric compression.

### Verdict per idea (top 12; full list below)

| # | Idea | Verdict | Key number |
|---|---|---|---|
| 1 | LIP harvesting in low-toxicity incentivised series (quote both sides, at or 1 tick behind the touch, cap inventory) | **Promising, top priority (forward test now)** | Break-even share ≤ 5% in 68–75% of program-markets; selected series need 0–15% vs about 16–60% achievable today |
| 2 | Maker on the favourite / NO side, 1 week to 3 months, non-sports | **Promising (tested, test-period only)** | Simulation 1w: +6.0% opt [+1.5, +9.6], +5.7% pes [+0.2, +11.2]; 2026 +9–10%, 2024–25 ≈ 0 |
| 3 | Near-certain side via resting bids (95¢+), "sell lottery tickets" | **Promising (tested)** | +2.7% per fill, 0 losses in 548 simulated orders; quotes 97–99¢ win 99.1% vs mid 98.0; avoid Sci/Tech leaderboards and Commodities |
| 4 | Population: who earns | **Tested, robust** | Maker on the favourite side +8% to +20%/$, maker on the longshot side −46% to −94%, both periods |
| 5 | Long-dated favourites as a taker, carry-adjusted | **Dead** | −1.5% to −4.4% at every horizon; mid-based +1.5–3% is less than half the spread |
| 6 | Calibration by category × horizon (Le on Kalshi) | **Tested** | Slope 1.2 at 1w–1m; ≈ 1 at 3m+; YES premium about 4–5 pts at 3m+; Economics 1.3–1.6, Elections 1.4–1.6 |
| 7 | Newly listed markets | **Promising for makers** | Spread 10¢ at +1h vs 3¢ at +72h; slope 0.88; YES overpriced about 5 pts; Kalshi runs `new_event` LIP pools ($6.4M since June) |
| 8 | Trade size / hour / weekend (sports pre-game) | **Dead** | Maker return flat across sizes, hours and weekend; only the side matters |
| 9 | Ladder monotonicity / bracket sum-to-one | **Dead** | 0.14% of event-hours violate monotonicity net of fees (mostly < 1¢); sum of asks median 1.25 |
| 10 | Early-close look-ahead (method) | **Confirmed pitfall** | Anchoring on close_time inflates the 1h slope 1.18 → 1.26 (Elections 1h: 73) |
| 11 | Zero-fee long-dated series (fee_multiplier 0) | **Untested lead** | 14 series, e.g. KXTRUMPOUT, KXGREENLAND, KXBTCY/ETHY, KXGDPYEAR |
| 12 | Kalshi vs Polymarket non-sports; "by date" hazard decay | **Untested** | Not reached in the API budget |

## Facts verified

| Fact | Status | Source / evidence |
|---|---|---|
| Kalshi APY 3.50%, variable, on cash **and positions valued at last traded price**, daily accrual at 12am ET, paid monthly, US only, minimum balance up to $250, SSN needed above $10/yr | Verified (help page "updated yesterday"; launch 4.05% on 2024-10-10) | help.kalshi.com/en/articles/13823847-apy-on-kalshi |
| So the lock-up penalty on Kalshi is about 0 relative to cash (a position earns what the cash would have) | Inference from the rule | Gebele & Matthes only compare Kalshi qualitatively; no Kalshi numbers in their paper |
| LIP: per-second random snapshots; reference price = first bid level where cumulative size reaches target/5; bids qualify up to the target; score = size × 0.5^ticks; snapshot excluded if either side is below the target; paid if ≥ $1 | Verified | CFTC filing 2026-10-14 (effective 2026-10-28) |
| LIP since 2026-10-28: discount factor 0.5 everywhere, period 1–7 days, target 100–10,000, reward $10–$10,000 per business day per market; **program ends at the earlier of 2027-01-01** or termination | Verified (help page is stale and still shows the old ranges) | same filing; help page dated 2026-11-04 |
| `period_reward` units = **centi-cents** (÷10,000 for $) | Verified | docs.kalshi.com get-incentives; live check: 600000 = $60 |
| Program history: 382k liquidity programs from 2026-05-28 to now, 4,493 series, rewards ≈ $1.3M (Jun), $2.3M (Jul), $2.8M (Aug), $6.2M (Sep), $8.7M (Oct), $4.6M (Nov) | Measured | `lip_history.py` |
| Active today: 5,699 programs, 392 series, ≈ $110k/day; median $14.3/day per market; target 1,000 everywhere | Measured | `lip_snapshot.py` |
| Fees: taker ceil(0.07·C·p(1−p)); maker 0.0175 only on about 160 series (mostly sports, plus Fed, CPI, GDP, payrolls, Emmys, GPU, S&P/Nasdaq yearly, KXLLM1, gas); rounding accumulates per order. Multiplier 0.5 on MLB; **multiplier 0 (no fee) on 14 series** | Verified (API `/series`; docs fee_rounding) | the official PDF was rate-limited |
| Le (arXiv 2602.19520): trade-level logistic recalibration, horizon from close_time, 1mo+ bin (Kalshi): Politics 1.73, Sports 1.74, Crypto 1.36, Finance 1.20, Weather 1.37, Entertainment 0.96; **no returns or fees computed** | Verified | arXiv v2 |
| Bürgi, Deng & Whelan: makers −9.6%, takers −31.5% after fees (to Apr 2025); horizon only out to 10 days | Verified | karlwhelan.com/Papers/Kalshi.pdf |
| The public order book works unauthenticated; the unauthenticated IP budget is tight and shared (we saw constant 429s with three agents) | Verified | |
| Becker's full dataset (Kalshi + Polymarket) is free: about 36 GiB compressed, s3.jbecker.dev/data.tar.zst, likely to Nov 2025 | Found, not downloaded (too big for this PC) | github.com/jon-becker/prediction-market-analysis |

## Data and method

- **Universe.** The 466 largest series per category, about 30 per category, round-robin (Elections 73, Sports
  futures 73). That gives **518,578 settled binary markets** (153,976 events), 2024-01 to 2026-12. High-frequency
  series are capped at their latest 2,000–6,000 markets. The cap on series count came from the API budget; small
  series are under-represented.
- **Sample.** **6,769 markets / 2,152 events / 482 series**: up to 4 markets per event, at most 30 events per
  series, about 600 per category, long-lived events over-weighted.
  - Hourly candles cover the whole life of each market.
  - Trades (taker side) were fetched for 2,335 markets: **1.38M trades, 408M contracts**, newest first, capped at 5k
    per market. 4% of markets were truncated; orders before the oldest fetched trade are dropped.
- **Point-in-time anchor.**
  - `close_time` moves to the actual close when a market closes early. YES-resolved markets close early far more
    often (Politics 31% vs 5%, Entertainment 22% vs 6%, Science 19% vs 4%). So "h before close" leaks the outcome:
    this is the same trap as sports pitfall 1.
  - Horizons are therefore measured from the **ex-ante scheduled end**: `expected_expiration_time` (not updated on
    early close) minus the series' structural settlement buffer. The buffer is estimated from NO-resolved markets,
    which run to their deadline.
  - Quote = last hourly candle **ending** at or before t, age ≤ 2h (h < 1d) or ≤ 24h.
- **Pre-registration.** `research_notes/Deep dive/structure/00_preregistration.md`, written before any outcome was
  examined. It sets train = close < 2026, test = 2026. CIs are bootstraps over events.

## Results

### Test 1: calibration by horizon (all categories, ex-ante anchor)

`logit P(yes) = a + b·logit(mid)`. b > 1 means prices are too compressed toward 50%. CIs are bootstraps over
events; "Events" is the event count.

| Horizon | 1h | 6h | 1d | 3d | 1w | 2w | 1m | 3m | 6m | 12m |
|---|---|---|---|---|---|---|---|---|---|---|
| Slope b | 1.18 [1.07,1.33] | 1.07 [0.97,1.20] | 1.05 [0.96,1.14] | 1.11 [1.00,1.24] | **1.24 [1.09,1.42]** | **1.20 [1.03,1.36]** | **1.16 [1.05,1.32]** | 0.91 [0.75,1.10] | 0.99 [0.73,1.38] | 0.88 [0.54,1.41] |
| Intercept a | −0.11 | −0.09 | −0.20 | −0.18 | −0.24 | −0.13 | −0.28 | **−0.42** | **−0.35** | **−0.43** |
| Mean (outcome − mid) | −2.0 | −1.4 | −2.5 | −2.3 | −2.9 | −2.1 | −3.7 | **−4.1** | **−3.8** | **−5.3** pts |
| Events | 690 | 826 | 1029 | 810 | 577 | 573 | 427 | 213 | 131 | 49 |

- **Pattern.** Underconfidence peaks at 1–4 weeks. Beyond 3 months the slope is about 1. However **YES is
  systematically overpriced**, by about 4–5 points: the "nothing happens" premium.
- **Same in both periods.** 1w slope 1.23 in test vs 1.29 in train; 1m 1.12 vs 1.22.
- **By category:**
  - Economics: 1.3–1.66 from 1h to 2w, CIs above 1.
  - Elections: 1.36–1.59 from 1d to 1w.
  - Commodities at 1h: 1.5.
  - "Other" (Health/World/Companies): about 1.7.
  - Politics (≈ 1.0) and Sports futures (0.9–1.1) are **not** compressed. That contradicts Le's 1.73 / 1.74 for
    Kalshi and is consistent with our earlier sports finding.
  - Many category × long-horizon cells have too few events to say anything.
- **Close-anchored robustness** (the look-ahead version): 1h slope 1.26 instead of 1.18; Elections 1h 73 (absurd),
  Crypto 1h 17. Part of the published "near-close" calibration structure may be this artefact.

### Test 2: favourite or longshot side as a taker at the ask (held to settlement, taker fee)

| Horizon | Favourite at the ask | CI | At the mid | Spread | Days held | Longshot at the ask |
|---|---|---|---|---|---|---|
| 1h | −2.9% | [−4.7, −1.1] | +2.7% | 8.3¢ | 1.9 | −35% |
| 1d | −2.8% | [−4.2, −1.5] | +1.8% | 6.6¢ | 2.6 | −29% |
| 1w | −2.1% | [−4.2, 0.0] | +2.9% | 7.6¢ | 10 | −38% |
| 1m | −2.9% | [−5.5, −0.4] | +1.9% | 6.8¢ | 31 | −30% |
| 3m | −4.4% | [−8.7, −1.1] | −0.8% | 4.7¢ | 89 | −13% |
| 6m | −1.2% | [−6.3, +3.3] | +2.3% | 4.5¢ | 171 | −27% |

- **Carry.** Kalshi pays the same 3.5% on the position as on cash, so these figures are already excess returns.
  Annualised taker returns are all negative.
- **Mid vs ask.** At the mid, favourites are 2–3¢ cheap up to 1 month, but a taker pays half of a 5–8¢ spread plus
  the fee. **A long-dated favourite strategy exists only for makers.**
- **Extremes** (from the quote panel): sub-3¢ longshots at 1w, 1m and 6m won **0 of 262, 147 and 29**; 95–97¢
  favourites won 97.3% vs mid 95.9; 97–99¢ won 99.1% vs mid 98.0.

### Test 4: who makes money (population tape, maker side, held to settlement, maker fee per series)

| Maker price band | Maker return/$ (test) | CI | Train | Equal-weight events (test / train) | Taker return on the other side (test) |
|---|---|---|---|---|---|
| < 5¢ (maker holds the longshot) | −83% | [−95, −60] | −94% | −30% / −21% | +1.5% |
| 5–15¢ | −58% | [−86, −8] | −89% | −36% / −8% | +6% |
| 15–30¢ | −47% | [−66, −25] | −78% | −28% / −21% | +11% |
| 30–50¢ | −5% | [−17, +8] | −4% | −12% / −9% | +1% |
| 50–70¢ | **+13%** | [+2, +23] | +20% | +15% / +20% | −25% |
| 70–85¢ | **+15%** | [+9, +19] | +22% | +8% / +6% | −63% |
| 85–95¢ | **+8%** | [+6, +9] | +9% | +4% / +3% | −90% |
| 95¢+ | **+1.5%** | [+1.3, +1.8] | +2.0% | +1.1% / +1.3% | −99% |

- **Overall.** Maker +2.1% (test), +2.5% (train); taker −6.8% / −3.7%.
- **By category,** maker return per $:

  | Category | Maker return |
  |---|---|
  | Commodities | +10.6% |
  | Other | +6.3% |
  | Mentions | +3.8% |
  | Entertainment | +3.1% |
  | Sports futures | +3.1% |
  | Financials | +3.0% |
  | Crypto | +2.3% |
  | Elections | +2.2% |
  | Politics | +1.9% |
  | Economics | +0.8% |
  | Weather | −0.4% |
  | Science/Tech | −0.3% |

- **By horizon,** the favourite-side maker premium is largest far out:

  | Horizon | 50–70¢ | 70–85¢ | 85–95¢ | 95¢+ |
  |---|---|---|---|---|
  | 1–3 months | +32% | +21% | +9% | +2.0% |
  | 3 months+ | +32% | +23% | +9% | +2.0% |

  CIs exclude 0 in all of these cells. Long-dated favourite makers are paid for the YES premium of Test 1.
- **Size, hour, weekend: no clean pattern.** 1-lot takers are not easier counterparties (maker +2.2% vs +2.8–3.7%
  for 2–999 lots). Weekends are +2.7% vs +2.1%. 06–09 ET is the weakest hour (+1.2%).
- **Markouts** are small (−1 to +1¢ at 1h/1d/1w) except in Mentions (−6¢) and Weather (−2 to −3¢). Those are the
  two categories where resting liquidity is picked off fast. Caveat: markouts within an hour of close use post-close
  candles and are unreliable.

**Sports pre-game, on disk** (`sports_maker_cuts.py`, 7 US leagues, 2026 test):
- Maker return is flat by size (1-lot +1.7%, 1000+ +0.7%), by hour (−1.0% to +1.0%) and by weekend (+0.4% either
  way).
- Only the side matters: maker long a 30–50¢ underdog +6–7%; maker long a 50–70¢ favourite −6%. This is H14 again.
- So in sports the maker edge is on the **underdog**; outside sports it is on the **favourite / No**. The
  favourite-longshot bias runs the opposite way in sports game lines (H1b), and the screen's "sell longshots" idea
  is a non-sports idea.

### Test 3: maker simulation (resting one-contract orders, window min(h/2, 7d), held to settlement)

| Side | Horizon | Orders (events) | Fill opt / pes | Return opt | Return pes | Return if all filled | 2026 test opt / pes | 2024–25 train opt / pes |
|---|---|---|---|---|---|---|---|---|
| Favourite | 1d | 904 (628) | 58% / 45% | +0.9% | −0.4% | +4.7% | −0.2 / −1.6 | +4.7 / +3.7 |
| Favourite | **1w** | 396 (285) | 67% / 51% | **+6.0% [+1.5,+9.6]** | **+5.7% [+0.2,+11.2]** | +8.5% | **+9.3 / +10.1** | −1.4 / −3.8 |
| Favourite | 1m | 288 (209) | 69% / 57% | +3.5% [−0.8,+7.8] | +2.5% | +8.4% | +5.1 / +4.6 | +0.4 / −1.2 |
| Favourite | 3m | 110 (83) | 70% / 52% | +3.5% | +4.6% | +4.0% | +8.4 [+2.3,+14.4] / +9.4 | −1.7 / −0.9 |
| Favourite 95¢+ | 1d / 1w / 1m / 3m | 548 (371) | 46–90% / 25–59% | **+2.7% [+2.5,+2.9]** | **+2.7–3.0%** | +2.3–3.0% | – | – |
| Longshot | 1d / 1w / 1m / 3m | 1,689 | 61–74% | −4% to −43% | −42% to +5% | | | |

- **Adverse selection.** Return if every order had filled is +8.5% at 1w vs +5.7–6.0% on the fills we get: about
  3 points, similar to H14's 4 points.
- **The 95¢+ cell.** It wins every filled order. Holding periods are 2.6, 10, 29 and 85 days, so +2.7% per cycle is
  very large annualised (about 30–300%). But it is capped by how fast your capital gets filled, and it is
  short-volatility (one loss costs about 36 wins).
- **By category,** the favourite side is positive with CIs above 0 in:
  - Elections (1d, 1w);
  - Entertainment (1d);
  - Politics (1m, 3m);
  - Commodities (1w);
  - Mentions (1w);
  - Sports futures (1w).

  It is negative in Financials and Science/Tech (1d).
- **Against the pre-registered rule.** Requiring positive train *and* test, the 1w–3m favourite cells fail: the
  train sample is about one quarter of the size and sits near 0. **Status: promising, not proven.**

### LIP: reward vs adverse selection

**Live economics** (snapshot 2026-12-13 23:48 UTC; 400 books, best-paid market per event; `lip_econ.py`):
- A 1,000-contract bid at the reference price, sharing pro rata with all qualifying size, would get a median share
  of 15.7% (IQR 7–29%).
- That is $1.4/day per side on about $500 of collateral, a median **132%/yr gross** on collateral.
- Pooled over all 566 sides: $1,496/day on $287k of collateral.
- This is before fills and adverse selection, and it rests on one snapshot under a pro-rata assumption.

**Historical break-even** (`lip_backtest.py`):
- 678 program-markets in 146 series (top 150 by reward plus 100 random), 2,089 market-days, $73.7k of pools.
- Each hour, re-post 1,000 lots on both sides from the previous candle; fills from the tape (optimistic = at our
  price, pessimistic = through it); hold to settlement.

| Variant | Fills/day (opt / pes) | Fill P&L per $ filled (opt / pes) | Break-even share of the pool (opt / pes) | Program-markets with break-even ≤ 5% |
|---|---|---|---|---|
| At the touch, no cap | 916 / 317 | −5% / −13% | 59% / 52% | 42% |
| At the touch, stop a side after 1,000 filled | 295 / 141 | −10% / −20% | 30% / 32% | 40% |
| 1 tick behind, no cap | 316 / 204 | −11% / −17% | 43% / 44% | 68% |
| **1 tick behind, cap 1,000** | 140 / 103 | −18% / −23% | **28% / 28%** | 68% |
| 2 ticks behind, cap 1,000 | 103 / 85 | −21% / −26% | 25% / 28% | 75% |

- **Regime.** After the 2026-10-28 amendment, break-even shares are higher (34–42% in the capped variants) because
  pools per day fell.
- **Pooled, LIP quoting is a loss** at the shares we can realistically get (about 16% at the touch, about 8% one
  tick back). The fills are informed: per-$ losses deepen as quoting becomes more passive.
- **The edge is in selection.** Break-even share by category, capped at 1 tick behind (optimistic / pessimistic):

  | Category | Break-even share |
  |---|---|
  | Financials | 5% / 4% |
  | Climate | 6% / 9% |
  | Economics | 12% / 7% |
  | Science/Tech | 15% / 6% |
  | Entertainment | 19% / 14% |
  | Politics | 33% / 35% |
  | Elections | 38% / 33% |
  | Sports | 53% / 76% |
  | Mentions | 87% / 104% |

- **Series with essentially free reward** (≥ 4 events, fill P&L ≥ 0): AAA gas (state dailies and monthly), KXGPT,
  KXCPIYOY, KXCPICORE, KXVMA, KXRT, KXEOWEEK, KXHORMUZMAX, KXH200MS, KXKRCC, KXYTVIEWSHIGH, KXART, KXUST10AD.
- **Series to avoid:** KXTRUTHSOCIAL (fill losses 7× the pool), KXHORMUZWEEKLY and KXHORMUZPEAK, KXTRUMPNOMNUM,
  KXCPICOREYOY, KXAPRPOTUS, KXTRUMPAPPROVE, KXTOKENUSE, KXCHESSMATCH.
- **Join with today's books** (27 series overlap). 8 series have a historical break-even under half of today's
  achievable share: KXAAAGASM, KXGPT, KXLLM1, KXKRCC, KXCPIYOY, KXEOWEEK, KXTRUTHSOCIAL (borderline), KXHORMUZMAX.
  They would yield about **$160/day on about $8.5k of collateral** if today's competition held. That is conjecture
  on one snapshot.

### Other tests

- **New listings** (`new_listing.py`; quotes at open + 1h / 6h / 24h / 72h):

  | Age since listing | Median spread | Slope | YES over/under-pricing |
  |---|---|---|---|
  | +1h | 10¢ | 0.88 [0.83, 0.96] | −4.9 pts |
  | +6h | 5¢ | 0.97 | −2.5 pts |
  | +72h | 3¢ | 1.02 | −4.3 pts |

  - Fresh markets are wide and slightly overconfident.
  - Kalshi pays `new_event` LIP pools: 82k programs, $6.4M since June.
  - Natural fit: quote new events with No-leaning skew.
- **Ladders and brackets** (`ladders.py`; 100 events, 1,234 markets, hourly):
  - Threshold ladders are crossed net of taker fees in 0.14% of event-hours, mostly by under 1¢. The exception is
    an in-play NFL quarter spread (11¢, stale).
  - Brackets: sum of asks median 1.25, sum of bids median 0.96. Buy-all is profitable in 0.02% of hours, sell-all
    in 0.6%, by under 2.4¢.
  - Consistency is enforced; the overround is the makers' spread.

## Full idea list (ranked by expected value for us)

1. **LIP harvesting, selective:**
   - quote both sides 1 tick behind the touch;
   - cap inventory per side;
   - stay only in series whose historical break-even share is ≤ 5–10%;
   - pull quotes ahead of scheduled releases.

   Promising; forward test.
2. **Long-dated favourite / No maker** (1w–3m, non-sports, avoid Science/Tech and Weather). Promising.
3. **95¢+ resting bids** ("sell lottery tickets") with event-diversification limits. Promising.
4. **New-event quoting** (wide spreads, overconfidence, `new_event` LIP pools). Promising, untested as a strategy.
5. Equal-weighted maker premium by category (Commodities, Mentions and Entertainment highest). Tested, input to 1–3.
6. YES premium at 3m+ (intercept −0.4): skew long-dated quotes toward No. Tested.
7. Economics and Elections compression (slope 1.3–1.6 at ≤ 2w): skew quotes toward the favourite. Tested.
8. Zero-fee long-dated series (multiplier 0): taker favourites pay only the spread. Untested lead.
9. Program-schedule prediction: weekly LIP renewals, being first in new pools. Idea.
10. LIP target-size gaming: a market where we are the only two-sided quoter at target size pays us alone, because
    snapshots count only when both sides meet the target. Idea; needs the book logger.
11. Interest on last traded price: positions marked above fair value earn more interest. Tiny.
12. Fee rounding per order: 1-lot takers at extremes overpay, so makers at extremes on no-maker-fee series collect
    it. Consistent with the 95¢+ result.
13. Long-dated sports futures as a maker (slope ≈ 1; maker +3.1%). Weak.
14. Weekend quoting (+2.7% vs +2.1%). Weak.
15. 1-lot taker flow as a better counterparty: rejected (+2.2%, not better).
16. Hour-of-day flow: rejected (flat, 06–09 ET weakest).
17. Sports trade size / hour / weekend: rejected.
18. "By date X" hazard decay: untested. Needs title parsing; the early-close anchor is a prerequisite and now exists.
19. Settlement-day stale quotes: not separable with hourly candles; the 1h slope 1.18 hints at residual
    underconfidence.
20. Event-level vs contract-level FLB: equal-weighting events preserves the sign. Tested.
21. Time variation: the maker premium is present in both 2024–25 and 2026 in the population. The simulation's
    favourite edge is 2026-only.
22. Long-dated taker favourites: dead.
23. Ladder monotonicity: dead.
24. Bracket sum-to-one: dead.
25. Kalshi vs Polymarket on non-sports: untested (H13 found sports identical).
26. Combo/MVE legs vs singles: out of scope (RFQ, professionals).
27. Becker's 36 GiB archive for a full-population maker map before Nov 2025: possible, too heavy for this PC.
28. Weather and Mentions maker: avoid. Negative markouts (−2 to −6¢) and high LIP break-even.

## Plan: live trading and further tests

**1. Log now (the LIP may end 2027-01-01, so the window is short):**
- Run `models/structure/lip_snapshot.py --max-books 400` every 30 minutes; one run takes about 7 minutes at
  1 req/s. It records programs, full books of incentivised markets and the achievable-share inputs.
- After 1–2 weeks, `lip_econ.py` on every snapshot gives the time-averaged competing score per series.
- Watch the CFTC filings for an LIP extension past 2027-01-01.

**2. Paper-quote LIP** in the low-toxicity list:
- Series: AAA gas, CPI/CPIYOY/CPICORE, KXGPT, KXLLM1, KXRT, KXVMA, KXEOWEEK, KXHORMUZMAX, Financials weeklies.
- 1,000 lots each side, 1 tick behind the touch.
- Stop a side once 1,000 are filled; cancel 30 minutes before scheduled releases.
- Measure: realised share from Kalshi's daily reward report, fills, markouts.
- Expected: $50–300/day at $10–40k of collateral if shares hold, minus a fill cost of about 5–20% of the pool.

**3. Favourite / No maker book:**
- Rest bids on the favourite side (and on 95¢+ No) in non-sports markets 1 week to 3 months from the scheduled end.
- Exclude Science/Tech leaderboards, Weather, Mentions and in-play sports.
- Per-event exposure ≤ 2% of capital.
- Expected per-fill edge: +3–6% at 1w–1m, +2.7% at 95¢+ (2026 estimates). Validate on a fresh forward month
  before scaling.
- Capacity is set by capital and fill speed, not by market volume: the 95¢+ maker band alone was 174M contracts in
  our sample.

**4. Further tests:**
- **Bigger train sample.** The 2024–25 sample is small, which is why the simulation fails the "both periods" rule.
  Extend the universe beyond the top 30 series per category (about 2 hours of API time when the IP is not shared).
- **Hazard decay** in "by date" series.
- **Zero-fee long-dated series** as a taker.
- **Polymarket comparison** on a few dozen matched non-sports events.

## Scripts and outputs

| Step | Script | Output |
|---|---|---|
| Series and market universe | `models/structure/universe.py` | `data/structure/series.parquet`, `markets/*.parquet` |
| Stratified sample, ladders | `models/structure/sample.py` | `data/structure/sample.parquet`, `universe.parquet`, `ladders.parquet` |
| Candles and trades | `models/structure/fetch.py` | `data/structure/candles60/`, `trades/`, `trades_meta.csv` |
| Tests 1–2 | `models/structure/calib.py [--anchor close]` | `analysis/output/structure_calib_*.csv/.log`, `structure_fav_*.csv`, `data/structure/quotes.parquet` |
| Tests 3–4 | `models/structure/maker.py` | `analysis/output/structure_pop_*.csv`, `structure_sim_*.csv`, `structure_maker.log` |
| Sports cuts | `models/structure/sports_maker_cuts.py` | `analysis/output/structure_sports_maker_cuts.csv/.log` |
| LIP snapshot logger | `models/structure/lip_snapshot.py` | `data/structure/lip/{programs,books,summary}_<ts>.parquet` |
| LIP history | `models/structure/lip_history.py` | `data/structure/lip/history.parquet` |
| LIP economics | `models/structure/lip_econ.py` | `analysis/output/structure_lip_econ.csv` |
| LIP backtest | `models/structure/lip_backtest.py prepare / simulate --offset --cap` | `analysis/output/structure_lip_backtest_off*_cap*.csv` |
| Ladders | `models/structure/ladders.py` | `analysis/output/structure_ladders.csv` |
| New listings | `models/structure/new_listing.py` | `analysis/output/structure_new_listing.csv` |

## Caveats

- **Sample selection.**
  - Lifetime volume ≥ 100 contracts is a mild post-hoc filter.
  - Coverage is the top ~30 series per category, with high-frequency series truncated.
  - The train (2024–25) sample is about one quarter the size of test.
- **Contract weighting.** Population returns are contract-weighted; equal-event weights are shown and keep the
  signs.
- **Hourly candles** cannot see sub-hour queue dynamics. The fill rules bracket the truth (H14). No partial fills or
  queue position; one-contract orders.
- **LIP economics** rest on one book snapshot and a pro-rata scoring assumption. Reward accrual during periods when
  the target is not met is ignored (88% of sampled markets met it at the snapshot).
- **Fees** use each series' *current* fee_type, so historical fee changes are not modelled.
- **Tail risk.** The 95¢+ and favourite strategies are short-volatility. 37 losses in 1,366 quotes in the 95–97¢
  band. Correlated events (one political shock) can hit many positions at once.
