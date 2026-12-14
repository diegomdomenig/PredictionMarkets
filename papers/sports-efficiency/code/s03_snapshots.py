"""Pre-game quote snapshots for every market, at fixed horizons before the first ESPN play.

Kalshi 1-minute candles are only written for minutes in which the book or the tape changed (the open of the next
candle equals the previous close in >99.99% of gaps), so the prevailing quote at time t is the close of the latest
candle with ts <= t (candle ts = end of the minute), whatever its age. A quote is usable only if that candle is
two-sided (bid > 0 and ask < $1). Taking the latest *two-sided* candle instead would silently reach back past
one-sided periods (pitfall 3 in the paper).

Horizons (minutes before the first play): 1440, 720, 360, 120, 60, 30, 10, 2, and 0 (the closing pre-game quote,
1 second before the first play).

Also computes pre-game contracts traded per team market in TRAIN games (for the popular-team test).

Output: work/pregame_snap.parquet, work/team_volume_train.parquet
"""
from __future__ import annotations

import pandas as pd

from common import SERIES, SPLIT, WORK, candles_path, con, markets, trades_path

HORIZONS = [1440, 720, 360, 120, 60, 30, 10, 2, 0]


def main():
    m = markets()
    c = con(mem="3GB", threads=4)
    out, vol = [], []
    for s in SERIES:
        ms = m[m.series == s]
        tg = pd.concat([ms[["ticker", "first_play", "open_ts"]].assign(h=h, t=ms.first_play - 60 * h - (1 if h == 0 else 0))
                        for h in HORIZONS], ignore_index=True)
        tg = tg[tg.t >= tg.open_ts]           # market must be listed at the snapshot time
        c.register("tg", tg[["ticker", "h", "t"]])
        q = c.execute(f"""
            with cd as (select ticker, ts, bid_c, ask_c, volume from {candles_path(s)}
                        where ticker in (select distinct ticker from tg))
            select tg.ticker, tg.h, tg.t, cd.ts as cts, cd.bid_c / 1e4 as bid, cd.ask_c / 1e4 as ask
            from tg asof left join cd on tg.ticker = cd.ticker and cd.ts <= tg.t
        """).df()
        out.append(q)
        tr = ms[(ms.start_ts < SPLIT) & ~ms.is_tie][["ticker", "first_play"]]
        c.register("tr", tr)
        v = c.execute(f"""select tr.ticker, sum(t.count / 100.0) as contracts
                          from {trades_path(s)} t join tr using (ticker)
                          where t.ts_us / 1e6 < tr.first_play group by 1""").df()
        vol.append(v)
        print(f"{s}: {len(q):,} snapshots", flush=True)
    q = pd.concat(out, ignore_index=True)
    q["two_sided"] = (q.bid > 0) & (q.ask < 1) & (q.ask > q.bid)
    q["age"] = q.t - q.cts
    q.to_parquet(WORK / "pregame_snap.parquet")
    pd.concat(vol, ignore_index=True).to_parquet(WORK / "team_volume_train.parquet")


if __name__ == "__main__":
    main()
