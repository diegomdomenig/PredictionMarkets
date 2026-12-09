# In-Play (Live) Sports Market Efficiency: Price Reaction to Goals and Other Events, Latency, and Live-Market Mechanics on Betfair, Kalshi, Polymarket and Novig

Research date: 2026-12-09. Source dates are given where known. Labels: **[PEER-REVIEWED]** means a journal or refereed conference paper. **[WORKING PAPER]** means not refereed. **[OFFICIAL DOCS]** means the venue's own documentation. **[INDUSTRY/PRESS]** means news or research-lab writeups. **[PRACTITIONER]** means blogs, forums and affiliate sites, which are low reliability.

Method note: several primary PDFs could not be read in this session. Centaur Reading blocked the fetch with Anubis bot protection, ScienceDirect returned 403, ISF returned 403 and De Gruyter returned 405. Some paper-level details below therefore come from abstracts, repository records or search summaries, and are marked as such.

---

## 1. What does the academic literature find on speed and accuracy of in-play price adjustment after goals and other discrete events?

### Takeaway
The peer-reviewed evidence is mixed but leans the same way:
- Betfair soccer prices incorporate a goal almost immediately once the post-goal suspension lifts. Croxson & Reade (2014) find semi-strong efficiency, using goals just before half-time as a natural experiment.
- Reaction depends on how surprising the goal is. Choi & Hui (2014) find underreaction to moderately surprising goals and overreaction to highly surprising ones, such as goals by heavy underdogs. Their mispricings are short-lived.
- Later work (Angelini, De Angelis & Singleton, IJF 2022) revisits Croxson & Reade and challenges parts of the clean "efficient" conclusion.
- Tennis exchange studies report underreaction or slow incorporation of information, plus some profitable strategies.

### Cited Findings
**Croxson & Reade (2014), Economic Journal [PEER-REVIEWED]**
- Citation: "Information and Efficiency: Goal Arrival in Soccer Betting", *The Economic Journal* 124(575): 62–91 (2014). A working-paper version appeared as Birmingham Economics DP 11-01 in 2011. — [EconPapers](https://econpapers.repec.org/paper/birbirmec/11-01.htm); [ResearchGate](https://www.researchgate.net/publication/228338838_Information_and_Efficiency_Goal_Arrival_in_Soccer_Betting)
- Data: Betfair's live order book for 1,206 professional soccer matches, recorded second by second, averaging about 2.55 goals per match. — [1library copy of paper](https://1library.net/document/qv141ngq-information-and-efficiency-goal-arrival-in-soccer-betting.html) (via search summary)
- Mechanics: Betfair briefly suspends the market after each goal and cancels unmatched orders, so the book restarts empty. This matters for any event study, because there is no continuous price across the goal. — [1library copy](https://1library.net/document/qv141ngq-information-and-efficiency-goal-arrival-in-soccer-betting.html) (via search summary)
- Identification and result: the study uses goals scored just before half-time. Play stops for about 15 minutes after such a goal, but trading continues. Prices react quickly and fully to the goal and barely drift during the break. The authors read this as semi-strong efficiency. — [Royal Economic Society media briefing](https://res.org.uk/mediabriefing/betting-on-football-matches/); [EconPapers](https://econpapers.repec.org/paper/birbirmec/11-01.htm)

**Choi & Hui (2014), Journal of Economic Behavior & Organization [PEER-REVIEWED]**
- Citation: "The role of surprise: Understanding overreaction and underreaction to unanticipated events using in-play soccer betting market", *JEBO* 107(Part B): 614–629. — [RePEc/IDEAS](https://ideas.repec.org/a/eee/jeborg/v107y2014ipbp614-629.html); [HKUST portal](https://researchportal.hkust.edu.hk/en/publications/the-role-of-surprise-understanding-overreaction-and-underreaction/)
- Hypothesis: conservatism makes participants usually underreact to news, but surprise moderates this, so they overreact to highly surprising events. Goals are the events, and goals by underdogs, as defined by pre-goal odds, count as more surprising. — [EconPapers abstract](https://econpapers.repec.org/article/eeejeborg/v_3a107_3ay_3a2014_3ai_3apb_3ap_3a614-629.htm)
- Finding: underreaction to moderately surprising goals and overreaction to highly surprising goals. The paper rejects semi-strong efficiency for this market. A search summary says the effects fade within minutes; I could not confirm that against the full text. — [EconPapers abstract](https://econpapers.repec.org/article/eeejeborg/v_3a107_3ay_3a2014_3ai_3apb_3ap_3a614-629.htm); [ResearchGate](https://www.researchgate.net/publication/256013000_The_Role_of_Surprise_Understanding_Overreaction_and_Underreaction_to_Unanticipated_Events_using_In-Play_Soccer_Betting_Market)

**Angelini, De Angelis & Singleton (2022), International Journal of Forecasting [PEER-REVIEWED]**
- Citation: "Informational efficiency and behaviour within in-play prediction markets", *International Journal of Forecasting*. The ScienceDirect ID S0169207021000996 implies acceptance in 2021. An earlier version was presented at ISF 2019 as "Informational efficiency and price reactions in exchange betting markets". — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0169207021000996); [author PDF (Reading)](https://centaur.reading.ac.uk/98329/1/information_efficiency_angelini_de_angelis_singleton.pdf); [author PDF (Singleton site)](https://www.carlsingletoneconomics.com/uploads/4/2/3/0/42306545/information_efficiency_angelini_de_angelis_singleton.pdf); [ISF 2019 handout](https://isf.forecasters.org/wp-content/uploads/gravity_forms/2-dd30f7ae09136fa695c552259bdb3f99/2019/06/InplayOdds_LDA_handout.pdf)
- A search summary describes it as revisiting Croxson & Reade and challenging parts of the semi-strong efficiency conclusion. All three full-text copies were blocked or unparseable in this session, so its specific numbers, drift magnitudes and strategy returns are **unverified** here. — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0169207021000996)

**Reade, high-frequency exchange versus bookmaker prices [WORKING PAPER]**
- "Exchange vs. dealers: a high-frequency analysis of in-play betting prices" compares Betfair in-play prices with bookmaker in-play prices at high frequency. It is directly relevant to which venue leads price discovery. Its findings were not extracted in this session. — [ResearchGate PDF](https://www.researchgate.net/profile/J-James-Reade/publication/228720836_Exchange_vs_Dealers_A_High-Frequency_Analysis_of_In-Play_Betting_Prices/links/5cc4202f4585156cd7b496e4/Exchange-vs-Dealers-A-High-Frequency-Analysis-of-In-Play-Betting-Prices.pdf)

**Related studies, not read in full**
- "Profiting from overreaction in soccer betting odds", *Journal of Quantitative Analysis in Sports* (DOI 10.1515/jqas-2019-0009) [PEER-REVIEWED]. The page could not be fetched (HTTP 405). Authors and whether it covers in-play or pre-match odds are unverified. — [De Gruyter](https://www.degruyterbrill.com/document/doi/10.1515/jqas-2019-0009/html)
- Fischer (2025), "Pricing in response to new information: The case of betting markets", *Economic Inquiry* [PEER-REVIEWED]. It appeared in search results as a recent study of how betting prices respond to new information. Contents not verified. — [Wiley](https://onlinelibrary.wiley.com/doi/10.1111/ecin.13258)
- A 2026 arXiv paper on detecting match-fixing from in-play market dynamics cites Choi & Hui and describes the overreaction evidence as mixed [WORKING PAPER]. — [arXiv 2605.30209](https://arxiv.org/html/2605.30209v1)

**Tennis [PEER-REVIEWED]**
- A Brazilian study of Betfair tennis exchange markets (RAE, SciELO) finds that prices generally forecast match outcomes well. It also finds that bettors seem to underreact to information and that several lucrative strategies existed. The abstract mentions strategies exploiting reactions to in-match events such as breaks, but the snippet was truncated. — [SciELO RAE](https://scielo.br/j/rae/a/yY7nkGzpXsYSxrBmywNKX3G/?lang=pt)
- A study of the tennis serve clock era (Journal of Gambling Business and Economics) finds that betting markets were slow to pick up information that allowed more accurate match predictions. That left a window for larger-than-normal returns. — [JGBE](https://www.ubplj.org/index.php/jgbe/article/view/2614)
- A *Journal of Banking & Finance* paper (vol. 61, supplement 2, 2015, pp. S164–S176) appeared in the search on in-play exchange efficiency. Its title and findings were not verified. — [IDEAS](https://ideas.repec.org/a/eee/jbfina/v61y2015is2ps164-s176.html)

**Tennis [PRACTITIONER]**
- Betting sites claim the market overreacts to early breaks of serve. Examples: "a single break of serve can move a price from 1.60 to 1.25 and back inside twenty minutes", and a claimed 25–30% immediate break-back rate among top-50 players. These figures are not verified. — [traderline.com](https://traderline.com/education/betfair-tennis-trading-strategy); [tenngrand.com](https://tenngrand.com/live-tennis-betting-strategy-complete-guide-to-in-play-systems-and-tips/)

### Inferences
- The two foundational soccer papers fit together. In the average case the post-goal price is about right; Croxson & Reade measure this with half-time goals. In the tails, Choi & Hui point to overshoot after "shock" goals, such as a heavy underdog scoring. A test of overshoot should condition on surprise, for example the pre-goal implied probability of the scoring team, rather than pool all goals.
- Pooling all goals will probably show little or no average mispricing, because opposite-signed effects (underreaction to modest surprises, overreaction to big ones) cancel out.
- On Betfair, the suspension and order-cancellation mechanism means "the first post-goal price" is the price at re-opening, not a continuous path. Any exploitable lag would sit in the first seconds after re-opening, or in venues that do not suspend.
- Academic mispricings are usually measured against *final outcomes* or against later prices. Whether they survive commission (Betfair charges roughly 2–5% on net winnings, depending on market base rate, which was not verified here) and the bet delay is often unclear.

### Gaps
- I could not read the full Angelini–De Angelis–Singleton paper, so its exact findings are missing: drift after goals, behaviour after late goals, whether goals "against the run of play" are over- or underpriced, and strategy profitability. The coordinator should treat its direction as "challenges Croxson & Reade efficiency" only.
- Choi & Hui's exact effect sizes, the minutes until mispricing disappears, and their surprise metric are unverified.
- I found no source in this session specifically on **red cards** or on **late goals** (after the 80th minute) as distinct event classes. Those remain open questions.
- I found no study verified in this session on Betfair cricket in-play efficiency. Nor could I verify the reported "Using Social Media to Identify Market Inefficiencies: Evidence from Twitter and Betfair" (possibly Brown, Rambaccussing, Reade & Rossi); it was seen only as a title in a bibliography list ([IDEAS bibliography](https://ideas.repec.org/r/bir/birmec/11-01.html)).

---

## 2. How fast do in-play prices update after goals, how large is broadcast versus data-feed latency, and how do exchanges use bet delays and suspensions? (Including courtsiding)

### Takeaway
- **Data feeds versus broadcast:** official data feeds and venue-side information arrive well ahead of broadcast. Sports betting sites claim TV runs about 5–15 seconds behind live action and streaming can be 30 seconds or more behind, while official feeds claim sub-second to about 3 seconds. Vendor-documented figures are scarce.
- **Betfair's response:** Betfair suspends markets on goals, cancels unmatched bets, and imposes a bet-placement delay on in-play bets. Practitioner sites put it at about 5 seconds for most soccer, sometimes longer, and at about 1–5 seconds for tennis.
- **Passive Bet Delay:** a newer Betfair feature exempts resting (passive) orders from the delay, protecting liquidity providers in the other direction.
- **Courtsiding:** courtsiders are spectators in the venue relaying events faster than the feed. It is the main threat these delays address.
- **Implication:** a trader watching TV is the *slowest* participant. Any "lag a fast trader could exploit" belongs to holders of scout or venue-side data, not broadcast watchers.

### Cited Findings
- Betfair suspends the market after goals and cancels unmatched orders. — [Croxson & Reade via 1library](https://1library.net/document/qv141ngq-information-and-efficiency-goal-arrival-in-soccer-betting.html) [PEER-REVIEWED]
- Betfair soccer in-play delay is typically 5 seconds, and can be up to 10 seconds for matches in "far-flung parts of the world". — [Caan Berry](https://caanberry.com/betfair-exchange-in-play-delay-explained/) [PRACTITIONER]
- Another guide says the delay "typically ranges from 1 to 5 seconds, with peaks of up to 12 seconds for some football leagues". — [betfairsquare.com](https://betfairsquare.com/blog/betfair-in-play-trading-mastery-guide-2026) [PRACTITIONER, 2026]
- Tennis delay figures vary by source: about 5 seconds, 1 second or 3 seconds. — [Gruss Software glossary](https://www.gruss-software.co.uk/betting-glossary/delays); [Bet Angel forum](https://forum.betangel.com/viewtopic.php?t=5164); [betting-cash.com](https://betting-cash.com/in-play-bets-delay-on-betfair/) [PRACTITIONER]
- Betfair's API returns a `betDelay` field per market, which is the authoritative way to learn the delay that applies. — [betfairsquare.com](https://betfairsquare.com/strategies/in-play-trading) [PRACTITIONER, via search summary]
- Betfair has raised in-play bet delays partly to reduce courtsiding. — [Caan Berry](https://caanberry.com/betfair-exchange-in-play-delay-explained/) [PRACTITIONER]
- **Passive Bet Delay** removes the delay for bets that would rest in the queue unmatched rather than take liquidity. It has been extended to football, starting with the top two Saudi leagues and all professional Scottish leagues, and is still being rolled out progressively. — [bettingexchange.net](https://bettingexchange.net/en/betfair/passive-bet-delay) [PRACTITIONER]
- TV runs 6–10 seconds behind real time, and a pitch-side observer has about a 4-second lead over TV viewers. — [Tech Insider](https://tech-insider.org/why-live-football-odds-freeze/); [honestbettingreviews.com](https://www.honestbettingreviews.com/courtsiding-does-it-still-work/) [PRACTITIONER]
- Cable runs about 5–15 seconds behind live action, and streaming can run 30–60 seconds behind. — [FirstKick Live](https://firstkick.live/live-streaming-delays-sports-betting-latency-technology/); [cryptotips.com](https://cryptotips.com/guides/live-betting-latency) [PRACTITIONER]
- Official feed latency claims:
  - A forum post says the Genius Sports feed is sub-second. — [betting-forum.com](https://www.betting-forum.com/threads/why-do-sportsbook-odds-change-before-you-can-react-the-real-time-data-infrastructure-explained.47360/) [PRACTITIONER]
  - Another source says Genius's official stream arrives in under a second from in-stadium capture for some football matches. — [partnerkin.com](https://partnerkin.com/en/b2b/betting-odds-api/) [PRACTITIONER]
  - Another puts Sportradar's event-to-odds-engine time at 0–3 seconds. — [track360.io](https://track360.io/blog/live-in-play-betting-operator-economics-trading-stack-2026) [PRACTITIONER, 2026]
  - One comparison says Sportradar publishes no latency figure. — [partnerkin.com](https://partnerkin.com/en/b2b/betting-odds-api/) [PRACTITIONER]
  - A widely repeated "200–400 ms advantage" for Genius comes from a single blog with no stated method, so treat it as unverified.
- Sportsbooks can suspend a market within seconds of an event, before the goal appears on TV. — [track360.io](https://track360.io/blog/live-in-play-betting-operator-economics-trading-stack-2026) [PRACTITIONER]
- Courtsiding: sharp groups place people in venues to relay live events faster than data feeds. Stadiums hire spotters to eject them, and tennis broadcasters add stream latency for this reason. — [Gambling911, Dec 9, 2025](https://gambling911.com/prediction-markets/kalshi-delay-implementation-on-order-executions-120925) [INDUSTRY/PRESS]
- Courtsiding groups find venues "they can get edge on via live line movement and exploit until the book bans" them. — [Yogonet, Dec 11, 2025](https://www.yogonet.com/international/news/2025/12/11/116729-cryptocom-implements-a-threesecond-delay-for-retail-users-in-its-sports-eventbetting-market) [INDUSTRY/PRESS]

### Inferences
- **Latency ladder,** from fastest to slowest, with rough figures from practitioner sources only:
  1. Venue or courtsider: 0 seconds.
  2. Official scout feed: about 0.3–3 seconds.
  3. Sportsbook and exchange-maker repricing or suspension: within seconds.
  4. TV: about 5–15 seconds.
  5. Streaming: 15–60 seconds or more.
- On Betfair, the soccer bet delay (about 5 seconds) is roughly the same size as the TV lag. That neutralises edge for broadcast-watching takers, but does not fully neutralise venue-side information.
- Passive Bet Delay plus the taker delay creates an asymmetry that favours makers. Makers can cancel or reprice while takers wait out the delay.
- Venues without suspensions or delays leave resting quotes exposed to anyone with sub-second information. In those venues the most likely "exploitable lag" is stale resting orders in the first 1–5 seconds after a goal, not slow consensus repricing.

### Gaps
- I found no peer-reviewed measurement of how long Betfair soccer suspensions last after goals (typically described as tens of seconds, but unverified), or of the distribution of the time from goal to re-opening.
- I found no official Betfair help-page citation for the current per-sport delay values in this session; only practitioner sources.
- Sportradar, Genius Sports and Stats Perform/Opta do not publish verified latency service levels in any source found. All latency figures above are practitioner estimates.

---

## 3. How do Kalshi, Polymarket and Novig operate live sports markets? (Pauses, delays, cancellation of resting orders, speed bumps, sniping)

### Takeaway
- **Polymarket** has the clearest documented rules for live sports:
  - All resting limit orders are automatically cancelled at the official game start.
  - Marketable (taker) orders face a 3-second placement delay during which they cannot be cancelled.
  - A 1-second taker delay was being tested on NBA and MLB markets as of April 2026.
- **Kalshi:** in this session I found no evidence that it auto-pauses on goals or scoring events. Its documented pauses are maintenance or outage pauses, with a `CancelOrderOnPause` order flag. Kalshi filed with the CFTC in Dec 2025 to allow order delays, but I could not confirm whether that took effect.
- **Pricing speed:** an analysis of NFL games found Kalshi leads Polymarket in about 80% of large in-game repricings, by a median of about 7 seconds. This is consistent with Kalshi having no speed bump.
- **Novig:** no source found describes goal suspensions or delays. Novig is an exchange-style venue with peer-to-peer order books open during live play, taker-only live fees, and affiliate market making.

### Cited Findings
**Polymarket [OFFICIAL DOCS]**
- From the help page (last modified 2026-04-20):
  - "any outstanding limit orders are automatically cancelled once the game begins", clearing "the entire order book at the official start time".
  - Sports markets have "a 3-second delay on the placement of marketable orders".
  - "A 1-second taker delay is currently being tested on NBA and MLB markets, with others being added in the future."
  - Start times can shift, so orders may not be cleared if a game starts early or late.

  — [Polymarket Help: Limit Orders](https://help.polymarket.com/en/articles/13364444-limit-orders)
- Orders can be cancelled at any time before matching, *except* while a marketable order sits in the pending delay window. When the delay expires, a pending order can be rejected if market, balance, allowance or risk checks fail. — [Polymarket Docs: Order Lifecycle](https://docs.polymarket.com/concepts/order-lifecycle)

**Polymarket and Kalshi compared, NFL in-game prices [INDUSTRY/PRESS]**
- Source: Pantera Research Lab, Feb 5, 2026, "The Super Bowl of Prediction Markets". — [Pantera Research Lab](https://panteraresearchlab.xyz/research/the-super-bowl-of-prediction-markets-kalshi-and-polymarkets-battle-for-price-vs-liquidity/)
- **Execution:** Kalshi has no explicit delay and immediate off-chain matching. Polymarket has a delay of about 3 seconds on marketable orders in live sports, then on-chain settlement on Polygon with blocks of about 2 seconds.
- **Who reprices first:** Kalshi led the initial repricing in about 80% of large moves, with a median lead of about 7 seconds. Lead rates by move size:

  | Move size | Kalshi lead rate | Events |
  |---|---|---|
  | 5–10 percentage points | 78.6% | 1,236 |
  | 10–20 percentage points | 86.7% | 459 |
  | 20+ percentage points | 85.7% | 126 |

- **Volatility:** Kalshi showed higher in-game price volatility than Polymarket in every game profile tested.
- **Liquidity:** measured by Kyle-lambda price impact, Polymarket's liquidity is about 3–4 times deeper. The authors attribute this to concentrated liquidity near the current price.
- **Activity:** Kalshi averaged about 19,024 trades per game and about $1.3B notional across the sample. Polymarket averaged about 2,718 trades per game and about $359M.
- **Adverse selection (authors' hypothesis, not tested):** Polymarket's delay reduces adverse selection for liquidity providers. Kalshi's immediate execution exposes resting orders to fast information shocks, which may make market makers quote more conservatively.

**Kalshi [OFFICIAL DOCS and INDUSTRY/PRESS]**
- Kalshi's API docs distinguish two kinds of pause, both tied to maintenance or outages rather than in-game events:
  - A *trading pause*: cancelling or decreasing orders is allowed, but placing or amending is not.
  - An *exchange pause*: a full pause.

  The `CancelOrderOnPause` flag auto-cancels an order when either pause begins. — [Kalshi API Docs: Maintenance and Pauses](https://docs.kalshi.com/getting_started/maintenance_and_pauses)
- Dec 2025: Kalshi reportedly submitted documentation to the CFTC proposing order delays, under a 10-business-day review. The filing did not specify which customers would face delays, and Kalshi declined to comment. A bettor quoted said such a delay would "effectively kill courtsiding". — [Gambling911, Dec 9, 2025](https://gambling911.com/prediction-markets/kalshi-delay-implementation-on-order-executions-120925)
- A Kalshi spokesperson later said the submission "is only a filing" and that Kalshi might not proceed. — [mexc.com news](https://www.mexc.com/news/243238) (via search summary; aggregator) [INDUSTRY/PRESS]
- A Kalshi co-founder said its in-house trading arm is walled off and gets "no preferential treatment". — via search summary of [bitsbytesandbets substack](https://bitsbytesandbets.substack.com/p/prince-charming/comments) [PRACTITIONER, unverified]

**Crypto.com, a comparable CFTC venue [INDUSTRY/PRESS]**
- Crypto.com applies a delay of about 3 seconds to some retail sports orders, per Bloomberg. Professional liquidity providers are exempt, so they can adjust or withdraw quotes before retail orders execute. A consultant linked the change to courtsiding. — [Yogonet, Dec 11, 2025](https://www.yogonet.com/international/news/2025/12/11/116729-cryptocom-implements-a-threesecond-delay-for-retail-users-in-its-sports-eventbetting-market); [Cryptopolitan](https://www.cryptopolitan.com/why-your-bets-feel-slow-crypto-com/)

**Novig [PRACTITIONER, affiliate reviews; conflicting details]**
- Game lines stay open through live play on a peer-to-peer order book. One source describes Novig as a CFTC-designated contract market as of August 2026. — [tradetheevent.com](https://www.tradetheevent.com/novig-review/)
- Fees: only the taker side of live in-game trades and parlays pays a fee, and pre-game trades are free. — [avo.bet](https://www.avo.bet/articles/novig-review)
- Another review says the live taker fee is largest near a 50-cent price. — [predictionmarketspicks.com](https://predictionmarketspicks.com/novig-prediction-markets)
- Novig's member agreement reportedly lets affiliates act as market makers and as counterparty to users. — [gambling.com](https://www.gambling.com/us/prediction-markets/reviews/novig)
- Novig may step in as market maker on thin straight markets. — [avo.bet](https://www.avo.bet/articles/novig-review)
- Background: Novig pivoted to a sweepstakes exchange in 2024 (CEO interview). — [SBC Americas, Sep 26, 2024](https://sbcamericas.com/2024/09/26/novig-sweepstakes-sportsbook-ceo/)

**Polymarket bot builders [PRACTITIONER]**
- A third-party guide warns not to assume that stopping a bot removes its resting orders; cancellation must be explicitly confirmed. — [casatrick substack](https://casatrick.substack.com/p/building-production-ready-polymarket-trading-bot-execution-risk-recovery)
- A post describes building a mean-reversion bot for Polymarket sports markets. Note that a mean-reversion bot is itself a bet on overreaction. — [Polyburg on X](https://x.com/polyburg/status/2026877934179594524)

### Inferences
- **Polymarket** is structurally hostile to latency-sniping by takers. The 3-second (or 1-second test) taker delay cannot be cancelled during the wait. Makers can pull quotes during that window, so a taker with a fast feed gets filled only if makers are slower than the delay.
- **Polymarket's lag behind Kalshi** (median about 7 seconds) is partly mechanical. The 3-second delay plus roughly 2-second blocks account for most of it. A Kalshi-to-Polymarket "lead–lag" signal may be real but hard to monetise on Polymarket's taker side.
- **Kalshi**, with immediate matching and no evidence of goal or scoring pauses, is where stale-quote risk for makers, and hence sniping opportunity for fast takers, would be largest. This holds unless its Dec 2025 delay filing was implemented; that is unconfirmed.
- A finding that Kalshi prices react first and swing more is consistent with either:
  - faster information incorporation, or
  - more noise, meaning overshoot that then reverts.

  The Pantera analysis does not distinguish these. That is exactly the user's test.
- **Novig's** live mechanics, such as delays or suspensions, should be checked in its CFTC rulebook. Affiliate reviews are not reliable for this.

### Gaps
- I found no documentation confirming whether Kalshi automatically pauses or halts sports markets on scoring events, applies any taker delay as of Dec 2026, or cancels resting orders at game start.
- I found no official Novig documentation on in-play delays, suspensions or order cancellation.
- I found no documented, sourced incidents of named market makers being "picked off" on Kalshi, Polymarket or Novig after scoring events.
- Whether Polymarket's 1-second NBA/MLB taker-delay test became the default (and for soccer) after April 2026 is unknown.

---

## 4. What models provide a "true" in-play win probability benchmark (soccer, NBA, NFL)?

### Takeaway
For soccer, the strongest recent peer-reviewed benchmark is Robberechts, Van Haaren & Davis (KDD 2021). It is a Bayesian model of goals remaining in the match, which then gives win, draw and loss probabilities. The authors show that porting win-probability methods from other sports gives poorly calibrated soccer probabilities, especially late in games. The model's calibration in the final 10% of games is an expected calibration error (ECE) of 0.002. Classical Poisson, Dixon-Coles and Skellam goal-process models remain the standard simple baselines, but I could not verify them with sources in this session.

### Cited Findings
- **Robberechts, Van Haaren & Davis (2021), "A Bayesian Approach to In-Game Win Probability in Soccer", KDD '21 [PEER-REVIEWED conference]:**
  - Instead of directly estimating win probability, the model forecasts each team's future goals and maps those to win, draw and loss probabilities.
  - It treats goal-scoring as a temporal stochastic process and uses eight features per team.
  - It reports ECE of 0.002 in the final 10% of games.
  - Models from other sports struggle in soccer, especially near the end.

  — [ACM DL](https://dl.acm.org/doi/pdf/10.1145/3447548.3467194); [author PDF](https://www.janvanhaaren.be/assets/papers/kdd-2021-win-probability.pdf); [Semantic Scholar](https://www.semanticscholar.org/paper/A-Bayesian-Approach-to-In-Game-Win-Probability-in-Robberechts-Haaren/842f17ef1871c70879bc9f452514e983ce49229d)
- Earlier version: "Who Will Win It? An In-game Win Probability Model for Football", MLSA 2019 workshop. — [KU Leuven PDF](https://dtai.cs.kuleuven.be/events/MLSA19/papers/robberechts_MLSA19.pdf)
- Practitioner discussion of building live soccer win-probability models. — [xG Football Club substack](https://thexgfootballclub.substack.com/p/building-a-better-live-win-probability) [PRACTITIONER]

### Inferences
**Practical soccer benchmark.** Recover pre-match goal rates (λ_home, λ_away) from pre-match exchange odds. Scale them by remaining time, with in-match adjustments for red cards and score state. Then compute the probability of each final result from the current score plus a Poisson or Skellam distribution of remaining goals. The overshoot test is: (post-goal price) − (model probability given the new score and time), plotted against surprise and time remaining.

**Self-consistent alternative to a model.** Use the market's own price a few minutes later as the "fair" value, in the style of Croxson & Reade. This avoids model error. However, it conflates overshoot-then-reversion with later news, so exclude windows that contain further goals or red cards.

**Late goals are a hard test case.** Robberechts et al. show that naive models are poorly calibrated late in soccer games. Any claim of late-goal mispricing is therefore sensitive to how well the benchmark is calibrated late in the game.

### Gaps
I could not verify any of the following with sources in this session. Each should be pulled into the final report only with its own citation:
- **Classical soccer goal models:** Dixon & Robinson (1998) birth-process model; Dixon & Coles (1997); Skellam goal-difference models.
- **NBA:** Stern (1994) Brownian-motion model; inpredictable.com.
- **NFL:** nflfastR / Baldwin win-probability model; Lock & Nettleton (2014) random-forest model.

---

## 5. Which empirical methods are appropriate to test overshoot versus lag after goals?

### Takeaway
The literature's standard toolkit has four parts:
1. **High-frequency event studies** around precisely timestamped goals. Croxson & Reade use second-by-second Betfair order-book data.
2. **Natural experiments that freeze play but not trading.** Half-time goals are the classic case.
3. **Conditioning on event surprise.** Choi & Hui use the scoring team's pre-goal implied probability.
4. **Cross-venue lead–lag measurement.** Pantera's "who reprices first" analysis is an example.

For the user's question, combine these with a model-implied fair-probability benchmark. Measure the reaction separately in two windows: 0–10 seconds, where latency matters, and 10 seconds to 10 minutes, where overreaction or drift shows.

### Cited Findings
- **Second-by-second event study.** Croxson & Reade use Betfair order-book data recorded every second for 1,206 matches, with half-time goals as the identification device. — [1library](https://1library.net/document/qv141ngq-information-and-efficiency-goal-arrival-in-soccer-betting.html); [RES briefing](https://res.org.uk/mediabriefing/betting-on-football-matches/) [PEER-REVIEWED]
- **Surprise conditioning.** Choi & Hui use underdog goals as "surprising" events to separate overreaction from underreaction. — [EconPapers](https://econpapers.repec.org/article/eeejeborg/v_3a107_3ay_3a2014_3ai_3apb_3ap_3a614-629.htm) [PEER-REVIEWED]
- **Cross-venue lead–lag.** Pantera identified large in-game moves (5–10, 10–20 and 20+ percentage points) and measured which venue moved first and by how many seconds. They also used Kyle-lambda price impact over 60-second windows. — [Pantera Research Lab, Feb 2026](https://panteraresearchlab.xyz/research/the-super-bowl-of-prediction-markets-kalshi-and-polymarkets-battle-for-price-vs-liquidity/) [INDUSTRY/PRESS]
- **Exchange versus bookmaker comparison.** Reade's high-frequency comparison of exchange and dealer in-play prices offers a design for venue lead–lag analysis. — [ResearchGate PDF](https://www.researchgate.net/profile/J-James-Reade/publication/228720836_Exchange_vs_Dealers_A_High-Frequency_Analysis_of_In-Play_Betting_Prices/links/5cc4202f4585156cd7b496e4/Exchange-vs-Dealers-A-High-Frequency-Analysis-of-In-Play-Betting-Prices.pdf) [WORKING PAPER]
- **Benchmark calibration.** Robberechts et al. report ECE overall and late in the game. They show that benchmark miscalibration late in matches is a major pitfall. — [author PDF](https://www.janvanhaaren.be/assets/papers/kdd-2021-win-probability.pdf) [PEER-REVIEWED]

### Inferences
**Proposed test design** (synthesis by the researcher, not from a single source):

1. **Event timestamps.**
   - Get goal times from an official feed if available. Otherwise, infer the goal time from the venue's suspension or quote-pull timestamp, or from a jump in the fastest venue's price.
   - Record both the *true event time* and the *time the venue reflected it*. TV-based timestamps will be 5–15 seconds or more late and will create spurious "lags".
2. **Venue mechanics.**
   - Polymarket: model the empty book at kickoff and the 3-second (or 1-second) taker delay.
   - Betfair: model the suspension, the restart with an empty book, and the bet delay.
   - Kalshi: assume continuous trading unless pauses are observed in the data.
3. **Reaction measure.** For each goal, compute post-goal mid-price minus model-fair probability at +1, +3, +5, +10, +30, +60, +300 and +600 seconds. Also compute the same quantity minus the price at +10 minutes.
4. **Classifying the result.**
   - *Overshoot:* the immediate reaction exceeds the fair change, followed by reversion.
   - *Underreaction or lag:* continued drift in the same direction.
5. **Conditioning variables.**
   - Surprise: the scoring team's pre-goal implied win probability.
   - Minute of the goal, and score state (equaliser, go-ahead or extending a lead).
   - Home or away.
   - League liquidity.
   - Red-card state.
6. **Controls and inference.**
   - Exclude windows containing other events.
   - Cluster standard errors by match.
   - Use impulse-response or local projections of price on a goal dummy, interacted with surprise.
7. **Tradability.** Simulate fills against the actual order book with the venue's taker delay and fees (Novig and Kalshi taker fees; Betfair commission). A paper mispricing at +1 second is meaningless if takers cannot execute until +3 seconds and makers pull quotes in the meantime.
8. **Cross-venue test.** Test whether Polymarket's mid-price at t+5 to t+10 seconds can be predicted by Kalshi's price at t. Pantera's roughly 7-second median lead suggests yes; the question is whether it survives Polymarket's taker delay.

### Gaps
- I found no published study (peer-reviewed or credible industry) that runs a model-benchmarked post-goal overshoot test on Kalshi, Polymarket or Novig soccer markets specifically. This appears to be an open empirical question.
- I found no public dataset of tick-level Kalshi or Polymarket soccer prices aligned with official goal timestamps.
