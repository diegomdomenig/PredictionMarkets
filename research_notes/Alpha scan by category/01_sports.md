# Sports (beyond pre-game / in-play game winners)

## Verdict
- Alpha potential score: 2.5/5
- Testability with free data: 4/5 (Kalshi history is full and free; the outside benchmark is the weak link, because Pinnacle's public API closed in July 2025)
- Bottom line: Sports is where the volume is (about 70-80% of Kalshi, Pew/Sacra/Becker), and takers lose almost everywhere. That is the mirror image of an opportunity for makers, and the evidence says makers as a class do earn money (Becker: about +2.7% at 50¢; Bartlett: sports and single-name markets pay makers about twice as much per contract). But the two biggest pools of that profit are closed to us or crowded. Parlays/combos (now about 50-68% of Kalshi volume) are made through an RFQ API by Susquehanna, White Swan, Novig's Manhattan Athletic Group, DraftKings, FanDuel and others, and the cash app cannot make them. Liquid game lines and the big props have 1¢ spreads and professional makers. What is left for a retail-sized maker is the long tail. Kalshi lists about 4,400 sports series. College basketball spreads and totals quote 8-11¢ wide with almost no open interest, and so do many props alts, small leagues and futures ladders. That tail is real, testable, and low capacity (hundreds of dollars a day, not thousands). The cleanest non-maker idea is long-horizon futures. Sports prices look underconfident (longshots too high) beyond one month to resolution, which fits the long-horizon favourite-longshot literature. The catch is capital lockup. I would rank the tail-market maker as the best follow-up, with the futures bias second. I would not put effort into taker strategies, sportsbook-lag arbitrage on props, or becoming a parlay maker.

## Market structure and liquidity
Evidence
- Scale. Kalshi hit about $14.8B monthly notional in April 2026 and over $10B on single NFL/college weekends. Notional counts both sides of combos, so it overstates real dollars at risk. Taker-only combo volume was about $6.7B in the month Aldrin measured (Covers, Oct 2026). Sports is about 80% of Kalshi volume and 39% of Polymarket's (Pew). Kalshi has about 74-81% of US prediction-market volume, and Polymarket US is growing fast (Sacra, Sigma). Novig launched a sports prediction exchange on Aug 4, 2026 and did over $125M notional in week one (Covers).
- Combos. Launched Sept 2025. Parlays were about 22% of volume in April 2026, about 50% during the World Cup and 68% in October (Sacra). About 96% of combo legs are sports (Aldrin via Covers). Combo markets are made through RFQ: the taker asks for a quote, makers answer privately, and the taker picks one. Makers are described as professional or institutional. Named in the press: Susquehanna, White Swan, Manhattan Athletic Group (Novig), DraftKings, FanDuel, and small one-or-two-person shops specialising in cricket, soccer and similar niches (Covers, Oct 2026). Making parlays is not available in the Kalshi app or website (InGame). It is open through the API: the RFQ docs describe REST/FIX/WebSocket maker flows, a "Market Maker" API tier, and all combo markets are "high volatility markets" with 3 s to confirm a quote and 1 s to execute (docs.kalshi.com).
- Who wins. InGame (Nov 3, 2026, from Kalshi public data) reports parlay takers lost about $609M before fees and about $400M in fees since launch (about $1.0B total). Makers made about $520M after fees. About $580M of taker losses were on non-correlated parlays and $425M on correlated ones (same-game, or the same team in several legs). The loss rate rises with longshot-ness (parlays under 0.1%: $13.3M lost on $15.7M staked). A Gambling Insider rebuild for July 14-27 shows YES-side buyers lost 35¢ per dollar (16.6¢ excluding the World Cup final day) while NO-side takers gained 21¢. The NO side is contaminated by early exits and cash-outs: 40% of NO volume was within an hour of settlement on a sample day.
- Costs for takers. Rotowire/Citizens: Kalshi's implied vig on NFL single-game lines is about 4.3-4.4%, in line with FanDuel (4.4%) and below DraftKings (4.5%). On parlays Kalshi was worse (23.8% vs 22.0%) and sportsbooks priced multi-leg bets better.
- Combo book quality. ParlayMarket (Princeton/Kaleidoscope, arXiv 2603.22596, Mar 2026): on the 2026-03-07 NBA slate, base markets averaged a 5.1¢ spread and combo markets 11.9¢. RFQ quotes can be incoherent. Example: a 2-leg parlay on an 82¢ leg and a 14¢ leg got a best quote of 80¢, which violates the Fréchet upper bound (a parlay cannot be worth more than 14¢). Their replay had RFQ-style fills with an 82% win rate and 52% ROI. I treat that as an in-sample replay by authors selling a market-making design.
- Props. Kalshi added NBA player props (points, rebounds, assists, threes, steals) and NFL props (yards, receptions, TDs). Early NBA coverage was about 50 players (Front Office Sports, Oct 2026). Trades are capped at $10,000 for individuals.
- Fees. Taker 0.07·C·P(1-P). Maker fees (0.0175 coefficient) exist on only about 129 of about 12,700 series, and 106 of those are sports series (OddsShopper audit, July 2026). Kalshi paused maker fees on NFL combos around Sept 1, 2026 (Deadspin). Always check the current fee schedule per series.
- Incentives. CFTC filings and kalshi.com/incentives describe a Liquidity Incentive Program (a maker needs more than 0.5% of a series' maker-side effective volume in the month to qualify for the rebate, and rebates are capped at fees collected), a "Designated Liquidity Provider Market Making Program", a Combo Incentive Program, and a FOOTBALLSTATS fee-share program (Aug 2026). The filings I saw conflict on dates and names, so I have not pinned down which is live. Open item: read the live program terms before sizing anything. The 0.5% hurdle is the interesting part. In a thin series it is a small absolute volume.

My own spot checks (Kalshi public API, Dec 13, 2026, about 30 read-only calls, one snapshot, pre-game and days ahead, quoted markets only; "OI" = open interest in contracts)

| Series | Markets seen | Median spread | Median OI | Note |
|---|---|---|---|---|
| NBA game winner | 64 (8 games) | 2¢ (each side listed) | 496 | 2.7M contracts traded in 24h |
| NBA spreads | 132 | 1¢ | 1,161 | 0.56M contracts 24h |
| NBA player points | 200 | 1¢, but 188 of 200 have quotes at all | 267 | 0.36M contracts 24h; alts like 10+/15+ show 15-35¢ gaps |
| NHL game | 16 | 1¢ | 4,984 | |
| NCAAF game | 84 | 2¢ | 2,913 | |
| NFL receiving yards | 200 | 3¢ (p75 14¢) | 109 | wide at the tails |
| College basketball game | 200 | 3¢ (p75 7¢) | 19 | most near-dated games show zero volume |
| College basketball spread | 200 | 8¢ (p75 13¢) | 0 | full ladders ("wins by over 5.5/10.5/15.5...") |
| College basketball total | 200 | 11¢ (p75 17¢) | 0 | |
| Bundesliga game | 27 | 2¢ | 11 | about 4,600 contracts 24h |
| La Liga game | 33 | 2¢ | 260 | |
| EuroLeague game | 20 | 4¢ | 0 | 531 contracts 24h |
| PGA Masters 2027 winner | 52 | 0-1¢ at the top, wide for longshots | about 62k | sum of bids 0.85, sum of asks 1.02 |

Several series that matter for the "lower-tier" idea had zero open markets today: tennis Challenger, Argentine league, Spanish ACB, K-League spreads, MLS corners. That is a seasonal and coverage point, not proof of no demand. Kalshi's category pages show ITF doubles at under $1,000 volume and cricket/esports matches at $50-$1,000, and Grand Slam futures at about $450K.

The player-prop rulebook says: "If a player is inactive, or active but never takes the court, the market settles to a fair price." That removes the scratch risk from the standard "player doesn't play" outcome, but it adds a settlement-price ambiguity (see Red flags).

## Efficiency prior (outside prices/forecasts)
- Game lines: US books (DraftKings, FanDuel, Pinnacle, Circa) and Betfair set the benchmark. Our own earlier work found Kalshi and Polymarket pre-game prices calibrated at the mid and within about 1¢ of each other.
- Props and spreads and totals: priced off the same sportsbook lines by makers who run their own models. Kalshi props' edge over sportsbooks depends on the de-vigged book number versus the fee-adjusted Kalshi price (OddsShopper), and no study of lag was found. I found no published lead-lag study between Pinnacle (or any book) and Kalshi for props. That absence is itself a flag that nobody credible has shown a lag edge.
- Sharp benchmark access: Pinnacle's public API closed in July 2025 (vendor report), so free Pinnacle history is gone. Free-ish substitutes: the-odds-api free tier (500 credits a month; Pinnacle on the free tier not confirmed, historical odds cost extra), scraped OddsPortal (terms-of-service risk), Betfair Exchange prices, and (my recollection, not checked this session) the public ESPN scoreboard JSON that embeds a book's spread/total. A weak caveat from one Substack analysis: Pinnacle's closing line has become less predictive in top European leagues because arbitrageurs push it. That is unverified.
- Futures: sportsbook futures carry large overrounds, and Kalshi's single-outcome contracts look cheaper on the top names (OddsShopper NFL MVP snapshot, Aug 2026: Kalshi cheapest on Allen/Jackson/Maye). That is a vendor snapshot, not a calibration test.

## Literature and evidence (cited, dated)
- Levitt, Economic Journal 114(495), Apr 2004. Bookmakers set prices rather than clear markets, and shade lines to exploit bettor biases (gross profit from 5.0% to 6.16%). Little evidence that bettors beat them. Carries over: our edge cannot be "beat the line"; it is structural. Does not carry over: Kalshi has no book, so the bias shows up as takers paying the spread to makers.
- Kaunitz, Zhong, Kreiner, "Beating the bookies with their own numbers", arXiv 1710.02824 (Oct 2017). Using the consensus of many bookmakers as the probability and betting where one book is out of line gave about 8.5% over five months on 256 real bets, then accounts were limited. Carries over as a method: de-vigged consensus is the fair-value benchmark for a maker. It does not carry over as an edge: Kalshi has no soft book to pick off, the "soft book" is us when we quote stale.
- Moskowitz, "Asset Pricing and Sports Betting", Journal of Finance 76(6), 2021. Momentum (delayed overreaction) and weaker value effects open-to-close across NBA/NFL/MLB/NHL, about one-fifth the size of financial-market effects, and not big enough to trade after costs. Implication: do not expect price-trend rules to beat Kalshi fees.
- Hegarty and Whelan, UCD WP24/03 (Feb 2024) and "Market structure and prices in online betting markets", Oxford Economic Papers 78(1), 2026. Favourite-longshot bias in books depends on market structure (monopolistic books show it, competitive ones less), and the usual test methods can be biased against finding it. Relevant to which markets might still show it: thin ones.
- Bürgi, Deng, Whelan, "Makers and Takers: The Economics of the Kalshi Prediction Market", CESifo WP 12122 (Sept 2025; GWU 2026-001, Jan 2026). Kalshi shows a systematic favourite-longshot bias, makers earn more than takers, and the average return across all contracts is about -22% after fees (UCD summary). This is across all categories, not sports only.
- Becker, "The Microstructure of Wealth Transfer in Prediction Markets" (jbecker.dev, 2026; I read a republished summary). 72M trades, sports 72% of volume. Contracts at 5¢ won 4.18%. Takers at 50¢ lost about 2.65% and makers earned about 2.66%. Before the Nov 2024 election takers were ahead of makers (+2%, -2%), and after professional market makers arrived the gap flipped. Sports pricing discrepancy 2.23 pp. The summary has an internal inconsistency in trade count, and no unique trader IDs exist, so maker/taker is a proxy for sophisticated/unsophisticated. Carries over: it is the base evidence for the user's maker hypothesis. Caution: the flip coincides with professionals entering, so the maker edge is largely theirs.
- Bartlett, "Adverse Selection in Prediction Markets: Evidence from Kalshi", Stanford Law working paper (Apr 2026). 41.6M trades. One-sided order flow predicts maker losses in single-name markets (not broad ones), yet makers earn about twice as much per contract there, because traders overbet YES in markets that mostly settle NO. Player props are single-name markets.
- Le, "Decomposing Crowd Wisdom: Domain-Specific Calibration Dynamics in Prediction Markets", arXiv 2602.19520 (Feb 2026). 292M trades. Sports is calibrated within 0.90-1.10 at 0-48 hours, but the recalibration slope is 1.24 at one week to one month and 1.74 beyond one month (slope above 1 means prices are compressed toward 50%, i.e. favourites too cheap and longshots too dear). Trade-size effects are not significant in sports. This is the main support for the futures idea. Caveat: the pooled long-horizon bucket mixes many markets and may be dominated by a few, and it measures calibration at trade time, not after fees and lockup.
- Angelini, De Angelis, Singleton, Betfair EPL (about 1,000 matches), 2022. Pre-match and in-play mispricing from a reverse favourite-longshot bias (favourites underpriced), larger after surprise goals. This echoes the long-horizon pattern above. Betfair: trader skill is persistent (top 500 traders beat the rest by about 73 bp a day the next year) and exchanges follow Glosten-Milgrom adverse selection (UEA papers). The takeaway is that skill matters more than structure on an exchange.
- Older prior from Betfair/IEM: favourite-longshot bias in exchanges is smaller than in fixed-odds books, and liquidity provision profits are dominated by speed and information. Not re-verified this session.

## Candidate edges (ranked)

### 1. Maker quoting in thin sports ladders (college basketball spreads/totals, wide props alts, small leagues), priced off a free consensus line
- Mechanism / counterparty: Pro makers focus on the liquid lines. In the tail, quotes are 8-17¢ wide and the book is empty. A retail maker posts inside the spread using a fair value from a de-vigged public line plus a margin distribution (college basketball margin standard deviation of about 10-11 points, my assumption to be fitted). Counterparty is recreational takers who overpay (Becker: takers lose 2-3% at the mid even when spreads are tight) and who overbet YES in single-name markets (Bartlett).
- Taker or maker: maker. Resting limit orders only. Maker fees are zero on most series, but check the series.
- Free data: Kalshi markets, trades and 1-minute candles (history); order book snapshots going forward; a free line source for fair value (ESPN scoreboard odds JSON, the-odds-api free credits, Barttorvik/KenPom-style public ratings, and for props free box-score history).
- Test on Kalshi history: for each NCAAMB spread/total ladder rung, reconstruct from the trade tape the prices at which resting liquidity would have been filled, tag each fill with the signed price change 5 min, 1 h and to settlement, and compute realised PnL per fill vs the final result, split into first-fill and rested-longer fills. Report adverse selection explicitly (our NBA/MLB maker study found about 4 points of adverse selection). Also check the monotonicity of the ladder as a sanity test of quote quality.
- Rough size and capacity: tens to a few hundred dollars of daily PnL at best, since the visible volume was about 148k contracts (spread) and 21k (total) in 24 hours across a whole college slate, dominated by the favourites at 1-3¢. The 0.5% LIP threshold of a series' maker volume, if the program applies, could add rebates.
- Why it might be fake: wide quotes may reflect real danger (injuries or late lines) and zero volume means you rarely get filled. When you do get filled it is because the line moved (adverse selection), exactly the pattern we saw in NBA. Fills in tail markets may be mostly informed or from other bots. Historical fill probability is unobservable (only trades, not resting orders).

### 2. Long-horizon sports futures: buy underpriced favourites / sell overpriced longshots, net of lockup
- Mechanism / counterparty: Underconfidence beyond one month (Le 2026), the standard longshot bias, and taker demand for lottery tickets on stars. Counterparty is recreational buyers of 2-10¢ outcomes (championships, MVP, Masters winner, award ladders).
- Taker or maker: either. As a maker, rest NO bids near the ask side on longshots. As a taker the cost is a spread of 1-2¢ on 2-4¢ prices, which is expensive in relative terms.
- Free data: Kalshi history for settled futures series (golf majors, season awards, NFL/NBA wins, MVP ladders, Heisman, draft picks), plus sportsbook futures only as a cross-check.
- Test on Kalshi history: bucket all settled futures by price at 30/60/90/180 days before expiry, compute realised frequency vs price, and compute return net of fee and spread by bucket, separating the top names from the tail. Clustering by event is essential, because one tournament gives about 100 correlated contracts and one winner (the effective sample is the number of events, not contracts). Then deduct the opportunity cost of locked capital (Kalshi has paid interest on balances; confirm the current rate, because I could not verify it).
- Rough size and capacity: potentially mid-single-digit % per contract, but annualised returns shrink fast with lockup. The Masters winner market already has about 62k median OI across names, so capacity is probably thousands of dollars per event.
- Why it might be fake: the Le slope comes from pooled data, and interest/lockup eats the edge; a "fair" NO on a 2% longshot earns 2% over four months, which is about 6% a year before the spread. Sum of bids/asks above 1 is not a free lunch, since the ask side includes unresolved dependence. Few independent events per year.

### 3. Coherence and correlation errors in combo (parlay) markets
- Mechanism / counterparty: RFQ quotes can break Fréchet bounds (ParlayMarket example), and makers who assume independence misprice positively correlated legs (same-game, or the same team across legs). Counterparty is another maker, or the RFQ responder.
- Taker or maker: taker on resting combo book quotes; maker only through the API RFQ tier (collateral-heavy, 1-3 s response, competing against SIG and White Swan).
- Free data: the full combo trade history from Kalshi's public API, plus underlying leg markets.
- Test on Kalshi history: (a) count combo trades with yes price above min(leg yes price at that minute) or below the Fréchet lower bound; (b) for positively correlated pairs, compare realised joint frequency with the product of marginals and with the combo price; (c) separate YES and NO side returns by leg count (the public tape allows this, though exits muddy the NO side).
- Rough size and capacity: small for pure arbitrage (quotes are often not resting orders). The structural evidence (YES parlay takers lose 15-35¢ per dollar) says the NO side is worth studying, but we only see it net of makers' own markup.
- Why it might be fake: the NO-side profit visible in data is largely makers' profit and early exits; getting that flow needs RFQ infrastructure and large collateral. Kalshi voids nothing, so one pricing mistake can cost a lot (a Bermuda Championship parlay cost one maker about $185,000, Covers). My view: study for knowledge, do not plan to trade it.

### 4. Cross-venue mismatch in thin props and spreads (Kalshi vs Polymarket US vs Novig vs book consensus)
- Mechanism / counterparty: Game winners agree to 1¢, but new venues (Polymarket US, Novig, DraftKings Predictions) may price alts and props less consistently, with different fees and incentives.
- Taker or maker: maker on one venue, hedge on the other.
- Free data: Polymarket gamma/CLOB public data, Novig public prices where available, Kalshi history.
- Test on Kalshi history: for matched prop lines, compare 1-minute mid differences net of fee. Needs forward collection because the other venues' history is thin.
- Rough size and capacity: small; both venues are thin on props.
- Why it might be fake: event definitions and settlement differ (inactive-player rules, stat corrections), and the 1¢ agreement on winners suggests the same professionals work both venues.

### 5. News-latency (injury and lineup) on props and small leagues
- Mechanism / counterparty: Official injury reports and team accounts reach prices before a retail maker can react. A retail trader can only play the other direction: pull quotes before known news windows (about 90 minutes before tip, lineup release), and not get picked off.
- Taker or maker: defensive maker logic; taker only if a scheduled release is slow to price.
- Free data: NBA official injury report, NFL injury report, team and beat-writer feeds; Kalshi 1-minute candles for the reaction.
- Test on Kalshi history: event-study of prop prices around report timestamps (watch for timestamp bugs, which killed earlier apparent edges).
- Rough size and capacity: tiny. Also our earlier in-play result (prices adjust within about 5 s) suggests the large markets react faster than we can.
- Why it might be fake: books and pro makers consume the same feeds with lower latency; I found no study showing a prop lag, and the only commentary says books reprice faster than casual users.

## Red flags
- Professional competition: Susquehanna and other firms already dominate the liquid lines and combos. Becker's maker-edge flip after Nov 2024 coincides with their arrival.
- Adverse selection: single-name markets (props, individual futures) are where Bartlett finds one-sided flow predicting maker losses. Fills in thin books may be mostly informed.
- Insider and integrity risk: players, staff and officials know injuries and lineups, and small leagues and esports are manipulation-prone. Kalshi leans on integrity vendors, but I did not verify that. Props on single players are exposed to this.
- Resolution ambiguity: inactive players settle to a "fair price" (undefined to us), stat corrections until expiration, postponement within 48 hours still counts, and combo markets with `allowed_leg_misses` fields exist in the collection data. Read each series' rules.
- Small sample: futures resolve a few times a year, so effective sample size is the number of events. Lower leagues are seasonal.
- Capacity: the tail is thin by definition.
- Regulatory: state actions against sports contracts and the "not a sportsbook" dispute (Sportico estimated at least $35M parlay fees in 2026) could change product availability or fees. Kalshi already paused NFL combo maker fees once.
- Data limits: Dune removed two Kalshi datasets from public view on May 15, 2026 (InGame), and public history has no trader IDs or resting-order data.
- Source quality: much sports/parlay coverage is affiliate or vendor content (OddsShopper, Covers, SCCG). Taker-loss figures from InGame/Gambling Insider are mixes of fees and cash-outs. Treat magnitudes as rough.

## Sources
- https://www.covers.com/industry/prediction-market-parlays-market-makers-rfq-problems-profit-potential-october-2026
- https://www.ingame.com/kalshi-parlay-taker-losses-top-1b/
- https://sccgmanagement.com/sccg-articles/2026/08/12/kalshi-combo-bettor-losses-masked-by-blended-data-against-opposing-flow/
- https://www.casino.org/news/kalshi-claims-it-isnt-a-sportsbook-but-has-made-35-million-in-parlay-fees-this-year-alone/
- https://arxiv.org/html/2603.22596v1 (ParlayMarket)
- https://docs.kalshi.com/getting_started/rfqs.md
- https://arxiv.org/html/2602.19520v1 (Le, Decomposing Crowd Wisdom)
- https://www.ifo.de/DocDL/cesifo1_wp12122.pdf (Bürgi, Deng, Whelan); https://www.ucd.ie/economics/t4media/WP2025_19.pdf
- https://www.kucoin.com/news/flash/analysis-reveals-systematic-wealth-transfer-in-prediction-markets (Becker summary; original https://jbecker.dev/research/prediction-market-microstructure, not read directly)
- https://law.stanford.edu/publications/adverse-selection-in-prediction-markets-evidence-from-kalshi/
- https://www.rotowire.com/article/kalshi-fan-duel-draftkings-prediction-market-nfl-week-10-pricing-134248
- https://www.oddsshopper.com/articles/prediction-markets/kalshi-player-props
- https://www.oddsshopper.com/articles/prediction-markets/kalshi-fee-schedule-by-market
- https://www.oddsshopper.com/articles/prediction-markets/nfl-mvp-odds-kalshi-polymarket-vs-draftkings
- https://deadspin.com/prediction-markets/trending/nfl/kalshi-pauses-nfl-combo-trade-market-maker-fees/
- https://kalshi.com/incentives/coverage ; https://www.cftc.gov/filings/orgrules/rules07152610358.pdf (incentive program filings; dates conflict)
- https://frontofficesports.com/article/kalshi-adds-nba-prop-markets-as-betting-crackdowns-surge/
- https://www.pewresearch.org/chart/sports-is-the-top-source-of-trading-volume-on-both-kalshi-and-polymarket/
- https://sacra.com/research/kalshi-at-74-percent-of-us-prediction-markets
- https://www.covers.com/industry/novigs-trading-volume-tops-125m-in-1st-week-as-prediction-market-operator-aug-19-2026
- https://pdf.arxiv.org/pdf/1710.02824 (Kaunitz et al.)
- https://www.stat.berkeley.edu/users/aldous/157/Papers/Levitt_Gambling_2004.pdf
- https://econpapers.repec.org/RePEc:bla:jfinan:v:76:y:2021:i:6:p:3153-3209 (Moskowitz)
- https://www.ucd.ie/economics/t4media/WP24_03.pdf (Hegarty and Whelan)
- https://cris.unibo.it/retrieve/8c5e3d3d-d36f-4279-b566-da91767d1a5c/information_efficiency_angelini_de_angelis_singleton.pdf
- https://odds-api.io/blog/pinnacle-api-shutdown-alternatives ; https://the-odds-api.com/
- https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=... (my own spot checks on Dec 13, 2026)
