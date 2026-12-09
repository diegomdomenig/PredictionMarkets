# Sports prediction markets misprice the margins, not the middle

*Internal research brief and test plan, compiled 2026-12-09. This is not the final paper. It synthesizes six sets of research notes into a list of hypotheses ranked by priority, a plan for collecting data, and a list of the access we need before collecting data from Kalshi, Polymarket (international and US) and Novig.*

**Evidence-tier labels used throughout:** **[PR]** peer-reviewed journal or refereed conference; **[WP]** working paper, preprint or thesis; **[PRAC]** practitioner, vendor, press, open-source or advocacy analysis; **[DOC]** official venue documentation or regulatory filing; **[SPEC]** our own hypothesis with no direct published evidence. "Unverified" means the research notes could not confirm the claim against a primary source.

The main pre-game moneyline on a liquid sports prediction market is close to efficient, so an edge will not come from there. At the close, Polymarket mids sit about **0.03 percentage points** from the de-vigged Pinnacle fair price and Kalshi mids about **0.17pp**. Kalshi trades 30–240 minutes before expiry are calibrated almost perfectly. What a taker actually pays at the close is the spread plus fees, about **0.75–1.0pp** ([nopredictions, OSS](https://github.com/davidhmsilva/nopredictions/pull/5); [Moshrefi 2026, WP](https://arxiv.org/html/2607.14430v1)).

The documented mispricings sit at the margins:

- **Taker flow.** On Kalshi, takers lost **−31.5%** on average after fees and makers lost **−9.6%**, in a sample dominated by non-sports markets ([Bürgi, Deng & Whelan, WP](https://www.karlwhelan.com/Papers/Kalshi.pdf)).
- **The final minutes before expiry.** Platt slopes reach **1.6 (NBA), 2.1 (MLB) and 4.6 (NHL)**, a slope above 1 meaning prices are too compressed toward 50%.
- **Parlays and combos.** They are marked up about **3% per leg** and win **2–10pp** less often than their price implies.
- **Thin markets.** Thin, new or secondary markets react more slowly to news and are where structural arbitrage survives longest.

Polymarket sports is a striking exception. The largest study finds the favorite-longshot bias "surprisingly absent" there ([Cardozo & Rivero-Wildemauwe, WP](https://arxiv.org/html/2609.12878)). Two lessons follow: the main market cannot be assumed to share the patterns of the margins, and every finding must be re-tested under the 2026 fee schedules, which most published samples predate.

Cross-venue arbitrage looks attractive in gross terms but mostly disappears at a taker-to-taker fee hurdle of about 3¢ at even-money prices. In-play latency edges belong to whoever has the fastest data and whichever venue's rules protect them, and broadcast watchers are not that group. Novig has no independent research and no public history at all.

The next phase is therefore mostly a data-engineering problem with a deadline. Order books, Polymarket's 1-minute price history (kept for at least 7 days) and everything on Novig must be **recorded live starting now**. Kalshi trades with the aggressor side, and Polymarket on-chain fills, can be backfilled for free later.

## Pre-game moneylines converge on sharp books, so the cost is the spread

The best-supported result is the "boring" one. Prediction-market prices on liquid pre-game moneylines are about as good as sharp sportsbook closing lines. They are therefore an attractive place to *execute* an edge found elsewhere, not a source of edge in themselves.

**Comparisons with Pinnacle and Betfair**

- **Soccer, at the close.** An open-source study of 222,338 settled Polymarket and 109,062 Kalshi soccer markets **[PRAC/OSS]** finds that on the same games at the close:
  - the Polymarket mid sits **+0.03pp** from Pinnacle's de-vigged fair price, and its taker-paid price +0.75pp;
  - the Kalshi mid sits **+0.17pp** away, and its ask +0.99pp;
  - Betfair and Pinnacle agree to 0.72pp mean absolute error.

  The author frames this as "a price-level observation, not an edge claim." Results at the 24h, 6h and 1h horizons were collected but not reported ([GitHub PR #5](https://github.com/davidhmsilva/nopredictions/pull/5)).
- **A single snapshot of 88 winner markets [PRAC, vendor].** After de-vigging:
  - median overround was **Polymarket 1.00% and Kalshi 1.02%, against Pinnacle 4.02%**;
  - medians sat 0.59pp (Polymarket) and 0.75pp (Kalshi) from Pinnacle fair;
  - raw comparisons that skip de-vigging falsely flag every Polymarket quote as +EV ([OddsPapi](https://oddspapi.io/blog/polymarket-api-kalshi-api-vs-sportsbooks-the-developers-guide/)).
- **Best-price frequency.** A vendor study reported secondhand **[PRAC]** found **Polymarket US had the best price 79.3% of the time** across 31,035 price tests on 488 games ([EyewitnessNewsTV](https://www.eyewitnessnewstv.com/gaming/polymarket-us-odds-vs-major-sportsbooks/)). That is a statement about low margin, not about mispricing.

**Kalshi calibration by time to expiry.** The 23M-trade Kalshi study **[WP]** finds moneyline trades **30–240 minutes before expiry "near-perfectly calibrated"** (power-law γ ≈ 1, Platt slope ≈ 1) in NBA, MLB and NHL ([Moshrefi 2026](https://arxiv.org/html/2607.14430v1)). One caution affects every later test: Kalshi game-market expiry may fall near or after the end of the game, so "minutes to expiry" may mean late in-play, not pre-game.

**Convergence toward kickoff is not smooth.** The evidence for the user's question about price efficiency approaching kickoff is nuanced:

- **MLB at four sportsbooks, 3,681 games [PR].** Forecasts "do not always improve monotonically." At the start of **weekend day games** they were significantly *worse* than 90 minutes earlier. Line changes were negatively autocorrelated (overreaction), and simple strategies would have been significantly profitable ([Simon 2024, *Management Science*](https://ideas.repec.org/a/inm/ormnsc/v70y2024i12p8583-8611.html)). The effect sizes could not be retrieved (INFORMS returned 403).
- **About 88,000 MLB games [WP, thesis].** Larger open-to-close moves are less accurate on average ([Bouchard 2019](https://dash.harvard.edu/bitstream/handle/1/37364609/BOUCHARD-SENIORTHESIS-2019.pdf?sequence=1)).
- **Over 100,000 contracts [PR].** Momentum and value move prices from open to close and are "completely reversed by game outcomes." The magnitudes did **not overcome sportsbook transaction costs** ([Moskowitz 2021, *Journal of Finance*](https://ideas.repec.Org/a/bla/jfinan/v76y2021i6p3153-3209.html)).

That last caveat is the opening. Kalshi's taker fee is about 1.75¢ at 50¢ and Polymarket's sports taker fee is 1.25¢, both far below the roughly 4.5% vig on a −110/−110 sportsbook line. Effects that were too small for sportsbooks therefore deserve a re-test on exchange prices. This is a **replication with a novel cost regime**.

**Who leads price discovery between venues and sharp books has not been studied.**

- Kalshi's price leadership over Polymarket is **stronger in sports**, and Polymarket leads in politics **[WP, abstract only]** ([Ng, Peng, Tao & Zhou, SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5331995)).
- In 281 UFC fights **no venue leads** **[WP, abstract only]** ([Adamczewski, SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7194218)).
- The notes found **no study of lead and lag between prediction markets and Pinnacle**, and nothing on Novig at all.

**Pinnacle's own close may be degrading as a benchmark [PRAC].** A back-test on about 193,803 European matches found realized value-bet ROI against Pinnacle's close of **1.9% vs 4.2% expected from 2023/24 onward**. In lower English leagues it was **7.5% vs 4.0%** ([Pinho, Dec 2025](https://networked.substack.com/p/a-view-from-the-pinnacle)). Our closing-line value (CLV) benchmark should therefore be a *consensus* sharp close (Pinnacle plus Betfair net of commission) checked against outcomes, not Pinnacle alone. The notes found no peer-reviewed bettor-level study showing that CLV predicts long-run profit. CLV is a proxy that must be checked against realized, fee-inclusive P&L.

**Pre-game news incorporation is the least-studied part of the pre-game window.**

- Prediction markets incorporate only about **0.64** of a one-minute change in benchmark probability at once. The remainder predicts drift over the following minutes, and underreaction is "substantially" larger when liquidity is low ([Angelini & De Angelis, June 2026, WP](https://arxiv.org/abs/2606.07811)).
- Press reports of an "80-minute" Polymarket repricing lag appear to describe the same preprint, but the link is unconfirmed ([Crypto Briefing, PRAC](https://cryptobriefing.com/polymarket-repricing-lag-80-minutes/)).
- Older peer-reviewed point-spread evidence on injury news is consistent with efficiency ([Sauer, PR](https://www.taylorfrancis.com/chapters/edit/10.4324/9780203986936-19/player-injuries-price-responses-point-spread-wagering-market-raymond-sauer)).
- No study times Kalshi, Polymarket or Novig against scheduled news such as NBA injury reports, NFL inactives or soccer lineups. That is open, novel ground. It requires timestamped live data that we must record ourselves.

## Longshot bias in sports lives in takers, final minutes and parlays

The favorite-longshot bias (FLB) is real, but it is *conditional*. It concentrates in the taker side of trades, in thin markets, near expiry and in combinations of legs. Tested unconditionally on liquid sports markets, it largely disappears.

**The classic and exchange evidence**

- **Sportsbooks and racetracks.** The FLB is canonical there ([Thaler & Ziemba 1988, PR](https://www.aeaweb.org/articles?id=10.1257/jep.2.2.161); [Snowberg & Wolfers 2010, PR](https://www.nber.org/papers/w15923)). The notes summarized both from background knowledge without re-fetching them.
- **Betfair, more than 200,000 soccer matches (2022–2024) [WP].** A Mincer–Zarnowitz regression on last-traded pre-kickoff prices across **601,866 outcomes cannot reject unbiasedness** (p = 0.21). The bias instead appears in *who* trades:
  - pre-match 1X2 **takers lose −2.5% and makers earn +0.6%** (t = 11.8);
  - on totals, takers lose −2.2% and makers earn +2%;
  - **the standard deviation of maker returns is 198%**, which implies a Kelly stake of only about 0.5% of wealth ([Whelan 2025, MPRA](https://mpra.ub.uni-muenchen.de/126351/1/MPRA_paper_126351.pdf)).
- **Betfair EPL [PR].** A smaller study found a *reverse* FLB, with favorites slightly overstated ([Angelini, De Angelis & Singleton 2022](https://cris.unibo.it/retrieve/8c5e3d3d-d36f-4279-b566-da91767d1a5c/information_efficiency_angelini_de_angelis_singleton.pdf)). Whelan attributes this to sample size.
- **US moneyline sports.** NHL and MLB have historically shown weak or reverse FLB **[PR]** ([Woodland & Woodland 2011](https://ideas.repec.org/a/sae/jospec/v12y2011i1p106-117.html)). A later thesis contests the MLB reversal **[WP]** ([EUR thesis](https://thesis.eur.nl/pub/18697/MA_Thesis_StefanvanderLee_333124.pdf)).

The design implication is clear: stratify every FLB test by market type, sport, liquidity, time to expiry and aggressor side.

**The main Kalshi study [WP].** It analyzes 313,972 contract-prices from 2021 to April 2025 ([Bürgi, Deng & Whelan](https://www.karlwhelan.com/Papers/Kalshi.pdf); [VoxEU](https://cepr.org/index%2Ephp/voxeu/columns/economics-kalshi-prediction-market)). Its findings:

- Contracts at **10¢ or less lose more than 60%**. Returns are small and **significantly positive above 70¢** after fees.
- **Takers average −31.46% and makers −9.64%.** Makers buying at 50¢ or more earn **+2.6%**.
- The data identify maker and taker directly, so no Lee–Ready classification is needed.

Three caveats limit how far this carries to sports:

- The figures are equal-weighted per contract and dominated by 1–10¢ contracts. They are not dollar-weighted P&L.
- **Sports has no separate column.** Sports volume only began in January 2025, and the authors say results are insensitive to dropping the category that contains it.
- The bias is shrinking: the price slope coefficient fell from 0.048 (2024) to 0.021 (2025).

A Kalshi sports replication on 2025–2026 data, split by maker and taker, has not been published. It is our **highest-value cheap replication**, because Kalshi's public trade endpoint exposes the aggressor side for free.

**The final minutes and parlays are where the sports-specific distortions show up [WP].** Across about 23M Kalshi NBA, MLB and NHL trades (March–May 2026; [Moshrefi](https://arxiv.org/html/2607.14430)):

- **Final 10 minutes before expiry.** Calibration becomes "step-like", with Platt slopes of **NBA 1.62, MLB 2.05 and NHL 4.56**. NHL contracts priced 10–40¢ in the final 10 minutes "resolve favorably almost never." The author attributes this to insurance or hope buying by holders of losing positions.
- **This matches peer-reviewed field evidence.** In over 5M Betfair transactions, markets **overreact to weak signals and underreact to strong late-game signals** ([Augenblick, Lazarus & Thaler, reported as QJE](https://ebenlazarus.github.io/OverUnderinference.pdf); [Haas summary](https://newsroom.haas.berkeley.edu/magazine/spring-2025/the-over-under-conundrum/)). Whelan likewise finds second-half longshots lose heavily on Betfair even for makers.
- **Parlays.** In 12,639 cross-game parlays, the execution price divided by the product of leg prices has a median of **0.991 at 2 legs and 1.305 at 11 legs**. That is about **3% inflation per leg** (R² ≈ 0.94). A parlay priced at 0.30 wins about 24%.

Moshrefi did not test maker versus taker returns, post-fee profitability or same-game combos. There is a structural obstacle to trading the parlay result: **retail users can only be takers on Kalshi combos** **[PRAC]** ([OddsShopper](https://www.oddsshopper.com/articles/prediction-markets/kalshi-correlated-parlays)). The edge belongs to whoever quotes combos, so for us replication is cheap but trading may be infeasible.

**Polymarket sports contradicts the Kalshi pattern.** The largest Polymarket study **[WP]** covers 588M trades, of which sports is **16.1% of purchases but 36.8% of dollars**. It finds the FLB "surprisingly absent in Sports" ([Cardozo & Rivero-Wildemauwe](https://arxiv.org/html/2609.12878)):

- Longshots (<10¢) return **+2.43¢ equal-weighted** (CI −0.93 to +5.79).
- Favorites (≥90¢) return **−0.230¢ equal-weighted** (CI −0.285 to −0.174).
- Across all categories, the sign of the longshot result flips when returns are grouped by parent event.
- Returns exclude fees, and most of the sample predates sports fees.

A Princeton thesis **[WP, metric unverified]** instead ranks sports as the *worst*-calibrated domain ([Princeton](https://theses-dissertations.princeton.edu/entities/publication/d5708372-5ea3-4252-b669-7f9cee07387c)). A search snippet from another preprint says sports is well calibrated at short horizons but underconfident beyond one month **[WP, unverified snippet]** ([Le 2026](https://arxiv.org/abs/2602.19520)).

Our working hypothesis reconciles these results. Liquid sports prices on both venues are anchored to sharp sportsbook lines, so FLB appears only where that anchor is missing: in-play, near expiry, props, parlays, futures and minor leagues. The large average dollar size of Polymarket sports trades is consistent with professional, line-anchored flow.

**Fees decide which side of the bias can be monetized.** Both venues charge in proportion to P(1−P). That fee is largest as a *share of price* on longshots, where buying is already worst, so the documented edges survive mainly on the short-longshot or long-favorite side, and best as a maker. The table below applies the cited formulas; the arithmetic is ours.

| Price | Kalshi taker 0.07·P(1−P) | Kalshi maker, sports series 0.0175·P(1−P) | Polymarket intl sports taker 0.05·P(1−P) | Polymarket intl maker | Novig pregame straight | Novig live taker (disputed 0.03 or 0.06) |
|---|---|---|---|---|---|---|
| 5¢ | 0.33¢ (6.7% of price) | 0.08¢ | 0.24¢ | 0, plus rebates | 0 | 0.14–0.29¢ |
| 20¢ | 1.12¢ | 0.28¢ | 0.80¢ | 0, plus rebates | 0 | 0.48–0.96¢ |
| 50¢ | 1.75¢ | 0.44¢ | 1.25¢ | 0, plus rebates | 0 | 0.75–1.5¢ |

Sources for the fee formulas:

- **Kalshi.** Fees are rounded up per order, so a 1-lot at 50¢ pays a full 1¢. Of 12,699 series, **129 carry maker fees and 106 of those are sports**. Some MLB series charge half rates ([Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf); [OddsShopper, Aug 2026](https://www.oddsshopper.com/articles/prediction-markets/kalshi-fee-schedule-by-market)).
- **Polymarket international.** Sports taker feeRate 0.05, makers never charged, and taker fees fund maker rebates **[DOC]** ([Polymarket fees](https://docs.polymarket.com/trading/fees)). Earlier sports rates were lower, and secondary sources conflict on the history ([iGaming Business](https://igamingbusiness.com/prediction-markets/polymarket-sports-fee-hike-2026/)).
- **Novig.** Fees are reported only by affiliate sites, and the live coefficient is disputed ([Dimers](https://www.dimers.com/prediction-markets/novig/fees); [Phandroid](https://phandroid.com/prediction-markets/novig/fees/); [Football365](https://www.football365.com/reviews-us/novig/fees)).
- **Polymarket US.** Its fee schedule could not be verified at all.

## In-play edges belong to the fastest participant, and venue rules decide who that is

**Goal reactions on Betfair [PR].** The peer-reviewed soccer evidence fits together once surprise is taken into account:

- Using goals scored just before half-time, when play stops but trading continues, Betfair prices react quickly and fully and barely drift. This is semi-strong efficiency ([Croxson & Reade 2014, *Economic Journal*](https://econpapers.repec.org/paper/birbirmec/11-01.htm)).
- Bettors **underreact to moderately surprising goals and overreact to highly surprising ones**, such as goals by heavy underdogs ([Choi & Hui 2014, *JEBO*](https://ideas.repec.org/a/eee/jeborg/v107y2014ipbp614-629.html)).
- In EPL in-play odds, a first goal by the favorite was treated as more decisive than it was, and a first goal by the longshot as less decisive ([Angelini et al. 2022, IJF](https://cris.unibo.it/retrieve/8c5e3d3d-d36f-4279-b566-da91767d1a5c/information_efficiency_angelini_de_angelis_singleton.pdf)). Its full post-goal drift results could not be read.

The practical implication is that a test pooling all goals will probably find nothing, because the opposite-signed effects cancel. The test must condition on the scoring team's pre-goal implied probability, on the minute and on the score state. No published study runs such a model-benchmarked post-goal test on Kalshi, Polymarket or Novig, so this is **novel**.

**A fair benchmark exists for soccer.** A Bayesian model of remaining goals reports an **expected calibration error of 0.002 in the final 10% of matches**. It also shows that models borrowed from other sports are badly calibrated late in games, which makes any claim of late-goal mispricing benchmark-sensitive ([Robberechts, Van Haaren & Davis, KDD 2021, PR](https://www.janvanhaaren.be/assets/papers/kdd-2021-win-probability.pdf)).

**Latency is a ladder, and TV sits at the bottom.** All figures below come from practitioner sources only:

| Source of information | Approximate delay |
|---|---|
| Courtsiders in the venue | 0 seconds |
| Official scout feeds | About 0.3–3 seconds |
| Sportsbook repricing or suspension | Within seconds |
| Cable TV | About 5–15 seconds |
| Streaming | 15–60 seconds or more |

Sources: [Tech Insider](https://tech-insider.org/why-live-football-odds-freeze/); [FirstKick](https://firstkick.live/live-streaming-delays-sports-betting-latency-technology/); [track360](https://track360.io/blog/live-in-play-betting-operator-economics-trading-stack-2026).

Betfair suspends markets on goals, cancels unmatched orders, and imposes an in-play delay of about 5 seconds on soccer. Its newer **Passive Bet Delay** exempts resting orders, which tilts the timing advantage toward makers **[PRAC]** ([Caan Berry](https://caanberry.com/betfair-exchange-in-play-delay-explained/); [bettingexchange.net](https://bettingexchange.net/en/betfair/passive-bet-delay)). Any edge we claim from watching a broadcast should be treated as an error in our timestamps until proven otherwise.

**Venue mechanics differ sharply and determine who can monetize an edge.**

- **Polymarket [DOC].** It **cancels all resting limit orders at the official game start**. It imposes a **3-second delay on marketable sports orders**, which cannot be cancelled during the wait, and was testing a **1-second delay on NBA and MLB** ([Polymarket Help](https://help.polymarket.com/en/articles/13364444-limit-orders); [Order lifecycle](https://docs.polymarket.com/concepts/order-lifecycle)).
- **Kalshi.** Its documented pauses relate only to maintenance ([Kalshi docs](https://docs.kalshi.com/getting_started/maintenance_and_pauses)). It filed with the CFTC to allow order delays in December 2025, but whether the delays took effect is **unverified** ([Gambling911, PRAC](https://gambling911.com/prediction-markets/kalshi-delay-implementation-on-order-executions-120925)).
- **Crypto.com.** A comparable CFTC venue, it delays retail orders by about 3 seconds and exempts professional liquidity providers **[PRAC]** ([Yogonet](https://www.yogonet.com/international/news/2025/12/11/116729-cryptocom-implements-a-threesecond-delay-for-retail-users-in-its-sports-eventbetting-market)).
- **Novig.** Its live mechanics are undocumented in any source the notes found.

**Kalshi reprices first.** In NFL games **[PRAC]**, Kalshi led about **80% of large in-game repricings by a median of about 7 seconds**, and showed higher in-game volatility ([Pantera Research Lab, Feb 2026](https://panteraresearchlab.xyz/research/the-super-bowl-of-prediction-markets-kalshi-and-polymarkets-battle-for-price-vs-liquidity/)):

| Move size | Kalshi lead rate | Events |
|---|---|---|
| 5–10pp | 78.6% | 1,236 |
| 10–20pp | 86.7% | 459 |
| 20pp or more | 85.7% | 126 |

Polymarket's liquidity was about 3–4 times deeper by Kyle's lambda. An NBA event study of scoring plays **[OSS]** finds Kalshi reaching half-adjustment about 3 seconds before Polymarket. Part of that gap may come from how often Polymarket trades, which limits how often its price is observed ([Cortes-Tejada](https://github.com/fernando-cortes-tejada/price-discovery)).

Two readings fit the Kalshi lead, and Pantera does not separate them: faster information incorporation, or noisier overshoot that later reverts. Polymarket's lag is partly mechanical (the 3-second delay plus blocks of about 2 seconds), so a Kalshi→Polymarket signal may be real but hard to trade on Polymarket's taker side. Kalshi, with immediate matching and no documented scoring pauses, is where resting quotes face the most stale-quote risk. It is also where measuring maker adverse selection (markouts) is most informative.

## Cross-venue gaps mostly die at the 3-cent fee hurdle, so venue structure matters more

**No public study measures sports price gaps between Kalshi, Polymarket and Novig.** The adjacent evidence:

- **Non-sports markets [WP].** Across 102,275 events, median prices of the most liquid matched pairs sit **2–4% from execution-adjusted parity**, and Kalshi–Polymarket leadership is "nearly balanced." Sports are excluded ([Gebele & Matthes, arXiv 2601.01706](https://arxiv.org/html/2601.01706v1)).
- **Polymarket NBA, 75.1M order-book snapshots from 173 games [WP]:**
  - single-market arbitrage existed only **0.0001% of the time** (median 3.6 seconds);
  - combinatorial moneyline-versus-spread arbitrage existed 0.176% of the time, with a median yield of 101 bps;
  - **76.9% of episodes could not absorb $100**, for total profit of $559.59 ([Cheng, Yang & Zou, arXiv 2605.00864](https://arxiv.org/html/2605.00864v1)).
- **Polymarket overall [PR conference].** An on-chain study estimates about **$40M of realized arbitrage profit** on Polymarket from April 2024 to April 2025, within single markets and across logically linked markets ([Saguillo et al., AFT 2025](https://arxiv.org/abs/2508.03474)). One set of notes flagged this figure for re-checking against the paper text.
- **Practitioners [PRAC].** They describe gross gaps of 1–5¢ that shrink to about 0.5–1.5¢ after fees ([Tech-Insider](https://tech-insider.org/prediction-markets/prediction-market-arbitrage/)).

Applying the fee formulas, a taker-to-taker pair at P ≈ 0.50 costs:

- **Kalshi + Polymarket international: about 3.0¢.**
- **Kalshi + Novig pregame straight: about 1.75¢.**
- **Kalshi maker + Polymarket taker: about 1.7¢,** with fill risk on the maker leg.

Typical 1–5¢ gross gaps therefore mostly disappear at even-money prices. Surviving opportunities need a maker leg, lopsided prices, Novig's zero-fee pregame leg, or thin markets where gaps last longer.

The pair is also not riskless:

- **Settlement rules differ.** Kalshi and Polymarket can differ on settlement source, deadline and void handling ([OddsShopper](https://www.oddsshopper.com/articles/prediction-markets/prediction-market-arbitrage)), and a Super Bowl halftime market was settled inconsistently across the two ([Gambling Insider headline](https://www.gamblinginsider.com/news/110468/kalshi-polymarket-cardi-b-halftime-settlement-cftc-complaint)).
- **Capital cannot be netted** across venues, so each leg must be funded in full.
- **UMA disputes** can hold international Polymarket settlement for days or weeks ([DeFi Rate](https://defirate.com/prediction-markets/how-contracts-settle/)).

**Venue differences set where to look.** The table summarizes the structural features that matter for alpha.

| Feature | Kalshi | Polymarket international | Polymarket US | Novig |
|---|---|---|---|---|
| Regulator and settlement | CFTC DCM; central settlement under Kalshi's rules | Crypto CLOB on Polygon; USDC; UMA optimistic oracle (2-hour challenge, longer if disputed) | CFTC (via QCEX acquisition); USD; central clearing, no UMA | CFTC DCM (Ludlow Exchange, designated Jun 16 2026); launched Aug 4 2026; sports only; 21+ |
| Sports taker fee | 0.07·P(1−P), rounded up per order | 0.05·P(1−P) | **Unverified; sources conflict** | 0 pregame straights; live, futures and parlays disputed (0.03 or 0.06·P(1−P)) |
| Sports maker fee | 0.0175·P(1−P) on 106 sports series | 0, plus rebates and liquidity rewards | Unverified | 0, plus "Novig Points" |
| Live mechanics | Immediate matching; no documented scoring pause; delay filing unconfirmed | Book wiped at game start; 3s taker delay (1s test on NBA and MLB) | Unverified | Undocumented |
| Liquidity providers | Susquehanna, Jump, in-house market maker, incentive programs | Bots, rewards farmers | Thin, possibly split from international | House acts as market maker on thin markets; thinner than Kalshi |
| Flow character | Combos were 68% of volume in Oct 2026 | 37% of sports dollars on 16% of trades (large tickets) | Unknown | Likely retail (former sweepstakes users); unquantified |
| Public history | Trades with taker side and 1-minute candles, free | On-chain fills free; 1-minute prices decay | Public gateway reportedly open; depth of history unknown | **None public** |

Sources for the table: [Kalshi fees](https://kalshi.com/docs/kalshi-fee-schedule.pdf); [Polymarket fees](https://docs.polymarket.com/trading/fees); [Polymarket limit orders](https://help.polymarket.com/en/articles/13364444-limit-orders); [Covers on Novig designation](https://www.covers.com/industry/novig-cftc-approval-prediction-market-designation-launch-june-2026); [Casino.org on Novig house market making](https://www.casino.org/us/predictions/novig/); [Sacra on combos](https://sacra.com/research/kalshi-at-74-percent-of-us-prediction-markets); [Front Office Sports on market makers](https://frontofficesports.com/article/demystifying-the-role-of-market-makers-in-prediction-markets/); [Bitcoin Magazine on Polymarket US](https://bitcoinmagazine.com/markets/polymarket-rolls-out-us-app); [Novig docs](https://docs.novig.com).

The structural picture is as follows:

- **Kalshi carries the most professional liquidity and the most retail, parlay-heavy flow.** Its maker fees on sports nudge quotes wider.
- **Polymarket international is the cheapest venue to provide liquidity on,** but may be off-limits to a US-based user.
- **Novig is the cheapest venue to take on pregame and the least studied.** Its house market-making on niche markets invites a direct test against sharp books.
- **For a US user the practical arbitrage set is Kalshi, Polymarket US and Novig.**

## Less-studied pockets: wallets, news, rewards, thin leagues

Beyond the named topics, the notes identify several further sources of inefficiency. Some rest on published evidence; most are our own hypotheses.

- **Skilled wallets on Polymarket [WP, figures from press coverage].** About **3.14% of Polymarket accounts are skilled winners**. **44% of them stay skilled out of sample**, compared with roughly 10% persistence for mutual funds, and their order imbalance predicts price changes and outcomes ([Gómez-Cram, Guo, Jensen & Kung, CEPR DP21615](https://cepr.org/publications/dp21615); [Casino.org](https://www.casino.org/news/84-of-polymarket-traders-arent-profitable/)). No sports-only breakdown exists. Replicating within sports, and turning skilled-wallet order imbalance into a market-level signal, are both feasible with free on-chain data. Kalshi cannot be studied this way because it has no public account-level data.
- **Fresh-wallet and insider signatures.** A UC thesis claims on-chain signatures isolate insider trading in Polymarket NBA markets **[WP, snippet only]** ([eScholarship](https://escholarship.org/content/qt67x6v3qd/qt67x6v3qd.pdf)). Trading *on* detected insider flow carries regulatory and reputational risk that we should not ignore.
- **Polymarket liquidity rewards [DOC].** Rewards score two-sided depth near the midpoint, and **over $5M** was allocated to sports and esports for April 2026 ([Polymarket docs](https://docs.polymarket.com/programs/liquidity-rewards.md)). Polymarket US's own CFTC filing names the "Mid-Event" period as the time of highest adverse selection ([CFTC filing](https://www.cftc.gov/filings/orgrules/rules11032642173.pdf)). That suggests a non-informational edge: make markets pre-game only, anchored to the sharp no-vig price, and pull quotes before lineup news and kickoff. Profitability evidence is practitioner-only ([microstructure note](https://avdheshcharjan.github.io/notes/polymarket-mm.html)).
- **Behavioral biases that have not been tested on prediction markets.**
  - Bettors favored visiting favorites, and bookmakers priced to exploit it **[PR]** ([Levitt 2004](https://www.stat.berkeley.edu/users/aldous/157/Papers/Levitt_Gambling_2004.pdf)).
  - NFL bettors picked favorites 89% of the time **[PR]** ([Simmons et al., via Data Colada](https://datacolada.org/14)).
  - 64.4% of NFL totals money goes to overs **[PRAC]** ([Covers](https://www.covers.com/industry/nfl-betting-behavior-miami-university-professor-examines-the-role-of-momentum-nov-23-2026)).

  None of these has been tested on Kalshi, Polymarket or Novig. A ResearchGate listing that claims a Kalshi NBA and NFL hot-hand study could not be confirmed and should be treated as unverified.
- **Internal consistency across related markets [SPEC].** Futures that sum to more than 100%, stale long-tail futures after eliminations, game-versus-series-versus-futures consistency, and monotonicity of spread and total ladders all fall here. They extend the general Polymarket arbitrage result but have no sports-specific study. The most practical model-based edge is probably to use a model as a *consistency engine*: translate a liquid moneyline into fair prices for thin correlated markets (ladders, correct score, props), rather than trying to out-predict the main line, which mid-life calibration suggests is futile.
- **Smaller structural ideas [SPEC].** Post-final settlement lag, rule mismatches (overtime, postponement, "did not play"), listing-window mispricing before market makers arrive, overnight staleness, and a lockup-yield difference on long-dated futures. Each is cheap to test once the recorders are running.

## Prioritized hypothesis table

Priority reflects expected information value × feasibility × urgency. **P1** means start now, because the data decays or the replication is cheap and anchors everything else. **P2** means run once live data accumulates or after modest spending. **P3** means opportunistic, low capacity or speculative. "Keys" means user-supplied credentials or paid data required for the *research* test. Trading tests additionally require trading keys on that venue.

| ID | Claim | Existing evidence (tier) | Replication or novel | Data required and source or endpoint | Statistical test | Keys / paid | Priority, feasibility |
|---|---|---|---|---|---|---|---|
| H1 | On Kalshi sports (2025–26), taker returns fall monotonically as price falls; makers beat takers; the gap is larger in wide-spread or low-volume markets | Bürgi et al. **[WP]**, mostly non-sports; Whelan Betfair **[WP]** | Replication extended to sports | Kalshi `GET /markets/trades` and `/historical/trades` (`taker_outcome_side`, `taker_book_side`); `/markets` and `/historical/markets` for settlement; `/series` to select sports; fee history from Get Series Fee Changes | Returns by 1–99¢ bucket, equal- and dollar-weighted, before and after fees (maker fee on 106 sports series); Mincer–Zarnowitz / logit regression with event-clustered SEs; maker-minus-taker difference by bucket; interactions with spread and volume | None | **P1**, high: free and backfillable |
| H2 | Kalshi moneylines are calibrated 30–240 min before expiry but step-like in the last 10 min (NHL > MLB > NBA). Buying 85–95¢ / selling 5–40¢ there is profitable after fees, more so for makers | Moshrefi **[WP]**; Augenblick et al. **[PR, reported]**; Whelan Betfair second halves **[WP]** | Replication plus tradability extension (quotes, not trades) | Kalshi trades plus 1-min bid/ask candles (`/series/{s}/markets/{t}/candlesticks`, `period_interval=1`); **live orderbook websocket** for executable prices; game state from play-by-play (nba_api / NHL / nflfastR) | Platt, power-law and Prelec fits per time-to-expiry bucket and sport, compared by AIC/BIC; expected value of buying at the ask after fees by bucket; control for game state (empty net, 9th inning); bootstrap by game | None for backfill; Kalshi key advised for the websocket | **P1**, high. NBA and NHL are in season now; MLB from spring, or backfill |
| H3 | Kalshi (and Polymarket) combos trade above the product of their legs, about 3%/leg, rising with leg count; win rates fall 2–10pp short | Moshrefi **[WP]** (2-week window); Gambling Insider **[PRAC]** | Replication over a longer window, plus a same-game split (novel) | Kalshi `Get Multivariate Events` plus combo trades; leg prices at the same timestamp from candles | Log-median ratio regressed on leg count; calibration of combo price vs outcome; same-game vs cross-game; implied P&L of being short combos | None to measure; trading likely infeasible (retail takers only on Kalshi combos) | **P1** to measure (cheap); low tradability |
| H4 | The Polymarket sports FLB is absent pre-fee (Cardozo) and negative for ≥90¢ favorites; this holds after the current 0.05 sports fee | Cardozo & Rivero-Wildemauwe **[WP]**; conflicting Princeton thesis **[WP]** | Replication plus a post-fee update | On-chain fills (Dune `polymarket_polygon.market_trades`, HF `SII-WANGZJ/Polymarket_data`, or Polygon RPC); Gamma metadata to tag sports | Bucket returns equal-weighted, pooled and grouped by parent event; Mincer–Zarnowitz; maker vs taker after fixing the exchange-as-taker legs | None (Dune API key optional) | **P2**, high: backfillable |
| H5 | Pre-game prediction-market prices match a de-vigged consensus sharp close at the close, but deviate more at 24h, 6h and 1h, and in lower leagues and US props | nopredictions **[OSS]** (soccer close only); OddsPapi **[PRAC]**; Pinho **[PRAC]** | Close: replication. Horizons, US sports and Novig: novel | Kalshi 1-min candles; Polymarket Data API v2 `/v2/prices-history` (1-min **within 7 days**); Novig recorded book; Betfair historical; football-data.co.uk; The Odds API historical (5-min) | Log loss and Brier vs benchmark with Diebold–Mariano or paired bootstrap; Mincer–Zarnowitz; encompassing regression (outcome on venue and sharp logits); all by time-to-start bucket and league tier | Odds API paid; Betfair data for soccer; Novig key | **P1**: recording is urgent; analysis P2 |
| H6 | Prediction-market prices overreact within the pre-game window (negative autocorrelation; large moves revert). A fade strategy clears exchange fees where it failed against sportsbook vig | Simon **[PR]**; Bouchard **[WP]**; Moskowitz **[PR]** | Replication in a new cost regime | Kalshi 1-min candles from listing; Polymarket recorded mids; sharp-book snapshots | Variance ratios and autocorrelation of mid changes; event study of moves > k pp; fade P&L after fees and spread with block bootstrap by game | Odds API paid (benchmark) | **P2**, medium |
| H7 | Lead and lag between Kalshi, Polymarket, Polymarket US, Novig and Pinnacle pre-game: prediction markets follow sharp books; Kalshi leads Polymarket in sports | Ng et al. **[WP]**; Adamczewski **[WP]**; none vs Pinnacle | Partly replication; vs Pinnacle novel | Timestamped mids from all venues (websockets); a sharp-book feed at second-level resolution (paid reseller; Odds API 5-min is too coarse) | Hasbrouck information share; Granger causality; cross-correlation at lags | Sharp-book live feed (paid); Novig and Polymarket US keys | **P2**, medium-low: benchmark access is the constraint |
| H8 | After goals, prices on prediction markets underreact to moderate surprises and overreact to big ones (underdog goals), with reversion within minutes | Choi & Hui **[PR]**; Croxson & Reade **[PR]**; Angelini et al. **[PR]** | Novel on prediction markets | **Live** orderbooks for Kalshi, Polymarket and Novig soccer; goal wall-clock times (Sportradar, or the Polymarket sports websocket, or the jump in Betfair suspension or the fastest venue); Betfair Pro (50ms) benchmark | Local projections of (mid − model fair) at +1s…+600s on goal × surprise; benchmark from a Poisson/Skellam or Robberechts-style model; match-clustered SEs; exclude windows with other events | Betfair Pro (paid); Sportradar (paid) or a self-built timestamp proxy | **P1** to record; **P2** to analyze |
| H9 | Kalshi leads Polymarket in-play by several seconds; Kalshi at t predicts the Polymarket mid at t+5–10s; the signal is (or is not) tradable through Polymarket's taker delay | Pantera **[PRAC]**; Cortes-Tejada **[OSS]** | Replication plus tradability (novel) | Live websockets for both venues with local receive timestamps; Polymarket order lifecycle (delay) | Event study of large moves; predictive regression; fill simulation against the recorded book with the 3s/1s delay and fees | Polymarket trading key needed only for the live test | **P1** to record; P2 |
| H10 | Kalshi resting quotes are picked off after scoring events (negative maker markouts at 1–10s); spreads widen accordingly | Pantera adverse-selection hypothesis **[PRAC]**; Polymarket US filing on "Mid-Event" **[DOC]** | Novel | Kalshi orderbook delta plus trade websocket; event timestamps | Markouts of maker fills at 1s, 5s, 30s and 300s, conditional on event proximity; compare with Polymarket | Kalshi key (websocket) | **P2** |
| H11 | Sports price gaps between Kalshi, Polymarket US and Novig exceed fee hurdles in thin markets and props, but rarely in main moneylines; gaps last seconds to minutes; executable depth is small | Gebele & Matthes **[WP]** (non-sports); Cheng et al. **[WP]**; practitioners **[PRAC]** | Novel for sports | Simultaneous book snapshots for all three venues (+ Polymarket intl if accessible); contract rule text snapshot | Frequency, duration and size of fee-adjusted gaps; executable depth at the gap; survival analysis of gap closure | Novig key (mandatory); Polymarket US key possibly | **P1** to record |
| H12 | Novig's house-quoted niche props and small leagues are mispriced vs sharp books | Casino.org on house market making **[PRAC]**; no study | Novel | Novig catalog and book (signed API); The Odds API props | Distance from de-vigged sharp price; Brier vs benchmark; P&L of trading toward the sharp price | Novig key; Odds API paid | **P2** |
| H13 | Prediction markets underreact to scheduled news (NBA injury report, NFL inactives, soccer lineups); underreaction is larger in thin markets and props; team props lag the moneyline | Angelini & De Angelis 0.64 **[WP]**; Sauer **[PR]** (efficient spreads) | Partly replication; novel on these venues | Live mids on all venues; timestamped news (record the official reports); sharp-book benchmark | Regress price change on benchmark change with lagged terms (the 0.64 design); drift after news; Tsang–Yang permanent-vs-transitory decomposition | Sharp-book feed (paid) | **P2** |
| H14 | The gap to Pinnacle is larger in lower leagues, low-profile sports, new listings, overnight and on marquee-event days | Pinho lower leagues **[PRAC]**; Angelini & De Angelis on low liquidity **[WP]**; otherwise **[SPEC]** | Novel | Polymarket soccer back-history (on-chain plus 1-min while it lasts); Kalshi candles; football-data.co.uk / Betfair | Brier and log loss by league tier; |price − sharp| vs minutes since listing and hour of day; dummy for a concurrent marquee event | Betfair / Odds API | **P2** |
| H15 | Favorites, popular teams, overs and props-overs trade at a premium to sharp no-vig on prediction markets, more so for primetime games | Levitt **[PR]**; Simmons et al. **[PR]**; Miami study **[PRAC]**; none on these venues | Novel on these venues | Kalshi totals and props trades; Polymarket fills; Odds API | Residual (venue − sharp) regressed on popularity proxies and TV slot; over vs under calibration | Odds API paid | **P2** |
| H16 | Sports skill on Polymarket persists out of sample; skilled-wallet order imbalance predicts drift over 5–60 min after fees; fading "skilled losers" works | Gómez-Cram et al. **[WP]** (press figures) | Replication (sports only) plus novel signal | On-chain fills with wallets (Dune/HF/RPC); Data API v2 `/v2/trades` with `taker_only=false` | Classify on season t, test on t+1; predictive regression of returns on imbalance with clustered SEs; after fees | None | **P2**, high feasibility |
| H17 | Pre-game Polymarket market making that farms liquidity rewards earns positive returns after adverse selection | Polymarket rewards docs **[DOC]**; profit claims **[PRAC]** | Novel (rigorous version) | Per-market reward configuration (**snapshot daily**); book; on-chain fills | Simulated rewards + spread − markouts by time-to-start bucket; live pilot | Polymarket trading keys (and access) | **P2**; access-dependent |
| H18 | Structural consistency: futures sums above 1 + costs, stale tails after elimination, game vs series vs futures, ladder monotonicity and key-number mass | Saguillo et al. **[PR conf.]** (general); otherwise **[SPEC]** | Novel | Gamma negRisk events; Kalshi event markets; ladder snapshots every N seconds | Frequency and size of violations net of costs; time to close; model-implied fair prices | None | **P3** |
| H19 | Rule mismatches (overtime, postponement, "did not play") are priced inconsistently across venues; dispute paths mispriced | Settlement-divergence case **[PRAC]**; **[SPEC]** | Novel | Rule text snapshot at listing; resolution records; UMA dispute logs | Price the rule difference with base rates; compare with the observed cross-venue spread | None | **P3** |
| H20 | Post-final settlement lag offers carry (97–99.5¢ asks before settlement); encompassing tests of public models (Elo, nflfastR) add nothing to main lines but help props | **[SPEC]**; Moshrefi calibration **[WP]** | Novel | Book after the result timestamp; league result APIs; model outputs | Time to settlement and reversal rate; encompassing regression | None | **P3** |

**Power is the hidden constraint.** With Betfair-like maker-return dispersion (standard deviation **198%** ([Whelan](https://mpra.ub.uni-muenchen.de/126351/1/MPRA_paper_126351.pdf))), detecting a 2% mean edge at the 5% level needs roughly (1.96 × 1.98 / 0.02)² ≈ **38,000 independent bets**. That is our arithmetic, and clustering within events raises it further. Trade-level datasets (H1, H2, H4, H16) can reach this. Live-recorded event studies (H8–H13) will need a full season or more, and should report calibration and price-path statistics rather than raw P&L until the sample is large. Le's finding that about half of raw calibration-slope variation is estimation noise under event-clustered standard errors reinforces the point ([arXiv 2602.19520, WP](https://arxiv.org/abs/2602.19520)).

## Record now: what cannot be backfilled

The single most important operational decision is to start websocket recorders this week. Historical order-book depth is unavailable from Kalshi and Polymarket and must be recorded live or bought from vendors who were already recording ([Probalytics](https://www.probalytics.io/); [TickFoundry](https://tickfoundry.com/)). Polymarket's fine-grained price history decays: the Data API v2 guarantees **1-minute buckets for at least 7 days, 5-minute for 60 days and 30-minute for 90 days**, with only 3h and 12h buckets back to 2022 ([Data API v2 OpenAPI](https://data-api.polymarket.com/v2/openapi.json)). The CLOB `prices-history` endpoint returns resolved markets only at 12-hour or coarser granularity ([issue #216](https://github.com/Polymarket/py-clob-client/issues/216)). Novig has no public history at all ([Novig docs](https://docs.novig.com)).

The season context matters too. As of December 2026, NBA, NHL, NFL and European soccer are live, so in-play and late-game recordings can start immediately. MLB late-game tests (H2) must rely on Kalshi's backfillable trades until the season resumes.

| Data stream | Backfillable? | Action | Endpoint or source |
|---|---|---|---|
| Kalshi L2 order book (sports series) | **No** | Record now: snapshot plus deltas with local receive timestamps | Kalshi websocket Orderbook Updates, Market Ticker, Public Trades, Lifecycle ([docs index](https://docs.kalshi.com/llms.txt)). Whether the connection needs auth is unverified, so obtain a key |
| Kalshi trades with taker side | Yes, but lookback depth undocumented and the "historical cutoff" moves | Crawl all sports series now as insurance; then crawl incrementally | `/markets/trades`, `/historical/trades`, `/historical/cutoff` ([Kalshi historical](https://docs.kalshi.com/getting_started/historical_data)) |
| Kalshi 1-min bid/ask candles | Yes (historical endpoint) | Backfill; ≤5,000 periods per request | `/series/{s}/markets/{t}/candlesticks`, `/historical/markets/{t}/candlesticks` |
| Kalshi fee schedule and rules text | Partly (fee-change endpoints) | Snapshot daily; archive the contract rules at listing | Get Series Fee Changes / Get Event Fee Changes; market metadata |
| Polymarket international order book | **No** | Record now (sports tags) | Market websocket (`asyncapi.json`); sports websocket (`asyncapi-sports.json`, which reportedly pushes scores; unverified). Docs suggest RTDS is migrating to "PolyBolt" ([docs index](https://docs.polymarket.com/llms.txt)) |
| Polymarket 1-min prices | **Decays after ≥7 days** | Daily job: pull 1-min history for every sports token active in the past 7 days | `/v2/prices-history` with `bucket_seconds=60` |
| Polymarket fills (maker and taker wallets) | Yes (on-chain) | Backfill from Dune or HF; dedupe the exchange-as-taker `OrderFilled` legs | [Dune](https://dune.com/data/prediction-markets); [HF SII-WANGZJ](https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data/blob/main/README.md); `/v2/trades` (`taker_only` defaults to true) |
| Polymarket liquidity-reward configuration per market | **No** (not systematically archived) | Snapshot daily | [Liquidity rewards docs](https://docs.polymarket.com/market-makers/liquidity-rewards) |
| Polymarket US book, BBO and prices | Unknown | Record now; verify the public gateway | `gateway.polymarket.us` (public, reportedly about 25 req/s); `api.polymarket.us` (Ed25519) ([docs.rs](https://docs.rs/crate/polymarket-us/latest/source/README.md); [QuantVPS](https://www.quantvps.com/blog/polymarket-us-api-available)) |
| Novig catalog, book and fills | **No public history** | Record now with signed keys; consider aggregator snapshots as a fallback | [docs.novig.com](https://docs.novig.com) (Ed25519/P-256 signing; the Environments page returned 404); [SportsGameOdds](https://sportsgameodds.com/bookmakers/novig-odds-api) / OddsPapi re-serve prices (history depth unverified) |
| Sharp-book benchmark (Pinnacle) | Partly | Pinnacle's public API closed on 2025-07-23; request academic access; otherwise record a reseller feed live | [Pinnacle API notice](https://github.com/pinnacleapi/pinnacleapi-documentation); The Odds API historical at 5 minutes ([Odds API](https://the-odds-api.com/historical-odds-data/)) |
| Betfair soccer benchmark | Yes (paid tiers) | Buy Advanced (1s) or Pro (50ms) for goal-reaction windows | [historicdata.betfair.com](https://historicdata.betfair.com/) |
| Event wall-clock timestamps | Paid feeds yes; free sources mostly game-clock | Record the Polymarket sports websocket and league feeds live; buy Sportradar for goal studies | [Sportradar `wall_clock`](https://developer.sportradar.com/football/reference/nfl-play-by-play); nba_api / nflfastR fields unverified |
| Scheduled news (NBA injury reports, NFL inactives, lineups) | Often no, as precise timestamps are lost | Poll and archive with receive timestamps | Official league pages (to be built) |

All recorders should capture local receive time from a clock synchronized by NTP or PTP, alongside the venue's own timestamp. The goal and latency tests hinge on second-level alignment, and broadcast-based timestamps create spurious "lags."

## Keys and paid data the user must supply

Most backfill research runs on free, unauthenticated endpoints. Live recording, Novig, sharp-book benchmarks and event timing need credentials or money.

| Item | Why it is needed | Required for | Cost or notes |
|---|---|---|---|
| **Kalshi account + RSA API key** | The websocket may need signed headers (unverified); higher rate-limit tiers; trading pilots | H2, H8–H11 recording; any live test | Free. Basic tier 200/100 read/write tokens per second; Advanced unlocks after an API order ([rate limits](https://docs.kalshi.com/getting_started/rate_limits)) |
| **Novig account + signed API keys** (management and trading keys) | All Novig data requires signed requests | H5, H7, H11, H12 | Free per a third-party listing (unverified); 21+; state availability in litigation ([Novig docs](https://docs.novig.com)) |
| **Polymarket US developer key** (Ed25519) | Authenticated endpoints; the public gateway may suffice for reads | H7, H11; trading pilots | From polymarket.us/developer |
| **Polymarket international CLOB L1/L2 credentials** | Trading only; all reads are keyless | H9 and H17 live tests only | **Access risk for US persons** (see below) |
| **The Odds API, paid plan** | Multi-book US sports lines; 5-min history from Sep 2022 | H5–H7, H12–H15 | Paid tiers; exact price not captured |
| **Betfair account + historical data (Advanced or Pro)** | Soccer benchmark; goal-reaction timing | H5, H8, H14 | About £69/£230 per month for soccer (secondary, unconfirmed); live API key about £499 one-off (secondary); access outside UK, Ireland and Australia may be restricted ([botblog](https://botblog.co.uk/betfair-api-key/)) |
| **Pinnacle data access** | Gold-standard close | H5, H7, H14 | Email api@pinnacle.com for academic or partner access; otherwise a reseller (SharpOddz) or football-data.co.uk columns, which nopredictions found had stopped publishing Pinnacle in 2025-26 |
| **Sportradar or Opta/Stats Perform** | Wall-clock event timestamps | H8, H10 | Paid; terms not captured |
| **Dune API key** (optional) | Programmatic on-chain Polymarket queries | H4, H16 | Optional; HF dumps and RPC are alternatives |
| **Historical L2 vendor** (optional) | Order books from before our recorders started | Any book-based backfill | TickFoundry, Probalytics, PredictionData.dev, KalshiEye ([TickFoundry](https://tickfoundry.com/)); coverage starts only when they began recording |

## Confounds that can manufacture or erase alpha

**Fees and their history are the first confound.** Every published return is tied to a fee regime that has since changed:

- Kalshi added sports maker fees after April 2025, set some MLB series at half rates, and paused NFL combo maker fees ([Deadspin](https://deadspin.com/prediction-markets/trending/nfl/kalshi-pauses-nfl-combo-trade-market-maker-fees/)).
- Polymarket raised its sports fee in 2026 and changed rebates in November 2026 ([Polymarket Nov 2026 changes](https://docs.polymarket.com/programs/fee-and-rebate-changes-november-2026)).
- Cardozo and Rivero-Wildemauwe's returns are pre-fee.

Backtests must apply the fee schedule that was in force at each trade's timestamp, including per-order rounding on Kalshi, and must report results both before and after fees. Weighting choices also flip signs. Equal-weighted, pooled and parent-event-grouped Polymarket longshot returns disagree in sign. Bürgi et al.'s figures are per contract, not per dollar, and they filter out markets with under $1,000 volume or final spreads above 20¢. We should pre-register one primary weighting and report the others.

**Execution mechanics separate paper edges from real ones.**

- **Taker delays.** Polymarket's 3-second (or 1-second test) taker delay and Betfair's in-play delay let makers cancel before a fast taker fills, so tests that assume a fill at the "price at t+1s" overstate returns. Kalshi's delay filing may or may not be live.
- **Order wipe at kickoff.** Polymarket clears every resting order at the official start, but early or late starts can break this, so pre-game and in-play books are different regimes.
- **Timestamps.** Kalshi trade timestamps are at the second; Polymarket on-chain times are block times of about 2 seconds; TV is 5–15 seconds or more behind.
- **Maker and taker labels on-chain.** Naive on-chain labels mislabel the active trader as "maker" because of the exchange-as-taker leg ([onchaindivers](https://onchaindivers.substack.com/p/decoding-polymarket-how-a-7400-usdc)).
- **Expiry versus game end.** Moshrefi's "0–10 minutes to expiry" must be mapped to game clock before any trade is designed on it.

**Resolution-rule mismatches turn arbitrage into basis risk.**

- The cross-venue halftime-market divergence shows that apparently identical markets can settle differently ([Gambling Insider](https://www.gamblinginsider.com/news/110468/kalshi-polymarket-cardi-b-halftime-settlement-cftc-complaint)).
- UMA disputes outside sports have overturned 99.8¢ "certainties" ([The Block](https://www.theblock.co/news/ecosystems/2026-06-04-polymarket-upholds-no-outcome-strategy-bitcoin-sale-market-403600)).
- Overtime inclusion, postponement windows, rain-shortened games, tennis retirements and stat corrections are the sports-specific failure modes. The notes found no documented sports case, so each matched pair needs a rule-by-rule check.
- A cross-venue gap on long-dated futures may partly reflect differences in carry or collateral yield rather than mispricing [SPEC].

**Access and legal status can strand positions.**

- **Polymarket international** has historically blocked US persons. The notes did not re-verify this, and a US-based user should assume only Polymarket US is available. That removes the cheapest maker venue and the USDC on-ramp friction from the plan.
- **The federal appeals courts are split on Kalshi.**
  - The Third Circuit sided with Kalshi against New Jersey ([The Block](https://www.theblock.co/news/regulation/2026-04-06-kalshi-wins-appeal-new-jersey-sports-event-contracts-396437)).
  - The Ninth Circuit let Nevada apply gaming law ([Bloomberg Law](https://news.bloomberglaw.com/litigation/kalshi-takes-hit-as-appeals-court-says-sports-bets-arent-swaps)).
  - The Sixth Circuit exposed Kalshi to Ohio and Tennessee enforcement ([Courthouse News](https://courthousenews.com/articles/sixth-circuit-says-states-can-regulate-kalshis-prediction-market)).
- **Minnesota** imposed felony-level exposure from August 1, 2026 ([OddsShopper](https://www.oddsshopper.com/articles/prediction-markets/prediction-market-arbitrage)).
- **Polymarket US** reportedly excludes Nevada.
- **Novig** is suing several states ([Deadspin](https://deadspin.com/prediction-markets/legal-news/novig-sues-to-defend-cftc-exclusive-authority-over-prediction-markets/)).
- **Insider-flow strategies (H16)** carry unsettled CFTC insider-trading risk.

A sudden geo-restriction can freeze one leg of a cross-venue position. The trading phase needs per-state checks and position limits sized to survive a forced unwind.

**Regime change and capacity cap what replication can promise.**

- The Kalshi FLB slope roughly halved from 2024 to 2025.
- Pinnacle's close may be drifting as a benchmark.
- One co-author of the skilled-wallet study expects the skilled share of traders to fall below 1% as competition rises ([BeInCrypto](https://beincrypto.com/polymarket-skilled-traders-yale-study/)).
- Where edges exist, depth is thin: most Polymarket NBA arbitrage episodes could not absorb $100.
- With 20 hypotheses and many stratifications, we must hold out the most recent season, correct for multiple testing, and treat any result found only after slicing the data as exploratory until it is replicated on fresh live data.

## Conclusion

The literature moves the search for alpha away from "is the market efficient?" and toward "efficient for whom, when, and in which contract?" Liquid pre-game moneylines are effectively priced off sharp books, and the residual edge is smaller than the spread. The surviving inefficiencies all come from liquidity or flow:

- retail demand for lottery-like combos and late-game hope bets;
- underreaction where liquidity is thin;
- stale resting quotes on venues without speed bumps;
- explicit subsidies paid to makers.

Each of these rewards *being the liquidity provider*: selling longshots and combos, farming rewards, and quoting tighter where Kalshi's fees and Polymarket's delays leave room. Simply having better opinions about who wins is not enough. The research program should therefore measure maker markouts and fill feasibility as carefully as calibration.

The cheapest high-information moves are the Kalshi sports maker/taker and late-game replications (H1–H3), which use free backfillable data and can return results within weeks. The irreversible move is to start the order-book, Polymarket 1-minute and Novig recorders now, because every in-play, cross-venue and news hypothesis depends on data that disappears if it is not recorded as it happens. Novig is the venue where original findings are most likely, precisely because nobody has studied it and nobody else holds its history.
