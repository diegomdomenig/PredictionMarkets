# Notes: Efficient Prices, Costly Trades (sports-efficiency)

Working notes for reproduction and review. Paper: `paper.tex` / `paper.pdf`.

## 1. Reproduction

```
cd papers/sports-efficiency/code
../../../.venv/Scripts/python make_all.py            # everything, about 35-40 minutes
../../../.venv/Scripts/python make_all.py --from s10 # analysis steps only, from existing work/ intermediates
cd .. && ../../tools/tectonic/tectonic.exe -X compile paper.tex
```

* Inputs are the project's data on disk: `data/kalshi` (markets, trades, 1-minute candles),
  `data/espn` (games, play-by-play), `data/polymarket` (Gamma snapshots, price histories),
  `data/nba`, `data/mlb` (stored model predictions). Nothing is downloaded by these scripts.
* The sample is frozen by `code/common.py`: games starting before 2026-12-12 UTC (`CUTOFF`);
  train = start before 2026-01-01 UTC (`SPLIT`), test = 2026. Re-running on a growing archive
  gives the same sample except for markets added retroactively to the archive.
* Heavy steps (DuckDB, 3 GB memory limit, 4 threads), run one at a time:
  s02 ~1 min, s03 ~1 min, s04 ~10 min, s05 ~2 min, s06 ~4 min, s07 <1 min, s18 a few minutes
  (candle scan). Bootstraps: s11 ~6 min, s13 ~3 min.
* Intermediates go to `work/` (git-ignored; contains derived Kalshi data, which we do not
  redistribute). Tables to `tables/`, figures to `figures/` (vector PDF).
* `s99_texfix.py` runs last: true minus signs and en-dashes in the generated tables. Idempotent.
* Seeds are fixed in every bootstrap call. A first end-to-end rerun (13 Dec 2026) reproduced every
  table exactly except three: `tab_platt`, `tab_inplay` (bootstrap interval endpoints moved by up to
  0.03 in the slope) and `tab_jumps` (about 20 of 225,065 jumps changed ESPN class). Causes, now fixed:
  (i) `common.platt` indexed games by order of appearance, which depends on DuckDB's row order; it now
  uses sorted game ids; (ii) the ESPN score state at a timestamp shared by several plays, and the last
  trade within a microsecond, were picked arbitrarily; `s06` now takes the maximum score at a timestamp
  and breaks trade ties by price. The same fix was applied to the clustered s.e. in s09 and s16.
  Point estimates were never affected except the jump classes. The max-score rule
  moved about 1,500 MLB jumps from confirmed to unconfirmed (probably because ESPN gives several MLB plays the same
  wall-clock timestamp, so a run scored in that batch now counts as already known at t-60 s; not verified play by play); US
  and soccer counts moved by fewer than 40. The paper reports the deterministic version. A further
  rerun of s06, s11, s13, s14, s16 and s18 after the fix reproduced every table byte for byte.
* Revision rerun (13 Dec 2026, after the referee report): a full `make_all.py` run (about 13
  minutes on this machine) reproduced every table byte for byte against the tables built step by
  step during the revision, except `tab_subgroups` (spread terciles: `rank(method="first")` broke
  ties by row order). s11 now sorts by ticker first; two further s11 runs then gave identical
  tables. The tercile estimates moved by at most 0.3c; the text (no trend across terciles) is unchanged.

## 2. Map: every table and figure to its script

Numbers follow the revised PDF (December 2026, after the referee report).

| Item in paper | File | Script | Main intermediates |
|---|---|---|---|
| Table 1 Sample | `tables/tab_sample.tex` | s10_returns | s01 markets.parquet, events_all.parquet, espn_check.csv; s02 trade_cells |
| Table 2 Returns by band | `tab_returns_band.tex` | s10_returns | s02 trade_cells.parquet |
| Fig 1 Returns by bucket | `figures/fig_returns_bucket.pdf` | s10_returns | trade_cells -> returns_bucket_pre.csv |
| Fig 2 Calibration | `fig_calibration.pdf` | s11_calibration | s03 pregame_snap.parquet |
| Table 3 Platt by horizon (incl. 12 h) | `tab_platt.tex` | s11_calibration | pregame_snap |
| Table 4 Favourite detail | `tab_fav_detail.tex` | s10_returns | trade_cells |
| Table 5 Dollar vs game weights, concentration, trimming, quintiles | `tab_fav_weighting.tex` | s19_revision | s04 decomp_cells.parquet -> rev_fav_*.csv |
| Fig 3 Decomposition | `fig_decomp.pdf` | s12_decomp_results | decomp_cells |
| Table 6 Popular teams | `tab_popular.tex` | s19_revision | pregame_snap, team_volume_train.parquet -> rev_popular.csv |
| Table 7 Same band, different role | `tab_role_band.tex` | s10_returns (`role_band`) | trade_cells -> returns_role_band.csv |
| Table 8 Maker simulation | `tab_maker_sim.tex` | s15_maker_results | s07 maker_orders.parquet |
| Fig 4 Roles and maker simulation | `fig_maker.pdf` | s15_maker_results (panel a from returns_role_band.csv) | maker_orders, trade_cells |
| Fig 5 In play | `fig_inplay.pdf` | s13_inplay_results | s05 inplay_snap.parquet, game_end.parquet |
| Fig 6 Jumps (ex post) | `fig_jumps.pdf` | s14_jumps_results | s06 jumps.parquet, jump_fills.parquet |
| Table 9 Jumps, ex-post classes | `tab_jumps.tex` | s14_jumps_results | jumps -> jumps_path.csv |
| Table 10 Jumps, early (+30 s) classes | `tab_jumps_early.tex` | s14_jumps_results | jumps (conf30), jump_fills -> jumps_*_early*.csv |
| Table 11 Cross-venue | `tab_cross_venue.tex` | s09_cross_venue | xv_grid.parquet (built in s09) |
| Fig 7 Cross-venue | `fig_cross_venue.pdf` | s09_cross_venue | xv_grid |
| Table 12 Covariates | `tab_covariates.tex` | s16_covariates | pregame_snap |
| Table 13 Models (with plan status) | `tab_models.tex` | s08_models | data/nba/pred_v2.parquet, pred_baseline.parquet, data/mlb/pred.parquet, pred_early.parquet |
| Table 14 Close time | `tab_pitfall_close.tex` | s13_inplay_results | game_end |
| Table 15 Three clocks | `tab_inplay.tex` | s13_inplay_results | inplay_snap |
| Table 16 Late favourites | `tab_late_fav.tex` | s13_inplay_results | inplay_snap |
| Table A1 Robustness | `tab_robust.tex` | s18_appendix_tables (numbers from s17_facts) | robust_fav.csv, robust_fav_quarter.csv |
| Table A2 Holm p-values (gross and net nulls) | `tab_band_tests.tex` | s10_returns | returns_band.csv |
| Table A3 Full decomposition, dollar and game weights | `tab_decomp_full.tex` | s19_revision | decomp_cells -> rev_decomp_full.csv |
| Table A4 Subgroups | `tab_subgroups.tex` | s11_calibration | pregame_snap, team_volume_train.parquet |
| Table A5 Maker sim with fee rounding | `tab_maker_round.tex` | s15_maker_results | maker_orders |
| Table A6 Model trading rules | `tab_models_trade.tex` | s08_models | models_trade.csv |
| Table A7 Markouts | `tab_markouts.tex` | s18_appendix_tables (numbers from s12) | decomp_markouts_size.csv |
| Table A8 Jump delays (trigger second excluded) | `tab_jump_delay.tex` | s18_appendix_tables (numbers from s14) | jumps_fills_delay.csv |

`tab_decomp.tex` (s12) is still written but no longer printed; its content is in Table A3.

Numbers quoted only in the text:

| Number | Source |
|---|---|
| 298.9M trades, $28.04B notional, phase notionals, $682M taker fees, $152M gross taker loss, 82% fee share (71% pre-game), $171M max maker fees | s17_facts -> work/facts.csv; returns_pnl_totals.csv (s10) |
| Pooled phase returns (-4.2% pre, -2.7% in play) | s10 -> returns_phase_all.csv |
| Popular-team, weekday, home/away residuals, soccer draws | s11 -> calib_subgroups.csv; s19 -> rev_popular.csv |
| 5c-bucket hump (55-70c, 40-45c), band-edge sensitivity (55-70, 50-65, 65-80) | s19 -> rev_fav_b5.csv, rev_fav_sens.csv; s10 -> returns_bucket_pre.csv |
| Brier change 24h -> close (1.4% US, 0.4% soccer); spreads 1.1-1.6c | s11 -> calib_accuracy_panel.csv |
| Calibration-curve deviations | s11 -> calib_curve_close.csv |
| In-play strength slopes and trade | s13 -> inplay_strength.csv, inplay_strength_trade.csv |
| One-sided shares, quote ages | s13 -> inplay_onesided.csv |
| Scheduled end = start + 3 h (93% US, 97% soccer); last play vs scheduled end; share of close-clock snapshots after the last play; share two-sided | s19 -> rev_clock.csv |
| Jump path numbers, ESPN lag (median 6 s, 76% after) | s14 -> jumps_path.csv, jumps_path_early.csv, jumps_espn_lag.csv |
| Cross-venue episodes, pre-game episodes, dropped markets, lead-lag, Brier, league counts | s09 -> xv_episodes.csv, xv_pre_episodes.csv, xv_dropped.csv, xv_leadlag.csv, xv_accuracy.csv; s18 -> xv_by_league.csv |
| Polymarket fee metadata | s09 -> xv_pm_fees.csv |
| Model trading rules; Elo placebo and joint regression | s08 -> models_trade.csv, models_placebo.csv |
| Pre-game book two-sided share (97%) and quote age | work/pregame_snap.parquet (s03), computed inline during revision; see section 7 |
| Candles written only on change | s18 -> candle_continuity.csv |

## 3. Reference verification log

Verified on 13 December 2026 by a separate verification pass (Crossref / publisher pages / arXiv
abstract pages). Only verified items are cited.

| Key | Status | URL used |
|---|---|---|
| thaler1988anomalies | verified (JEP 2(2) 161-174) | https://doi.org/10.1257/jep.2.2.161 |
| snowberg2010explaining | verified (JPE 118(4) 723-746) | https://doi.org/10.1086/655844 |
| burgi2026makers | verified (CESifo WP 12122, 2026). Details used: Kalshi all categories to April 2025; the CESifo 12122 PDF reports makers -11.99%, takers -31.46%; the GWU working-paper 2026-001 version reports makers -9.64%. The paper now quotes -12.0% (CESifo) and mentions the GWU figure; contracts <10c lose >60%; >50c small positive returns | https://www.karlwhelan.com/Papers/Kalshi.pdf ; https://ideas.repec.org (CESifo WP 12122) |
| moskowitz2021asset | verified (JF 76(6)) | https://doi.org/10.1111/jofi.13082 |
| levitt2004gambling | verified (EJ 114(495) 223-246) | https://doi.org/10.1111/j.1468-0297.2004.00207.x |
| croxson2014information | verified (EJ 124(575) 62-91; an earlier version of this log wrongly said 62-103) | https://doi.org/10.1111/ecoj.12033 |
| choi2014surprise | verified (JEBO 107, 614-629) | https://doi.org/10.1016/j.jebo.2014.02.009 |
| wolfers2004prediction | verified (JEP 18(2) 107-126) | https://doi.org/10.1257/0895330041371321 |
| manski2006interpreting | verified (Econ Letters 91(3) 425-429) | https://doi.org/10.1016/j.econlet.2006.01.004 |
| page2013prediction | verified (EJ 123(568) 491-513) | https://doi.org/10.1111/j.1468-0297.2012.02561.x |
| woodland1994market | verified (JF 49(1) 269-279) | https://doi.org/10.1111/j.1540-6261.1994.tb04429.x |
| gandar1988testing | verified (JF 43(4) 995-1008) | https://doi.org/10.1111/j.1540-6261.1988.tb02617.x |
| glosten1985bid | verified (JFE 14(1) 71-100) | https://doi.org/10.1016/0304-405X(85)90044-3 |
| fair1990comparing | verified (AER 80(3) 375-389; no DOI) | bibliographic record checked in the verification pass; no stable URL recorded |
| cox1958two | verified (Biometrika 45(3/4) 562-565) | https://doi.org/10.1093/biomet/45.3-4.562 |
| ottaviani2008favorite | verified (Handbook of Sports and Lottery Markets, 83-101) | https://doi.org/10.1016/B978-044450744-0.50009-3 |
| angelini2019efficiency | verified (IJF 35(2) 712-721) | https://doi.org/10.1016/j.ijforecast.2018.07.008 |
| kyle1985continuous | verified (Econometrica 53(6) 1315-1335) | https://doi.org/10.2307/1913210 |
| rothschild2016trading | verified (JPM 10(1)) | https://doi.org/10.5750/jpm.v10i1.1179 |
| le2026decomposing | verified, arXiv 2602.19520 v2. Detail used: sports slopes about 0.90-1.10 up to ~2 days; 1.74 beyond a month | https://arxiv.org/abs/2602.19520 |
| moshrefi2026prices | verified, arXiv 2607.14430. Details: 23M Kalshi moneyline trades; step-like calibration in the final 10 minutes | https://arxiv.org/abs/2607.14430 |
| gebele2026semantic | verified, arXiv 2601.01706. Detail used: 2-4% average cross-venue deviations | https://arxiv.org/abs/2601.01706 |
| kalshi2026docs | verified (fee rounding page; series fee-change endpoint) | https://docs.kalshi.com/getting_started/fee_rounding |
| smith2006market | verified via Crossref (Economica 73(292) 673-689); abstract checked on RePEc: exchanges show significantly lower biases than bookmakers | https://doi.org/10.1111/j.1468-0335.2006.00518.x ; https://ideas.repec.org/a/bla/econom/v73y2006i292p673-689.html |
| avery1999identifying | verified via Crossref (J. Business 72(4) 493-521); abstract on RePEc: sentiment (experts, momentum, well-known teams) moves NFL spreads during the week | https://doi.org/10.1086/209625 ; https://ideas.repec.org/a/ucp/jnlbus/v72y1999i4p493-521.html |
| foucault2013liquidity | verified via Crossref (JF 68(1) 299-341); abstract on RePEc (make/take fee model) | https://doi.org/10.1111/j.1540-6261.2012.01801.x ; https://ideas.repec.org/a/bla/jfinan/v68y2013i1p299-341.html |
| malinova2015subsidizing | verified via Crossref (JF 70(2) 509-536); abstract on RePEc: quotes adjust to fee changes, takers' all-in costs about unchanged | https://doi.org/10.1111/jofi.12230 ; https://ideas.repec.org/a/bla/jfinan/v70y2015i2p509-536.html |

`shin1993measuring` was removed from the .bib (it was never cited).

Dropped (could not be verified; not cited):
* A Kalshi paper attributed to Backhoff-Veraguas et al.: not found.
* Ng, Peng, Tao & Zhou (SSRN 5331995): could not verify title/content.
* Kalshi fee schedule PDF: partially verified only (HTTP 429); the API docs are cited instead.
* Kagan & Baiocchi (Kalshi research note): unverified.

## 4. Discrepancies with earlier internal reports (`reports/Results log.md`)

All paper numbers are recomputed here; where they differ from the log, the paper uses these.

1. **NBA holdout (T-24h)**: recomputed log-loss difference +0.0171 [+0.0026, +0.0305] vs +0.0197
   [+0.0034, +0.0347] in the single-look record (`data/nba/holdout_2026_v3_24h.txt`, written 10 Dec
   17:46); pre-specified 4c rule -18.3% on 89 bets vs -14.4% [-32.3, +3.4] on 96 bets; gap closed
   0.22 vs 0.225. Most likely cause: `data/nba/pred_v2.parquet` was rewritten on 11 Dec 00:27,
   after the look. The paper now reports both and says only the logged numbers are a single look.
   Validation 4c rule: +4.0% [-6.3, +14.3] on 364 bets here vs +6.7% [-4.3, +17.2] on 357 in the log.
2. **H10 (recent surprise)**: the 2025 coefficient on 3- and 5-game surprise is +0.036/+0.040
   log-odds per SD; the 3-game interval includes zero and the 5-game interval just excludes it
   ([+0.002, +0.086]); the log reported both as significant. Test-period
   coefficients are negative in both. The paper reports it as noise.
3. **ESPN lag**: median 6 s (IQR 1-15) from the market's jump trigger to ESPN's goal timestamp
   vs 16 s in the log. The definitions differ (the paper measures from a market-defined trigger
   to the ESPN timestamp of goals that confirm it); the log's number is not comparable.
4. **H11 (in-play strength)**: b = 1.24 for >80c pre-game favourites at 25% elapsed vs 1.17 in the
   log; the binning and snapshot construction here are new, and the difference was not traced.
5. **H13 (cross-venue)**: 631 games / 1,351 markets vs 575 games in the log (longer window, 1-13
   Dec 2026). Lead-lag: here both venues load on each other's lagged change (PM on Kalshi
   0.31, s.e. 0.08; Kalshi on PM 0.13, s.e. 0.05), and the revised paper calls this a modest Kalshi lead
   that is sensitive to clock alignment.
6. **Pitfall 3 refined**: the log described "stale quotes" as a staleness problem. Checking the
   candle store shows candles are written only on change: after 38.5M gaps between consecutive
   candles, the next candle opens at the previous close in 99.9993% of cases (s18 `candle_continuity.csv`), so the
   prevailing quote is the latest candle whatever its age; the real problem is one-sided books.
7. **Jump confirmation** uses the ESPN score margin 60 s before vs 180 s after the trigger, not
   matching of ESPN timestamps (which lag and omit overturned goals).
8. **MLB fee multiplier**: current series metadata shows 0.5 for MLB; history unknown. The paper
   uses 0.07 throughout and reports the 0.5 variant as robustness (-6.4% vs -6.8%).
9. **H8 (soccer goals)**: the log's "+8% to +33%" for buying the scorer within 2 minutes is quoted in
   the pitfalls section as an earlier artefact; it is not recomputed (it was a flawed design).
10. **H6 (late favourites, game state)**: the log has -0.8% [-3.4, +1.5] (2025) and -2.4%
   [-4.5, -0.8] (2026); the paper (Table 16, 90% of regulation, ask 80-97c) has -3.8% and -1.8%.
   The snapshot construction (prevailing quote at the first play past 90% elapsed, two-sided only)
   and sample cut-off differ; the difference was not traced. Both say late favourites do not pay.
11. **Soccer "within 5 s" jump return**: the first submission reported +9.5% [6.1, 12.4] for
   buying with the jump within 5 s. That window included the trigger second's own fills, which
   define the jump. With fills from the second after the trigger, the 1-5 s return is -1.9%
   [-9.0, +3.6] in soccer. The paper now says so explicitly.

## 5. Open issues and limitations

* **Fee history**: taker fee 0.07 p(1-p) applied to every trade; Kalshi's per-series fee history
  (e.g. when MLB's 0.5 multiplier and maker fees started) is not observed. Maker returns use the
  maker fee throughout (conservative). Rounding ignored for trade-level returns (tested: <0.01% of
  dollars); the one-contract maker simulation now reports a rounded-fee variant (Table A5).
* **No sealed test period**: both 2025 and 2026 games were analysed in the exploratory project
  (Results log: 22 hypothesis entries plus a ten-category scan). The split shows stability only.
  The model holdout plans were committed to git minutes before the results (NBA 6e0dce5 at
  2026-12-10 17:47:22, result 26a29b3 at 17:52:36; MLB aa246b0 at 2026-12-11 17:54:15, result
  5dfd9ad at 17:55:49); nothing was registered externally.
* **MLB look-ahead risk**: probable pitchers from the MLB Stats API may have been overwritten with
  actual starters; no point-in-time archive exists to test it. The 43% gap-closing figure is an
  upper bound. Not tested (no data).
* **NBA tuning overlap**: model tuned on seasons through 2024-25, which includes the April-June
  2025 playoff games that are in the Kalshi sample (not in the model comparisons).
* **Polymarket window**: 13 days (1-13 Dec 2026), mostly NCAA basketball and NHL. No bid/ask.
  Timestamp convention of prices-history is undocumented; we treat a point as the price at `t`
  and a Kalshi candle as the quote at its `end_period_ts`.
* **Model predictions are read from stored files**, not refitted inside this folder.
* **Maker simulation**: no queue position, no depth beyond the best quote, one-contract orders.
  Posting times are anchored on the first ESPN play (rain delays can push it past the scheduled start).
* **Jump classification**: ex-post (+180 s) classes are descriptive; the early (+30 s) class uses
  ESPN play timestamps, which may precede publication, so it is still optimistic for real time.
* **Rest days** are computed from games in the sample only (games not on Kalshi are missed).
* **Spread terciles** are pooled over both periods.
* **Pre-game snapshot two-sided share** (97% at every horizon; median quote age 0.5-1.3 min) is
  quoted in Section 5.7 from `work/pregame_snap.parquet`; it was computed inline during the
  revision, not by a pipeline script.
* The calibration-curve bins (Fig. 2a) are not independent (mirrored US markets).

## 6. Strategy disclosure

The paper reports aggregate returns only. The revision removed the quote-improvement detail of
the maker simulation from the main text ("at or near the best quote"), dropped the weekday cut
from the mechanism discussion, and no longer says the edge lies in providing liquidity. No series
lists, offsets, sizing or live parameters are given.

## 7. Response to referee

Referee report: `REFEREE.md` (major revision). Summary of changes, by item.

**M1 (out-of-sample overclaim).** Removed every "out of sample", "fixed in advance", "replicates"
and "pre-registered" claim for the 2025/2026 split. New intro paragraph "What kind of study this
is": 22 logged hypotheses plus a 10-category scan; H1b, H9c, H9d, H12, H14 were in the log with
both periods; the seven rejected hypotheses (H5, H6, H6b, H9a, H9b, H10, H10b) and two voided
(H2-late, H8) are named. Contribution reframed as a reproducible measurement study. Data
section, Methods (inference), Limitations and Conclusion rewritten accordingly. Holm p-values are
labelled descriptive and the family size is stated.

**M2 (weighting, concentration).** New Table 5 and Appendix Table A3 (s19). Findings: top 1% of
games hold 18% (2026) / 24% (2025) of favourite-band notional; effective N 1,980 / 637.
Game-weighted 2026 residual -0.9% [-2.1, +0.3] (dollar -3.4%); gross -1.1% [-2.3, +0.2]; net
-3.7% mostly fee. 2025 game-weighted residual -3.0% [-4.6, -1.3] (still significant). Dropping
the top 1% of games: residual -1.2% (2026) / -1.8% (2025), CIs include zero; top 5% dropped:
-1.0% / -4.3%. Volume quintiles: gross from about 0 (Q1) to -4.4% / -7.9% (Q5); Q5-Q1 CI includes
zero in both years. Underdogs game-weighted net -7.4% in both years. Hump described (55-70c;
40-45c underdogs lose); Figure 1 caption fixed; band-edge sensitivity reported (55-70c game-
weighted -2.3% [-3.6, -0.8], flagged as data-chosen). Abstract and conclusion rewritten.

**M3 (maker vs taker).** Figure 4a replaced by the same-band, different-role comparison; new
Table 7 (s10 `role_band`). Dollar-weighted gross returns are nearly equal across roles; the net
gap is about the fee difference plus some spread. "Exchange makers, not a bookmaker, earn it" and
"makers earn what the bookmaker would have" removed. Malinova & Park (2015) and Foucault, Kadan &
Kandel (2013) added for make/take fees.

**M4 (popular teams).** New Table 6 (s19): 2026 difference -1.98c [-3.74, -0.29] with total-
volume ranking; -0.92c [-2.74, +1.00] per game; 2025 reversed (+2.64c [+0.11, +5.06]); popular
underdogs better in 2025; strength control -2.74c [-4.64, -0.82]. Presented as fragile. Weekday
cut removed from the mechanism paragraph; subgroups table moved to the appendix and called
exploratory. Abstract no longer mentions popular teams.

**M5 (model holdouts).** Plans described as committed in the project's git repository minutes
before the results, with times; not externally registered. Post hoc NBA 2 h / 30 min rows flagged
(new Status column). Single-look NBA numbers reported alongside recomputed ones, with the reason
(predictions regenerated). Validation trading results added (Table A6). Elo placebo added (s08):
NBA holdout Elo-only gap closed 0.02 [-0.05, 0.08], model in joint regression 0.27 [0.15, 0.36];
MLB T-24h Elo-only 0.07, joint 0.45. MLB probable-pitcher overwrite risk disclosed and the 43%
called an upper bound (not testable without point-in-time probables). NBA tuning overlap noted.
19-22% fixed to 22% holdout (19% validation). 60-minute quote age disclosed with the 97%
two-sided share.

**M6 (jumps).** Ex-post classes now labelled descriptive; drift reported only after the window
(+180 to +600 s): +0.4 to +0.6c after confirmed jumps. New early classification at +30 s
(s06 `conf30`, Table 10), with drift +30 to +600 s and taker fills 30-120 s: no profitable side.
VAR text corrected (disallowed goals are unconfirmed; contradicted = other team scored or
direction mislabelled). Pitfall 2 rewritten. Trigger-second fills excluded from all fill returns
(s06 joins from `sec + 1`); the soccer "within 5 s" +9.5% becomes -1.9% [-9.0, +3.6] (1-5 s).

**Minor items.**
1. Bands relabelled 1-20c / 80-99c (common.py, s10-s12, s15, s17, s99; figure ticks).
2. Holm p-values now shown (Table A2) for both gross = 0 and net = 0.
3. Fill wording fixed ("at or through its price"; pessimistic "strictly through").
4. Fee rounding modelled (Table A5): optimistic 2026 underdog returns fall to -0.3% to +0.7%.
5. Scheduled-end clock described as start + 3 h (93% US, 97% soccer) with a selected sample.
6. Close-time mechanism restated as selection (17/8/3% of two-sided US snapshots after the last play).
7. Model quote-age disclosed (see M5).
8. Cross-venue: five pre-game episodes listed (below), modest Kalshi lead stated, Polymarket's
   slightly better Brier stated, timestamp convention given, dropped markets listed (below).
9. Draw row removed from the subgroup table; reported in the text.
10. 12 h horizon added to Table 3.
11. 19-22% mix-up fixed.
12. YES/NO volume imbalance stated ($144M vs $2,060M).
13. Rain delays noted for the maker simulation.
14. Rest-day limitation noted in Table 12's notes.
15. Spread terciles noted as pooled.
16. Croxson pages fixed in this file; H6 discrepancy added (item 10 of section 4).
17. Bürgi et al.: -12.0% (CESifo) quoted, GWU -9.6% mentioned.
18. Fee share: 82% all phases, 71% pre-game.
19. Tick-improvement detail dropped from the main text.
20. Layout: Figure 4a replaced; appendix floats packed; abstract 150-200 words.
Literature: Smith, Paton & Vaughan Williams (2006), Avery & Chevalier (1999), Foucault, Kadan &
Kandel (2013), Malinova & Park (2015) added after Crossref/RePEc verification; shin1993 removed.

**Where we did not follow the referee, or only partly.**
* No new untouched holdout is possible: data end on 12 Dec 2026, one day after the MLB look.
  We say so rather than invent one.
* The MLB pitcher overwrite cannot be tested (no archived point-in-time probables); disclosed only.
* We keep the dollar-weighted numbers in the abstract next to the game-weighted ones, because
  dollar-weighted returns are what the market's money earned; we no longer call the premium robust.
* The referee's close-clock shares (13/3/2% pooled) differ slightly from ours (17/8/3% US; 11/5/1%
  soccer) because we split by sport group; the conclusion (selection, not post-game snapshots) is the same.
* The referee found expected_expiration = start + 3 h for about 98% of markets; with an exact
  +-1 minute test we find 93% (US) and 97% (soccer).

**Pre-game cross-venue episodes (>3c, s09 `xv_pre_episodes.csv`).** KXEPLGAME-26DEC05MUNCOV-TIE
(draw market): three episodes of 2, 1 and 6 minutes about 93-107 minutes before kickoff (Kalshi
24/25c vs Polymarket 28.5-30c). KXUCLGAME-26DEC09BVBINT-INT: Kalshi 40/41c vs Polymarket 34.5c for
about six hours before kickoff (episodes of 33 and 326 minutes in the pre-game phase; the
episode summary in xv_episodes.csv has a maximum of 342 minutes including in-play minutes). Not
resolved; probably a stale or illiquid Polymarket price or a contract-terms difference.

**Dropped cross-venue markets (median |gap| > 10c, s09 `xv_dropped.csv`), checked by hand.**
Both LA Clippers NBA markets (LACPHX, LACMIN: mapped to the Lakers token), NCAAMB MASS-EMU, TNST-GRAM,
FDU-FOR, PENN-LAF (team-name collisions), and soccer RVC-ATH (La Liga), TFC-PSG (Ligue 1), FRO-INT
(Serie A), AVL-PSG (UCL), LEV-LSK (UEL). The Kalshi and Polymarket medians are roughly complements
or unrelated in each case, consistent with a mapping error (e.g. Kalshi 0.695 vs Polymarket 0.135 for
TFC-PSG-PSG). The LA mapping is an inference from the team names; the others were not traced further.
