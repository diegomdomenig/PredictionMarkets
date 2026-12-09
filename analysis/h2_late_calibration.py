"""H2: Kalshi game-market calibration as a function of time to close (replicates Moshrefi 2026).

Two clocks:
  end    k minutes before close_time. For game markets close_time is the end of the game (it falls a
         normal game length after the ESPN start), so this is "minutes left in the game".
  start  k minutes relative to the ESPN start time (negative = before the start), for matched games only.
For each settled market and horizon, take the latest 1-min candle at or before the target with a two-sided
quote, and keep it only if it is at most --max-stale-min old (default 1). Late in games the book is often
one-sided (99c bid, no ask), so without this filter the "1 minute left" quote is typically ~25 minutes old.
Then per (series, clock, horizon):
  - Platt fit  logit(P(win)) = a + b * logit(mid)   (b > 1: prices too close to 50% -> favourites underpriced)
  - calibration by price bucket
  - executable edge: buy YES at the ask when ask in [lo, hi], after taker fee 0.07*p*(1-p)
95% CIs by bootstrap over events (games).

    .venv/Scripts/python analysis/h2_late_calibration.py [--series KXNBAGAME KXNHLGAME]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUTDIR = ROOT / "analysis" / "output"
HORIZONS = {"end": [240, 120, 60, 30, 20, 10, 5, 2, 1],
            "start": [-1440, -360, -120, -60, -30, -10, -2, 30, 60, 90]}
TAKER_FEE = 0.07


def snapshots(con, series: list[str] | None) -> pd.DataFrame:
    sf = "" if not series else "where series in (" + ",".join(f"'{s}'" for s in series) + ")"
    hz = ",".join(f"('{c}', {h})" for c, hs in HORIZONS.items() for h in hs)
    return con.execute(f"""
    with m as (
        select ticker, event_ticker, series, result = 'yes' as win,
               epoch(cast(close_time as timestamptz))::bigint as close_s
        from read_parquet('{ROOT.as_posix()}/data/kalshi/markets/*.parquet', union_by_name = true)
        where result in ('yes', 'no')
    ),
    g as (select event_ticker, start_ts from '{ROOT.as_posix()}/data/kalshi/games.parquet' where matched),
    targets as (
        select m.*, h.clock, h.k,
               case when h.clock = 'end' then close_s - 60 * h.k else g.start_ts + 60 * h.k end as t
        from m left join g using (event_ticker), (values {hz}) h(clock, k)
        where h.clock = 'end' or g.start_ts is not null
    ),
    c as (
        select ticker, ts, bid_c / 1e4 as bid, ask_c / 1e4 as ask
        from read_parquet('{ROOT.as_posix()}/data/kalshi/candles/*/*.parquet', hive_partitioning = false)
        where bid_c > 0 and ask_c < 10000 and ask_c > bid_c
    )
    select t.series, t.event_ticker, t.ticker, t.clock, t.k, t.win, c.bid, c.ask, (c.bid + c.ask) / 2 as mid,
           t.t - c.ts as staleness_s
    from (select * from targets {sf}) t
    asof join c on t.ticker = c.ticker and c.ts <= t.t
    """).df()


def platt(mid: np.ndarray, win: np.ndarray, iters: int = 50) -> tuple[float, float]:
    """Logistic regression of win on logit(mid) via Newton-Raphson. Returns (a, b)."""
    x = np.log(np.clip(mid, 1e-4, 1 - 1e-4) / (1 - np.clip(mid, 1e-4, 1 - 1e-4)))
    X = np.column_stack([np.ones_like(x), x])
    w = np.array([0.0, 1.0])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-X @ w))
        H = X.T @ (X * (p * (1 - p))[:, None]) + 1e-9 * np.eye(2)
        step = np.linalg.solve(H, X.T @ (win - p))
        w += step
        if np.abs(step).max() < 1e-8:
            break
    return float(w[0]), float(w[1])


def boot_platt(df: pd.DataFrame, n: int = 300, seed: int = 0) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    codes, uniq = pd.factorize(df.event_ticker)
    order = np.argsort(codes, kind="stable")
    starts = np.searchsorted(codes[order], np.arange(len(uniq) + 1))
    mid, win = df.mid.to_numpy()[order], df.win.to_numpy(float)[order]
    bs = []
    for _ in range(n):
        pick = rng.integers(0, len(uniq), len(uniq))
        rows = np.concatenate([np.arange(starts[i], starts[i + 1]) for i in pick])
        bs.append(platt(mid[rows], win[rows])[1])
    return float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def edge(df: pd.DataFrame, lo: float, hi: float) -> dict:
    d = df[(df.ask >= lo) & (df.ask < hi)]
    if d.empty:
        return dict(n=0)
    fee = TAKER_FEE * d.ask * (1 - d.ask)
    pnl = d.win.astype(float) - d.ask - fee
    ev = d.assign(pnl=pnl).groupby("event_ticker").agg(pnl=("pnl", "sum"), cost=("ask", "sum"))
    rng = np.random.default_rng(1)
    P, C = ev.pnl.to_numpy(), ev.cost.to_numpy()
    idx = rng.integers(0, len(ev), size=(500, len(ev)))
    bs = P[idx].sum(1) / C[idx].sum(1)
    return dict(n=len(d), games=len(ev), avg_ask=d.ask.mean(), win_rate=d.win.mean(),
                ret_per_dollar=pnl.sum() / d.ask.sum(),
                ci=(np.percentile(bs, 2.5), np.percentile(bs, 97.5)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", nargs="*")
    ap.add_argument("--max-stale-min", type=float, default=1)
    args = ap.parse_args()
    OUTDIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    df = snapshots(con, args.series)
    df = df[df.staleness_s <= args.max_stale_min * 60]
    rows = []
    total = df.groupby("series").event_ticker.nunique()
    for (s, clock, k), g in df.groupby(["series", "clock", "k"]):
        if g.event_ticker.nunique() < 30:
            continue
        a, b = platt(g.mid.to_numpy(), g.win.to_numpy(float))
        lo, hi = boot_platt(g, n=200)
        fav = edge(g, 0.80, 0.97)
        dog = edge(g, 0.03, 0.40)
        rows.append(dict(series=s, clock=clock, k=k, markets=len(g), games=g.event_ticker.nunique(),
                         games_share=g.event_ticker.nunique() / total[s],
                         platt_a=a, platt_b=b, b_ci=f"[{lo:.2f},{hi:.2f}]",
                         brier=float(((g.mid - g.win) ** 2).mean()),
                         fav_buy_80_97_ret=fav.get("ret_per_dollar"),
                         fav_ci=None if not fav.get("n") else f"[{fav['ci'][0]:+.3f},{fav['ci'][1]:+.3f}]",
                         dog_buy_03_40_ret=dog.get("ret_per_dollar"),
                         dog_ci=None if not dog.get("n") else f"[{dog['ci'][0]:+.3f},{dog['ci'][1]:+.3f}]"))
    out = pd.DataFrame(rows)
    out["order"] = np.where(out.clock == "start", out.k, 10_000 - out.k)  # chronological within a game
    out = out.sort_values(["series", "order"]).drop(columns="order")
    pd.set_option("display.width", 220)
    print(out.to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    tag = "_".join(args.series) if args.series else "all"
    out.to_csv(OUTDIR / f"h2_calibration_{tag}.csv", index=False)


if __name__ == "__main__":
    main()
