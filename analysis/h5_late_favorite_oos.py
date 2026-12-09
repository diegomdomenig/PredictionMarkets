"""H5: late-game favourite underpricing - out-of-sample test with a real-time trigger, plus capacity.

H1/H2 measure "minutes before market close". Close = end of game, which is not known in real time and
depends on the outcome (overtime/extra innings start when the underdog catches up; in MLB the bottom of the
9th is skipped when the home team leads). That can manufacture a favourite edge. Here the trigger uses only
information available live:

    elapsed = now - ESPN start time
    G_L     = median game length (close - start) of league L, estimated on TRAIN games only
    window  = elapsed in [G_L - 20 min, G_L - 5 min]          (fixed before looking at TEST)
    rule    = buy any outcome whose price is in [80c, 97c] as a taker, hold to settlement

Split: TRAIN = games starting before 2026-01-01, TEST = games from 2026-01-01.

Two evaluations:
  quotes  at target times start + G_L - k (k = 20, 15, 10, 5 min) take the latest 1-min candle with a two-sided
          quote that is <= 60 s old and before close; buy YES at the ask if ask in [0.80, 0.97].
  fills   every real taker trade inside the window that bought the 80-97c side (actual prices and sizes).
          Also used for capacity: contracts / $ / profit per game that takers actually executed.

Returns are per $ invested after the 0.07*p*(1-p) taker fee; 95% CIs by bootstrap over games.

    .venv/Scripts/python analysis/h5_late_favorite_oos.py
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUTDIR = ROOT / "analysis" / "output"
SPLIT = int(pd.Timestamp("2026-01-01", tz="UTC").timestamp())
LO, HI = 0.80, 0.97
WIN = (20, 5)          # window = [G - 20 min, G - 5 min]
KS = [20, 15, 10, 5]   # quote snapshots at G - k
FEE = 0.07
R = ROOT.as_posix()


def boot(ev: pd.DataFrame, n: int = 1000, seed: int = 0) -> tuple[float, float]:
    P, C = ev.pnl.to_numpy(), ev.cost.to_numpy()
    idx = np.random.default_rng(seed).integers(0, len(ev), size=(n, len(ev)))
    bs = P[idx].sum(1) / C[idx].sum(1)
    return float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def summarize(per_event: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    rows = []
    for k, g in per_event.groupby(keys):
        lo, hi = boot(g)
        rows.append({**dict(zip(keys, k if isinstance(k, tuple) else (k,))), "games": len(g),
                     "contracts": g.contracts.sum(), "cost_usd": g.cost.sum(), "pnl_usd": g.pnl.sum(),
                     "ret": g.pnl.sum() / g.cost.sum(), "ci_lo": lo, "ci_hi": hi})
    return pd.DataFrame(rows)


def main():
    OUTDIR.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 250)
    con = duckdb.connect()
    con.execute(f"""
    create temp table ev as
    select m.event_ticker, any_value(m.series) series, max(epoch(cast(m.close_time as timestamptz))) close_s,
           any_value(g.start_ts) start_s
    from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true) m
    join '{R}/data/kalshi/games.parquet' g using (event_ticker)
    where g.matched and m.result in ('yes', 'no')
    group by 1
    """)
    G = con.execute(f"""
        select series, median(close_s - start_s) g_len, count(*) train_games
        from ev where start_s < {SPLIT} and close_s > start_s group by 1""").df()
    print("typical game length from TRAIN (hours):")
    print(G.assign(g_h=G.g_len / 3600).drop(columns="g_len").to_string(index=False, float_format=lambda x: f"{x:.2f}"))
    con.register("glen", G)
    con.execute(f"""
    create temp table evg as
    select ev.*, glen.g_len, case when start_s < {SPLIT} then 'train' else 'test' end as split
    from ev join glen using (series)
    """)

    # ---- quotes -------------------------------------------------------------------------------------
    ks = ",".join(f"({k})" for k in KS)
    q = con.execute(f"""
    with m as (
        select ticker, event_ticker, result = 'yes' as win
        from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true) where result in ('yes', 'no')
    ),
    tg as (
        select m.*, e.series, e.split, e.close_s, h.k, (e.start_s + e.g_len - 60 * h.k)::bigint as t
        from m join evg e using (event_ticker), (values {ks}) h(k)
    ),
    c as (
        select ticker, ts, bid_c / 1e4 as bid, ask_c / 1e4 as ask
        from read_parquet('{R}/data/kalshi/candles/*/*.parquet', hive_partitioning = false)
        where bid_c > 0 and ask_c < 10000 and ask_c > bid_c
    )
    select tg.series, tg.split, tg.event_ticker, tg.k, tg.win, tg.t, tg.close_s, c.ts, c.ask
    from tg asof join c on tg.ticker = c.ticker and c.ts <= tg.t
    """).df()
    open_ = q[q.t < q.close_s]
    n_open = open_.groupby(["series", "split", "k"]).event_ticker.nunique().rename("games_open")
    q = open_[(open_.t - open_.ts <= 60) & (open_.ts < open_.close_s)]
    q = q[(q.ask >= LO) & (q.ask <= HI)].copy()
    q["pnl"] = q.win.astype(float) - q.ask - FEE * q.ask * (1 - q.ask)
    q["cost"], q["contracts"] = q.ask, 1.0
    qe = q.groupby(["series", "split", "k", "event_ticker"])[["pnl", "cost", "contracts"]].sum().reset_index()
    qs = summarize(qe, ["series", "split", "k"]).merge(n_open.reset_index(), on=["series", "split", "k"], how="left")
    qs["share_games_triggered"] = qs.games / qs.games_open
    qpool = summarize(qe, ["split", "k"])

    # ---- real taker fills ---------------------------------------------------------------------------
    f = con.execute(f"""
    with m as (
        select ticker, event_ticker, result = 'yes' as yes_won
        from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true) where result in ('yes', 'no')
    )
    select e.series, e.split, m.event_ticker,
           sum(t.count / 100.0) as contracts,
           sum(t.count / 100.0 * case when t.taker_yes then t.yes_px else 10000 - t.yes_px end / 1e4) as cost,
           sum(t.count / 100.0 * (case when t.taker_yes = m.yes_won then 1 else 0 end
                                  - case when t.taker_yes then t.yes_px else 10000 - t.yes_px end / 1e4
                                  - {FEE} * (t.yes_px / 1e4) * (1 - t.yes_px / 1e4))) as pnl
    from read_parquet('{R}/data/kalshi/trades/*/*.parquet', hive_partitioning = false) t
    join m using (ticker) join evg e using (event_ticker)
    where t.ts_us / 1e6 between e.start_s + e.g_len - {WIN[0] * 60} and e.start_s + e.g_len - {WIN[1] * 60}
      and t.ts_us / 1e6 < e.close_s
      and (case when t.taker_yes then t.yes_px else 10000 - t.yes_px end) between {int(LO * 1e4)} and {int(HI * 1e4)}
    group by all
    """).df()
    fs = summarize(f, ["series", "split"])
    fs["usd_per_game"] = fs.cost_usd / fs.games
    fs["profit_per_game"] = fs.pnl_usd / fs.games
    fpool = summarize(f, ["split"])

    def fmt(d):
        d = d.copy()
        d["ci"] = [f"[{a:+.3f},{b:+.3f}]" for a, b in zip(d.ci_lo, d.ci_hi)]
        return d.drop(columns=["ci_lo", "ci_hi"])

    ff = lambda x: f"{x:,.3f}"  # noqa: E731
    print(f"\nQUOTES: buy at ask in [{LO},{HI}] at start + G - k (fresh <=60s), after fee")
    print(fmt(qs).drop(columns=["contracts"]).to_string(index=False, float_format=ff))
    print("\nQUOTES pooled over leagues")
    print(fmt(qpool).drop(columns=["contracts"]).to_string(index=False, float_format=ff))
    print(f"\nFILLS: real taker buys at {LO}-{HI} with elapsed in [G-{WIN[0]}, G-{WIN[1]}] min, after fee")
    print(fmt(fs).to_string(index=False, float_format=ff))
    print("\nFILLS pooled over leagues")
    print(fmt(fpool).to_string(index=False, float_format=ff))
    qs.to_csv(OUTDIR / "h5_quotes.csv", index=False)
    fs.to_csv(OUTDIR / "h5_fills.csv", index=False)
    pd.concat([qpool.assign(kind="quotes"), fpool.assign(kind="fills")]).to_csv(OUTDIR / "h5_pooled.csv", index=False)


if __name__ == "__main__":
    main()
