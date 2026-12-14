"""Aggregate the full Kalshi trade tape of the sample, one league at a time.

Every trade is two positions: the taker bought one side (YES or NO) at price p, the maker the other side at
1 - p. For each trade we record, from the taker's side:
  phase    pre (before the first ESPN play), in (first..last ESPN play), post (after the last play)
  hz       pre-game hours before the first play: <1h, 1-6h, 6-24h, >24h ('-' otherwise)
  tside    YES or NO (which contract the taker bought)
  b5       5-cent bucket of the taker's price p (0 = 0-5c, ..., 19 = 95-100c)
  size     trade size class: <10, 10-99, 100-999, >=1000 contracts
and sum, per (event, phase, hz, tside, b5, size): contracts, taker cost sum(c p), taker payoff sum(c win),
fee base sum(c yp (1 - yp)) (identical for both sides), trade count.

Output: work/trade_cells.parquet (one file, all leagues), work/trade_totals.csv (Table 1 inputs).
"""
from __future__ import annotations

import pandas as pd

from common import SERIES, WORK, con, markets, trades_path


def main():
    m = markets()
    c = con(mem="3GB", threads=4)
    parts, tot = [], []
    for s in SERIES:
        ms = m[m.series == s][["ticker", "event_ticker", "series", "yes_won", "first_play", "last_play", "split"]]
        c.register("ms", ms)
        df = c.execute(f"""
        with t as (
            select ms.event_ticker, ms.series, ms.split, ms.yes_won, ms.first_play, ms.last_play,
                   t.ts_us / 1e6 as ts, t.count / 100.0 as c, t.yes_px / 1e4 as yp, t.taker_yes
            from {trades_path(s)} t join ms using (ticker)
        ), x as (
            select *, case when taker_yes then yp else 1 - yp end as p,
                   (taker_yes = yes_won)::int as win,
                   case when ts < first_play then 'pre' when ts <= last_play then 'in' else 'post' end as phase
            from t
        )
        select event_ticker, series, split, phase,
               case when phase <> 'pre' then '-'
                    when first_play - ts < 3600 then '<1h' when first_play - ts < 6 * 3600 then '1-6h'
                    when first_play - ts < 24 * 3600 then '6-24h' else '>24h' end as hz,
               case when taker_yes then 'YES' else 'NO' end as tside,
               least(floor(p * 20), 19)::tinyint as b5,
               case when c < 10 then 'a<10' when c < 100 then 'b10-99' when c < 1000 then 'c100-999'
                    else 'd1000+' end as size,
               sum(c) as contracts, sum(c * p) as cost, sum(c * win) as payoff,
               sum(c * yp * (1 - yp)) as fee_base, count(*) as n
        from x group by all
        """).df()
        parts.append(df)
        tot.append(dict(series=s, trades=int(df.n.sum()), contracts=df.contracts.sum(), notional=df.cost.sum(),
                        events=df.event_ticker.nunique()))
        print(f"{s}: {int(df.n.sum()):,} trades, ${df.cost.sum() / 1e9:.2f}B taker notional, {len(df):,} cells",
              flush=True)
    out = pd.concat(parts, ignore_index=True)
    for col in ("series", "split", "phase", "hz", "tside", "size"):
        out[col] = out[col].astype("category")
    out.to_parquet(WORK / "trade_cells.parquet")
    pd.DataFrame(tot).to_csv(WORK / "trade_totals.csv", index=False)


if __name__ == "__main__":
    main()
