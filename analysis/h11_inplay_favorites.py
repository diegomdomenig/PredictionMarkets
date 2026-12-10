"""H11 (round-2 R2-H2): in-play calibration at fixed points of the game, by pre-game favourite strength.

Replicates Backhoff-Veraguas et al. (2026) on our panel and adds MLB and soccer plus an after-fee check:
  - game points: the first ESPN play at which 25%, 50%, 75% and 90% of regulation has elapsed (real game
    clock, see h6_game_state.rem_sql; no use of the market close time)
  - quote: latest two-sided 1-min candle at or before that wall time, <= 90 s old
  - pre-game price: mid at ESPN start - 30 min (fresh), team markets only
Per (game point, pre-game strength bin): Platt slope b (b > 1 = compressed toward 50%), and the after-fee
return of buying YES at the ask when the in-play ask is 80-95c, train (< 2026) vs test (2026). CIs by game
bootstrap.

    .venv/Scripts/python analysis/h11_inplay_favorites.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "analysis"))
from h6_game_state import rem_sql  # noqa: E402
from h10_pregame_covariates import fit, logit  # noqa: E402

OUTDIR = ROOT / "analysis" / "output"
R = ROOT.as_posix()
FEE = 0.07
SPLIT = int(pd.Timestamp("2026-01-01", tz="UTC").timestamp())
POINTS = [0.25, 0.50, 0.75, 0.90]
SOCCER = {"KXEPLGAME", "KXLALIGAGAME", "KXSERIEAGAME", "KXBUNDESLIGAGAME", "KXLIGUE1GAME", "KXMLSGAME",
          "KXUCLGAME", "KXUELGAME"}


def boot_b(d: pd.DataFrame, n=200, seed=0):
    codes, uniq = pd.factorize(d.event_ticker)
    order = np.argsort(codes, kind="stable")
    starts = np.searchsorted(codes[order], np.arange(len(uniq) + 1))
    x, y = logit(d.mid.to_numpy())[:, None], d.win.to_numpy(float)
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(n):
        pick = rng.integers(0, len(uniq), len(uniq))
        rows = order[np.concatenate([np.arange(starts[i], starts[i + 1]) for i in pick])]
        bs.append(fit(x[rows], y[rows])[1])
    return np.percentile(bs, 2.5), np.percentile(bs, 97.5)


def ev(d: pd.DataFrame, n=1000, seed=1):
    e = d.groupby("event_ticker").agg(pnl=("pnl", "sum"), cost=("ask", "sum"))
    idx = np.random.default_rng(seed).integers(0, len(e), size=(n, len(e)))
    bs = e.pnl.to_numpy()[idx].sum(1) / e.cost.to_numpy()[idx].sum(1)
    return e.pnl.sum() / e.cost.sum(), np.percentile(bs, 2.5), np.percentile(bs, 97.5), len(e)


def main():
    pd.set_option("display.width", 250)
    con = duckdb.connect()
    con.execute("set memory_limit = '12GB'")
    pts = ",".join(f"({p})" for p in POINTS)
    con.execute(f"""
    create temp table gp as
    with pl as (
        select espn_id, league, ts, type, {rem_sql()} as rem
        from read_parquet('{R}/data/espn/plays/*/*.parquet', hive_partitioning = true) where ts is not null
    ),
    -- soccer key events are sparse (~22 a game): place the game point from kickoff / 2nd-half start instead
    sk as (
        select espn_id, min(ts) filter (where type = 'Kickoff') as k1,
               min(ts) filter (where type = 'Start 2nd Half') as k2
        from pl where league in ('epl','laliga','seriea','bundesliga','ligue1','mls','ucl','uel') group by 1
    )
    select pl.espn_id, f.f, min(pl.ts) as t
    from pl, (values {pts}) f(f)
    where pl.rem >= 0 and pl.rem <= 1 - f.f
      and pl.league not in ('epl','laliga','seriea','bundesliga','ligue1','mls','ucl','uel')
    group by all
    union all
    select sk.espn_id, f.f,
           case when f.f * 90 < 45 then sk.k1 + f.f * 90 * 60 else sk.k2 + (f.f * 90 - 45) * 60 end::bigint as t
    from sk, (values {pts}) f(f)
    where sk.k1 is not null and sk.k2 is not null
    """)
    d = con.execute(f"""
    with m as (
        select m.ticker, m.event_ticker, m.series, m.result = 'yes' as win, k.start_ts, k.espn_id::varchar as espn_id
        from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true) m
        join '{R}/data/kalshi/games.parquet' k using (event_ticker)
        where k.matched and m.result in ('yes', 'no') and split_part(m.ticker, '-', 3) <> 'TIE'
    ),
    tg as (select m.*, gp.f, gp.t from m join gp using (espn_id)
           union all select m.*, 0.0 as f, m.start_ts - 1800 as t from m),
    c as (
        select ticker, ts, bid_c / 1e4 as bid, ask_c / 1e4 as ask
        from read_parquet('{R}/data/kalshi/candles/*/*.parquet', hive_partitioning = false)
        where bid_c > 0 and ask_c < 10000 and ask_c > bid_c
    )
    select tg.*, c.bid, c.ask, (c.bid + c.ask) / 2 as mid, tg.t - c.ts as stale
    from tg asof join c on tg.ticker = c.ticker and c.ts <= tg.t
    """).df()
    d = d[d.stale <= 90].copy()
    pre = d[d.f == 0].set_index("ticker").mid.rename("pre")
    d = d[d.f > 0].join(pre, on="ticker")
    d = d[d.pre.notna() & d.mid.between(0.01, 0.99)].copy()
    d["win"] = d.win.astype(float)
    d["split"] = np.where(d.start_ts < SPLIT, "train", "test")
    d["sport"] = np.where(d.series.isin(SOCCER), "soccer", np.where(d.series == "KXMLBGAME", "mlb", "us-clock"))
    d["pre_bin"] = pd.cut(d.pre, [0, 0.2, 0.35, 0.65, 0.8, 1.0],
                          labels=["dog <20", "dog 20-35", "even 35-65", "fav 65-80", "fav >80"])
    print(f"in-play snapshots: {len(d):,} ({d.event_ticker.nunique():,} games)")

    rows = []
    for keys, g in d.groupby(["sport", "f", "pre_bin"], observed=True):
        if g.event_ticker.nunique() < 150:
            continue
        b = fit(logit(g.mid.to_numpy())[:, None], g.win.to_numpy(float))[1]
        lo, hi = boot_b(g)
        rows.append(dict(zip(["sport", "elapsed", "pre_bin"], keys), games=g.event_ticker.nunique(), b=b,
                         b_ci=f"[{lo:.2f},{hi:.2f}]"))
    cal = pd.DataFrame(rows)
    print("\nPLATT SLOPE b by sport x share of regulation elapsed x pre-game price of the team")
    print(cal.to_string(index=False, float_format=lambda v: f"{v:,.3f}"))

    t = d[d.ask.between(0.80, 0.95)].copy()
    t["pnl"] = t.win - t.ask - FEE * t.ask * (1 - t.ask)
    rows = []
    for keys, g in t.groupby(["sport", "f", "split"], observed=True):
        r, lo, hi, n = ev(g)
        rows.append(dict(zip(["sport", "elapsed", "split"], keys), games=n, avg_ask=g.ask.mean(), win_rate=g.win.mean(),
                         ret_net=r, ci=f"[{lo:+.3f},{hi:+.3f}]"))
    for keys, g in t[t.pre > 0.8].groupby(["f", "split"], observed=True):
        r, lo, hi, n = ev(g)
        rows.append(dict(sport="all, pre-game fav >80", elapsed=keys[0], split=keys[1], games=n, avg_ask=g.ask.mean(),
                         win_rate=g.win.mean(), ret_net=r, ci=f"[{lo:+.3f},{hi:+.3f}]"))
    evd = pd.DataFrame(rows)
    print("\nBUY YES AT THE ASK when the in-play ask is 80-95c (after fee)")
    print(evd.to_string(index=False, float_format=lambda v: f"{v:,.3f}"))
    cal.to_csv(OUTDIR / "h11_calibration.csv", index=False)
    evd.to_csv(OUTDIR / "h11_buy_fav.csv", index=False)


if __name__ == "__main__":
    main()
