"""Newly listed markets: are quotes in the first hours after open worse calibrated / wider than later?

For every sampled market, quote at open + 1h, 6h, 24h, 72h (last hourly candle ending <= t, age <= 2h, t before
close and before the ex-ante scheduled end). Calibration slope (event-clustered CI), spread, and the mid-based
return of the favourite side, compared across listing ages.

    .venv/Scripts/python models/structure/new_listing.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "models" / "structure"))
from calib import OUT, calib_cell, epoch_s  # noqa: E402

AGES = {"+1h": 1, "+6h": 6, "+24h": 24, "+72h": 72}


def main():
    pd.set_option("display.width", 200)
    rng = np.random.default_rng(4)
    s = pd.read_parquet(OUT / "sample.parquet")
    rows = []
    for name, hh in AGES.items():
        t = s.open_time + pd.Timedelta(hours=hh)
        ok = t < s.close_time - pd.Timedelta(hours=1)
        rows.append(s[ok].assign(age=name, t=epoch_s(t[ok])))
    q = pd.concat(rows, ignore_index=True)
    con = duckdb.connect()
    con.register("q", q[["ticker", "age", "t"]])
    c = con.execute(f"""
        with c as (select ticker, ts, bid_c / 1e4 as bid, ask_c / 1e4 as ask
                   from read_parquet('{OUT.as_posix()}/candles60/*.parquet')
                   where bid_c > 0 and ask_c < 10000 and ask_c > bid_c)
        select q.ticker, q.age, c.bid, c.ask, q.t - c.ts as agec
        from q asof left join c on q.ticker = c.ticker and c.ts <= q.t""").df()
    q = q.merge(c, on=["ticker", "age"])
    q = q[q.bid.notna() & (q.agec <= 7200)].copy()
    q["mid"], q["spread"] = (q.bid + q.ask) / 2, q.ask - q.bid
    q["yes"] = (q.result == "yes").astype(int)
    fav = np.where(q.mid >= 0.5, q.yes, 1 - q.yes)
    q["fav_resid"] = fav - np.maximum(q.mid, 1 - q.mid)
    out = []
    for a, g in q.groupby("age"):
        r = calib_cell(g, 200, rng)
        out.append(dict(age=a, **r, spread=g.spread.median(), fav_resid=g.fav_resid.mean()))
    o = pd.DataFrame(out)
    print(o.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    o.to_csv(ROOT / "analysis" / "output" / "structure_new_listing.csv", index=False)


if __name__ == "__main__":
    main()
