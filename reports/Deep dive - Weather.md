# Deep dive: weather and climate markets (Kalshi, with a Polymarket basis check)

Date: 2026-12-13. Research only: public, unauthenticated data, no orders. Code is in `models/weather/`, data in
`data/weather/` (git-ignored), and notes in `research_notes/Deep dive/weather/` (`00_preregistration.md` and
`01_working_notes.md`).

## 1. Executive summary

**Verdict: none of the edges we tested survives at realistic fills.**
- The daily temperature ladders are efficient against everything a free-data trader can build:
  - NBM/MOS statistics;
  - a METAR nowcast;
  - NBM run timing;
  - the Polymarket price on the same station;
  - passive market making on the liquid cities.
- The settlement mechanics are well defined, and **the TWC switch changed nothing**: the number paid is still
  the NWS CLI value.
- The one exploratory pattern, late-day longshots, failed its pre-registered holdout on AUS (section 5.6).
- Two small, mechanical effects remain:
  - the trading window around the preliminary CLI report;
  - the DST post-close hour of the low ladders.
- These are worth forward logging, not capital.

| # | Idea | Status | Key number (test period, 95% CI clustered by event) |
|---|---|---|---|
| 1 | CLI vs TWC settlement offset after 2026-08-14 | **Dead** (fact verified) | Kalshi value ≠ CLI on 0.07% of TWC-era events (2/5,711); TWC labels 995/1,018 station-days "cli" |
| 2 | NBM-based distribution vs the market (D-1 and morning) | **Dead** | Log loss D-1 16h: mid 0.357 vs model 0.454 (1,068 brackets, 223 events); taker rule −32% at T2, CI below 0 |
| 3 | NBM text run → price lag | **Dead** | Mid response to the NBM probability change: slope +0.02 [−0.005, +0.05] before release, ≈0 after |
| 4 | Maker quoting on NY/CHI/MIA, and AUS as a mid-tier check (H14 method) | **Dead** | Pessimistic fills −1.11¢ per contract [−1.48, −0.80] (AUS −0.91¢ [−1.45, −0.35]); optimistic −0.20¢ [−0.41, −0.03] |
| 5 | Ladder arbitrage (Σbids > 1, Σasks < 1) | **Dead** | Σasks mean 1.086; Σbids > 1 in 8% of 1-min ladders but by 1–3¢, below two taker fees |
| 6 | Kalshi vs Polymarket basis (different definition, same station) | **Dead** | AUS/LAX/MIA, 101 events: Kalshi mid beats the Polymarket-implied fair value in every hour block; taker +1.19¢ [−1.54, +3.44] |
| 7 | Reverse basis (trade Polymarket using Kalshi) | **Dead** | Polymarket ll 0.02–0.15 vs Kalshi-implied 0.16–0.19; trade P&L −3.0¢ at edge ≥ 5¢ |
| 8 | Late-day longshots underpriced (after 16 LST, mid 2–10¢) | **Dead (failed holdout)** | Exploratory 15.5% realised vs 3.4% mid on 4 cities; pre-registered holdout AUS: 0/18 hit, −6.9¢ [−8.0, −5.7] |
| 9 | Buy the preliminary-CLI bracket after the ~17:30 ET partial report | **Promising, tiny n** | Ask < 1 two minutes after issue: n=12, +8.8¢ [+2.2, +20.7] per contract |
| 10 | DST post-close hour (lows settle on 01:00–00:59 local) | **Fact verified, market test pending** | About 9% of DST days set the LST-day low after trading closes (NYC 11%, MDW 13%) |
| 11 | Favourite-longshot bias, pre-day | **Weak** | Platt slope 1.21 [1.03, 1.44] in test (mids too flat), but NO on 7–15¢ is only +3.6%, CI includes 0 |
| 12 | Thin-city maker (KXHIGHT* cities) | **Untested** (data throttled) | Command given in section 8 |

Ideas 13–30 are ranked in section 3.

**Why it is efficient.** Volume runs at about 1.26M contracts a day across the daily temperature series:
185k per event for NYC, 181k for LAX and 105k for MIA. The 1–2¢ spreads on the main cities are set by
participants who clearly run better nowcasts than NBM text plus hourly METARs:
- ensembles;
- HRRR;
- 1-minute or 5-minute ASOS data.

The market is sharper than our model at every decision time with enough sample. It also already sits at 0.98
on the preliminary-CLI bracket when that report is issued.

## 2. Settlement forensics (verified)

| Item | Finding | Evidence |
|---|---|---|
| Source of the number | NWS CLI daily climate report max/min at the named station, before and after 2026-08-14 | 15,271 events matched to IEM CLI: mismatch 0.13% (NWS era: 8 highs, 4 lows), 0.07% (TWC era: 2 of 2,856 highs, 0 of 2,855 lows) |
| TWC switch | weather.com/kalshi republishes the CLI; source label "cli" on 995/1,018 station-days (23 missing labels) | `twc_portal.py history` (JSON endpoints `/kalshi/api/climate/primary[/history]`) |
| Day window | CLI day = midnight–midnight **local standard time**; in DST it is 01:00–00:59 local clock. Trading closes 23:59 local clock | CLI texts; `lst_window_days.parquet` |
| Rounding | Whole °F as the CLI prints it (from ASOS 1-/5-minute data, not hourly METAR) | Kalshi high ≥ max of hourly METAR T-groups + 1 °F on 50–66% of days (NYC 55%, MIA 66%, AUS 63%, MDW 50%) |
| Timeline (ET, p10/p50/p90) | Preliminary CLI "as of 4/5 PM" 08.8/17.5/20.7 h; full CLI 01.6/02.9/04.5 h; TWC finalized 07/08/10 h; Kalshi settles about 08:10 | 1,018 TWC station-days; settlement lag median 7.5 h (NWS era) vs 8.2 h (TWC era) after midnight ET |
| Preliminary vs final | High: prelim = final 93.5%, final higher 6.0% (8% for "as of 4 PM", 2% for "as of 5 PM"). Low: prelim = final 82.1%, final lower 17.4% | 831 afternoon partial reports |
| Late corrections | 19 reports after finalization differed from the official value and **were ignored**. KXHIGHMIA-26AUG29 paid 90 though the later CLI said 85 | TWC history "afterFinal" versions |
| Exchange discretion | KXHIGHTHOU-26DEC04 settled 86 eight days late while CLI/TWC said 88 | Kalshi `expiration_value` |
| Missing data | No missing-CLI settlements in the sample; the rules defer to the source and exchange discretion | Rules text |
| Fees | All weather series are `fee_type=quadratic` with multiplier 1: taker fee ceil(0.07·C·p·(1−p)), **no maker fee** | `series_climate.json` (624 series) |
| Liquidity incentives | Weather LIPs exist only on rain/snow specials (e.g. KXRAINCHRISTMAS, KXSNOWNYE), none on daily high/low | `incentive_programs_active.json` |

**Implications:**
- Settlement-offset trades are dead: the TWC number and the CLI agree.
- The operational risks are rare, unhedgeable discretionary settlements (2 in 5,711 events). Ignored
  corrections cut both ways.
- The "final" value is known about 5 hours before Kalshi settles, but trading is already closed, so this
  is not tradeable.

## 3. Ideas, ranked (30)

Ranked by expected value × probability it is real, after testing.

| Rank | Idea | Verdict | Note |
|---|---|---|---|
| 1 | Preliminary-CLI window (buy the bracket the partial report implies, high ladders) | Promising, n=12 | Needs a live poller of the NWS CLI product (api.weather.gov) to react within seconds; edge exists only in the first minutes |
| 2 | DST low-ladder post-close hour (H-W5) | Untested on prices | About 9% of DST days have the low set 00:00–00:59 local next day. If the market at 23:00 prices only the clock day, the lowest brackets are underpriced. Next window: Mar–Nov 2027 |
| 3 | Thin-city maker (TTN, EWR, OKC, SDF…) with no maker fee | Untested | Wider spreads, less informed flow, zero maker fee. Liquid-city result (−1.1¢) is the prior |
| 4 | Nearby-station lead-lag (EWR/TTN/PHL vs NYC; MDW vs ORD) | Untested | Thin ladders may lag liquid neighbours; needs 1-min candles for both |
| 5 | Rain/snow specials with LIP rewards | Untested | Maker rewards exist; economics depend on reward pool vs adverse selection |
| 6 | Low ladders vs prelim CLI (final lower than prelim 17% of the time) | Untested | Market should price the overnight drop; test with `cli_partial_event.py` on KXLOWT* |
| 7 | Favourite-longshot bias pre-day (Platt 1.21) | Weak | Direction is "mids too flat" in 2026 but not in 2025 (0.98); not a stable bias |
| 8 | Hourly temperature markets (KXTEMP*H) | Untested | Settled on a single METAR; the T-group nowcast is nearly deterministic near expiry, but liquidity is low |
| 9 | Monthly rain/snow totals | Untested | Model = climatology + QPF; markets thin |
| 10 | Hurricane landfall/count markets | Untested | Seasonal; NHC cone products are free; few markets |
| 11 | Degree-day markets | Untested | TWC exposes `/api/climate/degree-days`; low volume |
| 12 | Late-day longshots (H-W6) | Dead | Failed pre-registered holdout on AUS (0/18, −6.9¢) |
| 13 | Ladder overround / arbitrage | Dead | Σasks 1.086 |
| 14 | Cross-venue basis Kalshi ← Polymarket | Dead | Kalshi already prices the definition difference |
| 15 | Reverse basis Polymarket ← Kalshi | Dead | Polymarket sharper on its own definition |
| 16 | NBM run-update lag | Dead | No response, no lag to harvest |
| 17 | NBM/EMOS distribution vs mid | Dead | Much worse than the mid |
| 18 | METAR nowcast (GBM on running max) vs mid | Dead | Worse than the mid at all hours with n>50; tail miscalibration (p<2% brackets hit 11%) |
| 19 | Blend mid + model | Dead | Fitted on 2025, worse than the mid in 2026 |
| 20 | Liquid-city maker | Dead | −1.11¢ pessimistic |
| 21 | Maker offering cheap YES (<10¢) | Inconclusive | +0.73¢ [−0.97, +2.19] |
| 22 | Settlement offset CLI vs TWC | Dead | 0.07% mismatches, idiosyncratic |
| 23 | Late corrections / CCA reports | Dead | Ignored after finalization; not predictable |
| 24 | Trade between final CLI (03 ET) and settlement (08 ET) | Dead | Trading closed at 23:59 local |
| 25 | Missing-data / sensor-outage days | Untested, rare | None found in sample; event-driven only |
| 26 | Time-of-day calibration (midday longshots overpriced) | Exploratory | Midday 2–10¢ brackets settle below mid; small, not tested on holdout |
| 27 | Weekend/holiday liquidity | Untested | Possible wider spreads; no edge mechanism |
| 28 | Climate long-dated markets (hottest year, sea ice) | Untested | Low volume, long capital lock-up |
| 29 | 1-minute ASOS (IEM asos1min) as a faster nowcast | Untested | IEM 1-min archive is delayed; real-time 1-min needs paid feeds; mechanism behind CLI > hourly METAR |
| 30 | Settlement-time trades on later-ignored corrections | Dead | Exchange settles on the TWC final |

## 4. Data and methods

**Kalshi data**
- Market metadata and `expiration_value` for all daily/hourly temperature series (`kalshi_meta.py`).
- Hourly candles: historical tier, 2025–Oct 2026, sampled.
- 1-minute candles: live tier, Oct 15–Dec 12 2026. Fetched with `kalshi_prices.py`, chunked under the
  5,000-candle event cap.
- Heavy 429 throttling on the shared IP limited the coverage.

**Forecast and observation data**
- IEM CLI for 25 stations (2024–26).
- NBM text (NBS: TXN and its spread XND), Dec 2024–Dec 2026.
- ASOS/METAR with T-groups, 2025–26.

**Other sources**
- TWC portal history: 1,018 station-days, every 3rd day since Aug 14.
- Polymarket gamma metadata and 10-minute prices: 8 cities, Oct 1–Dec 12 2026. Polymarket does not retain
  history before about Oct 10.

**Pre-registration and split**
- Written before any test: `00_preregistration.md`, with an addendum that pre-registered H-W6 and H-W7.
- Train = 2025 event dates; test = 2026.
- Decision times are fixed in local standard time:
  - D-1 16h;
  - 07, 11, 14 and 17h;
  - an hourly grid after 13h.
- Information sets:
  - NBM runs with runtime + 2 h ≤ t;
  - METAR observations ≤ t − 10 min.
- Mid = (bid + ask)/2, counted only when the book is two-sided with spread ≤ 20¢.

**Models**
1. Adaptive bias-corrected NBM, used before the day starts:
   - EWMA bias and variance with a 2-day known lag;
   - half-life and scale fitted on 2025;
   - D-1 high MAE 1.1–2.2 °F; 80% intervals cover 81–86%.
   - EMOS overfit and was dropped.
2. Gradient-boosted classifier, used for intraday nowcasts:
   - target: increment of the final value over the running METAR max/min;
   - pooled over stations, GroupKFold by date.
3. Censored parametric model, final = max(L, R).
4. Intraday probability = the average of models 2 and 3.

**Maker simulation (H14 method)**
- Quotes improve the touch by 1¢ when the spread is at least 2¢, otherwise join it. Orders rest until close.
- Fills:
  - optimistic: a trade at our price;
  - pessimistic: a trade through our price by 1¢.
- Also reported: markout at 60 minutes, P&L at settlement, and a bootstrap clustered by event.

## 5. Results

### 5.1 Model vs market (H-W3), test 2026, main 7 series and the live tier

| Decision time | Brackets | Events | Log loss mid | Log loss model | Brier mid | Brier model |
|---|---|---|---|---|---|---|
| D-1 16h | 1,068 | 223 | **0.357** | 0.454 | **0.116** | 0.147 |
| D 07h | 882 | 223 | **0.377** | 0.518 | **0.124** | 0.171 |
| D 11h | 723 | 221 | **0.402** | 0.579 | **0.130** | 0.190 |
| D 13h | 488 | 201 | **0.334** | 0.652 | **0.103** | 0.224 |
| D 14h | 386 | 177 | **0.269** | 0.544 | **0.082** | 0.179 |
| D 16h | 118 | 62 | **0.254** | 0.542 | **0.071** | 0.184 |
| D 17h | 48 | 24 | 0.624 | **0.514** | 0.167 | 0.172 |
| D 20–23h | 27–33 | 14–17 | **0.29–0.47** | 0.33–0.48 | **0.07–0.14** | 0.09–0.15 |

**Supporting results**
- Taker rule (model − ask ≥ 5¢ + fee) in test: −32% per $ at T2, CI excluding 0. Every decision time is
  negative.
- The blend (logit mid + logit model, fitted on 2025) is worse than the mid alone in 2026.

**Caveat.** The intraday nowcast is miscalibrated in its tails: model p < 2% brackets settled YES 11% of the
time, at 11–14h. The likely cause is the gap between the CLI value (1-min/5-min ASOS) and the hourly METAR
running max (section 2). This makes the intraday verdict "our free nowcast loses", not "no nowcast can win".
The pre-day verdict is robust.

### 5.2 NBM update lag

- Sample: 1,117 run-bracket pairs.
- Regression: change in mid on the change in NBM bracket probability, in windows around release
  (runtime + 75 min).
  - Pre-release (−120 to −5 min): slope +0.022 [−0.005, +0.052].
  - Post-release windows: ≈ 0.
- The market neither front-runs nor follows NBM text. Pricing is driven by other inputs, such as ensembles
  and higher-resolution models.

### 5.3 Calibration, favourite-longshot bias, overround (H-W2)

**Calibration**
- Pre-day Platt slope: 0.98 in train (2025), 1.21 [1.03, 1.44] in test (2026). Midday test slope:
  1.14 [0.95, 1.43].
- NO on 7–15¢ brackets: +3.6% per $, not significant. There is no stable longshot bias.

**Ladder sums**
- Σasks: mean 1.086.
- Σbids > 1: in 8% of ladders on 1-minute data (16% on hourly candles), by 1–3¢. Two taker fees eat this.

**Spreads and depth**
- Main cities: 1–2¢ at the touch on most brackets.
- Brackets under 5¢ sit at 1¢ bids, with the offer at 2–3¢.

### 5.4 Maker simulation (H14), live tier Oct 15–Dec 12, KXHIGHNY/CHI/MIA, 5,634 orders

| Fill model | P&L per filled contract | 95% CI | Markout at 60 min |
|---|---|---|---|
| Pessimistic (traded through) | −1.11¢ | [−1.48, −0.80] | −1.04¢ |
| Optimistic (traded at) | −0.20¢ | [−0.41, −0.03] | n/a |
| Pessimistic, offering YES on brackets < 10¢ | +0.73¢ | [−0.97, +2.19] | n/a |

AUS, the mid-tier check (2,074 orders, 58 events): pessimistic −0.91¢ [−1.45, −0.35] with 83% fills;
optimistic −0.21¢ [−0.62, +0.14].

There is no maker fee, but adverse selection is about 1¢ per fill. That is the cost of trading against
better-informed nowcasters.

### 5.5 Cross-venue basis (H-W7)

**Setup**
- Polymarket's own value is the max of routine hourly METAR T-groups on the local clock day.
- The Kalshi CLI high is ≥ 1 °F above that value on 50–66% of days (mean +0.56 to +0.81 °F). The Polymarket
  low is above the CLI low by +0.46 to +0.94 °F.
- The transition P(K − M = j) is estimated on 2025. It maps each venue's ladder into the other's.

**Results: AUS, LAX and MIA (the same stations on both venues), 101 events, 8,539 bracket-hours**
- Kalshi mid log loss 0.30–0.40 beats the Polymarket-implied fair value (0.36–0.56) in every block.
- The Polymarket-implied value beats naive label matching before noon.
- Taker at the Kalshi touch when edge ≥ 5¢: +1.19¢ [−1.54, +3.44] (n=464). At ≥ 8¢: +1.12¢ [−2.39, +4.24].
  At ≥ 12¢: +0.97¢ [−3.91, +5.58].
- On the first 27 events (MIA/LAX), the same test gave +0.35¢ [−5.9, +6.6].
- Reverse direction (MIA/LAX, 27 events): Polymarket log loss 0.02–0.15 vs the Kalshi-implied value 0.16–0.19. Trading Polymarket
  toward the Kalshi-implied value: −3.0¢ at ≥ 5¢, +1.2¢ at ≥ 10¢ (n=820, no CI, mixed sign).
- Verdict: **dead**. Each venue prices its own definition better than the other venue's price does.

### 5.6 Late-day longshots (H-W6, pre-registered holdout)

The rule was pre-registered in the `00_preregistration.md` addendum before any holdout data was seen:
- for each bracket, take the first two-sided snapshot (30-minute grid, 16:00–23:30 LST) with mid in (2¢, 10¢];
- buy YES at the ask and hold to settlement, paying the taker fee;
- success = mean P&L > 0 with a 95% CI excluding 0.

| Sample | Brackets | Events | Mean mid | Realised YES | P&L per contract | 95% CI |
|---|---|---|---|---|---|---|
| Exploratory: NY/CHI/MIA/LAX, 16–19 LST, mid 2–5¢ (all snapshots) | 58 | 31 | 3.4% | 15.5% | n/a | n/a |
| **Holdout: KXHIGHAUS (only holdout series downloaded in time)** | 18 | 58 events in sample | 5.2% | **0.0%** | **−6.87¢** | [−7.99, −5.69] |

- On AUS, 16–19 LST, every bracket priced 0–10¢ (41 snapshots) settled NO.
- **H-W6 fails on the first holdout series. Verdict: dead.** The exploratory result was noise from a few
  events.
- The mirror trade (NO at the bid on 0–10¢, n=26) made +2.8¢. Its CI is degenerate: no YES outcomes at all.
  It is not evidence of an edge, because one YES hit wipes out about 20 contracts of profit.
- The remaining holdout series (DEN, PHIL, ATL, HOU, SEA, SFO and the lows) were still downloading under 429
  throttling. The command is in section 8.

### 5.7 Preliminary-CLI event study

- Sample: 77 high-ladder events with a partial ("as of 4/5 PM") CLI.
- The mid of the bracket the preliminary report implies is already **0.98** at issuance (median). Only 12
  brackets still offered below $1 two minutes after issue.
- Buying those at the ask: +8.8¢ per contract [+2.2, +20.7].
- This is tiny in size and n, and needs second-level reaction:
  - poll `api.weather.gov/products/types/CLI/locations/<WFO>`;
  - parse the max;
  - lift remaining offers on the implied bracket.
- The preliminary report can still be beaten later the same evening (6% of highs). So this is not riskless;
  the expected P&L above already includes those cases.

### 5.8 Capacity

Contracts traded per event, Oct 15–Dec 12 2026:

| Series | Contracts per event |
|---|---|
| KXHIGHNY | 185k |
| KXHIGHLAX | 181k |
| KXHIGHMIA | 105k |
| KXHIGHCHI | 65k |
| KXHIGHTSFO | 58k |
| KXHIGHAUS | 53k |
| KXHIGHDEN | 45k |
| KXHIGHPHIL | 43k |
| Thinnest, e.g. KXHIGHTTTN | about 3k |

All daily temperature series together trade about 1.26M contracts a day. Any surviving niche edge is capped
by the depth at the touch on cheap brackets: a few hundred contracts per event, i.e. **tens of dollars per
day**.

## 6. Fact verification

| Claim (from the alpha scan or common lore) | Status |
|---|---|
| Kalshi moved weather settlement from NWS CLI to The Weather Company around 2026-08-14 | **True in form, irrelevant in substance**: TWC publishes the CLI value; mismatches 0.07% |
| The CLI day is in local standard time | **True**; in DST the window is 01:00–00:59 local clock, while trading closes at 23:59 |
| Polymarket uses the same stations | **Partly**: same for MIA, AUS, LAX, DEN, ATL, HOU, SEA, SFO; different for NYC (KLGA vs Central Park), Chicago (KORD vs KMDW), Dallas (KDAL vs DFW) |
| Polymarket settles on the same number | **False**: it uses the max of hourly METAR (°C→°F), which is lower than the CLI high on 50–66% of days |
| Weather series charge maker fees | **False**: all are quadratic taker-only |
| Weather markets lag NBM updates | **False** in 2026 data |
| Daily temperature markets are thin | **False** for the top 8 cities (40k–185k contracts per event) |

## 7. Live plan (if anything is pursued)

The only candidate for small live capital is the preliminary-CLI window. It does not justify more than about $100/day of risk until forward logs confirm them.

**Loggers to run (scripts written and run once):**
- `models/weather/twc_portal.py snapshot`:
  - run every 15 min, 16:00–10:00 ET;
  - records the preliminary/official values and timestamps per station;
  - proven on 2026-12-13: 49 preliminary values saved.
- Kalshi order books for the daily ladders, every 1 min from 15:00 local to close. This needs a small
  public-orderbook logger, not yet written: `GET /markets/{ticker}/orderbook`, at ≤ 2 req/s. It feeds the
  thin-city maker and DST tests with real depth.
- NWS CLI product poller (api.weather.gov), every 30 s from 16:00 to 19:00 ET, to time-stamp the preliminary
  CLI to the second.

**What to measure:**
- realised fill rate at the touch on 2–10¢ brackets after 16 LST;
- seconds between CLI issue and the first lift;
- depth left at the ask.

**Expected edge of the preliminary-CLI window:** about 9¢ on the handful of contracts still offered, which is
about $5–30/day across cities. Not a business on its own.

## 8. Untested, with exact commands

All are run from the repo root with `.venv/Scripts/python -W ignore`. Kalshi was throttling the shared IP
throughout.

| Test | Command |
|---|---|
| Finish the live 1-min candles (remaining series) | `models/weather/kalshi_prices.py candles KXHIGHDEN KXHIGHPHIL KXHIGHTATL KXHIGHTHOU KXHIGHTSEA KXHIGHTSFO KXLOWTNYC KXLOWTCHI KXLOWTMIA KXLOWTLAX KXLOWTAUS KXLOWTDEN KXLOWTPHIL KXHIGHTBOS KXHIGHTDAL KXHIGHTDC KXHIGHTPHX KXHIGHTMIN KXHIGHTLV KXHIGHTOKC KXHIGHTNOLA KXHIGHTSATX KXHIGHTSDF KXHIGHTSAN KXHIGHTEWR KXHIGHTTTN --since 2026-10-15 --period 1 --rate 2` |
| H-W6 on the remaining holdout series (for completeness) | `models/weather/late_calib.py --series KXHIGHDEN KXHIGHPHIL KXHIGHTATL KXHIGHTHOU KXHIGHTSEA KXHIGHTSFO` (then the KXLOWT* list) |
| Thin-city maker | `models/weather/maker_sim.py --series KXHIGHTTTN KXHIGHTEWR KXHIGHTOKC KXHIGHTSDF KXHIGHTSAN --tag thin` |
| H-W5, DST post-close low hour | Run `models/weather/kalshi_prices.py candles KXLOWTNYC KXLOWTCHI KXLOWTPHIL KXLOWTDEN KXLOWTAUS KXLOWTMIA KXLOWTLAX --since 2026-03-09 --until 2026-10-13 --period 1 --rate 1 --dates-file data/weather/lst_fetch_dates.parquet --last-hours 5 --subdir candles1_late`, then `models/weather/lst_test.py` |
| Preliminary-CLI event study on lows and all cities | `models/weather/cli_partial_event.py` (after the candles finish) |
| Basis on DEN/ATL/HOU/SEA/SFO | `models/weather/basis_market.py` and `basis_market.py reverse` |
| Hourly, rain/snow, hurricane, degree-day markets | Not started |
