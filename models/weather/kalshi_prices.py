"""Download Kalshi hourly (or 1-min) bid/ask candles and/or trades for weather series.

    .venv/Scripts/python models/weather/kalshi_prices.py candles KXHIGHNY KXHIGHCHI --since 2025-01-01
    .venv/Scripts/python models/weather/kalshi_prices.py candles KXHIGHTBOS --since 2026-06-01 --every 2
    .venv/Scripts/python models/weather/kalshi_prices.py trades  KXHIGHTBOS --since 2026-06-01

candles -> data/weather/kalshi/candles60/series=<S>/part-*.parquet   (store.CANDLE_SCHEMA; ts = period END)
trades  -> data/weather/kalshi/trades/series=<S>/part-*.parquet      (store.TRADE_SCHEMA)
Resumable (tickers already stored are skipped). Public endpoints only, rate 4 req/s.
`--every N` keeps only events whose date ordinal % N == 0 (systematic day sampling).
"""
from __future__ import annotations

import argparse
import sys

import pandas as pd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import WD, load_markets  # noqa: E402
from kalshi_backfill import candle_rows, trade_rows  # noqa: E402
from pmlab.kalshi import Kalshi, iso_to_ts  # noqa: E402
from pmlab.store import CANDLE_SCHEMA, TRADE_SCHEMA, PartWriter  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["candles", "trades"])
    ap.add_argument("series", nargs="+")
    ap.add_argument("--since", default="2025-01-01")
    ap.add_argument("--until", default="2026-12-31")
    ap.add_argument("--every", type=int, default=1)
    ap.add_argument("--period", type=int, default=60)
    ap.add_argument("--rate", type=float, default=2.5)
    ap.add_argument("--dates-file", help="parquet with columns series,date: only these events")
    ap.add_argument("--last-hours", type=float, default=0, help="only the last N hours before close (+10 min)")
    ap.add_argument("--subdir", help="override output folder name")
    a = ap.parse_args()
    k = Kalshi(rate=a.rate, auth=False)
    cutoff = iso_to_ts(k.cutoff()["market_settled_ts"])
    for s in a.series:
        d = load_markets([s])
        d = d[(d.date >= a.since) & (d.date <= a.until) & d.result.isin(["yes", "no"])]
        if a.every > 1:
            d = d[d.date.map(lambda x: x.toordinal() % a.every == 0)]
        if a.dates_file:
            want = pd.read_parquet(a.dates_file)
            d = d[d.date.isin(set(pd.to_datetime(want[want.series == s].date)))]
        sub = a.subdir or ("candles60" if a.period == 60 else f"candles{a.period}")
        schema = CANDLE_SCHEMA if a.what == "candles" else TRADE_SCHEMA
        w = PartWriter(WD / "kalshi" / (sub if a.what == "candles" else "trades") / f"series={s}", schema,
                       delta_cols=("ts",) if a.what == "candles" else ("ts_us",), rows_per_part=1_000_000)
        done = w.done_keys()
        d = d[~d.ticker.isin(done)]
        print(s, "markets to fetch", len(d), flush=True)
        n = 0
        def one_event(ev, g):
                settled = g.settlement_ts.max().timestamp()
                o, c = int(g.open_time.min().timestamp()), int(g.close_time.max().timestamp()) + 600
                if a.last_hours:
                    o = max(o, c - 600 - int(a.last_hours * 3600))
                if a.what == "candles" and settled >= cutoff:
                    # the event endpoint returns at most ~5000 candles summed over the event's markets: chunk the window
                    step = max(60 * a.period, (4800 // max(1, len(g))) * 60 * a.period)
                    acc: dict[str, list] = {}
                    t = o
                    while t < c:
                        j = k.get(f"/series/{s}/events/{ev}/candlesticks", start_ts=t, end_ts=min(c, t + step),
                                  period_interval=a.period)
                        if j:
                            for tk, cs in zip(j["market_tickers"], j["market_candlesticks"]):
                                acc.setdefault(tk, []).extend(cs)
                        t += step
                    for tk, cs in acc.items():
                        if tk in set(g.ticker):
                            w.add(tk, candle_rows(tk, cs))
                else:
                    for _, m in g.iterrows():
                        hist = m.settlement_ts.timestamp() < cutoff
                        if a.what == "candles":
                            cs = k.candles(s, m.ticker, o if a.last_hours else int(m.open_time.timestamp()),
                                           int(m.close_time.timestamp()) + 600, historical=hist, period=a.period)
                            w.add(m.ticker, candle_rows(m.ticker, cs))
                        else:
                            tr = list(k.trades(m.ticker, historical=hist))
                            if not hist and m.open_time.timestamp() < cutoff:
                                tr += list(k.trades(m.ticker, historical=True))
                            w.add(m.ticker, trade_rows(m.ticker, tr))

        for ev, g in d.groupby("event_ticker", sort=True):
            try:
                one_event(ev, g)
            except Exception as e:  # noqa: BLE001 - keep going; the event is retried on the next run
                print(s, ev, "failed:", str(e)[:120], flush=True)
                continue
            n += 1
            if n % 10 == 0:
                print(s, n, "events", flush=True)
                w.flush()
        w.flush()


if __name__ == "__main__":
    main()
