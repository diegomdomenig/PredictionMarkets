"""Numbers quoted in the text that are not in a table, plus robustness checks of the moderate-favourite result.
Writes tables/macros.tex (LaTeX macros used in the text) and work/facts.csv.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import MAKER_FEE, SOCCER, TABLES, TAKER_FEE, WORK, boot_ratio, markets

BAND_OF_B5 = {b: ("01-20c" if b < 4 else "20-50c" if b < 10 else "50-80c" if b < 16 else "80-99c") for b in range(20)}


def main():
    F = {}
    d = pd.read_parquet(WORK / "trade_cells.parquet")
    for c in ("series", "split", "phase", "hz", "tside", "size"):
        d[c] = d[c].astype(str)
    d["band"] = d.b5.map(BAND_OF_B5)
    m = markets()
    F["nTradesM"] = d.n.sum() / 1e6
    F["notionalBn"] = d.cost.sum() / 1e9
    F["nGames"] = m.event_ticker.nunique()
    F["nMarkets"] = len(m)
    F["nTrain"] = m[m.split == "train"].event_ticker.nunique()
    F["nTest"] = m[m.split == "test"].event_ticker.nunique()
    F["preNotionalBn"] = d[d.phase == "pre"].cost.sum() / 1e9
    F["inNotionalBn"] = d[d.phase == "in"].cost.sum() / 1e9
    F["postNotionalM"] = d[d.phase == "post"].cost.sum() / 1e6
    F["takerFeeM"] = TAKER_FEE * d.fee_base.sum() / 1e6
    F["takerGrossM"] = (d.payoff - d.cost).sum() / 1e6
    F["makerFeeMaxM"] = MAKER_FEE * d.fee_base.sum() / 1e6
    F["feeShareOfTakerLoss"] = F["takerFeeM"] / (F["takerFeeM"] - F["takerGrossM"])
    F["mlbFeeShare"] = d[d.series == "KXMLBGAME"].fee_base.sum() / d.fee_base.sum()
    F["fav5080NotionalBn"] = d[(d.phase == "pre") & (d.band == "50-80c")].cost.sum() / 1e9

    # robustness of the pre-game 50-80c taker loss (test)
    f = d[(d.phase == "pre") & (d.band == "50-80c")].copy()
    f["pnl"] = f.payoff - f.cost - TAKER_FEE * f.fee_base
    rows = []
    for sp in ("train", "test"):
        g = f[f.split == sp]
        ev = g.groupby("event_ticker")[["pnl", "cost"]].sum()
        # equal weight per game: mean of per-game returns
        r = (ev.pnl / ev.cost).values
        rng = np.random.default_rng(71)
        bs = [r[i].mean() for i in (rng.integers(0, len(r), len(r)) for _ in range(1000))]
        rows.append(dict(check="equal weight per game", split=sp, est=r.mean(), lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5)))
        # leave one league out
        loo = []
        for s in g.series.unique():
            h = g[g.series != s].groupby("event_ticker")[["pnl", "cost"]].sum()
            loo.append((s, h.pnl.sum() / h.cost.sum()))
        rows.append(dict(check="leave one league out: min", split=sp, est=min(x[1] for x in loo), lo=np.nan, hi=np.nan,
                         note=min(loo, key=lambda x: x[1])[0]))
        rows.append(dict(check="leave one league out: max", split=sp, est=max(x[1] for x in loo), lo=np.nan, hi=np.nan,
                         note=max(loo, key=lambda x: x[1])[0]))
        # MLB fee multiplier 0.5
        g2 = g.assign(pnl=g.payoff - g.cost - TAKER_FEE * np.where(g.series == "KXMLBGAME", 0.5, 1.0) * g.fee_base)
        ev2 = g2.groupby("event_ticker")[["pnl", "cost"]].sum()
        e, lo, hi = boot_ratio(ev2.pnl.values, ev2.cost.values, seed=72)
        rows.append(dict(check="MLB fee multiplier 0.5", split=sp, est=e, lo=lo, hi=hi))
        # per-order fee rounding up to the cent, upper bound: every trade is its own order
        # (adds on average 0.5c per trade; reported as dollars per $ invested)
        ev3 = g.groupby("event_ticker")[["n", "cost"]].sum()
        rows.append(dict(check="extra cost if every fill rounded up by 0.5c", split=sp, est=-0.005 * ev3.n.sum() / ev3.cost.sum(),
                         lo=np.nan, hi=np.nan))
        # by calendar half within the split (stability)
    rb = pd.DataFrame(rows)
    rb.to_csv(WORK / "robust_fav.csv", index=False)
    print(rb.to_string())

    # monthly stability of the test-period loss: by quarter of start time
    q = m.drop_duplicates("event_ticker")[["event_ticker", "start_ts"]]
    q["q"] = pd.to_datetime(q.start_ts, unit="s").dt.to_period("Q").astype(str)
    fq = f.merge(q, on="event_ticker")
    rows = []
    for qq, g in fq.groupby("q"):
        ev = g.groupby("event_ticker")[["pnl", "cost"]].sum()
        e, lo, hi = boot_ratio(ev.pnl.values, ev.cost.values, seed=73)
        rows.append(dict(quarter=qq, games=len(ev), usd=ev.cost.sum(), est=e, lo=lo, hi=hi))
    rq = pd.DataFrame(rows)
    rq.to_csv(WORK / "robust_fav_quarter.csv", index=False)
    print(rq.to_string())
    F["favQuartersNeg"] = int((rq.est < 0).sum())
    F["favQuarters"] = len(rq)

    pd.Series(F).to_csv(WORK / "facts.csv")
    print(pd.Series(F))


if __name__ == "__main__":
    main()
