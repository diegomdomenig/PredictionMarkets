"""Download hourly candles (+ optionally trades) for the stratified market sample.

Input : data/structure/sample.parquet   (from sample.py)
Output: data/structure/candles60/part-*.parquet   hourly candles over each market's life (CANDLE_SCHEMA)
        data/structure/trades/part-*.parquet      trades with taker side (TRADE_SCHEMA), newest first, capped
        data/structure/trades_meta.csv            per market: trades fetched, truncated?, oldest trade ts
Resumable (markets already stored are skipped). Public endpoints only.

    .venv/Scripts/python models/structure/fetch.py --what candles
    .venv/Scripts/python models/structure/fetch.py --what trades --max-pages 10
"""
from __future__ import annotations

import argparse
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from kalshi_backfill import candle_rows, trade_rows  # noqa: E402
from pmlab import DATA, single_instance  # noqa: E402
from pmlab.kalshi import Kalshi, iso_to_ts  # noqa: E402
from pmlab.store import CANDLE_SCHEMA, TRADE_SCHEMA, PartWriter  # noqa: E402

OUT = DATA / "structure"


def ts_of(x) -> int:
    return iso_to_ts(x) if isinstance(x, str) else int(pd.Timestamp(x).timestamp())


def candles(k: Kalshi, r, cutoff: int) -> list[dict]:
    o, c = ts_of(r.open_time), ts_of(r.close_time) + 3600
    if r.tier == "hist":
        return k.candles(r.series, r.ticker, o, c, historical=True, period=60)
    out = k.candles(r.series, r.ticker, max(o, cutoff), c, historical=False, period=60)
    if o < cutoff:
        out += k.candles(r.series, r.ticker, o, cutoff, historical=True, period=60)
    return out


def trades(k: Kalshi, r, cutoff: int, max_pages: int) -> tuple[list[dict], bool]:
    """Newest first. Live-tier markets that opened before the cutoff also have historical trades."""
    paths = ["/historical/trades"] if r.tier == "hist" else (
        ["/markets/trades", "/historical/trades"] if ts_of(r.open_time) < cutoff else ["/markets/trades"])
    out, pages = [], 0
    for path in paths:
        cursor = None
        while pages < max_pages:
            j = k.get(path, ticker=r.ticker, limit=1000, cursor=cursor) or {}
            items = j.get("trades") or []
            out.extend(items)
            pages += 1
            cursor = j.get("cursor")
            if not cursor or not items:
                break
        else:
            return out, True
    return out, False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--what", choices=["candles", "trades"], required=True)
    ap.add_argument("--sample", default=str(OUT / "sample.parquet"))
    ap.add_argument("--rate", type=float, default=3.5)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--max-pages", type=int, default=10)
    ap.add_argument("--lock", default="structure_fetch", help="lock name (run two fetches with different names)")
    args = ap.parse_args()
    _lock = single_instance(args.lock)  # noqa: F841
    k = Kalshi(rate=args.rate, auth=False)
    cutoff = iso_to_ts(k.cutoff()["trades_created_ts"])
    s = pd.read_parquet(args.sample)
    if args.what == "trades" and "want_trades" in s:
        s = s[s.want_trades]
    folder = OUT / ("candles60" if args.what == "candles" else "trades")
    w = PartWriter(folder, CANDLE_SCHEMA if args.what == "candles" else TRADE_SCHEMA, delta_cols=(("ts",) if args.what == "candles" else ("ts_us",)),
                   rows_per_part=1_000_000)
    done = w.done_keys()
    todo = [r for r in s.itertuples() if r.ticker not in done]
    print(f"{args.what}: {len(s)} in sample, {len(todo)} to fetch", flush=True)
    meta_f = OUT / "trades_meta.csv"
    lock, n, t0 = threading.Lock(), 0, time.time()

    def job(r):
        if args.what == "candles":
            return r, candles(k, r, cutoff), None
        tr, trunc = trades(k, r, cutoff, args.max_pages)
        return r, tr, trunc

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(job, r) for r in todo]
        for f in as_completed(futs):
            try:
                r, items, trunc = f.result()
            except Exception as e:  # noqa: BLE001
                print(f"failed: {e}", flush=True)
                continue
            with lock:
                if args.what == "candles":
                    w.add(r.ticker, candle_rows(r.ticker, items))
                else:
                    w.add(r.ticker, trade_rows(r.ticker, items))
                    oldest = min((t["created_time"] for t in items), default="")
                    new = not meta_f.exists()
                    with open(meta_f, "a") as fh:
                        if new:
                            fh.write("ticker,n_trades,truncated,oldest\n")
                        fh.write(f"{r.ticker},{len(items)},{int(trunc)},{oldest}\n")
                n += 1
                if n % 200 == 0:
                    print(f"  {n}/{len(todo)} {time.time() - t0:.0f}s", flush=True)
    w.flush()
    print("done", flush=True)


if __name__ == "__main__":
    main()
