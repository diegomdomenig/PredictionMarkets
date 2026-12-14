# Referee report

**Paper:** "When the Answer Is Public: Forecasts, Running Totals and Settlement Rules in Prediction Markets That Settle on Public Data" (papers/public-settlement/paper.pdf, 26 pp., December 2026)

**Date of review:** 13 December 2026

**What I did:**
- Read the full PDF (rendered every page) and `paper.tex`, `NOTES.md` and `references.bib`.
- Read the code in `code/` (pipeline copies in `code/wx`, `code/nc`) and the logs and CSVs in `out/`.
- Recomputed several numbers from the parquet intermediates and raw `data/` files.
- Opened the arXiv, RePEc, Crossref, CFTC and Gizmodo pages, plus the two Kalshi CFTC filings (text extracted).
- Modified no author files.

---

## 1. Summary

The paper asks whether Kalshi and Polymarket prices use three kinds of public information about the settlement number:
- **Forecasts:** public model forecasts (the National Blend of Models, NBM; base rates; gasoline futures).
- **Running values:** the value as it accumulates (METAR maximum so far, post counts, executive orders signed, month-to-date company metric).
- **Settlement rules:** source, definition, version and deadline.

It covers about ten families, mostly in 2026. Its headline findings are:
1. No public-data model beats the market on out-of-sample log loss.
2. Taker rules built on public models lose money, and passive quotes are adversely selected.
3. The late-day "longshot" anomaly fails a holdout.
4. There are two tentative exceptions: a Truth Social post-count nowcast (+20.5% per dollar in the test period, decaying) and Rotten Tomatoes favourites (0 losses in 90 strikes).
5. An audit of 15,271 temperature settlements finds 14 value mismatches with the official climate report (CLI). The paper argues that the material risk lies in definitions, revisions, deadlines and exchange discretion.

The question is good and the setting is well chosen. The paper is unusually candid about small samples and null results, and most numbers reproduce from the code. However, I found:
- **Two coding errors that change reported results:** the preliminary-CLI event study and the after-finalization count.
- **One factual premise that the authors' own data contradict:** that trading stops at 23:59, which underlies the "post-close hour" result.
- **A materially mis-described maker simulation:** it is not quoting "at model fair value".
- **A mislabelled confidence bound** that reverses the Rotten Tomatoes inference.
- **A pre-registration claim that is overstated**, given that the plans were written the same day, by the same agent, with all test data already realised.
- **A look-ahead in the Carbon Arc calibration.**
- **A data-terms risk:** company-level Carbon Arc data and raw-exchange-derived files sit, not git-ignored, in a folder that the paper says is public.

## 2. Overall assessment

**Major revision.** The descriptive settlement audit and the broad "public forecasts are in the price" result are credible and useful. But several of the paper's distinctive claims rest on bugs or mis-descriptions:
- the preliminary-report event study;
- the post-close-hour wedge;
- "quotes at model fair value are picked off";
- the 11 post-finalization corrections and the "exchange discretion" reading;
- the Rotten Tomatoes inference.

The "pre-registered" label is used more strongly than the process supports. Once these are fixed the paper will be honest and publishable as a careful empirical note. The three-channel framework is a reasonable organising taxonomy, but it is not yet a theory with testable content of its own.

---

## 3. Major issues

### M1. The preliminary-CLI event study uses the wrong report for 22 of 102 events (bug)

**Where:**
- Section 5.2 "Discrete public signals"
- Figure 3A
- Table 3 panel (b)
- Table 11 (row "+2 min")
- Section 7 "30 preliminary-report trades in 102 events"
- Abstract and introduction: "the price has mostly moved before we can act on it"

**Evidence:**
- `code/wx/cli_partial_event.py` takes the **issuance time** from the 4 or 5 p.m. partial report (`part[0]`).
- It takes the **value** from the first timeline entry with status "preliminary" (`prel[0]`).
- On many station-days these are different reports. The first preliminary entry is a 7–8 a.m. morning partial, for example Austin 19 Oct 2026: value used 52°F, 4 p.m. report 80°F.
- I re-matched the entries by `reportId`. In 22 of the 102 high events (19 Austin, 3 Denver) the timeline entry is not the 4/5 p.m. report, and in 18 of them the value differs.

Results on the 80 correctly matched events:

| Statistic | Paper | 80 correct events |
|---|---|---|
| Realised frequency of the implied bracket | 0.84 [0.76, 0.90] | **80/80 = 1.00** |
| Mean mid of the implied bracket, −60 / 0 / +120 min | 0.80 / 0.83 / 0.83 | 0.94 / 0.98 / 0.99 |
| Buy at ask +2 min | +3.0¢ [+0.1, +8.1], n = 30 | **+8.8¢ [+2.2, +20.6], n = 12**, average ask 0.91 |
| Buy at ask +15 min | interval includes zero | +10.0¢ [+2.6, +22.7] |

- 18 of the paper's 30 "trades" are mis-matched brackets bought at 1¢ that lost.
- The corrected trade P&L is dominated by one fill at 27¢.

**Requested fix:**
- Link the value to the same report as the timestamp, and re-run Figure 3A, Table 3(b) and Tables 11 and 13 (the BH q-values).
- Report the result with and without the single outlier fill, and as a per-event median.
- Revise the narrative. The bracket implied by the preliminary report never failed in this sample. The interesting fact is the residual 2–6¢ discount on a near-certain bracket, which bears on capital lock-up and the Gebele–Matthes discount.
- Also check `wx_forensics.py`, which links values correctly via `reportId`, and any other script that indexes `timeline` by status rather than by `reportId`.

### M2. "Trading stops at 23:59" is false for 2026, so the post-close-hour result does not describe the contracts

**Where:**
- Section 2.2
- Introduction ("on 9.5% of summer days the settled low is set after the market has closed")
- Section 5.3 ("Definitions")
- Table 9 (post-close columns)
- Section 7 (Limitations)
- Appendix C (vi)

**Evidence:** `close_time` in local clock time on daylight-saving (DST) days, from `load_markets()`:

| Ladder | Year | Local close time on DST days |
|---|---|---|
| High | 2025 | 23:59 in every quarter |
| High | 2026 Q2–Q4 | 00:59 or 01:00 |
| Low (KXLOWT*) | 2026 (series exist only in 2026 in the data) | 01:00 (4,436 of 4,499 events; 00:00 for the other 63) |

- The KXHIGHNY one-minute candles show **229 trade-minutes between 00:00 and 01:00 local time** for events of 15–31 October 2026 (DST).
- So in 2026 the market trades through the end of the climate day.
- `close_time` can leak, but a uniform 01:00 local close is plainly a schedule, not an early close on a known outcome.
- The 9.5% figure is therefore a property of METAR observations. It does not describe the contracts that actually traded in 2026: no low ladders existed in 2025, and in 2025 the high post-close share is 0.09%.

**Requested fix:**
- Establish the scheduled close from the rulebook or contract terms (and its change date) instead of assuming 23:59.
- Restrict any post-close statistic to contract-days where trading actually closed before the climate day ended.
- If that sample is essentially empty for lows, drop the claim from the introduction and the policy discussion, or recast it as a historical design feature that Kalshi has since fixed. That would itself be a nice "rule channel" fact.
- The Limitations sentence ("we could not test...") is contradicted by the one-minute data above.

### M3. The maker simulation is model-free, yet the paper says quotes rest "at model fair value"

**Where:**
- Section 4.4
- Section 5.2 "Passive liquidity"
- Table 4 title and caption
- Table 11 ("passive quotes at fair value")
- Section 7 "Who loses"
- Abstract ("Passive quotes at model fair value lose to adverse selection")

**Evidence:**
- `make_all.py` runs `maker_sim.py --series ... --tag live6` without `--use-model`.
- The script then places both a bid at best bid + 1¢ and an offer at best ask − 1¢ on every bracket with a two-sided quote. No model probability enters.
- Each order rests until the **market close**, which can be up to 32 hours.

Two problems follow:
1. The test says nothing about a public model's fair value.
2. Leaving a non-cancelled order across the observation day mechanically guarantees adverse selection when the outcome is being revealed in public. A stale limit order is picked off even in a market that is inefficient with respect to the model. "Every city is negative" and q ≈ 10⁻¹⁴ in Table 11 thus test a trivially true null.

**Requested fix:**
- Either describe the test accurately (a model-free inside-the-spread quote, held to close), or run the `--use-model` variant that the paper describes.
- Add a realistic time-to-live (for example, cancel at the next decision time or after 60 minutes) and report P&L by time-to-live.
- Remove the stale-order test from the BH family, or replace it with the model-based, finite time-to-live version.

### M4. The Rotten Tomatoes "one-sided 95%" bound is a two-sided bound, which reverses the inference

**Where:**
- Abstract ("cannot reject zero edge")
- Introduction
- Section 5.2 "Rotten Tomatoes"
- Table 7
- Conclusion

**Evidence:**
- `rt_analysis.cp_upper()` uses `beta.ppf(1 - a/2, ...)` with a = 0.05. That is the 97.5% one-sided bound, the upper end of a two-sided 95% interval.
- For 0 misses in 90 strikes:
  - one-sided 95% upper bound = 1 − 0.05^(1/90) = **3.3%**, below the 3.7% break-even;
  - exact one-sided binomial p at the break-even miss rate = 0.963^90 ≈ **0.03**.
- Table 7's train and test rows are also 97.5% bounds (0.086 and 0.073). The one-sided 95% bounds are 0.070 and 0.059.

**Requested fix:**
- Correct the label or the computation, and state honestly that the strike-level test rejects zero edge at the one-sided 5% level under independence.
- Explain why this is still weak evidence:
  - the 90 strikes are clustered in 59 films, and the 1-day and 3-day snapshots overlap;
  - the 0.90–0.97 bucket, the 1–3-day window and the YES side are choices from a grid (`rt_rules.csv` shows many buckets);
  - Rotten Tomatoes is absent from the BH family in Table 11.
- Add the Rotten Tomatoes tail rule to the multiple-testing family, with a film-clustered or film-level exact test.

### M5. The after-finalization narrative and the "exchange discretion" conclusion are partly a counting bug and partly contradicted by the filed contract terms

**Where:**
- Section 5.3 "Freezes, deadlines and corrections"
- Introduction ("governance choice")
- Section 7 "Implications for exchanges and regulators"

**Evidence on the count:**
- `wx_forensics.log` reports "13 rows, 11 station-days" of after-final reports with a different high or low.
- In `out/wx_forensics_afterfinal_kalshi.csv`, KMSP 2026-10-28 has reported = final = 51 (three rows), and KSEA 2026-08-17 has reported = NaN.
- The true count of differing reports is **9 station-days**.

**Evidence on what the later reports are:**
- In 8 of those 9, the **IEM final CLI equals the TWC finalized value**, not the later "report". For example:
  - Atlanta: later report 78, IEM CLI 75;
  - Oklahoma City 20 August: later report 106, IEM CLI 107.
- So the later items are not, in general, "corrected reports" of the CLI. The paper's statement "the NWS sent corrected reports that differ from the finalized value on 11 station-days" is wrong on the count and probably on the nature of the reports.
- Miami 29 August (IEM 85 versus settled 90) is the only case where the IEM archive sides with the later report.

**Evidence on the filed terms:**
- Kalshi's 17 August 2026 Regulation 40.6 amendment (the `kalshi2026temperature` filing) states: *"Revisions to the Underlying made after Expiration will not be accounted for in determining the Expiration Value."*
- The Miami outcome therefore follows the written rule, not "exchange discretion". The San Diego case, where Kalshi used the NWS value instead of TWC's frozen deadline value, is the only discretionary-looking one in the sample.

**Requested fix:**
- Fix the filter (require `reported` non-null and `reported != final`).
- Describe what the post-final items are.
- Quote the filed revision rule and rewrite the governance and policy paragraph accordingly.

### M6. The settlement audit should be payoff-based and should not discard 575 events on a false description

**Where:** Section 5.3; Table 8; Discussion ("about one in a thousand").

**Evidence on the 575 dropped events:**
- `kalshi_vs_cli()` already restricts to `result ∈ {yes, no}`, so the 575 events "without settled value" are **settled**. Their `expiration_value` field is blank.
- They are concentrated in November 2025 to January 2026 (560 of 575), so this is an API field gap.
- The paper's "mostly unsettled or voided ladders" is incorrect.
- I checked the 573 of them with a CLI match: in **all 573** the YES bracket contains the CLI value.

**Evidence on payoff relevance:**
- Of the 14 value mismatches, **8 leave the CLI value inside the bracket that settled YES** and so are payoff-irrelevant.
- Only 6 events, out of 15,844 with a CLI match, have a payoff-relevant mismatch (0.04%).
- KXHIGHHOU-25JAN26 parses to a YES bracket of (−∞, ∞), which needs checking.

**Requested fix:**
- Report both a value-level and a bracket (payoff)-level audit over all 15,844 matched events.
- Correct the description of the 575.
- Recalibrate "rule risk ... about one in a thousand" and "for any single event this matters a great deal, because the brackets are 2°F wide". Most 1°F differences do not move the bracket.
- The text also omits the one 2°F case (KXHIGHTHOU-26DEC04) when listing magnitudes.

### M7. "Pre-registration" is overstated, and the stated verdict rule and primary tests deviate from the documents

**Where:** Sections 1, 4.2 and 4.5; Appendix C; abstract ("a pre-registered holdout fails").

**Evidence on timing:**
- Both pre-registration files (`research_notes/Deep dive/*/00_preregistration.md` and `preregistration.md`) are dated 13 December 2026, the same day as the analysis.
- They were committed in the same commit as the results (3cddb5e).
- All test-period outcomes already existed, and the families were selected by an earlier "alpha scan" of the same project.
- This is an internal analysis plan, not a time-stamped registration.

**Evidence on deviations:**
- **Verdict rule.** Appendix C says the weather verdict required a log-loss gain **and** a positive taker return. The weather plan says "**or**".
- **Primary weather tests.** The plan's decision times are D−1 16h, D 07h, 11h, 14h and 17h. Table 11's "observable" weather primary test is **D 18–23h**, which is not a pre-registered time. The pre-registered T5 (17h: +124.5% [−7.7, +298.4]) and T3 (11h: −8.8% [−17.2, −0.1]) are not in the family.
- **Polymarket filter.** Section 6 says the Polymarket import-delay filter was "fixed before scoring", but the plan's addendum is headed "written after the runs".

**Requested fix:**
- Call the documents "analysis plans written before running the backtests (not externally time-stamped)", and say so in the abstract.
- Make Table 11 follow the plan: include all pre-registered decision times or a pre-specified pooled statistic.
- Correct Appendix C's description of the verdict rule and the Section 6 wording on the filter.
- Make the documents and their git hashes part of the replication package.

### M8. The Carbon Arc model is calibrated with future months (look-ahead); the panel is tiny and its snapshots overlap

**Where:** Section 4.2; Section 5.2; Tables 10 and 11 (+14.9% [+2.1, +29.0], q = 0.073).

**Evidence:**
- `carbonarc_analysis.report()` calibrates bias and dispersion from `err[err.month != this month]`.
- For the August and October snapshots this includes errors from **later** months (September to November), whose settlements were not known at the snapshot time.
- The paper's "other months' errors" hides that this is not point-in-time.
- Two of the five snapshots (12 and 14 October) are two days apart, so the effective count is about 4 snapshots and 3 settlement months.

**Requested fix:**
- Use only months that settled before each snapshot (or say plainly that the test is cross-fitted, and drop it from the primary family).
- Cluster by settlement month or by snapshot, since events in a snapshot share the same calibration error.

### M9. Data-terms and redistribution risk in the replication folder

**Where:** the title-page footnote ("The code that reproduces every table and figure is in the repository linked below"); the Carbon Arc statements in Sections 2.3 and Appendix A.

**Evidence:** `.gitignore` does not cover `papers/public-settlement/out/`. That folder contains:
- `out/nc/carbonarc/mtd_long.parquet` (29,773 rows of company-level Carbon Arc series with entity names);
- `restatements.csv` (company-level);
- `bt_*.parquet` and `rt_snapshots.parquet` (exchange quote panels);
- `mentions_pilot.parquet`.

Committing the paper folder as is would redistribute exactly what the paper promises not to. Note too that `nc/carbonarc_analysis.py live` writes a company-level "live" sheet for forward paper-trading.

**Requested fix:**
- Git-ignore `papers/*/out/` (at least the parquet files and `out/nc/carbonarc/`) before any commit.
- Cite Carbon Arc's terms (URL and date) for the "restrict commercial use" statement.

### M10. Benchmarks, comparability and what "the market is better" means

**Comparability of the metric:**
- The forest plot's "common metric" (Δ log loss per strike) is not comparable across families. It depends on ladder granularity, base rates and which strikes are scored.
- The right-hand "strikes" in the forest plot are in fact **strike × decision-time observations** (for example 1,500 for Truth Social weekly against 417 strikes in Table 1; 1,305 against 529 for Carbon Arc).
- Report a scale-free skill score (for example 1 − LL_model/LL_market, or per-event multiclass log loss) and fix the labels.

**Selective scoring on the event day:**
- Only brackets with a two-sided quote and spread ≤ 20¢ are scored. On the event day this keeps about 3.4 of 6 brackets per event (Table 2: 1,254 brackets for 368 events at 11h).
- Hence the model's per-bracket log loss of 0.60–0.65 at 11–13h, which is worse than a uniform ladder (≈ 0.45).
- Disclose the conditioning and report full-ladder multiclass log loss.

**Weak observable benchmark:**
- The event-day METAR nowcast is a weak benchmark: in New York it matches the market in 2025 (Δ = −0.03 at 11h) and loses by +0.26 in 2026.
- "The market beats our free nowcast" is the honest statement (as the internal report says), not "the market is better than ... our nowcasts" in general.
- For gas, a public real-time national average (for example a crowd-sourced pump-price average) is an obvious omitted public benchmark. Without it the gas row says more about the benchmark than about efficiency.

**Disclosure of the weather test sample:**
- Five of the six "test" cities cover only 15 October to 12 December 2026 (Denver: 10 days in December).
- New York is sampled every second day.
- State this in Table 1 and Section 3.

### M11. Inference with few clusters

**Where:** Section 4.3; Tables 3 and 11.

**Evidence:**
- The paper cites Cameron, Gelbach and Miller (2008) for a pairs-cluster **percentile** bootstrap of a ratio. That paper shows such intervals under-cover with few clusters and recommends the wild cluster bootstrap-t.
- Several headline intervals rest on 10–30 clusters:
  - executive orders after week end: 10 events, q = 0.014;
  - Truth Social weekly: 25 events;
  - mentions: 10 events;
  - preliminary-report trades: 12–30 events.
- The p-values in Table 11 come from a symmetric normal approximation to percentile intervals that are often strongly asymmetric:
  - executive orders after week end: +4.37 with interval [+0.43, +6.22]. With the lower half-width, p ≈ 0.03 rather than 0.003;
  - preliminary-report trade: the interval excludes 0, yet p = 0.14.

**Requested fix:**
- Use bootstrap-t or wild-cluster p-values, or at least report the bootstrap share of draws ≤ 0.
- Flag every result based on 15 or fewer clusters.
- For weather, add a robustness run that clusters by **date**, since the six cities share a common day.

### M12. The "late-day longshot" holdout cannot support "disappears"; the pooled calibration points the other way

**Where:** Section 5.2; Conclusion ("an anomaly found in one sample of cities disappears in another").

**Evidence on power:**
- The holdout has 20 brackets (18 Austin, 2 Denver). If the true hit rate were the exploratory 9.5%, 0/20 has probability 0.14.
- The exact holdout interval [−6.7, +10.2]¢ contains the exploratory estimate.

**Evidence from the pooled late-day calibration** (`wx_market_calibration.csv`, 17–23h, test):

| Price bucket | Realised YES | Brackets |
|---|---|---|
| ≤ 3¢ | 8.4% | 83 |
| 3–7¢ | 13.3% | 75 |
| 93–97¢ | 86% | 90 |

- The taker returns at 17h and 18–23h are positive but imprecise.

**A hypothesis the authors should test, because it fits the paper's framework:**
- Late on the event day, traders may price the bracket containing the **hourly METAR maximum**, while the CLI uses the continuous sensor. The CLI high exceeds the hourly maximum on 51–69% of days.
- That would be a rule-channel (definition) mispricing.
- Condition the late-day calibration on whether CLI ≠ METAR maximum. Note that stale late-evening quotes are an alternative explanation.

**Requested fix:** Soften the conclusion to "underpowered holdout, no evidence either way", and run this test.

---

## 4. Further substantive points (moderate)

1. **Truth Social framing.** This is the best-handled part of the paper. I reproduced:
   - +20.5% per dollar (528 trades, 25 events, +10.5¢ per contract);
   - 17 of 25 events positive;
   - the halves, +38.5% and +8.4%.

   Leave-one-event-out returns range from 18.3% to 23.3%. The top three events contribute 39% of P&L, and excluding them gives +13.8%. Trades costing under 15¢ contribute 26% of P&L. Please also:
   - report capacity and depth at the touch, because hourly candles give no size;
   - say that the fee is computed per 100-contract order and divided by 100, which understates the fee for genuinely one-contract trades on cheap YES contracts. The YES side (+70%) is sensitive to this.
2. **Factbase point-in-time.** The posts file is a later snapshot. A 10- or 60-minute lag does not address backfill over hours or days, and "replies count if Factbase captures them". Use the forward logger to estimate the real Factbase ingestion-lag distribution, and report what share of window posts were captured more than one hour late.
3. **Mentions.** Section 4.2 introduces a Poisson-rate variant (R2), but only R1 is reported. The log shows that R2 earns +7.1% [−1.8, +15.3] at the 5¢ edge and +8.3% at 10¢.
   - Report both, and state which was primary in the plan.
   - Table 1 has 339 strikes, the text 337.
4. **Executive orders after week end.** Classifying this as the "rule channel" is debatable, since it is publication lag plus mismatches between the exchange's count and the Federal Register's. The model's 2.7% "wrong" strikes mean the Federal Register is not the operational settlement source; say what is.
5. **The CFTC advisory.** The paper says the Commission "may view such contracts as presumptively readily susceptible to manipulation". The press release I read says the advisory "reminds DCMs of their obligation ... to list only contracts that are not readily susceptible to manipulation" and cites a "heightened" risk. NOTES admits the letter itself was not opened. Quote the letter, or soften "presumptively".
6. **The CFTC order** covers the "Will <word> be said by Donald Trump after Issuance and before <date>?" series (TRUMPSAY) and the nicknames contract. It does not cover all "Trump mention contracts". The per-event KXTRUMPMENTION series used in the pilot are a different series. Make the text and the bib title exact.
7. **Polymarket fee** "modelled as 0.01 p(1−p)" has no source. Cite the fee schedule or label it an assumption.
8. **Cross-venue basis.**
   - The translation uses an unconditional 2025 gap distribution, so "each venue's own price is the better forecast" is partly a statement about a crude mapping.
   - Verify that the METAR definition used (tenths-of-a-degree group, rounded half up, routine reports) reproduces Polymarket's resolved brackets. Wunderground's displayed values may differ, and Polymarket's New York market uses LaGuardia, not Central Park. Report the reproduction rate.
9. **Grossman–Stiglitz.** "Predict exactly what we find" is an overclaim; "are consistent with" is enough.
10. **Abstract wording.**
    - "No public-data model beats the market" should read "...significantly", because the Truth Social point estimates favour the model at every horizon.
    - "Ten families": the reader has to infer which ten.
11. **Selection of families.** The families come from an earlier internal scan of ten categories that rated them as promising. Say so, list the categories that were scanned and dropped, and note that this selection affects the interpretation of the two positive results.
12. **Strategy disclosure.** No quoting offsets, sizing or series lists are published, which is good. However, the Truth Social nowcast is specified to the constant: 28-day hour profile, elapsed/(elapsed + 48h) blend, 3¢ edge, horizons, 97.3% keep rate. This is the one family with a positive result, in a live market. Under the brief ("describe the economics, not the recipe") consider coarsening it in the paper and keeping full detail in the code only. This is the authors' call, but it should be a deliberate one.

---

## 5. Minor issues

1. **Day-before Δ interval.** The text's +0.097 [+0.080, +0.115] for 378 events is a pooled figure. Table 2's rows have 373 events and different intervals. Say "pooled over 11h and 16h".
2. **"Do not survive the multiple-testing adjustment (Table 11)".** This is said of the 17h result, which is not in Table 11.
3. **Figure 2 caption.** "An overconfidence in favourites that does not survive the trading tests" — the 17h taker interval is [−8%, +298%], which is uninformative rather than contradicting. Rephrase.
4. **Figure 3A.** The legend overlaps the series and the zero line. The y-axis label "Price / frequency" should be "Mid of implied bracket".
5. **Figure 6C.** The log-scale y-axis extends to 10¹ for a share. Cap it at 1.
6. **Figure 4B.** The unit ("$ per contract-set") and "cumulative divided by five" are awkward. Use a second axis or plot the cumulative return per dollar.
7. **Figure 1.** The right-hand labels should say "strike-time observations". The y-label "Weather, event day 17–23h" (61 events) differs from the text's 17h-only figure (56 events).
8. **Bibliography note.** The `burgi2025makers` entry prints "The ifo landing page lists the year as 2026" in the reference list. Remove it.
9. **`kalshi2026temperature` title.** The filed title is "Regulation 40.6 Notification Regarding the Amendment of the 'Will the <maximum/minimum/average> temperature in <area> be ...' Contract". "GLOBALTEMPERATURE" is not in the document text I extracted.
10. **`gil2026kalshi` headline capitalisation** is "Teams Up With the Weather Co." Trivial.
11. **Bootstrap draws.** "4,000 draws" is stated in Section 4.3, but the Rotten Tomatoes Platt intervals use 300, the preliminary-report study 300, Truth Social 2,000/1,000 and gas 2,000/1,000. Harmonise, or state the counts per exhibit.
12. **Rotten Tomatoes 1h and 6h Platt slopes** (24.6 [11.9, 25.6]; 1.92 [1.42, 414.5]) show the slope is unstable near separation. That is fine since they are not reported, but do not draw on them later.
13. **Gas model** uses the residual sd as the scale of a t(5) distribution, which inflates the variance by 5/3. This strengthens the "market wins" result only trivially, but document it or rescale.
14. **Section 6 "Sample size"** claims none of the conclusions rests on one small sample alone. The "rule channel offers small, capital-intensive returns" conclusion rests on the 10-event executive-order test and the (buggy) preliminary-report test.
15. **Table 11 units.** It mixes "% per $" and "¢ per contract/order" in one BH family. That is acceptable, but say that the nulls are heterogeneous: positive edge versus two-sided.
16. **Settlement time.** "Settled 8 days after the event day" (KXHIGHTHOU-26DEC04): say whether this is a settlement delay or a data artefact.
17. **Weather maker fee.** "Kalshi charged no maker fee on these series" was checked in December 2026 only. Say whether it held throughout the sample.
18. **Section 2.3:** "Polymarket's weekly ladders ... settle on a post tracker named in the rules". Name the tracker (it is public).
19. **Typography.**
    - Several captions are very long (Tables 3, 4, 11); move definitions to the notes.
    - Table 12's note column wraps.
    - Section 8 has an empty half page before the appendix references; this is fine.

---

## 6. References: verification

Verified online during this review (title, authors, year and venue match the bib unless noted):

| Key | Source checked | Result |
|---|---|---|
| le2026decomposing | arXiv 2602.19520 | ✓ sole author N. A. Le; underconfidence in political markets ✓ |
| cardozo2026favorite | arXiv 2609.12878 | ✓; description (bias depends on grouping) ✓ |
| qiu2026timevarying | arXiv 2610.13593 | ✓; favourites overpriced in final 1–12h ✓ |
| gebele2026certainty | arXiv 2605.31431 | ✓ |
| foley2026nolbert | arXiv 2611.41813 | ✓ |
| kim2026forecasting | arXiv 2602.21229 | ✓ (12 authors match) |
| tsang2026anatomy | arXiv 2603.03136 | ✓ |
| akey2026wins | RePEc CEPR DP 21615 | ✓; profits to liquidity providers ✓ |
| burgi2025makers | RePEc CEPR DP 20631 | ✓ (2025; 300,000+ contracts ✓); CESifo number not separately checked |
| rabetti2026beating | Crossref 10.2139/ssrn.6649938 | ✓ |
| cabreraordonez2026salience | Crossref 10.2139/ssrn.7746178 | ✓; "YES premium not exploitable after fees" ✓ |
| cftc2026advisory | CFTC press release 9302-26 | Partly ✓: date and letter number ✓; letter title and the word "presumptively" not verifiable (see §4.5) |
| cftc2026order | CFTC PDF | ✓ text read; scope narrower than the paper says (see §4.6) |
| kalshi2026temperature | CFTC filing | ✓ 17 Aug 2026, hierarchy TWC → NWS → national service ✓; title differs; contains the "revisions after Expiration" clause (see M5) |
| kalshi2022fees | CFTC filing | ✓ "round up(0.07 × C × P × (1−P))"; resting orders not charged ✓ |
| gil2026kalshi | Gizmodo, 27 Aug 2026, Bruce Gil | ✓ "beginning August 14" |

**Classic references.** These match their standard bibliographic records as far as I know, and NOTES.md logs a DOI for each. I did not re-open them:
- wolfers2004, manski2006, snowberg2010, thaler1988, page2013, roll1984, chincarini2011;
- gurkaynak2007, croushore2001, aruoba2008, grossman1980, busse2002, croxson2014, glosten1985;
- gneiting2007, murphy1977, cameron2008, benjamini1995, tetlock2008, rothschild2016, berg2008;
- schlenker2019 and 2021, arrow2008.

The characterisation of Cameron, Gelbach and Miller (2008) is inapt (see M11).

**Literature gaps (please verify before citing):**
- Work on market reactions to data revisions and first releases, for the Carbon Arc restatement and preliminary-versus-final points; for example Gilbert (2011, JFE), "Information aggregation around macroeconomic announcements: Revisions matter".
- Temperature-futures pricing studies beyond Chincarini.
- Any 2026 work on Kalshi weather or settlement-oracle disputes (Polymarket and UMA).

---

## 7. Numbers checked

✓ means reproduced from code or outputs (and in places recomputed by me); ✗ means not reproduced or wrong.

**Settlement audit and timeline**
- ✓ 15,860 events; 575 without value; 16 without CLI; 15,271 matched; 14 mismatches; 12/9,560 NWS-era; 2/5,711 TWC-era (Table 8). ✗ The description of the 575 is wrong (M6).
- ✓ Timeline medians 17.6, 26.9, 32.0 and 32.2 h; 10th–90th percentile 16.5–20.7 h; lag 7.5 → 8.2 h.
- ✓ Preliminary versus final: n = 993; 93.2% equal; 6.6% higher; 4 p.m. 8.9%; 5 p.m. 2.0%; low revised down 18.3%.
- ✓ CLI–METAR gap 51–69%, means 0.56–0.94 (Table 9).
- ✓ Post-close shares 9.5%, 2.9%, 12.6%, 0.09% reproduce, but ✗ the premise is wrong (M2).
- ✓ San Diego 70 → 67; Oklahoma City frozen. ✗ "11 station-days" (actually 9; M5).

**Weather markets**
- ✓ Day-before Δ +0.097 [+0.080, +0.115]; taker 16h −10.8% [−17.6, −4.0]; blend 0.354 versus 0.370; Platt slope 1.15 [1.03, 1.33]; under 3¢ 0.7% versus 1.8%; late 93–97¢ settle YES 86%.
- ✓ Table 2 as a whole; train D−1 Δ +0.020 [−0.033, +0.073]; New York 11h +0.26 [+0.18, +0.34].
- ✓ NBM release slopes (Table 3a); basis +0.10¢ [−2.57, +2.69], 520 trades; late longshots explore +2.62¢ (42 brackets), holdout 0/20 −6.66¢.
- ✓ Maker sim 303 / 9,670 / −0.22 / −1.08 [−1.35, −0.82] / −1.00 / +0.54 reproduce. ✗ The description is wrong (M3).
- ✗ Preliminary CLI: 0.80 → 0.83, realised 0.84 [0.76, 0.90], +3.03¢ [+0.08, +8.10] on n = 30. The bug fix gives 1.00 and +8.8¢ on n = 12 (M1).

**Truth Social and Polymarket counts**
- ✓ Weekly test +20.5% [+7.7, +35.5], 528 trades, 25 events, +10.5¢, 17 events positive. Recomputed independently: +20.48%, bootstrap [+7.4, +35.4].
- ✓ Train +0.4%; halves +38.5% and +8.4%; daily +8.0%; 60-minute lag +21.4%; first signal +14.5%; 5¢/8¢ edges 26% and 32%; NO and YES sides 12.4% and 70.3%.
- ✓ Table 5 multiclass log losses; per-strike Δ −0.018 and −0.018.
- ✓ Polymarket Trump +4.3% and Δ +0.001; Musk −5.6% and Δ +0.010 [+0.004, +0.016].

**Other families**
- ✓ Gas: 0.077 versus 0.360, Δ +0.28 [+0.24, +0.33], −32%; implied-median MAE 0.35 → 0.11¢.
- ✓ Executive orders: Δ +0.22 [+0.08, +0.41], −5.8%; after week end +4.4% [+0.4, +6.2] on 29 trades / 10 events; Brier 0.001 versus 0.063.
- ✓ Carbon Arc: Δ +0.20 [+0.11, +0.30]; +14.9% [+2.1, +29.0] on 764 trades; restatement over 235 event-months: 77% up, 3% down, mean +3.7, median +1.2. ✗ Calibration is not point-in-time (M8).
- ✓ Mentions: Brier 0.149 versus 0.203, +0.054 [+0.030, +0.079]; never-said words 24¢ / 18% / 7%.
- ✓ Rotten Tomatoes Platt slopes 1.02, 1.64 [1.35, 2.34], 1.37 [1.12, 1.89]; 90 strikes / 59 films; +3.7¢. ✗ "One-sided 95% bound 4.0%" is a 97.5% bound; the one-sided 95% bound is 3.3%, below break-even (M4).

**Cross-family**
- ✓ BH q-values reproduce, given the paper's normal approximation (see M11 on its adequacy).
- ✓ The Table 1 event total is about 1,008, consistent with "about 1,000".
