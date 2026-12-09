"""H1b: pre-game taker returns by price band - out-of-sample (train < 2026, test 2026), by sport group,
horizon before the start and league.

Pre-game = before the first ESPN play of the game. Return per $ after the 0.07 p(1-p) taker fee, held to
settlement, CI by bootstrap over games.

    .venv/Scripts/python analysis/h1b_pregame_oos.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "analysis"))
from h6_game_state import R, SPLIT, summarize  # noqa: E402

OUTDIR = ROOT / "analysis" / "output"
SOCCER = {"KXEPLGAME", "KXUCLGAME", "KXUELGAME", "KXLALIGAGAME", "KXSERIEAGAME", "KXBUNDESLIGAGAME",
          "KXLIGUE1GAME", "KXMLSGAME"}


def main():
    pd.set_option("display.width", 250)
    df = duckdb.connect().execute(f"""
    with m as (select ticker, event_ticker, series, result = 'yes' as yes_won
               from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true) where result in ('yes', 'no')),
    g as (select event_ticker, espn_id::varchar as espn_id, start_ts from '{R}/data/kalshi/games.parquet' where matched),
    f as (select espn_id, min(ts) as first_ts from read_parquet('{R}/data/espn/plays/*/*.parquet', hive_partitioning = true)
          where ts is not null group by 1),
    t as (select m.series, m.event_ticker, g.start_ts, (t.ts_us / 1e6 - f.first_ts) / 3600 as h_rel,
                 t.count / 100.0 as c, t.yes_px / 1e4 as yp,
                 case when t.taker_yes then t.yes_px / 1e4 else 1 - t.yes_px / 1e4 end as p, (t.taker_yes = m.yes_won) as win
          from read_parquet('{R}/data/kalshi/trades/*/*.parquet', hive_partitioning = false) t
          join m using (ticker) join g using (event_ticker) join f using (espn_id)
          where t.yes_px between 300 and 9700 and t.ts_us / 1e6 < f.first_ts)
    select series, event_ticker, start_ts,
           case when p < 0.2 then '03-20c' when p < 0.5 then '20-50c' when p < 0.8 then '50-80c' else '80-97c' end as band,
           case when h_rel > -1 then '<1h' when h_rel > -6 then '1-6h' else '>6h' end as horizon,
           sum(c) as contracts, sum(c * p) as cost, sum(c * (win::int - p - 0.07 * yp * (1 - yp))) as pnl, count(*) as n
    from t group by all
    """).df()
    df["split"] = np.where(df.start_ts < SPLIT, "train", "test")
    df["sport"] = np.where(df.series.isin(SOCCER), "soccer", "us")
    out = {
        "band_split": summarize(df, ["band", "split"]),
        "fav_sport_split": summarize(df[df.band == "50-80c"], ["sport", "split"]),
        "fav_horizon": summarize(df[df.band == "50-80c"], ["horizon"]),
        "fav_series_test": summarize(df[(df.band == "50-80c") & (df.split == "test")], ["series"]),
    }
    for k, v in out.items():
        v = v.assign(ci=[f"[{a:+.3f},{b:+.3f}]" for a, b in zip(v.ci_lo, v.ci_hi)]).drop(columns=["ci_lo", "ci_hi"])
        print(f"\n{k}")
        print(v.to_string(index=False, float_format=lambda x: f"{x:,.3f}"))
        v.to_csv(OUTDIR / f"h1b_{k}.csv", index=False)


if __name__ == "__main__":
    main()
