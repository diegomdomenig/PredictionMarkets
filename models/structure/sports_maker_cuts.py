"""Who earns as a maker in the pre-game sports book (on-disk data): cuts H14 did not make.

Maker side of every pre-game trade (trade time < scheduled start start_ts, so no in-game information) in US game
markets, by trade size, ET hour of the trade, weekend, hours before start and maker price band; maker fee per the
series (0.0175 * fee_multiplier, from data/structure/series.parquet). Event-clustered bootstrap CIs.
Train = 2025 games, test = 2026 games.

    .venv/Scripts/python models/structure/sports_maker_cuts.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
D = (ROOT / "data").as_posix()
RES = ROOT / "analysis" / "output"
SERIES = ["KXNBAGAME", "KXNFLGAME", "KXNCAAMBGAME", "KXNHLGAME", "KXMLBGAME", "KXNCAAFGAME", "KXWNBAGAME"]
SPLIT = pd.Timestamp("2026-01-01", tz="UTC").timestamp()


def boot(e, rng, reps=300):
    r = []
    for _ in range(reps):
        k = e[rng.integers(0, len(e), len(e))]
        r.append(k[:, 0].sum() / k[:, 1].sum())
    return np.quantile(r, [0.025, 0.975])


def main():
    pd.set_option("display.width", 220)
    rng = np.random.default_rng(3)
    s = pd.read_parquet(ROOT / "data/structure/series.parquet").set_index("series")
    con = duckdb.connect()
    con.execute("set threads to 3")
    con.execute("set memory_limit = '3GB'")
    parts = []
    for sr in SERIES:
        mf = 0.0175 * float(s.loc[sr, "fee_multiplier"]) if "maker" in s.loc[sr, "fee_type"] else 0.0
        tf = 0.07 * float(s.loc[sr, "fee_multiplier"])
        df = con.execute(f"""
        with m as (select ticker, event_ticker, result = 'yes' as yw from '{D}/kalshi/markets/{sr}.parquet'
                   where result in ('yes', 'no')),
             g as (select event_ticker, start_ts from '{D}/kalshi/games.parquet' where matched),
             t as (select m.event_ticker, g.start_ts, t.ts_us / 1e6 as ts, t.count / 100.0 as c, t.yes_px / 1e4 as yp,
                          t.taker_yes, m.yw
                   from read_parquet('{D}/kalshi/trades/series={sr}/*.parquet') t join m using (ticker)
                   join g using (event_ticker)
                   where t.yes_px between 300 and 9700 and t.ts_us / 1e6 < g.start_ts)
        select event_ticker, start_ts,
               case when c < 1.5 then '1' when c < 9.5 then '2-9' when c < 99.5 then '10-99'
                    when c < 999.5 then '100-999' else '1000+' end as size,
               extract(hour from timezone('America/New_York', to_timestamp(ts))) as hr,
               extract(isodow from timezone('America/New_York', to_timestamp(ts))) >= 6 as weekend,
               case when start_ts - ts < 3600 then '<1h' when start_ts - ts < 6 * 3600 then '1-6h'
                    when start_ts - ts < 86400 then '6-24h' else '>24h' end as hb,
               case when (case when taker_yes then 1 - yp else yp end) < 0.3 then 'q<30'
                    when (case when taker_yes then 1 - yp else yp end) < 0.5 then 'q30-50'
                    when (case when taker_yes then 1 - yp else yp end) < 0.7 then 'q50-70' else 'q70+' end as qb,
               sum(c * (case when taker_yes then 1 - yp else yp end)) as cost,
               sum(c * ((taker_yes <> yw)::int - (case when taker_yes then 1 - yp else yp end)
                        - {mf} * yp * (1 - yp))) as pnl,
               sum(c * yp * (1 - yp)) as pq, sum(c) as contracts
        from t group by all
        """).df()
        df["series"] = sr
        parts.append(df)
        print(f"  {sr}: {df.contracts.sum():,.0f} pre-game contracts", flush=True)
    df = pd.concat(parts, ignore_index=True)
    df["split"] = np.where(df.start_ts < SPLIT, "train", "test")
    df["hour"] = pd.cut(df.hr, [-1, 5, 9, 12, 16, 19, 23], labels=["0-5", "6-9", "10-12", "13-16", "17-19", "20-23"])
    out = []
    for keys in (["size"], ["hour"], ["weekend"], ["hb"], ["qb", "size"], ["hb", "size"]):
        for k, g in df.groupby(keys + ["split"], observed=True):
            e = g.groupby("event_ticker")[["pnl", "cost"]].sum().values
            lo, hi = boot(e, rng)
            out.append(dict(cut="+".join(keys), cell=str(k[:-1] if len(k) > 2 else k[0]), split=k[-1],
                            contracts=g.contracts.sum(), maker_ret=g.pnl.sum() / g.cost.sum(), lo=lo, hi=hi))
    o = pd.DataFrame(out)
    o.to_csv(RES / "structure_sports_maker_cuts.csv", index=False)
    print(o.to_string(index=False, float_format=lambda v: f"{v:.3f}"))


if __name__ == "__main__":
    main()
