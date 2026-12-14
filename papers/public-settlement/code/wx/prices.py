"""Load Kalshi weather candles and build quote snapshots at fixed decision times (station LST).

snapshots(series, hours) -> one row per (market, decision hour) with bid/ask/mid at that hour.
Candle `ts` is the END of the hour, so the quote "at" t is the close of the candle with ts == t.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CLI_TZ, LST_OFFSET, WD, OW, load_markets  # noqa: E402

DEC_HOURS = {"T0_D-1_11h": -13, "T1_D-1_16h": -8, "T2_07h": 7, "T3_11h": 11, "T4_14h": 14, "T5_17h": 17, "T6_20h": 20}


def load_candles(series: list[str], subs=("candles60", "candles1")) -> pd.DataFrame:
    """Hourly (historical sample) and 1-minute (live tier) candles; a ticker present in 1-min data uses it."""
    out = []
    for sub in subs:
        for s in series:
            p = WD / "kalshi" / sub / f"series={s}"
            if p.exists() and list(p.glob("part-*.parquet")):
                c = pd.concat([pd.read_parquet(f) for f in p.glob("part-*.parquet")], ignore_index=True)
                c["res"] = sub
                out.append(c)
    c = pd.concat(out, ignore_index=True)
    if c.res.nunique() > 1:
        one = set(c.ticker[c.res == "candles1"])
        c = c[(c.res == "candles1") | ~c.ticker.isin(one)]
    for k in ("bid_c", "ask_c", "px_c"):
        c[k] = c[k] / 10_000
    c["volume"] = c["volume"] / 100
    return c


def lst_midnight_utc(date: pd.Series, cli: pd.Series) -> pd.Series:
    off = cli.map(lambda x: LST_OFFSET[CLI_TZ[x]])
    return (pd.to_datetime(date) - pd.to_timedelta(off, unit="h")).dt.tz_localize("UTC")


def snapshots(series: list[str], hours: dict[str, int] = DEC_HOURS, markets: pd.DataFrame | None = None) -> pd.DataFrame:
    m = load_markets(series) if markets is None else markets
    m = m[m.y.notna()].copy()
    m["t0"] = lst_midnight_utc(m.date, m.cli)
    c = load_candles(series)
    c = c[c.ticker.isin(set(m.ticker))]
    c = c.sort_values(["ticker", "ts"])
    rows = []
    for name, h in hours.items():
        t = m[["ticker", "t0"]].copy()
        t["ts"] = ((t.t0 + pd.Timedelta(hours=h) - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(seconds=1)).astype("int64")
        t["dec"] = name
        rows.append(t)
    t = pd.concat(rows)
    c["ts"] = c["ts"].astype("int64")
    # last candle at or before decision ts (candles exist for each hour; asof guards gaps)
    t = t.sort_values("ts")
    c2 = c.sort_values("ts")
    snap = pd.merge_asof(t, c2[["ticker", "ts", "bid_c", "ask_c", "px_c", "volume"]], on="ts", by="ticker",
                         direction="backward", tolerance=12 * 3600)
    snap = snap.merge(m[["ticker", "event_ticker", "series", "date", "cli", "kind", "lo", "hi", "y",
                         "expiration_value", "open_time", "close_time", "volume_fp", "strike_type"]], on="ticker")
    snap["dec_utc"] = pd.to_datetime(snap.ts, unit="s", utc=True)
    snap = snap[(snap.dec_utc >= snap.open_time) & (snap.dec_utc < snap.close_time)]
    snap["two_sided"] = (snap.bid_c > 0) & (snap.ask_c < 1) & (snap.ask_c - snap.bid_c <= 0.20)
    snap["mid"] = (snap.bid_c + snap.ask_c) / 2
    snap["spread"] = snap.ask_c - snap.bid_c
    snap["period"] = np.where(snap.date >= "2026-01-01", "test", "train")
    return snap


def taker_fee(p, contracts: int = 100):
    """Kalshi taker fee per contract for an order of `contracts` at price p (rounded up to the cent per order)."""
    return np.ceil(0.07 * contracts * p * (1 - p) * 100 - 1e-9) / 100 / contracts


def boot_ci(df: pd.DataFrame, stat, cluster: str = "event_ticker", n: int = 500, seed: int = 0):
    rng = np.random.default_rng(seed)
    groups = df.groupby(cluster).indices
    keys = np.array(list(groups))
    vals = []
    for _ in range(n):
        pick = rng.choice(len(keys), len(keys), replace=True)
        idx = np.concatenate([groups[keys[i]] for i in pick])
        vals.append(stat(df.iloc[idx]))
    return np.nanpercentile(vals, [2.5, 97.5])
