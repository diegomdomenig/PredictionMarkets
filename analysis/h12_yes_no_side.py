"""H12: YES bias - at the same price, do takers who buy YES do worse than takers who buy NO?

Small Kalshi takers buy YES far more than NO (H10: small-order imbalance averages +0.6..+0.97). If YES buyers
are the less informed clientele, a contract bought as YES at price p should return less than the same-priced
contract bought as NO. Return per $ after the taker fee, by game phase (ESPN: pre / in) x price band of the
bought side x side, train (< 2026) / test (2026), CI by game bootstrap.

    .venv/Scripts/python analysis/h12_yes_no_side.py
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


def main():
    pd.set_option("display.width", 250)
    con = duckdb.connect()
    con.execute("set memory_limit = '12GB'")
    df = con.execute(f"""
    with m as (select ticker, event_ticker, series, result = 'yes' as yes_won
               from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true) where result in ('yes', 'no')),
    g as (select event_ticker, espn_id::varchar as espn_id, start_ts from '{R}/data/kalshi/games.parquet' where matched),
    ge as (select espn_id, min(ts) first_ts, max(ts) end_ts
           from read_parquet('{R}/data/espn/plays/*/*.parquet', hive_partitioning = true) where ts is not null group by 1),
    t as (select m.event_ticker, g.start_ts, t.count / 100.0 as c, t.yes_px / 1e4 as yp, t.taker_yes,
                 case when t.taker_yes then t.yes_px / 1e4 else 1 - t.yes_px / 1e4 end as p,
                 (t.taker_yes = m.yes_won) as win,
                 case when t.ts_us / 1e6 < ge.first_ts then 'pre' when t.ts_us / 1e6 <= ge.end_ts then 'in' end as phase
          from read_parquet('{R}/data/kalshi/trades/*/*.parquet', hive_partitioning = false) t
          join m using (ticker) join g using (event_ticker) join ge using (espn_id)
          where t.yes_px between 300 and 9700)
    select event_ticker, start_ts, phase, case when taker_yes then 'YES' else 'NO' end as side,
           case when p < 0.2 then '03-20c' when p < 0.5 then '20-50c' when p < 0.8 then '50-80c' else '80-97c' end as band,
           sum(c) as contracts, sum(c * p) as cost, sum(c * (win::int - p - 0.07 * yp * (1 - yp))) as pnl, count(*) as n
    from t where phase is not null group by all
    """).df()
    df["split"] = np.where(df.start_ts < SPLIT, "train", "test")
    out = summarize(df, ["phase", "band", "side", "split"])
    out["ci"] = [f"[{a:+.3f},{b:+.3f}]" for a, b in zip(out.ci_lo, out.ci_hi)]
    out = out.drop(columns=["ci_lo", "ci_hi"])
    print(out.to_string(index=False, float_format=lambda x: f"{x:,.3f}"))
    out.to_csv(OUTDIR / "h12_yes_no.csv", index=False)


if __name__ == "__main__":
    main()
