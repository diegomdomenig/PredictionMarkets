"""Late-day calibration of Kalshi temperature ladders (1-minute live tier, Oct 15 2026+).

    .venv/Scripts/python models/weather/late_calib.py [--series ...] [--kind high|low]

Snapshots every 30 min from 12:00 to 23:30 LST on the target day. For two-sided brackets (bid>0, ask<1,
spread<=20c), realised frequency vs mid by price bucket and by hour block; taker returns at the ask (YES) and
at 1-bid (NO) after fee; event-clustered CIs for the main cells. This is the "high already set" question:
are near-certain brackets priced too low (or longshots too high) late in the day?
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prices import boot_ci, snapshots, taker_fee  # noqa: E402
from common import OW  # noqa: E402

B = [0, .02, .05, .1, .2, .4, .6, .8, .9, .95, .98, 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", nargs="*", default=["KXHIGHNY", "KXHIGHCHI", "KXHIGHMIA", "KXHIGHLAX", "KXHIGHAUS",
                                                     "KXHIGHDEN", "KXHIGHPHIL", "KXHIGHTATL", "KXHIGHTHOU",
                                                     "KXHIGHTSEA", "KXHIGHTSFO"])
    ap.add_argument("--from-h", type=float, default=12)
    ap.add_argument("--tag", default="main")
    a = ap.parse_args()
    hours = {f"t{h:05.2f}": h for h in np.arange(a.from_h, 24, 0.5)}
    s = snapshots(a.series, hours)
    s = s[(s.date >= "2026-10-15") & s.two_sided].copy()
    s["hh"] = s.dec.str[1:].astype(float)
    s["blk"] = pd.cut(s.hh, [11.9, 15.9, 18.9, 21.9, 24], labels=["12-16", "16-19", "19-22", "22-24"])
    s["b"] = pd.cut(s.mid, B)
    s["r_yes"] = s.y - s.ask_c - taker_fee(s.ask_c)
    s["r_no"] = (1 - s.y) - (1 - s.bid_c) - taker_fee(1 - s.bid_c)
    s.drop(columns=["blk", "b"]).to_parquet(OW / f"late_calib_{a.tag}.parquet", index=False)
    print(f"snapshots {len(s)}, markets {s.ticker.nunique()}, events {s.event_ticker.nunique()}, series {s.series.nunique()}")
    for blk, g in s.groupby("blk", observed=True):
        t = g.groupby("b", observed=True).agg(n=("y", "size"), ev=("event_ticker", "nunique"), mid=("mid", "mean"),
                                              y=("y", "mean"), spread=("spread", "mean"),
                                              yes_c=("r_yes", lambda x: 100 * x.mean()),
                                              no_c=("r_no", lambda x: 100 * x.mean()))
        print(f"\n--- {blk} LST ---")
        print(t.round(3).to_string())
    for lo, hi, side in ((0.02, 0.1, "yes"), (0.0, 0.1, "no"), (0.9, 1.0, "yes"), (0.8, 0.98, "yes"), (0.02, 0.2, "no")):
        g = s[(s.mid > lo) & (s.mid <= hi) & (s.hh >= 16)]
        g = g.sort_values("hh").groupby("ticker").head(1)           # first qualifying snapshot per market
        col = "r_yes" if side == "yes" else "r_no"
        if len(g) > 5:
            ci = boot_ci(g.reset_index(drop=True), lambda x: x[col].mean(), n=300)
            print(f"first snapshot >=16 LST with mid in ({lo},{hi}], buy {side.upper()} at touch: n={len(g)} "
                  f"P&L/contract {100*g[col].mean():+.2f}c [{100*ci[0]:+.2f},{100*ci[1]:+.2f}] realised y {g.y.mean():.3f} mid {g.mid.mean():.3f}")


if __name__ == "__main__":
    main()
