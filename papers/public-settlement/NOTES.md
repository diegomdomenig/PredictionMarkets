# Paper 3 (public-settlement): reproduction notes

Paper: `paper.tex` → `paper.pdf` (32 pages, after the referee revision). Title: *When the Answer Is Public: Forecasts, Running Totals and
Settlement Rules in Prediction Markets That Settle on Public Data*.

## How to reproduce

From the repository root, with the project venv:

```
.venv/Scripts/python papers/public-settlement/code/make_all.py            # full pipeline, then tables/figures
.venv/Scripts/python papers/public-settlement/code/make_all.py --paper    # only table/figure scripts (~40 s)
.venv/Scripts/python papers/public-settlement/code/make_all.py --compile  # also tectonic
tools/tectonic/tectonic.exe -X compile papers/public-settlement/paper.tex
```

- `make_all.py` runs one process at a time and writes each step's log to `out/<step>.log`. No step uses the
  network. The download sub-commands of the copied pipeline (`nc/gas_backtest.py candles`,
  `nc/rt_calibration.py meta|prices`, `nc/carbonarc_analysis.py prices`, `nc/carbonarc_logger.py` without
  `--parse`) are never called. The company-level `live` sheet of `carbonarc_analysis.py` was removed.
- `papers/public-settlement/.gitignore` excludes `out/`, parquet/feather/pickle files, caches, raw data, page
  renders (PNG) and LaTeX build files, so no company-level Carbon Arc series and no exchange quote panel can be
  committed. Tables and figures contain aggregates only.
- Raw inputs are read from `data/` (weather: `data/weather`; counts/indices: `data/nowcast/*`; mentions:
  `data/mentions`, `data/kalshi/mentions`). Nothing in `data/` is modified. Derived files go to `out/`, `out/wx/`
  and `out/nc/` (including `out/nc/carbonarc/`).
- `code/wx/*` and `code/nc/*` are copies of `models/weather/*` and `models/nowcast/*`. The originals are untouched.
  Edits in the copies:
  - `sys.path` points to the repo root;
  - derived outputs are redirected to `out/wx` (`common.OW`) and `out/nc` (`onc.ONC`);
  - `late_calib.py --tag` was added;
  - the Factbase posts file is truncated at `FACTBASE_CUTOFF` = 2026-12-13 12:00 UTC (`nc/onc.py`), because a
    forward logger keeps appending to it;
  - `rt_calibration.report()` measures horizons from `expected_expiration_time`, not `close_time`.
- `code/mentions_pilot.py` is a copy of `models/mentions/run.py`, with output written to `out/`.
- Environment: Python 3.12 venv. Extra package: PyMuPDF (only for `code/render.py`, the page-to-PNG check).

## Table / figure → script map

| Item | File | Script |
|---|---|---|
| Fig 1 (forest, all families) | figures/fig_forest.pdf | cross_family.py (reads out/wx_market_pooled.csv, out/nc_summary.csv) |
| Tab 1 (samples) | tables/samples.tex | samples.py |
| Tab 2 (weather model vs market) | tables/wx_model_vs_market.tex | wx_market.py (needs wx/compare_market.py --all-hours) |
| Fig 2 (weather calibration) | figures/fig_wx_calibration.pdf | wx_market.py |
| Tab 3 (NBM lag, prelim CLI, basis, late longshots) | tables/wx_lag.tex | wx_micro.py (needs wx/update_lag, cli_partial_event, basis_market, late_calib) |
| Tab 4 (maker sim, 3 rules × 3 times to live) | tables/wx_maker.tex | wx_micro.py (needs wx/maker_sim.py --tag live6, with no flag, `--use-model` and `--fair`) |
| Fig 3 (prelim CLI path, basis) | figures/fig_wx_prelim_basis.pdf | wx_micro.py |
| Tab 5, 6 (Truth Social) | tables/ts_logloss.tex, ts_taker.tex | ts_analysis.py (needs nc/kalshi_counts.py runs) |
| Fig 4 (Truth Social) | figures/fig_ts.pdf | ts_analysis.py |
| Fig 5 (RT calibration) | figures/fig_rt.pdf | rt_analysis.py (needs nc/rt_calibration.py report) |
| Tab 7 (RT tails) | tables/rt_tails.tex | rt_analysis.py |
| Tab 8 (settled vs CLI) | tables/wx_settle_vs_cli.tex | wx_forensics.py |
| Fig 6 (settlement mechanics) | figures/fig_wx_settlement.pdf | wx_forensics.py |
| Tab 9 (CLI–METAR gap, post-close hour) | tables/wx_gap.tex | wx_forensics.py (needs wx/basis.py) |
| Fig 7 (gas, EO, Carbon Arc) | figures/fig_nowcast.pdf | nowcast_misc.py |
| Tab 10 (nowcast families) | tables/nc_summary.tex | nowcast_misc.py |
| Tab 11 (primary tests, BH q) | tables/primary_tests.tex | primary_tests.py |
| Tab 12 (mismatch list, payoff column) | tables/wx_mismatches.tex | wx_forensics.py |
| Tab 13 (full-ladder score) | tables/wx_full_ladder.tex | wx_market.py (needs out/wx/compare_pre_all_ladder.parquet from wx/compare_market.py --all-hours) |
| Tab 14 (DST close schedule) | tables/wx_closes.tex | wx_forensics.py |

Table 11 reads the event-level P&L sums `out/ev_*.csv`, written by wx_market.py (`ev_wx_taker_*`,
`ev_wx_dll_*`), wx_micro.py (`ev_maker_fair_close`, `ev_basis_5c`, `ev_late_holdout`, `ev_prelim_cli_2min`),
ts_analysis.py (`ev_ts_*`), rt_analysis.py (`ev_rt_favourites`) and nowcast_misc.py (all count/index/KPI families),
so primary_tests.py must run last among the analysis scripts (make_all orders it so).

Numbers quoted only in the text come from these CSVs/logs:
- `out/wx_forensics_*.csv` and `wx_forensics.log`: timeline, prelim vs final, frozen and after-final cases,
  settlement lag.
- `out/wx_market_blend.csv`: the blend.
- `out/wx_market_by_city_group.csv`: the New York-only robustness check.
- `out/wx_micro_*.csv`: prelim path and offered share.
- `out/ts_halves.csv`: the Truth Social test-period halves.
- `out/nc_gas_median.csv`: gas implied-median error by hour.
- `out/nc_eo_post.csv`: EO after week end.
- `out/nc_carbonarc_restate.csv`: Carbon Arc restatement, aggregate only.
- `out/mentions_pilot.log`: mention buckets.
- `out/wx_basis_rev.log`: reverse basis.
- `out/nc_carbonarc.log`: implied median vs MTD by category-snapshot, and the one-sided-quote taker result
  (+10.9%).
- `out/nc_eo.log`: FR reproduces 97.3% of strikes.
- `out/nc_ts_weekly.log`: deletion keep rate 0.973 (no longer quoted in the paper).
- `out/wx_market_full_ladder.csv`, `out/wx_market_by_time.csv` (date-clustered CIs `lo_date`/`hi_date`, skill).
- `out/wx_micro_late_metar.csv` (METAR-vs-CLI late-day test), `out/wx_micro_prelim_robust.csv`,
  `out/wx_micro_poly_reproduction.csv` (Polymarket bracket reproduction), `out/wx_micro_maker_fair_by_city.csv`.
- `out/wx_forensics_afterfinal_kalshi.csv`, `out/wx_forensics_close_schedule.csv`,
  `out/wx_forensics_postclose_contracts.csv`, `out/wx_forensics_summary.csv` (payoff audit fields `pay_*`,
  `blank_*`, `late_*`, `early_close_*`).
- `out/ts_robust.csv` (leave-one-out, top-3, cheap-trade share, 1-lot fee, sign-flip p).
- `out/rt_grid.csv` (22-cell grid the favourite bucket was chosen from), `out/rt_tails.csv` (exact p by strike and
  film).
- `out/nc_carbonarc.log` (point in time) and `out/nc_carbonarc_xfit.log` (cross-fitted); `out/nc_summary.csv`
  (`ret_by_snapshot`).

## Reference verification log

Checked 2026-12-13 by a literature-verification subagent, using Crossref, IDEAS/RePEc, arXiv, CFTC, ifo/CESifo
and Kalshi API pages. SSRN, NBER, JSTOR and Columbia pages returned 403; for those, the Crossref DOI records were
used. Every entry in `references.bib` is listed below, with corrections relative to the internal notes.

| Key | Verified via | Note |
|---|---|---|
| wolfers2004prediction | doi:10.1257/0895330041371321 | |
| manski2006interpreting | doi:10.1016/j.econlet.2006.01.004 | |
| snowberg2010explaining | doi:10.1086/655844 | |
| thaler1988anomalies | doi:10.1257/jep.2.2.161 | |
| page2013prediction | doi:10.1111/j.1468-0297.2012.02561.x | EJ 2013 (online 2012) |
| roll1984orange | https://authors.library.caltech.edu/95137/ | AER 74(5), no DOI |
| chincarini2011chills | doi:10.1002/fut.20463 | JFM 2011 (online 2010) |
| gurkaynak2007macroeconomic | doi:10.7551/mitpress/7523.003.0004 | NBER ISOM 2005, published 2007, pp. 11–50; also NBER WP 11929 |
| croushore2001realtime | doi:10.1016/S0304-4076(01)00072-0 | |
| aruoba2008data | doi:10.1111/j.1538-4616.2008.00115.x | |
| grossman1980impossibility | RePEc aea:aecrev:v:70:y:1980:i:3:p:393-408 | no DOI |
| fama1970efficient | doi:10.1111/j.1540-6261.1970.tb00518.x | |
| busse2002market | doi:10.1016/S0304-405X(02)00148-4 | |
| croxson2014information | doi:10.1111/ecoj.12033 | |
| glosten1985bid | doi:10.1016/0304-405X(85)90044-3 | |
| gneiting2007strictly | doi:10.1198/016214506000001437 | |
| murphy1977reliability | doi:10.2307/2346866 | |
| gneiting2005calibrated | doi:10.1175/MWR2904.1 | in bib, not cited |
| diebold1995comparing | doi:10.1080/07350015.1995.10524599 | in bib, not cited |
| cameron2008bootstrap | doi:10.1162/rest.90.3.414 | |
| benjamini1995controlling | doi:10.1111/j.2517-6161.1995.tb02031.x | |
| tetlock2008liquidity | doi:10.2139/ssrn.929916 | unpublished SSRN WP |
| rothschild2016trading | doi:10.5750/jpm.v10i1.1179 | |
| berg2008results | doi:10.1016/S1574-0722(07)00080-7 | |
| schlenker2019market | doi:10.3386/w25554 | WP title is "Market Expectations About Climate Change" (corrected) |
| schlenker2021market | doi:10.1016/j.jfineco.2020.08.019 | |
| arrow2008promise | doi:10.1126/science.1157679 | |
| burgi2025makers | https://www.ifo.de/DocDL/cesifo1_wp12122.pdf ; ideas.repec.org/p/cpr/ceprdp/20631.html | CESifo WP 12122 (2025); CEPR DP 20631 |
| le2026decomposing | https://arxiv.org/abs/2602.19520 | |
| cardozo2026favorite | https://arxiv.org/abs/2609.12878 | |
| qiu2026timevarying | https://arxiv.org/abs/2610.13593 | |
| gebele2026certainty | https://arxiv.org/abs/2605.31431 | |
| foley2026nolbert | https://arxiv.org/abs/2611.41813 | title corrected to "NoLBERT Calls It: …" |
| kim2026forecasting | https://arxiv.org/abs/2602.21229 | |
| akey2026wins | https://ideas.repec.org/p/cpr/ceprdp/21615.html | title/authors filled in |
| rabetti2026beating | doi:10.2139/ssrn.6649938 | via Crossref (SSRN 403) |
| cabreraordonez2026salience | doi:10.2139/ssrn.7746178 | via Crossref (SSRN 403) |
| tsang2026anatomy | https://arxiv.org/abs/2603.03136 | |
| cftc2026advisory | https://www.cftc.gov/csl/26-27/download | Staff Letter 26-27, 22 Sep 2026. Revision: the letter text was read; quoted verbatim: "DMO staff may view Mention Markets as presumptively readily susceptible to manipulation and accordingly expect a heightened showing". The paper attributes this to staff, not the Commission. |
| cftc2026release | https://www.cftc.gov/pressroom/pressreleases/9302-26 | Added in revision. Quoted: "heightened risk of manipulation because their settlement turns on the discrete conduct of a person". |
| cftc2026order | https://www.cftc.gov/filings/documents/2026/orgdcmkexorderinstproce261116.pdf | PDF text read: covers "the 'What nicknames will Trump say before 2027?' contract and the TRUMPSAY contract series"; stays the listing; answer due 11 Dec 2026. PDF metadata date 13 Nov 2026 (filename 16 Nov); the paper says "November 2026". Bib title made exact. |
| kalshi2026temperature | https://www.cftc.gov/filings/orgrules/rules08172617953.pdf | Title corrected to the filed one ("CFTC Regulation 40.6 Notification Regarding the Amendment of the 'Will the <maximum/minimum/average> temperature in <area> be …' Contract"). Quoted verbatim in revision: "Revisions to the Underlying made after Expiration will not be accounted for in determining the Expiration Value"; "Only the first official non-preliminary report published by the Source Agencies that includes the relevant data will be used for resolution"; Last Trading Time "one minute prior to the final time in <time period>". Hierarchy TWC → NWS → national service. |
| polymarket2026fees | https://docs.polymarket.com/trading/fees | Added in revision. fee = C × feeRate × p(1−p); 2026 Musk/Trump post-count events carry rate 0.01 (taker only); a Sep 2025 Musk event had fees disabled, so applying 0.01 to 2025 events is conservative. |
| gilbert2011information | doi:10.1016/j.jfineco.2011.02.013 | Added in revision. JFE 101(1):114–131. |
| kalshi2022fees | https://cftc.gov/filings/orgrules/rule091222kexdcm003.pdf | taker fee = round up(0.07 C P (1−P)) |
| gil2026kalshi | https://gizmodo.com/kalshi-teams-up-with-the-weather-co-on-markets-that-are-nearly-impossible-to-insider-trade-2000803871 | 27 Aug 2026, "starting Aug. 14". Capitalisation "Teams Up With" per the referee. |

Also checked in revision:
- Polymarket post-count resolution source: the "Post Counter" at xtracker.polymarket.com (named in the paper).
- Carbon Arc terms of service (https://www.carbonarc.ai/terms-of-service): NOT FOUND in machine-readable form
  (JavaScript-rendered page; no clause text retrievable). The paper no longer says "per Carbon Arc's terms"; it says
  we treat the data as subject to the terms and report aggregates only.
- Kalshi series fee history (`/series/fee_changes`): no entry for any KXHIGH*/KXLOW* series, so no maker fee applied
  at any time in the sample (referee minor 17).

Facts checked against primary pages:
- KXHIGHNY settlement source is The Weather Company.
- KXTRUTHSOCIAL settlement source is Roll Call Factbase; its rules say that Truths, ReTruths and Quote Truths
  count, replies count if captured, and posts deleted as of 12:00 AM ET do not count.
- Fee type for KXHIGHNY and KXTRUTHSOCIAL is `quadratic`, multiplier 1, so there is no maker fee. Checked at
  https://api.elections.kalshi.com/trade-api/v2/series/KXHIGHNY and /series/KXTRUTHSOCIAL on 2026-12-13.

Not used because not primary-verified: the maker coefficient 0.0175. It is only corroborated by secondary
sources, since the fee-schedule PDF returned HTTP 429. The paper says only that the series studied carried no
maker fee. One copied script still assumes 0.0175 for Truth Social: the maker simulation in
`kalshi_counts.py`. That simulation is not reported in the paper.

## Discrepancies versus the internal reports (reports/Deep dive - *.md)

The paper uses the recomputed numbers throughout.

- **Weather model vs market.**
  - Test sample: 378 events in 6 cities, including the New York hourly 2026 sample and the 1-minute live tier.
    The report had 223 events.
  - Day-before Δ: +0.097 per bracket (report: similar sign and size).
  - Late (17h+) windows: 49–56 events, insignificant.
- **Preliminary-CLI event study.**
  - Revision (referee M1): the value is now linked to its own issuance by `reportId`. The first draft matched
    the value of one report to the timestamp of another in 22 of 102 events.
  - Now 102 high events, realised 101/102; mean mid 0.936 (−60 min), 0.975 (0), 0.979 (+120); median 0.995.
  - Trade at +2 min after NWS issuance: n=21, +3.32¢ [−5.50, +12.84]; median +1.86¢; without the largest fill
    (bought at 27¢, +71.6¢) −0.09¢ [−6.67, +3.68]; exact binomial p 0.97. +15 min: n=15, +6.49¢ [+1.89, +14.34].
  - The first draft had n=30, +3.03¢ [+0.08, +8.10]; the internal report had 77 events and 12 trades at +8.8¢.
    The referee's re-run (n=12, +8.8¢ on 80 events) dropped the re-matched events; we keep them with the correct
    matching.
  - Time zero is NWS issuance; TWC receipt is a median 7.2 min later.
- **Maker simulation.**
  - 6 cities (adds AUS, DEN): 302–303 events. Model-free rule: 9,670 orders, pessimistic −1.08¢ [−1.35, −0.82].
  - Revision (referee M3): the planned fair-value rule (H-W4, `--fair`): 9,254 orders, fill 63%, −1.36¢
    [−2.13, −0.50] to close; model-side rule (`--use-model`): −1.69¢ [−3.16, −0.05]. Times to live 15/60 min added.
- **Late-longshot holdout.**
  - Contains AUS (18) and DEN (2) brackets: 0 hits, −6.66¢.
  - The pre-registered holdout also named PHIL and the KXHIGHT* cities. Their candles were not available.
  - The event bootstrap is degenerate with 0 hits, so the paper reports an exact Clopper–Pearson interval
    [−6.66, +10.18]. Exact two-sided binomial p = 0.50 in the revised Table 11 (the first draft printed 0.63). P(0/20 | 9.5%) = 0.135.
- **Truth Social.**
  - Weekly split: 16 train / 28 test events (25 test events with trades, 26 with full ladders for log loss).
  - The taker return is the event-sum ratio (Σ P&L / Σ cost), not the mean of per-trade returns.
  - New in the paper: the test-period halves, first half +38.5% [+17.6, +59.9] and second half +8.4%
    [−4.9, +24.4].
- **Polymarket Musk.**
  - Half-spread 0.5¢ as in the pre-registration: −5.6% [−11.6, +0.7].
  - A first re-implementation with 1.5¢ gave −8.5%. It was corrected to match the original script.
- **Company metrics (Carbon Arc).**
  - Revision (referee M8): the main specification is now point in time (drift/dispersion from errors measured at
    earlier snapshots in months already settled; the 3 Sep snapshot is dropped): Δ +1.068 [+0.80, +1.36], taker
    −24.9% [−38.2, −12.0], 754 trades / 52 events, a loss at each of four snapshots.
  - The cross-fitted version (the plan and the internal report): 1,305 strikes, +14.9% [+2.1, +29.0]; with bid = 0
    admitted +10.9% [−2.8, +25.0]. Reported only as a comparison.
- **Executive orders.**
  - The paper requires bid > 0. Post-week: 191 strikes vs 493 in the original log; in-week: 210 vs 211.
  - Taker numbers are unchanged (+4.4% on 29 trades; −5.8%).
  - Mean |mid − outcome| by day changes slightly: 2.2¢ on day 7 vs 2.3¢.
- **Gas.**
  - The ladder-implied median error by hour was recomputed: 0.35¢ (9h), 0.21¢ (13h), 0.12¢ (18h), 0.11¢ (22h).
    The report had 0.35/0.21/0.13/0.11.
- **Rotten Tomatoes.**
  - Horizons are measured from `expected_expiration_time`; 6 of 249 listed events have `close_time` ≠ scheduled
    end.
  - Platt slopes and tail counts are as in the summary.
- **Mentions pilot.** Reproduced exactly: Brier 0.2026 vs 0.1489, difference +0.054 [+0.030, +0.079].
- **Settlement audit.**
  - 14 value mismatches in 15,271 matched events (unchanged).
  - Revision (referee M6): payoff audit over 15,844 settled events with a CLI match, including 573 of the 575
    blank-value events (all consistent): 7 payoff mismatches (0.044%; NWS 5/10,127, TWC 2/5,717). The referee
    counted 6; the difference is KXHIGHHOU-25JAN26, whose strike type is missing in the API and is now inferred.
  - Revision (referee M5): after-finalization items counted once per station-day with a reported value that
    differs from the final: 13 flagged rows → 9 station-days (first draft: 11). IEM equals the TWC finalized value
    in 7 of 9 (referee: 8; LAX-26OCT22 has IEM = the later value). Kalshi equals finalized in 8; LAX-26OCT22 has a
    blank value but settled YES on the 70–71 bracket, i.e. on the later 71.
  - KXHIGHMIA-26AUG29: settled 30 Aug 12:00 at 90; the 85 item appeared 1 Sep, after settlement (consistent with
    the filed rule).
  - KXHIGHTHOU-26DEC04: settlement timestamp 8 days after the event day (a settlement delay in the API, not a
    parsing artefact).
- **DST close schedule (referee M2).** From market `close_time` (7 stations): highs closed 23:59 local through the
  17 Mar 2026 events; lows 00:00 for 8–17 Mar 2026; from 18 Mar 2026 00:59 (highs to 13 Aug) or 01:00. The events
  API field `strike_date` still shows 23:59 EDT until 13 Aug 2026; we use market `close_time`, which hourly and
  one-minute candle volume after midnight from March 2026 supports (222 trade-minutes 00:00–00:59 in 17 KXHIGHNY
  events, 15–31 Oct 2026; the referee counted 229 with 00:00–01:00 inclusive). The referee placed the change in
  2026 Q2; the market close times put it at the 18 Mar 2026 events.
- **Rotten Tomatoes bound (referee M4).** One-sided 95% upper bound corrected to 3.27% (was 4.0%, a 97.5% bound);
  exact p 0.033 by strike, 0.108 by film; test period 0.14 / 0.28.

## Open issues and limitations

1. Weather training prices cover New York only (2025); the other cities have 2026 test data only, and five of the
   six cities only from 15 October (Denver 10 days). New York alone gives the same sign at every decision time.
2. The adaptive NBM bias correction often had a higher 2026 MAE than the raw NBM (`out/wx_nbm_model.log`). The
   forecastable benchmark is therefore weak, but the market also beats the raw NBM.
3. The IEM CLI archive may contain corrections issued after Kalshi settled, so some payoff mismatches may be
   corrections the filed rule tells the exchange to ignore.
4. Factbase ingestion lag: the forward logger (`data/nowcast/truth/factbase_posts.parquet`) only started on
   13 Dec 2026 23:43 UTC, so the lag distribution the referee asked for (moderate point 2) cannot be estimated yet.
5. Carbon Arc terms of service could not be retrieved (JS-rendered page). Aggregates only; `out/` is git-ignored.
6. The maker coefficient 0.0175 is not primary-verified (Kalshi PDF returned HTTP 429); irrelevant here because the
   weather and Truth Social series carry no maker fee.
7. Polymarket prices are trade-based, with an assumed half-spread.
8. Hourly candles give no depth, so Truth Social capacity (moderate point 1) cannot be measured.
9. Sign-flip p-values are studentized and assume symmetric event payoffs; for the three near-certain or long-shot
   rules (late holdout, preliminary CLI, Rotten Tomatoes) exact binomial tests are used instead.
10. `gneiting2005calibrated` and `diebold1995comparing` are in `references.bib` but not cited.
11. Strategy disclosure: the Truth Social model is described only qualitatively in the paper (constants removed,
    referee moderate point 12); full detail stays in the code.

## Response to referee (REFEREE.md, major revision)

### Major issues

| Issue | Change |
|---|---|
| M1 preliminary-CLI matching bug | `wx/cli_partial_event.py` links value and timestamp by `reportId`; rerun. Fig 3A, Tab 3(b) (adds a row without the largest fill), Tab 11 (exact binomial) and §5.2 rewritten: 102 events, realised 101/102, median mid 0.995 at issuance; +2 min n=21 +3.3¢ [−5.5, +12.8], exact p 0.97. Preview and abstract no longer cite this trade as a positive result. |
| M2 trading close in 2026 | `wx_forensics.py` derives the local close per event from market `close_time`, writes Tab 14 and the early-close count (lows 18/70, highs 1/1,722). §2.2, §5.3 "Definitions", preview, Discussion and Appendix C(ix) recast the post-close hour as a design feature fixed from the 18 Mar 2026 events. The Limitations sentence was removed. Tab 9 retitled. |
| M3 maker simulation was model-free | `wx/maker_sim.py` gains `--fair` (plan H-W4) and records time to fill; three rules × three times to live in Tab 4. Text: the planned rule loses −1.36¢ [−2.13, −0.50]; the model-side rule −1.69¢; the model-free benchmark −1.08¢. The efficiency interpretation now compares rules ("the public model does not improve on the model-free quote"). The q-value refers to the planned rule. |
| M4 Rotten Tomatoes bound | `rt_analysis.cp_upper` is now one-sided (3.27% < 3.71% break-even); exact strike- and film-level p (0.033 / 0.108; test 0.14 / 0.28). The 22-cell selection grid is written to `rt_grid.csv` and disclosed; the RT rule enters the BH family (exact, film-level). Abstract: "not significant once strikes are clustered by film". |
| M5 after-finalization count and discretion | Recounted once per station-day (9, not 11); IEM equals the TWC final in 7. §5.3 now quotes the filed revision rule; Miami follows it; LAX and SAN are described as delayed settlements using the later or NWS value. "Exchange discretion" softened to "the first official report, as the exchange determines it". |
| M6 payoff-based audit and the 575 events | Payoff audit over 15,844 settled events including 573 blank-value events (all consistent); 7 payoff mismatches (0.044%). Payoff column in Tab 12. The "unsettled or voided" description was corrected to "settled but blank value". |
| M7 pre-registration overstated | Renamed "analysis plans" everywhere; abstract, Contributions, §4.5, Limitations and Appendix C state same day, same research process, test data already existed, committed with the results. Appendix C gives the files and commits, the weather "or" versus count "and" verdict rules, and nine deviations. Tab 11 now has all five planned weather times (D−1 16h, D 07h, 11h, 14h, 17h) and drops the unplanned 18–23h. The Polymarket filter is described as added after the runs. |
| M8 Carbon Arc look-ahead | `carbonarc_analysis.report(pit=True)` is the main specification; `--xfit` is the comparison. −24.9% [−38.2, −12.0] point in time vs +14.9% cross-fitted; snapshot-level returns reported; labelled exploratory. The `live` company-level sheet was removed. |
| M9 data terms | `papers/public-settlement/.gitignore` added (out/, parquet, caches, raw, PNG renders, LaTeX build files); verified with `git check-ignore`. Carbon Arc terms URL cited with the caveat that the text could not be retrieved. |
| M10 comparability and benchmarks | Fig 1 labels "strike-time observations" plus a skill score per family; caption explains non-comparability. Full-ladder multi-class score (Tab 13). "The market beats our free nowcast" wording. Weather test sample disclosed in §3 and Tab 1. Gas: a crowd-sourced pump-price benchmark was not added in this revision; the text attributes the gap to "information not in our public inputs, plausibly station-level pump prices". |
| M11 few clusters | `primary_tests.py` rewritten: 19 tests, studentized wild-cluster sign-flip p (exact for ≤16 events), share of draws ≤0, exact binomial for skewed rules, dagger for ≤15 events, BH over all 19. Weather intervals also resampled by date (`lo_date`/`hi_date`). |
| M12 late longshots | Holdout described as underpowered (P(0/20 | 9.5%) = 0.135), "no evidence either way"; conclusion softened. METAR-vs-CLI test run (`wx_micro_late_metar.csv`): on the 5 disagreement days the CLI bracket is priced at 0.79 and the METAR-only bracket at 0.32, so the definitional explanation does not fit. Late failures concentrated in 5 New York events (Fig 2 caption). |

### Moderate points

1. Truth Social robustness: leave-one-out 18.3–23.3%, top-3 share 39% (+13.8% without), 1-lot fee +19.4% (`ts_robust.csv`); no depth data (stated).
2. Factbase lag: logger started 13 Dec 2026; stated in Limitations (open issue 4).
3. Mentions R2 reported in §6 (+7.2% [−2.2, +15.9]); R1 primary, R2 secondary stated in §4.2 and Appendix C; 337 vs 339 explained in Tab 1.
4. EO rule-channel classification discussed; operational source described as the exchange's reading of the Register.
5. CFTC advisory quoted from the staff letter and attributed to staff; release cited separately.
6. CFTC order scope exact (TRUMPSAY series and the nicknames contract; per-event mention series not covered); bib title fixed.
7. Polymarket fee cited (docs.polymarket.com/trading/fees).
8. Basis: Polymarket reproduction 96% METAR vs 62% CLI (`wx_micro_poly_reproduction.csv`); "crude mapping" caveat added.
9. Grossman–Stiglitz: "consistent with".
10. Abstract: "significantly"; families listed in the introduction.
11. Family-selection paragraph with the ten scanned categories.
12. Truth Social model description coarsened; constants removed from the text.

### Minor points

1 "pooled over the two day-before decision times"; 2 17h now in Tab 11; 3 Fig 2 caption rephrased; 4 Fig 3A legend and y-label; 5 Fig 6C capped at 1; 6 Fig 4B shows return per event and cumulative return; 7 Fig 1 labels; 8 burgi note removed; 9 kalshi2026temperature title; 10 gil capitalisation; 11 draw counts stated per exhibit in §4.3; 12 not used; 13 gas t5 scale documented in §4.2; 14 sample-size paragraph rewritten; 15 heterogeneous units and nulls stated in the Tab 11 caption; 16 THOU described as a settlement delay; 17 fee history checked; 18 tracker named; 19 captions partly shortened, Tab 12 note wraps (accepted).

### Where we disagree or deviate from the referee

- M1: the referee's re-run (+8.8¢ on 12 trades) dropped the re-matched events; with correct matching all 102
  events stay in, and the result is +3.3¢ with an interval spanning zero.
- M2: the referee dates the change to 2026 Q2; market close times put it at the 18 Mar 2026 events. The events
  API `strike_date` disagrees (23:59 EDT until 13 Aug), but candle volume after midnight supports `close_time`.
- M5: we find 7 (not 8) after-final station-days where IEM equals the TWC final; the difference is LAX-26OCT22,
  where Kalshi settled on the later value.
- M6: 7 payoff mismatches rather than 6 (HOU-25JAN26 now parsed).
- M11: the studentized sign-flip test is not valid for highly skewed payoffs, so exact binomial tests are used for
  the three near-certain or long-shot rules rather than wild-cluster p-values.
- M8: Carbon Arc is kept in the multiple-testing family as an exploratory test rather than dropped.
