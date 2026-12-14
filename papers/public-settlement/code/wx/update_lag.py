"""Does the Kalshi ladder react to NBM runs with a lag? (1-minute live-tier candles, Oct 15 2026+)

    .venv/Scripts/python models/weather/update_lag.py [--series ...] [--avail-min 75]

For each daily-high event and each NBM run r whose day-D max (TXN) is available, compute the change in our
NBM bracket probability vs the previous run (dp = p_r - p_{r-1}; Normal(TXN, 1.1*sqrt(XND^2+1.5^2))).
Market mid changes are measured in windows relative to the assumed release time a_r = runtime + avail-min:
before [-120,-5] min, after [0,+15], [+15,+60], [+60,+180]. Regress d(mid) on dp per window (event-clustered
bootstrap). A positive slope AFTER release that is comparable to the total says the market lags NBM.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SERIES_CLI, OW, load_markets  # noqa: E402
from nbm_model import load_nbs  # noqa: E402
from prices import boot_ci, load_candles  # noqa: E402

WIN = {"pre[-120,-5]": (-120, -5), "post[0,15]": (0, 15), "post[15,60]": (15, 60), "post[60,180]": (60, 180)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", nargs="*", default=["KXHIGHNY", "KXHIGHCHI", "KXHIGHMIA", "KXHIGHLAX", "KXHIGHAUS",
                                                     "KXHIGHDEN", "KXHIGHPHIL"])
    ap.add_argument("--avail-min", type=int, default=75)
    a = ap.parse_args()
    m = load_markets(a.series)
    m = m[(m.date >= "2026-10-15") & m.y.notna()]
    c = load_candles(a.series, subs=("candles1",))
    c = c[c.ticker.isin(set(m.ticker))].copy()
    c["mid"] = (c.bid_c + c.ask_c) / 2
    c.loc[(c.bid_c <= 0) | (c.ask_c >= 1), "mid"] = np.nan
    cby = {t: g.sort_values("ts") for t, g in c.groupby("ticker")}
    rows = []
    for s in a.series:
        icao = "K" + SERIES_CLI[s]
        nbs = load_nbs(icao)
        nbs = nbs[nbs.txn.notna()]
        ms = m[m.series == s]
        for D, g in ms.groupby("date"):
            dD = pd.Timestamp(D).tz_localize("UTC")
            r = nbs[nbs.ftime == dD + pd.Timedelta(days=1)].sort_values("runtime")
            if len(r) < 2:
                continue
            sig = 1.1 * np.sqrt(r.xnd.values ** 2 + 1.5 ** 2)
            for mk in g.itertuples(index=False):
                lo, hi = mk.lo, mk.hi
                up = np.where(np.isinf(hi), 1.0, norm.cdf((hi + 0.5 - r.txn.values) / sig))
                dn = np.where(np.isinf(lo), 0.0, norm.cdf((lo - 0.5 - r.txn.values) / sig))
                p = up - dn
                cg = cby.get(mk.ticker)
                if cg is None:
                    continue
                ts = cg.ts.values
                mid = cg.mid.values
                for k in range(1, len(r)):
                    at = int(r.runtime.iloc[k].timestamp()) + 60 * a.avail_min
                    if at < mk.open_time.timestamp() + 1800 or at > mk.close_time.timestamp() - 3600:
                        continue

                    def mid_at(t):
                        i = np.searchsorted(ts, t, side="right") - 1
                        return mid[i] if i >= 0 else np.nan
                    rec = {"event_ticker": mk.event_ticker, "ticker": mk.ticker, "run": r.runtime.iloc[k],
                           "dp": p[k] - p[k - 1], "p": p[k], "m0": mid_at(at)}
                    for w, (x0, x1) in WIN.items():
                        rec[w] = mid_at(at + 60 * x1) - mid_at(at + 60 * x0)
                    rows.append(rec)
    d = pd.DataFrame(rows).dropna()
    d = d[d.dp.abs() > 0.02]
    d.to_parquet(OW / "update_lag.parquet", index=False)
    print(f"run-bracket pairs with |dp|>2pp: {len(d)}, events {d.event_ticker.nunique()}")
    for w in WIN:
        sl = lambda x: np.polyfit(x.dp, x[w], 1)[0]
        lo, hi = boot_ci(d.reset_index(drop=True), sl, n=300)
        print(f"  {w:14s}: slope d(mid)/dp = {sl(d):+.3f} [{lo:+.3f},{hi:+.3f}]  mean |dmid| {d[w].abs().mean()*100:.2f}c")
    d["gap"] = d.p - d.m0
    for w in ("post[0,15]", "post[15,60]", "post[60,180]"):
        sl = lambda x: np.polyfit(x.gap, x[w], 1)[0]
        lo, hi = boot_ci(d.reset_index(drop=True), sl, n=300)
        print(f"  convergence to NBM, {w}: slope d(mid)/(p_nbm - mid) = {sl(d):+.3f} [{lo:+.3f},{hi:+.3f}]")


if __name__ == "__main__":
    main()
