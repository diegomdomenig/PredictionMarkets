"""H6: taker returns by real-time game state (ESPN play-by-play), incl. the post-final-whistle window.

Every Kalshi trade in a matched game gets the game state at that moment from the latest ESPN play with
wallclock <= trade time (information a live trader has, up to feed latency):
  state   pre (before first play) | in play, by share of regulation time remaining | ot | post (after the
          last ESPN play, i.e. game over but Kalshi market still open)
  rem     regulation share remaining:
            basketball/football: clock counts down per period;  NHL: clock counts up (0:00 -> 20:00);
            soccer: minute from "67'" / "45'+3'" vs 90;  MLB: innings, (9 - inning + 0.5) / 9 (crude)
Price bands of the side the taker bought: dog 3-20c, 20-50c, 50-80c, fav 80-97c.

Outputs analysis/output/h6_*.csv:
  state_band   series x state x band: taker return after fee, CI by game bootstrap
  post         post-game window: volume and returns by series (stale orders picked off after the end)
  late_oos     in-play last 10% of regulation, favourite 80-97c, TRAIN (<2026) vs TEST (2026)

    .venv/Scripts/python analysis/h6_game_state.py
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUTDIR = ROOT / "analysis" / "output"
R = ROOT.as_posix()
FEE = 0.07
SPLIT = int(pd.Timestamp("2026-01-01", tz="UTC").timestamp())
STATES = ["pre", "rem>50%", "rem25-50%", "rem10-25%", "rem5-10%", "rem0-5%", "ot", "post"]
BANDS = ["03-20c", "20-50c", "50-80c", "80-97c"]

# league -> (kind, regulation periods, minutes per period)
SPORT = {"nba": ("down", 4, 12), "wnba": ("down", 4, 10), "ncaamb": ("down", 2, 20), "nfl": ("down", 4, 15),
         "ncaaf": ("down", 4, 15), "nhl": ("up", 3, 20), "mlb": ("innings", 9, None)}
SOCCER = ["epl", "ucl", "uel", "laliga", "seriea", "bundesliga", "ligue1", "mls"]


def boot(ev: pd.DataFrame, n: int = 1000, seed: int = 0):
    P, C = ev.pnl.to_numpy(), ev.cost.to_numpy()
    idx = np.random.default_rng(seed).integers(0, len(ev), size=(n, len(ev)))
    bs = P[idx].sum(1) / C[idx].sum(1)
    return float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def summarize(df: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    rows = []
    for k, g in df.groupby(keys, observed=True):
        ev = g.groupby("event_ticker")[["pnl", "cost", "contracts", "n"]].sum()
        lo, hi = boot(ev)
        rows.append({**dict(zip(keys, k if isinstance(k, tuple) else (k,))), "games": len(ev),
                     "trades": int(ev.n.sum()), "usd": ev.cost.sum(), "pnl_usd": ev.pnl.sum(),
                     "ret_net": ev.pnl.sum() / ev.cost.sum(), "ci_lo": lo, "ci_hi": hi})
    return pd.DataFrame(rows)


def rem_sql() -> str:
    """SQL expression: share of regulation remaining, or -1 for overtime."""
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
    minute = ("(try_cast(regexp_extract(clock, '^(\\d+)', 1) as double) "
              "+ coalesce(try_cast(regexp_extract(clock, '\\+(\\d+)', 1) as double), 0))")
    soccer = ",".join(f"'{s}'" for s in SOCCER)
    parts.append(f"when league in ({soccer}) then case when period > 2 then -1 else greatest(0, 90 - {minute}) / 90 end")
    return "case " + " ".join(parts) + " end"


def main():
    OUTDIR.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 250)
    con = duckdb.connect()
    con.execute(f"""
    create temp table pl as
    select espn_id, ts, {rem_sql()} as rem
    from read_parquet('{R}/data/espn/plays/*/*.parquet', hive_partitioning = true)
    where ts is not null
    """)
    con.execute("""create temp table gend as select espn_id, min(ts) first_ts, max(ts) end_ts from pl group by 1""")
    con.execute(f"""
    create temp table tr as
    with m as (
        select ticker, event_ticker, series, result = 'yes' as yes_won
        from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true) where result in ('yes', 'no')
    ),
    g as (select event_ticker, espn_id::varchar as espn_id, start_ts from '{R}/data/kalshi/games.parquet' where matched)
    select m.series, m.event_ticker, g.espn_id, g.start_ts, (t.ts_us // 1000000)::bigint as ts,
           t.count / 100.0 as c, t.yes_px / 1e4 as yp,
           case when t.taker_yes then t.yes_px / 1e4 else 1 - t.yes_px / 1e4 end as p,
           (t.taker_yes = m.yes_won) as win
    from read_parquet('{R}/data/kalshi/trades/*/*.parquet', hive_partitioning = false) t
    join m using (ticker) join g using (event_ticker)
    where t.yes_px between 300 and 9700
    """)
    df = con.execute(f"""
    select tr.series, tr.event_ticker, tr.start_ts,
           case when tr.ts < ge.first_ts then 'pre'
                when tr.ts > ge.end_ts then 'post'
                when pl.rem < 0 then 'ot'
                when pl.rem > 0.5 then 'rem>50%' when pl.rem > 0.25 then 'rem25-50%'
                when pl.rem > 0.10 then 'rem10-25%' when pl.rem > 0.05 then 'rem5-10%'
                when pl.rem is not null then 'rem0-5%' end as state,
           case when tr.p < 0.20 then '03-20c' when tr.p < 0.50 then '20-50c'
                when tr.p < 0.80 then '50-80c' else '80-97c' end as band,
           sum(tr.c) as contracts, sum(tr.c * tr.p) as cost,
           sum(tr.c * (tr.win::int - tr.p - {FEE} * tr.yp * (1 - tr.yp))) as pnl, count(*) as n
    from tr join gend ge using (espn_id)
    asof left join pl on tr.espn_id = pl.espn_id and pl.ts <= tr.ts
    group by all
    """).df()
    df = df[df.state.notna()]
    df["state"] = pd.Categorical(df.state, STATES, ordered=True)
    df["split"] = np.where(df.start_ts < SPLIT, "train", "test")

    sb = summarize(df, ["series", "state", "band"])
    allsb = summarize(df, ["state", "band"])
    post = summarize(df[df.state == "post"], ["series"])
    late = df[(df.state.isin(["rem0-5%", "rem5-10%"])) & (df.band == "80-97c")]
    oos = summarize(late, ["series", "split"])
    oos_pool = summarize(late, ["split"])

    def show(d, title):
        d = d.copy()
        d["ci"] = [f"[{a:+.3f},{b:+.3f}]" for a, b in zip(d.ci_lo, d.ci_hi)]
        print(f"\n{title}")
        print(d.drop(columns=["ci_lo", "ci_hi"]).to_string(index=False, float_format=lambda x: f"{x:,.3f}"))

    show(allsb, "ALL LEAGUES: taker return after fee by real game state x price band")
    show(post, "POST-GAME (after last ESPN play, market still open): all bands")
    show(summarize(df[df.state == "post"], ["band"]), "POST-GAME by price band (all leagues)")
    show(oos, "IN-PLAY last 10% of regulation, taker buys at 80-97c: TRAIN (<2026) vs TEST (2026)")
    show(oos_pool, "  pooled")
    sb.to_csv(OUTDIR / "h6_state_band.csv", index=False)
    allsb.to_csv(OUTDIR / "h6_state_band_pooled.csv", index=False)
    post.to_csv(OUTDIR / "h6_post.csv", index=False)
    oos.to_csv(OUTDIR / "h6_late_oos.csv", index=False)


if __name__ == "__main__":
    main()
