# Mention markets
(Scan date 2026-12-13. Web research plus about 12 read-only Kalshi API calls. Local numbers come from our own `data/kalshi/mentions/markets.parquet` catalog, 88,771 settled/closed markets. Volume there is in contracts, roughly dollars of notional.)

## Verdict
- Alpha potential score: **2/5**
- Testability with free data: **4/5** (full Kalshi history in hand, Factbase time-stamped transcripts; but the forward sample is shrinking because of regulators)
- Bottom line: Mentions was the most active "novelty" category on Kalshi in 2026 (about $120-180M a month Jan-Jul, with Trump speeches the largest piece), but it has just been hit by a regulatory shock. The CFTC pulled sports mentions (Aug), declared mention contracts "presumptively readily susceptible to manipulation" (Sep 22), and on Nov 13 stayed the Trump mention contracts, which were the biggest and most liquid sub-type (about $90M a month). Kalshi's answer was due Dec 11 and I found no report of the outcome. What remains open is mostly earnings calls (a small, thin sub-type), plus press-secretary briefings, Vance/Mamdani-type speakers and TV/podcast mentions. The pre-event price is hard to beat (our pilot, plus the River Markets and NoLBERT papers). The surviving ideas are: (1) maker quoting on thin earnings-call strikes, where spreads are 5-9 cents days ahead, (2) in-event hazard/time-decay trading, which is unproven but untested by anyone credible in public, and (3) rule-quirk avoidance and pricing, which is more a way to avoid losses than a way to earn. Capacity is tiny (median earnings event since Aug: about 30k contracts traded in total) and insider adverse selection is documented. Worth a cheap backtest on history we already have; not worth a deep build unless the in-event hazard test shows a real gap.

## Market structure and liquidity
**What exists (Kalshi API, 2026-12-13).** 502 series in category Mentions: 216 earnings-call series (one per company), 286 others (Trump variants, press secretary, Vance, Mamdani, Fed/Powell, NFL/NBA/MLB/World Cup announcers, SNL, late night, Love Island, podcasts, debates). All use the standard quadratic taker fee (`fee_type: quadratic`, multiplier 1), meaning no maker fee. Each event is a ladder of "word / alt-word / (N+ times)" strikes; the median event has 16 strikes (Trump 26, Fed 31, earnings 13).

**Volume by sub-type (our catalog, contracts, Oct 2025 - Nov 2026).**

| Sub-type | Events | Strikes | Volume | Per event |
|---|---|---|---|---|
| Trump (TRUMPMENTION/SAY/DJT*) | 523 | 13,927 | 480M | 919k |
| "Other" (Mamdani, Vance, Bernie, Fox News, TV, podcasts, etc.) | 2,163 | 44,001 | 388M | 179k |
| Sports announcers (NBA, NFL, World Cup, MLB, NCAA, fights) | 1,035 | 19,972 | 327M | 316k |
| Earnings calls | 589 | 8,146 | 77M | 130k |
| Press secretary | 94 | 1,874 | 30M | 323k |
| Fed (Powell etc.) | 27 | 851 | 24M | 879k |

Monthly total (millions of contracts): about 30-38 in Oct-Nov 2025, 85 in Dec, 150-180 Jan-Feb 2026, about 120 Mar-Apr, 80 May, 160 Jun-Jul (World Cup), then **42 Aug, 32 Sep, 50 Oct, about 9 Nov (partial)**. Sports went to zero after August; Trump was 20-38M a month Aug-Oct. DeFiRate/cdcgaming report a similar story, with mentions volume down "nearly 90%" from the February peak ($182.9M).

**Liquidity today.** Spot checks:
- Nike earnings call (Dec 17), a week out: 14 strikes, spreads 1-7c (median about 4c), open interest 78-1,320 contracts per strike.
- Nvidia call (Feb 2027), 3 months out: spreads 7-9c on most strikes, open interest 20-400 contracts; a few liquid ones (Jensen, Domestic) are 1-7c.
- Micron call (Dec 17), listed but untouched: spreads 11-90c, open interest mostly 0.
- Leavitt briefing (Feb 2027): 26 strikes, spreads 6-8c, open interest 500-3,400.
- Trump series (KXTRUMPMENTION, KXTRUMPSAY), KXFEDMENTION, KXLEAVITTMENTION: zero open markets right now.
- Since August, a typical earnings event traded a median of about 30k contracts in total (median strike about 1.8k contracts). That is thousands of dollars per strike, so capacity for a retail maker is dollars-per-event, not thousands.

**Who trades them.** Fans and retail on Trump, sports announcers and the TV/culture ones (DeFiRate: "retail traders tend to overbuy Yes on memorable Trump phrases"; Covers: "niche, smaller trader pool"); a handful of full-time specialists who run livestreams (Edwin Dorsey names @PredMTrader, Domahhhh, Bernard Bulletin as traders he followed); professional/quant participants ("one professional trader said the obvious edges have compressed", DeFiRate Feb 2026); and **insiders**: documented cases below. Susquehanna announced it would make markets on Kalshi, but starting with indices, economics, crypto, FX, ad-hoc events; I found no evidence that it quotes mentions.

**How strikes are chosen (what we know).** No public description of the process. Evidence: Kalshi lists topical words (our pilot), and the NoLBERT paper finds 51% of Kalshi earnings strikes resolve YES against 33% of synthetic strikes built from random vocabulary, so Kalshi picks words likely to appear, with a large share being near-coin-flips. Our catalog shows 45% YES for Trump, 53% for earnings, 49% sports, 39% press sec, 35% Fed. Strike lists are generated days to months ahead for earnings (Nvidia Feb 2027 call already listed on 2026-11-19), so early quotes sit on thin books.

## Efficiency prior (outside prices/forecasts)
There is no outside market. The reference is the speaker's own transcript history plus news about the event, and prices already embed both:
- Our pilot: R1 base rate Brier 0.203 against market 0.149 at T-30 min; adding the base rate to logit(price) gives nothing out of sample.
- River Markets / arXiv 2602.21229 (Feb 2026): 856 Kalshi earnings strikes, an LLM given transcript + news + price scores 0.1392 against the price alone at 0.1402. No real edge, and no significance test.
- NoLBERT-Mentions (arXiv 2611.41813, Nov 2026): 4,645 Kalshi earnings contracts on 330 calls (Apr-Nov 2026). Price Brier is 0.1755 at 168 h and 0.1626 at 1 h; the model adds 0.0040 Brier at 168 h, 0.0018 at 72 h and about zero at 1 h. A "first-signal" rule using model plus price earned +5.4c per contract after fees (t = 3.7, 1,154 contracts, 9% return, 63% hit) versus +0.3c for price alone. The rule was picked from several families and assumes fills at the quote. **This is the one positive result I found, and it is consistent with our pilot: the edge exists a week out and is gone by the hour before.** Our pilot looked only at T-30 min, so the horizon dimension has not been tested.
- Calibration: the GitHub pm-calibration study reports Kalshi's Culture category (largely mentions) leans toward YES (intercept -0.17 at one day out), and cheap contracts lose on average, with a third to a half of that being the spread. A SSRN paper (Cabrera Ordonez, "Salience, Calibration, and Taker Returns in Kalshi's Mention Markets", abstract only, seen via search snippet) reports YES prices exceed realized frequency by 6.6c (CI 3.9-9.4), concentrated in two Trump series, yet selling YES at executed bid-side prices earned only +0.11c net of fees (CI -1.9 to +2.1). In other words: a YES bias exists, but a taker cannot harvest it; a maker conceivably can.

## Literature and evidence (cited, dated)
- **Regulation and manipulation (the dominant 2026 story).**
  - Dec 2025: a self-identified Kalshi-affiliated trader shouted terms from the front row at a Trump event; Trump said 27 of 32 strikes. Casino Beats 2025-12-11.
  - Oct 29, 2025: Coinbase CEO read the outstanding strikes at the end of the Q3 call (about $84k of related trades); all resolved Yes. Bloomberg Law.
  - Jul 2026: Kalshi flagged White House teleprompter operator Gabriel Perez, who made more than $100k over at least 12 Trump speeches and **sold positions mid-speech when Trump skipped a section** (ABC/NPR). Settlement: 3-year ban, penalty, disgorgement (CNBC/Al Jazeera figures differ: $65k penalty + $107k, or "over $172k").
  - George Santos banned from Kalshi for State of the Union trades; a MrBeast employee also caught (Fortune 2026-08-09).
  - Aug 13 2026: NPR reports a CFTC review; Kalshi pulls sports mentions. NFL had asked operators in March to stop announcer markets (DeFiRate).
  - Sep 22 2026 CFTC staff advisory: speech/press-conference/appearance contracts "presumptively readily susceptible to manipulation"; exchange must show the speaker has no incentive to manipulate, the event is shielded from outside pressure, the outcome is public and verifiable, and strong surveillance exists. Chair Selig: "a presumption against these contracts" (RotoWire). The summary says nothing on earnings calls.
  - Nov 13 2026: CFTC order opens proceedings on whether Kalshi's TRUMPSAY certification (Feb 2025) was false, stays the certification, and Kalshi pauses unresolved Trump contracts (nicknames, "what will Trump say in November", countries/companies). Response due Dec 11; outcome unknown (Financial Magnates, CNBC, Cointelegraph, Al Jazeera). Vance, Mamdani, Microsoft/SpaceX execs and Nvidia/Target earnings still listed on Nov 17. Polymarket US, Robinhood (routes through Kalshi), Novig and Underdog: per RotoWire, Polymarket US/Novig/Underdog do not offer them; Polymarket international still lists them.
- **Resolution disputes (Bernard B., "Kalshi Mention Market Dispute Bible", updated 2026-01-27, plus news).** About 50 documented cases, the clearest in the next section.
- **Trader how-tos (low quality, mostly vendor-adjacent):** DeFiRate SOTU piece (2026-02-24): base rates from 1,312 resolved contracts on 93 terms, watch time decay when a topic segment passes, buy oversold dips on topic-dependent terms, read the order book (large No-side resting orders = "sharp money"), retail overbuys memorable Yes. No data supporting any of it. Covers.com and others promote Kalshi with referral codes.
- **Trader P&L claims:** Edwin Dorsey (Unresolved, 2026-11) made $2.2M on Kalshi, but mostly on a Jensen Huang CEO-exit market, not mentions. Medium "$1k to $200k in four months on mention markets" is unverified. I found no verified, detailed mention-trader write-up, no r/Kalshi thread with numbers, and no data study of in-event pricing. The sharp mention traders appear to stream live and not publish.
- **Tools:** MentionMetrix and similar (paid) show historical word counts; "live mention counter: coming soon". EventWaves (Substack) describes a free earnings-mention site; the page 404'd.

## Candidate edges (ranked)

### 1. Maker quoting on thin earnings-call and other non-Trump strikes, with an early-horizon model as the quote centre
- Mechanism / counterparty: Strikes are listed days to months ahead on empty books (Nvidia Feb call: 7-9c spreads; Micron: 11-90c). Takers are retail pushing Yes on salient words (YES bias +6.6c in the SSRN study; selling YES at the bid earned about zero, so the bias is eaten by spread, which a maker keeps). NoLBERT shows prices a week out lack about 0.004 Brier of available text information. A maker quoting a model-informed mid, with asks above and bids below, collects spread plus bias. Counterparty: retail, and sometimes informed flow (company-aware traders, the Coinbase style).
- Taker or maker: maker (Kalshi charges no maker fee on these series; taker fee 0.07 p(1-p)).
- Free data: Kalshi history (candles, trades), earnings-call transcripts (our agent collection only covered NVDA and TSLA; the public Fool/Motley and company IR sites exist but quality varies), Kalshi rules text for matching.
- Test on Kalshi history: for 589 earnings events, rebuild books from candles and trade prints; simulate resting bid/ask at fair value (R1/R2 or a shrinkage of base rate) plus/minus k cents at horizons T-7d, T-3d, T-1d, T-30m; count a fill only when a trade prints through the quote; mark to settlement; measure post-fill 1-hour drift as an adverse selection check (as in our H14 sports maker sim). Compare YES-ask vs NO-ask fills separately.
- Rough size and capacity: spread 4-8c on strikes that trade 1-3k contracts per event; even at 20% capture of volume that is perhaps $20-100 per strike-event gross; at most a few hundred dollars per earnings season for a retail quote size. **Capacity is the problem, not edge.**
- Why it might be fake: fills are trades that happen when information arrives (sports precedent: adverse selection about 4 points); thin books get picked off at the call by a viewer (the Coinbase/Perez pattern); in-event quotes cannot be left unattended; sample of earnings events with decent liquidity is small (about 200 since August).

### 2. In-event hazard trading (time decay of unsaid words) in long, structured events
- Mechanism / counterparty: As a speech or Q&A runs without a word, the posterior falls on a schedule determined by the speaker's habits (topic segments, Q&A vs prepared remarks, press-briefing topic order). Claim (DeFiRate/Covers, no data): prices can move too far when a topic segment passes, or too slowly otherwise. Counterparty: retail trading live on feel; the reaction needs seconds-minutes, not milliseconds, so latency matters less than for sports. Conjecture (mine): the slow-moving component is the structural one: for example, a press briefing with 20+ strikes where each unsaid word's price ought to decay roughly in proportion to remaining time, and by minute 40 of 60 strikes with base rate 50% should be about 25-30%.
- Taker or maker: both. Taker needs more than 4-5c edge after the 1.75c fee plus spread; maker (posting asks on unsaid words as they decay) avoids it but is exposed to the speaker saying the word.
- Free data: Factbase speaker-labelled, time-stamped segments for all Trump and Leavitt events (882 transcripts) to estimate first-mention hazard h(t); Kalshi 1-minute candles and trades 2025-26 for those events, for prices of unsaid strikes; Whisper on a free stream for forward live tests.
- Test on Kalshi history: for each event strike, build the prior-based survival curve S(t) from earlier events of the same format; at elapsed times 10/20/30/45 min compare the market price of the strike (conditioned on "not yet said", which we know from Factbase timestamps) with S(t) and with the realised outcome; regress outcome on logit(price) and logit(S(t)). Use the trade tape only to confirm event start (our pilot checked volume surges after scheduled start) and beware of timestamp bugs, the main source of fake edges in our earlier work. Sample: Trump 523 events but the series is stayed; press secretary 94; Fed 27; earnings 589 (no clean timestamps; Q&A start is detectable from transcripts).
- Rough size and capacity: unknown; Trump events were the deep ones ($1M per event), the others are 5-10x smaller. Practical forward use only on press briefings/Fed/earnings.
- Why it might be fake: sharp live traders (the streamers) already do this; "unsaid word" prices already reflect topic structure; the surviving live sample (post-stay) is small; any real edge likely sat in Trump events that are now halted; the edge may only appear when the word is said (insider) rather than in decay.

### 3. Rule-quirk screening: price the dispute tail, and avoid or sell "ambiguous" strikes
- Mechanism / counterparty: Resolution outcomes depend on exact form, source and stream. Documented outcomes (Bernard B., Jan 2026 update):
  - **Plurals and compounds go both ways.** "Optics" counted for "Optic"; "Robotics" did not count for "Robotic"; "Golden Globe" did not count for "Golden Globes"; "Christmastime" ignored; "peacetime" did not count for "Peace" (Y traded at 12c); "fare-free bus" counted for "Free Bus" (92c).
  - **Homographs and proper nouns:** "Quanta" (company) for "Quantum"; "Bank of America Securities" for "Security" (Intel, Y at 22c); "Euros his way" for "Euro".
  - **Source and stream:** Melania speech muted for 30 seconds, strikes said inside it, Kalshi settled No on a live-broadcast-only rule ($522k traded; Education 82c, Zoom 78c before). Bernie Sanders Greensboro rally (Feb 12 2026, $3.6M traded): everything resolved No because no approved outlet covered a closed event, although video shows the words; Kalshi later revised wording.
  - **"Who speaks" and event definitions:** Leavitt briefing that Trump held instead resolved all No; MrBeast "water" said by an unknown speaker resolved No.
  - **Prerecorded/extended cuts:** clips in the episode count for late night, extended YouTube-only content does not.
  - **Reversals:** Kalshi rescheduled then reversed an NBA postponed game to all No and refunded.
  - Kalshi side: precedent has "no apparent legal or contractual bearing" and decisions have been revised.
- Taker or maker: Sell YES (buy NO) on ambiguous strikes priced at 85-98c where the word is of the compound/plural/homograph type; conversely avoid YES at 90c+ when the form is uncertain. Payoffs are lumpy: 1-2% win per trade versus 100% loss on a surprise.
- Free data: rules_primary/rules_secondary text and result per strike in our catalog; transcript text to detect whether the exact form occurred.
- Test on Kalshi history: for strikes with transcript available, label "exact-form said" vs "variant said only" vs "not said"; compare actual resolution with price at T-0 (end of event). The key quantity is the share of "variant only" cases resolving Yes, and the price paid by the market for them. Also mine the 88k rules for phrases ("live broadcast", "approved sources") and compare outcomes.
- Rough size and capacity: tiny (a few events a month have an ambiguity), but potentially a few percent per ambiguous contract.
- Why it might be fake: resolutions are inconsistent (precedent does not bind), disputes are frequently decided at Kalshi's discretion and sometimes reversed after public pressure, so edge is not stable; transcript-form labelling is noisy; and the more attention these markets get, the more the crowd already adds "dispute discounts".

### 4. Horizon test of the existing base-rate / LLM models at T-7d and T-3d (taker, small)
- Mechanism / counterparty: The pilot says no edge at T-30m. NoLBERT says an edge exists at 168 h that shrinks to 0 by 1 h (+5.4c per contract after fees, selected rule). If it holds for Kalshi's non-earnings sub-types, a taker can trade the early quote.
- Taker or maker: taker (but spreads of 8c on early books kill it; works only as a limit order, so it merges with edge 1).
- Free data: our pilot code and Kalshi candles; transcripts.
- Test on Kalshi history: rerun the pilot design at T-7d, T-3d, T-1d for 589 earnings events (needs transcripts) and for Trump/Leavitt events from Factbase (listing times are often just days ahead).
- Rough size and capacity: +5c at best on a few hundred contracts per event.
- Why it might be fake: the one positive result is by authors who selected the rule and assumed quote fills; our pilot sees the same strikes as already well calibrated near the event.

### 5. Cross-venue rule arbitrage (Kalshi vs Polymarket international), mostly moot
- Mechanism: rules differ, producing real price gaps: Super Bowl LX Mahomes 68.5% Kalshi vs 79.5% Polymarket (Kalshi: designated commentators only; Polymarket: anyone on the broadcast). Not arbitrage, a rules difference.
- Taker or maker: either; Polymarket mention markets have taker fees and maker rebates (docs list Mentions among fee-enabled categories); makers pay nothing.
- Why it might be fake: sports mentions were pulled from Kalshi in August; Trump halted; remaining overlap is earnings calls (Polymarket also lists them), where rule differences are small. Our sports result (1c agreement) suggests little residual gap. Low priority.

## Red flags
- **Regulatory existence risk (the main one).** Contracts can disappear mid-strategy. Sports mentions are gone, Trump is stayed pending the CFTC, and the Sep 22 advisory says speech/appearance mentions are presumptively manipulable. Earnings-call mentions were not named but are the same product structure (Coinbase CEO read strikes). Expect heavier surveillance, position limits and possibly strike curation.
- **Manipulation and insiders.** Documented: teleprompter operator (sold mid-speech), shouted words, Coinbase CEO reading strikes, MrBeast employee, Santos. A resting quote is exactly what these people hit. Any maker strategy must pull quotes at the start of events.
- **Resolution ambiguity.** Plural/compound/homograph, live-feed-only audio, approved-source requirement, and Kalshi discretion with inconsistent precedent (see candidate 3). Settlement from video "primarily", transcripts second, differs across tickers.
- **Capacity.** Median earnings strike trades about 1.8k contracts total; typical Leavitt strike about 3k; thin forward-listed books. Even the best sub-type is too small for more than hundreds of dollars a month of gross maker income.
- **Small and shifting sample.** 2026 volume is concentrated in a few months and sub-types that no longer exist. History from Trump/sports may not transfer to earnings/press secretary.
- **Competition.** Specialists who stream live, and some professionals ("obvious edges have compressed"). I found no evidence of institutional market makers in mentions.
- **Source quality warning.** Many sources are vendor blogs with referral codes. Summaries of the SSRN paper and several news items came through a search/summariser tool, not the original; figures like Perez's penalty differ across outlets.

## Sources
- Pilot write-up: C:\Users\diego\Documents\Dev\PredictionMarkets\reports\Mentions log.md
- Kalshi API: https://api.elections.kalshi.com/trade-api/v2/series?category=Mentions ; markets?series_ticker=KXEARNINGSMENTIONNVDA / NKE / MU / KXSECPRESSMENTION / KXTRUMPMENTION (spot checks 2026-12-13)
- NPR, Feds probe mention markets (2026-08-13): https://www.npr.org/2026/08/13/nx-s1-5930689/cftc-probe-mention-markets-prediction-markets-kalshi
- Covers, federal review (2026-08-14): https://www.covers.com/industry/federal-investigators-reviewing-mention-markets-trump-aug-14-2026
- RotoWire, CFTC advisory (2026-09-23): https://www.rotowire.com/article/federal-regulators-issue-advisory-to-curb-mention-markets-on-prediction-market-platforms-136166
- CNBC (2026-11-17): https://www.cnbc.com/2026/11/17/kalshi-takes-down-trump-mention-markets.html
- Finance Magnates, CFTC freeze: https://www.financemagnates.com/fintech/cftc-freezes-kalshis-trump-mention-markets-over-suspected-false-certification/
- Al Jazeera (2026-11-17): https://www.aljazeera.com/economy/2026/11/17/kalshi-halts-trump-speech-bets-after-cftc-order
- Deadspin (2026-11-19): https://deadspin.com/prediction-markets/legal-news/select-kalshi-mention-markets-have-been-paused-indefinitely/
- CFTC order PDF: https://www.cftc.gov/filings/documents/2026/orgdcmkexorderinstproce261116.pdf (not read, binary)
- cdcgaming, mention volume plunges: https://cdcgaming.com/brief/mention-market-volume-plunges-as-cftc-halts-president-trump-contracts-on-kalshi/
- Fortune, insiders (2026-08-09): https://fortune.com/2026/08/09/kalshi-insider-trump-truth-social-prediction-markets-polymarket/
- Casino Beats, shouted words (2025-12-11): https://casinobeats.com/2025/12/11/donald-trump-speech-manipulated-kalshi-trader-ensure-winning-bets/
- Casino Beats, Melania (2026-01-22): https://casinobeats.com/2026/01/22/muted-melania-trump-causes-trouble-kalshi-mention-market-backers/
- Gambling911, Sanders Greensboro (2026-02-15): https://gambling911.com/node/79357
- Bloomberg Law, Coinbase stunt: https://news.bloomberglaw.com/crypto/coinbase-ceo-stunt-exposes-vulnerability-in-prediction-markets
- Bernard B., dispute bible (2026-01-27): https://bernardbulletin.substack.com/p/kalshi-mention-market-dispute-bible
- DeFiRate mention markets guide: https://defirate.com/prediction-markets/mention-markets/
- DeFiRate SOTU playbook (2026-02-24): https://defirate.com/news/trump-state-of-the-union-multi-million-dollar-mention-market-how-traders-are-playing-it/
- Covers SOTU: https://www.covers.com/politics/state-of-the-union-prediction-markets
- Awful Announcing, NFL announcer volume: https://awfulannouncing.com/nfl/kalshi-more-than-47-million-announcer-mention-markets.html
- River Markets summary of arXiv 2602.21229 "Forecasting Future Language: Context Design for Mention Markets": https://www.rivermarkets.com/research/forecasting-future-language.html ; https://arxiv.org/html/2602.21229v1
- NoLBERT-Mentions, arXiv 2611.41813: https://arxiv.org/html/2611.41813
- SSRN 7746178, Salience, Calibration, and Taker Returns in Kalshi's Mention Markets (abstract seen via search only, page 403): https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7746178
- pm-calibration: https://github.com/PDiTO/pm-calibration
- Edwin Dorsey, Unresolved: https://unresolved.substack.com/p/i-made-22-million-on-kalshi
- Kalshi market maker program: https://help.kalshi.com/en/articles/13823819 ; Susquehanna announcement: https://news.kalshi.com/p/liquid-prediction-markets-are-finally-here
- Polymarket fees docs: https://docs.polymarket.com/trading/fees
- NBER conference paper on informed flow and maker returns on Kalshi (not fetched, connection refused): https://conference.nber.org/conf_papers/f243677.pdf
