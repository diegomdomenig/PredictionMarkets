"""H-W2: calibration of Kalshi weather ladders by price bucket and decision time; taker returns at the touch.

    .venv/Scripts/python models/weather/calibration.py [--series ...]

Uses the same snapshots as compare_market (hourly historical sample + 1-min live tier). Prints:
  - realised frequency vs mid by bucket, per period (train 2025 / test 2026) and decision time group
  - Platt slope (logit y ~ logit mid) with event-clustered bootstrap CI
  - return per $ buying YES at the ask / NO at 1-bid, by bucket, after taker fee (100-lot)
  - ladder overround (sum of asks, sum of bids) and riskless-arb frequency
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prices import DEC_HOURS, boot_ci, snapshots, taker_fee  # noqa: E402

BUCKETS = [0, .03, .07, .15, .3, .5, .7, .85, .93, .97, 1]


def platt(d):
    from sklearn.linear_model import LogisticRegression
    m = np.clip(d.mid.values, .01, .99)
    x = np.log(m / (1 - m)).reshape(-1, 1)
    if d.y.nunique() < 2:
        return np.nan
    return LogisticRegression(C=1e6).fit(x, d.y).coef_[0][0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", nargs="*", default=["KXHIGHNY", "KXHIGHCHI", "KXHIGHMIA", "KXHIGHLAX", "KXHIGHAUS",
                                                     "KXHIGHDEN", "KXHIGHPHIL"])
    ap.add_argument("--hours", nargs="*", type=int)
    a = ap.parse_args()
    hours = DEC_HOURS if not a.hours else {f"h{h:02d}": h for h in a.hours}
    s = snapshots(a.series, hours)
    s = s[s.two_sided]
    s["grp"] = np.where(s.dec.str.contains("D-1|07h"), "pre-day (D-1 16h, D 07h)",
                        np.where(s.dec.str.contains("11h|14h"), "midday (11h, 14h)", "late (17h, 20h)"))
    s["b"] = pd.cut(s.mid, BUCKETS)
    print("snapshots:", len(s), "events:", s.event_ticker.nunique())
    for grp, g0 in s.groupby("grp"):
        print(f"\n=== {grp} ===")
        for per, g in g0.groupby("period"):
            sl = platt(g)
            ci = boot_ci(g, platt, n=200) if len(g) > 300 else (np.nan, np.nan)
            print(f"-- {per}: n={len(g)} events={g.event_ticker.nunique()} Platt slope {sl:.2f} [{ci[0]:.2f},{ci[1]:.2f}]")
            g = g.copy()
            fy, fn = taker_fee(g.ask_c), taker_fee(1 - g.bid_c)
            g["r_yes"] = (g.y - g.ask_c - fy) / g.ask_c
            g["r_no"] = ((1 - g.y) - (1 - g.bid_c) - fn) / (1 - g.bid_c)
            t = g.groupby("b", observed=True).agg(n=("y", "size"), mid=("mid", "mean"), y=("y", "mean"),
                                                  spread=("spread", "mean"), r_yes=("r_yes", "mean"), r_no=("r_no", "mean"))
            print(t.round(3).to_string())
    lad = s.groupby(["event_ticker", "dec"]).agg(n=("ticker", "size"), sa=("ask_c", "sum"), sb=("bid_c", "sum"))
    lad = lad[lad.n >= 5]
    print(f"\nladders: {len(lad)} | sum asks mean {lad.sa.mean():.3f} (<1: {(lad.sa < 1).mean():.2%}) | "
          f"sum bids mean {lad.sb.mean():.3f} (>1: {(lad.sb > 1).mean():.2%})")


if __name__ == "__main__":
    main()
