"""T4: Kalshi Rotten Tomatoes ladders (KXRT + legacy per-film series): calibration and "sell the tails" rules.

    .venv/Scripts/python models/nowcast/rt_calibration.py meta              # all RT series -> markets
    .venv/Scripts/python models/nowcast/rt_calibration.py prices [--max-films 120]
    .venv/Scripts/python models/nowcast/rt_calibration.py report

prices: hourly candles for the last 8 days before close of every strike (event endpoint for live-tier events,
per-market historical endpoint otherwise). Films are taken newest first, up to --max-films.
report: at T-7d, -3d, -1d, -6h, -1h before close: mid, bid, ask per strike -> calibration table by price bucket,
Brier vs outcome, and taker / maker (H14-style, from candles: optimistic = later trade at our price,
pessimistic = later bid/ask through our price) returns of selling YES on strikes priced 3-20c and buying the
complementary low strikes, train (close < 2026-06-01) vs test. No RT data are used.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
from onc import ONC, FACTBASE_CUTOFF  # noqa: E402
from pmlab import DATA  # noqa: E402
from pmlab.kalshi import Kalshi, iso_to_ts  # noqa: E402

OUT = DATA / "nowcast" / "rt"
HORIZONS = {"7d": 7 * 24, "3d": 72, "1d": 24, "6h": 6, "1h": 1}
SPLIT = pd.Timestamp("2026-06-01", tz="UTC")


def meta():
    s = json.loads((DATA / "nowcast" / "series_all.json").read_text())
    rt = [x["ticker"] for x in s if any("rotten" in (so.get("name") or "").lower()
                                         for so in (x.get("settlement_sources") or []))]
    print(len(rt), "RT series")
    from kalshi_pull import pull_meta
    pull_meta(Kalshi(rate=0.7), "rt", rt)


def prices(max_films: int):
    from kalshi_backfill import candle_rows
    from kalshi_pull import event_candles
    m = pd.read_parquet(OUT / "markets.parquet")
    m = m[m.status.isin(["finalized", "settled"]) & (m.volume_fp > 0)]
    ev = m.groupby(["series", "event_ticker"]).agg(close=("close_time", "max"), hist=("historical", "max"),
                                                   vol=("volume_fp", "sum")).reset_index()
    ev = ev.sort_values("close", ascending=False).reset_index(drop=True)
    # all live-tier films (one call each) + an evenly spaced sample of historical films (one call per strike)
    live, hist = ev[~ev["hist"].astype(bool)], ev[ev["hist"].astype(bool)]
    n_h = max(0, max_films - len(live))
    hist = hist.iloc[np.unique(np.linspace(0, len(hist) - 1, min(n_h, len(hist))).astype(int))] if n_h else hist.iloc[:0]
    ev = pd.concat([live, hist])
    print(f"{len(live)} live-tier + {len(hist)} historical films", flush=True)
    k = Kalshi(rate=2)
    path = OUT / "candles_60.parquet"
    old = pd.read_parquet(path) if path.exists() else pd.DataFrame(columns=["ticker"])
    done = set(old.ticker)
    parts = [old]
    for i, r in enumerate(ev.itertuples()):
        tks = m[m.event_ticker == r.event_ticker].ticker.tolist()
        if all(t in done for t in tks):
            continue
        end = iso_to_ts(r.close) + 3600
        start = end - 8 * 86400
        try:
            if not r.hist:
                c = event_candles(k, r.series, r.event_ticker, start, end, 60)
            else:
                cs = []
                for tk in tks:
                    rows = candle_rows(tk, k.candles(r.series, tk, start, end, historical=True, period=60))
                    cs.append(pd.DataFrame(rows))
                c = pd.concat(cs, ignore_index=True)
                for col in [x for x in c.columns if x.startswith(("bid_", "ask_", "px_"))]:
                    c[col] = c[col] / 10_000
                c["volume"] = c["volume"] / 100
        except RuntimeError as e:
            print(f"skip {r.event_ticker}: {e}", flush=True)
            continue
        parts.append(c)
        if (i + 1) % 10 == 0:
            pd.concat(parts, ignore_index=True).to_parquet(path)
            print(f"{i + 1}/{len(ev)} films", flush=True)
    pd.concat(parts, ignore_index=True).to_parquet(path)


def snap(c: pd.DataFrame, m: pd.DataFrame) -> pd.DataFrame:
    rows = []
    cl = m.set_index("ticker").close_ts
    for tk, g in c.groupby("ticker"):
        if tk not in cl.index:
            continue
        g = g.sort_values("ts")
        for h, hrs in HORIZONS.items():
            t = cl[tk] - hrs * 3600
            x = g[g.ts <= t].tail(1)
            if x.empty or (t - x.ts.iloc[0]) > 6 * 3600:
                continue
            b, a = x.bid_c.iloc[0], x.ask_c.iloc[0]
            fut = g[g.ts > t]
            rows.append({"ticker": tk, "h": h, "bid": b, "ask": a,
                         "fut_px_min": fut.px_l.min() if "px_l" in fut else np.nan,
                         "fut_px_max": fut.px_h.max() if "px_h" in fut else np.nan,
                         "fut_bid_max": fut.bid_h.max(), "fut_ask_min": fut.ask_l.min()})
    return pd.DataFrame(rows)


def report():
    m = pd.read_parquet(OUT / "markets.parquet")
    m = m[m.result.isin(["yes", "no"])].copy()
    m["y"] = (m.result == "yes").astype(float)
    # horizons from the SCHEDULED expiration, never from close_time (an early close can leak the outcome)
    m["close_ts"] = m.expected_expiration_time.map(iso_to_ts)
    m["close"] = pd.to_datetime(m.expected_expiration_time, utc=True, format="ISO8601")
    c = pd.read_parquet(OUT / "candles_60.parquet").dropna(subset=["ts"])
    s = snap(c, m).merge(m[["ticker", "event_ticker", "y", "close", "floor_strike"]], on="ticker")
    s = s[(s.bid > 0) | (s.ask < 1)]
    s["two_sided"] = (s.bid > 0) & (s.ask < 1)
    s["mid"] = np.where(s.two_sided, (s.bid + s.ask) / 2, np.nan)
    s["set"] = np.where(s.close < SPLIT, "train", "test")
    s.to_parquet(ONC / "rt_snapshots.parquet")
    print(f"{s.event_ticker.nunique()} films, {s.ticker.nunique()} strikes")
    d = s[s.two_sided]
    d["bucket"] = pd.cut(d.mid, [0, .05, .1, .2, .35, .5, .65, .8, .9, .95, 1])
    print("\nCalibration (two-sided books): realised YES rate vs mid, by horizon and bucket")
    tab = d.groupby(["h", "bucket"], observed=True).agg(n=("y", "size"), films=("event_ticker", "nunique"),
                                                       mid=("mid", "mean"), yes=("y", "mean"))
    print(tab.round(3).to_string())
    print("\nBrier of mid by horizon/set:")
    print(d.groupby(["set", "h"]).apply(lambda x: ((x.mid - x.y) ** 2).mean(), include_groups=False).round(4))
    fee = lambda p: np.ceil(0.07 * 100 * p * (1 - p) - 1e-9) / 100  # noqa: E731
    rows = []
    rng = np.random.default_rng(0)
    for (st, h), g in d.groupby(["set", "h"]):
        for lo, hi in ((0.03, 0.10), (0.10, 0.20), (0.80, 0.90), (0.90, 0.97)):
            x = g[(g.mid >= lo) & (g.mid < hi)]
            if len(x) < 10:
                continue
            # taker: buy NO at (1 - bid) when YES is a longshot, buy YES at ask when YES is a favourite
            longshot = hi <= 0.5
            cost = np.where(longshot, 1 - x.bid, x.ask)
            win = np.where(longshot, 1 - x.y, x.y)
            pnl_t = win - cost - fee(cost)
            # maker: rest at the inside (sell YES at ask = buy NO at 1-ask), fill if price later trades there
            mcost = np.where(longshot, 1 - x.ask, x.bid)
            filled_opt = np.where(longshot, x.fut_px_max >= x.ask, x.fut_px_min <= x.bid)
            filled_pes = np.where(longshot, x.fut_bid_max > x.ask, x.fut_ask_min < x.bid)
            pnl_m = win - mcost
            ev = pd.DataFrame({"e": x.event_ticker, "t": pnl_t, "c": cost, "m": pnl_m, "mc": mcost,
                               "fo": filled_opt, "fp": filled_pes})
            def ret(df, col, ccol, mask=None):
                df = df if mask is None else df[df[mask]]
                g2 = df.groupby("e")[[col, ccol]].sum()
                if len(g2) < 3:
                    return np.nan, np.nan, np.nan
                bs = [g2.sample(len(g2), replace=True, random_state=int(rng.integers(1e9))).pipe(
                    lambda z: z[col].sum() / z[ccol].sum()) for _ in range(500)]
                return g2[col].sum() / g2[ccol].sum(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)
            t_r = ret(ev, "t", "c")
            mo = ret(ev, "m", "mc", "fo")
            mp = ret(ev, "m", "mc", "fp")
            rows.append({"set": st, "h": h, "bucket": f"{lo:.2f}-{hi:.2f}", "n": len(x),
                         "films": x.event_ticker.nunique(), "yes_rate": x.y.mean(), "mid": x.mid.mean(),
                         "taker_ret": t_r[0], "taker_lo": t_r[1], "taker_hi": t_r[2],
                         "maker_opt": mo[0], "fill_opt": ev.fo.mean(), "maker_pes": mp[0],
                         "maker_pes_lo": mp[1], "maker_pes_hi": mp[2], "fill_pes": ev.fp.mean()})
    out = pd.DataFrame(rows)
    out.to_csv(ONC / "rt_rules.csv", index=False)
    pd.set_option("display.width", 250)
    print("\nRules: longshot buckets = buy NO (sell YES); favourite buckets = buy YES. Return per $ risked.")
    print(out.round(3).to_string(index=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["meta", "prices", "report"])
    ap.add_argument("--max-films", type=int, default=120)
    a = ap.parse_args()
    if a.what == "meta":
        meta()
    elif a.what == "prices":
        prices(a.max_films)
    else:
        report()


if __name__ == "__main__":
    main()
