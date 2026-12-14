"""Modest top-up of the 2024-25 (training-period) sample: extra events, hourly candles and full trade tapes.

Why: the original stratified sample (data/structure/sample.parquet) has only ~420 events that closed before 2026,
so every train/test comparison is lopsided. This script draws additional 2024-25 events from the same settled
universe (data/structure/universe.parquet) with the same design as models/structure/sample.py:
  * eligible: settled binary market, lifetime volume >= 100 contracts, close_time < 2026-01-01, event not already
    in the original sample;
  * events drawn without replacement with weight 1 + log(1 + life in days) (Efraimidis-Spirakis), as in sample.py;
  * at most EV_CAP_NEW new events per series, at most MK_CAP markets per event (random), category round-robin up to
    TARGET_NEW markets per category;
  * every top-up market gets hourly candles and its trade tape (newest first, at most MAX_PAGES pages of 1,000).
Public, unauthenticated endpoints only; rate <= 2 requests/s (shared IP with two recorders).

    .venv/Scripts/python papers/makers-horizon/code/topup.py draw
    .venv/Scripts/python papers/makers-horizon/code/topup.py fetch      # resumable
Outputs (git-ignored, raw data is not redistributed):
    papers/makers-horizon/data/topup_sample.parquet
    papers/makers-horizon/data/candles60/part-*.parquet, trades/part-*.parquet, trades_meta.csv
"""
from __future__ import annotations

import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "models" / "structure"))
from kalshi_backfill import candle_rows, trade_rows  # noqa: E402
from pmlab.kalshi import Kalshi, iso_to_ts  # noqa: E402
from pmlab.store import CANDLE_SCHEMA, TRADE_SCHEMA, PartWriter  # noqa: E402

SRC = ROOT / "data" / "structure"
OUT = Path(__file__).resolve().parents[1] / "data"
SEED = 20261214
EV_CAP_NEW = 25
MK_CAP = 4
TARGET_NEW = 300
MAX_PAGES = 5
RATE = 2.0


def draw():
    rng = np.random.default_rng(SEED)
    u = pd.read_parquet(SRC / "universe.parquet")
    s0 = pd.read_parquet(SRC / "sample.parquet")
    el = u[(u.volume >= 100) & (u.close_time < "2026-01-01") & ~u.event_ticker.isin(set(s0.event_ticker))]
    ev = el.groupby(["cat", "series", "event_ticker"]).agg(life=("life_d", "max")).reset_index()
    ev["w"] = 1 + np.log1p(ev.life.clip(lower=0))
    ev["u"] = rng.random(len(ev)) ** (1 / ev.w)
    ev = ev.sort_values("u", ascending=False).groupby("series").head(EV_CAP_NEW)
    nmk = el.groupby("event_ticker").size().to_dict()
    picks = []
    for cat, g in ev.groupby("cat"):
        g = g.assign(rk=g.groupby("series").cumcount()).sort_values(["rk", "u"], ascending=[True, False])
        n = 0
        for r in g.itertuples():
            picks.append(r.event_ticker)
            n += min(MK_CAP, nmk[r.event_ticker])
            if n >= TARGET_NEW:
                break
    sm = el[el.event_ticker.isin(set(picks))]
    sm = sm.assign(r=rng.random(len(sm))).sort_values("r").groupby("event_ticker").head(MK_CAP).drop(columns="r")
    sm = sm.assign(want_trades=True, stratum="topup2425")
    OUT.mkdir(parents=True, exist_ok=True)
    sm.to_parquet(OUT / "topup_sample.parquet")
    print(f"top-up: {len(sm):,} markets, {sm.event_ticker.nunique():,} events, {sm.series.nunique()} series")
    print(sm.groupby("cat").agg(markets=("ticker", "size"), events=("event_ticker", "nunique"),
                                life_med=("life_d", "median")).to_string())


def ts_of(x) -> int:
    return int(pd.Timestamp(x).timestamp())


def fetch():
    from fetch import candles, trades  # models/structure/fetch.py (imported, not modified)
    s = pd.read_parquet(OUT / "topup_sample.parquet")
    k = Kalshi(rate=RATE, auth=False)
    cutoff = iso_to_ts(k.cutoff()["trades_created_ts"])
    wc = PartWriter(OUT / "candles60", CANDLE_SCHEMA, delta_cols=("ts",), rows_per_part=500_000)
    wt = PartWriter(OUT / "trades", TRADE_SCHEMA, delta_cols=("ts_us",), rows_per_part=500_000)
    done_c, done_t = wc.done_keys(), wt.done_keys()
    todo = [r for r in s.itertuples() if r.ticker not in done_c or r.ticker not in done_t]
    print(f"{len(s)} markets, {len(todo)} to fetch", flush=True)
    meta_f = OUT / "trades_meta.csv"
    lock, n, t0 = threading.Lock(), 0, time.time()

    def job(r):
        c = candles(k, r, cutoff) if r.ticker not in done_c else None
        tr, trunc = trades(k, r, cutoff, MAX_PAGES) if r.ticker not in done_t else (None, None)
        return r, c, tr, trunc

    with ThreadPoolExecutor(max_workers=2) as ex:
        futs = [ex.submit(job, r) for r in todo]
        for f in as_completed(futs):
            try:
                r, c, tr, trunc = f.result()
            except Exception as e:  # noqa: BLE001
                print(f"failed: {e}", flush=True)
                continue
            with lock:
                if c is not None:
                    wc.add(r.ticker, candle_rows(r.ticker, c))
                if tr is not None:
                    wt.add(r.ticker, trade_rows(r.ticker, tr))
                    oldest = min((t["created_time"] for t in tr), default="")
                    new = not meta_f.exists()
                    with open(meta_f, "a") as fh:
                        if new:
                            fh.write("ticker,n_trades,truncated,oldest\n")
                        fh.write(f"{r.ticker},{len(tr)},{int(trunc)},{oldest}\n")
                n += 1
                if n % 100 == 0:
                    wc.flush()
                    wt.flush()
                    print(f"  {n}/{len(todo)} {time.time() - t0:.0f}s", flush=True)
    wc.flush()
    wt.flush()
    print("done", flush=True)


if __name__ == "__main__":
    {"draw": draw, "fetch": fetch}[sys.argv[1]]()
