"""Backfill Kalshi settled sports markets: metadata, every trade (with taker side), 1-min candles.

Resumable: re-running skips markets already stored. Safe to run daily to pick up new settlements.

    .venv/Scripts/python scripts/kalshi_backfill.py                 # default series list
    .venv/Scripts/python scripts/kalshi_backfill.py KXNBAGAME KXNHLGAME
    .venv/Scripts/python scripts/kalshi_backfill.py --no-candles --limit 20 KXNBAGAME
"""
from __future__ import annotations

import argparse
import logging
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pmlab import DATA, single_instance  # noqa: E402
from pmlab.kalshi import Kalshi, iso_to_ts  # noqa: E402
from pmlab.store import CANDLE_SCHEMA, TRADE_SCHEMA, PartWriter, px, qty  # noqa: E402

DEFAULT_SERIES = [
    # US majors
    "KXNBAGAME", "KXNFLGAME", "KXNHLGAME", "KXMLBGAME", "KXNCAAFGAME", "KXNCAAMBGAME", "KXWNBAGAME",
    # Soccer (top European leagues + UCL + MLS)
    "KXEPLGAME", "KXUCLGAME", "KXLALIGAGAME", "KXSERIEAGAME", "KXBUNDESLIGAGAME", "KXLIGUE1GAME",
    "KXMLSGAME", "KXUELGAME",
]

OUT = DATA / "kalshi"
log = logging.getLogger("kalshi_backfill")

META_FIELDS = ["ticker", "event_ticker", "title", "yes_sub_title", "no_sub_title", "market_type",
               "status", "result", "open_time", "close_time", "expected_expiration_time",
               "settlement_ts", "occurrence_datetime", "volume_fp", "open_interest_fp",
               "settlement_value_dollars", "price_level_structure", "rules_primary", "rules_secondary",
               "can_close_early", "early_close_condition"]


def save_meta(series: str, markets: list[dict]) -> None:
    folder = OUT / "markets"
    folder.mkdir(parents=True, exist_ok=True)
    cols = {f: [None if m.get(f) is None else str(m.get(f)) for m in markets] for f in META_FIELDS}
    cols["series"] = [series] * len(markets)
    cols["historical"] = [bool(m.get("_historical")) for m in markets]
    pq.write_table(pa.table(cols), folder / f"{series}.parquet", compression="zstd", compression_level=9)


def trade_rows(ticker: str, trades: list[dict]) -> dict[str, list]:
    seen, rows = set(), {f.name: [] for f in TRADE_SCHEMA}
    for t in trades:
        if t["trade_id"] in seen:
            continue
        seen.add(t["trade_id"])
        rows["ticker"].append(ticker)
        rows["ts_us"].append(iso_to_us(t["created_time"]))
        rows["yes_px"].append(px(t["yes_price_dollars"]))
        rows["count"].append(qty(t["count_fp"]))
        rows["taker_yes"].append(t.get("taker_outcome_side", t.get("taker_side")) == "yes")
        rows["taker_ask"].append(t.get("taker_book_side") == "ask")
        rows["block"].append(bool(t.get("is_block_trade")))
    return rows


def iso_to_us(s: str) -> int:
    # '2026-12-09T05:24:21.247001Z' -> microseconds; fast path avoids datetime overhead
    from datetime import datetime
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() * 1_000_000)


def candle_rows(ticker: str, candles: list[dict]) -> dict[str, list]:
    rows = {f.name: [] for f in CANDLE_SCHEMA}
    seen = set()
    for c in sorted(candles, key=lambda c: c["end_period_ts"]):
        if c["end_period_ts"] in seen:
            continue
        seen.add(c["end_period_ts"])
        b, a, p = c.get("yes_bid") or {}, c.get("yes_ask") or {}, c.get("price") or {}
        rows["ticker"].append(ticker)
        rows["ts"].append(c["end_period_ts"])
        # live endpoint uses "<x>_dollars"/"<x>_fp"; historical endpoint uses bare names
        def f(d, name, suffix="_dollars"):
            v = d.get(name + suffix)
            return d.get(name) if v is None else v
        for pre, d in (("bid", b), ("ask", a), ("px", p)):
            for k in "ohlc":
                rows[f"{pre}_{k}"].append(px(f(d, {"o": "open", "h": "high", "l": "low", "c": "close"}[k])))
        rows["px_mean"].append(px(f(p, "mean")))
        rows["volume"].append(qty(f(c, "volume", "_fp") or 0))
        rows["oi"].append(qty(f(c, "open_interest", "_fp") or 0))
    return rows


def process_market(k: Kalshi, series: str, m: dict, cutoff_ts: int, want_trades: bool, want_candles: bool):
    tk, hist = m["ticker"], m["_historical"]
    open_ts, close_ts = iso_to_ts(m["open_time"]), iso_to_ts(m["close_time"])
    straddles = not hist and open_ts < cutoff_ts
    trades = candles = None
    if want_trades:
        trades = list(k.trades(tk, historical=hist))
        if straddles:
            trades += list(k.trades(tk, historical=True))
    if want_candles:
        end = close_ts + 600
        if hist:
            candles = k.candles(series, tk, open_ts, end, historical=True)
        else:
            candles = k.candles(series, tk, max(open_ts, cutoff_ts) if straddles else open_ts, end, historical=False)
            if straddles:
                candles += k.candles(series, tk, open_ts, cutoff_ts, historical=True)
    return tk, trades, candles


def run_series(k: Kalshi, series: str, cutoff_ts: int, args) -> None:
    t0 = time.time()
    markets: dict[str, dict] = {}
    for m in k.markets(series, historical=True):
        m["_historical"] = True
        markets[m["ticker"]] = m
    for m in k.markets(series, historical=False, status="settled"):
        if m["ticker"] not in markets:
            m["_historical"] = False
            markets[m["ticker"]] = m
    mlist = sorted(markets.values(), key=lambda m: m["close_time"])
    save_meta(series, mlist)

    tw = PartWriter(OUT / "trades" / f"series={series}", TRADE_SCHEMA, delta_cols=("ts_us",))
    cw = PartWriter(OUT / "candles" / f"series={series}", CANDLE_SCHEMA, delta_cols=("ts",))
    done_t = tw.done_keys() if args.trades else None
    done_c = cw.done_keys() if args.candles else None
    todo = [m for m in mlist
            if (args.trades and m["ticker"] not in done_t) or (args.candles and m["ticker"] not in done_c)]
    if args.limit:
        todo = todo[-args.limit:]
    log.info("%s: %d settled markets, %d to fetch", series, len(mlist), len(todo))

    lock = threading.Lock()
    n_done = n_trades = 0
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(process_market, k, series, m, cutoff_ts,
                          args.trades and m["ticker"] not in done_t,
                          args.candles and m["ticker"] not in done_c) for m in todo]
        for f in as_completed(futs):
            try:
                tk, trades, candles = f.result()
            except Exception as e:  # noqa: BLE001 - log and continue; market retried next run
                log.error("%s: market failed: %s", series, e)
                continue
            with lock:
                if trades is not None:
                    tw.add(tk, trade_rows(tk, trades))
                    n_trades += len(trades)
                if candles is not None:
                    cw.add(tk, candle_rows(tk, candles))
                n_done += 1
                if n_done % 100 == 0:
                    log.info("%s: %d/%d markets, %d trades, %.0fs", series, n_done, len(todo), n_trades,
                             time.time() - t0)
    tw.flush()
    cw.flush()
    log.info("%s: finished %d markets, %d trades in %.0fs", series, n_done, n_trades, time.time() - t0)


def main():
    _lock = single_instance("kalshi_backfill")  # noqa: F841
    ap = argparse.ArgumentParser()
    ap.add_argument("series", nargs="*")
    ap.add_argument("--no-trades", dest="trades", action="store_false")
    ap.add_argument("--no-candles", dest="candles", action="store_false")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--rate", type=float, default=15.0, help="requests per second")
    ap.add_argument("--limit", type=int, default=0, help="only the N most recent unfetched markets per series")
    ap.add_argument("--no-auth", dest="auth", action="store_false", help="unsigned requests (lower IP limits)")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(OUT / "backfill.log")])
    k = Kalshi(rate=args.rate, auth=args.auth)
    available = {s["ticker"] for s in k.sports_series()}
    series = args.series or DEFAULT_SERIES
    missing = [s for s in series if s not in available]
    if missing:
        log.warning("not found on Kalshi, skipping: %s", missing)
    cutoff_ts = iso_to_ts(k.cutoff()["trades_created_ts"])
    for s in series:
        if s in available:
            run_series(k, s, cutoff_ts, args)


if __name__ == "__main__":
    main()
