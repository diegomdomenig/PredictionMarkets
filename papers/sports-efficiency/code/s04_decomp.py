"""Decompose the settlement return of every pre-game taker trade.

For a taker who buys a side at price p (per contract, in dollars), with m0 the mid of that side prevailing just
before the trade (close of the latest 1-min candle ending at or before the trade, two-sided book), m5 / m30 the mid
5 and 30 minutes later (capped at the first play), mT the closing pre-game mid (1 s before the first ESPN play)
and y the payoff (0/1):

    y - p - fee = (m0 - p)          half-spread paid            (< 0)
                + (mT - m0)         pre-game price drift        (> 0: the price moved the taker's way)
                + (y - mT)          closing-mid residual        (> 0: the closing mid underpriced the side)
                - fee               0.07 p (1 - p)

All terms are summed contract-weighted per (event, taker price band (5c), horizon, size class, split) and
divided by the dollars invested to give returns per $. Trades with a one-sided book at either m0 or mT are
excluded from the decomposition (their share is reported).

Output: work/decomp_cells.parquet
"""
from __future__ import annotations

import pandas as pd

from common import SERIES, WORK, candles_path, con, markets, trades_path


def main():
    m = markets()
    snap = pd.read_parquet(WORK / "pregame_snap.parquet")
    end = snap[(snap.h == 0) & snap.two_sided].assign(mT=lambda d: (d.bid + d.ask) / 2)[["ticker", "mT"]]
    m = m.merge(end, on="ticker", how="left")
    c = con(mem="3GB", threads=4)
    parts = []
    for s in SERIES:
        ms = m[m.series == s][["ticker", "event_ticker", "series", "split", "yes_won", "first_play", "mT"]]
        c.register("ms", ms)
        c.execute(f"""
            create or replace temp table tr as
            select ms.*, t.ts_us / 1e6 as ts, t.count / 100.0 as c, t.yes_px / 1e4 as yp, t.taker_yes
            from {trades_path(s)} t join ms using (ticker)
            where t.ts_us / 1e6 < ms.first_play
        """)
        c.execute(f"""
            create or replace temp table cd as
            select ticker, ts, case when bid_c > 0 and ask_c < 10000 and ask_c > bid_c
                                    then (bid_c + ask_c) / 2e4 end as mid
            from {candles_path(s)} where ticker in (select ticker from ms)
        """)
        df = c.execute(f"""
        with x as (
            select tr.*, c0.mid as m0y, c5.mid as m5y, c30.mid as m30y
            from tr
            asof left join cd c0 on tr.ticker = c0.ticker and c0.ts <= tr.ts
            asof left join cd c5 on tr.ticker = c5.ticker and c5.ts <= least(tr.ts + 300, tr.first_play - 1)
            asof left join cd c30 on tr.ticker = c30.ticker and c30.ts <= least(tr.ts + 1800, tr.first_play - 1)
        ), y as (
            select *, case when taker_yes then yp else 1 - yp end as p,
                   (taker_yes = yes_won)::int as win,
                   case when taker_yes then m0y else 1 - m0y end as m0,
                   case when taker_yes then m5y else 1 - m5y end as m5,
                   case when taker_yes then m30y else 1 - m30y end as m30,
                   case when taker_yes then mT else 1 - mT end as mTs
            from x
        )
        select event_ticker, series, split,
               least(floor(p * 20), 19)::tinyint as b5,
               case when first_play - ts < 3600 then '<1h' when first_play - ts < 6 * 3600 then '1-6h'
                    when first_play - ts < 24 * 3600 then '6-24h' else '>24h' end as hz,
               case when c < 10 then 'a<10' when c < 100 then 'b10-99' when c < 1000 then 'c100-999'
                    else 'd1000+' end as size,
               case when taker_yes then 'YES' else 'NO' end as tside,
               count(*) as n, sum(c) as contracts, sum(c * p) as cost, sum(c * win) as payoff,
               sum(c * yp * (1 - yp)) as fee_base,
               count(*) filter (where m0 is not null and mTs is not null) as n_ok,
               sum(c) filter (where m0 is not null and mTs is not null) as c_ok,
               sum(c * p) filter (where m0 is not null and mTs is not null) as cost_ok,
               sum(c * (m0 - p)) filter (where m0 is not null and mTs is not null) as spread,
               sum(c * (mTs - m0)) filter (where m0 is not null and mTs is not null) as drift,
               sum(c * (win - mTs)) filter (where m0 is not null and mTs is not null) as resid,
               sum(c * yp * (1 - yp)) filter (where m0 is not null and mTs is not null) as fee_base_ok,
               sum(c * (m5 - m0)) filter (where m0 is not null and m5 is not null and mTs is not null) as d5,
               sum(c) filter (where m0 is not null and m5 is not null and mTs is not null) as c5,
               sum(c * (m30 - m0)) filter (where m0 is not null and m30 is not null and mTs is not null) as d30,
               sum(c) filter (where m0 is not null and m30 is not null and mTs is not null) as c30
        from y group by all
        """).df()
        parts.append(df)
        print(f"{s}: {int(df.n.sum()):,} pre-game trades, decomposable {df.n_ok.sum() / df.n.sum():.1%}", flush=True)
    out = pd.concat(parts, ignore_index=True)
    out.to_parquet(WORK / "decomp_cells.parquet")


if __name__ == "__main__":
    main()
