"""Tests 1-2 (pre-registered in research_notes/Deep dive/structure/00_preregistration.md).

Test 1: calibration slope/intercept of the hourly-candle mid by category x horizon, horizon measured from the
        ex-ante expected expiration E (not close_time, which moves on early close). Event-clustered bootstrap.
Test 2: buy the favourite (or the longshot) side at the ask at each horizon, taker fee, held to settlement.
        Return per $, holding days, simple annualised return; carry note in the report.

Also writes the point-in-time quote panel used by later scripts:
  data/structure/quotes.parquet  one row per (market, horizon): bid, ask, mid, age, outcome, days to settlement

    .venv/Scripts/python models/structure/calib.py               # anchor = expected expiration (primary)
    .venv/Scripts/python models/structure/calib.py --anchor close   # robustness (look-ahead artefact size)
Outputs: analysis/output/structure_calib_<anchor>.csv, structure_fav_<anchor>.csv, log to stdout.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pmlab import DATA  # noqa: E402

OUT = DATA / "structure"
RES = ROOT / "analysis" / "output"
H = {"1h": 1 / 24, "6h": 0.25, "1d": 1, "3d": 3, "1w": 7, "2w": 14, "1m": 30, "3m": 91, "6m": 182, "12m": 365}
SPLIT = pd.Timestamp("2026-01-01", tz="UTC")
TAKER, MAKER = 0.07, 0.0175



def epoch_s(x) -> pd.Series:
    """Seconds since epoch for a datetime-like Series, whatever its resolution (ns / us / s)."""
    return pd.to_datetime(x, utc=True, format="ISO8601").dt.as_unit("s").astype("int64")

def quotes(anchor: str) -> pd.DataFrame:
    s = pd.read_parquet(OUT / "sample.parquet")
    # Ex-ante scheduled end: E minus the series' structural settlement buffer. The buffer is estimated from
    # NO-resolved markets, which run to their deadline (a YES in a "by date X" market closes early), so it does
    # not depend on any market's own outcome.
    u = pd.read_parquet(OUT / "universe.parquet", columns=["series", "result", "E", "close_time"])
    no = u[u.result == "no"]
    gap = ((no.E - no.close_time).dt.total_seconds().clip(lower=0)).groupby(no.series).median()
    s["buffer_s"] = s.series.map(gap).fillna(0)
    s["A"] = (s.E - pd.to_timedelta(s.buffer_s, unit="s")) if anchor == "E" else s.close_time
    rows = []
    for name, d in H.items():
        t = s.A - pd.to_timedelta(d, unit="D")
        ok = (t >= s.open_time + pd.Timedelta(hours=1)) & (t < s.close_time)
        x = s[ok].assign(h=name, h_days=d, t=epoch_s(t[ok]))
        rows.append(x)
    q = pd.concat(rows, ignore_index=True)
    con = duckdb.connect()
    con.execute("set threads to 4")
    con.register("q", q[["ticker", "h", "t"]])
    c = con.execute(f"""
        with c as (select ticker, ts, bid_c / 1e4 as bid, ask_c / 1e4 as ask
                   from read_parquet('{OUT.as_posix()}/candles60/*.parquet')
                   where bid_c > 0 and ask_c < 10000 and ask_c > bid_c)
        select q.ticker, q.h, c.bid, c.ask, q.t - c.ts as age
        from q asof left join c on q.ticker = c.ticker and c.ts <= q.t
    """).df()
    q = q.merge(c, on=["ticker", "h"], how="left")
    maxage = np.where(q.h_days < 1, 2 * 3600, 24 * 3600)
    q = q[q.bid.notna() & (q.age <= maxage)].copy()
    q["mid"] = (q.bid + q.ask) / 2
    q["spread"] = q.ask - q.bid
    q["yes"] = (q.result == "yes").astype(int)
    q["days_to_settle"] = (epoch_s(q.settlement_ts) - q.t) / 86400
    q["split"] = np.where(q.close_time < SPLIT, "train", "test")
    return q


def logit_fit(x: np.ndarray, y: np.ndarray, w=None, iters=25):
    """Newton-Raphson for logit P(y) = a + b x."""
    X = np.column_stack([np.ones_like(x), x])
    w = np.ones_like(x) if w is None else w
    beta = np.array([0.0, 1.0])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(X @ beta)))
        g = X.T @ (w * (y - p))
        Hm = (X * (w * p * (1 - p))[:, None]).T @ X
        try:
            step = np.linalg.solve(Hm, g)
        except np.linalg.LinAlgError:
            return np.array([np.nan, np.nan])
        beta = beta + step
        if np.abs(step).max() < 1e-8:
            break
    return beta


def calib_cell(g: pd.DataFrame, reps: int, rng) -> dict:
    m = g.mid.clip(0.01, 0.99).values
    x, y = np.log(m / (1 - m)), g.yes.values.astype(float)
    a, b = logit_fit(x, y)
    ev = g.event_ticker.values
    codes, uniq = pd.factorize(ev)
    idx = [np.flatnonzero(codes == i) for i in range(len(uniq))]
    bs = []
    for _ in range(reps):
        pick = rng.integers(0, len(idx), len(idx))
        ii = np.concatenate([idx[i] for i in pick])
        bs.append(logit_fit(x[ii], y[ii])[1])
    bs = np.array(bs)
    bs = bs[np.isfinite(bs)]
    return dict(n=len(g), events=len(uniq), a=a, b=b, b_lo=np.quantile(bs, 0.025) if len(bs) else np.nan,
                b_hi=np.quantile(bs, 0.975) if len(bs) else np.nan,
                brier=np.mean((m - y) ** 2), resid=np.mean(y - m))


def boot_ret(g: pd.DataFrame, reps: int, rng):
    e = g.groupby("event_ticker")[["pnl", "cost"]].sum().values
    if len(e) < 2:
        return np.nan, np.nan
    r = []
    for _ in range(reps):
        k = e[rng.integers(0, len(e), len(e))]
        r.append(k[:, 0].sum() / k[:, 1].sum())
    return np.quantile(r, [0.025, 0.975])


def side_returns(q: pd.DataFrame, side: str) -> pd.DataFrame:
    fav_yes = q.mid >= 0.5
    buy_yes = fav_yes if side == "fav" else ~fav_yes
    px = np.where(buy_yes, q.ask, 1 - q.bid)
    pay = np.where(buy_yes, q.yes, 1 - q.yes)
    midp = np.where(buy_yes, q.mid, 1 - q.mid)
    out = q[["ticker", "event_ticker", "series", "cat", "h", "h_days", "split", "days_to_settle", "spread"]].copy()
    out["px"], out["pay"], out["midp"] = px, pay, midp
    out["cost"] = px
    out["pnl"] = pay - px - TAKER * px * (1 - px)
    out["pnl_mid"] = pay - midp
    return out[(out.px > 0) & (out.px < 1)]


def band(p):
    return pd.cut(p, [0, 0.03, 0.15, 0.3, 0.5, 0.7, 0.85, 0.95, 0.97, 1.0],
                  labels=["<3", "3-15", "15-30", "30-50", "50-70", "70-85", "85-95", "95-97", "97+"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--anchor", choices=["E", "close"], default="E")
    ap.add_argument("--reps", type=int, default=300)
    args = ap.parse_args()
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 500)
    rng = np.random.default_rng(1)
    q = quotes(args.anchor)
    if args.anchor == "E":
        q.to_parquet(OUT / "quotes.parquet")
    print(f"quotes: {len(q):,} (market, horizon) rows, {q.ticker.nunique():,} markets, {q.event_ticker.nunique():,} events")
    order = list(H)
    # ---- Test 1
    rows = []
    for (cat, h), g in q.groupby(["cat", "h"]):
        if g.event_ticker.nunique() < 15:
            continue
        rows.append(dict(cat=cat, h=h, **calib_cell(g, args.reps, rng)))
    for h, g in q.groupby("h"):
        rows.append(dict(cat="ALL", h=h, **calib_cell(g, args.reps, rng)))
    for (sp, h), g in q.groupby(["split", "h"]):
        rows.append(dict(cat=f"ALL-{sp}", h=h, **calib_cell(g, args.reps, rng)))
    c = pd.DataFrame(rows)
    c["h"] = pd.Categorical(c.h, order, ordered=True)
    c = c.sort_values(["cat", "h"])
    c.to_csv(RES / f"structure_calib_{args.anchor}.csv", index=False)
    print("\nTest 1: calibration slope b (b>1 = too compressed toward 50%), event-clustered 95% CI")
    piv = c.assign(s=[f"{b:.2f} [{lo:.2f},{hi:.2f}] n{n}" for b, lo, hi, n in zip(c.b, c.b_lo, c.b_hi, c.events)])
    print(piv.pivot(index="cat", columns="h", values="s").to_string())

    # ---- Test 2
    rows = []
    for side in ("fav", "dog"):
        r = side_returns(q, side)
        r["band"] = band(r.px)
        for keys in (["h"], ["h", "band"], ["cat", "h"], ["h", "split"]):
            for k, g in r.groupby(keys, observed=True):
                k = k if isinstance(k, tuple) else (k,)
                if g.event_ticker.nunique() < 15:
                    continue
                lo, hi = boot_ret(g, args.reps, rng)
                ret = g.pnl.sum() / g.cost.sum()
                dd = g.days_to_settle.clip(lower=1 / 24).mean()
                rows.append(dict(side=side, keys="+".join(keys), **dict(zip(keys, map(str, k))), n=len(g),
                                 events=g.event_ticker.nunique(), px=g.px.mean(), ret=ret, lo=lo, hi=hi,
                                 ret_mid=g.pnl_mid.sum() / g.midp.sum(), spread=g.spread.mean(),
                                 days=dd, ann=ret * 365 / dd))
    f = pd.DataFrame(rows)
    f.to_csv(RES / f"structure_fav_{args.anchor}.csv", index=False)
    for keys in ("h", "h+band", "cat+h", "h+split"):
        print(f"\nTest 2: taker at the ask, held to settlement, by {keys}")
        x = f[f["keys"] == keys].drop(columns=["keys"]).dropna(axis=1, how="all")
        print(x.to_string(index=False, float_format=lambda v: f"{v:.3f}"))


if __name__ == "__main__":
    main()
