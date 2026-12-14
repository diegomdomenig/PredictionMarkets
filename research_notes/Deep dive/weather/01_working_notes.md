# Weather deep dive: working notes (2026-12-13)

## Data pipeline (all free, public, unauthenticated)
- Kalshi series list (624 Climate & Weather series) -> `data/weather/series_climate.json`. All weather series
  have `fee_type = quadratic`, multiplier 1: taker fee only, **no maker fee** (series that charge makers say
  `quadratic_with_maker_fees`).
- Kalshi market metadata incl. `expiration_value` for every daily/hourly temperature series
  (`models/weather/kalshi_meta.py`).
- IEM: CLI daily climate reports 2024-2026 for 25 stations; NBM text (NBS, with TXN and its SD XND) runs
  2024-12..2026-12; ASOS METAR with raw text (T-group tenths C, 6-h max/min groups) 2025-2026.
- TWC portal (weather.com/kalshi): the page calls `/kalshi/api/climate/primary?date=` and
  `/kalshi/api/climate/primary/history?icao=&date=`; history has every report received (raw CLI text),
  preliminary -> official timeline, and source labels.
- Polymarket gamma + data-api price history (only retained from about 2026-10-10 onward).

## Rate limits (practical)
- Kalshi public API is shared by three agents on one IP; historical per-market candle calls ran at
  ~0.2-0.4 calls/s effective because of 429 backoff. Live-tier event candlesticks (markets settled after the
  historical cutoff 2026-10-14) return all brackets in one call, but at most ~5000 candles per call summed
  over markets: 1-minute data must be chunked (~13 h per call for a 6-bracket ladder).
- IEM throttles heavy month-long MOS queries ("Too many requests"): ~10 min per station for 2 years of NBS.

## Facts established
1. Settlement value = NWS CLI value, before and after the TWC switch. 15,271 events 2025-2026 matched:
   mismatch 0.13% (NWS era) and 0.07% (TWC era, 2 of 2,856 highs, 0 of 2,855 lows).
   TWC portal labels the source of every value "cli". The TWC switch did not change the number.
2. Mismatches are idiosyncratic: KXHIGHMIA-26AUG29 paid 90 while the CLI says 85 (TWC finalized 90 at 11:00Z;
   a later report said 85 and was ignored, "afterFinal"); KXHIGHTHOU-26DEC04 settled 86 eight days late while
   CLI/TWC said 88 (exchange discretion). Earlier NWS-era mismatches are mostly corrected CLIs (CCA).
3. TWC timeline (707 station-days): preliminary CLI "valid as of 4/5 PM" issued ~17:30 ET median;
   its high equals the final in 82%; the full CLI arrives ~03:00 ET; TWC finalizes ~08:00 ET; Kalshi settles
   ~08:10 ET (median), 90% by ~10 ET.
4. Kalshi CLI value vs Polymarket-style value (max of routine hourly METAR T-groups, local clock day) at the
   same station: Kalshi high is >= 1 F above in 50-66% of days (NYC 55%, MIA 66%, AUS 63%, MDW 50%).
5. DST/LST window: in daylight time the CLI day ends 00:59 local; trading ends 23:59. On ~9% of DST days
   the LST-day minimum is set in that post-close hour (hourly obs; NYC 11%, MDW 13%, PHL 13%, DEN 12%).
6. The market does not react to NBM text runs (slope of mid change on NBM probability change ~0 before and
   after release) and is sharper than our NBM-based model in 2026 (NYC T1 log loss 0.355 vs 0.451).
7. Correction to fact 3: on the full TWC sample (1,018 station-days, 831 afternoon partial CLIs) the preliminary
   high equals the final in 93.5% (final higher 6%); the low equals the final in 82% (final lower 17%).
8. Cross-venue basis (MIA/LAX, 27 events): each venue prices its own definition better than the other venue's
   price implies. Kalshi-at-touch trades toward the Polymarket-implied fair: +0.35c [-5.9,+6.6]. Reverse
   (Polymarket toward Kalshi-implied): -3.0c at edge>=5c. Dead.
9. Intraday nowcast caveat: in test, model p<2% brackets settled YES 11% (11-14h). Likely the CLI high (1/5-min
   ASOS) exceeds the hourly-METAR running max more often than the GBM learned. The pre-day verdict is robust; the
   intraday verdict is "our free nowcast loses".
10. Forward logger `twc_portal.py snapshot` ran once on 2026-12-13 (49 preliminary values saved to
    data/weather/twc/snapshots/). Proposed schedule: every 15 min, 16:00-10:00 ET.
11. H-W6 holdout (pre-registered rule: first 16:00-23:30 LST snapshot with mid in (0.02,0.10], buy YES at ask) on
    KXHIGHAUS, the only holdout series downloaded in time: n=18, realised 0/18, -6.87c [-7.99,-5.69]. FAILED -> dead.
12. Maker sim on KXHIGHAUS (58 events): pessimistic -0.91c [-1.45,-0.35], optimistic -0.21c. Basis on AUS+LAX+MIA
    (101 events): taker vs Polymarket-implied fair +1.19c [-1.54,+3.44]. Both dead.
13. Background downloads stopped at hand-back (Kalshi live candles done for NY/CHI/MIA/LAX/AUS; Polymarket to ~Nov 5;
    NBS for most stations). Re-run commands are in the report, section 8.
