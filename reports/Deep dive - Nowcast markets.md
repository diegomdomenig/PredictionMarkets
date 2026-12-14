# Deep dive: partially-observed settlement ("nowcast") markets

Area: markets that settle on a public number which builds up in public while the contract trades: post counts,
month-to-date card spend, daily price averages, review scores, executive-order counts. The thesis tested here is
that a nowcast of the final value, built from the running value, beats the market.

Date of the work: 2026-12-13. Research only: no authenticated calls, no orders, nothing scheduled.
Code is in `models/nowcast/`, data in `data/nowcast/` (git-ignored). The tests were pre-registered before any price
was loaded, in `research_notes/Deep dive/nowcast/preregistration.md`. Deviations from that plan are marked.

Units: Kalshi `volume` is in contracts. One contract pays $1, so contracts are an upper bound on notional dollars.
"ret/$" means P&L divided by capital at risk. CIs are 95% event-clustered bootstrap intervals.

---

## 1. Executive summary

**Main finding.** Most of these markets are already nowcast by their traders. In five of the seven families tested,
the market is as good as or better than a running-count or MTD model. That holds for Polymarket Elon tweets, AAA
gas, executive orders, Carbon Arc, and Polymarket Trump (roughly even). In several of them the market already uses
a faster feed than ours:
- for gas, intraday station prices;
- for executive orders, whitehouse.gov ahead of the Federal Register;
- for Carbon Arc, the known upward revision of MTD.

Two candidates survive:
- **Kalshi's Trump Truth Social post count** (weekly and daily). It is the one family where a simple nowcast beats the
  market out of sample. It settles on Roll Call Factbase, and we reproduce that settlement on 100% of markets.
- **Rotten Tomatoes ladders 1-3 days before settlement.** At that point the score is largely public, yet the tails
  are still overpriced, in both train and test. This is a calibration effect; a live RT feed would sharpen it.

| # | Idea | Verdict | Key number (out of sample) |
|---|---|---|---|
| 1 | **Kalshi KXTRUTHSOCIAL (weekly Truth Social post count) vs NegBin nowcast from Roll Call Factbase** | **Promising, best edge found.** Passes the taker part of the pre-registered rule in test, not the log-loss part. Train period is flat. | Test (Jun-Dec 2026, 25 events): taker at ask after fee **+20.5%/$ [+7.9, +36.2]**, 528 signals, +10.5c/contract; maker pessimistic +22.6% [+3.6, +39.1]. Log loss beats the mid at every horizon (H=6h: -0.26 nats [-0.56, +0.01]). Train (Feb-May, 16 events): +0.4% [-15, +18]. Robust to a 60-min visibility lag (+21.4%). |
| 2 | Kalshi KXTRUTHSOCIALD (daily count) | Promising, small | Late-day (H=3h, 6h) model beats the mid in log loss (train H=3: -0.21 [-0.37, -0.09]). Taker H=3 and H=6 pooled about +10%/$ (CI includes 0). Book 5-7c wide, ~$10k/day volume. |
| 3 | Carbon Arc company KPI ladders: MTD (+ revision bias) vs ladder | **Dead as a simple MTD play**, data-rich forward test still open | The ladder's implied median beats both raw MTD and MTD+bias at every snapshot (e.g. POS at day ~11: \|ladder - settle\| 3.1 vs \|MTD - settle\| 13.3). The market already prices the upward MTD revision. Model Brier 0.123 vs mid 0.069; log loss worse, CI excludes 0. The taker rule shows +11%/$ [-3, +25] but comes from a worse-calibrated model; not trusted. Carbon Arc's terms of use restrict automated commercial use. |
| 4 | Polymarket Elon weekly tweet brackets (xtracker) | **Dead** for a running-count NegBin | 97 events. Test log loss model - market +0.03 to +0.31 (market better). Taker test -5.6% [-11, +1]. Market ≈ well calibrated. |
| 5 | Polymarket Trump Truth Social weekly brackets | Neutral, not significant | Test taker +4.3% [-8, +16]. Log loss mixed (H=12h test -0.13 [-0.25, -0.02]). Spreads 2-5c. Model ≈ market. |
| 6 | AAA national gas daily ladder (KXAAAGASD) | **Dead** (market uses a real-time feed) | At 09:00 ET the day before, the ladder's implied median is already within 0.35c of the next-day AAA print (0.11c by 22:00). Our AR+RBOB model is 0.9c off, naive 1.7c. Brier 0.012 (mkt) vs 0.109 (model). |
| 7 | Executive orders per week (KXEOWEEK) | **Dead** | In-week Poisson count model Brier 0.151 vs mid 0.076. After the week (outcome knowable on whitehouse.gov before the Federal Register prints) the mid is already within 0.6-2c of the outcome. Taker post-week +4.4% on 29 trades, too small to matter. |
| 8 | Polymarket GPU monthly-average ladders (Ornn H100/H200/B200) | Untestable (no settled history), forward log started | Dec 2026 is the first month. The market leans to higher prices than our flat model by 3-11c on the middle strikes. Zero fees, 1c spreads. |
| 9 | CISA KEV monthly count (KXKEVCOUNT) | Promising, untested (1 settled event) | Live: Dec MTD = 16 at Dec 11. The ladder is centred at ~35 for the month, consistent with a 0.6-1.0 holiday factor on the 2026 pace. No clear mispricing. Free real-time feed (CISA JSON). |
| 10 | Rotten Tomatoes ladders (KXRT): tails 1-3 days before settlement | **Promising, second-best.** Same sign in train and test. | 1-3 days before settle (reviews mostly public by then):<br>- strikes priced 90-97c settled YES on **96/96 strikes (60 films)** vs 94.1% implied;<br>- strikes priced 3-10c settled YES on 1.3% vs 5.9% implied.<br>Taker: buy favourites +2.6 to +3.6%/$, buy NO on longshots +3.6 to +4.2%/$, positive in train and test. Maker pessimistic +7 to +11%/$. ~$0.7M volume per film. |

**What to do now** (details in section 5):
1. Paper-trade KXTRUTHSOCIAL and KXTRUTHSOCIALD forward with the exact backtest rule. Use the Factbase logger every
   15 minutes plus a Kalshi book snapshot at each decision time. That gives a first read after ~8-10 weeks.
2. Build an hourly RT-score + KXRT ladder logger for open films, and paper-trade the 1-3-day tail rule with a
   score-distance filter.
3. Keep logging Carbon Arc daily. This needs a terms-of-use decision before any real use.
4. Keep logging the GPU index and ladders daily, and add a KEV logger.

**Capacity, if the Truth Social edge is real.** Weekly volume is ~265k contracts per event with 1c spreads. At
+10c/contract on ~500 signals over 25 weeks (about 20 signals a week), sized at 100-300 contracts each, that comes to
about $200-600 per week. If the edge is real, it is a small one in dollar terms.

## 2. Ranked idea list

Rank: our current belief in an exploitable edge × capacity. "Tested" means a pre-registered or explicit backtest.
"Assessed" means settlement, source and liquidity were checked but there was no backtest.

| Rank | Market (venue, series) | Settles on | Free real-time feed | Liquidity (recent) | Status | Note |
|---|---|---|---|---|---|---|
| 1 | Trump Truth Social weekly count (Kalshi KXTRUTHSOCIAL) | Roll Call Factbase count, Sun-Sat ET, deleted posts excluded | Factbase API / Truth Social itself | ~265k contracts/week, 1c spread | **Tested: promising** | See T2 |
| 2 | Trump Truth Social daily count (Kalshi KXTRUTHSOCIALD) | Same, single day | Same | ~10k/day, 5-7c spread | **Tested: promising, small** | Late-day edge |
| 3 | Rotten Tomatoes score ladders (Kalshi KXRT and per-film series) | RT Tomatometer, Monday 10:00 ET after wide release | RT page (scraping; current score is public once the review embargo lifts) | $192M lifetime, 263 events; ~$0.7M median per film since Jun 2026 | **Tested (calibration): promising** | The tails are overpriced 1-3 days out. A live RT-score nowcast would sharpen which strikes are locked. |
| 4 | CISA KEV additions per month (Kalshi KXKEVCOUNT) | CISA KEV "Date Added" | CISA KEV JSON (free, official) | $289k over 2 events | Assessed (live check) | Holiday seasonality is the main modelling problem |
| 5 | Carbon Arc company KPI ladders (Kalshi, ~177 series) | First completed-month Growth value | Carbon Arc public prisms JSON (terms-of-use risk) | ~$30M lifetime, ~690 events | **Tested: MTD play dead** | Market prices the revision. Forward log for a richer test. |
| 6 | Polymarket Trump Truth Social weekly brackets | Polymarket tracker | Factbase | 2-5c spreads | Tested: neutral | Kalshi version is better |
| 7 | Tornado count per month (Kalshi KXTORNADO) | SPC preliminary report summary | SPC daily storm-report CSVs | ~$100k/event | Assessed | Fully backtestable (SPC archive); a good next test |
| 8 | Getty photo-days of Trump per week (Kalshi KXTRUMPPHOTO) | Getty tagged editorial photos, distinct days | Getty search | ~$255k/event, 34 events | Assessed | Count observable; uncertainty is in late tagging. Test next. |
| 9 | Polymarket GPU rental index monthly average (Ornn) | Ornn index, mean of daily values | Ornn public API | $3-4M per ladder | Forward log only | First month Dec 2026 |
| 10 | Netflix weekly #1 show/movie (Kalshi KXNETFLIXRANKSHOW/MOVIE) | Netflix Tudum Top 10 (US), Tuesday | FlixPatrol daily ranks (scraping; terms of use) | ~$180k/event (show) | Assessed | Daily ranks are a strong partial signal; the market likely uses them |
| 11 | RCP Trump approval, daily (Kalshi KXTRUMPAPPROVE) | RCP average at 13:00 ET | RCP page (scraping; terms of use) | ~$180k/day | Assessed | Value moves day to day only 58% of the time (median 0.1 pt). The edge would come from modelling which polls enter or drop out of the average. |
| 12 | RCP approval weekly (KXAPRPOTUS) / VoteHub (KXTRUMPVH, KXVHGCB) | RCP / VoteHub | Same | $20-190k/event | Assessed | Same mechanism |
| 13 | Elon weekly tweet brackets (Polymarket) | xtracker count | xtracker API | Very deep (~$5M notional/week) | **Tested: dead** | Market ≈ calibrated |
| 14 | Executive orders per week (Kalshi KXEOWEEK) | Federal Register signing date | whitehouse.gov, FR API | ~$51k/week | **Tested: dead** | Market converges once the WH posts |
| 15 | Nominations per week (Kalshi KXTRUMPNOMNUM) | whitehouse.gov Presidential Actions, 10:00 ET Sunday | whitehouse.gov | $46-86k/week | Assessed | Same mechanism as EOs; likely efficient |
| 16 | Album equivalent units (Kalshi KXALBUMEQUIV) | Luminate API value, Sunday after the tracking week | HitsDailyDouble/Billboard projections (mid-week) | ~$39k/event | Assessed | Industry projections are public mid-week; the market surely uses them |
| 17 | YouTube daily views (KXYTVIEWSW/HIGH) | YouTube Charts daily views | YouTube Charts | $24-38k/event | Assessed | Daily values become observable during the week |
| 18 | OpenRouter weekly market share (KXZAISHARE, KXMETASHARE) | OpenRouter rankings Monday 10:00 | OpenRouter rankings (daily token counts) | $50-140k/event, few events | Assessed | Daily data visible; few events so far |
| 19 | AAA gas weekly/monthly (KXAAAGASW, KXAAAGASM) and state dailies | AAA | AAA / GasBuddy | $1.9-2.3M/event (national) | Daily tested: dead | Multi-day horizons not tested; the market uses the same real-time feeds |
| 20 | Diesel daily/weekly/monthly (KXDIESEL*) | AAA | AAA | $0.1-0.5M/event | Assessed | As gas |
| 21 | Strait of Hormuz / Bab el-Mandeb / Suez / Panama weekly transits (KXHORMUZWEEKLY etc.) | IMF PortWatch daily sum | PortWatch (5-8 day lag) | $160-460k/week | Assessed | Not observable before close. A nowcast would need AIS data, which is not free. |
| 22 | Mar-a-Lago visits / trips (KXLAGOVISITCOUNT, KXLAGODAYS) | Official schedules, press | Press pool, FAA TFRs | $200-480k/month | Assessed | TFRs are announced in advance, a partly observable signal. Worth a look. |
| 23 | Trump endorsements per week (KXTRUMPENDORSEMENTS) | Truth Social posts | Factbase | ~$34k/week | Assessed | Needs a classifier for endorsement posts |
| 24 | Trump deletes (KXTRUMPDELETE) | Factbase deleted flag | Factbase | small | Assessed | Factbase has `deleted_flag` |
| 25 | TSA weekly throughput (KXTSAW) | TSA checkpoint numbers | TSA daily page (next morning) | ~$19k/week | Assessed | Daily values public with a 1-day lag. A partial-week nowcast is possible. |
| 26 | Jensen Huang net worth (KXHUANGNW) | Bloomberg Billionaires | NVDA price | tiny | Assessed | A mechanical function of the stock price; illiquid |
| 27 | Mamdani executive orders (KXMAMDANIEO) | NYC Mayor's Office | nyc.gov | ~$33k/week | Assessed | As EOs |
| 28 | US hottest month / monthly rain (KXHMONTH, KXRAIN*) | NCEI / NWS | NOAA daily | various | Not ours | Weather area |

## 3. Tests and results

### T1. Polymarket Elon / Trump weekly post-count brackets (pre-registered, primary for Polymarket)

**Data**
- 206 Elon and 91 Trump weekly events from the gamma API.
- The full trade tape of each event from data-api `/v2/trades?event_id=`. Price history API retention makes older
  5-minute series unavailable. **Deviation:** the market price is the median of the last ≤10 trades in the hour
  before t (else the last trade ≤6h old), not a 5-minute bucket.
- Counts:
  - Elon: xtracker posts, with `importedAt` used for point-in-time visibility. Reproduces 114/115 resolved weeks.
  - Trump: Roll Call Factbase, visible at created + 10 min. Reproduces 96.6% of weeks; misses are off by 1-2 posts.

**Model**
- Remaining posts ~ NegBin(mu, k).
- mu combines the in-window and 7-day posting rates, with hour-of-day weights from the trailing 28 days.
- k is fitted by MLE on train only, separately for H ≤ 24h and H > 24h.
- Split: windows ending before 2026-06-01 are train.

**Deviations**
- Bug fix: k-fit rows with mu < 1 (tracker outages) are excluded.
- Data-quality filter: events where >5% of the trailing week's posts were imported more than 6h late are dropped
  (18 of 115 Elon events, mostly Nov 2025 backfill). The unfiltered result is shown too; the conclusion is the same.

**Elon (97 events after filter): log loss of the realised bracket, per event**

| set | H (h) | events | model | market | model - market [CI] |
|---|---|---|---|---|---|
| train | 6 | 25 | 1.015 | 0.981 | +0.03 [-0.13, +0.25] |
| train | 48 | 40 | 1.872 | 1.867 | +0.01 [-0.14, +0.17] |
| train | 120 | 50 | 2.633 | 2.614 | +0.02 [-0.17, +0.19] |
| test | 6 | 5 | 0.559 | 0.686 | -0.13 [-0.25, -0.01] |
| test | 48 | 20 | 1.746 | 1.680 | +0.07 [-0.07, +0.20] |
| test | 72 | 43 | 2.166 | 1.915 | +0.25 [+0.07, +0.47] |
| test | 120 | 46 | 2.461 | 2.156 | +0.31 [+0.12, +0.49] |

**Elon taker rule** (edge ≥ 3c, half-spread 0.5c, Polymarket fee 0.01·p(1-p)):
- train: +2.5% [-4.6, +8.9];
- test: **-5.6% [-11.3, +1.0]**, 732 signals.

Unfiltered (115 events): test -5.5% [-10.7, +0.3].

**Verdict: dead.** In train the market and the model are equal. From mid-2026 the market is better at horizons
≥ 72h (CIs exclude 0).

**Trump on Polymarket (87 events, half-spread 1.5c from live books):**
- Log loss is mixed: test H=12h -0.13 [-0.25, -0.02]; test H=96h +0.26 [+0.05, +0.47].
- Taker: train +0.3% [-13, +13]; test +4.3% [-8, +16].

**Verdict: no edge.** Not worth pursuing on Polymarket, since the same signal works better on Kalshi (T2).

### T2. Kalshi Trump Truth Social count, weekly and daily (pre-registered)

**Settlement, verified.**
- Rules: Roll Call (Factbase) count of Truths, ReTruths and Quote Truths. Replies count only if Roll Call captures
  them. Posts deleted as of 12:00 AM ET after the window are excluded.
- Windows: weekly = Sun 00:00 to Sat 23:59 ET; daily = 00:00 to 23:59 ET.
- Our Factbase count (non-deleted) reproduces **100% of 424 weekly and 592 daily strike outcomes** (44 and 73
  events).

**Model.** The same NegBin as T1, run on Factbase posts.
- A post counts as visible 10 min after creation. Factbase has no ingestion timestamp.
- Deleted posts still count while visible; the count is then scaled by (1 - train deletion rate) = 0.973.
- Market: last 1-hour candle bid/ask ending ≤ t (and ≤ 3h old).
- Taker: buy at the ask (YES) or at 1 - bid (NO) when the edge after `ceil(0.07·p(1-p))` is ≥ 3c.
- Maker (H14-style): join the best bid on the side the model likes. Filled if, within the next 6h, the trade price
  touched our price (optimistic) or went through it (pessimistic). Maker fee 0.0175·p(1-p) assumed (conservative).

**Weekly KXTRUTHSOCIAL** (train = closes before 2026-06-01, 16 events; test 26 events).

Log loss per event, model - market (negative = model better):

| H (h) | train [CI] | test [CI] |
|---|---|---|
| 96 | +0.17 [-0.13, +0.45] | -0.12 [-0.48, +0.24] |
| 72 | -0.09 [-0.54, +0.33] | -0.05 [-0.40, +0.32] |
| 48 | +0.23 [-0.50, +1.19] | -0.11 [-0.42, +0.23] |
| 24 | +0.04 [-0.40, +0.44] | -0.19 [-0.58, +0.15] |
| 12 | +0.07 [-0.26, +0.35] | -0.20 [-0.46, +0.05] |
| 6 | +0.07 [-0.15, +0.30] | -0.26 [-0.56, +0.01] |

Returns per $ (event-clustered CI):

| rule | train | test |
|---|---|---|
| taker, all | +0.4% [-15.2, +18.0] (283) | **+20.5% [+7.9, +36.2]** (528, +10.5c/contract) |
| taker, NO side | -2.5% [-11.5, +6.9] | +12.4% [+5.1, +20.6] |
| taker, YES side | +15.4% [-38.7, +72.3] | +70.3% [+24.1, +124.3] |
| maker optimistic | +5.5% [-8.3, +19.2] | +23.3% [+10.4, +36.9] |
| maker pessimistic | +0.1% [-17.1, +18.5] | +22.6% [+3.6, +39.1] |

- Test taker by horizon (all positive): H=6 +33% [+10, +54]; H=12 +30% [+2, +61]; H=24 +23% [-3, +52];
  H=48 +20% [+5, +37]; H=72 +18% [+3, +35]; H=96 +12% [+0, +27].
- Robustness, 60-minute visibility lag instead of 10: test taker +21.4% [+8.8, +37.5]; log-loss deltas almost
  unchanged.
- Per-event P&L: 17 of 25 test events with signals positive. Losses are concentrated in Nov 14 to Dec 5 2026, weeks with
  unusually low counts (62-98 posts vs ~150 typical). There the model's trailing-rate prior was too high.
- Spread: median 1c at all horizons. Volume ~265k contracts per event (Jun-Dec 2026).
- **Against the pre-registered verdict rule:** the taker CI excludes 0 in test, but the log-loss CI does not (best
  case H=6h, -0.26 [-0.56, +0.01]). The train period shows nothing. **Verdict: promising, not proven.** The obvious
  risks:
  - a regime effect, since the market was better or equal in Feb-May;
  - the train/test asymmetry;
  - multiple horizons per event being correlated. The bootstrap is by event, so this is handled in the CI but not in
    the point estimate's look.

**Daily KXTRUTHSOCIALD** (Oct 2 to Dec 13 2026). The series is too young for the pre-registered split, so the split
moved to the median close date, 2026-11-07.

| H (h) | log loss model - market, train [CI] | test [CI] |
|---|---|---|
| 12 | +0.02 [-0.36, +0.33] | +0.04 [-0.20, +0.27] |
| 6 | -0.12 [-0.33, +0.06] | -0.16 [-0.35, +0.05] |
| 3 | **-0.21 [-0.37, -0.09]** | -0.12 [-0.37, +0.24] |

- Taker: test +8.0% [-3.9, +19.4] (247 signals); train +8.9% [-15, +37].
- By horizon (all events): H=3 +10.9% [-2.5, +24.0]; H=6 +10.0% [-4.3, +27.2]; H=12 +4.2% [-11, +17].
- Maker pessimistic is about 0 or negative, because spreads are 5-7c and fills are adverse.
- Capacity is tiny: ~10k contracts per day.

### T3. Carbon Arc company KPI ladders (pre-registered, exploratory)

**Sources and settlement, verified**
- Public JSON at `api.carbonarc.co/v2/public-prisms`. It holds 71 prisms and 261 entities, each with daily MTD YoY
  paths, monthly history, `day_counter` and `month_locks_at`.
- Kalshi rules (current series): "the first Growth value Carbon Arc publishes ... once [month] appears as a completed
  month in the Historical view ..., rounded to one decimal". Older series: the value at 11:59 PM ET on the 7th day
  after the month (arrays: the 10th).
- Mapping of Kalshi markets to (prism, entity): 56-89% by month (URL regex plus strict name matching).

**Restatement.** Settlement (first print) vs Carbon Arc history today (`data/nowcast/carbonarc/restatements.csv`):

| month | n | mean (today - settle) | median | p75 | max |
|---|---|---|---|---|---|
| 2026-08 | 43 | +3.9 | +1.5 | +5.9 | +17.4 |
| 2026-09 | 50 | +4.6 | +2.2 | +6.2 | +18.6 |
| 2026-10 | 55 | +6.2 | +2.6 | +9.0 | +24.3 |
| 2026-11 | 87 | +1.5 | +0.7 | +2.1 | +14.2 |

Revisions are almost always upward: later data fill in. This explains the McDonald's-type cases, where the settle
is below today's history. For a trader, only the first print matters.

**MTD → settle error at the Wayback snapshot times** (settle - last displayed MTD):
- Point of Sale is +13 at day ~11-13 and +6 at day ~24.
- Credit card is +0.5 to +3.8.
- Foot traffic is +0.7 to +2.1, but -0.3 at day 30.
- App is +6 to +9 early and ~+0.7 at day 21.
- Advertising is +13 to +21 early.

So MTD is biased low, with a large and predictable gap early in the month.

**Does the ladder anchor on the displayed MTD? No.** Ladder-implied median vs MTD, by snapshot and category, mean
over events:

| snapshot (MTD day) | category | n | \|MTD - settle\| | \|MTD+bias - settle\| | \|ladder - settle\| | ladder - MTD | settle - MTD |
|---|---|---|---|---|---|---|---|
| Oct 12 (~11) | Point of Sale | 18 | 13.3 | 8.7 | **3.1** | +10.2 | +13.3 |
| Oct 14 (~13) | Point of Sale | 18 | 12.4 | 9.4 | **3.6** | +8.8 | +12.4 |
| Oct 24 (~24) | Point of Sale | 18 | 6.2 | 15.3 | **2.1** | +4.2 | +6.2 |
| Oct 12 (~6) | Foot Traffic | 6 | 1.1 | 2.4 | **0.6** | +1.3 | +1.1 |
| Oct 24 (~19) | Foot Traffic | 8 | 2.1 | 3.4 | **0.4** | +1.9 | +2.1 |
| Oct 24 (~21) | Credit Card | 14 | 4.2 | 3.8 | **3.8** | +4.7 | +2.6 |
| Oct 12 (~9) | App | 6 | 10.2 | 8.7 | **6.3** | +2.3 | +8.5 |
| Nov 5 (~1) | Credit Card | 13 | 20.4 | 20.1 | **0.9** | +11.7 | +11.8 |

Market vs model at the snapshot times. The model is Normal(MTD + bias, sigma), with bias and sigma per category and
month-half taken from *other* months only. 1,400 strike-snapshots, 69 events, two-sided books with spread ≤ 25c:
- Brier: model 0.123, naive MTD 0.154, **mid 0.069**.
- Log loss, model - mid: +0.17 [+0.10, +0.25] per event. The Aug-month snapshot (Sep 3, day ~28) is the only one where model ≈ mid.
- Taker edge ≥ 5c: +10.9%/$ [-2.8, +25.0] on 799 trades. We do not trust this, because the model is clearly worse
  calibrated than the mid; the gain comes from a few events where the ladder under-shifted.

**Verdict: the simple "ladder lags MTD" idea is dead.** The market knows the revision pattern and beats MTD+bias by
a wide margin. What is left is to forecast the revision itself:
- per entity and per day-of-month;
- including weekday mix and holiday shifts.

That is the only possible edge, and it needs the daily logged history that now starts.

**The December live sheet confirms this.** `data/nowcast/carbonarc/live_20261213.csv`, foot-traffic ladders: the
ladder is centred 5-10 points *below* MTD for most restaurants (e.g. Chick-fil-A: MTD 116.5 through Dec 6, ladder
median ~108; November settled at 99.1). This is early-month noise plus Thanksgiving and weekday alignment, and the
market shrinks it toward prior months. Our early-month sigma for foot traffic (0.7, from October only) is far too
small. **This sheet is not a trade list.**

Terms of use: Carbon Arc's terms limit use to "non-commercial research or informational purposes in an individual
capacity" and restrict automated access for commercial purposes. Trading on a logged scrape is a legal question for
the user.

### T4. Rotten Tomatoes ladder calibration (pre-registered)

Sample:
- 245 settled films with volume. All 23 live-tier films plus an evenly spaced sample of 57 historical films, 80 films
  in all.
- Hourly candles for the last 8 days.
- At T-7d, 3d, 1d, 6h and 1h: the mid of two-sided books. Train = films closing before 2026-06-01.
- No RT data were used. This is a pure calibration test.

**Calibration** (realised YES rate vs mid; selected rows):

| horizon | mid bucket | n strikes | mean mid | realised |
|---|---|---|---|---|
| 7d | 0.35-0.50 | 68 | 0.43 | 0.29 |
| 7d | 0.65-0.80 | 70 | 0.73 | 0.60 |
| 3d | 0.03-0.05 | 69 | 0.025 | 0.000 |
| 3d | 0.65-0.80 | 36 | 0.74 | 0.86 |
| 3d | 0.90-0.95 | 36 | 0.93 | 1.000 |
| 1d | 0.05-0.10 | 22 | 0.07 | 0.000 |
| 1d | 0.90-0.95 | 20 | 0.93 | 1.000 |

Two regimes:
- **At 7 days**, before most reviews are public, the ladder is too high: scores come in below the market's centre.
- **At 1-3 days**, when the score is largely observable, the ladder is too uncertain: the tails are overpriced. This
  is the favourite-longshot pattern in a market whose answer is already mostly known.

Pooled 1d+3d:
- Strikes at 90-97c (mean 0.941) settled YES on **96 of 96, in 60 films**. If the mids were calibrated, P(no film
  loses) ≈ 0.94^60 ≈ 2-3%.
- Strikes at 3-10c (mean 0.059) settled YES on 1.3%: 1 film of 52.
- Median spread 3c.

Rules (return per $, event-clustered CI; fee `ceil(0.07 p(1-p))`):

| set | h | rule | n | films | taker | maker pessimistic (fill rate) |
|---|---|---|---|---|---|---|
| train | 1d | buy NO on 3-10c | 15 | 14 | +3.8% [+2.8, +4.8] | +8.3% [+7.1, +9.6] (60%) |
| test | 1d | buy NO on 3-10c | 15 | 15 | +4.2% [+3.1, +5.2] | +8.6% [+7.0, +10.1] (67%) |
| train | 1d | buy YES on 90-97c | 15 | 12 | +2.6% [+1.7, +3.8] | +11.1% [+6.4, +16.3] (20%) |
| test | 1d | buy YES on 90-97c | 18 | 18 | +2.6% [+2.1, +3.3] | n/a (11%) |
| train | 3d | buy YES on 90-97c | 29 | 23 | +3.1% [+2.2, +4.0] | +9.3% [+7.5, +11.1] (35%) |
| test | 3d | buy YES on 90-97c | 34 | 25 | +3.6% [+3.0, +4.4] | +7.9% [+6.2, +10.0] (27%) |
| train | 3d | buy NO on 3-10c | 24 | 23 | -1.5% [-9.4, +3.5] | +0.2% |
| test | 3d | buy NO on 3-10c | 22 | 21 | +3.6% [+2.7, +4.6] | +7.0% [+5.7, +8.3] (46%) |
| train/test | 7d | any tail rule | | | -6% to +5%, CIs span 0 | |

**Caveats**
- The CIs are too narrow. With almost no losing events, the bootstrap cannot see the tail: one wrong favourite costs
  ~95c against ~3-4c of profit.
- The real question is the true miss rate. The bound from 0/60 films is ~5% at 95% confidence, which still allows
  break-even.
- This is a calibration result, not yet a nowcast. A live RT-score feed (the score is public after the embargo
  lifts) would let us restrict to strikes that are truly locked: e.g. a current score 15+ points from the strike
  with 100+ reviews.

**Verdict: promising, second-best idea.** Next steps:
1. Backtest with Wayback RT captures for the ~30 tentpole films that have dense captures.
2. Log the RT score hourly for open KXRT films, plus the ladder, from now on.

Capacity: ~$0.7M volume per film, ~10 films a month. A few hundred contracts per strike at the inside is plausible.
At +3c per contract, that is roughly $50-150 per film.

### Gas: AAA national daily ladder (KXAAAGASD), explicit test

**Setup**
- Settlement: AAA national regular on date D, "strictly greater than $X".
- The market opens D-1 08:00 ET and closes D-1 23:59 ET. AAA's value for D-1 is known by then.
- AAA history comes from Kalshi expiration values (complete daily since 2026-06). RBOB is the Yahoo RB=F daily close.

**Model** (fixed before looking at prices): ΔD = a + b1·ΔD-1 + b2·ΔD-2 + c·(lagged 5-day RBOB change), with t5 errors.
- Train: Jun 1 to Oct 13 2026. Fit: b1 0.83, b2 -0.31, c 0.03, residual sd 1.26c.
- Test: 61 live-tier events (Oct 14 to Dec 13), 863 strike rows.

| decision time (D-1) | model logloss / Brier | market logloss / Brier | model - mkt per event [CI] | taker edge ≥ 3c |
|---|---|---|---|---|
| 18:00 ET | 0.360 / 0.116 | 0.077 / 0.022 | +1.99 [+1.65, +2.37] | -32.5%/$ [-58.5, -6.0] |
| 22:00 ET | 0.339 / 0.109 | 0.048 / 0.012 | +2.06 [+1.68, +2.44] | -52.2%/$ [-83.1, -18.9] |

The ladder-implied median error vs the next AAA print, by hour of D-1:

| | 09:00 | 13:00 | 17:00 | 22:00 |
|---|---|---|---|---|
| ladder | 0.35c | 0.21c | 0.13c | 0.11c |
| our model | | | | 0.94c |
| no-change | | | | 1.6c |

**Verdict: dead.** The market already sees the next AAA value: AAA's daily average tracks the previous day's station
prices, which GasBuddy/OPIS-type feeds show intraday. A nowcast without that feed is far behind. The weekly and
monthly ladders ($1.9-2.3M/event) are multi-day forecasts of the same series and were not tested.

### Executive orders per week (KXEOWEEK), explicit test

**Setup**
- Settlement: numbered EOs whose *Federal Register signing date* falls in the Sun-Sat week.
- The market stays open until FR publication: signing → publication lag median 5 days, min 3.
- FR signing-date counts reproduce 97.3% of strike outcomes (59 events).
- Point in time: an EO counts as public at 10:00 ET the day after signing (conservative).
- Model: Poisson remaining count with an 8-week rate and 26-week weekday weights. After the week, the known count.

| phase | n | events | Brier model | Brier mid | taker |
|---|---|---|---|---|---|
| in-week | 211 | 38 | 0.151 | 0.076 | -6.1% [-31, +17] |
| post-week | 493 | 39 | 0.026 | 0.002 | +4.4% [+0.6, +6.3] on 29 trades (+2.4c/contract) |

- After the week, the mid sits within 0.6-2c of the outcome, with 1c spreads (the day-10 bucket averages 5c).
- **Verdict: dead.** The market moves on the whitehouse.gov posting, not on the Federal Register.
- Base rates, for reference: 2025 averaged 4.5 EOs/week; 2026 averages 1.45/week, with 42% of 2026 EOs signed on
  Fridays.

### CISA KEV monthly count (KXKEVCOUNT), live check only
- Source: the CISA KEV JSON, free and official, with `dateAdded`.
- Count history: Nov 2026 = 44 (Kalshi: ≥40 yes, ≥45 no, consistent); Sep 43, Oct 36; 2026 monthly mean ~29.
- Dec 1-11: 16. The ladder on Dec 13: P(≥30) 0.70, P(≥35) 0.49, P(≥40) 0.30, P(≥45) 0.17.
- Remaining Dec 14-31 is 13 business days. At the 2026 autumn pace (~1.9/business day) that is +25 → ~41. With the
  historical late-December slowdown (Dec 14-31 vs Dec 1-13 per day: 0.4-1.2× in 2021-2025) it is +12 to +25 → 28-41.
- The ladder median (~35) is inside that band. **No clear edge today.** A clean backtest is possible only after more
  settled months: the series started in Nov 2026.

### Polymarket GPU monthly average (Ornn), forward log only
- Dec 2026 ladders for H100, H200 and B200 are the first of their kind, so there is no settled history.
- Model on Dec 13: known 12-day mean plus remaining days at the 7-day mean, with sd from history.
  - H100: model mean $2.92 vs a ladder median ~2.92-2.95.
  - H200: $6.13 vs ~6.16.
  - B200: $8.64 vs ~8.60.
- The ladder puts 3-11c more than the model on the upper middle strikes. That is consistent with a recent upward
  drift (+$0.08/month on H100), which the model deliberately ignores.
- Logged to `data/nowcast/gpu/ladder_log.csv`. Zero fees, 1c spreads, $3-4M volume per ladder.

## 4. Fact verification

| Claim (from screen notes or the brief) | Check | Result |
|---|---|---|
| Carbon Arc has a public endpoint | `GET api.carbonarc.co/v2/public-prisms` (no key) | **True**: 71 prisms, 261 entities, daily MTD paths, `x-data-version` header |
| Carbon Arc terms permit our use | carbonarc.co terms | **Restrictive**: individual non-commercial research or informational use; automated commercial access restricted |
| McDonald's settled 99.5 vs history 107.1 | Restatement table | **Consistent**: settlements are first prints and history is revised upward (median +1.5 to +2.6, up to +24) |
| Kalshi settles Carbon Arc on the first completed-month value | rules_secondary text | **True** for current series. Older series: the value on day 7 at 23:59 ET; arrays day 10. |
| Kalshi Truth Social settles on Roll Call | rules | **True**. Factbase reproduces 100% of settled strikes. |
| Polymarket Elon brackets settle on xtracker | rules + reproduction | **True**: 114/115 weeks match; the one miss is an xtracker outage week (off by 120) |
| xtracker Trump export ≈ Polymarket Trump count | reproduction | **Partly**: 78% exact; Factbase 96.6% |
| KXEOWEEK settles on Federal Register signing dates | rules + FR API | **True**. FR counts reproduce 97.3% of strikes; the market closes early on FR publication. |
| KXAAAGASM is a monthly average | rules | **False**: it is the AAA price *on the last day of the month* |
| KXHORMUZWEEKLY is nowcastable | PortWatch | **No**: PortWatch daily data lag 5-8 days, so nothing is observable before the close |
| Kalshi fees | series metadata | Quadratic taker fee on all of these; `quadratic_with_maker_fees` only on KXAAAGASM in our set |
| Polymarket fee on count markets | event fee fields | Culture taker rate 0.01·p(1-p); makers free; GPU markets zero-fee |
| Kalshi cash interest | help page / DeFi Rate, Nov 2026 | 3.50% APY variable, min $250 average balance |
| Kalshi Elon tweet series alive | KXELONTWEETS markets | **Dead** since 2025-04 (9 events in total) |

## 5. Plan: live trading, forward logging, next tests

**1. Truth Social (KXTRUTHSOCIAL weekly, KXTRUTHSOCIALD daily): paper-trade for 8-10 weeks, then decide.**

Data collection:
- `models/nowcast/truth_pull.py --since <yesterday>`, run **every 15 minutes**. It fetches the newest Factbase pages back to that date, upserts, and records `first_seen_utc`.
  This measures the true ingestion lag (assumed 10 min).
- A Kalshi public book snapshot for the open weekly and daily events at each decision time: weekly at H = 96, 72,
  48, 24, 12, 6 h before Sat 23:59 ET; daily at 12, 6, 3 h before midnight ET.

Rule and sizing:
- Rule as backtested: taker when model - ask - fee ≥ 3c. Size 100 contracts per signal in the paper book.
- Expected, if the test period is representative: about +10c/contract on ~20 signals a week, i.e. ~$200/week per
  100-lot. Capacity is maybe 3× that before impact (1c spreads, ~265k contracts/week).
- Kill criteria: paper P&L below 0 after 8 weeks, or the model log loss worse than the mid over 8 weeks.

Model upgrades worth testing on the logged data:
- a regime-aware rate prior (the Nov-Dec low-count weeks hurt);
- an intraday burst model (Trump posts in clusters, k ≈ 0.6-0.7 at short horizons).

**2. Carbon Arc.**
- `models/nowcast/carbonarc_logger.py` **daily at ~09:00 ET**, optionally also 18:00 ET. It stores gzip snapshots
  only when `x-data-version` changes, and rebuilds `mtd_long.parquet`.
- Add a daily Kalshi ladder snapshot for the active Carbon Arc events (public `/markets?series_ticker=`).
- After 2-3 months: test "predicted revision" models (entity × day-of-month × weekday mix) against the ladder.
- The terms-of-use decision comes first.

**3. GPU (Polymarket Ornn).** `models/nowcast/gpu_live.py` **daily at ~12:00 ET**. It appends
`data/nowcast/gpu/ladder_log.csv`. Evaluate after the first 2-3 monthly settlements.

**4. KEV (KXKEVCOUNT).** A daily pull of the CISA JSON (`data/nowcast/kev/`) plus the ladder. The code is a
one-liner `curl`. Backtest once 6+ months have settled.

**5. Rotten Tomatoes (KXRT).** A new hourly logger (not built yet, ~40 lines) records:
- the RT Tomatometer and review count for each film with an open KXRT event;
- the ladder (public Kalshi `/markets?event_ticker=`).

Paper rule: from T-3d, buy YES at the ask on strikes at 90-97c whose current RT score is ≥ 10 points above the
strike with ≥ 80 reviews, and the mirror NO rule for 3-10c strikes. Expected about +3c per contract and ~10 films a
month. The main risk is a rare miss (~95c loss). Also backtest with Wayback RT captures for the ~30 tentpole films.

**6. Next backtests, in order of expected value:**
1. **Tornado count** (KXTORNADO, 42 events, ~$100k each). SPC daily storm-report CSVs give the point-in-time
   running count back to 2023. This is the cleanest untested nowcast.
2. **Getty Trump photo-days** (KXTRUMPPHOTO, ~$255k/event). Getty search by date gives the running count; model the
   tagging lag.
3. **RCP approval daily** (KXTRUMPAPPROVE, ~$180k/day). Wayback captures of the RCP poll table plus pollster release
   schedules. Terms of use apply.
4. **TSA weekly throughput** (partial-week nowcast from TSA daily numbers).
5. **Netflix weekly #1** with FlixPatrol daily ranks, if their terms allow.

**Schedules the user would install** (none were installed here):

| script | cadence | runtime |
|---|---|---|
| `truth_pull.py --since <yesterday>` | every 15 min | < 10 s |
| `carbonarc_logger.py` | daily 09:00 ET | < 10 s |
| `gpu_live.py` | daily 12:00 ET | < 20 s |
| Kalshi book snapshots for Truth Social | at the decision times above | to be built: a ~30-line script using `pmlab.kalshi.Kalshi(auth=False).get('/markets', event_ticker=...)` |

## 6. Code and data map

| file | what | run |
|---|---|---|
| `models/nowcast/scan_series.py` | /series scan, recurring candidates, one page of settled markets each → `series_scan.csv` | `python models/nowcast/scan_series.py [--summary]` |
| `models/nowcast/kalshi_pull.py` | Kalshi metadata, candles, event candles (resumable, skips rate-limit failures) | `meta|prices|evcandles --name X --series ...` |
| `models/nowcast/count_common.py` | window parsing, point-in-time counters, NegBin bracket probabilities, fees | library |
| `models/nowcast/poly_counts.py` | Polymarket Elon/Trump events, xtracker posts, trade tapes | `events|posts|trades` |
| `models/nowcast/count_backtest.py` | T1 (Polymarket) | `--who elon|trump [--rebuild]` |
| `models/nowcast/truth_pull.py` | Roll Call Factbase posts (backfill and forward logger) | `--since 2025-01-01` (backfill), `--since <yesterday>` (logger) |
| `models/nowcast/kalshi_counts.py` | T2 (Kalshi Truth Social weekly/daily, taker + maker) | `--series KXTRUTHSOCIAL|KXTRUTHSOCIALD [--rebuild] [--lag-min N]` |
| `models/nowcast/eo_backtest.py` | KXEOWEEK test | `python models/nowcast/eo_backtest.py` |
| `models/nowcast/gas_backtest.py` | KXAAAGASD test | `candles` then `report` |
| `models/nowcast/carbonarc_logger.py` | Carbon Arc daily logger | run once a day |
| `models/nowcast/carbonarc_analysis.py` | T3: mapping, snapshot candles, report, live sheet | `map|prices|report|live` |
| `models/nowcast/rt_calibration.py` | T4 | `meta|prices|report` |
| `models/nowcast/gpu_live.py` | Ornn index + Polymarket ladders forward log | run once a day |

Data are under `data/nowcast/`:
- `politics/` (Truth Social, EO, approval metadata + candles + backtest parquet files);
- `polycounts/`;
- `truth/`;
- `carbonarc/`;
- `gas/`;
- `eo/`;
- `kev/`;
- `gpu/`;
- `rt/`;
- `misc/`.
