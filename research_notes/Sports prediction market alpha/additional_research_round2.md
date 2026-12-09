# Additional research, round 2: findings and testable hypotheses not covered in round 1

Compiled 2026-12-09. Scope: empirical work and hypotheses **not already in** `reports/Sports prediction market alpha.md` (H1–H20) or the six round-1 notes. Where a round-2 item overlaps an existing hypothesis, the overlap is named and only the new element is developed.

**Evidence tiers:** **[PR]** peer-reviewed; **[WP]** working paper, preprint or thesis; **[PRAC]** practitioner, press or vendor; **[SPEC]** our own hypothesis. "Abstract-only" means we did not read the full text, so effect sizes may be missing.

**Our data, as assumed throughout:**
- **Kalshi.** Every trade with taker side, plus 1-minute bid/ask candles, for about 23,000 settled game-winner markets (NBA, NFL, NHL, MLB, NCAAF, NCAAB, WNBA, MLS, EPL, La Liga, Serie A, Bundesliga, Ligue 1, UCL, UEL), April 2025 to December 2026.
- **Polymarket.** 1-minute prices for sports markets, recent weeks only.
- **Novig.** Public order book and trades.
- **ESPN.** Play-by-play with wall-clock timestamps.

**What we do not have:** sportsbook or Pinnacle odds, totals, spreads or props markets, Betfair data, social-media data, weather, referee assignments, or Kalshi account IDs.

**Implication for design.** Most round-2 tests use the **Kalshi price itself as the benchmark** and ask whether the residual (outcome − price at time t) is predictable from information known at t. We call this the *conditional-calibration design*. It needs no external odds.

---

## 0. Common test machinery (applies to every hypothesis below)

**Primary regression (conditional calibration / encompassing).**
`logit P(Y=1) = a + b·logit(p_t) + c'X_t`, estimated by logistic regression.
- `p_t` is the Kalshi mid (or ask, for a tradability check) from the 1-minute candle at decision time t.
- `X_t` contains only features knowable at t.
- **The null is c = 0.** b ≠ 1 is the favorite-longshot (FLB) / compression dimension, already covered by H1/H2. Always include `logit(p_t)` so that a new covariate does not simply proxy for price level.
- Cluster SEs by game, and by date for sports with many simultaneous games.

**Tradability check.** Compute the return of buying YES at the ask (or NO at 1 − bid) when the model signal exceeds a threshold. Apply fees in force at the time:
- Kalshi taker fee: 0.07·P(1−P), rounded up per order.
- Sports maker fee: 0.0175·P(1−P).

Report results before and after fees, equal-weighted and per-game.

**Avoiding look-ahead**
- **Features.** Standings, streaks, rest days, "surprise" histories and team ratings must be computed only from games whose final whistle precedes t.
- **Fitted benchmarks.** Any model (Poisson goal rates, OU score model, Elo) is fitted on earlier seasons or date-grouped folds, never on the test game.
- **Event studies.** ESPN wall-clock times can lag the true event. The "post" baseline is therefore the candle **ending at least one full minute after** the ESPN timestamp. Drift is measured from there. The candle that contains the event is never used as an entry price.
- **Holdout.** Hold out the most recent 6 months (Jul–Dec 2026) as an untouched confirmation sample. Pre-register the primary specification for each hypothesis.
- **Multiple testing.** With about 20 families of tests, use Benjamini–Hochberg across families. Treat any subgroup "finding" as exploratory until it replicates in the holdout.

**Power.** A Bernoulli outcome has SD ≤ 0.5. Detecting a mean residual of d (in probability units) at 5% two-sided needs about (1.96·0.5/d)² independent games, and roughly twice that for 80% power:

| Effect d | Games needed (≈, 50% power) | Games needed (≈, 80% power) |
|---|---|---|
| 3pp | 1,070 | 2,200 |
| 2pp | 2,400 | 4,900 |
| 1pp | 9,600 | 19,600 |

Most league-specific or situational subgroups below (end-of-season, promoted teams, two-legged ties, March Madness) will have hundreds of games, not thousands. **They can detect only effects of 3–5pp or more.** The literature effects are usually smaller, so null results there are uninformative. Say so in the write-up.

---

## 1. NEW in-play evidence directly on Kalshi (most relevant; two papers were not in round 1)

### 1a. Lee, Lee & Lee (2026): underreaction on Kalshi NBA/NFL, no hot hand, not profitable after costs [PR]
- **Source.** Jaewook Lee, Yebon Lee, Seungju Lee, "Underreaction, salience, and hot-hand beliefs in sports prediction markets: Evidence from Kalshi NBA and NFL event contracts," *Journal of Behavioral and Experimental Finance* 52 (2026), 101259. SSRN version: [SSRN 6964226](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6964226) (403 on fetch; abstract via search). The [ResearchGate listing](https://www.researchgate.net/publication/414405841_Underreaction_salience_and_hot-hand_beliefs_in_sports_prediction_markets_Evidence_from_Kalshi_NBA_and_NFL_event_contracts) was flagged as "unverified" in round 1. **It is now confirmed as published.** The listing describes 376.8M Kalshi fills to June 2026. The SSRN abstract describes 41.8M transactions across 1,496 NBA and NFL games, matched to a play-by-play win-probability benchmark.
- **Findings (abstract-level)**
  - After scoring news, prices move toward the benchmark gradually and incompletely (underreaction attributed to limited attention).
  - NBA prices adjust steadily after frequent small shocks. NFL prices settle "flatter" after rare large shocks.
  - "Highlight-like" events get a weaker short-run response, mostly in the NBA. The journal version re-labels this as event-category heterogeneity, not proven salience.
  - **No hot-hand pricing:** prices do not extrapolate scoring runs.
  - **A mean-reversion rule earns nothing after costs.** The authors' conclusion is "inefficient in speed of adjustment, not in exploitable profit."
- **Corroboration.** Angelini & De Angelis (round 1, [arXiv 2606.07811](https://arxiv.org/abs/2606.07811)) report a 0.64 contemporaneous pass-through on Kalshi NBA, using 1,438 games and 409,512 contract-minutes from 2025-04-15 to 2026-05-25.
- **Implication for us.** The *existence* of in-play underreaction on Kalshi is now peer-reviewed, at least for NBA and NFL. *Taker* profitability is already reported as nil. The open questions are:
  - (i) other sports in our panel: NHL, MLB, NCAA, WNBA, soccer;
  - (ii) whether the drift can be harvested as a **maker** (resting quotes that lean in the drift direction pay no taker spread). This connects to H10.

**→ R2-H1 (testable now).** *In-play underreaction generalizes beyond NBA/NFL. It is larger in thinner leagues (WNBA, NCAA, MLS, Ligue 1) and in sports with rare, large shocks (soccer goals, NHL goals), and it is harvestable only by makers.*
- **Data.** ESPN scoring events (wall-clock), Kalshi 1-minute candles, Kalshi trades with taker side.
- **Benchmark.** A sport-specific score-state win-probability model fitted on earlier seasons:
  - NBA/NCAA/WNBA: the OU model of §1b;
  - NHL and soccer: Poisson/Skellam with pre-game goal rates *implied from Kalshi's own pre-game price* (§2c);
  - NFL: nflfastR WP;
  - MLB: run-expectancy WP.
- **Statistic.** Local projections of `Δmid(t+k) − ΔWP_benchmark` for k = 1…15 minutes on the event-time benchmark jump. Pass-through coefficient by sport and liquidity tercile (pre-event 1-minute spread and volume).
- **Tradability.**
  - Taker: enter at the ask in the candle ≥1 minute after the event, exit at the mid at k minutes, after fees.
  - Maker proxy: was a resting limit at the pre-event best quote filled? Use trades at that price with the opposite taker side.
- **Look-ahead.** The benchmark is fitted out-of-sample. Entry is at least one full candle after the ESPN timestamp.
- **Prior.** Underreaction is likely. Taker profit is unlikely (Lee et al.). Maker profit is untested.
- **Overlap.** H8 (post-goal over/underreaction) and H13 (pre-game news) in the main report assume *live order-book* recordings and Betfair. R2-H1 is the **1-minute-candle version that is testable now on backfilled data**, across all sports.

### 1b. Backhoff-Veraguas, Beiglböck, Liu & Zhang (Dec 2026): "Win Martingales and the Delayed Halftime Principle", 13,323 Kalshi games [WP]
- **Source.** [arXiv 2612.13313](https://arxiv.org/html/2612.13313), posted 8 Dec 2026, math.PR.
- **Data.** Kalshi 1-minute candles for 13,323 matched games (April 2025–November 2026) across NBA, WNBA, NCAA men's and women's basketball, NFL and NHL. Scores come from public sources (Kaggle, SportsDataverse, nflverse, **ESPN**). This is essentially our data.
- **Method.** The score difference is modeled as an Ornstein–Uhlenbeck (mean-reverting) process, and the implied win martingale is a time-changed Bass martingale. "Effective halftime" is the moment when adjusted prices become uniform. Probit calibration regressions `E[Y|P] = Φ(α + β·Φ⁻¹(P))` use game-clustered SEs and 5 date-grouped folds.
- **Findings**
  - **Pregame calibration is near-perfect.** All 13,323 games: mean price 0.604 vs home-win frequency 0.604, β = 1.01 (0.02), p = 0.76. By competition, all p > 0.5, with β ranging from 0.91 (WNBA) to 1.02 (NCAA).
  - **In-game prices are too compressed toward 0.5 when all games are included.**

    | Point in game | β (s.e.) | p |
    |---|---|---|
    | 25% of the game | 1.06 (0.02) | 0.02 |
    | 50% of the game | 1.08 (0.02) | <0.001 |
    | Effective halftime | 1.06 (0.02) | 0.006 |
    | 75% of the game | 1.06 (0.02) | 0.001 |

    **Restricted to games with pregame price in (0.2, 0.8), no test rejects** (stacked β = 1.02 (0.02) over 26,897 prices from 8,901 games). The authors attribute the full-sample compression to clear pregame favourites (FLB).
  - **Score model vs market (NBA).** The OU model cuts mean absolute error vs the Kalshi price from 2.95pp (Brownian) to 2.02pp. A fitted NBA OU model (ρ = 0.6412, σ = 18.40) is therefore a usable in-play benchmark.
  - **Effective halftime (share of regulation elapsed):**

    | League | Effective halftime |
    |---|---|
    | NBA | 65.6% |
    | WNBA | 63.8% |
    | NCAA men | 64.6% |
    | NCAA women | 66.1% |
    | NFL | 67.2% |
    | NHL | 61.4% |

    Leads mean-revert: trailing teams raise effort and leaders protect.
  - **No trading results.**

**→ R2-H2 (testable now).** *Mid-game, a heavy pre-game favourite that is still ahead is under-priced on Kalshi (β > 1 driven by games with pregame p > 0.8). Buying it at the ask at 25–75% of game time is profitable after fees, separately from the final-minutes effect (H2).*
- **Test.** Replicate Table 4 of the paper on our panel, adding MLB and soccer, which the paper lacks.
  - Interact `Φ⁻¹(P)` with indicators for pregame-favourite strength (pregame p > 0.8, 0.65–0.8, …).
  - EV of buying at the ask in buckets 0.80–0.95, by sport and game fraction, after taker fees and also as a maker.
- **Look-ahead.** Use the pregame price at a fixed pre-start minute (not the close). Use in-game prices from candles only.
- **Skepticism.**
  - β = 1.06 on 0.85¢ prices is worth roughly 1–2pp, which is comparable to spread plus fees. The edge may vanish at the ask.
  - The paper's own subsample is efficient, so the effect is concentrated where Kalshi spreads are widest.
- **Distinct from H2.** H2 concerns the last 10 minutes to expiry. R2-H2 concerns mid-game.

**→ R2-H3 (testable now, modeling input).** *An OU / "delayed-halftime" score model fitted on ESPN play-by-play gives a fair-value benchmark within about 2pp of Kalshi. Deviations of the Kalshi mid from that benchmark mean-revert over 1–10 minutes.*
- This is the infrastructure for R2-H1 and R2-H2.
- Fit ρ and σ per league on training folds only.

### 1c. Older exchange evidence on post-goal drift that round 1 did not include
- **Gil & Levitt (2007)** [PR], "Testing the efficiency of markets in the 2002 World Cup," *Journal of Prediction Markets* 1(3): 255–270 ([IDEAS](https://ideas.repec.org/a/buc/jpredm/v1y2007i3p255-270.html); [ubplj](https://ubplj.org/index.php/jpm/article/view/504)). On Tradesports, a thin person-to-person exchange comparable to early Kalshi, prices respond strongly to goals, but there is "some evidence that prices continue to trend higher for **10–15 minutes** after a goal."
  - **Caveat.** Croxson & Reade (round 1) find no drift on Betfair using half-time goals. A later NYUAD paper notes that Gil–Levitt's drift test is confounded by the natural time-decay of in-play prices ([NYUAD WP 0058](https://nyuad.nyu.edu/content/dam/nyuad/academics/divisions/social-science/working-papers/2020/0058.pdf)).
  - **Lesson for R2-H1.** Drift must be measured *relative to a time-decaying benchmark*, not as a raw price trend.
- **Debnath, Pennock, Giles & Lawrence (2003)** [PR conf., ACM EC], Tradesports NBA Finals and World Cup ([PDF](https://clgiles.ist.psu.edu:443/papers/ACM-2003-Sports-Betting.pdf)).
  - In basketball, price changes are frequent but small.
  - Late meaningful scores move prices much more than early ones. This is consistent with a time-varying information value of events, as the benchmark should be.
- **Brown, Rambaccussing, Reade & Rossi (2018)** [PR], *Economic Inquiry* 56(3) ([UEA PDF](https://ueaeprints.uea.ac.uk/id/eprint/64244/1/BetfairTwitterEI_revisedv2.pdf)).
  - Data: 13.8M tweets on EPL matches, matched to Betfair in-play prices.
  - Tweet tone contains information *not in Betfair prices*, **mainly right after goals and red cards**.
  - A tweet-tone strategy returned +2.28% over 903,821 bets, against an average of −5.41% (figures from the press release, [phys.org](https://phys.org/news/2017-10-tweets-outcome-soccer.pdf)). Tweets did not *anticipate* goals.
  - **Implication.** The minutes right after goals and red cards are where in-play soccer prices are least efficient. This supports R2-H1 and R2-H6. We lack Twitter data.

---

## 2. Soccer-specific pricing: the draw, red cards and momentum after equalizers

### 2a. The draw ("fear of the draw") [PR, mixed evidence]
- **Lezana (2026)** [PR], "Fear of the Draw, Consumption and Mistaken Heuristics: Profit Opportunities in the Football Betting Market," *Journal of Sports Economics* 27(5): 548–596 ([RePEc](https://econpapers.repec.org/RePEc:sae:jospec:v:27:y:2026:i:5:p:548-596)).
  - Data: EPL, with robustness checks on other major European leagues.
  - Method: a Markov process plus an ordered logit, compared with bookmaker odds.
  - Finding: the strategy "consistently yields abnormal returns, **particularly for draws and away teams**." Attributed to "fear of the draw" and emotional heuristics.
  - Abstract-only: return size and sample size were not retrieved.
- **Hegarty & Whelan (2023)** [WP], "Disagreement and Market Structure in Betting Markets: Theory and Evidence from European Soccer" ([MPRA 117243](https://mpra.ub.uni-muenchen.de/117243/); [VoxEU](https://cepr.org/voxeu/columns/forecasting-soccer-matches-betting-odds-tale-two-markets)).
  - Data: over 80,000 European games.
  - The 1X2 (home/draw/away) bookmaker market shows a substantial FLB. The competitive Asian-handicap market shows **none**.
  - Model: FLB arises when bookmakers have market power, because longshot demand is less price-elastic. Their model predicts draw bets lose less than longshots when the draw probability is near 1/3.
- **Counter-evidence.** Whelan's Betfair study (round 1) cannot reject unbiasedness across 601,866 outcomes, including draws, on the *exchange*.
- **Older literature.** A book chapter reports draws under-priced ("reverse" bias for draws) ([Taylor & Francis](https://www.taylorfrancis.com/chapters/edit/10.4324/9780203815526-19/beat-odds-case-football-betting-reviewed)). We could not confirm its authors or sample.
- **Practitioner context.** Polymarket US draw base rate of 24.56% across 676 three-way markets (95% CI 21–28%) [PRAC, from a trading firm] ([OddsShopper](https://www.oddsshopper.com/articles/prediction-markets/how-often-do-soccer-games-end-in-a-draw)).

**→ R2-H4 (testable now).** *On Kalshi soccer, the "tie" contract is under-priced pre-game. The effect is strongest in closely matched games (|p_home − p_away| small) and in low-scoring leagues (Serie A, Ligue 1). The three-way book's overround (sum of YES asks − 1) is loaded disproportionately on the team contracts.*
- **Data.** For each soccer game, the three Kalshi markets (home, tie, away), their 1-minute candles at a fixed pre-kickoff time, and the outcomes.
- **Statistics**
  - (i) Conditional-calibration regression with a tie-contract dummy and its interaction with `|p_h − p_a|`.
  - (ii) De-vig the three mids multiplicatively *and* with Shin's method. Compare tie-implied vs realized frequency by league, using a binomial test and bootstrap by matchday.
  - (iii) Share of overround, (ask_i − fair_i)/Σ, by outcome type.
  - (iv) EV of buying the tie at the ask after fees.
- **Look-ahead.** A fixed pre-kickoff timestamp (e.g. T−60 minutes and T−5 minutes). Never the settlement-adjacent price.
- **Skepticism.** Evidence is mixed: bookmaker 1X2 shows FLB, while the Betfair exchange is unbiased. Kalshi is an exchange with professional makers, so the prior is a weak or null effect. Thousands of soccer games give power for about 2pp effects.

### 2b. In-play draw decay (scoreless matches) [SPEC, built on documented mechanics]
- **Documented mechanics.** In-play odds drift as a game stays scoreless: the draw probability rises and win probabilities fall (Winkelmann & Deutscher 2025 [WP], [arXiv 2505.21275](https://arxiv.org/html/2505.21275v1)).
  - That paper uses one bookmaker's 1 Hz odds for 306 Bundesliga matches.
  - It finds that neither odds nor stakes **anticipate** goals: the minutes-to-goal coefficient is −0.005 (CI −0.012 to 0.002) for odds and 0.096 (CI −0.031 to 0.222) for stakes.
  - xG difference does move odds.
  - So pre-goal price drift carries no exploitable signal. This is a **useful null that rules out a "sense the goal" strategy**.
- **Related.** "Page (2012)" is cited by Whelan for traders *overestimating late comebacks*. We have not verified it.

**→ R2-H5 (testable now).** *During scoreless or level stretches, the Kalshi tie price rises more slowly than a Poisson model with time-varying goal intensity implies. That is, markets underweight "nothing happening", which is the strong late signal of Augenblick et al. The tie contract at 60–85 minutes is therefore under-priced.*
- **Benchmark.** Back out (λ_home, λ_away) from Kalshi's own pre-game three-way prices using an independent Poisson with a Dixon–Coles low-score correction. Apply a league-specific within-match goal-intensity profile estimated from ESPN goal minutes on *prior* seasons, including the stoppage-time spike.
- **Statistic.** Calibration of the tie contract at minutes 45, 60, 75 and 85 conditional on a level score. Deviation-from-model reversion. EV of buying the tie at the ask.
- **Overlap.** It is the soccer analogue of R2-H2 and H2 (late compression), but the draw-specific prediction (under-priced draw when level) is new.
- **Caveat.** Robberechts et al. (round 1) show that borrowed models miscalibrate late in matches. Validate the benchmark's own calibration first on training folds.

### 2c. Red cards [PR, mechanism only]
- **Vecer, Kopriva & Ichiba (2009)** [PR], "Estimating the Effect of the Red Card in Soccer," *JQAS* 5(1) ([IDEAS](https://ideas.repec.org/a/bpj/jqsprt/v5y2009i1n8.html)).
  - Implied goal intensities from live betting odds (World Cup 2006, Euro 2008).
  - The penalized team's scoring intensity drops significantly, and the opponent's rises slightly.
- **Winkelmann & Deutscher (2025) [WP].** In bookmaker in-play odds, a red card to the eventual first-scoring team cuts its implied probability by about 12pp, and a red card to the opponent adds about 17pp. Bettors' stakes rise significantly toward the team whose opponent was sent off ([arXiv 2505.21275](https://arxiv.org/html/2505.21275v1)).
- **Brown et al. (2018).** Prices are least informationally efficient right after red cards (§1c).

**→ R2-H6 (testable now if ESPN soccer play-by-play carries card events with wall-clock times; verify).** *After a red card, the Kalshi price of the team that went down to 10 men over- or under-adjusts relative to a Vecer-style intensity benchmark. Taker flow piles onto the 11-man side (sentiment), producing overshoot that reverts within 10–20 minutes.*
- **Statistic**
  - Event study of mid minus benchmark at +1…+20 minutes.
  - Taker-imbalance spike: (YES taker volume − NO taker volume) on the 11-man side in the 5 minutes after the card.
  - Does the spike predict reversal?
- **Benchmark.** Use red-card intensity multipliers estimated on prior seasons from ESPN goal and card data.
- **N.** Red cards occur in roughly 10–15% of top-flight matches (our rough prior, unverified), which gives perhaps a few hundred events. **This is underpowered for small effects.**

### 2d. "Momentum" after equalizers: bettors chase, outcomes do not follow [WP]
- **Ötting, Deutscher, Singleton & De Angelis (2022)** [WP], "Gambling on Momentum" ([arXiv 2211.06052](https://arxiv.org/abs/2211.06052)).
  - Data: one bookmaker's high-frequency odds and stakes on the Bundesliga.
  - After an equalizing goal, bettors stake **about 40% more** on the team that just equalized ("apparent momentum").
  - Momentum does not predict outcomes, the bookmaker does not shade odds, and betting on momentum "would lead to substantial losses."
- **Same group.** In live betting, "markets might overreact to recent news" ([arXiv 2108.00821](https://arxiv.org/abs/2108.00821), Ötting, Michels, Langrock & Deutscher; journal version possibly *ASMBI* 2024, unconfirmed). Stakes respond to pre-game strength and to in-game VAEP strength (Michels, Ötting & Langrock 2023, *EJOR* 310(3), [IDEAS](https://ideas.repec.org/a/eee/ejores/v310y2023i3p1118-1127.html)).

**→ R2-H7 (testable now).** *On an exchange, where flow moves price unlike at a bookmaker, momentum chasing after equalizers or comeback goals pushes the equalizing team's Kalshi price above benchmark. The excess then reverts.*
- **Test.** Compare equalizers with other goals of the same benchmark-ΔWP: the momentum effect is the difference in post-goal taker imbalance and in mid-minus-benchmark at +5/+15 minutes.
- **Extensions**
  - NBA: a 10-0 run that ties the game, using Lee et al.'s "no hot-hand" result as the prior.
  - NHL: a game-tying goal.
- **Prior.** Bookmaker data show flow but no price effect. Lee et al. find no run extrapolation on Kalshi NBA/NFL. **The prior is null in price, positive in flow.** Even a null result is publishable as the first exchange test of the Ötting et al. finding.

---

## 3. Recent-result overreaction, streaks and "hot hand" (refines existing H2.1)

Round 1 covered Moskowitz (2021) momentum and proposed H2.1 (regress the residual on past-N results). The new evidence below sharpens the *signal definition* and the *direction*.

- **Wheatcroft (2020)** [PR], "Profiting from overreaction in soccer betting odds," *JQAS* 16(3): 193–209 ([LSE eprint](https://researchonline.lse.ac.uk/id/eprint/115490)). Round 1 listed this paper as "unverified, page 405."
  - Data: 20 European leagues over 12 seasons.
  - The "Combined Odds Distribution" (COD) statistic measures how a team performed **relative to its own previous odds**.
  - Match odds **overreact to runs of good and bad results**. Teams with low COD (recent under-performance vs the market) get over-generous odds, and a "sustained and robust profit" is reported.
  - The paper frames this as the hot-hand fallacy. Return figures were not retrieved.
- **Sinkey & Logan (2014)** [PR], "Does the hot hand drive the market?", *Eastern Economic Journal* 40(4): 583–603 ([IDEAS](https://ideas.repec.org/a/pal/easeco/v40y2014i4p583-603.html)).
  - Data: over 14,000 college football games, 1985–2008.
  - Books inflate lines on teams that beat the spread the previous week. Adjusting for this makes some conditional strategies (e.g. favourites that beat the line last week) "consistently profitable."
  - **No independent replication found.**
- **Camerer (1989) [PR] / Brown & Sauer (1993) [PR] / Paul & Weinbach (2011) [PR, *JGBE* 5(2)]** ([IDEAS](https://ideas.repec.org/a/buc/jgbeco/v5y2011i2p42-56.html)).
  - Using actual betting percentages over six NBA seasons, streaking teams attract significantly more bets.
  - But betting against the hot hand **does not** beat efficiency, because closing prices are unbiased.
  - A 34-year NBA spread study finds hot-hand pricing in the NBA but not the NFL, and no profitable strategy ([MDPI IJFS 2(4):359](https://mdpi.com/2227-7072/2/4/359)).
  - **This is the replication record:** flow responds, and price mostly does not.
- **Vergin (2001)** [PR], "Overreaction in the NFL point spread market," *Applied Financial Economics* 11(5): 497–509. Known only from a citation listing. The abstract was not retrieved, so it is **unverified**.
  - A 2021 *Journal of Economics and Finance* paper says recent winners are slightly over-favored and recent poor performers mispriced even more ([PDF mirror](https://springerlink.bibliotecabuap.elogim.com/10.1007/s12197-021-09557-5)).
  - Practitioner: teams off 28+ point NFL losses went 155-123-8 ATS (55.8%) since 2005 [PRAC], which is data-mined ([Action Network](https://actionnetwork.com/nfl/colin-cowherd-nfl-betting-theory-teams-off-blowout-loss)).

**→ R2-H8 (testable now; the refined H2.1).** *A team's market-relative surprise history predicts its current Kalshi residual with a* **negative** *sign: recent over-performers vs Kalshi are over-priced next game, and under-performers under-priced.*
- **Surprise history.** `S_k = Σ_{last k games} (Y_g − p_g^close)`, Wheatcroft's COD idea, built from Kalshi's own pre-game prices and outcomes.
- **Signal variants**
  - (i) Raw S_k, k = 1, 3, 5, 10.
  - (ii) Margin surprise: actual margin vs the margin implied by Kalshi price via a sport-specific normal-margin mapping.
  - (iii) "Blowout" dummy (prior-game margin surprise beyond the 95th percentile).
  - (iv) Streak length.
- **Test.** Conditional-calibration regression of `Y` on `logit(p_t)` plus `S_k` at t = T−60 minutes, pooled and by sport, with SEs clustered by team-season and date. Long-short EV after fees.
- **Look-ahead.** S_k uses only completed games. p_g^close of prior games is the last pre-start candle, not the settlement price.
- **Second step (flow vs price; tests the Paul & Weinbach pattern on an exchange).** Regress the taker YES imbalance on S_k. Prediction: flow chases (positive coefficient) even if price residuals are null.
- **Prior.** Small. Moskowitz says the effect is below sportsbook vig, but Kalshi costs are lower. Most likely visible in college sports and soccer, least in the NBA.

---

## 4. Sentiment flow and price paths: using Kalshi's taker side as a "betting percentage"

This is a major data advantage that round 1 did not exploit. Classic studies needed proprietary "betting percentage" feeds. **Kalshi's taker side gives public-flow direction for free, at trade level.**

- **Avery & Chevalier (1999)** [PR], "Identifying Investor Sentiment from Price Paths: The Case of Football Betting," *Journal of Business* 72(4): 493–521 ([IDEAS](https://ideas.repec.org/a/ucp/jnlbus/v72y1999i4p493-521.html)).
  - NFL point spreads move predictably during the week.
  - The moves are partly explained by **sentiment variables known before betting opens**: expert opinion, hot-hand records, team prestige.
  - A contrarian strategy betting against the *predicted* move is "borderline profitable."
- **Gandar, Dare, Brown & Zuber (1998)** [PR], *Journal of Finance* 53(1): 385–401 ([econbiz](https://econbiz.de/Record/informed-traders-and-price-variations-in-the-betting-market-for-professional-basketball-games-gandar-john/10005214276)). NBA open-to-close line changes reflect **informed** traders: moves improve accuracy.
- **Dare, Dennis & Paul (2015)** [PR], "Player absence and betting lines in the NBA," *Finance Research Letters* 13: 130–136 ([IDEAS](https://ideas.repec.org/a/eee/finlet/v13y2015icp130-136.html)).
  - **Opening** lines show substantial mispricing when players are absent.
  - Closing lines show none: "No profitable betting strategy exists in wagering at the closing line."
- **Paul & Weinbach** (multiple). Bettors prefer favourites, especially road favourites, and books do not balance (cited in [MDPI Risks 11(5):95](https://mdpi.com/2227-9091/11/5/95)).
- **Levitt (2004).** Round 1 already covers book shading. **New angle: on an exchange there is no book to shade, so sentiment should show up as price pressure plus reversal, not as a shaded line.**

**→ R2-H9 (testable now; novel).** *Pre-game Kalshi price paths have a "sentiment component" and an "information component."*
- **Sentiment component.** The part of the (close − open) move predicted by sentiment proxies known at listing is **reversed** by outcomes, giving a negative coefficient in the conditional-calibration regression. Sentiment proxies:
  - the team's prior-season and season-to-date popularity proxy (see R2-H11);
  - S_k streaks (R2-H8);
  - primetime/national-TV slot;
  - favourite and road-favourite status.
- **Information component.** The residual (unpredicted) move is **not** reversed and improves accuracy, as in Gandar et al.
- **Method (two-stage, Avery–Chevalier).**
  - (1) On training folds, regress Δp(open→T−30) on sentiment proxies Z. Get the predicted move Δp̂.
  - (2) On test folds, run `logit Y = a + b·logit(p_{T−30}) + c·Δp̂ + d·(Δp − Δp̂)`. **Prediction: c < 0, d ≈ 0.**
- **Flow version.** Replace Δp̂ with cumulative pre-game **taker YES imbalance** on the team, signed contracts from listing to T−30, split into small (≤10 contracts) and large tickets (see R2-H10).
- **Look-ahead.** "Open" is the first candle with a two-sided quote at least X hours after listing, to skip the empty-book period (see H14). Z is fixed at listing.
- **Prior.** Moderate. The sportsbook versions are borderline, but exchange costs are lower and Kalshi flow is retail-heavy (the main report notes combos are about 68–77% of Sunday volume).

**→ R2-H10 (testable now).** *Large Kalshi taker trades in sports are more informed than small ones: larger, permanent post-trade mid moves (markouts) and better outcome prediction. Small-ticket taker imbalance is contrarian.*
- **Evidence**
  - **Le (2026)** [WP] ([arXiv 2602.19520](https://arxiv.org/html/2602.19520v1)). On 43.2M Kalshi trades to end-2025, the sports calibration slope is identical across trade-size classes (single 1.00 vs large 1.01). Δ(Large − Single) = +0.07, trade-level CI [−0.07, 0.26] and market-clustered CI [−0.03, 0.05], so **not significant**. In politics the gap is 0.53 (CI 0.29–0.75). Polymarket sports Δ = +0.01.
  - Le also reports sports slopes by horizon:

    | Horizon to resolution | Slope |
    |---|---|
    | 0–1h | 1.10 |
    | 1–3h | 0.96 |
    | 3–6h | 0.90 |
    | 6–12h | 1.01 |
    | 12–24h | 1.05 |
    | 24–48h | 1.08 |
    | 2d–1w | 1.04 |
    | 1w–1mo | 1.24 |
    | 1mo+ | 1.74 |

  - Horse-racing exchanges: informed trading coincides with higher price efficiency (Sung, Johnson & McDonald 2016, *Economics Letters*, via [UEA](https://ueaeprints.uea.ac.uk/58626/1/Speculative_Trade_Revisedv5.pdf); abstract-level).
  - Betfair's 2011 premium charge, a tax of up to 60% on the top 0.1% of traders by profit, drove some of them off the exchange and measurably reduced forecast information. **Information is concentrated in few traders** (Brown & Yang, [UEA](https://ueaeprints.uea.ac.uk/id/eprint/55209/); abstract-level).
- **Our test differs from Le's.** Le tests the *calibration of the trade price*. Our test is the **markout**: the mid at +1/+5/+30/+60 minutes and at close, minus the trade price, signed by taker side, by size bucket and by time to start. It also tests outcome predictability of *cumulative signed flow* by size bucket, controlling for price.
- **Prior.** Le's null suggests size carries little *calibration* information in sports, but markouts can still differ.
- **Caution.** Kalshi trade count is per fill. A large order sweeping several levels appears as several prints. Aggregate same-second, same-side prints into "parent" trades first.

---

## 5. Popular-team, national and "loyalty" sentiment (adds direction and evidence to existing H15/H2.3)

Round 1 proposed a popular-team premium vs Pinnacle (H15), citing Levitt and Simmons. New evidence complicates **the sign**: at bookmakers, popular teams often get *better* odds.

- **Franck, Verbeek & Nüesch (2011)** [PR], "Sentimental Preferences and the Organizational Regime of Betting Markets," *Southern Economic Journal* ([PDF](https://unifr.ch/tim/en/assets/public/uploads/Publication%20list/2011/SEJ_Franck_Verbeek_N%C3%BCesch_2011.pdf)).
  - Data: over 16,000 English matches.
  - Bookmakers extend **more favourable odds** to more popular clubs, which acts as a marketing loss-leader.
  - We could not confirm the exchange-vs-bookmaker contrast from the snippet.
- **Feddersen, Humphreys & Soebbing (2017)** [PR], "Sentiment bias and asset prices: Evidence from sports betting markets and social media," *Economic Inquiry* 55(2): 1119–1129 ([IDEAS WP](https://ideas.repec.org/p/wvu/wpaper/13-07.html)).
  - Facebook "likes" as a sentiment proxy, over 7 leagues and 2 seasons.
  - Books give popular teams more favourable lines, but those lines **do not** translate into higher win rates for bettors.
  - Related: NBA books *raise* prices on popular home teams (*JSE* 2018); sentiment-bias patterns appear in the NFL but **not** the NBA (*Applied Economics* 2020, "Casual bettors and sentiment bias in NBA and NFL betting", [IDEAS](https://ideas.repec.org/a/taf/applec/v52y2020i53p5797-5806.html)).
  - **Mixed by league.**
- **Braun & Kvasnicka (2013)** [PR], "National Sentiment and Economic Behavior: Evidence from Online Betting on European Football," *JSE* 14(1): 45–64 ([IDEAS](https://ideas.repec.org/a/sae/jospec/v14y2013i1p45-64.html)).
  - Euro 2008 qualifiers, online bookmakers in 12 countries.
  - Systematic pricing bias on **own national team** ("perception" and "loyalty" bias). It persists because national markets are segmented, which limits arbitrage.
- **Forrest & Simmons (2008)** [PR], "Sentiment in the betting market on Spanish football," *Applied Economics* 40(1): 119–126. Not re-read; cited via the Braun & Kvasnicka listing.
- **Failed replication to note.** Ramirez, Reade & Singleton (2023, *IJF*) used Wikipedia page-view "buzz" for tennis players and reported large profits (ROI 28.8%) ([Stirling](https://dspace.stir.ac.uk/handle/1893/35703)). The **correction study by Clegg & Cartlidge finds the buzz factor contributes negligibly**: the returns came from exploiting individual bookmakers' outlying odds, and "the original finding no longer stands" ([arXiv 2306.01740](https://arxiv.org/html/2306.01740v4)). **Do not build on buzz signals without replication.**

**→ R2-H11 (partly testable now; popularity proxies are free to collect).** *On Kalshi, which has no bookmaker shading but retail flow and professional makers, popular teams trade* **above** *fair value. The sign is opposite to the bookmaker "favourable odds for popular teams" result. The premium is larger for national-TV and primetime slots and in US-centric leagues.*
- **Popularity proxies**
  - (a) Kalshi's own lagged per-team share of pre-game volume, computed from the *previous* season or prior months only;
  - (b) Wikipedia page views (free API; data we lack but trivial to get);
  - (c) fixed lists (e.g. Forbes valuations, Facebook/Instagram followers).
- **Test.** Conditional-calibration regression of `Y` on `logit(p)` plus popularity, with interactions with home/away and TV slot (from ESPN broadcast field, if present). Pre-register **a two-sided test**, because the literature sign is ambiguous.
- **Prior.** Weak. Feddersen et al. find no bettor-exploitable effect; with exchange makers anchored to sharp books, expect about 0.

**→ R2-H12 (testable with the Polymarket recent-weeks data; novel; SPEC grounded in Braun & Kvasnicka).** *Cross-venue clientele sentiment. On the same game, at the same minute:*
- *Kalshi (US retail) prices US teams and leagues (NFL, NBA, MLS) and US-popular clubs higher than Polymarket international (global, crypto, soccer-heavy);*
- *Polymarket prices big European clubs higher than Kalshi;*
- *Novig (ex-sweepstakes US retail, zero pregame fee) tilts toward favourites and popular US teams.*
- **Test.** Paired difference (Kalshi mid − Polymarket mid) regressed on team-nationality and popularity indicators, with game fixed effects. Then ask which venue's price is closer to the outcome (log loss).
- **Constraint.** There are only a few weeks of Polymarket 1-minute data and only the current Novig book, so this is **descriptive until recorders accumulate history.**
- **Overlap.** It extends H11 (cross-venue gaps) with a *directional, predictable* component.

---

## 6. Incentives, scheduling and seasonality (situational spots)

### 6a. End-of-season incentive asymmetry and tanking [PR/WP]
- **Goddard & Asimakopoulos (2004)** [PR], *Journal of Forecasting* 23(1): 51–66 ([IDEAS](https://ideas.repec.org/a/jof/jforec/v23y2004i1p51-66.html); [PDF](https://www.stat.berkeley.edu/%7Ealdous/157/Papers/goddard.pdf)). An ordered-probit model of English league results includes "**match significance**" for end-of-season outcomes. Selecting end-of-season bets with favourable model EV "appears capable of generating a positive return."
- **Elaad, Krumer & Kantor (2018)** [PR], "Corruption and sensitive soccer games: cross-country evidence," *JLEO* ([SSRN mirror](https://econ.biu.ac.il/sites/econ/files/seminars/ssrn-id2479747.pdf); abstract-level). Last-day matches between a team needing points (relegation) and an opponent with nothing at stake go to the needy team more often in more corrupt countries. Whether the result is net of odds was **not confirmed**.
- **Soebbing & Humphreys (2010)** [WP], "Do Gamblers Think That Teams Tank? Evidence from the NBA" ([Alberta WP 2010-13](https://sites.ualberta.ca/~econwps/2010/wp2010-13.pdf)). **Point spreads reflect perceived tanking, while evidence that tanking affects outcomes is mixed.** This is a possible *over*-adjustment.
- [PRAC] "How bookmakers are adjusting to NBA Tankathon" ([Gambling Insider](https://www.gamblinginsider.com/news/114641/how-bookmakers-are-adjusting-to-nba-tankathon)).

**→ R2-H13 (testable now; standings reconstructed from ESPN results).** *In the final ~15% of each regular season, the Kalshi residual is predicted by the incentive asymmetry ΔI between teams:*
- **ΔI.** The difference in each team's leverage on playoff, seeding, relegation, European-place or draft-lottery outcomes, computed by Monte Carlo of the remaining schedule using Kalshi prices of *other* games as probabilities.
- **Direction is sport-specific:**
  - soccer: the "needy" team is under-priced (Goddard; Elaad);
  - NBA/NHL: tanking teams may be *over*-discounted (Soebbing & Humphreys);
  - NFL Week 18: rest-starter games.
- **In-window seasons.** NBA/NHL Apr 2025 and Mar–Apr 2026; European soccer May 2025 and Apr–May 2026; NFL Weeks 17–18 of 2025; MLB Sep 2025 and Sep 2026.
- **Look-ahead.** Standings as of kickoff. The Monte Carlo uses only prices available at T−60 minutes.
- **N.** About 1–2k games pooled across sports, giving power for roughly 3pp effects. Report by sport but pre-register the pooled ΔI coefficient.

### 6b. Fatigue, travel and circadian effects [PR, older; likely priced]
- **Ashman, Bowman & Lambrinos (2010)** [PR], "The Role of Fatigue in NBA Wagering Markets: The Surprising 'Home Disadvantage Situation'," *JSE* 11(6): 602–613 ([RePEc](https://econpapers.repec.org/RePEc:sae:jospec:v:11:y:2010:i:6:p:602-613)). Home teams on the second night of a back-to-back underperform the spread, more so after travelling 1–2 time zones east. Full effect size not retrieved.
- **Smith, Guilleminault & Efron (1997, *Sleep*)** and the 2013 follow-up (Stanford/AASM, [PMC3825451](https://pmc.ncbi.nlm.nih.gov/articles/PMC3825451)). West Coast teams beat the closing spread in **66%** of East-vs-West night games over 40 years, against no edge in day games. Weak: evening n ≈ 106 games. **Small-sample, old and widely publicized, so probably arbitraged.**
- **Borghesi (2007)** [PR], *Journal of Economics and Business* 59(4) ([RePEc](https://econpapers.repec.org/RePEc:eee:jebusi:v:59:y:2007:i:4:p:340-354)), plus the late-season bias paper. Cold-weather home teams outperform the spread by 1–4 points late in the season, and the late-season home-underdog effect intensifies. **Needs weather data**, which we lack (free from Meteostat/NOAA).

**→ R2-H14 (testable now, except weather).** *Schedule-derived covariates add to Kalshi's pre-game price:*
- *NBA/NHL back-to-back second legs, with rest differential and eastward time-zone shift;*
- *West-Coast-team-in-late-game;*
- *MLB getaway-day and day-after-night games.*
- **Test.** Conditional-calibration regression with the schedule computed from ESPN (dates, venues, tip times).
- **Prior.** Near zero for the NBA. Load management is announced and priced, and modern books price rest. **Run it as a cheap falsification battery.**

### 6c. Early-season priors and promoted teams [PR, short-lived]
- **Deutscher, Frick & Ötting (2018)** [PR], "Betting market inefficiencies are short-lived in German professional football," *Applied Economics* 50(30): 3240–3246 ([IDEAS](https://ideas.repec.org/a/taf/applec/v50y2018i30p3240-3246.html)).
  - Data: Bundesliga 2002/03–2015/16.
  - Backing **recently promoted teams early in the season** yields temporarily positive returns, especially away.
  - The anomaly is short-lived.
- **Bennett (2019)** [PR, *Atlantic Economic Journal* 47(1); from a search snippet, unverified] ([Springer](https://link.springer.com/10.1007/s11293-019-09611-y)). The previous season's AP top-10 college football teams are overvalued at the start of the next season, with bets against them beating 52.4%. Ranks 11–25 show nothing.
- NBA early-season *totals* bias is already in round 1 (ETSU).

**→ R2-H15 (testable now; low power).** *In the first ~6 matchdays or weeks of a season, Kalshi under-prices promoted soccer teams and over-prices last season's elite NCAAF teams.*
- **Sample.** 2025-26 and 2026-27 openers: about 15 promoted teams × 6 games × 2 seasons ≈ 180 soccer games, plus about 20 NCAAF teams × 4 games × 2 ≈ 160.
- **Power.** Only about 7–8pp effects are detectable. **Report as exploratory.**

### 6d. Tournaments and two-legged ties
- **March Madness.** Douglas (2014, *Journal of Economic Insight*) finds selection-committee seeding bias not fully corrected by the betting market ([JoEI](https://journalofeconomicinsight.com/index.php/joei/article/view/53)). Hickman (2020, *JEF* 44(3)) finds the market efficient on seeds, apart from ACC teams covering less in round one ([IDEAS](https://ideas.repec.org/a/spr/jecfin/v44y2020i3d10.1007_s12197-020-09507-7.html)). A "hot/cold hands" paper finds the committee underreacts to momentum and the betting market does not ([record](https://bvbvf1.bib-bvb.de/vufind/PrimoRecord/cdi_proquest_journals_2047416638)). **Mixed; small N (about 67 games per year).**
- **Two-legged UCL/UEL knockouts [SPEC; practitioner only].** Since the 2021 abolition of away goals, second-leg incentives (the leader plays for a draw, rotation after big first-leg wins) are argued to create mispricing in sides, totals and props ([SBC News, Feb 2026](https://sbcnews.co.uk/gambling-tv/2026/02/24/champions-league-second-legs-expose-pricing-gaps/)). There is no academic test. We should check that Kalshi UCL game markets are **regulation-time** (90'+stoppage) 3-way, which the market pages suggest ([Kalshi UCL games](https://kalshi.com/category/sports/soccer/champions-league/games)).

**→ R2-H16 (testable now; low power, SPEC).** *In UCL/UEL second legs, the regulation-time **tie** contract is under-priced when one side leads on aggregate by one goal (the leader is content with a draw). Win contracts for sides leading by 2 or more are over-priced (rotation).*
- **N.** About 40–45 second legs per season across UCL and UEL × 2 seasons ≈ 90, so **only large effects are detectable**. Add the new UCL league-phase final matchday (Jan 2026; 18 simultaneous games with complex incentives) as an incentive case study.

### 6e. Learning after structural shocks [PR, mixed, a methodological caution]
- **Ghost games (COVID).** Winkelmann, Deutscher & Ötting found that bookmakers mispriced the vanished Bundesliga home advantage, with ROI of about 15% ([arXiv 2008.05417](https://arxiv.org/abs/2008.05417)). Fischer & Haucap and Meier, Flepp & Franck agree, the latter including exchanges.
- **But** Whelan finds markets "adjusted swiftly" over a large sample. De Angelis & Reade find no inefficiency in European basketball ([PMC9517988](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9517988/)).
- **Lesson.** Markets take some games to learn a *new* structural parameter. **Candidate shocks in our window:** major rule or format changes (new UCL format in its second season; any NFL or NBA rule change in 2025-26) and new venues.
- **R2-H17 [SPEC, low priority].** Residuals for the first k games after a documented rule or format change differ from later games. **The design is weak** unless the shock has a clear predicted sign.

---

## 7. Market structure and FLB intensity (connects to H1/H14)

- **Hegarty & Whelan (2023)** [WP] (§2a): FLB is a product of **bookmaker market power**. The competitive Asian-handicap market shows none.
- **Franck, Verbeek & Nüesch (2010)** [PR], "Prediction accuracy of different market structures – bookmakers versus a betting exchange," *IJF* ([PDF](https://unifr.ch/tim/en/assets/public/uploads/Publication%20list/2010/IJoF_Franck_Verbeek_Nuesch.pdf)): the exchange is more accurate than bookmakers (abstract-level).
- **Franck, Verbeek & Nüesch (2013)** [PR], "Inter-market Arbitrage in Betting," *Economica* 80(318): 300–325 ([IDEAS](https://ideas.repec.org:443/a/bla/econom/v80y2013i318p300-325.html)).
  - Data: 5,478 top-5-league matches over 3 seasons, 8 bookmakers and 1 exchange.
  - There were 2,287 bookmaker-vs-exchange arbitrages averaging 1.4%, about **1 in 6 matches**, against only 10 intra-bookmaker arbitrages.
  - **Mixing venues with different cost structures and efficiency produces frequent small arbitrages.** This supports H11, especially with Novig's zero-fee pregame leg.
- **Hegarty & Whelan (2023b)** [WP], "Do Gamblers Understand Complex Bets? Evidence From Asian Handicap Betting" ([MPRA 117244](https://mpra.ub.uni-muenchen.de/117244/)). Bettors lose more on handicap lines with no refund possibility than on half-refund lines, and least on full-refund lines. Bookmakers do not equalize expected returns across bet types, and the differences are predictable from quoted odds. **Contract complexity is a priced-in source of loss.**
- **Berkowitz, Depken & Gandar (2015)** [PR], *Journal of Financial Markets* 25: 16–32 ([IDEAS](https://ideas.repec.org/a/eee/finmar/v25y2015icp16-32.html)). In NCAA basketball, offering a **totals** line improves the accuracy of the sides line, while a moneyline is redundant. **More related markets give a more accurate main price.**

**→ R2-H18 (testable now).** *On Kalshi, the FLB / compression slope b in `logit Y = a + b·logit(p)` is steeper where maker competition is weaker.*
- **Competition proxies:**
  - average quoted spread and quote-update frequency from 1-minute candles;
  - number of distinct price levels traded;
  - league tier (WNBA, MLS, Ligue 1 and NCAA vs NBA, NFL and EPL).
- **Extension (needs cheap metadata).** Games for which Kalshi also listed spread, total or prop markets are better calibrated (Berkowitz et al.). Pull the event/series list from Kalshi `/events` for each game.
- **Overlap.** H1 covers taker/maker FLB, and H14 covers thin leagues vs Pinnacle. **New here:** the market-power mechanism and an *outcome-based* test needing no Pinnacle data.

**→ R2-H19 (data hygiene and possible alpha; testable now).** *Contracts whose settlement has extra states are mispriced relative to simple ones (the complex-bet analogue):*
- NFL game-winner markets where a **tie** settles both sides NO, or some other rule; **verify the Kalshi rulebook**;
- soccer regulation-time vs "to advance" markets;
- NHL games decided in OT or shootout.
- **First, check the settlement of every NFL tie and every abandoned or postponed game in our panel** (data hygiene: these must not be scored as standard outcomes).
- **Then** test whether Kalshi's YES_home + YES_away mid sum < 1 in NFL games reflects the about 0.2–0.4% tie probability (our rough prior, unverified), and whether that sum is mispriced.
- **Capacity: tiny. Mainly a correctness check.** Sources: Kalshi CFTC contract filings ([example](https://www.cftc.gov/filings/orgrules/rules0706268945.pdf)) define regulation-time vs extra-time vs penalties outcomes for soccer advance markets.

---

## 8. Referees, weather, and social media (need data we lack; low priority)

- **Referees.**
  - Price, Remer & Stone (2012) document NBA referee discretionary calls favouring home teams. A "Subperfect game" betting paper by the same group could not be located; **unverified**.
  - A 2025 *JSE* study finds referees make significantly fewer incorrect calls against underdogs in the last two minutes ([RePEc](https://econpapers.repec.org/RePEc:sae:jospec:v:26:y:2025:i:8:p:913-935); abstract via search).
  - Referee assignments are published daily by the NBA and NHL (free), **but we do not have them**.
  - Priority: low. The effects mainly concern totals, which we do not have.
- **Weather.** Borghesi 2007/2008 (§6b). NFL and MLB totals are the main channel; game-winner effects are small. Needs Meteostat/NOAA.
- **Social media.** Brown et al. 2018 (in-play tweets, positive result) versus Ramirez et al. 2023 (buzz, **failed replication**). We lack the data; skip.

---

## 9. Evidence summary table (round-2 additions only)

| ID | Claim (short) | Key sources (tier) | Replicated? | Testable now with our data? | Main data fields | Power / caveat |
|---|---|---|---|---|---|---|
| R2-H1 | In-play underreaction after scoring events, all sports; maker-harvestable | Lee, Lee & Lee 2026 [PR, Kalshi]; Angelini & De Angelis 2026 [WP, Kalshi]; Gil & Levitt 2007 [PR]; vs Croxson & Reade [PR, null on Betfair] | Underreaction: 2 Kalshi studies agree. Taker profit: **no** (Lee et al.) | **Yes** (1-min candles, ESPN wall-clock, trades) | candles, ESPN event times, taker side | Large N; profit likely only for makers |
| R2-H2 | Mid-game heavy favourites under-priced (β ≈ 1.06–1.08) | Backhoff-Veraguas et al. 2026 [WP, 13,323 Kalshi games] | Single study; vanishes for pregame 0.2–0.8 | **Yes** | candles, pregame price | 1–2pp effect vs 1–2pp cost |
| R2-H3 | OU score model as in-play benchmark; deviations revert | Same; Clauset et al. 2015 [PR] ([arXiv](https://arxiv.org/abs/1503.03509v1)) | Model fit replicated across 6 competitions | **Yes** | ESPN scores | Infrastructure |
| R2-H4 | Soccer tie contract under-priced pre-game | Lezana 2026 [PR]; Hegarty & Whelan 2023 [WP]; vs Whelan Betfair [WP, null] | **Mixed** | **Yes** | 3 Kalshi markets per game | about 2pp detectable |
| R2-H5 | In-play tie under-priced during level, late phases | Winkelmann & Deutscher 2025 [WP] (mechanics); Augenblick et al. [PR] | Untested | **Yes** | candles, ESPN goal minutes | Benchmark calibration risk |
| R2-H6 | Red-card over/under-adjustment and flow overshoot | Vecer et al. 2009 [PR]; Brown et al. 2018 [PR]; Winkelmann & Deutscher [WP] | Untested on exchanges | **Yes, if ESPN has cards** | ESPN cards, trades | Few hundred events |
| R2-H7 | Flow chases equalizers; price overshoot reverts | Ötting et al. 2022 [WP]; Lee et al. 2026 [PR] (no hot hand) | Flow: yes (bookmaker). Price: no | **Yes** | trades, candles, ESPN | Prior null in price |
| R2-H8 | Market-relative surprise history (COD) predicts residual negatively | Wheatcroft 2020 [PR]; Sinkey & Logan 2014 [PR]; Moskowitz 2021 [PR]; vs Paul & Weinbach 2011 [PR] (closing prices unbiased) | **Mixed**; no replication of Wheatcroft/Sinkey found | **Yes** | candles, outcomes | Refines existing H2.1 |
| R2-H9 | Sentiment-predicted price-path moves reverse; information moves do not | Avery & Chevalier 1999 [PR]; Gandar et al. 1998 [PR]; Dare et al. 2015 [PR] | Borderline profitable historically | **Yes** (novel: taker flow as betting %) | candles from listing, taker side | Moderate prior |
| R2-H10 | Large taker trades informative (markouts); small-ticket flow contrarian | Le 2026 [WP] (null on calibration); Sung et al. 2016 [PR]; Brown & Yang [WP] | Le: null for sports | **Yes** | trades with size and side | Aggregate fills first |
| R2-H11 | Popular teams over-priced on an exchange (sign opposite to bookmakers) | Franck et al. 2011 [PR]; Feddersen et al. 2017 [PR]; Braun & Kvasnicka 2013 [PR]; Ramirez et al. 2023 (**failed replication**) | Bookmaker side: yes. Bettor profit: no | **Partly** (needs free popularity proxy) | outcomes, volume share | Two-sided test |
| R2-H12 | Cross-venue clientele sentiment (Kalshi vs Polymarket vs Novig by team nationality) | Braun & Kvasnicka 2013 [PR]; [SPEC] | Untested | **Partly** (Polymarket weeks; Novig current) | paired mids | Descriptive until recorded |
| R2-H13 | End-of-season incentive asymmetry / tanking | Goddard & Asimakopoulos 2004 [PR]; Elaad et al. 2018 [PR]; Soebbing & Humphreys 2010 [WP] | Partial; direction differs by sport | **Yes** (standings from ESPN) | outcomes, schedule | about 3pp detectable |
| R2-H14 | Rest, travel and circadian covariates | Ashman et al. 2010 [PR]; Smith et al. 1997/2013 [PR]; Borghesi 2007 [PR] | Old; likely arbitraged | **Yes** (weather: no) | ESPN schedule | Falsification battery |
| R2-H15 | Promoted teams under-priced; last season's elite NCAAF over-priced early | Deutscher et al. 2018 [PR] ("short-lived"); Bennett 2019 [PR, unverified] | Effect decayed historically | **Yes** | outcomes | Low power |
| R2-H16 | Two-legged-tie incentives misprice the tie contract | [PRAC]; [SPEC] | None | **Yes** | soccer markets | Very low N |
| R2-H17 | Slow learning after structural shocks | Ghost-game papers [PR] vs Whelan [WP] | Mixed | Partly | outcomes | Weak design |
| R2-H18 | FLB slope steeper where maker competition is weaker | Hegarty & Whelan 2023 [WP]; Berkowitz et al. 2015 [PR] | Mechanism untested on exchanges | **Yes** | candles (spreads), metadata | Good power pooled |
| R2-H19 | Extra-state contracts (ties, OT, regulation time) mispriced; data hygiene | Hegarty & Whelan 2023b [WP]; Kalshi CFTC filings [DOC] | n/a | **Yes** | rules, outcomes | Tiny capacity |

---

## 10. Ranking: evidence strength × testability with our data

Scores are our judgment. Evidence and testability are each scored 1–5. "Testable" means doable on the backfilled Kalshi + ESPN panel without new purchases.

| Rank | ID | Evidence | Testable | Score | Why |
|---|---|---|---|---|---|
| 1 | R2-H1 in-play underreaction (all sports, maker angle) | 4 | 5 | 20 | Peer-reviewed on Kalshi itself; trivially extended to the 13 other leagues; the open question is who can harvest it |
| 2 | R2-H2 mid-game favourite compression | 3 | 5 | 15 | Same data as the source paper; extend to MLB and soccer; tradability after fees is the novel part |
| 3 | R2-H8 market-relative surprise (COD) overreaction | 3 | 5 | 15 | Two peer-reviewed positives vs a flow-but-no-price null; cheap; lower cost hurdle than at sportsbooks |
| 4 | R2-H9 sentiment vs information in price paths (taker flow as betting %) | 3 | 5 | 15 | Classic peer-reviewed design; Kalshi's taker side is a unique free input; novel |
| 5 | R2-H4 soccer draw pricing pre-game | 3 | 5 | 15 | 2026 *JSE* positive vs Betfair null; thousands of games |
| 6 | R2-H18 FLB vs maker-competition proxies | 3 | 5 | 15 | Mechanism paper plus easy proxies; reframes H1/H14 without Pinnacle |
| 7 | R2-H3 OU / delayed-halftime benchmark | 3 | 5 | 15 | Infrastructure for 1, 2, 5 and 7; low risk |
| 8 | R2-H5 in-play tie decay when level | 2 | 5 | 10 | Mechanism documented; the bias is our extrapolation of Augenblick et al. |
| 9 | R2-H10 trade-size markouts | 2 | 5 | 10 | Le's sports null lowers the prior; markouts not yet tested |
| 10 | R2-H7 equalizer momentum flow vs price | 2 | 5 | 10 | Flow effect peer-reviewed at a bookmaker; price effect likely null |
| 11 | R2-H13 end-of-season incentives | 3 | 3 | 9 | Decent literature; standings reconstruction is work; modest N |
| 12 | R2-H6 red cards | 3 | 3 | 9 | Depends on ESPN card timestamps; few events |
| 13 | R2-H11 popular-team sentiment | 3 | 3 | 9 | Sign ambiguous; needs a popularity proxy; a buzz replication failed |
| 14 | R2-H14 rest, travel and circadian | 2 | 4 | 8 | Old and likely priced; cheap falsification |
| 15 | R2-H19 tie and extra-state settlement | 2 | 4 | 8 | Mostly hygiene; must be done anyway |
| 16 | R2-H15 promoted teams / prior-season elites | 2 | 3 | 6 | Short-lived anomaly; low power |
| 17 | R2-H12 cross-venue clientele sentiment | 2 | 2 | 4 | Needs recorded history |
| 18 | R2-H16 two-legged ties | 1 | 3 | 3 | Practitioner-only; tiny N |
| 19 | R2-H17 structural-shock learning | 2 | 1 | 2 | No clean shock in window |

---

## 11. Gaps and things we could not verify
- **Hegarty & Whelan (2023a, b).** PDFs were binary to the fetcher, so only abstracts were read. We have no effect sizes for 1X2 FLB by outcome type.
- **Lee, Lee & Lee (2026).** Abstract-level only (SSRN and ResearchGate return 403). The listings conflict on sample size (376.8M fills vs 41.8M transactions); these may be the full Kalshi dataset vs the NBA/NFL subset.
- **Bennett (2019) and Vergin (2001).** Snippet-level only.
- **Elaad, Krumer & Kantor.** Whether the effect is measured net of betting odds is unconfirmed.
- **Sobel & Raines (2003).** We could not confirm a weekend-vs-weekday (casual-bettor) FLB split. **Do not cite it for weekend effects.** Simon (2024), from round 1, remains the only peer-reviewed weekend evidence.
- **Primetime NFL "unders" lore** is practitioner-only and concerns totals, which we do not have.
- **No study** of Kalshi/Polymarket draw pricing, red-card reactions, end-of-season incentives, or Novig anything was found.
- **"Page (2012)" on comeback overestimation** was cited secondhand by Whelan and not located.
- **ESPN soccer play-by-play** must be checked for red-card events with wall-clock times before R2-H6 is scheduled.
