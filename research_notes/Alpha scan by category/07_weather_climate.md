# Weather and climate

Scan date 2026-12-13. Evidence is cited. Conjecture is labelled as such. About 30 read-only API calls were made (Kalshi, NWS, Polymarket gamma).

## Verdict
- Alpha potential score: 3/5
- Testability with free data: 5/5
- Bottom line: Weather is the best-structured category for testing, and probably the best place to try a maker strategy. It has a very large sample (about 365 events per city per year, 20+ cities with daily high and low ladders, plus 600+ series in all). It has a physical, free, public ground truth (NWS and METAR observations, public ensemble models). It has fast-growing retail-heavy flow (Kalshi says climate and weather volume is up 500% year over year and pacing $1.1B annualized). The public independent analyses we found say that taker edges are small and sit below the fee floor. The bot "edge" stories (Polymarket especially) are unverified, and most are promotional. The realistic opportunities are (a) quoting thin ladders and thin cities with our own calibrated distribution, (b) settlement and station quirks, which changed in Aug 2026 when Kalshi moved its daily markets to The Weather Company as the source, and (c) intraday "high already set" repricing. We have no cited evidence that any of these works. They are cheap to test on history, so weather deserves a deep follow-up. It should not be ranked above a category where a mechanism is already demonstrated.

## Market structure and liquidity

**Products (Kalshi API, `series?category=Climate and Weather`, 624 series).** The main ones:
- Daily high ladders (`KXHIGH*`: NYC, Chicago, Miami, Austin, LA, Denver, Philadelphia, Atlanta, Louisville, OKC, New Orleans, Newark and others) and daily low ladders (`KXLOWT*`). There are also international daily high and low series: London, Amsterdam, Tokyo, Seoul, Sydney, Mexico City, Istanbul, Brussels, Berlin, Hong Kong, Shanghai, Frankfurt, Geneva and more.
- Hourly "directional" temperature (`KXTEMPNYCH`, `KXTEMPCHIH`), weekly average and weekly high, annual lows.
- Monthly and daily rain (about 25 cities), monthly snow, Christmas snow, "first snow", snow-day counts.
- Heating and cooling degree days (HDD/CDD) for many cities.
- Hurricanes (count, category, landfall by state or city), earthquakes, drought, Arctic ice, Lake Mead, ski-resort openings, "hottest year".

**Daily ladder format** (verified via API for `KXHIGHNY`):
- 6 markets per event: two open-ended tails ("52° or below", "61° or above") and four 2-degree brackets.
- Whole degrees F. Tick 1¢. Position accountability level $25k per strike per member.
- Trading closes 11:59 PM local on the target day. Expected expiration is about the next morning (the `expected_expiration_time` was about 15:00 local the next day, and the rules say "first 7:00 or 8:00 AM ET following the release of the data").
- Fee type is "quadratic", multiplier 1 (standard taker 0.07·p·(1−p)). We did not confirm whether weather series charge a maker fee. Check the live fee-schedule page. A third-party piece claims 1.09¢ per ladder of six. That is unverified.

**Liquidity spot-check (Kalshi, completed events of 2026-12-12; volume in contracts, 1 contract is at most $1):**

| Event | Total contracts traded | Open interest at close |
|---|---|---|
| NYC high | about 104k | not recorded |
| Chicago high | 61k | 54k |
| Miami high | 64k | 50k |
| LA high | 68k | 43k |
| Austin high | 25k | 19k |
| Denver high | 18k | 12k |
| Philadelphia high | 13k | 10k |
| NYC low | 22k | 17k |
| Chicago low | 2.4k | 2.2k |

- The Dec 13 NYC event was already at about 72k contracts with the day still running.
- Thin-city examples (open, Dec 13): Louisville high 7.4k, Atlanta high 11k. Dec 14 events with a day to run showed 0.5–1.4k contracts and spreads of 1–13¢ on the off-centre brackets.
- Central brackets are 1¢ wide on the liquid cities. Many international series had no open markets at the time of the call.
- Example intraday path (NYC 12 Dec, winning 48–49° bracket): price was 0.55 at 17:00Z, 0.30 at 18:00Z, then 0.91 at 19:00Z and 0.99 at 20:00Z. Hourly volume was 3.9k, then 7.5k, then 2.6k contracts. Most repricing happens in the 1–3 hours around the observed peak, and the book swings hard. That is both opportunity and adverse-selection risk.
- Total scale: Kalshi says $564M through July 2026 and $1.1B annualized (Kalshi press release 2026-08-27, WSJ via Benzinga). That is about $3M of notional per day across all weather products.

**Who trades (conjecture, partly supported):** Retail "weather-app" bettors (Kalshi's own marketing says these markets "don't require meteorology expertise") and a growing population of public bot repos that use GFS and NWS. Institutional flow exists on Kalshi generally (Susquehanna and Cantor block trading, Aug 2026). We found no evidence on who makes markets in weather. Hedgers (utilities, energy desks) are mentioned as a pitch, but we saw no evidence that they are material in daily ladders.

**Settlement mechanics (read the rules of each ticker, because they changed).**
1. **Before about Aug 14, 2026:** daily highs and lows settled on the NWS Daily Climate Report (CLI) for the named station. Kalshi's help page says CLI uses local standard time. In daylight time the "day" therefore runs 1:00 AM to 12:59 AM local. Delays were possible when the final high was below a preliminary one, or when the high was inconsistent with METAR 6-hour and 24-hour highs. Revisions after expiration are ignored.
2. **Now (verified on the live API):** the `KXHIGHNY` series lists `settlement_sources = The Weather Company` (contract terms `GLOBALTEMPERATURE.pdf`). The rules text reads: "maximum temperature recorded at New York City (CLINYC) for Dec 14 … according to The Weather Company". The rule hierarchy is TWC, then NWS, then the local national weather service. Gizmodo (2026-08-27) says markets carried a note that from Aug 14 they would settle on TWC, replacing NWS. Kalshi help-center pages still say NWS, so they are inconsistent. Per the GLOBALTEMPERATURE terms:
   - Only the first official non-preliminary report counts. Later revisions that don't fix a "material error" are ignored.
   - Resolution uses full reported precision, and media rounding is irrelevant.
   - If the exchange finds a material error it can delay expiration up to the Expiration Date, which is up to 3 months. If no reliable data arrives, all strikes resolve to the "last fair price" at the exchange's sole discretion.
   - Expiration time is 10:00 AM ET, and the rules also say the sooner of 7 or 8 AM ET after data release.
   - TWC says values may "come from a single official station or be derived from several observation sources" (Kalshi/TWC partnership post). **Open question:** whether the TWC day uses LST midnight-to-midnight, how it rounds, and how often it differs from the CLI. We could not find this documented. Settled Kalshi `expiration_value` can be compared with the IEM CLI archive to measure it. This is the single most valuable fact to establish.
3. **Station is named, not "the city".** NYC is Central Park (CLINYC), Chicago is Midway, Miami is MIA, Austin is Bergstrom, Houston is Hobby, not IAH. Weather apps use blended sensors (Kalshi help center; OddsShopper 2026-08-20).
4. **Hourly directional markets** settle on TWC readings. Hurricane and storm markets (`WEATHEREVENT` terms) settle on the first published version of an official NHC or NWS report. They resolve to No if data is unavailable.
5. **Polymarket is different.** Its daily-high markets resolve on METAR from aviationweather.gov (spot-check of `resolutionSource`: NYC is **KLGA**, Miami KMIA, London EGLC, Dallas KDAL). Earlier markets used Weather Underground in whole degrees C. So Kalshi NYC (Central Park) and Polymarket NYC (LaGuardia) are *not the same contract*. A price gap between them is not an arbitrage, and it is also not evidence of inefficiency.

## Efficiency prior (outside prices/forecasts)

- **Strong outside forecast.** NWS point forecasts, NBM (National Blend of Models), MOS, HRRR, GFS, ECMWF and ensembles are all free and public. The weather itself is the ground truth, so there is no hidden information. This is the opposite of politics. Day-1 forecast skill is good (error around 1–3°F, which is on the order of one bracket), and the market gets to see it. Retail can read the NWS forecast, and many bots do. Expect prices to be close to the public forecast distribution. The edge, if any, is mismatch (station bias, ensemble spread, timing, tails), not forecasting from scratch.
- **CME weather futures and options** (HDD/CDD, monthly or seasonal) are the only deep outside market. They are long-horizon and index-based, so they are not directly comparable to a daily bracket.
- **Intraday information:** observed METAR/ASOS temperatures update hourly (5-minute data from ASOS where available). They are free and in real time. The market sees them too, so the question is speed and accuracy of the late repricing. See the "lock-in" edge below.
- **Update-timing evidence:** one analysis of 1,506 NYC events (oddsreference, undated, 2026) says 73% of contracts moved more than 1¢ within an hour of an NWS update, typically 1–3¢. Taker round-trip fees were 3–3.5¢, so there was no taker edge. About 30% of daily volume trades in the final hour. Treat its method as unaudited.

## Literature and evidence (cited, dated)

- **Calibration of Kalshi weather (independent, small):** the UT Austin student blog (2025-09-02) built a dashboard on 7 cities and 1-minute candles, but reports no numbers. It is a method, not evidence. https://www.cs.utexas.edu/~kavish/blog/kalshi-weather-calibration.html
- **oddsreference, NYC Kalshi, 1,506 events, 804k simulated trades (2026):** top-1 bracket hit rate 31.7–34% by season. Favourite-longshot bias on sub-10¢ contracts was +0.4pp (5.4% settled vs 5.0% implied). That is about 0.02¢ per 5¢ contract, against a fee of about 0.34¢. Conclusion: "small biases exist but are below the fee floor." Late entry (T-1h) needs over 77% accuracy to break even, and the author's model was about 75%. https://oddsreference.pages.dev/predictions/research/weather-price-convergence (unaudited, NYC only, its own numbers don't fully reconcile)
- **OddsShopper (2026-08-09), "Favorite-longshot bias is backwards on Kalshi weather":** an early read, not statistically significant, says tail bands (1–5¢, 10–15¢, 20–30¢) settled more often than priced. It attributes this to the 1¢ tick (a fair 2.6% has to quote at 2¢ or 3¢). It gives no numbers, and the publisher sells tails. It says separating 3% from 4% needs about 1,000 settled contracts. https://www.oddsshopper.com/articles/prediction-markets/kalshi-favorite-longshot-bias
- **Polymarket, ten cities, 2,189 events, 8.5M taker trades, Dec 2025 to Jul 2026 (arXiv 2610.13593, Oct 2026):** longshot overpricing is mild at 30–48 hours and fades. Favourites priced 0.75–0.95 are overpriced in the final 1–12 hours, with bias about −0.10 at 6h and −11pp in the 70–90% bin. A Buy-NO test on favourites showed +50% post-fee ROI, but on only 184 trades with a CI of [1.8, 103] cents per dollar, and it excludes spreads, depth and slippage. Recalibration gave no significant Brier gain. The authors are a high-school student and a university CS department, with one test month. It is suggestive and directionally interesting but not strong evidence. It is Polymarket, not Kalshi. https://arxiv.org/pdf/2610.13593 (data at github.com/ShouchenQiu/PolyWeatherData)
- **Cross-platform calibration:** Le (arXiv 2602.19520, 353M trades) finds calibration depends on domain and horizon. A search summary says weather and entertainment prices look "too extreme". Akey et al. (CEPR DP 21615, 2026) find Polymarket weather has larger calibration errors than other categories (as cited in the arXiv paper above). Bürgi and Deng (CESifo WP 12122) find Kalshi low-price contracts win less than break-even, shrinking over time (all categories). Direction on Kalshi weather is contested (compare OddsShopper's reverse claim). https://arxiv.org/abs/2602.19520, https://www.ifo.de/DocDL/cesifo1_wp12122.pdf
- **Bot write-ups (promotional, no audited P&L):** GitHub repos `suislanchez/polymarket-kalshi-weather-bot` (31-member GEFS via Open-Meteo, trades above 8% edge), `drmilli/wclaw-main` (GFS+ECMWF, backtest module, Polymarket), `llukehanna/BT-docs` (gates live trading on calibration), `Xeron2000/wedge`. Vendor pages (botforkalshi.com) state "most traders lose money", assume 2.7°F forecast error as "a guess", and give no results. Their own caveats: the naive 8-point gap is eaten by fees and slippage.
- **Polymarket trader claims (secondary, unverified):** DEV.to "$88K weather bot" (349 wins and 1,537 losses, about 18.5% hit rate, buys 3–10¢ outcomes, wins 10–20x, many cities lose, no stakes or period disclosed). Others report "gopfan2" at $1.5–2M and "neobrother" at $20k from laddering 0.2–15¢ buckets on 2,373 predictions. This is thin-tail laddering on Polymarket, not a Kalshi result. The profits may reflect a few big wins, one-off station problems, or manipulation.
- **Manipulation precedent:** In Apr 2026 a Polymarket trader turned $119 into $21.4k on the Paris CDG sensor, and French police opened a probe of suspected device tampering. Polymarket moved to Le Bourget. Separately, a "$37k Paris weather data glitch" was reported. NPR (via STLPR, 2026-04-23): https://www.stlpr.org/npr/2026-04-23/french-police-probe-suspected-weather-device-tampering-after-odd-polymarket-bet
- **Weather derivatives:** Chincarini, J. Futures Markets 31(1), 2011, tests CME HDD/CDD futures in 18 cities. The 2009 working paper found the market "very efficient despite lack of liquidity", with risk premia not explained by speculator compensation. Dorfleitner and Wimmer (J. Banking & Finance 34(6), 2010) found simple index-based pricing fits and that speculation earned good risk-adjusted returns. Schlenker and Taylor (NBER 25554) find futures capitalize weather shocks about two weeks ahead. Beyond about 8–10 days, point forecasts barely beat climatology. These are long-horizon and index-based, so this literature has limited carry-over to daily brackets. https://econpapers.repec.org/RePEc:wly:jfutmk:v:31:y:2011:i:1:p:1-33, https://www.nber.org/papers/w25554.pdf
- **Kalshi's own post (2023-06-19):** the markets "usually, but not always, favor the forecasted high", and "traders tend to value certainty before they should". It is promotional. https://news.kalshi.com/p/trading-the-weather
- **Free data availability (checked):**
  - IEM serves archived CLI text, ASOS/METAR and MOS (GFS MOS archived, NBM not confirmed). https://mesonet.agron.iastate.edu/api
  - Open-Meteo Historical Forecast and Previous Runs APIs exist for lead-time-specific backtests, but only from about Jan 2024 (conflicting reports), and we found no ensemble archive. Real ensemble and NBM backtests may need our own forward-collected forecast snapshots, or the NOAA open-data S3 buckets (conjecture, not verified here).
  - NWS api.weather.gov observations work for roughly the last 7 days (verified: KNYC 2026-12-13 max 12.8°C = 55.04°F matched the Kalshi 55–56° bracket).

## Candidate edges (ranked)

### 1. Maker quoting on weather ladders using our own calibrated distribution, in thin series and thin hours
- Mechanism / counterparty: There are 600+ series and thousands of strikes. Off-centre brackets and second-tier cities have spreads of 3–13¢ (observed on Dec 14 events a day ahead). We quote around our own ensemble or NBM-calibrated bracket probabilities and earn spread plus the retail 'longshot' demand. The counterparty is retail "weather-app" flow. Weather has no news-insider adverse selection, but it does have forecast-model-update adverse selection from bots.
- Taker or maker: Maker.
- Free data: Kalshi order book (forward snapshots), 1-minute candles, NBM/HRRR/GEFS/ECMWF open data, METAR, MOS.
- Test on Kalshi history: Reconstruct trades and candles per ladder. Simulate resting bids and asks at our fair value ± k¢. Count fills only when trades go through the level. Measure P&L at settlement net of the maker fee and model-update adverse selection (price move in the 30 minutes after a model run or after an hourly observation). Split by city, time to the peak, and bracket distance from the median.
- Rough size and capacity: Perhaps a few ¢ per fill on thin brackets and a few hundred contracts per ladder per day. Total maybe low hundreds of dollars a day at best on thin cities. Treat this as conjecture until the simulation says otherwise. Liquid cities (NYC, MIA, LAX, CHI at 60–100k contracts per event) probably have tight competition.
- Why it might be fake: Our sports result says adverse selection (about 4 points) eats the maker spread. Fills in thin brackets may come precisely before the market learns a new observation. The fill-assumption model drives the answer. If weather bots already quote these ladders, spreads we see are the equilibrium.

### 2. Intraday "high already set" and remaining-path repricing (taker or maker on the near-certain side)
- Mechanism / counterparty: The daily max is known by early evening, or is bounded by the remaining hours' forecast. Brackets below the running max are dead, and brackets above need a path that the HRRR hourly and sunset time make impossible. The market priced the winning bracket at 0.91 and 0.99 about 1–2 hours after the NYC peak, so lag is small, and there is room only in the first 30–60 minutes of the move, or in cases where the running-max/CLI rounding is ambiguous.
- Taker or maker: Both. The taker pays up to 0.35¢ at 95¢ and rounds to 1¢ per order for small orders.
- Free data: METAR/ASOS hourly and 5-minute observations, the hourly 6-hour max group, HRRR hourly forecast, sunrise/sunset.
- Test on Kalshi history: For each event, at each hour, compute P(final bracket) from observed running max and remaining forecast, and compare it with the contemporaneous Kalshi mid from 1-minute candles. Count only information we would have had at that minute (observation time versus issue time). Look at the bracket the max sits in, plus the neighbour above.
- Rough size and capacity: Small per event, because the price window is minutes to an hour. The oddsreference analysis says late entry is slightly negative EV for its model. Capacity is bounded by book depth near the peak, about thousands of contracts per liquid event.
- Why it might be fake: This is the exact setup where our past work found timestamp artifacts. METAR is delayed relative to the 1-minute and 5-minute ASOS data that traders see, and the settlement value (CLI or TWC) can differ from the hourly METAR. The 6-hr max and the DST day window add 1–3°F surprises. Fast bots probably already do this.

### 3. Settlement-rule and station quirks (TWC versus CLI, LST day, rounding, "preliminary" vs "final")
- Mechanism / counterparty: Many traders use the app temperature or the NWS forecast for the city. The settlement uses a named station, a fixed day window, whole °F rounding, and (since Aug 2026) the TWC feed. Each of those creates a systematic offset from the generic forecast. Examples to quantify: station-versus-forecast bias by season (e.g., a Central Park high versus the city grid), DST day window that ends at 12:59 AM local (an after-midnight warm spell or the first hour of the next day can set the max), whether TWC uses LST or local clock time, how TWC rounds °C to °F, and what happens when preliminary values differ from final.
- Taker or maker: Either. Likely a taker on directional brackets, or a skew in our quotes.
- Free data: Kalshi settled `expiration_value` per market, IEM CLI archive, METAR archive (IEM ASOS), NBM/MOS forecasts for the same station, TWC portal values at weather.com/kalshi.
- Test on Kalshi history: (a) Regress settled value minus NBM/MOS forecast, per station, season, and settlement regime (before and after Aug 14 2026). (b) Compare Kalshi `expiration_value` with the CLI max from IEM for the same station and day (count mismatches). (c) Check whether prices before the settlement-regime change already embed the offset. (d) Look at days where the max occurs near midnight local.
- Rough size and capacity: Unknown. If the TWC feed has a persistent 1°F offset from CLI, it moves probability by 10–25 points on a 2° bracket, which would be large. We can't tell without data.
- Why it might be fake: Market makers who trade these continuously may already price the station bias. The TWC regime is only about 4 months old, so the sample is small and the rules could change again. Kalshi can also change or rule on a "material error", and the terms give it sole discretion.

### 4. Tail and "edge bracket" pricing (open-ended tails, 1–5¢ strikes)
- Mechanism / counterparty: The 1¢ tick forces a floor of 1–2¢ on events with fair value of 0.3–1.5%. OddsShopper (not rigorous) says tails win more than priced. oddsreference NYC found +0.4pp on sub-10¢. Frontal timing and sensor spikes create fat tails the Gaussian-style bot models miss. Polymarket longshot buyers (the "$88K" story) bet on this kind of tail.
- Taker or maker: Taker buying tails, or maker selling tails with disciplined sizing. The two directions have opposite signs of risk. Selling many 1–3¢ YES contracts collects small premiums with occasional full losses.
- Free data: Kalshi history, plus an ensemble or MOS-based tail estimate to avoid trading on hindsight.
- Test on Kalshi history: Pool all settled tail strikes (price ≤5¢ and 95¢+) across cities, using a pre-peak price snapshot. Compute realized frequency against price, with a confidence interval, net of fee and bid/ask. Separate by hours to the peak and by regime (before/after TWC). About 1,000 settled contracts per bucket are needed per OddsShopper, and the Kalshi history delivers this quickly.
- Rough size and capacity: Per the oddsreference figure, 0.02¢ per contract, which is below the fee floor. Even if the bias were 1pp, it is thin.
- Why it might be fake: Published numbers say it is below the fee floor. The favourite-longshot sign on Kalshi weather is disputed, and the Polymarket direction (longshot over-pricing at long horizons) is opposite to OddsShopper's.

### 5. Non-daily products: monthly rain/snow, HDD/CDD, hurricane and storm series
- Mechanism / counterparty: These are less crowded, with fewer public bots. Monthly totals are a running sum of observed values plus a forecast remainder, so late in the month the distribution is narrow and can be computed. HDD/CDD ladders can be computed from the NWS 6–10 and 8–14 day outlooks and observed to date. Hurricane count and landfall markets can be anchored on NHC outlooks and climatology. This is our own conjecture.
- Taker or maker: Mostly maker, because spreads and depth are poor.
- Free data: NWS CLI/precip observations to date, CPC outlooks, NHC products, IEM archives.
- Test on Kalshi history: Take settled monthly and seasonal ladders. At weekly checkpoints, compute our distribution from observed-to-date plus climatology plus outlook, and compare it with the price. Count sample per product (e.g., 12 events per city per year, so small).
- Rough size and capacity: Small, limited by sample (tens of events per series per year) and by depth.
- Why it might be fake: Too small a sample to prove anything. Settlement-source disputes on snow (a Jan 2026 NYC snow dispute over Central Park versus other boroughs) show rule risk.

## Red flags
- **Settlement-source change and discretion.** The daily markets moved to TWC around Aug 14, 2026. The rules give Kalshi sole discretion to delay (up to 3 months) or settle at "last fair price" if a "material error" is found. The TWC methodology (single station vs derived) is not documented in anything we found. Backtests that span the regime change may be invalid.
- **Manipulation of single-station sensors.** The Paris CDG case (Polymarket, Apr 2026) is a real precedent. A Lancaster researcher said basing a contract on one station "probably isn't a good idea". Kalshi's NYC station is Central Park. Airports are accessible. Kalshi's additional prohibitions bar NWS employees and anyone with material non-public information. Insiders could include station maintainers, but the Gizmodo piece argues TWC makes insider trading hard.
- **Small positive edges versus fee floor.** Round-trip taker cost of 3–3.5¢ on most meaningful prices, versus typical post-update moves of 1–3¢ and calibration biases below 1pp.
- **Competition.** Public bot repos and commercial "weather edge" products are widespread, and all use the same few free models. Any mispricing from GFS or NWS alone is probably arbitraged. We found no evidence on professional market makers in weather, only on Kalshi generally (Susquehanna).
- **Sample and regime issues.** The daily data is large (hundreds of events per city per year), but only about 4 months exist under TWC settlement, and Open-Meteo previous-run archives start about 2024. There are no archived ensembles to match (unless we collect them forward).
- **Unverified claims.** Nearly all profit figures we found (gopfan2, neobrother, $88K bot, vendor results) are promotional or secondary. The one academic paper with a trading test (Polymarket, arXiv 2610.13593) uses 184 trades, one month, and ignores spreads.
- **Resolution ambiguity.** Rounding conventions, DST day windows, preliminary-versus-final reports and "last fair price" settlement, plus the help-center pages disagreeing with the live API.
- **Capacity.** Retail-sized capital fits, but a single ladder's depth near the peak is thousands of contracts at most.

## Sources (URL list)
- https://help.kalshi.com/markets/popular-markets/weather-markets (Kalshi help, settlement sources; accessed 2026-12-13)
- https://help.kalshi.com/en/articles/13823837-weather-markets
- https://assets.kalshi.com/contract_terms/GLOBALTEMPERATURE.pdf (contract terms, TWC first)
- https://www.cftc.gov/filings/orgrules/rules09022622971.pdf (WEATHEREVENT rules, 2026-09-02)
- https://api.elections.kalshi.com/trade-api/v2/series/KXHIGHNY, `/markets?series_ticker=KXHIGHNY...`, `/series?category=Climate and Weather` (live spot-checks)
- https://news.kalshi.com/p/kalshi-weather-company-partnership (2026-08-27)
- https://gizmodo.com/kalshi-teams-up-with-the-weather-co-on-markets-that-are-nearly-impossible-to-insider-trade-2000803871
- https://news.kalshi.com/p/trading-the-weather (2023-06-19)
- https://weather.com/kalshi (TWC climate data portal)
- https://www.oddsshopper.com/articles/prediction-markets/kalshi-nws-data-behind-the-market
- https://www.oddsshopper.com/articles/prediction-markets/kalshi-settlement-station-trap (2026-08-20)
- https://www.oddsshopper.com/articles/prediction-markets/kalshi-favorite-longshot-bias (2026-08-09)
- https://oddsreference.pages.dev/predictions/research/weather-price-convergence
- https://www.cs.utexas.edu/~kavish/blog/kalshi-weather-calibration.html (2025-09-02)
- https://arxiv.org/pdf/2610.13593 (Polymarket weather favourite-longshot, Oct 2026)
- https://arxiv.org/abs/2602.19520 (Le, domain calibration), https://www.ifo.de/DocDL/cesifo1_wp12122.pdf (Bürgi and Deng), https://ideas.repec.org/p/cpr/ceprdp/21615.html (Akey et al., 2026)
- https://www.botforkalshi.com/blog/kalshi-weather-trading-strategy
- https://github.com/suislanchez/polymarket-kalshi-weather-bot, https://github.com/drmilli/wclaw-main, https://github.com/llukehanna/BT-docs, https://github.com/Xeron2000/wedge
- https://dev.to/fatherson/the-88k-weather-prediction-bot-on-polymarket-lessons-from-real-data-3d47
- https://www.kucoin.com/news/flash/traders-on-polymarket-earn-millions-by-predicting-weather
- https://www.stlpr.org/npr/2026-04-23/french-police-probe-suspected-weather-device-tampering-after-odd-polymarket-bet
- https://econpapers.repec.org/RePEc:wly:jfutmk:v:31:y:2011:i:1:p:1-33 (Chincarini), https://www.nber.org/papers/w25554.pdf (Schlenker and Taylor)
- https://open-meteo.com/en/docs/previous-runs-api, https://open-meteo.com/en/docs/historical-forecast-api
- https://mesonet.agron.iastate.edu/api (IEM CLI, ASOS, MOS)
- https://gamma-api.polymarket.com/events?tag_slug=weather (Polymarket spot-check; resolution via aviationweather.gov METAR)
- https://api.weather.gov/stations/KNYC/observations (NWS spot-check)
