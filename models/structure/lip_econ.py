"""LIP economics from a lip_snapshot.py run: what a resting order would earn in reward, per $ of capital.

Assumption (conservative, stated in the report): every contract resting at the qualifying price levels competes
pro rata, i.e. the existing score of a side = sum over levels from the best bid down to the level where cumulative
size first reaches the target, of size * 0.5^(ticks below the reference price). Our order of S contracts at the
reference price scores S. Side pool = half the market's reward. Reward share = S / (S + existing score).
Capital of a resting bid = S * price (Kalshi collateral for a buy order).

    .venv/Scripts/python models/structure/lip_econ.py                 # latest snapshot
    .venv/Scripts/python models/structure/lip_econ.py --size 1000
Outputs: analysis/output/structure_lip_econ.csv (per market) and a printed summary by series.
"""
from __future__ import annotations

import argparse
import glob
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pmlab import DATA  # noqa: E402

LIP = DATA / "structure" / "lip"
RES = ROOT / "analysis" / "output"


def side_score(lv: pd.DataFrame, target: float, tick=0.01, df_=0.5):
    lv = lv.sort_values("price", ascending=False)
    if lv.empty:
        return np.nan, 0.0, 0.0
    cum = lv["size"].cumsum().values
    ref = lv.price.values[min(int(np.searchsorted(cum, target / 5)), len(lv) - 1)]
    j = min(int(np.searchsorted(cum, target)), len(lv) - 1)
    q = lv.iloc[: j + 1]
    n = np.maximum(0, np.round((ref - q.price.values) / tick))
    return ref, float((q["size"].values * df_ ** n).sum()), float(cum[-1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=float, default=1000.0, help="our resting size per side (contracts)")
    ap.add_argument("--snap", default=None)
    args = ap.parse_args()
    pd.set_option("display.width", 250)
    summ_f = sorted(glob.glob(str(LIP / "summary_*.parquet")))[-1] if args.snap is None else str(LIP / f"summary_{args.snap}.parquet")
    snap = Path(summ_f).stem.split("_", 1)[1]
    s = pd.read_parquet(summ_f)
    b = pd.read_parquet(LIP / f"books_{snap}.parquet")
    rows = []
    for r in s.itertuples():
        bk = b[b.ticker == r.market_ticker]
        for side in ("yes", "no"):
            ref, score, depth = side_score(bk[bk.side == side], r.target_size)
            if not np.isfinite(ref) or ref <= 0.02 or ref >= 0.98:
                continue          # one-sided / pinned books: skip (snapshots there are mostly excluded)
            share = args.size / (args.size + score)
            usd = 0.5 * r.reward_per_day * share
            cap = args.size * ref
            rows.append(dict(market=r.market_ticker, series=r.series_ticker, side=side, ref=ref,
                             reward_day=r.reward_per_day, existing_score=score, depth=depth, share=share,
                             usd_day=usd, capital=cap, ann_on_capital=usd * 365 / cap,
                             spread=r.spread, target_met=r.target_met))
    e = pd.DataFrame(rows)
    e.to_csv(RES / "structure_lip_econ.csv", index=False)
    print(f"snapshot {snap}: {e.market.nunique()} markets with a two-sided book (ref price 3-97c)")
    print(e[["reward_day", "existing_score", "share", "usd_day", "capital", "ann_on_capital", "spread"]]
          .describe(percentiles=[.1, .25, .5, .75, .9]).round(3).to_string())
    g = e.groupby("series").agg(sides=("market", "size"), reward_day=("reward_day", "mean"),
                                score_med=("existing_score", "median"), share=("share", "median"),
                                usd_day=("usd_day", "sum"), capital=("capital", "sum"),
                                spread=("spread", "median"))
    g["ann_on_capital"] = g.usd_day * 365 / g.capital
    print(g.sort_values("usd_day", ascending=False).head(40).round(3).to_string())
    print(f"\nall sampled sides: ${e.usd_day.sum():,.0f}/day on ${e.capital.sum():,.0f} of resting bids "
          f"({e.usd_day.sum() * 365 / e.capital.sum():.0%}/yr gross, before fills / adverse selection)")


if __name__ == "__main__":
    main()
