# Politics and elections (Kalshi "Politics" + "Elections")

## Verdict
- Alpha potential score: 2.5/5
- Testability with free data: 3.5/5
- Bottom line: The headline election markets (House/Senate/governor/president, 2028 nominee) are deep, well calibrated at short horizons, and priced off polls, models and a sharp crowd, so a retail taker has no forecasting edge there. Kalshi's own tally had the favourite winning 479 of 487 resolved 2026 races, and markets roughly tied polls. The better targets are (a) the many **recurring mechanical series** (RCP/VoteHub approval averages, weekly Truth Social post counts, weekly executive-order counts, nomination counts, golf/gaggle/interview yes-no) where the settlement source is public and can be modelled, (b) **primary elections**, where a run of 2026 upsets hit favourites priced at 75-95%, and (c) **maker-side quoting** in long-dated and thin down-ballot markets, where the literature shows longshot overpricing (a consistent -16% to -46% on Polymarket political contracts under 10c). Counterweights: election volume is lumpy and fell sharply from 2024, taker fees at 50c are 1.75c, insiders are active in the "will X happen/leave" markets, and there is no published evidence of a net-of-fee retail edge in politics. I rate it a mid-table category, most interesting for the recurring-series idea.

## Market structure and liquidity
**Scale (evidence).**
- Kalshi lists about 2,850 series under "Politics" and about 2,800 under "Elections" (API spot-check, 2026-12-13). Almost all are one-off or custom-frequency, and almost all use the standard quadratic taker fee (multiplier 1). Only a handful of series have multiplier 0.
- Pew (2026-11-20): 2026 midterm trading on Kalshi + Polymarket was about $2.69B, against $8.46B in 2024 and $0.89B in 2025. Congress was 70%, governors 24%, other state/local 6%.
- There were about 34,000 election markets traded in 2026 (about 2,300 in 2024). Nearly half had under $1,000 volume, and 90% of volume sat in 1,087 markets.
- Cumulative political volume since July 2024: Kalshi $5.7B against Polymarket $31B. Polymarket politics runs about $2B per month in 2026, Kalshi under $300M per month. Politics is about 4% of Kalshi volume (sports about 80%) but about a third of Polymarket volume.
- 2028 markets are the deepest standing book: 2028 Democratic nominee (KXPRESNOMD) showed about 360M contracts cumulative volume across 87 candidates, 1-cent spreads on the top names, 2028 winner (KXPRESPERSON) about 129M. Pew puts 2028 presidential trading at about $3.1B across both venues.

**Recurring, mechanically settled series (my API spot-check, 2026-12-13, about 22 requests).**
- `KXTRUMPAPPROVE` (daily RCP approval, bracket "exactly X.X" plus above/below). Resolution: the "Approve" figure in the RCP Average row at about 1 PM ET. Per-event volume was 5k to 30k contracts per bracket per day; the live book was 1-5 cents wide on the thin brackets and about 2 cents on the modal bracket (38.5 at 30/32).
- `KXAPRPOTUS` (weekly RCP), `KXTRUMPVH` (weekly VoteHub approval), `KXGENERICBALLOTVOTEHUB` (weekly generic ballot, 3k-17k contracts per event), `KXTRUMPFAV`, plus legacy 538 series (538 was shut down in 2025, so check which are still live).
- `KXTRUTHSOCIAL` (weekly Trump Truth Social post count): 200k-400k contracts per week in Nov-Dec 2026. Daily version `KXTRUTHSOCIALD`: 9k-29k per day.
- `KXEOWEEK` (executive orders this week): 60k-170k per week. `KXTRUMPNOMNUM` (nominations sent to Senate per week): 20k-110k per week. `KXTRUMPGOLFD`: about 2k-34k per event. Others: gaggles, press lids, interviews, photos, pardons, state visits, shipping-lane traffic (Hormuz, Suez).
- Notional per series-week is therefore roughly tens of thousands of dollars, not millions. That is fine for a retail-size account and too small for a big shop, which is a feature.

**Who trades.** Retail partisans on headline races, a few large wallets (ACDC found the top 1% of Polymarket wallets did 70% of congressional volume), quant/market-maker firms on the liquid books, and insiders or "informed locals" on official-action and local-race markets.

**Sample size.**
- Mechanical recurring series: roughly 52 weeks x several brackets, or 365 days, per series per year. That is a good sample.
- Elections: November 2026 just happened and is now history. Next big cycle is the 2027 off-year (small; in 2025 the NYC mayor race was about 75% of off-cycle volume), then 2028 primaries. Primaries (March-September 2026) give a few hundred resolved Kalshi events with thin books.

**Fees/incentives.** Kalshi's help page says maker fees exist only "in some cases". I could not confirm whether politics series charge maker fees, because the fee-schedule PDF did not load. Check the `fee_type`/`fee_multiplier` fields and the fee schedule page before sizing anything. Kalshi pays about 3.5% APY on cash and positions (help center; was 4.05% at launch), which blunts the lockup cost of long-dated NO positions. Polymarket pays 4% on some long-dated political positions. Kalshi's liquidity incentive program (filed with CFTC, now the "Designated Liquidity Provider Market Making Program", periods through 2027-12-01) is mostly for designated providers; not clear it helps a retail account.

## Efficiency prior (outside prices/forecasts)
- Headline races: polls, forecasting models (Silver Bulletin, Cook, etc.), and other venues (Polymarket, PredictIt). Kalshi and Polymarket agreed to about 1pt pre-election (House D win: 93.3% against 94.5%; Senate 75.0% against 75.5% at 6pm ET Nov 3, RotoWire). Brier on House 0.0045 (Kalshi) against 0.0030 (Polymarket). That's a tie in practice.
- Approval averages: the settlement variable is a deterministic average of publicly posted polls, so the outside "prior" is the set of scheduled poll releases. The mispricing question is purely whether the market models the poll calendar and RCP's inclusion windows.
- Count and activity series (Truth Social, EOs, nominations): outside data are the Truth Social archive, the Federal Register API (EOs) and Congress.gov (nominations). Anyone can model these.
- Elections: results feeds (AP, state secretaries of state, NYT needle) are free but the speed race is against pros.
- Primaries: sparse public polling, so the prior is weaker, and markets partly anchor on endorsements and coverage.

## Literature and evidence (cited, dated)
**Classic election-market literature (carries over weakly).**
- Berg, Forsythe, Nelson, Rietz (IEM, 2008 handbook chapter) show IEM beat polls in vote-share terms in the 1988-2004 US presidential cycles. Rothschild and Sethi (2016, J. Prediction Markets, Intrade 2012) found most directional traders bet consistently one way and documented wishful thinking plus one suspected manipulator, with a persistent Intrade/Betfair gap on Romney. SSRN 2322420.
- Erikson and Wlezien (POQ 2008; Electoral Studies 2012): once polls exist, prices add nothing beyond polls; modern markets mostly track polls. So the edge, if any, is in the mismatch, not in forecasting.
- Rothschild and Wolfers (2011, "Forecasting elections: voter intentions versus expectations", SSRN 1884644): "who do you expect to win" questions beat "who will you vote for", with over 90% weight on expectations in the optimal blend. A reason crowd-priced markets are accurate and hard to beat.
- Rothschild and Pennock (2014, Algorithmic Finance): misalignment among logically related contracts clusters at high-information moments; price support extends beyond the visible book.
- Page and Clemen (2013, Economic Journal 123): prices are well calibrated near expiry but biased toward 50% at long horizons; profit from this requires a low discount rate. This is the mechanism behind the "buy longshot NO" idea. Kalshi's interest on positions improves the discount-rate problem.
- Tsang and Yang (arXiv 2603.03136, Mar 2026): on-chain study of Polymarket 2024. The French whale episode (Chainalysis: about 9-10 linked accounts, about $83.5M profit) was absorbed through counter-flow, not price dislocation. Cutting et al. (arXiv 2507.08921, Jul 2025, Vanderbilt): Polymarket beat 538 averages in 2024 swing states, though the evidence is descriptive.

**Kalshi/Polymarket-era evidence.**
- Bürgi, Deng, Whelan (CESifo WP 12122, rev. Jan 2026; GWU WP 2026-001, Feb 2026), over 300k Kalshi prices, 2021-2025. Average return -20% before fees (-22% after). Contracts under 10c lose over 60%. Makers average -12.0%, takers -31.5%; makers buying 50c+ contracts earn about +2.6% before fees and +1.9% after. Politics is one of the weaker categories: the price-slope coefficient is 0.022 (not significant) against 0.034 overall, i.e. politics shows less FLB on Kalshi, though the constant is still -1.9. Bias is shrinking in 2025.
- Le (arXiv 2602.19520, Feb 2026), 64.7M Kalshi trades and 227.6M Polymarket trades through 2025: politics is the outlier in calibration. Prices are compressed toward 50 (intercept +0.15; slopes 1.5-1.8 beyond 6 hours on Kalshi, 1.31 on Polymarket). Example: a 70c political contract a week out behaves like about 83%. The slope is bigger on large trades (1.74) than on 1-contract trades (1.19) on Kalshi but not Polymarket. Caveats: the paper does not model fees, run a backtest or split maker/taker; slopes are in-sample; the "bilateral cancellation" explanation is a hypothesis. A single author preprint, so treat with care.
- Cardozo and Rivero-Wildemauwe (arXiv 2609.12878, Sep 2026), 588M Polymarket trades: political purchases under 10c lose 16.3% (equal-weight by market) or 46.2% (dollar-weighted); purchases at 90c+ earn +1.0% to +1.4%. FLB is "robust in Crypto and Politics" and absent in Sports. The grouping matters (longshots lose 6.3c per dollar overall by contract but gain 4.1c when grouped by parent event). This is the most relevant to our question, and it points at selling longshots. Note +1% on 90c+ contracts is below the risk-free rate if the contract is long-dated.
- Midterm accuracy: Kalshi research (self-published) reports Brier 0.040 three months out down to 0.016 at poll close. Reason (2026, Jacob James Rich): on 357 clear polls, polls 81.8%, Polymarket 81.0%, Kalshi 80.4%; markets called 341 of 344 House races with no public poll. Markets missed Iowa Senate (Kalshi only), SC Senate, TX governor, Mississippi Senate, Kansas governor. Three of the five misses were high-volume, so volume does not guarantee accuracy.
- Primaries (anecdotal, selected-for-newsworthiness): Wisconsin Dem governor (Aug 2026) at about 95% on both venues lost by under half a point (Fortune, 2026-08-13). LA mayor: Spencer Pratt at about 75% to advance, finished third. KY-4: Massie at about 78% two weeks out, lost. Texas GOP Senate primary missed (Bloomberg, 2026-03-04). Selection bias is obvious (nobody writes about the 95% favourites that won), but this is where Kalshi's own accuracy (98%) comes mostly from generals.
- Election-night timing: RotoWire shows House odds at 97.3% (Kalshi) and 98.2% (Polymarket) at 7pm ET, above 99% by about 10pm and about 3 hours before the AP call; the Senate moved +13 to +15 points between 6pm and 7pm. The 2024 Polymarket market also called Trump hours before networks. So the markets reprice well ahead of the news; there is no known slow lane in the headline contract.
- Insider/integrity: January 2026, a Polymarket account turned about $32.5k into over $400k on "Maduro out by Jan 31" at 5-6% (NPR, Axios, Fortune). Kalshi fined and suspended three congressional candidates for betting on their own races (Apr 2026) and says it opened about 200 insider investigations in Feb 2026. Rep. Torres introduced the Public Integrity in Financial Prediction Markets Act of 2026 (status unknown). Polymarket's UMA dispute system has had large-wallet concentration and contested resolutions (Iran peace-deal market, over $120M; more than 1,150 disputed markets in 2026 per secondary reports).

## Candidate edges (ranked)

### 1. Model-driven trading in recurring mechanical series (RCP/VoteHub approval, Truth Social counts, EO counts, nominations)
- Mechanism / counterparty: Recreational traders and thin quant coverage on series where Kalshi creates a new event every day or week. The settlement variable is a function of public data (RCP's poll table with its inclusion windows; Truth Social archive; Federal Register; Congress.gov) plus a known release calendar. Counterparties are retail guessers reading the "trend". Edge is that RCP only moves when a poll enters or ages out, so "exactly 38.5" is mostly a question of which pollsters publish before the 1 PM ET snapshot. For counts, one models a weekly rate with day-of-week, travel schedule, and platform outages (conjecture; no backtest found in the public sources I checked).
- Taker or maker: Both. Model prices let us take when the gap exceeds fee + spread, otherwise rest at fair value. These brackets are discrete and often 2-5c wide, so maker quotes on fair-value-plus-edge are plausible.
- Free data: RCP poll table (scrape forward daily; Wayback for history), pollster release calendars, Kalshi trades and candles (the settled RCP value on every past event gives the series itself), Truth Social archive mirrors (the Roll Call/Factbase archive is the Kalshi source for counts; counting rules matter: reposts and quote posts count per Kalshi rules), Federal Register API, Congress.gov API.
- Test on Kalshi history: Pull all settled markets for `KXTRUMPAPPROVE`, `KXAPRPOTUS`, `KXTRUMPVH`, `KXTRUTHSOCIAL(D)`, `KXEOWEEK`, `KXTRUMPNOMNUM`. Build the model from information available at t-24h, t-6h and t-1h. Compare Brier and log-loss against the market mid at the same timestamps, using the same walk-forward holdout and the same timestamp discipline we used for NBA and MLB. Then simulate fills, with taker fee ceil(0.07 C p (1-p)) and a conservative maker fill rule.
- Rough size and capacity: weekly count series trade 100k-400k contracts per event; daily approval brackets about 5k-30k contracts per event. If a model gains even 2-3 cents per contract on 1-2k contracts per event, that is a few $ hundred per week at best. Capacity is tens of thousands of dollars per month at most. It does not scale, which also means big firms may ignore it.
- Why it might be fake: The mentions pilot already showed Kalshi picks topical strikes and the market prices them well (Brier 0.149 against our 0.203); these series are likely similar. Daily/weekly series have heavy volume for a reason: pro market makers exist on them. RCP can change source/inclusion rules or the page markup, and Truth Social counts have platform-count ambiguities (deleted posts, outages). Latency on RCP is a race we can lose.

### 2. Maker quoting in long-dated and tail-heavy political books (2028 nominee/winner, party control, "who will be X" fields)
- Mechanism / counterparty: Retail buys longshots as lottery tickets; Polymarket data show political contracts under 10c lose 16-46% and 90c+ gain 1-1.4%; Le finds political prices at long horizons compressed toward 50%. Resting offers that sell YES on tail candidates (buying NO at 92-99c) and bids on favourites collect the bias from takers. The time-value penalty is partially offset by Kalshi's 3.5% interest on collateral.
- Taker or maker: Maker. As a taker, the fee at 90c is 0.63c rounded up to 1c, which eats the whole +1% edge.
- Free data: Kalshi full trade history for `KXPRESNOMD`, `KXPRESNOMR`, `KXPRESPERSON`, `KXPRESPARTY`, `KXNEXTSPEAKER` and similar, order book snapshots going forward, plus Whelan/Cardozo-style calibration tables by price bucket and horizon.
- Test on Kalshi history: Use resolved long-dated political events (2024 cycle nominees, 2025-26 appointments, "will X leave office by"). Compute realised return by price bucket and time-to-resolution, separately for maker-side and taker-side trades (Kalshi trades are tagged with taker side). Subtract maker fee if any. Then model capital lockup at 3.5%.
- Rough size and capacity: huge books (hundreds of millions of contracts) but the per-position edge is 1-3% and capital is locked for months or years; with $10k-50k we can hold a few hundred dollars of expected profit per year per $10k at best, offset by the risk-free rate we forgo.
- Why it might be fake: Whelan finds politics on Kalshi has the weakest FLB (slope not significant); the 2028 field markets are the shape where the Polymarket aggregation caveat applies (grouping by parent event flips the sign of the average longshot return). Maker fills on tail NO sides are the ones adverse selection hits (a candidate gets news and the stale offer is lifted). A single event with an unexpected nominee (a "Mamdani 2025" style surprise) can wipe out many years of 1% gains: this is picking up pennies.

### 3. Primary-election favourites at 85-97c (overconfidence in low-information races)
- Mechanism / counterparty: Primaries have few polls, noisy turnout, late-count surprises and heavy name recognition effects; traders may anchor on a single poll or endorsement. The 2026 record (Wisconsin 95%, KY-4 78%, LA mayor 75%, Texas GOP Senate) suggests favourites in thin primary markets were priced as if general-election-quality information existed. Counterparties are partisans and fans who bet on the "obvious" candidate.
- Taker or maker: Taker on the underdog side when the favourite is above about 90c, or maker bids on underdogs at 5-15c. At 5-10c taker fee is 0.3-0.6c, small relative to a possible 2-4c miscalibration if it exists.
- Free data: Kalshi history for primary series (`KXVAPRIMARY`, `KXKYPRIMARY`, `KXNYPRIMARYCOMBO`, `KXGAPRIMARY1R`, state-level `GOV`/`SENATE` primaries), plus Ballotpedia/state results to verify outcomes.
- Test on Kalshi history: Take every resolved primary market with a pre-election favourite, bucket by price 7-14 days and 1 day before, compute realised win rates against price for favourites at 80-97c, compare against general-election markets and against poll-implied probabilities where polls exist. Need at least 100-200 independent races to say anything; I do not know the count and it is possible the data are too small.
- Rough size and capacity: Per race maybe $5k-$100k of volume; at best a few hundred dollars per edge-race for retail; total maybe a few thousand dollars per year in a good year.
- Why it might be fake: Pure selection bias in the anecdotes; 95% favourites lose 1 in 20 by definition. Sample is small and clustered in a single year (2026, a wave year). Fat-tail risk is symmetric until proven otherwise, and the underdog side is the longshot side where FLB says you lose.

### 4. Second-order election-night markets (vote-share, margin, turnout, county brackets) priced off live counts
- Mechanism / counterparty: Kalshi lists many derivative markets (`KXVOTEPERCENT...`, `MOV`, `KXTALARICOCOUNTIES`, `KXCLOSERAK...`). The headline chamber contract reaches 97-99% within hours, but bracketed margin markets need a count-aware model and are thinner. A trader with a fast free feed (AP-like state SOS JSON, county returns) and a model of remaining-vote composition could reprice faster than the crowd.
- Taker or maker: Taker, event-driven; maker only to stale quotes.
- Free data: State secretary-of-state live result feeds, MIT Election Lab historical county data, prior-cycle early/late vote composition.
- Test on Kalshi history: 1-minute candles for election-night events in Nov 2024, Nov 2025 and 2026 primaries/general; replay the model with timestamped county returns (need archived snapshots, which is the hard part). Test whether prices lag a count-based posterior by more than fee + spread.
- Rough size and capacity: Few nights per year; a good night might be $1k-5k; capacity limited by thin books.
- Why it might be fake: The Wisconsin primary count was slow and the market could not know, but neither could we. Pro desks watch feeds. Replaying needs archived live feeds we may not have. Data-timestamp risk (our biggest historical source of fake edges). Few independent nights.

### 5. Thin down-ballot / local election books as a maker (market-making with wide spreads)
- Mechanism / counterparty: About 34k election markets, half with under $1,000 volume; spreads are many cents. A maker quoting both sides around a model price (poll, prior-cycle result, partisan lean) collects spread from retail. Kalshi's maker fee is probably zero on many of these (unverified).
- Taker or maker: Maker.
- Free data: Kalshi order books (forward snapshots), Ballotpedia, Cook PVI-style priors, MIT data.
- Test on Kalshi history: from trade history only, estimate fill rates and post-fill drift for hypothetical quotes at mid +/- k cents on thin markets (expect heavy adverse selection: Whelan says winners among makers are the better-informed ones; our own sports result was +2-3% gross, about -4 points from adverse selection).
- Rough size and capacity: Tiny per market; maybe a few hundred dollars per month across many markets, at a heavy operating cost.
- Why it might be fake: Informed local traders and candidates themselves (Kalshi suspended three congressional candidates in 2026) are exactly who fill you. Capacity is small.

### Lower-priority notes (not ranked)
- Cross-venue (Kalshi, Polymarket, PredictIt): Gaps of 5-10c have been reported on proposals and ballot measures (anecdotal, promoter-written), PredictIt's $850 cap and 10% profit fee limit it, and our sports finding was 1c agreement. Skip unless a bot already exists.
- Timing of SCOTUS/court markets: markets priced the tariff case near 25-30% after oral arguments, and the Chicago Law Review notes that was sound. No evidence of a retail edge and leak risk is the main thing.

## Red flags
- **Insider/manipulation:** Maduro bet (Jan 2026); official-departure, cabinet and "who will X nominate" markets are where insiders sit, and Kalshi's own enforcement found candidates trading their own races. Makers resting in these books are the natural victim. Rule changes (Torres bill, state suits against Kalshi/Polymarket, e.g. NY and Wisconsin) can change market availability.
- **Resolution ambiguity:** Polymarket's UMA process has concentrated voters and several high-profile disputes (Iran peace deal, MicroStrategy, UFO). Kalshi decides its own rulings, which is more predictable but not appeal-able. Count series depend on definitions (reposts, deleted posts) and sources that can disappear (538 was shut down in 2025).
- **Small samples:** Real election nights are a handful per year. Primaries are clustered in one wave year. Midterm volume was a third of 2024. 2026 results may reflect a wave year; the Kalshi 98% accuracy figure is self-reported.
- **Capacity:** Every recurring series is tens of thousands of dollars per week at most.
- **Competition:** Market makers are active on the liquid election and approval books; Polymarket's top 1% of wallets do about 70% of congressional volume.
- **Source quality:** Many 2026 secondary articles (RotoWire, aggregators, "arbitrage" blog posts) are promotional; I flagged where numbers came from a summarising tool. Le (2026) and Cardozo (2026) are preprints, not yet peer reviewed.
- **Fees:** Taker fee is about 1.75c at 50c, which wipes out edges below about 2-3%. I could not confirm maker fees on politics series.

## Sources (URL list)
- https://www.pewresearch.org/short-reads/2026/11/20/how-the-2026-midterms-played-out-on-kalshi-and-polymarket (and /2026/05/27/trading-volume-on-prediction-markets-has-soared-in-recent-months/)
- https://www.rotowire.com/article/prediction-market-news-how-accurate-were-the-2026-midterm-markets-145240
- https://reason.org/commentary/prediction-market-versus-poll-performance-in-the-2026-midterms/
- https://kalshi.com/research/publications/midterms-calibration-and-accuracy (not fully read; HTTP 429) and https://kalshi.com/research/publications/polls-models-and-markets-2026-midterms
- https://fortune.com/2026/08/13/prediction-markets-reputation-surprise-result-wisconsin/
- https://www.bloomberg.com/news/articles/2026-03-04/prediction-markets-picked-talarico-but-missed-on-texas-gop-senate-primary (headline only; HTTP 403)
- https://www.ifo.de/DocDL/cesifo1_wp12122.pdf and https://www2.gwu.edu/~forcpgm/2026-001.pdf (Bürgi, Deng, Whelan)
- https://arxiv.org/html/2602.19520v1 (Le, 2026)
- https://arxiv.org/pdf/2609.12878 (Cardozo and Rivero-Wildemauwe, Sep 2026)
- https://arxiv.org/html/2507.08921v1 (Cutting et al., 2025); https://arxiv.org/html/2603.03136v1 (Tsang and Yang, 2026)
- https://papers.ssrn.com/abstract=1884644 (Rothschild and Wolfers); https://papers.ssrn.com/abstract=2322420 (Rothschild and Sethi)
- https://people.duke.edu/~clemen/bio/Published%20Papers/45.PredictionMarkets-Page&Clemen-EJ-2013.pdf (Page and Clemen)
- https://ideas.repec.org/a/ris/iosalg/0007.html (Rothschild and Pennock)
- https://statmodeling.stat.columbia.edu/wp-content/uploads/2024/08/Erikson-and-Wlezien-Electoral-Studies-2012-1.pdf and the 2008 POQ version
- https://www.npr.org/2026/01/05/nx-s1-5667232/polymarket-maduro-bet-insider-trading ; https://fortune.com/2026/01/12/polymarket-kalshi-insider-trading-prediction-markets-cftc-torres-titus-venezuela/
- https://www.ksat.com/news/politics/2026/04/22/kalshi-fines-and-suspends-3-congressional-candidates-for-wagering-on-their-own-elections/
- https://financemagnates.com/fintech/polymarkets-arbitration-model-faces-conflict-of-interest-questions ; https://www.theblock.co/post/405117 (UMA disputes)
- https://help.kalshi.com/en/articles/13823805-fees ; https://help.kalshi.com/en/articles/13823851-liquidity-incentive-program ; https://help.kalshi.com/en/articles/13823847-apy-on-kalshi
- https://www.theblock.co/post/324996/french-polymarket-whale-us-election-profit-france-ban
- Kalshi public API, spot-checked 2026-12-13: /series?category=Politics|Elections, /markets?series_ticker=KXTRUMPAPPROVE|KXAPRPOTUS|KXTRUMPVH|KXTRUTHSOCIAL|KXTRUTHSOCIALD|KXEOWEEK|KXTRUMPNOMNUM|KXTRUMPGOLFD|KXPRESNOMD|KXPRESNOMR|KXPRESPERSON|KXPRESPARTY|KXNEXTSPEAKER
