# Referee report

**Paper:** "Who Is Paid to Wait? Makers, Takers and the Term Structure of Mispricing in Event Contracts" (working paper, December 2026, 26 pp.)
**Materials reviewed:** `paper.pdf` (all 26 pages, rendered and read), `paper.tex` + `sec_*.tex`, `references.bib`, `NOTES.md`, `code/*.py`, the generated `tables/*.tex`, the caches in `data/cache/`, and the project pre-registration (`research_notes/Deep dive/structure/00_preregistration.md`). I recomputed headline numbers from the cached quote panel (`quotes_A.parquet`), the trade tape (`pop.parquet`), the simulated orders (`sim_orders.parquet`) and `data/structure/universe.parquet`. I did not re-run any network step and did not modify any authors' file.

---

## 1. Summary of the paper

The paper studies Kalshi binary event contracts. It uses a stratified sample of 8,661 settled non-game markets (2,689 events, twelve categories, 2024–2026) with hourly quotes, plus 1.88 million taker-signed trades. It asks how calibration varies with horizon and who earns the mispricing. It makes five claims:

1. **Measurement.** `close_time` is rewritten on early close, and YES markets close early more often. Horizons measured from close therefore leak the outcome. The authors anchor instead on `expected_expiration_time` minus a series-level buffer (A).
2. **Term structure.** Slopes are about 1 up to three days and about 1.2 (compressed) at one week to one month. A positive "YES premium" of 2–3.5 points holds up to six months. The ~10-point premium at three months appears only in 2026.
3. **Who earns.** Taker strategies that buy at the ask lose. On the tape, makers earn +2.3% and takers −5.2%. Makers who hold 50–95¢ favourites earn +8% to +16%. Pre-game sports lines show the reverse pattern.
4. **Carry.** Kalshi pays interest on positions, so capital lock-up cannot explain the premium.
5. **Entry.** Simulated one-contract resting orders on the favourite side earn about +4.8% after adverse selection, but essentially only in 2026.

Secondary results cover new listings, ladder/bracket consistency (a null) and the Liquidity Incentive Program.

## 2. Overall assessment

The paper takes on an interesting, policy-relevant question with unusually transparent code. The close-time leakage point is valuable and, as far as I know, new in this literature. The authors are commendably candid that several effects are 2026-only, and the exhibit-to-script mapping makes refereeing feasible. Most numbers in the text reproduce exactly from the caches; see the ✓ list in Section 5.

However, I cannot recommend the paper in its current form. The **central "who is paid" claim is contradicted by the paper's own Table 7**. On the same tape, takers who end up holding favourites earn essentially the same returns as makers who do. The pattern is a price-level (favourite–longshot) effect, not a reward to liquidity provision.

Several further problems weaken other headline claims:

- **The period split** is defined by the outcome-dependent `close_time`, which is the same leak the paper criticises. Using it inflates the "2026-only" long-horizon premium.
- **The "YES / nothing-happens premium"** is largely a longshot and overround effect in multi-outcome events, measured at a mid that is biased near the price floor.
- **The "Sports futures" category** is mostly game-level props and NFL pre-packaged parlays. This contradicts the data description and the comparison with Le (2026).
- **The aggregate maker return** changes sign under event weighting and is concentrated in a handful of events.
- **One key reference** (Bürgi, Deng and Whelan) is mis-cited on exactly the point used to justify the historical fee treatment.

None of these is fatal to a revised paper. The data and code are good enough to fix all of them. But the framing (title, abstract, contribution 3) has to change.

**Recommendation: major revision.**

---

## 3. Major issues

### M1. Takers holding favourites earn what makers holding favourites earn: the "who is paid" result is about the price level, not the maker role

**Location.** Abstract ("Takers cannot capture this … Liquidity providers can"); Intro contribution (3); Section 5.4; Discussion "Who is paid"; Conclusion; and the title.

**Evidence.** Table 7's own last column gives the taker return by *maker* band. Re-indexing the same tape by the price of the contract each side ends up *holding* (my recomputation from `pop.parquet`, contract-weighted, event-bootstrap CI):

| Holding price | Maker holding it | Taker holding it |
|---|---|---|
| 50–70¢ | +15.5% | +0.1% [−12.3, +11.2] |
| 70–85¢ | +15.2% | **+14.8% [+11.6, +17.2]** |
| 85–95¢ | +7.8% | **+6.4% [+4.7, +7.7]** |
| 95¢+ | +1.8% | +1.3% [+0.9, +1.6] |

Takers who buy 70–95¢ favourites earn high single to double-digit returns in **both** periods (70–85¢: +10.9% in 2024–25, +16.2% in 2026). This is the mirror of the large taker losses in the cheap bands.

In sports (s6 log) the same holds in reverse:

- Takers who buy the 30–50¢ underdog (maker band 50–70) earn **+3.5%**.
- Takers who buy the 50–70¢ favourite (maker band 30–50) lose **−8.6%**.

The role matters at the margin: maker returns are higher in the 50–70¢ and cheap bands, and higher under event weighting (70–85¢: maker +6.9% versus taker +3.7%). But it is second-order relative to which side is held.

**Why the paper misses this.** Its taker evidence (Table 6) is a mechanical "buy at the ask at t = A − h" strategy. That is not the population of takers. Actual takers choose when to trade, and some are informed or trade after news.

**Requested fix.**

1. Report the tape returns by (holding price band × role) and by (holding price band × role × period).
2. Decompose the maker return into a price-level component (the return of any holder at that price) and a role component (spread/fee capture at the same price).
3. Reconcile the stylised taker result (Table 6) with the actual taker returns (Table 7), for example by trade timing relative to quote changes or news.
4. Rewrite the abstract, contribution 3, the "Who is paid" paragraph and possibly the title. The defensible statement is roughly: "whoever ends up long the favourite (outside sports) earns; makers earn somewhat more than takers at the same price, mostly through the spread."

### M2. The training/test split uses the outcome-dependent `close_time`, which is the paper's own leak

**Location.** `common.load_sample` (`split = close_time < 2026-01-01`); the universe and top-up eligibility (`topup.py draw`: `close_time < "2026-01-01"`); `design_weights`; Table 1. It affects every by-period exhibit (Table 3 last columns, Fig. 2, Table 12, Fig. 7, the abstract's bold sentence).

**Evidence.**

- 38 sampled markets (18 events) are assigned to 2024–25 although their ex-ante scheduled end A is in 2026. They are 63% YES, against 28% in the training sample overall. These are "by date" markets that resolved YES early.
- In the other direction, NO-resolved twins run into 2026 and land in "test".
- This mechanically lowers the training YES premium and raises the test premium, which is exactly the headline contrast.

Re-computing the three-month calibration on the cached panel:

| Split definition | 2024–25 premium | 2026 premium |
|---|---|---|
| By `close_time` (paper) | −2.3 [−7.2, +2.7] | +10.2 [+5.8, +13.9] |
| By scheduled end A | −0.4 [−4.6, +3.8] | +8.0 [+3.4, +12.1] |
| By quote date t | +1.0 [−2.6, +4.4] | +10.0 [+4.6, +16.3], 62 events |

- At six months, the quote-date split **reverses** the pattern: 2024–25 +4.3, 2026 −5.1 (22 events).
- At one month, the A-split moves the training premium from +1.4 to +2.7.

The 2026 three-month effect survives. The size of the period gap and the clean "absent in 2024–25" narrative do not.

**Requested fix.**

- Define the period by decision time t for quote-based exhibits and by trade time for tape exhibits. Alternatively use the ex-ante A, which the paper itself advocates.
- Re-draw the top-up eligibility on the same ex-ante basis.
- Report how the conclusions change.
- In the text, acknowledge that the earlier split used `close_time`.

### M3. The 2026 concentration is broader than the abstract admits, and the unconditional level claims are not supported

**Location.** Abstract ("overprice YES by about 2–3.5 points at horizons up to six months"); Intro ("The level is off at every horizon"); Section 5.2 ("YES is overpriced at every horizon"); Conclusion ("too high for YES at every horizon").

**Evidence.** From `calib_split.csv`, the 2024–25 YES premium has a confidence interval that includes zero at every horizon from 3 days on: 3d +1.5, 1w +2.1, 2w −0.3, 1m +1.4, 3m −2.3, 6m +1.2, 12m −0.4. In the pooled Table 3, the interval includes zero at 3m, 6m and 12m (and at 2w the lower bound is 0.0). So the medium-horizon level effect beyond a few days is also driven mainly by 2026. The abstract's bold caveat mentions only the long-horizon premium and the simulated edge.

Similarly, the "compression present in both periods" claim rests on point estimates. Per period, the 2024–25 slope intervals at 1w ([1.00, 1.41]) and 2w ([0.98, 1.36]) touch or include one, as does the 2026 interval at 1m ([0.95, 1.36]).

**Requested fix.**

- State in the abstract that the YES premium is robust in both periods only at horizons of about a day or less. Beyond that it is a 2026 (or pooled) result.
- Replace "at every horizon" with what the intervals support.
- Add a formal test of equality across periods (a bootstrap of the difference) rather than eyeballing overlapping intervals.

### M4. The "YES / nothing happens" premium is mostly a longshot and overround effect at a biased mid

**Location.** Equation (3) and its interpretation (Section 4.2: "YES is almost always 'the event happens'"); Sections 5.2 and 5.4; the Discussion.

**Evidence.**

- **The premium is not about single-question markets.** Only **3%** of calibration quotes come from single-market events (universe market count per event equal to 1). The rest come from ladders, brackets and multi-candidate events, where YES on a given strike or bracket is not "the event happens" in any behavioural sense.
- **It is concentrated on the cheap side.** At one week the premium is +4.1 [2.4, 5.7] for quotes with mid < 0.5, against +1.4 [−1.7, 5.0] for mid ≥ 0.5. The mean mid is about 0.33.
- **It is an overround at the mid.** In mutually exclusive brackets, mean(m − Y) > 0 is equivalent to the mids summing to more than 1. The paper's own bracket test reports median ask sums of 1.25 and bid sums of 0.96, so mid sums are about 1.10. A mid between a 1¢ bid and a 5¢ ask overstates a near-zero probability mechanically.
- **The filter does not remove it.** The spread ≤ 10¢ robustness row reduces the short-horizon premium (2.7 → 1.8 at 1h, 2.6 → 1.4 at 1d) but cannot address the floor asymmetry.
- **The intercept is the cleaner measure.** The paper's own logistic intercept a, the level effect at m = 0.5, is negative and significant at 1h–1m. It is not emphasised.

**Requested fix.**

1. Report π separately for (i) single-question binary events, (ii) threshold ladders and (iii) mutually exclusive brackets, with within-event normalisation of mids for brackets.
2. Report a "YES = the event happens" premium only where that mapping is checked (for example by a classified subset).
3. Use the intercept, or the premium at fixed price bands, as the primary level measure.
4. Show robustness to a microprice, last-trade or bid-based probability near the price floor.
5. Re-word "nothing happens premium" unless it survives (1)–(4).

### M5. The "Sports futures" category is mostly game-level props and NFL parlays, contrary to the data description

**Location.** Section 3, Stage 1 ("sports futures … Sports game lines are excluded … Combination series are excluded"); Section 5.2 ("our sports futures are season-long futures rather than game lines"); Tables 4, 9 and 17; Discussion ("Sports as a mirror").

**Evidence.** Of the 904 sampled Sports-futures markets:

- **70%** have a scheduled life under 10 days, and 58% are `one_off`.
- The largest series are KXNFLPREPACKSGP (same-game parlays), KXNFLPREPACK, KXNFLPREPACK2ML/3ML (pre-packaged multi-leg combinations), KXBUNDESLIGATOTAL, NFL quarter spreads and totals (KXNFL2QSPREAD, …), individual soccer games (KXSERIECGAME, KXISRNLGAME, KXCZEFNLGAME, …), Ryder Cup matches and WTA matches.

On the tape:

- NFL pre-pack series carry 24% of Sports-futures contracts and **51%** of its maker P&L, at a +9.2% return.
- **The three largest maker-P&L events in the entire tape** are NFL pre-packs: KXNFLPREPACK3ML-25DEC25…, KXNFLPREPACK-3-25NOV27…, KXNFLPREPACKSGP-25DEC25….
- Sports futures account for 35% of all maker P&L.

So (i) "combination series excluded" is not true in substance, and (ii) the contrast with Le (2026) ("season-long futures rather than game lines") is factually wrong. (iii) The "sports is the mirror image" narrative is muddied: game-level sports props and parlays in the main sample show the *non-sports* pattern, with makers earning +4.3%, the highest of any category.

**Requested fix.**

- Restrict "Sports futures" to genuinely season-long markets (e.g. annual frequency or life over 30 days). Move game-level props and quarter lines to the sports-games analysis, and drop or separately report the parlays and pre-packs.
- Re-run Tables 1, 4, 7, 9 and 17 and the headline tape numbers.
- Correct the text.

### M6. The aggregate maker return is fragile: it changes sign under event weighting and is concentrated in a few events

**Location.** Abstract and Intro ("makers as a group earn +2.3%"); Section 5.4.

**Evidence.**

- Table 7's own "All" row has an event-weighted maker return of **−2.9% [−4.6, −1.2]**. The text never mentions it, although it reports event-weighted numbers for individual bands and claims they "address the concern of Cardozo and Rivero-Wildemauwe".
- The median event return is +1.3%.
- The top 10 events (2024 presidential markets, three Fed decisions, NFL pre-packs, NYC mayor) account for **41%** of total maker P&L.
- The 95¢+ band carries 64% of maker dollar cost.
- Elections and Economics together carry 52% of dollar cost.

**Requested fix.**

- Report the event-weighted aggregate in the abstract or intro next to +2.3%, or drop the aggregate.
- Add leave-top-k-events-out and leave-one-category-out sensitivities.
- State plainly that the contract-weighted aggregate describes a few very large events.

### M7. The pre-registration is overstated, deviations are undisclosed, and "every pre-registered cell" is not reported

**Location.** Section 3 ("Following the pre-registration written before the outcome data were examined"); Section 4.4 ("We report every pre-registered cell").

**Evidence.**

- **Timing.** The plan (`research_notes/Deep dive/structure/00_preregistration.md`) is dated the same day as the analysis. It was first committed in the same commit as the results (3cddb5e). It is an internal analysis plan, not a time-stamped public pre-registration.
- **Undisclosed deviations:**
  - The pre-registered anchor is E. The paper's primary anchor A = E − β_s is a later change.
  - The 2024–25 top-up was decided after the deep-dive results were known; `topup.py` says the reason is that "every train/test comparison is lopsided".
  - The pre-registered out-of-sample Brier/log-loss benchmark (fit on train, score on test) is not reported.
  - The pre-registered Test-4 cells (trade size, hour of day, weekend, volume tercile) are not reported.
  - The trade cap is 10k in the plan and 5k in the paper.
- **The test sample is not fresh.** The 2026 "test" sample is the original sample whose results had already been examined in `reports/Deep dive - Horizon and maker structure.md`. Nothing is estimated on "training" data, so "train/test" here is simply a period split.

**Requested fix.**

- Describe the plan accurately ("an internal analysis plan written before the …").
- Add a short table of deviations.
- Report the missing pre-specified cells, at least in an appendix.
- Rename the periods (e.g. "2024–25" and "2026") instead of "training/test".

### M8. Sampling design and weights do not support population statements

**Location.** Section 3 (Stages 1–3, Weights); `s2_calibration.design_weights`; Table 5 ("Universe design weights").

**Evidence.**

- **The universe is not the population.** High-frequency series are truncated to their most recent ~4,000 markets. The universe pull stopped after about 30 series per category. Only 32,287 of 518,578 universe markets closed before 2026.
- **Sampling fractions differ by period by a factor of about 20.** 955 of 3,692 eligible 2024–25 events are sampled (26%), against 1,752 of 148,634 in 2026 (1.2%). The unweighted pooled estimates therefore weight 2024–25 far more heavily than Kalshi activity does, with weights fixed by the design rather than by any estimand.
- **The "design weights" are not inverse inclusion probabilities.** Events were drawn with probability increasing in life (Efraimidis–Spirakis, w = 1 + ln(1 + life)), with per-series caps and category round-robin. The weights use only (eligible events / sampled events) per series × period, so they ignore the life-weighting that the design deliberately introduced. They are also relative to a truncated universe.

**Requested fix.**

- State the estimand explicitly. A defensible one is "a typical market in the large series of each category, equally weighted across sampled events".
- Present per-period estimates as primary instead of pooling.
- Compute approximate inclusion probabilities that include the size-biased draw, or drop the "universe design weights" label.
- Temper population language such as "Kalshi prices carry …".

### M9. The leakage evidence is weaker and differently attributed than claimed; the buffer β_s is not "essentially constant"

**Location.** Intro contribution (1) ("this leakage inflates near-close calibration slopes; … 1.29 instead of 1.15"); Section 5.1.

**Evidence.**

- **The pooled slope difference is not driven by the leaky categories.** In the four categories where YES markets close early more often, the 1h slope moves only from 1.19 [0.97, 1.51] to 1.27 [1.05, 1.61], and the 6h slope is identical (1.13 versus 1.13). The pooled difference (1.15 → 1.29) is therefore driven by categories where *both* outcomes close early (Mentions, Elections). That is a horizon-definition effect, not outcome leakage.
- **The comparisons are not paired.** The A and close samples differ (251 versus 308 events at 1h), and no confidence interval is reported for the difference.
- **The premium evidence is stronger.** In the leaky categories at 1w the premium falls from 5.0 to 0.4. This should be the headline.
- **The "second check" is false.** The claim that "for NO-resolved markets … E minus close is essentially constant within a series" is not computed anywhere in the code. In the universe, 122 of 469 series have a 90th-percentile absolute deviation of E − close from the series median above 24 hours, and series medians range from about −7,000 h to 85,000 h. For a quarter of series, A is a noisy anchor.
- **The within-event check is weak where it matters.** The "99.6% share the same E" check is informative only for ladders and brackets. The leaky "by date" categories are where it matters least.

**Requested fix.**

- Use a paired bootstrap of the difference (A versus close) on a common set of markets.
- Lead with the premium effect.
- Correct the attribution of the pooled 1h slope difference.
- Report the dispersion of the buffer, and show robustness that drops series with dispersed E − close (or uses E directly for them).
- Remove or substantiate the "essentially constant" claim.

### M10. The carry argument does not cover the 2024–25 comparison, and Page and Clemen are mischaracterised

**Location.** Section 2 "Interest on positions"; Section 5.3 "Carry"; Intro contribution (3); Discussion item 4.

**Evidence.**

- **Half the long-horizon training quotes predate interest on positions.** Kalshi began paying interest on positions on 10 October 2024. In the 2024–25 sample, **45% of 3m, 51% of 6m and 54% of 12m quotes** were taken before that date. These are exactly the cells where the 2024–25 premium is absent, so carry is not neutralised for the period comparison.
- **Page and Clemen's own evidence is relevant and omitted.** P&C (2013, p. ~510) note that Intrade *did* pay interest on balances over $20,000 and that the long-horizon bias persisted anyway. They suggest subjective discount rates above bank rates, such as a preference for gambling.
- **The paper overstates P&C's position.** It says they "attribute much of the bias to the time value of locked-up funds". Their claim is narrower: once discounting is considered, the miscalibration is exploitable only at low discount rates. The 15–25% figure is correctly quoted.

**Requested fix.**

- Split the 2024–25 long-horizon results at 10 October 2024, or acknowledge the confound.
- Cite the Intrade interest observation as prior evidence.
- Correct the characterisation of P&C.

### M11. Bürgi, Deng and Whelan (2026) are mis-cited on the numbers and on maker fees

**Location.** Intro, Related literature ("returns of −9.6% for makers versus −31.5% for takers (after taker fees; makers paid no fees then)"); Section 2 footnote ("BDW report that Kalshi did not charge makers before April 2025"); `NOTES.md` reference log.

**Evidence.** In the cited CESifo WP 12122 (version January 2026, which I opened):

- The reported averages are **Makers −11.99%, Takers −31.46%**. I could not find −9.6% anywhere in the text.
- The paper states "**Takers pay the same fees as Makers on each trade**" and models a commission on both sides.

Neither "makers paid no fees" nor "Kalshi did not charge makers before April 2025" appears. April 2025 appears only as the sample end and in a CPI example. The −9.6% figure may come from the September 2025 UCD version, but the bib entry cites the January 2026 CESifo version.

This matters because the footnote is the only justification for applying current maker fees to 2024–25 trades, and for the claim that this "slightly understates" training-period maker returns.

**Requested fix.**

- Quote the cited version correctly, or cite the version that contains the numbers.
- Document Kalshi's maker-fee history from a primary source (fee-schedule changes or the API's series fee-change history).
- Re-run the tape and simulation with maker fees set to zero before the documented introduction date (at minimum as a bound).

### M12. Simulation design: stale quotes set the limit price, marketability is unchecked, and tail risk is under-measured

**Location.** Section 4.3 "Simulated resting orders"; `s5_simulation.build`; Tables 11, 12 and 17; Figure 7.

**Evidence.**

- **Stale quotes.** For h ≥ 1d, the limit price is bid + 1¢ from the last hourly candle, which can be up to 24 hours old. In the panel, roughly 10% of quotes at 1d–3m are more than about 10–14 hours old.
  - If the market moved down in the meantime, the "resting bid" may sit at or above the current ask. In reality it would execute immediately as a taker, paying the taker fee and with no maker selection. The code instead treats the next qualifying trade as a maker fill.
  - If the market moved up, the order is stale-low and fills only on reversal.
- **No marketability check.** The code does not check the order against the book at t. Candles at t are available.
- **Pessimistic above optimistic.** The pessimistic fill return exceeds the optimistic one at 1w and 3m (Table 11). That is unusual and is not discussed.
- **Tail risk.** The 95¢+ result (+2.4% [1.7, 2.8]) rests on 2 losses in 495 fills. An event bootstrap cannot measure tail risk with two loss events, and the interval is therefore misleadingly tight for what the text calls a short-volatility payoff.

**Requested fix.**

- Require quote age ≤ 1–2 hours for order placement, or re-validate against the candle covering t.
- Drop or reclassify orders that would be marketable.
- Explain the pessimistic-above-optimistic pattern.
- For the 95¢+ band, report a loss-rate interval (e.g. an exact binomial upper bound on the miss rate) and the break-even miss rate, instead of only a bootstrap interval for the return.

---

## 4. Minor issues

1. **Inconsistent spread ranges.** The Discussion says spreads at horizons of a week or more "average about 4.5–7.5 cents", but Table 6 gives 7.9¢ at 1w. The Intro says "5–10 cents"; Section 5.3 says "about 5–10".
2. **"Large and precisely estimated in 2026"** (Section 5.2) describes a 3m premium with interval [5.8, 13.9] on 113 events. Soften.
3. **Sports mirror per period.** The 50–70¢ maker loss has an interval that includes zero in *each* period (2025 [−14.1, +2.5]; 2026 [−12.5, +0.6]), and the 2026 30–50¢ lower bound is 0.0. The text ("Makers long the 50–70 cent favourite lose −5.2% and −5.9%") should say so. The pooled 50–70¢ result is significant.
4. **Politics and sports futures "not compressed at any horizon"** (Section 5.2) conflicts with Figure 4, which marks Sports futures at 1h as 1.23* (significant). Specify that the statement refers to the binned Table 4.
5. **Near-separation cells.** Cells such as Sci/Tech ">3*" at 1h and 6h are flagged significant. Bootstrap replicates with non-finite fits are silently dropped (`calib`: `ok = np.isfinite(...)`), which biases the CIs in small cells. Report the number of dropped replicates, or use Firth / penalised logit.
6. **Table 8 needs a caveat.** The YES-side loss beyond 3 months (−13.7%) has interval [−49.6, +1.9], which includes zero; say so.
7. **Newly listed markets (Table 13).** The +1h cell has a mean spread of 37¢. The mid of a nearly empty book is not a probability, so the slope of 0.81 ("overconfident") and the 7.4-point premium may be artefacts. Add a spread filter (e.g. ≤ 10¢) and report how many markets survive.
8. **LIP.**
   - (a) The help page says payouts are scaled by the share of non-excluded snapshots, so "scheduled" is not "paid". "About 6.4 million dollars went to 'new event' programmes" should read "was scheduled for".
   - (b) The code computes `lipPaidShare` (91%) but does not use it. Report it.
   - (c) Confirm whether `period_reward` is a per-period total or a daily amount. The help page describes "daily rewards from $1 to $1,000 per market", and periods last up to 31 days.
   - (d) The May 2026 bar in Figure 8 is a partial month: the pull stopped at the page boundary before 2026-06-01, and the first start date is 2026-05-28. Say so in the caption. The Intro's "between May and December 2026" invites misreading as a full history.
9. **Table 6.** The last column header "At ask" lacks "(%)". The "Days" column (2 days at h = 1h) reflects settlement lag; say so. Annualised returns use `settlement_ts`, which is outcome-dependent (YES markets settle early). Use the scheduled A or E instead.
10. **Markouts** use an as-of join without a staleness filter on the later mid. Add one, or report the share of stale markouts.
11. **"Following a design we first used for sports markets"** (Section 4.3) refers to unpublished project work. Cite it or rephrase.
12. **Figure 2(a).** The y-axis is stretched to 3.0 by the 12m training interval, which flattens the informative 0.8–1.4 region. Clip with an arrow or use a broken axis.
13. **Figure 4.** Explain in the caption that per-horizon cells (Fig. 4) and binned cells (Table 4) differ, for example Elections ≤6h at 1.36† versus 1h at 1.41*. Readers will otherwise see contradictions.
14. **Table 7.** "Excl. truncated tapes" has no CI, and the "–" in the All row is ambiguous.
15. **Le (2026) comparison.** Le measures trade-price calibration by trade time to close. The paper calibrates quote mids at fixed horizons. Note the difference in objects as well as anchors. Le's "Sports" domain is dominated by game lines, which makes M5 more pertinent.
16. **Composition check.** The top-up could not add 2024–25 Elections, Crypto or Other events. A composition-matched comparison would help. I checked that excluding Economics leaves the 3m gap in place (2024–25 −2.5 versus 2026 +8.7), which supports the authors. Include such a check.
17. **Fee coding.** `mfee` is set whenever `fee_type` contains "maker". Confirm that `quadratic_with_combo_maker_fees` should use the same coefficient.
18. **Truncated-tape robustness.** Truncated tapes cover only the latest trades, so the horizon composition of the tape is biased toward near-expiry trades. The robustness column exists for Table 7. Add it for Tables 8 and 16.
19. **Unused bib entry.** `KalshiFees2026` is in the .bib but never cited. Harmless with natbib, but either cite the fee page for the formula or remove it.
20. **Title and keywords.** Given M1, "Who Is Paid to Wait?" invites the answer "makers", which the evidence does not support as stated. Consider reframing.
21. **Typesetting.** The typography is clean overall. No overfull boxes are visible. Tables 7 and 9 are dense but legible, and the side-by-side Table 14 / Figure 8 block works. Figures use a consistent colour-blind-safe palette and are readable in grayscale, though the Fig. 1(c) and Fig. 2 legends sit close to the data.
22. **Strategy disclosure.** The paper does not publish a full playbook, but it comes close in places:
    - The exact quoting offset ("bid plus one cent"),
    - the resting duration "min(h/2, 7 days)",
    - the horizon window "one week to three months", and
    - Table 17 per-category returns (e.g. Commodities 1w +28.6%, Mentions 1w +15.9%, Politics 3m +11.2%)

    together amount to a fairly specific recipe. The brief explicitly excludes "exact quoting offsets". I suggest describing the order rule generically ("improves the touch by one tick where possible") and keeping Table 17 at coarser aggregation (e.g. pooled horizons, or only the count of positive cells). Alternatively, drop it; it is explicitly descriptive and multiple-testing-prone, as its own note concedes.

---

## 5. Numbers checked

### Verified (✓): recomputed from code, caches or data, matching the paper

| Number in paper | Source | Status |
|---|---|---|
| 8,661 markets, 2,689 events, 955 / 1,752 events by period | `load_sample()` | ✓ |
| Universe 518,578 markets, 153,976 events, 482 series | `universe.parquet` | ✓ |
| Early close Politics 35% vs 6%, Entertainment 27% vs 9%, Sci/Tech 20% vs 5% | `tab_earlyclose.tex` / s1 | ✓ |
| Pooled slope 1h 1.15 vs close-anchor 1.29; 1w 1.20 [1.08, 1.35] | `calib_pooled.csv`, `calib_close.csv` | ✓ |
| Leaky categories: 1h slope 1.19→1.27; premium 1d 1.9 vs −0.1, 1w 5.0 vs 0.4 | `calib_leak_A/C.csv` | ✓ |
| 3m premium 3.3 [−0.1, 6.4]; 2026 ≈ 10, 2024–25 ≈ −2.3 (by close split) | `calib_split.csv`, re-bootstrapped | ✓ (but see M2) |
| 11 of 42 category cells significant, all > 1 | `tab_calib_cat.tex` | ✓ |
| Robustness ranges "1.07–1.40" at 1w–1m; "up to ~0.2" shift for design weights | `tab_calib_robust.tex` | ✓ |
| Taker: favourite at mid +1.6 to +3.2 (≤1m); NO at mid 2.7–5.2; favourite at ask −0.5 to −4.3; 6 of 10 below zero | `tab_taker.tex` | ✓ |
| NO at mid 1m +5.2% (61% annualised), 3m +4.6% (19%) | `num_taker.tex` | ✓ |
| Tape: 1.88M trades, 548M contracts, 4,211 markets, 2,003 events; maker +2.3%, taker −5.2%; by period +2.5 / +2.1, −4.6 / −6.8 | recomputed from `pop.parquet` | ✓ |
| Maker bands 50–70 +15.5, 70–85 +15.2, 85–95 +7.8, 95+ +1.8, <5 −81.3, 5–15 −72.8 | recomputed | ✓ |
| Maker-NO / maker-YES by horizon (+4.7 / +6.1; −3.4 / −13.7) | `tab_pop_side.tex` | ✓ |
| 12 of 12 categories positive, 8 with intervals excluding zero; markouts Mentions −4.8, Commodities +4.0 | `tab_pop_cat.tex` | ✓ |
| Sports: 19,432 games, 9.12bn contracts; 30–50 +11.9 / +6.7; 50–70 −5.2 / −5.9; overall +1.6 / +0.4 | `s6_sports.log`; units checked (count in 1/100 contracts in both archives) | ✓ |
| Simulation favourite 1w +4.8 [1.5, 8.3], all-orders +7.4, unfilled 8–21%; 1d +1.4; 6,585 orders | recomputed from `sim_orders.parquet` | ✓ |
| Split: 1w +1.6 (2024–25) vs +9.3 (2026); ratios one-sixth, under half, four-fifths; rule met in 3 of 8 | `tab_sim_split.tex`, arithmetic | ✓ |
| 95¢+: 804 orders, 495 fills, 2 losses, about 36 wins per loss, +2.4 [1.7, 2.8] | `num_sim.tex` | ✓ |
| LIP total $28.0M, 381,866 programmes; Economics / Entertainment / Financials top 3 | `tab_lip.tex` | ✓ (definition caveat, minor 8) |
| Page and Clemen: Intrade data; 15–25% discount rates cancel gains | P&C (2013) full text | ✓ |
| Le (2026): close-time anchor; politics 1.5–1.8 beyond 6h; sports 1.74 beyond a month | arXiv HTML v2, Table 4 | ✓ |
| Becker (2026): 72.1M trades to 25 Nov 2025; maker +1.12%; sign change in 2024 | jbecker.dev page | ✓ |

### Not reproduced or contradicted (✗)

| Claim | Problem |
|---|---|
| "for NO-resolved markets, E minus close is essentially constant within a series" (Section 5.1) | Not computed in code. False for 122 of 469 series (M9). |
| BDW "−9.6% for makers versus −31.5% for takers … makers paid no fees then"; "BDW report that Kalshi did not charge makers before April 2025" | Cited version says Makers −11.99%, Takers −31.46%; "Takers pay the same fees as Makers" (M11). |
| "our sports futures are season-long futures rather than game lines"; "Combination series are excluded" | 70% of sampled sports-futures markets live under 10 days; NFL pre-pack parlays included (M5). |
| "We report every pre-registered cell" | OOS Brier benchmark and Test-4 cells (size, hour, weekend, volume tercile) not reported (M7). |
| "Politics and sports futures are not compressed at any horizon" | Fig. 4 shows Sports futures 1h = 1.23* (minor 4). |
| "Takers cannot capture this" (as a statement about takers) | Contradicted by Table 7's taker column (M1). |
| "this leakage inflates near-close calibration slopes" (pooled 1.15 → 1.29 used as evidence) | The effect in the leaky categories is small and not significant; the pooled gap comes from non-leaky categories (M9). |
| "The draw was made before any outcome was examined" (top-up) | True for top-up outcomes, but the decision to top up followed examination of the original sample's outcomes (M7). |

## 6. Reference check

| Key | Status |
|---|---|
| BurgiDengWhelan2026 | **Exists** (CESifo WP 12122; title and authors correct; Sept 2025 original, Jan 2026 version). **Mischaracterised** on maker/taker numbers and maker fees (M11). "Ten days before close" and "through April 2025" are correct. |
| Becker2026 | Exists (blog note, 18 Jan 2026). Numbers correct. |
| Le2026 | Exists (arXiv 2602.19520; v2 4 Aug 2026; single author Nam Anh Le). Close-time anchor and slope values correctly characterised. |
| GebeleMatthes2026 | Exists (arXiv 2605.31431, 29 May 2026). "Yield-bearing collateral flattens the term structure" is correct. The abstract is about Polymarket and does not mention Kalshi; "note that Kalshi's yield-bearing collateral flattens …" slightly over-attributes. Say "yield-bearing collateral". |
| CardozoRivero2026 | Exists (arXiv 2609.12878, 11 Sep 2026). Event-level aggregation and "absent in sports" correctly characterised. |
| PageClemen2013 | Exists (EJ 123(568): 491–513). Intrade and 15–25% correct. "Attribute much of the bias to time value" is overstated (M10). |
| Whelan2024 | Exists (Economica 91(361): 188–209). Correct. |
| KalshiInterest2024 | Exists (10 Oct 2024, 4.05%, cash and open positions). Correct. |
| KalshiAPY2026 | Exists (3.50% APY; positions valued at last traded price; US users). Correct. |
| KalshiLIP2026 | Exists. The description of the scoring rule is correct, except that the reference price is defined by cumulative depth (one-fifth of target size from the best bid), which the paper's summary glosses. The 1 Jan 2027 end date is correct. Payout scaling by non-excluded snapshots is not mentioned (minor 8). |
| SnowbergWolfers2010, WolfersZitzewitz2004, ThalerZiemba1988, GlostenMilgrom1985, Manski2006, Moskowitz2021, MalinovaPark2015, FoucaultKadanKandel2013, RothschildSethi2016, OttavianiSorensen2008 | Bibliographic details match the standard records (journal, volume, pages, DOI). Not re-opened page by page; I found no inconsistencies. |
| KalshiAPIdocs2026 | Generic documentation link; acceptable. |

**Literature coverage.** The paper should discuss:

- Page and Clemen's interest-paying-Intrade observation (M10).
- Classic evidence that the favourite–longshot bias is a property of the *price held* and not of the trader's role. For example, Snowberg and Wolfers' misperception account implies that every holder at a given price earns the same.
- Work on limit-order versus market-order returns in retail settings, which BDW themselves discuss (e.g. Barber et al. on passive versus aggressive orders).

Given M1, the paper should engage more directly with BDW's maker/taker model. In that model, makers' profits arise from optimism and fees, and it already predicts distinct favourite–longshot patterns for makers and takers.

## 7. What would make this a strong paper

- Keep the close-time leakage contribution, made rigorous with paired inference and a correct buffer (M9).
- Re-centre the maker/taker analysis on a clean decomposition into price-level and role components (M1).
- Define periods ex ante (M2) and state plainly which effects are 2026-only (M3).
- Separate binary "will X happen" markets from ladders and brackets when interpreting the level effect (M4).
- Clean up the sports-futures category (M5).
- Correct the BDW and Page–Clemen characterisations (M10, M11).

With these changes, the paper's honest core would still be publishable as a careful descriptive study: horizon-specific calibration on a carry-neutral venue, with an outcome-independent anchor.
