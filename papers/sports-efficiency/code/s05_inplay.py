"""In-play quote snapshots on three clocks, for in-play calibration and the close-time pitfall.

Clocks (one snapshot per market per point):
  state   the first ESPN play at which a share f in {0.25, 0.50, 0.75, 0.90} of regulation has elapsed
          (US sports: period and game clock; MLB: innings; soccer: kickoff / second-half timestamps + minutes)
  close   k minutes before Kalshi's close_time, k in {60, 30, 10, 5, 2}  -- close_time is set after the final
          whistle and its timing depends on the outcome (overtime, skipped bottom of the 9th): LEAKS
  sched   k minutes before the market's expected_expiration_time (fixed when the market is listed): no leak
At each point: the latest candle (any) -> prevailing quote, flagged two-sided or not; and, for pitfall 3, the
latest *two-sided* candle and its age.

Also: per game the ESPN end (last play) vs Kalshi close_time, and whether the game went to overtime / extra
innings, or the home team won (MLB), for the pitfall table.

Output: work/inplay_snap.parquet, work/game_end.parquet
"""
from __future__ import annotations

import pandas as pd

from common import ESPN_LEAGUE, R, SERIES, WORK, candles_path, con, markets

SPORT = {"nba": ("down", 4, 12), "wnba": ("down", 4, 10), "ncaamb": ("down", 2, 20), "nfl": ("down", 4, 15),
         "ncaaf": ("down", 4, 15), "nhl": ("up", 3, 20), "mlb": ("innings", 9, None)}
SOCCER = ["epl", "ucl", "uel", "laliga", "seriea", "bundesliga", "ligue1", "mls"]
POINTS = [0.25, 0.50, 0.75, 0.90]
KS = [60, 30, 10, 5, 2]


def rem_sql() -> str:
    """Share of regulation remaining at a play (-1 in overtime). Same rules as analysis/h6_game_state.py."""
    secs = ("case when clock like '%:%' then try_cast(split_part(clock, ':', 1) as double) * 60 "
            "+ try_cast(split_part(clock, ':', 2) as double) else try_cast(clock as double) end")
    parts = []
    for lg, (kind, n, m) in SPORT.items():
        if kind == "down":
            e = f"case when period > {n} then -1 else (({n} - period) * {m} * 60 + {secs}) / ({n * m * 60}) end"
        elif kind == "up":
            e = f"case when period > {n} then -1 else (({n} - period) * {m} * 60 + {m * 60} - {secs}) / ({n * m * 60}) end"
        else:
            e = "case when period > 9 then -1 else (9 - period + 0.5) / 9 end"
        parts.append(f"when league = '{lg}' then {e}")
    return "case " + " ".join(parts) + " end"


def main():
    m = markets()
    c = con(mem="3GB", threads=4)
    pts = ",".join(f"({p})" for p in POINTS)
    soc = ",".join(f"'{s}'" for s in SOCCER)
    c.execute(f"""
    create temp table pl as
    select espn_id, league, ts, period, type, {rem_sql()} as rem, home_score, away_score
    from read_parquet('{R}/data/espn/plays/*/*.parquet', hive_partitioning = true) where ts is not null
    """)
    gp = c.execute(f"""
    with sk as (select espn_id, min(ts) filter (where type = 'Kickoff') as k1,
                       min(ts) filter (where type = 'Start 2nd Half') as k2
                from pl where league in ({soc}) group by 1)
    select pl.espn_id, f.f, min(pl.ts) as t
    from pl, (values {pts}) f(f)
    where pl.rem >= 0 and pl.rem <= 1 - f.f and pl.league not in ({soc})
    group by all
    union all
    select sk.espn_id, f.f,
           (case when f.f * 90 < 45 then sk.k1 + f.f * 90 * 60 else sk.k2 + (f.f * 90 - 45) * 60 end)::bigint as t
    from sk, (values {pts}) f(f) where sk.k1 is not null and sk.k2 is not null
    """).df()
    ge = c.execute("""select espn_id, max(ts) as last_play, max(period) as max_period,
                             bool_or(rem < 0) as overtime
                      from pl group by 1""").df()
    ge.to_parquet(WORK / "game_end.parquet")
    exp = c.execute(f"""select ticker, epoch(cast(expected_expiration_time as timestamptz)) as exp_ts
                        from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true)""").df()
    m = m.merge(exp, on="ticker", how="left")
    out = []
    for s in SERIES:
        ms = m[m.series == s]
        a = ms[["ticker", "espn_id"]].merge(gp, on="espn_id")
        a = a.assign(clock="state", k=a.f)[["ticker", "clock", "k", "t"]]
        b = pd.concat([ms.assign(clock="close", k=float(k), t=(ms.close_ts - 60 * k).astype("int64")) for k in KS])
        e = pd.concat([ms.dropna(subset=["exp_ts"]).assign(clock="sched", k=float(k), t=(ms.exp_ts - 60 * k))
                       for k in KS]).dropna(subset=["t"])
        e["t"] = e.t.astype("int64")
        tg = pd.concat([a, b[["ticker", "clock", "k", "t"]], e[["ticker", "clock", "k", "t"]]], ignore_index=True)
        tg["t"] = tg.t.astype("int64")
        c.register("tg", tg)
        q = c.execute(f"""
            with cd as (select ticker, ts, bid_c, ask_c from {candles_path(s)}
                        where ticker in (select distinct ticker from tg)),
                 c2 as (select * from cd where bid_c > 0 and ask_c < 10000 and ask_c > bid_c)
            select tg.*, cd.ts as cts, cd.bid_c / 1e4 as bid, cd.ask_c / 1e4 as ask,
                   c2.ts as c2ts, c2.bid_c / 1e4 as bid2, c2.ask_c / 1e4 as ask2
            from tg asof left join cd on tg.ticker = cd.ticker and cd.ts <= tg.t
                    asof left join c2 on tg.ticker = c2.ticker and c2.ts <= tg.t
        """).df()
        out.append(q)
        print(f"{s}: {len(q):,}", flush=True)
    q = pd.concat(out, ignore_index=True)
    q["two_sided"] = (q.bid > 0) & (q.ask < 1) & (q.ask > q.bid)
    q.to_parquet(WORK / "inplay_snap.parquet")


if __name__ == "__main__":
    main()
