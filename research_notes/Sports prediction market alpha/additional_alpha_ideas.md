# Additional, Less-Obvious Sources of Alpha in Sports Prediction Markets (Kalshi, Polymarket, Novig)

Scope note: this file deliberately excludes favorite-longshot bias, maker/taker returns, closing-line convergence, in-play goal latency, simple cross-venue arbitrage, fees, and data/API availability (covered by other researchers). Research current to 9 Dec 2026. Evidence tags used throughout:
- **[PEER]** = peer-reviewed journal / refereed conference
- **[PREPRINT]** = arXiv/SSRN/working paper/thesis, not (yet) refereed
- **[PRAC]** = practitioner, vendor, press, or on-chain analytics claim
- **[SPEC]** = my own hypothesis, with no direct evidence found; marked as an original research idea

No Novig-specific research was found for any section. Novig is mentioned only as a venue where the hypotheses could be tested.

---

## 1. Internal consistency across related markets (parlays/combos, ladders, futures sums, combinatorial arbitrage)

### Takeaway
This is the best-documented "new" edge. A July 2026 Kalshi study finds that cross-game combos are priced above the product of their legs: the median markup is about 3% per added leg, and combos realize 2–10 percentage points below their price. A 2025 on-chain study estimates about $40M of realized arbitrage profit on Polymarket, both within single markets and across logically linked markets. Strike-ladder monotonicity, futures-sum overround, and game-vs-series consistency in sports have **not** been studied directly. They are open, testable hypotheses.

### Cited Findings
- **[PREPRINT, 15 Jul 2026]** Moshrefi, "Prices, Probabilities, and Parlays: Systematic Bias in Sports Prediction Markets":
  - Sample: about 23M Kalshi moneyline trades, early March to mid-May 2026 (NBA 13,009,643; MLB 7,148,254; NHL 2,819,289), plus 12,639 filtered cross-game parlays with 2–11 legs (29 Apr to 13 May 2026, from 153,173 parlay trades). — [arXiv 2607.14430 (html)](https://arxiv.org/html/2607.14430v1)
  - Ratio R = executed parlay price / product of leg prices:

    | Legs | Median R |
    |---|---|
    | 2 | 0.991 |
    | 4 | 0.999 |
    | 6 | 1.013 |
    | 8 | 1.066 |
    | 10 | 1.223 |
    | 11 | 1.305 |

  - A log-median regression gives a slope of about 0.029 per leg (R² about 0.94), i.e. roughly 3% median inflation per leg. The all-legs mean is 1.028 (95% CI [1.017, 1.039]). — [arXiv 2607.14430](https://arxiv.org/html/2607.14430v1)
  - Parlay calibration curves sit 2–10pp below the diagonal: a parlay priced at 0.30 wins about 24% of the time; one priced at 0.40 wins about 30%. — [arXiv 2607.14430](https://arxiv.org/html/2607.14430v1)
  - The markup persists even when legs come from the time-to-expiry window where single legs are almost perfectly calibrated. The author concludes the markup is added at the parlay-pricing (RFQ/market-maker) stage. — [arXiv 2607.14430 abstract](https://arxiv.org/abs/2607.14430)
  - The paper computes no trading strategy or returns. — [arXiv 2607.14430](https://arxiv.org/html/2607.14430v1)
- **[PRAC, 2026]** A Gambling Insider analysis found that Kalshi combos bought at 2–10c lost roughly half the money wagered. Its expert source points to growing "leverage on mispricing" as implied probability nears zero. — [Gambling Insider, "Kalshi's Penny Parlay is the Worst Bet in America"](https://www.gamblinginsider.com/?p=180114)
- **[PRAC, 2026]** Kalshi's growth team said combos have been "very hard to market-make because of their correlation." Its cross-game parlay strategy depends on most sports events being uncorrelated. — [next.io, "Can prediction markets crack the parlay"](https://next.io/news/features/can-prediction-markets-crack-the-parlay/)
- **[PRAC, 2026]** On Kalshi, retail users can only be takers on combos, not makers. Real correlation is concentrated in same-game and same-team stacks, e.g. team-to-advance plus striker-to-score. — [OddsShopper, "Correlated Parlays on Kalshi"](https://www.oddsshopper.com/articles/prediction-markets/kalshi-correlated-parlays)
- **[PREPRINT, Mar 2026]** "ParlayMarket" proposes a correlation-aware AMM for joint contracts and tests it on historical Kalshi combo data. This implies the incumbent combo pricing does not handle correlation structurally. — [arXiv 2603.22596](https://arxiv.org/html/2603.22596)
- **[PEER, AFT 2025; arXiv Aug 2025]** Saguillo, Ghafouri, Kiffer and Suarez-Tangil, "Unravelling the Probabilistic Forest: Arbitrage in Prediction Markets":
  - They split Polymarket arbitrage into (a) market-rebalancing arbitrage within one market, where YES/NO or multi-outcome prices don't sum to $1, and (b) combinatorial arbitrage across logically dependent markets.
  - They estimate about **$40M** of realized profit, 1 Apr 2024 to 1 Apr 2025.
  - Dependencies were found using temporal proximity, text-embedding topic clustering, and LLM-extracted logical relations. — [arXiv 2508.03474](https://arxiv.org/abs/2508.03474); [LIPIcs AFT 2025](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.AFT.2025.27)
- **[PREPRINT/thesis, UC eScholarship, ~2025–26]** A UC thesis on Polymarket NBA markets reports that "structural inefficiencies on Polymarket are fleeting": arbitrage gaps close quickly. Sports volume on Polymarket reached $3.11B in 2025. I could not extract the full text, so these figures come from search snippets. — [eScholarship qt67x6v3qd](https://escholarship.org/content/qt67x6v3qd/qt67x6v3qd.pdf)

### Inferences
- **H1.1 Fade the combo, i.e. be the counterparty.**
  - Mechanism: retail-only-taker demand for lottery-like combos, plus correlation-pricing risk, lets RFQ market makers add about 3%/leg.
  - Who can harvest it: only those who can *quote* combos (Kalshi RFQ market makers, if accessible). A retail account cannot sell a combo, so the edge belongs to the counterparty.
  - Test: replicate R by leg count on a longer window. Compute realized P&L of always selling 5+ leg combos at the executed price against settlement. Control for leg correlation, using same-game vs cross-game flags.
  - Plausibility: high. Capacity: moderate, limited by combo volume and tail risk from correlated legs.
- **H1.2 Correlation mispricing in same-game combos** [SPEC]. If quotes treat legs as near-independent, positively correlated stacks are underpriced and negatively correlated ones overpriced. Examples of positive correlation: favorite moneyline plus over; QB passing yards plus WR receiving yards. Example of negative correlation: underdog moneyline plus favorite star player over.
  - Test: estimate pairwise leg correlations from historical play-by-play (nflfastR, NBA PBP). Compare combo price with the copula-implied joint probability.
  - Plausibility: medium. Sportsbooks have historically mispriced SGP correlation, but Kalshi market makers are sophisticated.
- **H1.3 Strike-ladder monotonicity and shape** [SPEC]. Examples: "wins by 3+", "wins by 7+", total-points ladders, player-prop ladders.
  - Hard arbitrage: a monotonicity violation, i.e. P(margin ≥ 7) > P(margin ≥ 3), or a ladder implying a negative bucket probability.
  - Soft arbitrage: the implied distribution is inconsistent with the moneyline, or with known key-number mass. In the NFL, margins of 3 and 7 have outsized probability.
  - Test: snapshot the full ladder plus moneyline every N seconds and fit a discrete distribution. Flag (a) violations net of spread/fees, and (b) deviations of key-number bucket mass from historical empirical frequencies conditional on the spread.
  - Plausibility: hard violations rare and fleeting; soft key-number mispricing more plausible in thin ladders. Capacity: low.
- **H1.4 Futures sum overround and stale tails** [SPEC]. Examples: championship winner, MVP, Rookie of the Year; Polymarket "negRisk" multi-outcome markets.
  - Saguillo et al. show within-market rebalancing arbitrage exists. In sports futures, the specific hypothesis is that long-tail outcomes keep stale bids/asks after eliminations or injuries, so the YES sum drifts above 100%. In that case, sell the field via NO on every outcome.
  - Test: daily sum of best-ask YES and best-bid YES across outcomes. Measure the frequency and size of sum > 1 + costs, and the time to close.
- **H1.5 Game ↔ series ↔ futures consistency** [SPEC]. Playoff series prices should equal a function of game-level win probabilities, adjusting for home court. Futures should equal a path product of series prices.
  - Test: build a bracket simulator from game moneylines and compare it with series and futures prices on Kalshi and Polymarket. The hypothesis is that futures under-react between games because attention is on game markets.
  - Plausibility: medium. Capacity: moderate in high-volume futures, e.g. NBA/NFL champion.
- **H1.6 Combinatorial-arbitrage pipeline for sports.** The Saguillo et al. LLM/embedding dependency extraction could be specialized to sports. Example: "Team X wins Super Bowl" ⊂ "Team X wins AFC" ⊂ "Team X makes playoffs". Run it across Kalshi and Polymarket simultaneously.

### Gaps
- No published study of strike-ladder (spread/total) monotonicity, futures-sum overround, or series-vs-game consistency specifically in sports prediction markets.
- Moshrefi's parlay window is only 2 weeks. Same-game combo results are not reported.
- The full text of the UC NBA thesis could not be extracted. Its quantitative findings (gap duration, insider signatures) remain unverified.

---

## 2. Behavioral and sentiment biases (momentum/hot hand, over/underinference, favorite/home/popular team, overs)

### Takeaway
Classic betting-market biases are well established in sportsbook and Betfair data, but almost none have been tested on Kalshi or Polymarket. Examples: momentum overreaction (Moskowitz), over- and underinference (Augenblick–Lazarus–Thaler), bettor preference for favorites and overs (Levitt; Simmons et al.; Paul & Weinbach). Their magnitudes are usually below sportsbook vig. They may clear the much lower costs of an exchange-style prediction market, which is the key new angle.

### Cited Findings
- **[PEER, J. Finance 2021]** Moskowitz, "Asset Pricing and Sports Betting":
  - Sample: about 120,000 contracts (NBA, NFL, MLB, NHL).
  - Momentum moves betting prices from open to close and is then "completely reversed by the game outcome", i.e. bettors overprice teams that have recently done well. Value evidence is modest.
  - The returns are small and "fail to overcome transactions costs" at sportsbooks. — [NBER conference version](https://conference.nber.org/conf_papers/f92072/f92072.pdf); [J. Finance 76(6) RePEc](https://econpapers.repec.org/RePEc:bla:jfinan:v:76:y:2021:i:6:p:3153-3209)
- **[PEER, QJE ~2025]** Augenblick, Lazarus and Thaler (over- and underinference):
  - Lab: about 500 fans overweighted early baskets by about 60% and underweighted fourth-quarter baskets by about 33%.
  - Field: the same pattern appears in over 5M Betfair transactions on 260,000 basketball, soccer, football and hockey games. Markets overreact to weak signals and underreact to strong ones, such as late-game events that should push probability toward 0/1. — [Berkeley Haas magazine, Spring 2025](https://newsroom.haas.berkeley.edu/magazine/spring-2025/the-over-under-conundrum/); [paper PDF](https://ebenlazarus.github.io/OverUnderinference.pdf)
- **[PEER, Economic Journal 2004]** Levitt:
  - Data: about 20,000 NFL wagers by 285 bettors.
  - Bookmakers take positions and set prices to exploit bettor biases. Per the AcaWiki summary, these are biases toward visiting favorites and against home underdogs. This raises bookmaker gross profit from 5.0% to 6.16%.
  - Levitt found no evidence that some bettors were more skilled than others. — [Levitt 2004 PDF](https://www.stat.berkeley.edu/users/aldous/157/Papers/Levitt_Gambling_2004.pdf); [AcaWiki summary](https://acawiki.org/Why_are_Gambling_Markets_Organised_So_Differently_from_Financial_Markets%3F)
  - A Columbia commentary describes the direction differently: money most often goes to favorites or home teams. Verify the direction against the original before using it. — [Columbia CER](https://cer.econ.columbia.edu/news/behavioral-economics-age-sportsbooks)
- **[PEER, J. Consumer Research, June 2011]** Simmons, Nelson, Galak and Frederick: NFL bettors picked favorites against the spread 89% of the time, and still 83% when told the spreads had been raised to favor underdogs. This is "intuitive bias" in choice. — [Phys.org summary (2010)](https://phys.org/news/2010-11-wisdom-crowds-prevail-football.pdf); [Data Colada](https://datacolada.org/14)
- **[PREPRINT/press, Nov 2026]** A Miami University / University of Alaska study:
  - 64.4% of money wagered on NFL totals went to overs, regardless of momentum.
  - Momentum influences totals betting more than home-team spread betting. — [Covers, 23 Nov 2026](https://www.covers.com/industry/nfl-betting-behavior-miami-university-professor-examines-the-role-of-momentum-nov-23-2026)
- **[PEER, various; summarized]** Paul and Weinbach-related work: the share of dollars bet is highest on large favorites, road favorites and high totals. — [AABRI manuscript](https://mobile.aabri.com/manuscripts/193138.pdf)
- **[PRAC]** Columnists claim unders carry a slight edge because "rooting for more scoring is more fun". This is opinion. — [Footballguys, 2023](https://www.footballguys.com/article/2023-odds-ends-wk07)

### Inferences
- **H2.1 Momentum/recency fade on Kalshi/Polymarket game markets** [SPEC on this venue]. Moskowitz's effect was too small for sportsbook vig, but exchange-style spreads on liquid NBA/NFL markets can be 1–2c.
  - Test: regress (outcome − pre-game price) on team past-N-game results, ATS streaks, and the prior game's margin vs expectation, using Kalshi/Polymarket closing prices.
  - Plausibility: medium-low. The effect is small, and sharp market makers price off Pinnacle. Capacity: high if real.
- **H2.2 Overs/props-overs bias in prediction-market totals and player props** [SPEC]. The mechanism is retail "rooting for action". On Kalshi/Polymarket the bias should show up as YES-over contracts being overpriced. The bias may be *stronger* than at sportsbooks, because prediction-market retail is younger and more crypto-native (assumption).
  - Test: calibration of over/under contracts by line, sport and prop type. Compare prices with Pinnacle no-vig unders.
  - Plausibility: medium for player props, low for main totals.
- **H2.3 Popular-team / home-fan / primetime premium** [SPEC]. Polymarket is global and Kalshi is US-retail heavy. The hypothesis is that teams with large fanbases (Cowboys, Lakers, Real Madrid, Man United) trade at a premium versus Pinnacle no-vig, and that this premium is larger in nationally televised games and in markets with more retail volume.
  - Test: build a panel of (venue price − Pinnacle no-vig) and regress on team-popularity proxies (Google Trends, social followers), TV slot and volume. A cross-venue comparison isolates a venue-specific clientele effect, as opposed to a sportsbook-wide one.
- **H2.4 Underreaction to strong late-game signals** (Augenblick et al.). This converges with Moshrefi's near-expiry calibration in section 4: prices should be too compressed toward 50% when the game state is nearly decisive.
  - Test: in-game prices against a win-probability model (e.g. nflfastR WP, NBA PBP WP) bucketed by time remaining. *Note:* this overlaps with the in-play latency topic covered elsewhere. The behavioral angle here is calibration, not speed.
- **H2.5 Weekend vs weekday / high-attention event flow** [SPEC]. Retail-heavy windows such as Sunday NFL, March Madness, playoffs and the Super Bowl may carry more mispricing. A market maker who widens less than the flow toxicity warrants profits.
  - Test: calibration and price-minus-Pinnacle residuals by day-of-week and event salience, weighted by volume.

### Gaps
- I found no published study measuring home-team, popular-team, or overs bias on Kalshi or Polymarket. A ResearchGate listing titled "Underreaction, salience, and hot-hand beliefs in sports prediction markets: Evidence from Kalshi NBA and NFL event contracts" surfaced in one search. Its abstract appeared to describe 2012–17 sportsbook data, and I could not confirm the paper exists as described: [ResearchGate](https://www.researchgate.net/publication/414405841_Underreaction_salience_and_hot-hand_beliefs_in_sports_prediction_markets_Evidence_from_Kalshi_NBA_and_NFL_event_contracts). Treat it as unverified.
- No evidence on whether Kalshi or Polymarket retail clientele differs behaviorally from sportsbook clientele.

---

## 3. Wallet-level skill, smart money, and informed/insider flow (Polymarket)

### Takeaway
Polymarket skill is real and unusually persistent according to a 2025–26 LBS/Yale working paper. About 3% of accounts are "skilled winners"; 44% of those classified as skilled stay skilled out of sample; their order imbalance predicts both price changes and outcomes. No rigorous study of after-fee *copy-trading* returns in sports was found. Insider/"informed" detection via on-chain signatures is an active area, including one sports-specific (NBA) thesis.

### Cited Findings
- **[PREPRINT, CEPR DP21615, 2025–26]** Gómez-Cram, Guo, Jensen and Kung, "Prediction Market Accuracy: Crowd Wisdom or Informed Minority?" (Polymarket trades 2023–2025):
  - Accounts split into skilled winners about 3.14%, lucky winners 29.0%, lucky losers 61.4%, skilled losers 6.4%. — [KuCoin summary](https://www.kucoin.com/news/flash/polymarket-study-reveals-only-3-14-of-1-72m-addresses-are-true-winners); [CEPR DP21615](https://cepr.org/publications/dp21615)
  - 44% of accounts classified as skilled in the learning sample remained skilled in a holdout sample, versus about 10% persistence cited for active mutual funds. — [Jerusalem Post](https://jpost.com/science/article-894967)
  - Skilled traders' order imbalance predicts next-period price changes and final outcomes; lucky winners' imbalance does not. — [Casino.org](https://www.casino.org/news/84-of-polymarket-traders-arent-profitable/)
  - Skilled traders capture about 27% of all profits. A co-author expects the skilled share to fall below 1% as competition rises. — [BeInCrypto (Sep 2026)](https://beincrypto.com/polymarket-skilled-traders-yale-study/)
  - Numbers above come from press coverage. Verify against the paper before citing.
- **[PRAC, 2026]** Bloomberg: more than 100,000 accounts have lost at least $1,000 since the start of 2025, almost twice the number that won that much. Winners "look like bots". — [Bloomberg Markets Daily, 29 Apr 2026](https://bloomberg.com/news/newsletters/2026-04-29/most-traders-lose-on-polymarket-and-winners-look-like-bots)
- **[PRAC, 2026]** Counterpoint on persistence: only 172 of 6,600 wallets averaging more than $5,000 monthly profit stayed active for more than a year (Andrey Sergeenkov, on-chain). — [Cointelegraph](https://cointelegraph.com/news/should-you-quit-your-job-trade-full-time-polymarket)
- **[PREPRINT/thesis, UC]** For Polymarket NBA markets, "distinct on-chain behavioral signatures effectively isolate insider trading". — [eScholarship qt67x6v3qd](https://escholarship.org/content/qt67x6v3qd/qt67x6v3qd.pdf)
- **[PRAC, 2026]** Researchers estimate "informed" traders netted $143M of "anomalous" profit on Polymarket since 2024. They prefer the term "informed" because many flagged markets cannot be cleanly tied to insiders. — [AOL/press](https://www.aol.com/articles/informed-traders-polymarket-netted-143-082601427.html)
- **[PRAC, 2026]** About $200M of H1 trades were flagged as potential insider trading. Polymarket says it has referred nearly 100 wallets to law enforcement. Insider-tracking is becoming a business. — [Gizmodo](https://gizmodo.com/tracking-insider-trading-on-polymarket-is-turning-into-a-business-of-its-own-2000709286)
- **[PRAC, 2026]** Common detection heuristics: a fresh wallet with little history, funded from a traceable USDC source that is often shared with other suspicious wallets, taking concentrated size. A commercial insider-detection API exists. — [Bitquery docs](https://docs.bitquery.io/docs/examples/polymarket-api/polymarket-insider-detection-api/)
- **[PRAC, 2026]** Copy-trading guides:
  - Insider wallets are poor copy targets because the edge decays once discovered. Bot wallets in 5/15-minute markets are not copyable.
  - They recommend 2–3-wallet confluence. Vendor "copy backtests" use tiny samples (e.g. "Sports: 12 (83% WR)"). — [DEV Community](https://dev.to/fatherson/how-to-find-the-best-polymarket-wallets-for-copy-trading-without-getting-rekt-1dk); [PolyCop Telegram](https://t.me/s/PolyCop_AI)
- **[PREPRINT, Mar 2026]** Methodological template: Tsang & Yang use on-chain address-level data (3.65M trades, 232k addresses) to decompose news-driven moves into permanent and transitory parts (Glosten–Harris, Kyle's λ, variance ratios). The design transfers directly to sports injury/lineup shocks. — [arXiv 2603.03152](https://arxiv.org/html/2603.03152v2)
- **[PEER, 2004]** Historical contrast: Levitt found no evidence of differential bettor skill at a sportsbook. The Polymarket persistence result is therefore notable. — [Levitt 2004](https://www.stat.berkeley.edu/users/aldous/157/Papers/Levitt_Gambling_2004.pdf)

### Inferences
- **H3.1 Sports-specific skill persistence.** Replicate Gómez-Cram et al. *within sports only*: skill classified on season t, tested on season t+1.
  - Hypothesis: skill persistence is lower in sports than politics, because sports prices are anchored to sharp sportsbook lines. Persistence is instead concentrated in niche leagues and props.
  - Plausibility: high that skill exists; the open question is copyability.
- **H3.2 Follow skilled flow at the market level, not the trade level.** Build a real-time "skilled-wallet order imbalance" signal per market and test its predictive power for price drift over the next 5–60 minutes, after Polymarket fees and spread. This is cleaner than copying individuals and directly extends the paper's imbalance result.
  - Capacity: limited. Skilled wallets are often market makers or bots whose signal is already in the price.
- **H3.3 Fade the skilled losers.** 6.4% of accounts are "skilled losers", i.e. persistently negative. Taking the opposite side of their flow, or providing liquidity preferentially to them, may be a cleaner signal than copying winners. [SPEC: no direct test found.]
- **H3.4 Fresh-wallet / insider signature as a short-horizon signal in sports.** Examples: a lineup or injury leak, or player props in niche leagues.
  - Test: event study of price paths after trades from wallets less than 7 days old, above a size threshold, in sports markets. Compare permanent vs transitory impact (Tsang–Yang decomposition).
  - Ethical/legal flag: CFTC guidance on prediction-market insider trading is unsettled. Trading *on* detected insider flow may carry regulatory and reputational risk.

### Gaps
- No independent, after-fee study of copy-trading returns in sports.
- Gómez-Cram et al. numbers were taken from press summaries, not the paper itself. No sports-only breakdown was found.
- No Kalshi equivalent exists, because Kalshi has no public account-level data.

---

## 4. Resolution, settlement, and near-expiry pricing

### Takeaway
Two distinct edges.
1. **Near-expiry miscalibration on Kalshi.** In the final 5–10 minutes, sports moneyline prices become step-like: prices are too compressed relative to outcomes (Platt slopes of 1.6 for NBA to 4.6 for NHL). This is consistent with the underreaction to strong late signals found by Augenblick et al. on Betfair.
2. **Settlement-window and resolution-rule risk on Polymarket.** UMA's optimistic oracle means "99c" contracts are not riskless, as disputed non-sports markets in 2025–26 show. Rule ambiguity (overtime, postponement) creates both risk and a source of mispricing.

### Cited Findings
- **[PREPRINT, Jul 2026]** Moshrefi, Kalshi NBA/MLB/NHL:
  - In the 30–240 minute time-to-expiry window, moneyline prices are essentially perfectly calibrated.
  - The 0–10 minute bucket is "step-like" with Prelec α > 1. In the 5-minute bucket, Prelec γ is 1.27–1.31 and Platt slope a = 1.62 (NBA), 2.05 (MLB), 4.56 (NHL). Distortion is ordered NHL >> MLB >> NBA.
  - The author attributes this to "insurance-demand behavior by traders holding losing positions". — [arXiv 2607.14430](https://arxiv.org/html/2607.14430v1)
- **[PEER]** Bettors underreact to strong late signals. Example: a team down 2 with 10s left after a missed shot has under 10% win probability, yet betting odds often fail to adjust accordingly. — [Haas, Spring 2025](https://newsroom.haas.berkeley.edu/magazine/spring-2025/the-over-under-conundrum/)
- **[PRAC/official]** Polymarket resolution:
  - UMA Optimistic Oracle with a 2-hour challenge period after a proposal. Trading stops at resolution and winning tokens redeem for $1.00. — [Polymarket docs: resolution](https://docs.polymarket.com/concepts/resolution.md); [crypto.news explainer](https://crypto.news/how-prediction-markets-resolve-uma-optimistic-oracle/)
  - Precedent guide: voters "may choose to resolve early ... particularly when the outcome is effectively certain". — [Polymarket precedents (community gitbook)](https://polymarketguide.gitbook.io/polymarketguide/precedents/all-precedents)
- **[PRAC, Jun 2026]** Non-sports, but this establishes tail risk at 99c+:
  - The Strategy bitcoin-sale market traded near 99.8c before its resolution was disputed. UMA final review upheld "No" despite backlash. — [The Block, 4 Jun 2026](https://www.theblock.co/news/ecosystems/2026-06-04-polymarket-upholds-no-outcome-strategy-bitcoin-sale-market-403600)
  - In 2025, a UMA whale "governance attack" occurred, and Polymarket overrode a UMA outcome (Barron Trump market). — [The Block](https://www.theblock.co/post/348171); [KuCoin](https://www.kucoin.com/news/flash/polymarket-disputes-ruled-by-mysterious-uma-token-holders)

### Inferences
- **H4.1 Buy the decided favorite in the last minutes on Kalshi, especially NHL and MLB.** A Platt slope > 1 means true log-odds ≈ a × market log-odds, so contracts at 85–95c win more often than priced.
  - Test: replicate Moshrefi using quotes rather than trades. Compute the expected value of buying at the ask in the last 10 minutes by price bucket and sport, net of fees and spread. Control for the empty-net and pulled-goalie state (NHL) and for 9th-inning save situations (MLB).
  - Caveat: "insurance demand" from losing holders may be a *flow* that market makers already harvest. The edge may only exist at execution prices retail cannot reach.
  - Plausibility: medium-high. Capacity: low-moderate, since late-game books are thin.
  - Overlaps with the in-play latency topic; the distinction is calibration vs speed.
- **H4.2 Post-final settlement lag** [SPEC]. Between the final whistle and settlement/resolution, residual asks at 97–99.5c are a short-duration carry trade. Annualized yields can be large, but per-trade P&L is tiny and tail risk is idiosyncratic: stat corrections, protests, oracle disputes.
  - Test: for every sports market, record the last traded and best-ask price after the official result timestamp (from a league API). Compute time to settlement and the frequency of reversals.
  - Capacity: very low. This is mainly a bot-competition game.
- **H4.3 Resolution-rule arbitrage** [SPEC]. Examples:
  - Overtime inclusion: "regulation-time" 3-way vs "incl. OT" 2-way.
  - Postponement/void handling: Polymarket "50-50" or "No" outcomes vs Kalshi rules vs sportsbook void.
  - Player-prop "did not play" rules.
  - Mechanism: identical-looking markets across venues with different rules are mispriced relative to each other, which is *not* simple arbitrage, because the payoffs differ.
  - Test: catalog rule differences and price the difference using historical OT/postponement base rates. Check whether cross-venue spreads reflect it.
- **H4.4 UMA dispute premium in sports** [SPEC]. In ambiguous sports outcomes (abandoned matches, stat corrections, ambiguous prop wording), prices during a dispute may over- or under-weight the eventual UMA verdict. A dataset of all disputed sports markets and their price paths would be original.

### Gaps
- No study of sports-specific UMA disputes or post-final settlement lag on Polymarket or Kalshi.
- Moshrefi reports no returns, and gives Prelec α values only in a figure.

---

## 5. News latency and underreaction to public information (injuries, lineups, inactives)

### Takeaway
A June 2026 preprint finds that real-time prediction markets incorporate only about 0.64 of a one-minute benchmark-probability change contemporaneously. The residual predicts drift over the next several minutes, and underreaction is much larger when liquidity is low and the signal is salient. A press report says full repricing after major news takes about 80 minutes on Polymarket, but I could not trace the underlying source. No rigorous injury- or lineup-specific study of Kalshi/Polymarket vs sportsbooks was found.

### Cited Findings
- **[PREPRINT, 5 Jun 2026]** Angelini & De Angelis, "When Do Markets Fully Process Public Information? Evidence from Real-Time Prediction Markets":
  - A one-minute change in the benchmark probability maps to only about a 0.64-for-one contemporaneous price change.
  - The unadjusted remainder predicts drift over the following minutes, including drift net of later benchmark changes.
  - Salient signals are absorbed quickly in liquid markets but produce "substantially more underreaction when liquidity is low".
  - Venue/sport not stated in the abstract. — [arXiv 2606.07811](https://arxiv.org/abs/2606.07811)
- **[PRAC, Aug 2026]** Press reports say Polymarket takes about 80 minutes to fully reprice after major news. The quoted 0.64 coefficient suggests these articles describe the same preprint, but this is unconfirmed. — [Crypto Briefing](https://cryptobriefing.com/polymarket-repricing-lag-80-minutes/); [Cryptonomist, 10 Aug 2026](https://en.cryptonomist.ch/2026/08/10/polymarket-price-repricing-delay/)
- **[PRAC, May 2026]** Anecdote: Polymarket reacted to Anthony Edwards' injury status faster than traditional sportsbooks. — [BettorsInsider](https://bettorsinsider.com/?p=12628)
- **[PRAC]** Claims that sportsbooks lag injury news are commentary only. — [DEV Community](https://dev.to/jason_88085856e2378d61f54/how-injury-reports-create-massive-pricing-inefficiencies-in-sports-betting-21ie)
- **[PREPRINT, Mar 2026]** Template: Polymarket news shocks split into permanent repricing vs transitory pressure. For example, a 2024 debate spike of +11c reversed to a net +2c. — [arXiv 2603.03152](https://arxiv.org/html/2603.03152v2)

### Inferences
- **H5.1 Scheduled-news event studies.** Each of these has a known timestamp:
  - NBA official injury report updates (fixed daily times)
  - NFL inactives (~90 minutes pre-kick)
  - Soccer lineups (~60 minutes pre-kick)
  - MLB starting-pitcher changes
  - Test: measure the Kalshi/Polymarket price path vs Pinnacle over [−5, +60] minutes, and estimate the Angelini–De Angelis underreaction coefficient by league and liquidity tier.
  - Prediction: underreaction is larger in low-liquidity markets (props, lower leagues) and for "soft" news such as "questionable → probable".
  - Plausibility: medium-high in thin markets. Capacity: low per event, but many events.
- **H5.2 Overreaction to salient but weak news** [SPEC, from the Augenblick et al. logic]. Examples: a star listed "questionable" who then plays, or social-media rumors. Fade the transitory component; the Tsang–Yang decomposition lets you test which part is transitory.
- **H5.3 Player-prop news cascade** [SPEC]. A star ruled out should reprice teammates' usage props (points, assists, minutes). The hypothesis is that game moneylines update fast while secondary prop markets lag.
  - Test: timestamp matching across all markets on the same game after an injury news event.

### Gaps
- No peer-reviewed or preprint study of injury/lineup latency on Kalshi or Polymarket vs sportsbooks.
- The source behind the "80 minutes" claim is unverified.

---

## 6. Market-making and liquidity-reward strategies

### Takeaway
Polymarket pays explicit liquidity rewards scored on two-sided depth and tightness around the midpoint, with over $5M allocated for April 2026 sports/esports alone. That makes "reward farming plus spread" a structural, non-informational edge in thin sports books. Its enemy is adverse selection, which Polymarket US's own CFTC filing says peaks mid-event. Profitability evidence is practitioner-only.

### Cited Findings
- **[Official]** Polymarket liquidity rewards:
  - Resting limit orders are automatically eligible. Scoring favors participation, two-sided depth, and tighter spread relative to a size-adjusted midpoint; single-sided orders still score.
  - Each market sets its own minimum size, maximum spread and allocation. — [Polymarket docs, liquidity rewards](https://docs.polymarket.com/market-makers/liquidity-rewards)
  - Over $5M in liquidity incentives for April 2026 across sports and esports. — [Polymarket docs](https://docs.polymarket.com/programs/liquidity-rewards.md)
- **[Regulatory filing]** Polymarket US incentive program filing defines a "Mid-Event" period where "prices move rapidly and adverse selection risk is highest". — [CFTC filing](https://www.cftc.gov/filings/orgrules/rules11032642173.pdf)
- **[PRAC]** A microstructure note finds every maker-volume decile earns positive volume-weighted markouts at every horizon. The author cautions that markouts measured against subsequent trades conflate spread capture with adverse selection. — [Polymarket MM microstructure note](https://avdheshcharjan.github.io/notes/polymarket-mm.html)
- **[PRAC]** A guide claims $200–800/day on $50K capital from two-sided market making in reward-eligible sports and politics markets (2024–26). This is community- and self-reported. — [polymarkets.co.il guide ch.14](https://polymarkets.co.il/en/guide/liquidity-rewards/)
- **[Thesis, TUM, Sep 2025]** MA thesis on market making in blockchain prediction markets: LP profitability and inventory risk. — [TUM thesis](https://www.cs.cit.tum.de/fileadmin/w00cfj/sebis/_my_direct_uploads/20250903_Parshant_MA_Thesis.pdf)

### Inferences
- **H6.1 Reward-adjusted market making in pre-game windows only.** Quote tight two-sided books from listing until about T−90 minutes, anchored to Pinnacle no-vig, and pull quotes before lineup/inactive news and before tip-off.
  - Test: rebuild historical reward payouts per market (scoring formula plus daily allocation) and simulate fills against on-chain trades. Compute (rewards + spread − adverse-selection markout) by time-to-start bucket.
  - Plausibility: high that rewards are positive EV pre-game. Competition compresses this as bots arrive.
- **H6.2 Reward-per-dollar-of-depth arbitrage across markets** [SPEC]. Allocations are set per market, while competing depth varies. Rank markets by reward/(competing qualifying depth) and allocate capital to under-farmed markets such as niche leagues and esports.
- **H6.3 Kalshi liquidity incentive equivalents** [SPEC/needs verification]. I found no primary documentation in this pass on Kalshi sports liquidity incentive terms. Fees are covered elsewhere.

### Gaps
- No rigorous net-of-adverse-selection profitability study for sports market making on either venue.
- Historical reward allocations per market are not systematically documented in the sources found.

---

## 7. Liquidity regimes: thin books, new listings, low-profile leagues, time-of-day

### Takeaway
Direct evidence is sparse. The strongest support is indirect: Angelini & De Angelis show underreaction is much worse when liquidity is low. The hypotheses below are largely speculative, but highly testable.

### Cited Findings
- **[PREPRINT, Jun 2026]** Salient signals produce "substantially more underreaction when liquidity is low". — [arXiv 2606.07811](https://arxiv.org/abs/2606.07811)
- **[PREPRINT/thesis]** In high-volume NBA markets on Polymarket, arbitrage gaps close quickly. By contrast, thinner markets are where persistence should be sought. — [eScholarship qt67x6v3qd](https://escholarship.org/content/qt67x6v3qd/qt67x6v3qd.pdf)

### Inferences
- **H7.1 Listing-to-market-maker-arrival window** [SPEC]. Newly listed game markets, especially Polymarket's auto-listed fixtures in lower leagues, may trade off-model before professional market makers quote.
  - Test: measure |price − Pinnacle no-vig| as a function of minutes since listing, and of the number of distinct maker addresses.
- **H7.2 Lower-tier leagues as the Pinnacle-relative inefficiency frontier** [SPEC]. Examples: Championship and lower European football, Liga MX, college sports, Asian basketball, tennis Challengers, esports.
  - Test: Brier score and log-loss of prediction-market prices vs Pinnacle closing prices by league tier, plus returns from trading toward Pinnacle when the deviation exceeds a threshold.
  - Plausibility: high that deviations are larger. Capacity: low (small books).
- **H7.3 Overnight / off-hours drift** [SPEC]. In US-based venues (Kalshi), futures and next-day game prices may go stale overnight while European books move, e.g. on European soccer news before US wake-up.
  - Test: overnight vs daytime price changes relative to Pinnacle, by hour of day.

### Gaps
- No published hour-of-day or league-tier efficiency comparison of Kalshi/Polymarket vs Pinnacle was found.

---

## 8. Model-based edges (Elo, xG/Dixon-Coles, nflfastR EPA, 538-style)

### Takeaway
I found no 2024–26 study testing whether public models add information beyond Kalshi/Polymarket prices. The Moshrefi result that mid-life Kalshi moneylines are near-perfectly calibrated suggests simple models will add little in liquid major-league moneylines. Any model edge more plausibly lies in derivative markets (ladders, props, futures paths) and in thin leagues.

### Cited Findings
- **[PREPRINT, Jul 2026]** Kalshi NBA/MLB/NHL moneylines at 30–240 minutes to expiry are "visually indistinguishable from the diagonal" (well calibrated). — [arXiv 2607.14430](https://arxiv.org/html/2607.14430v1)
- **[PEER, 2021]** Even sportsbook-level behavioral signals (momentum/value) produce returns too small to overcome sportsbook transaction costs. Simple public-information models face a high bar in liquid markets. — [Moskowitz NBER version](https://conference.nber.org/conf_papers/f92072/f92072.pdf)

### Inferences
- **H8.1 Encompassing tests.** Regress outcomes on logit(market price) and logit(model probability) (Elo, Dixon-Coles, nflfastR WP, public xG models). The null is a model coefficient of 0.
  - Expectation: about 0 for major-league moneylines; possibly > 0 for props, ladders and futures, where markets are built from fewer inputs.
  - This is a clean, publishable design if run across venues and market types.
- **H8.2 Model as a structural consistency engine rather than a predictor** [SPEC]. Use Dixon-Coles or Skellam/bivariate-Poisson (soccer, NHL) or margin distributions (NFL/NBA) to translate a liquid moneyline into fair prices for thin correlated markets: totals ladders, "wins by X+", correct score, combos. Then trade the thin markets. This links sections 1 and 8, and is likely the most practical model-based edge.
- **H8.3 Futures path simulation** [SPEC]. Monte Carlo the season or bracket from game-level market prices (not from a model) to price futures. Mispricing then reflects futures under-reaction rather than model disagreement.

### Gaps
- No direct evidence on public-model value-add in prediction markets specifically.

---

## 9. Additional original hypotheses (speculative menu, no direct evidence found)

### Takeaway
These ideas derive from the mechanisms above. None has published evidence. They are offered as research-paper candidates, each with a crisp test.

### Cited Findings
- **[PREPRINT]** Mechanism inputs reused: insurance demand by losing holders near expiry ([arXiv 2607.14430](https://arxiv.org/html/2607.14430v1)); underreaction in low liquidity ([arXiv 2606.07811](https://arxiv.org/abs/2606.07811)); persistent skilled minority ([CEPR DP21615](https://cepr.org/publications/dp21615)); combinatorial dependence extraction ([arXiv 2508.03474](https://arxiv.org/abs/2508.03474)).

### Inferences
- **H9.1 Disposition effect / hedge demand by losing holders** [SPEC; extends Moshrefi]. Holders of in-the-money positions may sell early to "lock in" gains (disposition effect). That would depress prices of near-certain winners mid-game, and is complementary to Moshrefi's insurance-demand story.
  - Test (Polymarket): wallet-level realized vs unrealized gains, then the price impact of profit-taking flows.
- **H9.2 Collateral and capital-lockup yield** [SPEC]. Long-dated futures on Polymarket (USDC, no interest) vs Kalshi (which has offered interest on balances; verify current terms) should carry different time-value discounts on NO-side "near-certain" outcomes. Cross-venue price differences on long-dated futures may be partly a carry differential, not mispricing.
  - Test: (venue spread) vs (time to resolution × rate differential).
- **H9.3 Round-number and tick clustering** [SPEC]. Retail limit orders cluster at 50c, 25c, 10c and 5c, creating queue-priority edges and price "magnets".
  - Test: order-book depth density by price level, and whether trade prices stall at round numbers.
- **H9.4 Futures elimination lag** [SPEC]. After a team is mathematically eliminated or clinches, its futures and seeding markets may take minutes to hours to reach 0/1, especially for minor outcomes in multi-outcome markets.
  - Test: league standings API timestamps vs price paths.
- **H9.5 Cross-sport attention spillover** [SPEC]. On days with marquee events (Super Bowl, Champions League final), concurrent lower-profile markets get less market-maker attention and drift further from Pinnacle.
  - Test: deviation vs a concurrent-marquee-event dummy.
- **H9.6 Retail-skew asymmetry between the YES and NO books** [SPEC]. On Kalshi/Polymarket, retail tends to buy YES on the team they like. The NO side of popular teams (i.e. fading them) may carry systematically better prices than the YES side of their opponents, even after accounting for the complement relation. This is an implementation detail that a backtest can verify.
- **Capacity summary** (my judgment, not sourced):

  | Capacity | Ideas |
  |---|---|
  | Moderate | Combo counterparty (H1.1), late-game calibration (H4.1), reward market making (H6.1) |
  | Low | Settlement lag (H4.2), listing window (H7.1), ladders (H1.3) |
  | Potentially high but likely small edge | Behavioral fades (H2.1–2.3) in major leagues |

### Gaps
- None of the H9 ideas have direct empirical support in sources found. All require original data collection (Polymarket on-chain trades/order books, Kalshi historical trades, Pinnacle odds archives).
