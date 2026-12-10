"""H10 (round-2 R2-H8, R2-H9/H10, R2-H14, R2-H18): do covariates known before the start add to Kalshi's
pre-game price?

Decision time T = ESPN start - 30 min; p = bid/ask mid of the latest two-sided 1-min candle (<= 2 min old).
Team markets only (soccer draw markets excluded). Conditional-calibration regression, one covariate at a time:

    logit P(win) = a + b*logit(p) + c*x          null: c = 0

with 95% CIs on c from a bootstrap over games, fitted separately on TRAIN (< 2026) and TEST (2026). Plus a
tradability check: buy YES at the ask / NO at 1 - bid in the extreme quintiles of x, after the taker fee.

Covariates (all known at T):
  surprise_k   R2-H8: sum over the team's previous k games of (outcome - its own pre-game p) [k = 1, 3, 5, 10]
  streak       signed run of consecutive wins (+) / losses (-) going into the game
  imb_small    R2-H9/10: pre-game taker flow on this market before T, (YES - NO) / total contracts, for parent
  imb_large      orders (same market, second and side aggregated) of <= 10 and >= 1,000 contracts
  spread       R2-H18: quoted spread at T (interacted: c on logit(p)*spread tests FLB vs maker competition)
  rest_diff    R2-H14: own minus opponent days since previous game (ESPN schedule), capped at 7
  b2b          own team on the second day of a back-to-back (rest < 1.5 days), opponent not

    .venv/Scripts/python analysis/h10_pregame_covariates.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pmlab.games import SERIES_TO_LEAGUE, score  # noqa: E402

OUTDIR = ROOT / "analysis" / "output"
R = ROOT.as_posix()
FEE = 0.07
SPLIT = int(pd.Timestamp("2026-01-01", tz="UTC").timestamp())
SOCCER = {"KXEPLGAME", "KXLALIGAGAME", "KXSERIEAGAME", "KXBUNDESLIGAGAME", "KXLIGUE1GAME", "KXMLSGAME",
          "KXUCLGAME", "KXUELGAME"}


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def fit(X: np.ndarray, y: np.ndarray, iters: int = 30) -> np.ndarray:
    X = np.column_stack([np.ones(len(X)), X])
    w = np.zeros(X.shape[1])
    w[1] = 1.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-X @ w))
        H = X.T @ (X * (p * (1 - p))[:, None]) + 1e-6 * np.eye(X.shape[1])
        step = np.linalg.solve(H, X.T @ (y - p))
        w += step
        if np.abs(step).max() < 1e-8:
            break
    return w


def cond_calib(d: pd.DataFrame, x: str, n_boot: int = 300, seed: int = 0) -> dict:
    d = d[d[x].notna()]
    if d.event_ticker.nunique() < 100:
        return {}
    xs = (d[x] - d[x].mean()) / (d[x].std() or 1)  # c per 1 SD of x
    X = np.column_stack([logit(d.mid.to_numpy()), xs.to_numpy()])
    y = d.win.to_numpy(float)
    w = fit(X, y)
    codes, uniq = pd.factorize(d.event_ticker)
    order = np.argsort(codes, kind="stable")
    starts = np.searchsorted(codes[order], np.arange(len(uniq) + 1))
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(n_boot):
        pick = rng.integers(0, len(uniq), len(uniq))
        rows = order[np.concatenate([np.arange(starts[i], starts[i + 1]) for i in pick])]
        bs.append(fit(X[rows], y[rows])[2])
    return dict(n=len(d), games=len(uniq), b=w[1], c_per_sd=w[2], c_lo=np.percentile(bs, 2.5),
                c_hi=np.percentile(bs, 97.5), sd_x=d[x].std())


def quintile_ev(d: pd.DataFrame, x: str) -> pd.DataFrame:
    d = d[d[x].notna()].copy()
    d["q"] = pd.qcut(d[x].rank(method="first"), 5, labels=["Q1 low", "Q2", "Q3", "Q4", "Q5 high"])
    d["pnl_yes"] = d.win - d.ask - FEE * d.ask * (1 - d.ask)
    d["pnl_no"] = (1 - d.win) - (1 - d.bid) - FEE * d.bid * (1 - d.bid)
    g = d.groupby("q", observed=True).agg(markets=("win", "size"), x_mean=(x, "mean"), resid_c=("resid", "mean"),
                                          buy_yes=("pnl_yes", "sum"), cost_yes=("ask", "sum"),
                                          buy_no=("pnl_no", "sum"), cost_no=("cost_no", "sum"))
    g["resid_c"] *= 100
    g["ret_yes"] = g.buy_yes / g.cost_yes
    g["ret_no"] = g.buy_no / g.cost_no
    return g[["markets", "x_mean", "resid_c", "ret_yes", "ret_no"]].reset_index()


def build(con) -> pd.DataFrame:
    d = con.execute(f"""
    with m as (
        select m.ticker, m.event_ticker, m.series, m.yes_sub_title, split_part(m.ticker, '-', 3) as code,
               m.result = 'yes' as win, k.start_ts, k.home, k.away, k.espn_id::varchar as espn_id
        from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true) m
        join '{R}/data/kalshi/games.parquet' k using (event_ticker)
        where k.matched and m.result in ('yes', 'no') and split_part(m.ticker, '-', 3) <> 'TIE'
    ),
    tg as (select *, start_ts - 1800 as t from m),
    c as (
        select ticker, ts, bid_c / 1e4 as bid, ask_c / 1e4 as ask
        from read_parquet('{R}/data/kalshi/candles/*/*.parquet', hive_partitioning = false)
        where bid_c > 0 and ask_c < 10000 and ask_c > bid_c
    )
    select tg.*, c.bid, c.ask, (c.bid + c.ask) / 2 as mid, tg.t - c.ts as stale
    from tg asof join c on tg.ticker = c.ticker and c.ts <= tg.t
    """).df()
    d = d[(d.stale <= 120) & d.mid.between(0.02, 0.98)].copy()
    d["win"] = d.win.astype(float)
    d["resid"] = d.win - d.mid
    d["cost_no"] = 1 - d.bid
    d["spread"] = d.ask - d.bid
    d["split"] = np.where(d.start_ts < SPLIT, "train", "test")
    d["soccer"] = d.series.isin(SOCCER)

    # ---- flow before T, by parent-order size --------------------------------------------------------
    flow = con.execute(f"""
    with k as (select event_ticker, start_ts from '{R}/data/kalshi/games.parquet' where matched),
    m as (select ticker, event_ticker from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true)),
    par as (
        select t.ticker, t.ts_us // 1000000 as sec, t.taker_yes, sum(t.count / 100.0) as c
        from read_parquet('{R}/data/kalshi/trades/*/*.parquet', hive_partitioning = false) t
        join m using (ticker) join k using (event_ticker)
        where t.ts_us / 1e6 < k.start_ts - 1800
        group by all
    )
    select ticker,
           sum(case when c <= 10 then (case when taker_yes then c else -c end) end)
             / nullif(sum(case when c <= 10 then c end), 0) as imb_small,
           sum(case when c >= 1000 then (case when taker_yes then c else -c end) end)
             / nullif(sum(case when c >= 1000 then c end), 0) as imb_large,
           sum(case when c <= 10 then c end) as vol_small, sum(case when c >= 1000 then c end) as vol_large
    from par group by 1
    """).df()
    d = d.merge(flow, on="ticker", how="left")
    d.loc[d.vol_small.fillna(0) < 50, "imb_small"] = np.nan
    d.loc[d.vol_large.fillna(0) < 2000, "imb_large"] = np.nan

    # ---- team identity, surprise history and streaks (chronological per team) --------------------------
    d["team"] = d.series + ":" + d.code
    d = d.sort_values(["team", "start_ts"])
    g = d.groupby("team")
    d["surprise"] = d.resid
    for k in (1, 3, 5, 10):
        d[f"surprise_{k}"] = g.surprise.transform(lambda s: s.shift(1).rolling(k, min_periods=k).sum())

    def streak(s):
        out, run = [], 0
        for w in s.to_numpy():
            out.append(run)
            run = run + 1 if (w == 1 and run >= 0) else (1 if w == 1 else (run - 1 if run <= 0 else -1))
        return pd.Series(out, index=s.index)
    d["streak"] = g.win.transform(streak)
    first = g.cumcount()
    d.loc[first < 3, "streak"] = np.nan

    # ---- rest days from the ESPN schedule (US leagues) -----------------------------------------------------
    sched = con.execute(f"select league, espn_id, start_ts, home, away from read_parquet('{R}/data/espn/games/*.parquet')").df()
    long = pd.concat([sched.rename(columns={"home": "tname"}).assign(opp=sched.away),
                      sched.rename(columns={"away": "tname"}).assign(opp=sched.home)])[["league", "espn_id", "start_ts", "tname"]]
    long = long.sort_values(["league", "tname", "start_ts"])
    long["rest"] = long.groupby(["league", "tname"]).start_ts.diff() / 86400
    rest = long.set_index(["espn_id", "tname"]).rest

    def side(r):
        h, a = score(r.yes_sub_title, r.home), score(r.yes_sub_title, r.away)
        return (r.home, r.away) if h > a else (r.away, r.home) if a > h else (None, None)
    st = d.apply(side, axis=1, result_type="expand")
    d["own"], d["opp"] = st[0], st[1]
    d["rest_own"] = [rest.get((e, t), np.nan) if t else np.nan for e, t in zip(d.espn_id, d.own)]
    d["rest_opp"] = [rest.get((e, t), np.nan) if t else np.nan for e, t in zip(d.espn_id, d.opp)]
    d["rest_diff"] = d.rest_own.clip(upper=7) - d.rest_opp.clip(upper=7)
    d["b2b"] = np.where(d.rest_own.isna() | d.rest_opp.isna(), np.nan,
                        ((d.rest_own < 1.5) & (d.rest_opp >= 1.5)).astype(float)
                        - ((d.rest_opp < 1.5) & (d.rest_own >= 1.5)).astype(float))
    d["league"] = d.series.map(SERIES_TO_LEAGUE)
    return d


def main():
    OUTDIR.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 250)
    con = duckdb.connect()
    con.execute("set memory_limit = '12GB'")
    d = build(con)
    d.drop(columns=["home", "away"]).to_parquet(OUTDIR / "h10_panel.parquet")
    print(f"team markets with a fresh quote at T-30: {len(d):,} ({d.event_ticker.nunique():,} games)")

    covs = ["surprise_1", "surprise_3", "surprise_5", "surprise_10", "streak", "imb_small", "imb_large",
            "rest_diff", "b2b"]
    rows = []
    for x in covs:
        for grp, sub in [("all", d), ("us", d[~d.soccer]), ("soccer", d[d.soccer])]:
            if x in ("rest_diff", "b2b") and grp != "us":
                continue
            for sp in ("train", "test"):
                r = cond_calib(sub[sub.split == sp], x)
                if r:
                    rows.append(dict(x=x, group=grp, split=sp, **r))
    res = pd.DataFrame(rows)
    res["ci"] = [f"[{a:+.3f},{b:+.3f}]" for a, b in zip(res.c_lo, res.c_hi)]
    print("\nCONDITIONAL CALIBRATION: c = change in log-odds of winning per 1 SD of x, holding Kalshi's price fixed")
    print(res.drop(columns=["c_lo", "c_hi"]).to_string(index=False, float_format=lambda v: f"{v:,.3f}"))
    res.to_csv(OUTDIR / "h10_condcalib.csv", index=False)

    # R2-H18: FLB slope vs spread (maker competition)
    d["spread_t"] = d.groupby("league").spread.transform(lambda s: pd.qcut(s.rank(method="first"), 3, labels=["tight", "mid", "wide"]))
    rows = []
    for (sp, t), sub in d.groupby(["split", "spread_t"], observed=True):
        w = fit(logit(sub.mid.to_numpy())[:, None], sub.win.to_numpy(float))
        rows.append(dict(split=sp, spread_tercile=t, markets=len(sub), avg_spread_c=100 * sub.spread.mean(), b=w[1]))
    flb = pd.DataFrame(rows)
    print("\nR2-H18: calibration slope b by within-league spread tercile (b > 1: prices too compressed toward 50%)")
    print(flb.to_string(index=False, float_format=lambda v: f"{v:,.3f}"))
    flb.to_csv(OUTDIR / "h10_flb_spread.csv", index=False)

    print("\nTRADABILITY: quintiles of x, TEST games, buy YES at ask / NO at 1-bid after fee")
    for x in ["surprise_3", "surprise_10", "imb_small", "imb_large", "rest_diff"]:
        q = quintile_ev(d[d.split == "test"], x)
        print(f"\n  {x}")
        print(q.to_string(index=False, float_format=lambda v: f"{v:,.3f}"))
        q.to_csv(OUTDIR / f"h10_quintiles_{x}.csv", index=False)


if __name__ == "__main__":
    main()
