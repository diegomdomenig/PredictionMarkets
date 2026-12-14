"""Simulated resting maker orders before the game (method of analysis/h14_maker.py, rebuilt on the paper sample).

For every market in the sample and T0 in {24 h, 6 h, 1 h} before the first ESPN play, read the prevailing quote
(latest 1-min candle at or before T0; two-sided books only) and post one contract on each side:
    bid    at L = bid + 1c if that is still below the ask, else at the bid        -> long YES at L
    offer  at A = ask - 1c if that is still above the bid, else at the ask        -> long NO at 1 - A
Orders rest until the first play and are cancelled if unfilled. Fill rules on the trade tape:
    optimistic   first later trade at our price or better for the taker (bid: a taker sells YES at <= L)
    pessimistic  first later trade strictly through our price (bid: yes_px < L)
Filled orders are held to settlement and pay the maker fee 0.0175 q (1 - q). Also recorded: the closing
pre-game mid (for markouts) and the outcome, so that the return of *all* orders (as if every order filled) can be
compared with the return of filled orders (adverse selection).

Output: work/maker_orders.parquet
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import SERIES, WORK, con, markets, trades_path

OFFSETS = (1440, 360, 60)


def main():
    m = markets()
    snap = pd.read_parquet(WORK / "pregame_snap.parquet")
    q = snap[snap.h.isin(OFFSETS) & snap.two_sided][["ticker", "h", "t", "bid", "ask"]]
    end = snap[(snap.h == 0) & snap.two_sided].assign(mid_end=lambda d: (d.bid + d.ask) / 2)[["ticker", "mid_end"]]
    o = q.merge(m[["ticker", "event_ticker", "series", "split", "yes_won", "first_play", "is_tie"]], on="ticker")
    o = o.merge(end, on="ticker", how="left")
    o["L"] = np.where(o.bid + 0.01 < o.ask - 1e-9, o.bid + 0.01, o.bid).round(4)
    o["A"] = np.where(o.ask - 0.01 > o.bid + 1e-9, o.ask - 0.01, o.ask).round(4)
    c = con(mem="3GB", threads=4)
    out = []
    for s in SERIES:
        os_ = o[o.series == s]
        c.register("os_", os_[["ticker", "h", "t", "first_play", "L", "A"]])
        f = c.execute(f"""
            select os_.ticker, os_.h,
                   min(case when not tr.taker_yes and tr.yes_px / 1e4 <= os_.L + 1e-9 then tr.ts_us end) as b_opt,
                   min(case when not tr.taker_yes and tr.yes_px / 1e4 <  os_.L - 1e-9 then tr.ts_us end) as b_pes,
                   min(case when tr.taker_yes and tr.yes_px / 1e4 >= os_.A - 1e-9 then tr.ts_us end) as a_opt,
                   min(case when tr.taker_yes and tr.yes_px / 1e4 >  os_.A + 1e-9 then tr.ts_us end) as a_pes
            from os_ join {trades_path(s)} tr
              on tr.ticker = os_.ticker and tr.ts_us > os_.t * 1000000 and tr.ts_us < os_.first_play * 1000000
            group by 1, 2
        """).df()
        out.append(os_.merge(f, on=["ticker", "h"], how="left"))
        print(f"{s}: {len(os_):,} orders", flush=True)
    pd.concat(out, ignore_index=True).to_parquet(WORK / "maker_orders.parquet")


if __name__ == "__main__":
    main()
