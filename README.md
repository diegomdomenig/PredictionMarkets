# Prediction market sports alpha — research lab

Test plan and literature review: [reports/Sports prediction market alpha.md](reports/Sports%20prediction%20market%20alpha.md)
(research notes in `research_notes/`).

## Setup

```
uv venv .venv && uv pip install --python .venv requests cryptography python-dotenv websockets pandas pyarrow duckdb
.venv/Scripts/python scripts/test_keys.py      # checks Novig + Kalshi credentials (never prints secrets)
```

Credentials (git-ignored): `.env` holds `NOVIG_API_KEY_ID`, `KALSHI_API_KEY_ID`; private keys in `secrets/`.
The Novig key is a **paper** key: the paper exchange is a separate play-money book. Real Novig data comes
from the unauthenticated `/v3/public/...` endpoints on api.novig.com.

## Data collection

| Script | What | Schedule |
|---|---|---|
| `scripts/kalshi_backfill.py` | Settled sports markets: metadata + rules, every trade (taker side), 1-min bid/ask candles. Resumable. | daily (incremental) |
| `scripts/polymarket_daily.py` | Metadata snapshot of all sports markets ending in the last 8 days; 1-min price history for markets ≥ $1k volume (Polymarket keeps 1-min data only ~7 days). | daily |
| `scripts/espn_schedule.py` | ESPN schedule + final scores for the 15 leagues (exact start times; Kalshi has none). | daily |
| `scripts/espn_plays.py` | ESPN play-by-play with wall-clock timestamps for every matched game: game state (period, clock, score) at any moment, exact game end, goal times. | daily |
| `scripts/daily.cmd` | Runs all of the above, then rebuilds the Kalshi-ESPN game table; registered in Windows Task Scheduler as **"PMLab Daily"** at 07:00 (runs at next boot if missed). Log: `data/daily_runner.log`. | |

Remove the scheduled task with: `Unregister-ScheduledTask -TaskName "PMLab Daily"` (PowerShell).

## Storage layout (`data/`, git-ignored)

All Parquet, zstd level 9. Prices are `int16` in 1/10000 $ (divide by 10000); contract counts are integers in
1/100 contract (divide by 100). Timestamps are integers (UTC epoch). ~4.6 bytes per Kalshi trade.

```
data/kalshi/markets/{SERIES}.parquet                     market metadata (strings), result, rules text
data/kalshi/trades/series={SERIES}/part-*.parquet        ticker, ts_us, yes_px, count, taker_yes, taker_ask, block
data/kalshi/candles/series={SERIES}/part-*.parquet       ticker, ts, bid_ohlc, ask_ohlc, px_ohlc, px_mean, volume, oi
data/kalshi/games.parquet                                Kalshi event -> ESPN game (start_ts, teams, final score)
data/espn/games/league={LEAGUE}.parquet                  ESPN schedule + scores
data/espn/plays/league={LEAGUE}/part-*.parquet           espn_id, seq, ts, period, clock, home/away score, scoring, side, type
data/polymarket/markets/date={YYYY-MM-DD}.parquet        daily metadata snapshot (rules, rewards, fees, tokens)
data/polymarket/prices_1m/date={YYYY-MM-DD}/part-*.parquet  token, ts, price, res (res=0: terminal/settlement point)
data/polymarket/state.parquet                            per-token last fetched ts (incremental)
```

Query directly with DuckDB, e.g.
`select * from 'data/kalshi/trades/*/*.parquet' where ticker = 'KXNBAGAME-26DEC08SASMEM-SAS'`.
Polymarket price rows can repeat across days after an interrupted run: dedupe on `(token, ts)`.

Kalshi notes: `taker_yes` ⇔ the taker bought YES (equivalently `taker_ask` is false — the two flags are
redundant). Data before the rolling cutoff (`/historical/cutoff`) is served from `/historical/*` endpoints,
whose candle fields lack the `_dollars`/`_fp` suffixes. Kalshi does not expose game start times: use ESPN.

## Analyses

Outputs (CSV + logs) go to `analysis/output/`. All CIs are bootstraps over games.

- `analysis/h1_maker_taker.py` — H1: taker vs maker returns by price and phase (pre / in / last 30 / last 10
  min before close), gross and after fees.
- `analysis/h2_late_calibration.py` — H2: Platt calibration and buy-at-ask edge at fixed horizons before close
  and relative to the ESPN start; fresh quotes only.
- `analysis/h5_late_favorite_oos.py` — late-favourite effect with an elapsed-time trigger, train 2025 / test 2026.
- `analysis/h6_game_state.py` — taker returns by real game state from ESPN play-by-play (time left in
  regulation, overtime, after the final whistle), plus the late-favourite out-of-sample test.

Caution: Kalshi `close_time` is NOT the end of the game (it is 2-26 min later, median by league), and the end
of a game depends on its outcome (overtime, skipped bottom of the 9th). Horizons measured "before close" leak
the outcome; use ESPN play-by-play for anything in-play (H6).
