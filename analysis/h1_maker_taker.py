"""H1: Kalshi sports - returns to takers vs makers by contract price and game phase (favorite-longshot bias).

Each trade is two positions: the taker bought one side (YES or NO) at price p, and the maker bought the
other side at 1-p. A position's return per $ invested is (win - p) / p, dollar-weighted.

Game phase uses the ESPN start time (data/kalshi/games.parquet) and the market close (= end of game):
  pre      before the ESPN start
  in       in play, more than 30 min before close
  late30   10-30 min before close
  late10   0-10 min before close
  (trades after close and in games without an ESPN match are dropped)

95% CIs: bootstrap over games (event_ticker), since all trades in a game share one outcome.

Fees (Kalshi, per contract, before per-order cent rounding):
  taker 0.07*p*(1-p); maker 0.0175*p*(1-p) on "quadratic_with_maker_fees" series (start date unknown).

Outputs (analysis/output/h1_*_{tag}.csv):
  overall    series x phase x role
  favdog     series x phase x role x {favourite (p>=0.5), longshot (p<0.5)}
  buckets    phase x role x 5c price bucket (all series pooled)

    .venv/Scripts/python analysis/h1_maker_taker.py [--series KXNBAGAME ...]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUTDIR = ROOT / "analysis" / "output"
TAKER_FEE, MAKER_FEE = 0.07, 0.0175
PHASES = ["pre", "in", "late30", "late10"]


def cells(con, series: list[str] | None) -> pd.DataFrame:
    """Per (series, phase, role, 5c bucket, event) sums: contracts, cost, payoff, fee base, trades."""
    where = "" if not series else "and m.series in (" + ",".join(f"'{s}'" for s in series) + ")"
    return con.execute(f"""
    with m as (
        select ticker, event_ticker, series, result = 'yes' as yes_won,
               epoch(cast(close_time as timestamptz)) as close_s
        from read_parquet('{ROOT.as_posix()}/data/kalshi/markets/*.parquet', union_by_name = true)
        where result in ('yes', 'no')
    ),
    g as (select event_ticker, start_ts from '{ROOT.as_posix()}/data/kalshi/games.parquet' where matched),
    t as (
        select m.event_ticker, m.series, t.yes_px / 1e4 as yp, t.count / 100.0 as c, t.taker_yes, m.yes_won,
               case when t.ts_us / 1e6 < g.start_ts then 'pre'
                    when m.close_s - t.ts_us / 1e6 > 1800 then 'in'
                    when m.close_s - t.ts_us / 1e6 > 600 then 'late30'
                    when m.close_s - t.ts_us / 1e6 >= 0 then 'late10' end as phase
        from read_parquet('{ROOT.as_posix()}/data/kalshi/trades/*/*.parquet', hive_partitioning = false) t
        join m using (ticker) join g using (event_ticker)
        where t.yes_px between 100 and 9900 {where}
    ),
    pos as (
        select event_ticker, series, phase, 'taker' as role, c, yp,
               case when taker_yes then yp else 1 - yp end as p,
               case when taker_yes then yes_won else not yes_won end as win
        from t where phase is not null
        union all
        select event_ticker, series, phase, 'maker' as role, c, yp,
               case when taker_yes then 1 - yp else yp end as p,
               case when taker_yes then not yes_won else yes_won end as win
        from t where phase is not null
    )
    select series, phase, role, least(floor(p * 20), 19)::int as b, event_ticker,
           sum(c) as contracts, sum(c * p) as cost, sum(c * win::int) as payoff,
           sum(c * yp * (1 - yp)) as fee_base, count(*) as n
    from pos group by all
    """).df()


def summarize(df: pd.DataFrame, keys: list[str], n_boot: int = 500, seed: int = 0) -> pd.DataFrame:
    """Dollar-weighted gross/net return per group with a cluster bootstrap over events."""
    rng = np.random.default_rng(seed)
    rows = []
    for k, g in df.groupby(keys):
        ev = g.groupby("event_ticker")[["contracts", "cost", "payoff", "fee_base", "n"]].sum()
        fee_rate = TAKER_FEE if (dict(zip(keys, k)).get("role") == "taker") else MAKER_FEE
        cost, pay, fee = ev.cost.to_numpy(), ev.payoff.to_numpy(), ev.fee_base.to_numpy() * fee_rate
        idx = rng.integers(0, len(ev), size=(n_boot, len(ev)))
        bs_g = pay[idx].sum(1) / cost[idx].sum(1) - 1
        bs_n = (pay[idx].sum(1) - fee[idx].sum(1)) / cost[idx].sum(1) - 1
        rows.append({**dict(zip(keys, k)), "trades": int(ev.n.sum()), "games": len(ev),
                     "contracts": ev.contracts.sum(), "avg_price": cost.sum() / ev.contracts.sum(),
                     "win_rate": pay.sum() / ev.contracts.sum(),
                     "ret_gross": pay.sum() / cost.sum() - 1,
                     "g_lo": np.percentile(bs_g, 2.5), "g_hi": np.percentile(bs_g, 97.5),
                     "ret_net": (pay.sum() - fee.sum()) / cost.sum() - 1,
                     "n_lo": np.percentile(bs_n, 2.5), "n_hi": np.percentile(bs_n, 97.5)})
    out = pd.DataFrame(rows)
    if "phase" in out:
        out["phase"] = pd.Categorical(out.phase, PHASES, ordered=True)
        out = out.sort_values([c for c in keys])
    return out


def show(df: pd.DataFrame, title: str) -> None:
    d = df.copy()
    d["ci_gross"] = [f"[{a:+.3f},{b:+.3f}]" for a, b in zip(d.g_lo, d.g_hi)]
    d["ci_net"] = [f"[{a:+.3f},{b:+.3f}]" for a, b in zip(d.n_lo, d.n_hi)]
    d = d.drop(columns=["g_lo", "g_hi", "n_lo", "n_hi", "contracts"])
    print(f"\n{title}")
    print(d.to_string(index=False, float_format=lambda x: f"{x:,.3f}"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", nargs="*")
    args = ap.parse_args()
    OUTDIR.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 250)
    df = cells(duckdb.connect(), args.series)
    df["side"] = np.where(df.b >= 10, "fav", "dog")
    print(f"games: {df.event_ticker.nunique():,}  trades: {int(df.n.sum() / 2):,}")
    tag = "_".join(args.series) if args.series else "all"

    ov = summarize(df, ["series", "phase", "role"])
    show(ov, "OVERALL by series x phase x role (return per $ invested)")
    fd = summarize(df[df.role == "taker"], ["series", "phase", "side", "role"])
    show(fd, "TAKER favourite (p>=50c) vs longshot (p<50c)")
    bk = df.assign(bucket=[f"{b*5:02d}-{b*5+5:02d}c" for b in df.b])
    bt = summarize(bk, ["phase", "role", "bucket"])
    show(bt[bt.role == "taker"], "TAKER by phase x price bucket (all series)")
    for name, d in (("overall", ov), ("favdog", fd), ("buckets", bt)):
        d.to_csv(OUTDIR / f"h1_{name}_{tag}.csv", index=False)


if __name__ == "__main__":
    main()
