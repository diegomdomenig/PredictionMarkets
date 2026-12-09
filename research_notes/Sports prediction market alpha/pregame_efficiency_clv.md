# Pre-game price efficiency (open to kickoff), CLV, and prediction markets vs sharp books

Compiled 2026-12-09. Evidence tiers used below: **[PR]** = peer-reviewed journal; **[WP]** = academic working paper or preprint (arXiv/SSRN/thesis), not peer reviewed; **[PRAC]** = practitioner or vendor blog/analysis; **[OSS]** = open-source code or analysis (GitHub). Each source carries its publication date where known.

## Q1. Opening vs closing line efficiency: does the price get fairer closer to start?

### Takeaway
The consensus treats the close as the most informative pre-game price, and information does build up from open to close. But the improvement is **not monotonic**. Peer-reviewed MLB evidence shows overreaction (negatively autocorrelated line moves) and specific windows where the near-start price is *worse* than one 90 minutes earlier. Big moves are on average less accurate, and some biases (e.g. early-season NBA totals) survive to the close.

### Cited Findings
- **[PR, Dec 2024]** Jay Simon, "Inefficient Forecasts at the Sportsbook: An Analysis of Real-Time Betting Line Movement," *Management Science* 70(12): 8583–8611. Data: open-to-close line movements at 4 sportsbooks across 3,681 MLB games. Findings:
  - Forecasts are generally reliable, but "forecasts do not always improve monotonically" as start time nears.
  - At the start of **weekend day games**, forecasts were significantly worse than those made 90 minutes earlier.
  - Lines **overreact**, with significantly negatively autocorrelated changes. This rejects weak-form efficiency, and some simple strategies would have produced significant profits. — [IDEAS/RePEc](https://ideas.repec.org/a/inm/ormnsc/v70y2024i12p8583-8611.html); [INFORMS DOI](https://pubsonline.informs.org/doi/fpi/10.1287/mnsc.2022.00456)
- **[WP, 2019]** Bouchard, Harvard senior thesis: ~88,000 MLB games (1977–2018), daily opening vs closing moneylines. Larger relative line moves are on average **less accurate**, consistent with overreaction. — [Harvard DASH](https://dash.harvard.edu/bitstream/handle/1/37364609/BOUCHARD-SENIORTHESIS-2019.pdf?sequence=1)
- **[PR/WP, ETSU works; date not verified]** "Learning, Price Formation and the Early Season Bias in the NBA": totals lines are significantly biased early each season, and sides lines are not. The market moves lines in the right direction from open to close but does not fully remove the totals bias. A simple strategy against the *closing* totals line won 56.72%. — [ETSU Digital Commons](https://dc.etsu.edu/etsu-works/17780) (seen as an abstract only; check venue and year before citing as peer-reviewed)
- **[PR, 2022]** Kalaitzakis, Lois & Repousis, *EuroMed Journal of Business*: Greek (OPAP) football opening and closing odds. Opening odds carry information the closing odds do not fully reflect, so semi-strong efficiency is questioned. — [Emerald](https://www.emerald.com/insight/content/doi/10.1108/EMJB-01-2021-0014/full/html)
- **[Older, NFL]** Miller & Rapach study of the 1972 NFL season (outlaw line vs opening vs closing): the information content of the line rises through the week. The sample is small (one season). — summarized via [search result listing alphaarchitect / RePEc](https://ideas.repec.org/a/eee/empfin/v24y2013icp10-23.html) (seen as an abstract only)
- **[PR, 2004]** Levitt, "Why are gambling markets organised so differently from financial markets?" (*Economic Journal*, 2004). Bookmakers do not simply balance their books. They set prices to exploit predictable bettor biases (e.g. favoring favorites/home teams in NFL), so posted lines can systematically deviate from "fair." — [Levitt 2004 PDF (Berkeley stat course mirror)](https://www.stat.berkeley.edu/%7Ealdous/157/Papers/Levitt_Gambling_2004.pdf)
- **[PRAC, Dec 18 2020]** Data Golf, 106,204 PGA/European Tour matchups and 3-balls, 11 books, 2019–2020:
  - Pinnacle's closing lines were the most accurate in the database, and Pinnacle and Betcris openers were the best among openers.
  - Blind betting on Pinnacle *openers* lost about 5.5%. Realized ROI sat "just over halfway" between random and the model's expected value, implying roughly a 55/45 weighting of Pinnacle vs the model at open.
  - Toward the close, Pinnacle moved about 54.7% of the way toward Betcris' opener when Betcris had a 5% disagreement, while Betcris moved only 15.6% toward Pinnacle. At a 15% gap the figures were 70.2% vs 12.6%.
  - Caveat: "open" and "close" are the author's first and last scrapes, not official lines. — [Data Golf](https://datagolf.com/analyzing-betting-odds)

### Inferences
- "Prices become fairer toward kickoff" holds on average, but the path is noisy. Overreaction and mean reversion within the pre-game window (Simon 2024; Bouchard 2019) is the best-documented *intra-window* inefficiency. That points to a testable fade-large-moves hypothesis, conditioned on venue liquidity.
- Opening lines at sharp books are already informative but get substantially revised (Data Golf's roughly 55% weight). Early markets are where model-vs-market disagreements are most likely to be real edges. They are also where limits are lowest.
- Time-of-day and liquidity matter: Simon's weekend day-game result suggests a recreational flow surge near start can *degrade* the price.

### Gaps
- I could not verify primary text or numbers for Gandar, Zuber, O'Brien & Russo (1988, *Journal of Finance*, "Testing rationality in the point spreads betting market"), which is widely cited for showing that NFL line movements from open to close move toward outcomes, i.e. public "money" was informed. Treat it as background, not verified here.
- I did not retrieve the full Simon abstract or coefficient tables (the INFORMS page returned 403). Effect sizes of the overreaction and of the profitable strategies are unverified.

## Q2. CLV: how it is measured, and whether beating the close predicts profit

### Takeaway
CLV is standardly measured as the ratio of odds taken to the (de-vigged) closing odds at a sharp reference book, usually Pinnacle. It works as a low-variance proxy for edge *only to the extent that the reference close is calibrated*. Recent practitioner back-tests suggest Pinnacle's closing accuracy in top European football may have degraded since 2023/24, and I found no peer-reviewed paper that directly validates "CLV → long-run profit" on bettor-level data.

### Cited Findings
- **[WP, arXiv 2017]** Kaunitz, Zhong & Kreiner, "Beating the bookies with their own numbers – and how the online sports betting market is rigged" (arXiv:1710.02824).
  - Method: treat consensus (average) bookmaker odds as a fair estimate of probability plus margin, and bet when a book's odds exceed the consensus-implied fair price.
  - Tested via a 10-year historical simulation on closing odds, a 6-month simulation on minute-by-minute odds, and 5 months of real-money betting.
  - Reported returns of about +3.5% in simulation, against about −3.3% for random bets. In real-money betting, bookmakers **limited or blocked** the accounts.
  - Data and code: [GitHub BeatTheBookie](https://github.com/Lisandro79/BeatTheBookie). — [arXiv](https://pdf.arxiv.org/pdf/1710.02824); [MIT Tech Review, Oct 19 2017](https://www.technologyreview.com/2017/10/19/67760/the-secret-betting-strategy-that-beats-online-bookmakers/)
- **[PRAC]** Joseph Buchdahl defines CLV as odds bet divided by closing odds, assuming the close is a fair reflection of true probability, and treats Pinnacle closing odds as the most accurate benchmark ("Wisdom of the (Pinnacle) Crowd"; pinnacleoddsdropper.com). — as summarized at [kubeia.io Sports Analytics Weekly 2024-50](https://kubeia.io/sports_analytics_weekly/2024-50.html) and [secondary blog summary](https://pod-d614f9k2t-pod-team.vercel.app/blog/closing-line-value--clv-demystified-by-expert-joseph-buchdahl)
- **[PRAC, secondhand]** A secondary summary attributes to Buchdahl the claim that proving profitability from results alone can take thousands of bets, while a consistent ~5% CLV edge can be statistically demonstrated in roughly 50 bets. I could not verify this against the original. — [secondary blog summary](https://pod-d614f9k2t-pod-team.vercel.app/blog/closing-line-value--clv-demystified-by-expert-joseph-buchdahl)
- **[PRAC, Dec 22 2025]** Jay Pinho, "A view from the Pinnacle" (Substack), using Buchdahl's football-data.co.uk dataset (~193,803 matches, 22 European leagues, 2000/01–2025/26). Pinnacle prices were de-vigged with the constant-exponent (power) method, and value bets were placed at other books:
  - **Pre-closing odds**, 2012/13 onward: 31,247 EV bets, expected ROI 3.8%, realized 3.6%.
  - **Pinnacle closing odds** (only available from 2019/20): 23,418 bets, realized 3.5% vs 4.3% expected.
  - **From 2023/24 onward**: 6,806 bets, realized 1.9% vs 4.2% expected. The author suggests Pinnacle's close "no longer reliably" predicts outcomes in Europe's main leagues, and offers luck, arbitrage flow distorting Pinnacle closes (citing Buchdahl), or Pinnacle "losing its touch" as explanations.
  - **Lower English leagues**: 7.5% realized vs 4.0% predicted. — [networked Substack](https://networked.substack.com/p/a-view-from-the-pinnacle)
- **[PRAC, Dec 2020]** Data Golf: Pinnacle's expected vs realized ROI tracked about 1:1, while DraftKings-based expected ROI was weakly related to realized ROI (bets at ~5.6% expected realized −4.1%). The author warns that calibration plots alone cannot distinguish sharp from weak books. Data Golf does **not** directly test CLV → profit. — [Data Golf](https://datagolf.com/analyzing-betting-odds)
- **[PRAC, forum]** A claim attributed to a Pinnacle article, that one must beat the close about 75% of the time to profit, is secondhand and unverified. — [SBR forum](https://www.sportsbookreview.com/forum/handicapper-think-tank/475316-the-misunderstanding-of-beating-the-closing-line)

### Inferences
- For prediction-market alpha testing, the natural CLV definition is: entry price (fee-inclusive, at the ask actually paid) versus de-vigged Pinnacle close, or the Betfair close net of commission. Report both the "vs own venue close" and "vs sharp close" variants. The first measures venue drift; the second measures true edge.
- Because the Pinnacle close itself may be drifting (Pinho 2025), a robust benchmark could be a **consensus** sharp close (Pinnacle + Betfair + Circa), validated against outcomes by log loss on a holdout. CLV should be cross-checked against realized P&L, not assumed.

### Gaps
- I found no peer-reviewed study using bettor-level account data that shows CLV predicts long-run P&L. The evidence is practitioner and simulation based.
- Circa: no published calibration study found.

## Q3. Kalshi / Polymarket / Novig vs Pinnacle / Betfair: lag, noise, leadership

### Takeaway
At the close, liquid prediction-market mids sit very close to de-vigged Pinnacle. One large OSS football study finds Polymarket within ~0.03pp and Kalshi within ~0.17pp. Their posted margins (~1%) are also much lower than Pinnacle's (~4%). But takers pay the spread (~0.75–1.0pp), and Kalshi shows a strong favorite-longshot bias overall plus a severe step-like miscalibration in the final 10 minutes. Cross-venue price-discovery evidence is mixed (Kalshi leads Polymarket in sports per one SSRN paper; no leader in UFC per another). I found **no rigorous study of prediction market vs Pinnacle lead-lag**, and nothing at all on Novig.

### Cited Findings
- **[OSS, open PR, 2026]** davidhmsilva/nopredictions "Lab" covers settled football (soccer) markets: Polymarket 222,338 markets (from Aug 2024) and Kalshi 109,062 (from Apr 2025), with mids at 24h, 6h and 1h before kickoff and at close. The benchmark is the de-vigged Pinnacle close, falling back to the Betfair close net of 5% commission after Football-Data stopped publishing Pinnacle in 2025-26.
  - On the same games at close: Polymarket mid **+0.03pp** vs Pinnacle fair, with the taker-paid price +0.75pp; Kalshi mid **+0.17pp**, with the ask +0.99pp.
  - Betfair and Pinnacle de-vigged probabilities agree to 0.72pp mean absolute (2024-25, 7,680 matches).
  - The author frames this as "a price-level observation, not an edge claim." The cost is the spread.
  - Earlier-horizon (24h/6h/1h) distance results were **not** reported, and Kalshi's 24h/6h values are null. Not peer reviewed; US sports not included. — [GitHub PR #5](https://github.com/davidhmsilva/nopredictions/pull/5)
- **[PRAC, Oct 2026]** OddsPapi, 88 winner markets snapshot (Oct 13, 2026):
  - Median overround: Polymarket 1.00%, Kalshi 1.02%, Pinnacle 4.02%, bet365 6.70%.
  - After de-vig, Polymarket sat a median 0.59pp and Kalshi 0.75pp from Pinnacle fair.
  - It warns that raw (non-de-vigged) comparisons falsely flag every Polymarket quote as +EV. — [OddsPapi](https://oddspapi.io/blog/polymarket-api-kalshi-api-vs-sportsbooks-the-developers-guide/) (single snapshot, vendor)
- **[PRAC, Sep 2026]** "The Odds Gap" study, as reported by EyewitnessNewsTV: over 30 days to Sep 11 2026, 31,035 price tests across 488 matched games. Polymarket US had the best price 79.3% of the time, vs Pinnacle 10.5%, FanDuel 6.5%, DraftKings 6.1% and Kalshi 3.3%. Polymarket US is a separate product from international Polymarket. — [EyewitnessNewsTV](https://www.eyewitnessnewstv.com/gaming/polymarket-us-odds-vs-major-sportsbooks/) (vendor study, secondhand)
- **[PRAC]** The Rundown single-game example (Cowboys): no-vig probability 78.5% at Pinnacle vs 80.5% at Polymarket and 79.5% at Kalshi. This is anecdotal. — [The Rundown](https://therundown.io/blog/prediction-market-odds-api)
- **[WP, CESifo/UCD 2025–Jan 2026]** Bürgi, Deng & Whelan, "Makers and Takers: The Economics of the Kalshi Prediction Market" (~300k contracts, all categories; sports added from early 2025):
  - Prices are fairly informative and become more accurate as markets approach close.
  - There is a clear favorite-longshot bias: average returns are about −20% before fees and −22% after.
  - Takers lose about 32% on average and makers about 10%.
  - The later version reports the bias shrinking over time.
  - Not sports-specific, and numbers differ across versions. — [UCD WP2025_19](https://www.ucd.ie/economics/t4media/WP2025_19.pdf); [CESifo 2026](https://www.ifo.de/en/cesifo/publications/2026/working-paper/makers-and-takers-economics-kalshi-prediction-market); [VoxEU column](https://cepr.org/index%2Ephp/voxeu/columns/economics-kalshi-prediction-market)
- **[WP, arXiv Jul 15 2026]** Moshrefi (Princeton), "Prices, Probabilities, and Parlays: Systematic Bias in Sports Prediction Markets": ~23M Kalshi moneyline trades, Mar–May 2026 (NBA 13.0M, MLB 7.1M, NHL 2.8M).
  - Trades **30–240 minutes before close are near-perfectly calibrated** (power-law γ ≈ 1, Platt slope ≈ 1).
  - In the **0–10 minute bucket** the curve becomes step-like/overconfident: γ̂ ≈ 1.27–1.31, with Platt slope 1.62 (NBA), 2.05 (MLB), 4.56 (NHL). Distortion ranks NHL ≫ MLB ≫ NBA.
  - Kalshi cross-game parlays are overpriced roughly 3% per leg (median ratio 1.305 at 11 legs). A parlay priced at 0.30 wins about 24%.
  - No comparison with Pinnacle or other books, and no out-of-sample trading test. Note that "close/expiry" for Kalshi game markets may be near or after game end, so check whether "0–10 min to expiry" means in-play/near-resolution rather than pre-game. — [arXiv 2607.14430](https://arxiv.org/html/2607.14430v1)
- **[WP, SSRN]** Ng, Peng, Tao & Zhou, "Price Discovery and Trading in Modern Prediction Markets": matched Polymarket–Kalshi markets, 2023–2026. Price discovery is bidirectional, Kalshi's leadership is **stronger in sports**, and Polymarket leads in politics and entertainment and under high insider-risk. — [SSRN 5331995](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5331995) (abstract via search snippet; full text 403)
- **[WP, SSRN]** Adamczewski, "Integration Without Leadership: Cross-Venue Price Discovery in UFC Prediction Markets": 281 matched UFC fights. **No venue leads**, with lead-lag correlations indistinguishable from zero at all horizons. — [SSRN 7194218](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7194218) (abstract via search snippet)
- **[OSS]** Cortes-Tejada event study on 2.5M trades around NBA scoring plays (in-play, not pre-game): Kalshi reaches the half-way price adjustment about 3 seconds before Polymarket in almost every game. Polymarket trades less often, so part of the gap may be observation timing. — [GitHub price-discovery](https://github.com/fernando-cortes-tejada/price-discovery)

### Inferences
- In liquid soccer markets the "prediction markets are followers of sharp books" hypothesis is consistent with the close-level evidence: mids converge to the Pinnacle/Betfair fair price within fractions of a point. Lead-lag direction, though, has not been tested against Pinnacle in any source found. This is a clear research gap and a testable hypothesis, e.g. Granger or Hasbrouck information share using timestamped Pinnacle vs Kalshi/Polymarket mids.
- Edge for a taker on prediction markets requires a mispricing larger than the half-spread plus fee (about 0.75–1.0pp at close in soccer). The low ~1% overround makes PMs attractive *execution venues* for an edge sourced from a sharp model or sharp line. They are not evidently a *source* of edge at close.
- The Kalshi favorite-longshot bias and the near-expiry distortion suggest systematic longshot-selling or maker strategies, conditioned on time-to-expiry. Sports-only, pre-game confirmation is still needed.

### Gaps
- **Novig**: no studies or credible analyses found comparing Novig prices to Pinnacle/Betfair, or on its pre-game efficiency.
- No source measured PM vs Pinnacle distance at 24h/6h/1h before start (the nopredictions data exists but results were not reported), so "PMs are less efficient early" is untested in what I found.
- No US-sports (NFL/NBA/MLB) PM vs Pinnacle close-distance study found. The OSS evidence is soccer only.

## Q4. Reaction to pre-game news (injuries, lineups, weather); slow incorporation in thin markets

### Takeaway
The evidence is thin. Older peer-reviewed work (Sauer) finds point-spread responses to NFL/NBA injury news consistent with efficient pricing. Practitioners claim sharp books adjust within seconds via automated news scraping, but publish no data. I found no rigorous study of news incorporation speed in Kalshi/Polymarket/Novig pre-game markets. The only PM-speed study is in-play NBA, where Kalshi beats Polymarket by about 3s.

### Cited Findings
- **[PR, book chapter; year not confirmed]** Raymond Sauer, "Player injuries and price responses in the point spread wagering market": the relation between spreads and scores around injury events is consistent with efficient pricing. — [Taylor & Francis](https://www.taylorfrancis.com/chapters/edit/10.4324/9780203986936-19/player-injuries-price-responses-point-spread-wagering-market-raymond-sauer)
- **[WP, 2016 thesis]** Dias (ISCTE), in-play NBA Finals (4 games): in-play markets are not efficient, with "market rigidities" slowing reaction to events. This is in-play, small sample. — [ISCTE repository](https://repositorio.iscte-iul.pt/bitstream/10071/13473/1/AndreDias_tese.pdf)
- **[PRAC]** Action Network: the lag between news and market adjustment is "seconds, not minutes," and books run algorithms scraping social media and news feeds. No data provided. — [Action Network](https://www.actionnetwork.com/education/how-injuries-affect-betting-lines-a-guide-to-market-movement)
- **[OSS]** Kalshi vs Polymarket NBA in-play scoring-event study: Kalshi reaches half-adjustment about 3s faster. — [GitHub](https://github.com/fernando-cortes-tejada/price-discovery)
- **[PR, 2024]** Simon (MLB): suboptimal information processing within each game's forecast sequence, plus overreaction. Relevant to how lineup and starting-pitcher news is absorbed, though not news-tagged. — [RePEc](https://ideas.repec.org/a/inm/ormnsc/v70y2024i12p8583-8611.html)

### Inferences
- The testable "stale price after news" hypothesis: timestamp official injury reports (NBA injury report times, NFL inactives ~90 min pre-kick, MLB lineup cards) and measure (a) Pinnacle's move time, (b) each PM's mid and quote move time, and (c) the size of the stale-quote window and whether resting maker orders get picked off. Thin PM markets (props, smaller leagues) are the most likely place to find stale resting orders. No published evidence confirms or rules this out.

### Gaps
- No study of weather-news incorporation (MLB totals, NFL wind) in any venue was found.
- No pre-game, news-tagged PM latency study found.

## Q5. Time-of-day / liquidity effects; calibration vs time-to-start

### Takeaway
Calibration depends on time-to-start and on venue. On Kalshi, mid-window trades (30–240 min before close) are near-perfectly calibrated, while trades in the final minutes are strongly distorted. In MLB sportsbook data, weekend day-game start-time forecasts were worse than those 90 minutes earlier. Liquidity and recreational flow near start can degrade prices.

### Cited Findings
- Kalshi calibration by time-to-expiry (γ ≈ 1 mid-window; γ̂ ≈ 1.3 and Platt slope 1.6–4.6 in the final 10 min). — [arXiv 2607.14430](https://arxiv.org/html/2607.14430v1)
- MLB: weekend day-game start-time forecasts are significantly worse than 90 minutes earlier. — [Simon 2024, RePEc](https://ideas.repec.org/a/inm/ormnsc/v70y2024i12p8583-8611.html)
- Kalshi prices grow more accurate as markets near close (all categories), and the favorite-longshot bias is shrinking over time. — [Bürgi, Deng & Whelan, UCD WP](https://www.ucd.ie/economics/t4media/WP2025_19.pdf)
- Pinnacle top-league closing accuracy may have degraded since 2023/24 (practitioner). — [Pinho, Dec 2025](https://networked.substack.com/p/a-view-from-the-pinnacle)

### Inferences
- Bucket every efficiency metric by time-to-start (e.g. >24h, 24–6h, 6–1h, 1h–10m, <10m) and by local time/weekday, with liquidity (depth and spread) as a covariate. Simon's weekend result and Moshrefi's last-10-minute result both point to *late* windows as candidates for mispricing, as well as early ones.

### Gaps
- No source found on hour-of-day liquidity profiles for PM sports order books, or on overnight staleness of PM quotes vs Pinnacle.

## Q6. Recommended statistical methods

### Takeaway
Use de-vigged sharp-book probabilities as the benchmark. The method matters little for two-way markets but matters for 3-way and multi-runner markets. Score venues with log loss and Brier on matched events, decompose with calibration curves (isotonic or Platt/power-law fits, bucketed by time-to-start), test bias with Mincer–Zarnowitz-style regressions of outcomes on prices, and judge CLV against realized P&L with simulation-based significance.

### Cited Findings
- **De-vigging:**
  - **[PR, 2014]** Štrumbelj, "On determining probability forecasts from betting odds," *IJF* 30(4): 934–943. As cited by later work, **Shin-model probabilities outperform basic (multiplicative) normalization** in predicting outcomes, and Shin endogenously accounts for the favorite-longshot bias. — [cited in shin PyPI docs](https://pypi.org/project/shin/0.1.0/); [Annals of OR 2022 comparison](https://link.springer.com/article/10.1007/s10479-022-04722-3)
  - **[PR, 2022]** The *Annals of Operations Research* paper finds that in La Liga both normalization- and Shin-derived probabilities show a favorite bias. — [Springer](https://link.springer.com/article/10.1007/s10479-022-04722-3)
  - **[OSS]** For two-outcome markets, Shin is equivalent to the additive method. — [shin PyPI](https://pypi.org/project/shin/0.1.0/)
  - The R package `implied` implements basic, Shin, power, additive and other methods. — [CRAN implied vignette](https://search.r-project.org/CRAN/packages/implied/vignettes/introduction.html)
- **[PRAC]** Pinho used the constant-exponent (power) method for Pinnacle. — [Substack](https://networked.substack.com/p/a-view-from-the-pinnacle)
- **[PRAC]** Data Golf used proportional (multiplicative) margin removal and validated it with blind-betting returns near zero after de-vig. — [Data Golf](https://datagolf.com/analyzing-betting-odds)
- **[PRAC]** Raw PM vs sportsbook comparisons without de-vigging flag spurious edges. — [OddsPapi](https://oddspapi.io/blog/polymarket-api-kalshi-api-vs-sportsbooks-the-developers-guide/)
- **Calibration modelling:**
  - **[WP]** Moshrefi fits power-law and Platt calibration maps per time-to-expiry bucket, Prelec-II on isotonic-smoothed curves, and compares the fits with AIC/BIC. — [arXiv 2607.14430](https://arxiv.org/html/2607.14430v1)
  - **[PRAC]** Data Golf uses calibration plots, EV-binned expected-vs-realized ROI, and 2,000-run random-betting simulations for significance, and notes calibration plots cannot distinguish sharp from weak books. — [Data Golf](https://datagolf.com/analyzing-betting-odds)
- **Fair market-vs-market comparison**: compare at matched timestamps and identical lines, using fee-inclusive taker prices, not mids, for tradability. — [nopredictions PR](https://github.com/davidhmsilva/nopredictions/pull/5); [OddsPapi](https://oddspapi.io/blog/polymarket-api-kalshi-api-vs-sportsbooks-the-developers-guide/)

### Inferences
- Suggested test battery per venue × time-to-start bucket:
  1. Log loss and Brier vs the de-vigged Pinnacle/Betfair consensus on identical events, with a paired bootstrap or Diebold–Mariano test.
  2. A Mincer–Zarnowitz/logit regression of outcome on logit(price): H0 is intercept 0 and slope 1. A slope above 1 indicates underconfidence and below 1 overconfidence, i.e. longshot bias.
  3. Encompassing regressions of outcome on both the PM price and the Pinnacle price, to ask whether the PM adds information beyond Pinnacle (leader/follower).
  4. Lead-lag (Hasbrouck information share, Granger) on timestamped mids.
  5. CLV distribution of candidate signals vs realized fee-inclusive P&L.
- Use Shin or power de-vig for 3-way soccer and multi-runner markets. Additive and Shin coincide for two-way markets, and multiplicative is a reasonable baseline.

### Gaps
- Mincer–Zarnowitz and encompassing-regression applications to PM-vs-sportsbook sports data: no published example found. The recommendation is methodological inference, not sourced practice.
