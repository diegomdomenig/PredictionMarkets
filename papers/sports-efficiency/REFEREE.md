# Referee report

**Paper:** "Efficient Prices, Costly Trades: Pricing and Liquidity Provision in Sports Prediction Markets" (sports-efficiency, December 2026 draft, 30 pp.)

**Date:** 13 December 2026

**Materials reviewed:**
- `paper.pdf` (all 30 pages), `paper.tex`, `references.bib` and `NOTES.md`.
- Every script in `code/`.
- The intermediates in `work/`.
- `reports/Results log.md`, `reports/NBA model log.md` and `reports/MLB model log.md`, and the git history of the two model logs.

**Re-runs:** I re-ran cheap pieces only, against `work/*.parquet`:
- recomputed returns by price band;
- concentration of returns across games;
- a role-versus-price comparison;
- an equal-weighted decomposition;
- the popular-team difference test;
- a check of `expected_expiration_time`;
- the timing of in-play snapshots;
- the direction of the NHL clock.

I modified none of the authors' files.

---

## 1. Summary

The paper studies 23,142 Kalshi game-winner events in 15 leagues (April 2025 to December 2026): 299 million trades and \$28 billion of taker notional. Every game is matched to ESPN play-by-play. Its claims:

1. Pre-game and in-play mids are calibrated: Platt slope about 1.
2. Takers lose 4.2% before the game and 2.7% in play, and about 82% of that loss is the fee.
3. One mispricing "persists out of sample": takers buying 50–80¢ favourites lose −10.2% in 2025 and −6.8% in 2026. About half of this is a closing-mid premium, concentrated in popular teams.
4. Resting liquidity on the underdog earns the premium, but a simulated entrant's share is about zero.
5. Kalshi and Polymarket agree to within about a cent.
6. NBA and MLB public-information models do not beat the price.
7. Several measurement pitfalls create spurious profits, chiefly that `close_time` leaks the outcome.

## 2. Overall assessment

**Strengths:**
- This is a careful, unusually transparent empirical paper on a new and important market.
- The data work is large and, as far as I can check, correctly executed.
- The headline numbers reproduce exactly from the intermediates.
- The point-in-time discipline is mostly good: the scheduled start is used for the period split; the popular-team ranking uses train-period data only; covariates are lagged; there is a game-state clock.
- The measurement-pitfalls section is a genuine contribution. The pitfall 1 analysis is convincing.
- The "efficient at the mid, expensive at the touch" message is supported for calibration, the cost structure and cross-venue prices.

**The central "one mispricing persists out of sample" claim is oversold, in four ways:**

- **(a) It is not out of sample.** The 2026 number in the abstract (−6.8% [−10.1, −3.5]) is the same number the exploratory round recorded in `reports/Results log.md`, H1b, before the paper was written.
- **(b) The mispricing survives only under dollar weighting.** What persists significantly in 2026 is a taker loss, and most of it is the fee and the spread. Weighting games equally, the 2026 closing-mid residual for 50–80¢ trades is −0.9% [−2.1, +0.3]. The per-market US favourite residual is −0.67¢ [−1.47, +0.11]. Dropping the 1% of games with the most volume leaves −1.25% [−3.6, +1.2].
- **(c) The maker-side result is a price-level effect, not a return to the maker role.** It is the mirror image of the taker table: takers who hold the same underdogs earn the same gross return.
- **(d) The "popular teams" mechanism is fragile.** It reverses in 2025, does not appear for popular underdogs, and loses significance under a per-game popularity ranking.

**The model "pre-registrations" are internal log entries.** For MLB the plan was committed to git 94 seconds before the result. The paper's holdout numbers also differ from those recorded at the single look. The paper should say so.

**There is a substantive error in the jump analysis.** The interpretation of the confirmed and contradicted jump classes is partly mechanical, because the classes are selected on score changes up to 180 s after the jump. The video-referee (VAR) reading of "contradicted" soccer jumps is inconsistent with the paper's own class definition.

**Recommendation:** major revision. The paper can be strong if:
- the abstract and introduction are reframed around what is robust (calibration, the cost structure, the pitfalls, no model edge);
- the favourite premium is presented as a dollar-weighted, volume-concentrated and possibly fading pattern, documented in an explored sample, with event-weighted results alongside;
- the maker claims distinguish role from price band.

---

## 3. Major issues

### M1. "Out of sample" and "replication" overstate what the 2025/2026 split delivers

**Location:** abstract ("One mispricing persists out of sample"); introduction ¶4 ("The one mispricing that survives out of sample"); §3, sample split ("The split was fixed before the tests below were run"); §4, inference ("The primary questions … and their tests were fixed in advance").

**Evidence:**
- `reports/Results log.md`, H1b, already reports "−10.2% [−15.5, −4.8] train; −6.8% [−10.1, −3.5] test … **Survives out-of-sample**".
- H9c (popular teams, 2.1¢ [0.7, 3.5]), H9d (weekday and primetime), H12 (YES/NO) and H14 (makers) are also there with the same numbers.
- The 2026 data were therefore used to *select* the 50–80¢ band, the popular-team cut and the maker framing. These come out of a project that also ran an alpha scan over 10 categories and roughly 20 sports hypotheses.
- §3 does say "replication sample, not sealed holdout". But the abstract and introduction then use "out of sample" twice. "Replication" is also generous: the 2026 result was known when the specification was chosen, so the second period is not an independent confirmation.

**Requested fix:**
- Remove "out of sample" from the abstract and introduction.
- Describe the result as "present in both halves of a sample that was explored in full".
- State how many hypotheses the exploratory round examined. Point to the results log, and to which of them failed.
- Explain the honest value of the split: stability across two periods, not confirmation.
- Remove "fixed in advance" from §4, or document the timing with dated artefacts.
- Ideally, add a genuinely untouched period: games after 12 December 2026, recorded but not yet looked at. Even six to eight weeks of NBA and NCAA basketball would give a real holdout for the 2¢ premium.

### M2. The favourite "mispricing" is a dollar-weighted, volume-concentrated phenomenon; event-weighted it is not significant in 2026

**Location:** abstract; §5.3; Table 5; §7 robustness ("Weighting"); §8.

**Evidence** (my recomputation from `work/trade_cells.parquet` and `work/decomp_cells.parquet`, same code conventions):

**Concentration.** For pre-game 50–80¢ taker notional:

| | Top 1% of games | Top 5% of games | Effective number of games (1/Σw²) | Games |
|---|---|---|---|---|
| 2026 | 18% | 42% | ≈ 1,985 | 13,203 |
| 2025 | 24% | 61% | ≈ 641 | 7,147 |

**Equal weight per game: closing-mid residual of 50–80¢ trades.**

| | Equal-weighted residual | Flow-weighted residual (paper) |
|---|---|---|
| 2026 | −0.94% [−2.11, +0.27] | −3.44% |
| 2025 | −3.00% [−4.76, −1.36] | −6.56% |

- The paper's equal-weighted 2026 net loss (−3.7%) equals the equal-weighted fee (2.6%) plus the net spread-and-drift term (0.2%) plus the residual (0.9%). Event-weighted, the 2026 taker loss is therefore almost entirely the cost of trading.
- The paper's robustness bullet ("smaller … but more precisely estimated") obscures this.

**Dropping the 1% of games with the most 50–80¢ volume:**

| | Net | Gross | Residual |
|---|---|---|---|
| 2026 | −4.3% [−6.8, −1.8] | −1.6% | −1.25% [−3.6, +1.2] |
| 2025 | −5.1% | −2.6% | — |

In 2026 the gross figure is close to the half-spread alone.

**Gross return by game-volume quintile, 2026 (lowest to highest):**

| Quintile | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Gross | −0.9% | −1.2% | −3.0% | −2.4% | −4.6% |

**Per-market residuals.**
- The paper's own Table 6 gives the US 2026 favourite residual as −0.67¢ [−1.47, +0.11].
- `calib_band_resid_close.csv` gives −0.89¢ [−1.88, +0.00] for US 50–80¢ markets in 2026.

**Shape across 5¢ buckets** (`returns_bucket_pre.csv`):
- The loss is a hump at 55–70¢.
- Takers at 70–80¢ in 2026 lose −3.3% and 0.0%, which is no more than the fee.
- Takers buying 40–45¢ *underdogs* lose −8.5% (2026) and −6.3% (2025). This is the mirror of 55–60¢ favourites. If both sides of near-even games lose about 7% net, a "favourite premium" is a poor description of what is going on in that region.
- The caption of Figure 1 ("only the extreme-longshot buckets and the 50–80¢ favourite buckets lose more than the fee in both periods") is false for the 50–55¢ bucket in 2025 (−0.6% against a 3.3% fee) and the 75–80¢ bucket in 2026 (0.0%).

**Requested fix:**
- Report the decomposition (Table 5) both dollar-weighted and equal-weighted per game, with intervals on every term.
- Report the trimmed results (without the top 1% and 5% of games).
- Restate the abstract. For example: "Weighted by dollars, favourite buyers lose 10.2% and 6.8%; about half of that is a closing-mid premium concentrated in the highest-volume games. Weighting games equally, the 2026 premium is 0.9% and not significant."
- Turn the volume gradient into a formal result, since it is more informative than the popular-team cut. Use pre-game volume up to the close, which is known at the close. Keep the inference clustered by game.
- Show sensitivity to the band edges, for example 55–70¢ against 50–80¢, and justify the 50/80 edges as fixed before the exploration.
- Fix the Figure 1 caption.

### M3. The maker claims conflate the maker role with the price band

**Location:** abstract ("Resting liquidity on the underdog collects the premium"); introduction ¶6 and the related-literature paragraph ("Exchange makers, not a bookmaker, earn it"); §5.4 and Figure 4a; §8 ("those makers earn what the bookmaker would have earned").

**Evidence:**
- In `s10_returns.maker_population`, the maker band is `19 − b5`, the cost is `contracts − cost`, and the payoff is `contracts − payoff`. Figure 4a is therefore an algebraic re-expression of the taker rows in Table 2 for the complementary band. It contains no independent information about the role.
- A role effect has to compare maker-held and taker-held positions *at the same price band*. My computation for US pre-game trades:

| Underdogs at 20–50¢ | Taker-held, gross | Maker-held, gross | Taker-held, net | Maker-held, net |
|---|---|---|---|---|
| 2026 | +7.0% | +6.4% | +2.8% | +5.4% |
| 2025 | +11.7% | +13.6% | — | — |

| Favourites at 50–80¢ | Taker-held, gross | Maker-held, gross |
|---|---|---|
| 2026 | −4.3% | −4.4% |

- Gross of fees, holding underdogs earns the same whoever initiated the trade. The maker "advantage" is the fee differential: 0.07 against 0.0175 times p(1−p).
- The premium therefore goes to *whoever holds underdogs*, takers included. "Makers, not a bookmaker, earn it" is a statement about who is on the other side of favourite buyers, not about a return to supplying liquidity.
- The simulation (Table 7) is the right way to measure a return to the role, and it gives about zero.

**Requested fix:**
- Add a role × band table: taker-held against maker-held, gross and net, for each band, phase, period and weighting (dollar and equal).
- Rewrite the abstract, introduction and discussion so that "the underdog side" (a price-level effect) is not attributed to "resting liquidity" (a role).
- Drop Figure 4a, or replace it with the role × band comparison.

### M4. The "popular team" mechanism is not robust and partly contradicts the Levitt story

**Location:** abstract ("concentrated in popular teams"); introduction ¶4 and the related-literature paragraph; §5.3 ("The cleanest test"); §8 ("Why a favourite premium?").

**Evidence** (`work/pregame_snap.parquet`, `team_volume_train.parquet`):
- **No formal difference test.** The paper reports two separate intervals: popular −2.12¢, others −0.14¢. My game-clustered difference is −1.98¢ [−3.87, −0.22], which only just excludes zero.
- **The definition favours playoff and strong teams.** Popularity is total 2025 contracts, so teams with more 2025 games (playoff runs) and strong teams rank high. Ranking by contracts *per game* gives a difference of −0.92¢ [−3.02, +0.91]: not significant.
- **The pattern reverses in 2025.** In 2025, the period that defines popularity, favourites among popular teams were *not* overpriced (+0.17¢), while other favourites were (−2.47¢). This is an in-sample period, but it shows the 2026 pattern is not a stable trait of those teams.
- **Popular underdogs are not overpriced.** Table 6 gives +0.69¢; under the per-game ranking it is +1.84¢. Levitt's mechanism, the shading of prices against teams bettors prefer, predicts overpricing of popular teams *whatever* their favourite status. What the data show is at most an interaction between favourite status and popularity in 2026.
- **The Discussion leans on cuts the paper calls chance.** §5.3 correctly says the weekday cut is exploratory and that "one or two intervals excluding zero is expected by chance". §8 nevertheless lists "weekday games" as one of "three features" pointing to entertainment demand.
- **The test was not prospective.** The popular-team test was designed after 2026 had been seen (results log, H9c).

**Requested fix:**
- Report the difference test.
- Show the per-game ranking and a control for prior-season strength, such as 2025 win rate or Elo.
- Report popular underdogs in the text.
- Show the 2025 pattern.
- Soften the abstract and Discussion to "suggestive". Remove the weekday cut from the mechanism paragraph.

### M5. Model holdouts: "pre-registered" and "evaluated once" need qualification, and the MLB drift may carry look-ahead

**Location:** introduction ¶7 ("pre-registered holdouts"); §3; §4 (pre-specification paragraph); §5.7; Table 11.

**Evidence:**
- **The pre-registration is internal and simultaneous with the results.** It exists only in the project's own logs. In git, `aa246b0` ("… holdout plan", 2026-12-11 17:54:15) is followed by `5dfd9ad` ("MLB: 2026 holdout result", 17:55:49), 94 seconds later. The NBA plan and results were committed the same afternoon (`6e0dce5` and `26a29b3`, 2026-12-10). Nothing was registered externally, and the timing cannot be verified independently.
- **The paper's numbers are a second evaluation, not the single look.**
  - Recorded at the single look: NBA T−24 h log-loss difference +0.0197 [+0.003, +0.035]; 4¢ rule −14.4% on 96 bets; gap closed 0.23.
  - In the paper: +0.0171, −18.3% on 89 bets, and 0.22.
  - `NOTES.md` §4.1 admits the source of the difference "was not traced". The paper presents these numbers as the pre-registered evaluation without saying so.
- **Some reported holdout comparisons were never registered.** The NBA holdout plan covered V3-24h at T−24 h only. The 2 h and 30 min holdout rows in Table 11 use V3, which was outside that plan.
- **The validation-season trading results are omitted.** The NBA 4¢ rule earned +4.0% [−6.3, +14.3] in 2025–26 (`models_trade.csv`). The paper reports only the holdout loss. Both should be shown.
- **The MLB 43% gap closing may contain look-ahead.** It is the paper's strongest evidence that "models carry information the market incorporates". The MLB log itself warns: "the API may overwrite probables after the fact". If the probable starters stored for T−24 h were overwritten with the actual starters, the day-before model knows who actually pitched. The drift toward the model is then partly look-ahead.
  - The paper's leak check (probables match actual starters in 99.6% of games) is circular under overwriting.
  - The paper does not mention the caveat.
- **The NBA gap closing has an untested noise channel.** A noisy T−24 h mid (quotes up to 60 minutes old, bid–ask noise) produces a positive slope of Δlogit(K) on (model − K) mechanically. The NBA log mentions an Elo-only placebo (slope 0.00), but the paper does not report it.
- **The fitting periods overlap the sample.** The NBA tuning season 2024–25 includes the April–June 2025 Kalshi playoff games, which are in the paper's sample. So "fitted on seasons before Kalshi listed game markets" is not quite right.

**Requested fix:**
- Replace "pre-registered" with "pre-specified in dated internal logs". Give the commit hashes and times, and say that nothing was registered externally.
- Report the single-look numbers, or explain the discrepancy.
- Mark which rows were part of the pre-specified plan.
- Report validation trading results.
- Either verify the MLB probables point-in-time, for example from archived pre-game snapshots, or drop or heavily qualify the 43% claim.
- Report the Elo-only placebo for the gap-closing slope.

### M6. The in-play jump classes are selected on the future, which makes the post-jump drift and reversals partly mechanical; the VAR interpretation contradicts the class definition

**Location:** §4 ("In-play jumps"); §5.5 ("News"); Table 8; Figure 6; §6, pitfall 2; abstract ("moves the score does not confirm partly reverse").

**Evidence:**
- **The drift happens inside the window used to classify the jump.** Classification uses the change in ESPN score from t−60 s to t+180 s. A jump that is followed within three minutes by a score *in its direction* is labelled confirmed, so a further price move in that direction is built in. Contradicted jumps (the other side scores within three minutes) reverse by construction.
- The price paths show it. In US clock sports, confirmed jumps move from 10.7¢ at the trigger to 11.6¢ at +60 s and 14.0¢ at +600 s, and the move from +300 s to +600 s is negligible. The "underreaction consistent with Choi and Hui (2014)" is therefore not identified.
- **The VAR reading is inconsistent with the definitions.** §5.5 and pitfall 2 say contradicted soccer jumps ("15¢ jump … ends 22¢ the other way") look like goals disallowed by VAR. Under the paper's own definition, a disallowed goal leaves the margin unchanged, so the jump is **unconfirmed**. Contradicted means the margin moved *against* the jump: the other team scored, or the jump direction was mislabelled. Mislabelling is possible because a one-second bar's direction is set by comparing pmax − ref with ref − pmin.
- **The soccer 0–5 s window includes the trigger trades.** In `s06`, `tr.ts >= jj.sec`, so the +9.5% figure includes the very trades that define the jump. A trader who observes the trigger cannot trade at those prices.

**Requested fix:**
- Measure post-jump drift only after the end of the classification window (from +180 s), or classify with a window ending at the trigger plus a few seconds.
- Delete or correct the VAR interpretation.
- Use pitfall 2's own evidence correctly: compare ESPN-selected events against market-defined ones within the *unconfirmed* class.
- Exclude the trigger second from the "within five seconds" return, or label it explicitly.

---

## 4. Minor issues

1. **Band labels are wrong.**
   - In the code, "3–20¢" is 0–20¢ (b5 = 0 is included). "80–97¢" is 80–100¢: b5 = 19 adds \$76.5 million of the band's \$631 million pre-game, about 12%.
   - Either relabel the bands or trim them (s10, s17, s12, and Figures 1, 3 and 4).
   - Figures 3 and 4a print "03–20¢" with a leading zero.
2. **Holm p-values are promised but not shown.** §4 says Holm-adjusted p-values are reported for the four bands in each phase and period, but Table 2 has no p-values. The null is also *net return = 0*, which a fee alone can reject. For a mispricing test the relevant null is gross return or residual = 0. Report both. The Holm family is also far smaller than the number of tests actually run (see M1).
3. **Maker fill-rule wording is inverted.** §4 says an order fills optimistically "at the first later trade at its price or better for the taker". The code (`s07`) fills a bid when a taker sells at `yes_px <= L`, which is at or *worse* for the taker, that is, at or through the order's price. Fix the wording.
4. **Fee rounding is left out of the maker simulation.** One-contract orders pay a 1¢ maker fee after rounding against a modelled 0.0175·p(1−p) ≈ 0.4¢. At 35¢ that costs about 1.7% per dollar more, which is roughly the size of the optimistic 2026 underdog returns (+1.3% to +2.3%). Include rounding in Table 7, or at least report a rounded variant.
5. **The scheduled-end clock is start + 3 h.** `expected_expiration_time` equals the scheduled start plus 3 hours for about 98% of markets; I checked this across series. So "10 minutes before the scheduled end" is about 2 h 50 min after the start: long after most NBA, college basketball and soccer games have ended (the median last play falls 29, 53 and 63 minutes before it).
   - The two-sided observations used are mostly in-game (about 1.4% fall after the last play). They are therefore a selected sample of long-running games: overtime, close finishes and football.
   - This is point-in-time valid, but Figure 5a and Table 13 present it as "minutes before the end". Say what the clock is, and that it is not comparable across sports.
6. **The close-time mechanism is overstated.** §6 says the close-time clock "places the snapshot after the end of the game in many cases". Among the two-sided snapshots that enter the slopes, only 13% (2 min), 3% (5 min) and 2% (10 min) are after the last play. The leak operates mainly through *which* games are still open and two-sided at close − k, which depends on the outcome. Rephrase.
7. **Benchmarks are inconsistent with pitfall 3.** The model benchmarks (Table 11) use "the latest two-sided quote at most 60 minutes old", the construction pitfall 3 warns against. It probably matters little before the game, but say so or harmonise.
8. **Cross-venue: the pre-game arbitrage episodes are long.** The five episodes last a median of 6 minutes and up to 342 minutes (`xv_episodes.csv`). Five hours above 3¢ suggests a residual mapping error or a stale or illiquid Polymarket book; inspect them.
   - The lead-lag result is asymmetric: Polymarket loads 0.31 (s.e. 0.08) on lagged Kalshi; Kalshi loads 0.13 (0.05) on lagged Polymarket. That is a modest Kalshi lead, not "neither venue leads".
   - Polymarket's Brier score is slightly better, with an interval of [−0.00003, +0.0007]. Say so.
   - Give the timestamp convention of Polymarket's prices-history, which matters for the lead-lag.
   - The 11 dropped markets (median |gap| > 10¢) should be checked by hand and listed in NOTES.
9. **Table 6, last row.** Soccer draw markets appear under the column "Favourites (mid ≥ 50¢)". Move them to a separate row with a pooled column, or add a note.
10. **Table 3 omits the 12 h horizon** that §4 lists.
11. **§5.7: "19–22% … in the 2026 holdout"** mixes the validation slope (0.19) with the holdout slope (0.22).
12. **The "same for YES and NO" claim (Table 4) rests on unbalanced volume.** NO-contract notional in 2026 is \$144 million against \$2,060 million for YES. Say this.
13. **Rain delays.** Horizons anchored on the *actual* first play (maker posting times, "1 h before first play") are defined by an ex-post event. In MLB rain delays the snapshot can fall after the scheduled start. This is harmless for calibration, but note it for the maker simulation.
14. **Rest-day differences** are computed only from games in the sample. Gaps caused by games not listed on Kalshi overstate rest. This is a minor limitation.
15. **Spread terciles** are computed over both periods pooled. That is harmless, but say so.
16. **`NOTES.md` errors and omissions.**
    - The Croxson and Reade pages are listed as 62–103; the bib entry (62–91) is correct.
    - The discrepancy list omits that results-log H6 (late favourites on the game-state clock: −0.8% train, −2.4% test) differs from Table 14 (−3.8% and −1.8%).
17. **Bürgi, Deng and Whelan numbers.** The paper cites CESifo WP 12122 (2026) but quotes "makers −9.6% against takers −31.5%". That figure comes from the GWU working paper 2026-001 version ("Makers *or* Takers", February 2026). The CESifo 12122 PDF reports makers −11.99% and takers −31.46%. Cite consistently.
18. **"Four-fifths of it in fees"** (abstract) is the all-phase share (82%). The pre-game share is about 71% (gross −1.2%, net −4.2%). Attach the figure to the right object.
19. **Strategy disclosure.** This is acceptable overall: the entrant simulation finds about zero. However, the combination of popular-team favourites, weekday games, posting at T−24 h, and improving the quote by one tick on the underdog is close to a recipe, and §8 says "the edge, if any, lies in providing liquidity". This is low-risk given the null, but consider dropping the tick-improvement detail from the main text.
20. **Layout.**
    - Page 26 is almost empty (the reference list spills over, then `\clearpage`).
    - Tables 4 and 5 appear after the text that discusses them.
    - In Figure 4a the y-axis has only two ticks (0 and −50), and the huge 3–20¢ intervals compress the informative bands. Use a broken axis or drop the 3–20¢ band.
    - Figure 7b is fine.
    - The abstract is about 215 words, slightly over the brief's 150–200.

### Literature

The coverage is adequate in the core areas but thin on exchange-based betting and on maker/taker fee economics. Suggested additions (verify before citing):

- Smith, Paton and Vaughan Williams (2006, *Economica*), "Market efficiency in person-to-person betting": favourite–longshot bias on Betfair compared with bookmakers.
- Make/take fee microstructure:
  - Foucault, Kadan and Kandel (2013, *Journal of Finance*), "Liquidity cycles and make/take fees in electronic markets";
  - Malinova and Park (2015, *Journal of Finance*), "Subsidizing liquidity: the impact of make/take fees on market quality".
- The NFL/NBA bettor-sentiment literature on overbetting favourites and popular teams, which is directly relevant to M4.
- `shin1993measuring` is in the .bib file but not cited. Either cite it (insider trading and the longshot bias) or remove it.

---

## 5. Reference verification

| Key | Result |
|---|---|
| thaler1988anomalies, snowberg2010explaining, moskowitz2021asset, levitt2004gambling, wolfers2004prediction, manski2006interpreting, page2013prediction, woodland1994market, gandar1988testing, glosten1985bid, kyle1985continuous, cox1958two, fair1990comparing, ottaviani2008favorite, angelini2019efficiency, choi2014surprise, rothschild2016trading | Standard references. Bibliographic details are consistent with my knowledge and the DOIs given. Characterisations are fair. |
| croxson2014information | ✓ EJ 124(575), 62–91. The publisher URL confirms 62–91; NOTES.md wrongly says 62–103. |
| burgi2026makers | ✓ Exists: CESifo WP 12122. The DOI 10.65864/s9kc4p0b7t resolves to ifo.de. The sample runs through April 2025; contracts under 10¢ lose over 60%; contracts above 50¢ earn small positive returns. ✗ **Maker return mis-cited for this version:** CESifo gives −11.99%; −9.64% is from the GWU 2026-001 version (minor 17). |
| le2026decomposing | ✓ arXiv 2602.19520 (v2, 4 August 2026). Sports slopes are 0.90–1.10 from 0 to 48 h and 1.74 beyond a month, as described. |
| moshrefi2026prices | ✓ arXiv 2607.14430. 23 million Kalshi moneyline trades; calibration curve "step-like" in the final ten minutes. Correctly described. |
| gebele2026semantic | ✓ arXiv 2601.01706. "Execution-aware price deviations of 2–4% on average". Correctly described. |
| kalshi2026docs | Not re-fetched; it is web documentation and acceptable as cited. |

---

## 6. Numbers checked

Code read and/or recomputed from `work/` intermediates.

**Verified (✓):**
1. ✓ 23,142 games; 50,182 markets; 8,058 train and 15,084 test games; 23,720 events listed (`facts.csv`, Table 1).
2. ✓ 298.9 million trades and \$28.04 billion of taker notional; 99.9% ESPN agreement.
3. ✓ Pooled taker returns:

   | | Gross | Net |
   |---|---|---|
   | Pre-game | −1.2% [−2.6, +0.2] | −4.2% [−5.6, −2.8] |
   | In play | −0.4% [−0.8, +0.1] | −2.7% [−3.1, −2.2] |

4. ✓ Totals: \$682 million in taker fees, \$152 million gross taker loss, 82% fee share, \$171 million maximum maker fees.
5. ✓ 50–80¢ pre-game taker net return: −10.2% [−15.8, −4.8] and −6.8% [−10.2, −3.5]. Recomputed exactly (seed 1). The 3–20¢ band also reproduces: −37.5% and −21.3%, with Holm p = 0.10.
6. ✓ Decomposition for 2026: −0.99 / +0.39 / −3.44 [−6.5, −0.2] / −2.72. In cents, 2.07¢ (2026) and 4.11¢ (2025). The terms sum to the total.
7. ✓ Platt slope at the close, 2026 US: 0.998 [0.96, 1.05]. The text's range of 0.96–1.04 is consistent with Table 3.
8. ✓ Brier panel: −1.4% for US markets and −0.4% for soccer (`calib_accuracy_panel.csv`).
9. ✓ Popular-team favourites −2.12¢ [0.54, 3.60] and others −0.14¢; weekday −1.61¢.
10. ✓ Equal-weight robustness: −5.1% and −3.7%. Leave-one-league-out range: −7.4% to −6.1%. MLB fee at half rate: −6.4%. Seven of seven quarters negative.
11. ✓ Maker population, US 20–50¢: +12.5% [2.0, 23.9] in 2025 and +5.4% [0.4, 10.8] in 2026. Simulation at 24 h: "all filled" 6.7% against 2.3% filled; one interval excludes zero (lower bound +0.0004).
12. ✓ Close lag: medians 2 / 11 / 23 / 26 minutes. Overtime game lengths 164 against 138 minutes; MLB 158 against 167. Platt slopes 1.05, 1.53, 2.03. Late favourites +3.2% [2.1, 4.3], −1.2% and −1.8%.
13. ✓ Jumps: 225,065 in total; class counts sum to 219,732. ESPN lag median 6 s, with 76% after the trigger.
14. ✓ Cross-venue: 631 games, 1,351 markets, 634,438 minutes; percentiles 0 / 1 / 2¢; 72% and 78% inside the spread; 0.09% crossing by more than 3¢; lead-lag 0.31 (0.08) and 0.13 (0.05); Brier 0.1973 against 0.1970.
15. ✓ Table 11 model comparisons and trading rules: −18.3% on 89 bets and −2.4% on 369 bets (`models_trade.csv`).
16. ✓ Candles are written only on change: 99.9993% of 38.5 million gaps.
17. ✓ The NHL clock counts up in ESPN data, as `rem_sql` assumes.
18. ✓ `expected_expiration_time` equals start + 3 h, independent of overtime. It does not leak, but see minor 5.

**Not reproduced or contradicted (✗):**
- ✗ The NBA holdout numbers in Table 11 and §5.7 differ from the single-look values recorded on 2026-12-10 (+0.0197 and −14.4% on 96 bets). The cause is untraced (M5).
- ✗ The Figure 1 caption's claim about which buckets lose more than the fee is false for two buckets (M2).
- ✗ The Bürgi et al. maker return of −9.6% does not match the cited CESifo version, which reports −11.99% (minor 17).
- ✗ "Exchange makers earn the premium" is not supported as a role effect: maker-held and taker-held underdogs earn the same gross returns (M3).
- ✗ The 2026 favourite premium is not significant event-weighted (−0.94% [−2.11, +0.27]) or with the top 1% of games trimmed (M2). This is not a reproduction failure, but it contradicts the abstract's framing.
