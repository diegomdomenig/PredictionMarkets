# Economics and central banks

Scan date: 2026-12-13. Evidence is cited with URLs in the Sources section. Items marked CONJECTURE are my own.

## Verdict
- Alpha potential score: 2/5
- Testability with free data: 4/5
- Bottom line: The user's prior is mostly right for the headline-event markets (CPI, core CPI, payrolls, unemployment, Fed decisions). A Fed/Northwestern/JHU paper (Feb 2026, updated Sep 2026) finds Kalshi is as accurate as the Bloomberg consensus on core CPI and unemployment. It is significantly better on headline CPI, and it matches or beats fed funds futures on Fed decisions. It also finds no favourite-longshot bias, and no group that systematically exploits another. These markets are made by Susquehanna and others, and by the time of the print they carry the same information as the free nowcasts. Kalshi's macro markets also **close at 8:29 ET, before the 8:30 release**, so the release-instant latency game does not exist at all. The remaining plausible edges are narrower. (1) The daily AAA national gas ladder is high-frequency (about 365 events a year), modellable from free data, and liquid (about 300-500k contracts a day), so it is the best-testable item. Designated liquidity providers already compete there. (2) Some "boring" macro series that look under-watched, such as the weekly mortgage rate, weekly and monthly gas, diesel and jobless claims, have not been studied by anyone I found (CONJECTURE). (3) Maker-side quoting in CPI rungs has a weak positive signal in the Fed paper's trade data. I would not put capital in this category before a gas-ladder backtest. It is not a top-2 category unless that backtest surprises.

## Market structure and liquidity
Evidence from the public API (about 35 read-only calls, 2026-12-13) unless noted otherwise.

**Breadth.** The Economics category has about 1,026 series. The ones that matter:
- Inflation: KXCPI (MoM), KXCPICORE, KXCPIYOY, plus sub-indices for shelter, food, gas, used cars and apparel.
- Labour: KXPAYROLLS, KXU3 (unemployment), KXADP, jobless claims.
- Growth and housing: KXGDP, housing starts and new home sales.
- Policy: KXFED (upper bound of the target range), KXFEDDECISION, dot plot, ECB, BoE, and Fed hike/cut-path markets.
- Rates: weekly 30-year mortgage rate (FRM), Treasury yield closes.
- Energy: AAA gas in daily/weekly/monthly/annual-max/annual-min versions, diesel, and EIA gas.
- Foreign inflation: Argentina, China, Euro area.

**Format.** CPI, payrolls and the gas ladders are cumulative "above X" threshold ladders. They are not mutually exclusive brackets (the API shows `mutually_exclusive: False`), so there is no overround to harvest. The only structural inconsistency is monotonicity: P(>higher) priced above P(>lower), which comes from stale tails. The oddsshopper write-up saw July 2026 core CPI "above 0.3" last trade at 22¢ against "above 0.2" at 11¢. The Fed paper reports the same stale-tail problem and makes the ladder monotone before using it.

**Settlement.** The first non-preliminary release is used and later revisions are ignored (Kalshi contract terms). CPI settles on the BLS one-decimal figure. The rounding line is the entire game: a print needs to be roughly 5 bp above the unrounded nowcast to round up (oddsshopper).

**Close times.** CPI and payroll markets have `close_time` at 13:29 UTC (08:29 ET) on release day. Trading stops one minute before the 8:30 release. The daily gas market runs from about 13:00 UTC the day before until 04:59 UTC (midnight ET), and settles to the AAA reading on the target date.

**Fees (from the series metadata).**
- Gas series use the plain quadratic fee, so the taker pays and the maker pays zero.
- CPI, payrolls, CPIYOY, U3, GDP and FED use "quadratic_with_maker_fees", so makers pay as well.
- Core CPI is taker-only.
- At 97-99¢ the taker fee rounds to about 0.1-0.2¢ a contract, so near-certain gas rungs are fee-cheap. Mid-price CPI rungs cost about 1.75¢.

**Volume snapshots.**
- November 2026 CPI MoM, 9 strikes: 1.38M contracts total, with open interest of about 15k-150k per strike.
- November 2026 payrolls, 19 strikes: about 417k contracts.
- Daily national gas ladder, December 11-13: 283k to 517k contracts a day across about 11-17 live strikes, concentrated on the 2-3 rungs around the true value.
- Fed paper: the April 2025 CPI event exceeded $11M; the Fed funds market peaked near $100M (September 2025). It also reports Kalshi's maximum position limit of $7M.
- Dune (May 2026): for the Jan/Mar/Apr 2026 FOMC meetings, Kalshi had about $12M comparable notional against about $232M on Polymarket. Fed-decision liquidity has migrated to Polymarket, and Fed funds futures are in the hundreds of billions a day.
- The state-level daily gas series are dead. Ohio "gas change" markets traded 30-90 contracts a day, and the Ohio "up" series about 1,000 a day. Ignore them.

**Who is on the other side.**
- Susquehanna is named as a market maker in the Fed paper, and SIG said it would start with indices, economics, crypto and FX.
- Jump Trading took minority stakes in Kalshi and Polymarket in exchange for liquidity (Bloomberg via casino.org, 2025).
- The Liquidity Provider Program page lists "gas prices" among incentivised series, with 1-7 designated providers per series (mostly 1-2) and a termination date of 12/31/26. I did not find the CPI or payroll series on that list. I did not find a source confirming hedge funds as macro participants on Kalshi.
- Retail is reachable through Robinhood and Webull.

**Sample sizes.** US headline CPI gives about 12 releases a year, and Kalshi macro history only starts around 2022, so there are about 40-55 events per series. That is too few to detect a 2-3 point edge in any single-event series. Payrolls, unemployment and GDP are smaller still. Fed decisions give 8 meetings a year. The daily gas ladder (about 365 events a year) and weekly series (about 52 a year) are the only samples big enough to test.

## Efficiency prior (outside prices/forecasts)
- **Fed decisions.** Fed funds futures, CME FedWatch (free), SOFR options, and the NY Fed Survey of Market Expectations all price the same variable. Kalshi and FedWatch converge to within 1-2¢ in the final 2-3 weeks (Dune). Earlier gaps of 5-20¢ on "no change" for far-out meetings (Nov-Dec 2025, for the Jan/Mar/Apr 2026 meetings) are partly definitional, since FedWatch reports the terminal rate marginalised over the path and Kalshi asks about a specific meeting.
- **CPI.** The Cleveland Fed nowcast (free, daily) uses oil, gasoline and past CPI/PCE. Per Knotek and Zaman it beats Blue Chip and SPF on headline and is about equal on core. Inflation swaps and fixings are institutional. The Bloomberg consensus is the benchmark everyone watches. Kalshi's own previews cite the Cleveland nowcast, so the crowd already uses it.
- **Payrolls and unemployment.** The Bloomberg consensus, ADP (Wednesday), jobless claims, and the Chicago Fed's real-time unemployment forecast (free, in its Labor Market Indicators). The Chicago Fed says its forecast beats a random-walk benchmark over 2018-2026 (self-reported).
- **GDP.** Atlanta Fed GDPNow and the NY Fed Staff Nowcast, both free.
- **Gas.** RBOB futures, EIA data, and GasBuddy/OPIS transaction-based retail data. The AAA price follows wholesale with a lag. Market makers likely have OPIS-grade feeds.

**Implication:** the edge cannot come from forecasting better than consensus. At best it comes from mismatches in the mapping from forecast to rung price (rounding line, tails, stale quotes), or from series nobody models.

## Literature and evidence (cited, dated)
1. **Diercks, Katz, Wright, "Kalshi and the Rise of Macro Markets"** (FEDS 2026-010, Feb 12 2026; NBER w34702; revised Sep 2026 for the ECB conference). Main findings:
   - Kalshi's mean absolute error on headline CPI is about 6.3 bp (median/mode) against 8.1 bp for Bloomberg, a significant improvement under Diebold-Mariano.
   - Core CPI errors are identical (7.0 bp) and unemployment errors are about equal (10.7 vs 10.9 bp). Kalshi is never significantly worse.
   - On the day before an FOMC meeting, the Kalshi mode and median have zero error across the sample, against 1 bp for futures (significant). That result is driven largely by one meeting (Sept 2024, the 50 bp cut).
   - Probability integral transforms are close to uniform, with a mild tendency to overstate high inflation and high unemployment.
   - The 2026 version finds no significant favourite-longshot bias, as Gürkaynak and Wolfers found for the earlier economic derivatives. It also finds that volume barely affects accuracy ("skin in the game" matters more than "wisdom of the crowd").
   - Appendix A.3 uses 86M trades. Yes-side buyers earn negative returns (CPI -8.1 points, core CPI -7.5, unemployment -6.9, Fed funds +1.9) but are not significant clustered by event (p about 0.12-0.58). Makers on CPI earn about +2.4 points per contract, taker -2.4 (p = 0.002, 41 event clusters, **before fees**). Core CPI makers lose about 9 points (p = 0.06), and the Fed funds and unemployment results are insignificant. The authors conclude no group is consistently exploiting another.
   - Caveats: it covers about 40-57 events per series, it uses last-trade daily prices (not tradeable snapshots), and the Fed co-author says the tails are noisy and illiquid.
2. **Gürkaynak and Wolfers, "Macroeconomic Derivatives"** (NBER w11929, 2006; published 2007). The Goldman/Deutsche "Economic Derivatives" auctions (2002-) had binary contracts on NFP, claims, retail sales and so on. They found market expectations similar to surveys, remarkably well calibrated, no meaningful risk premium, and little favourite-longshot bias. They had only 153 releases, and the markets were thin and later faded. Retail participation was not the point.
3. **Bürgi, Deng, Whelan, "Makers and Takers: The Economics of the Kalshi Prediction Market"** (CEPR DP20631, 2025; revised Feb 2026). Kalshi shows a favourite-longshot bias overall. Low-priced contracts lose heavily, takers lose about 32% on average and makers about 10% (VoxEU summary, earlier data). It is not category-specific, so the macro result above (no FLB) conflicts with it, probably because macro is more efficient.
4. **Kalshi Research** (self-published: "Beyond Consensus", Jan 2025, plus monthly CPI previews). It claims 40.1% lower MAE than consensus for YoY CPI, mostly from large surprises ("shock alpha"), and a July 2026 preview shows a one-week-out median error of 0.067 against 0.089 for consensus over 36 observations. Treat it as marketing. A Bloomberg columnist (Aaron Brown, Jan 2026) noted that the study wasn't released, so the consensus source and extraction method are unknown. The independent FEDS result is much smaller than 40%.
5. **Bloomberg, May 7 2026: "Kalshi Does No Better Than Experts on Key Jobs Forecasting Test"**. I could only see the headline (paywalled, HTTP 403), so I can't cite its method. It is consistent with the FEDS result for unemployment. Kalshi's own tally says payrolls landed inside the market's median range in 4 of 24 reports.
6. **Cleveland Fed nowcast.** Knotek and Zaman (WP 14-03; Economic Commentary 2023; WP 24-06, 2024) report better headline accuracy than Blue Chip/SPF and parity on core. I found no independent head-to-head versus Bloomberg consensus or versus Kalshi. A Keyrock note said Kalshi moved before the nowcast ahead of the April 2025 CPI (secondary source).
7. **Oddsshopper (Sept 2026)**: a seven-LLM panel anchored on the Cleveland nowcast priced the July 2026 core CPI "above 0.2" rung at 51%, while the market was at 11%. The print was 0.215% unrounded, so the market was right. The panel was also systematically higher on the 0.3-0.5 rungs than the quoted asks. This is a single anecdote, but it shows how hard the rounding line is to beat.
8. **Swanson, Wang, Wu** (Dec 2025 draft) use Kalshi intraday macro contracts to study monetary policy transmission. It is relevant mainly as evidence that Kalshi prices respond sensibly to news.
9. **Dune** (May 2026) on Kalshi/Polymarket vs CME FedWatch: no-change was priced 5-20¢ above FedWatch for months-out meetings, then converged. Kalshi's thin book repriced harder on the same news.
10. **EIA working paper** (2015, file bkl042015): retail gasoline changes are partially predictable. As much as 39% of the June-December 2014 decline was predictable from wholesale prices with regression-based models. This is the only academic support I found for a gas-ladder model. A vendor blog (OilPriceAPI, Nov 2026) reports retail passing through 52-58% of RBOB moves over two weeks. Treat it as indicative.

## Candidate edges (ranked)

### 1. Next-day AAA national gas ladder: free-data model, early-session entry
- Mechanism / counterparty: The AAA national average is a slow, heavily autocorrelated series. It moved 3.4514 (Dec 11), 3.4339 (Dec 12), 3.4228 (Dec 13), with daily changes of about 1-2¢ and rung spacing of 0.5¢. The market for tomorrow opens around 13:00 UTC and is already at 94% on the correct rung an hour later (observed on the 3.42 rung, which settled Yes at 98%+ from 15:00 UTC), so informed quoters price quickly. The edge, if any, is at the open or on days when the wholesale price jumps. Counterparties are the designated LPs and quant makers plus a few retail "will it go up" bettors. Tail asks of 1-2¢ with 25k contracts of size show makers happily selling lottery tickets.
- Taker or maker: Maker by preference (zero maker fee on this series), taker only when the model disagrees by more than about 3¢ at the open.
- Free data: AAA history (public page; FRED/EIA weekly retail series for backfill), RBOB and crude futures (free delayed quotes, EIA daily spot), GasBuddy's public state averages, Kalshi's own candles and the book.
- Test on Kalshi history: Pull every KXAAAGASD event (about 365 per year), compute the fair rung probability from yesterday's AAA value plus the RBOB change, and compare model probability against the Kalshi mid at fixed clock times (open, +1h, +3h, close). Score by log loss and by after-fee PnL of a "trade when |model - mid| > 3¢" rule. Settlement value is in `expiration_value`.
- Rough size and capacity: Volume is 300-500k contracts a day, but most of it sits at 95-99¢ or 1-3¢ where takers make about 1¢. Capacity for a retail account is probably a few hundred dollars a day at an edge of 0.5-1¢ a contract, if it exists at all.
- Why it might be fake: The market already converges to 98% within an hour of opening, and the LP program pays designated providers to quote it, so informed participants almost certainly have OPIS/card-transaction data we lack. The retail-visible edge may exist only in the first 10-60 minutes. Also, the price may be known ahead because AAA's number for day D is largely set by day D-1 transactions, which would make the real information advantage "who reads AAA first", a latency game we cannot win.

### 2. CPI MoM ladder: nowcast plus rounding-line model, maker side on thin rungs
- Mechanism / counterparty: Cleveland Fed (and other free) nowcast gives an unrounded mean and a known error distribution (roughly 5-8 bp s.d. for headline), and the rung probability is P(unrounded > rounding line). Thin ladders leave stale quotes and wide books (oddsshopper saw 3¢/42¢ and 3¢/30¢ spreads on the 0.3 and 0.4 rungs, and no bid above 0.5). The counterparty is a mix of retail buying upper-tail Yes (the FEDS data show Yes-side buyers losing about 8 points on CPI) and Susquehanna-type quoters.
- Taker or maker: Maker (rest bids on tail rungs the model says are too cheap, rest offers where "Yes" is overpriced). Taker is not viable at the 1.75¢ mid-price fee unless the edge exceeds about 4¢.
- Free data: Cleveland Fed nowcast history (downloadable), BLS CPI releases, EIA gasoline, Manheim used cars, Zillow rent, Truflation (free daily index), Kalshi trade history and snapshots going forward.
- Test on Kalshi history: For each of about 45 CPI events, compare the mid at T-24h and T-1h with the model's rung probabilities (nowcast mean, historical error s.d., rounding). Simulate a maker-fill strategy with a conservative fill rule (fill only if a trade prints through your price). Test the FEDS "makers earn +2.4 points on CPI" finding on fresh 2025-2026 data, which is out of sample for that paper.
- Rough size and capacity: One event a month (CPI) plus core. About 1.4M contracts on the event, so a retail maker could rest a few hundred contracts a rung. A few hundred dollars per event at 2-3% edge is the optimistic ceiling.
- Why it might be fake: Only about 45 events, so any measured edge has a huge standard error. The FEDS maker result is pre-fee, uses the last trade, and core CPI makers show the opposite sign (-9 points). The brief's sports lesson (adverse selection of about 4 points on maker fills) probably applies here. If you are filled on a CPI rung before the release, it is often because someone with a better read just traded.

### 3. Under-watched weekly/monthly rate and energy series (CONJECTURE: mortgage rate, diesel, weekly and monthly gas)
- Mechanism / counterparty: Freddie Mac's PMMS weekly 30-year mortgage rate (KXFRM / KX30YMORTW) is a Thursday survey that tracks the 10-year Treasury with a known beta and a known lag, so the Thursday print can be predicted from Monday-Wednesday 10-year yields. Weekly and monthly AAA gas and diesel follow wholesale prices with a lag, so the weekly change is partly known by midweek. These are about 52 events a year and appear to attract fewer quants than CPI. I have not seen any write-up on these markets, which is itself a sign nobody has looked, or that they are not worth looking at.
- Taker or maker: Either. Maker is safer.
- Free data: FRED (PMMS, DGS10, daily Treasury yields), Mortgage News Daily daily index, EIA weekly diesel and retail gas, RBOB futures.
- Test on Kalshi history: Regress the PMMS print on the average 10-year yield over its survey window (Monday-Wednesday). Compare the implied rung probabilities to the Kalshi mid on Wednesday evening. Do the same for weekly gas using the AAA level at the series' reference date plus the RBOB change.
- Rough size and capacity: Unknown. Liquidity on these series is unverified (I did not spot-check them within the request budget). It may be too thin to matter.
- Why it might be fake: Thin books mean wide spreads that eat the model edge, and the survey-window mechanics may leave little uncertainty by the time we trade, so market makers have the same free data. The Liquidity Provider Program lists 15-minute interest-rate series as incentivised; I did not see weekly mortgage-rate series named, so check the live list.

### 4. Fed decision convergence trades vs FedWatch (low priority)
- Mechanism / counterparty: Dune found Kalshi and Polymarket "no change" priced 5-20¢ above FedWatch months ahead, converging to 1-2¢ inside three weeks. A taker who buys the FedWatch-implied side early captures the convergence if the Kalshi price was wrong, but a rate-cut or hike repricing can also move against you. The counterparties are retail narrative traders (a third-party PredictStreet piece, Feb 2026, says Kalshi priced a March 2026 cut at 64% against a more cautious bond market; unverified). Part of the gap is the path-versus-meeting definition and cost of capital on long-dated contracts.
- Taker or maker: Maker (rest orders at the FedWatch-implied price), since the Fed series pay maker fees and the taker fee is 1.75¢ at mid-price.
- Free data: CME FedWatch (free web tool, no clean history), FRED/Treasury yields, Kalshi history.
- Test on Kalshi history: Reconstruct FedWatch-style meeting probabilities from fed funds futures settlement prices (CME publishes settlements, history is partly free) for about 30 meetings and compare to the Kalshi price at T-60d, T-30d, T-7d.
- Rough size and capacity: Fed contracts have the deepest Kalshi books, but liquidity is moving to Polymarket (Dune), and gaps are mostly in the far-dated, low-volume strikes.
- Why it might be fake: The differences are largely definitional and the sample is only 8 meetings a year, with a regime change in 2026 toward hikes. A true arbitrage needs a futures account. Kalshi's own research claims the futures were 7 points off Kalshi on a September 2026 hike (94% vs 87%), which is a company-sourced observation.

### 5. Payrolls/unemployment/claims model against the free nowcasts (low priority)
- Mechanism / counterparty: Chicago Fed's real-time unemployment forecast and ADP combined with claims could give a better unemployment-rate or payroll distribution than the crowd. FEDS says Kalshi is about equal to consensus on unemployment, so this edge could only be in the width of the distribution (tails) rather than the mean.
- Taker or maker: Maker.
- Free data: Chicago Fed Labor Market Indicators (Advance and Final releases 1-2 weeks and 1-2 days before BLS), ADP, DOL claims, Revelio Labs public data.
- Test on Kalshi history: About 24 months of payrolls and unemployment events at most. Compare the Kalshi distribution at the Final-release date with a Gaussian centred on the Chicago Fed forecast (50% and 68% intervals are published).
- Rough size and capacity: Payroll events are about 400k contracts. Small.
- Why it might be fake: Tiny sample, large and noisy revisions, and the Bloomberg May 2026 piece shows Kalshi and experts are already equal. Payroll prints had huge surprises in 2025-2026 (Kalshi's tally: 4 of 24 inside the median range), so variance swamps any edge.

## Red flags
- **Release-instant is closed.** Markets close at 08:29 ET, so there is no post-release repricing game and no drift to capture. The competition is entirely about the pre-release distribution.
- **Informed and fast competition.** Susquehanna and (via the stake) Jump are named. The gas series are in a paid Liquidity Provider Program with designated providers, which means quotes are tight and informed. Treat all quoting here as playing against professionals with OPIS-class data.
- **Small samples.** About 45 CPI events and fewer for everything else. Do not trust any edge claim from fewer than about 200 independent events.
- **Resolution risk.** Government data can fail to appear: the October 2025 shutdown suspended data collection, and I could not find how Kalshi settled the October 2025 CPI contract. Check the specific rulebook for how a cancelled or delayed release resolves before holding a ladder across a shutdown. Also, "strictly greater than" and one-decimal rounding mean exact ties resolve against Yes. Revisions are ignored.
- **Data-integrity and insider risk.** BLS staff or leaks could in principle trade, and the 8:29 close limits that to pre-release leaks. I found no reported incident in 2026. Treat as low but nonzero. Gas data come from a single private source (AAA) whose publication time and revisions are not formalised.
- **Self-promotion.** Kalshi Research and most "Kalshi beats Wall Street" press is the exchange's own marketing. The only independent evidence (FEDS) is more modest and uses last-trade daily prices rather than executable ones.
- **Maker adverse selection.** The sports result (about 4 points of adverse selection) is likely to carry over, and in CPI an informed taker typically hits you minutes before the print.
- **Capacity.** Even optimistic estimates are in the tens of dollars to a few hundred dollars per event. This category will not scale beyond small accounts.
- **Regime.** 2026 has been a high-volatility macro year (gas peaked at $4.56 on May 21 per AAA, the Fed moved toward hikes, with a new chair). Backtests spanning 2022-2026 contain few comparable regimes.

## Sources
- Diercks, Katz, Wright, FEDS 2026-010: https://www.federalreserve.gov/econres/feds/files/2026010pap.pdf (landing page https://federalreserve.gov/econres/feds/kalshi-and-the-rise-of-macro-markets.htm)
- Same paper, Sep 2026 version (ECB conference): https://www.ecb.europa.eu/press/conferences/shared/pdf/20261005_monpolconf/Wright_paper.pdf
- NBER w34702: https://www.nber.org/papers/w34702
- Axios summary: https://www.axios.com/2026/02/19/kalshi-fed-prediction-markets
- Gürkaynak and Wolfers, NBER w11929: https://www.nber.org/papers/w11929
- Bürgi, Deng, Whelan, "Makers and Takers" (CEPR DP20631): https://ideas.repec.org/p/cpr/ceprdp/20631.html ; VoxEU: https://cepr.org/index.php/voxeu/columns/economics-kalshi-prediction-market
- Swanson, Wang, Wu (Dec 2025): https://www.aeaweb.org/conference/2026/program/paper/KRnrdTQN
- Kalshi Research: https://kalshi.com/research/publications/crisis-alpha ; https://kalshi.com/research/insights/july-cpi-preview ; https://kalshi.com/research/insights/august-cpi-preview
- Bloomberg (Aaron Brown), "Can Kalshi take on inflation too": https://www.bloomberg.com/opinion/articles/2026-01-02/can-kalshi-take-on-inflation-too
- Bloomberg, "Kalshi Does No Better Than Experts on Key Jobs Forecasting Test" (paywalled, headline only): https://www.bloomberg.com/news/articles/2026-05-07/kalshi-does-no-better-than-experts-on-key-jobs-forecasting-test
- Cleveland Fed nowcast: https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting ; Economic Commentary 2023: https://www.clevelandfed.org/publications/economic-commentary/2023/ec-202306-real-time-assessment-inflation-nowcasting-cleveland-fed ; WP 24-06: https://www.clevelandfed.org/publications/working-paper/2024/wp-2406-nowcasting-inflation
- Chicago Fed Labor Market Indicators: https://www.chicagofed.org/research/data/chicago-fed-labor-market-indicators/forecast-details ; WP 2026-09: https://www.chicagofed.org/-/media/publications/working-papers/2026/wp2026-09.pdf
- Oddsshopper core CPI verdict: https://www.oddsshopper.com/articles/prediction-markets/core-cpi-model-verdict ; Kalshi economic markets explainer: https://www.oddsshopper.com/articles/prediction-markets/kalshi-economic-markets
- Dune, Kalshi/Polymarket vs FedWatch (May 2026): https://dune.com/blog/pricing-the-fed-kalshi-polymarket-cme-fedwatch ; 2025 cut path: https://dune.com/blog/how-prediction-markets-priced-2025-fed-cut-path
- Kalshi Liquidity Provider Program: https://help.kalshi.com/en/articles/15410219-liquidity-provider-program ; Market Maker Program: https://help.kalshi.com/en/articles/13823819
- Jump Trading stakes: https://www.casino.org/news/jump-trading-taking-small-stakes-in-kalshi-polymarket/
- Kalshi gas markets: https://kalshi.com/markets/kxaaagasmax ; CFTC filing: https://www.cftc.gov/filings/ptc/ptc11062649171.pdf
- EIA gasoline predictability working paper: https://www.eia.gov/workingpapers/pdf/bkl042015_eia_071515.pdf ; OilPriceAPI (vendor blog): https://www.oilpriceapi.com/blog/why-are-gas-prices-going-down-november-2026
- Kalshi API spot checks (public, read-only): https://api.elections.kalshi.com/trade-api/v2 (series KXAAAGASD, KXCPI, KXPAYROLLS, KXAAAGASCDOH, series metadata)
