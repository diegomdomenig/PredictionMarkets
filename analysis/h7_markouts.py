"""H7: markouts after taker trades - does the price move toward or away from the taker afterwards?

For each taker trade at price p (price of the side the taker bought), the bought side's bid/ask mid is read
from 1-min candles just before the trade (h=0) and h = 1, 5, 30 min later (latest two-sided candle at or before
t+h, at most 2 min old, before the market closed). Per contract, in cents:
    spread_paid  = mid_0 - p                (negative: taker paid half the spread)
    drift_h      = mid_h - mid_0            (price move after the trade, + = in the taker's favour)
    markout_h    = mid_h - p
    final        = payout - p               (= H1 return x p)
Aggregated contract-weighted by game state (ESPN: pre-game / in play / post), price band of the bought side,
and trade size; 95% CIs by bootstrap over games. Runs on a deterministic 25% sample of games (hash of the
event ticker) to keep the as-of joins tractable; use --frac 1 for all.

    .venv/Scripts/python analysis/h7_markouts.py [--frac 0.25]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUTDIR = ROOT / "analysis" / "output"
R = ROOT.as_posix()
HS = [1, 5, 30]
SPLIT = int(pd.Timestamp("2026-01-01", tz="UTC").timestamp())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frac", type=float, default=0.25)
    args = ap.parse_args()
    OUTDIR.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 250)
    con = duckdb.connect()
    con.execute("set memory_limit = '10GB'")
    con.execute(f"set temp_directory = '{(ROOT / 'data' / '.duckdb_tmp').as_posix()}'")
    mod = max(1, round(1 / args.frac))
    series = [r[0] for r in con.execute(
        f"select distinct series from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true)").fetchall()]
    con.execute(f"""
    create temp table ge as
    select espn_id, min(ts) first_ts, max(ts) end_ts
    from read_parquet('{R}/data/espn/plays/*/*.parquet', hive_partitioning = true) where ts is not null group by 1
    """)
    parts = []
    for sr in sorted(series):  # one league at a time keeps memory bounded
        con.execute(f"""
        create or replace temp table tr as
        with m as (
            select ticker, event_ticker, series, result = 'yes' as yes_won,
                   epoch(cast(close_time as timestamptz)) as close_s
            from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true)
            where series = '{sr}' and result in ('yes', 'no') and hash(event_ticker) % {mod} = 0
        ),
        g as (select event_ticker, espn_id::varchar as espn_id, start_ts from '{R}/data/kalshi/games.parquet' where matched)
        select m.series, m.event_ticker, m.ticker, g.start_ts, m.close_s, (t.ts_us // 1000000)::bigint as ts,
               t.count / 100.0 as c, t.taker_yes,
               case when t.taker_yes then t.yes_px / 1e4 else 1 - t.yes_px / 1e4 end as p,
               (t.taker_yes = m.yes_won)::int as win,
               case when t.ts_us / 1e6 < ge.first_ts then 'pre' when t.ts_us / 1e6 > ge.end_ts then 'post' else 'in' end as state
        from read_parquet('{R}/data/kalshi/trades/series={sr}/*.parquet', hive_partitioning = false) t
        join m using (ticker) join g using (event_ticker) join ge using (espn_id)
        where t.yes_px between 300 and 9700
        """)
        con.execute(f"""
        create or replace temp table c as
        select ticker, ts, (bid_c + ask_c) / 2e4 as mid
        from read_parquet('{R}/data/kalshi/candles/series={sr}/*.parquet', hive_partitioning = false)
        where bid_c > 0 and ask_c < 10000 and ask_c > bid_c and ticker in (select distinct ticker from tr)
        """)
        sel = ["tr.*"]
        joins = []
        for h in [0] + HS:
            joins.append(f"""asof left join c c{h} on tr.ticker = c{h}.ticker and c{h}.ts <= tr.ts + {60 * h}""")
            sel.append(f"""case when c{h}.ts >= tr.ts + {60 * h} - 120 and c{h}.ts < tr.close_s
                           then case when tr.taker_yes then c{h}.mid else 1 - c{h}.mid end end as mid{h}""")
        part = con.execute(f"""
        with x as (select {", ".join(sel)} from tr {" ".join(joins)})
        select series, event_ticker, start_ts, state,
               case when p < 0.20 then '03-20c' when p < 0.50 then '20-50c' when p < 0.80 then '50-80c' else '80-97c' end as band,
               case when c < 10 then 'a <10' when c < 100 then 'b 10-100' when c < 1000 then 'c 100-1k' else 'd >=1k' end as size,
               sum(c) as w, count(*) as n,
               sum(c * (mid0 - p)) filter (where mid0 is not null) as spread_s, sum(c) filter (where mid0 is not null) as spread_w,
               {", ".join(f"sum(c * (mid{h} - mid0)) filter (where mid0 is not null and mid{h} is not null) as drift{h}_s, "
                          f"sum(c) filter (where mid0 is not null and mid{h} is not null) as drift{h}_w" for h in HS)},
               sum(c * (win - p)) as final_s
        from x group by all
        """).df()
        parts.append(part)
        print(f"{sr}: {int(part.n.sum()):,} trades in {part.event_ticker.nunique():,} games", flush=True)
    df = pd.concat(parts, ignore_index=True)
    df["split"] = np.where(df.start_ts < SPLIT, "train", "test")
    rng = np.random.default_rng(0)

    def summarize(d: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
        rows = []
        for k, g in d.groupby(keys):
            ev = g.groupby("event_ticker").sum(numeric_only=True)
            idx = rng.integers(0, len(ev), size=(500, len(ev)))
            row = {**dict(zip(keys, k if isinstance(k, tuple) else (k,))), "games": len(ev), "trades": int(ev.n.sum()),
                   "contracts": ev.w.sum()}
            for name, s, w in [("spread", "spread_s", "spread_w")] + [(f"drift{h}", f"drift{h}_s", f"drift{h}_w") for h in HS] \
                    + [("final", "final_s", "w")]:
                S, W = ev[s].fillna(0).to_numpy(), ev[w].fillna(0).to_numpy()
                if W.sum() == 0:
                    continue
                bs = S[idx].sum(1) / np.maximum(W[idx].sum(1), 1e-9)
                row[name] = 100 * S.sum() / W.sum()
                row[name + "_ci"] = f"[{100 * np.percentile(bs, 2.5):+.2f},{100 * np.percentile(bs, 97.5):+.2f}]"
            rows.append(row)
        return pd.DataFrame(rows)

    ff = lambda x: f"{x:,.2f}"  # noqa: E731
    print("\nMARKOUTS in cents per contract (+ = in the taker's favour). spread = mid before - price paid")
    a = summarize(df, ["state", "band"])
    print(a.to_string(index=False, float_format=ff))
    print("\nBY TRADE SIZE (all bands)")
    b = summarize(df, ["state", "size"])
    print(b.to_string(index=False, float_format=ff))
    print("\nPRE-GAME 50-80c BY SIZE AND SPLIT")
    c_ = summarize(df[(df.state == "pre") & (df.band == "50-80c")], ["size", "split"])
    print(c_.to_string(index=False, float_format=ff))
    a.to_csv(OUTDIR / "h7_markouts_state_band.csv", index=False)
    b.to_csv(OUTDIR / "h7_markouts_state_size.csv", index=False)
    c_.to_csv(OUTDIR / "h7_markouts_pre_fav_size.csv", index=False)
    summarize(df, ["series", "state"]).to_csv(OUTDIR / "h7_markouts_series_state.csv", index=False)


if __name__ == "__main__":
    main()
