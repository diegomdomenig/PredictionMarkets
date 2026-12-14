"""Tests 3-4 (pre-registered in research_notes/Deep dive/structure/00_preregistration.md).

Test 4 (population): the maker side of every sampled trade, held to settlement, after the series' maker fee;
  cells by category, horizon (E - trade time), maker price band, trade size, ET hour, weekend; markouts at
  +1h / +1d / +1w from the hourly-candle mid, signed for the maker.
Test 3 (simulation, H14 method): at t = E - h (h = 1d, 1w, 1m, 3m) rest a one-contract order to buy the favourite
  side (and, separately, the longshot side) at bid+1c (inside the spread) or at the bid; window W = min(h/2, 7d);
  optimistic fill = first trade at our price, pessimistic = first trade through our price.

    .venv/Scripts/python models/structure/maker.py
Needs: data/structure/sample.parquet, trades/, candles60/, quotes.parquet (from calib.py), trades_meta.csv
Outputs: analysis/output/structure_pop_*.csv, structure_sim*.csv, data/structure/sim_orders.parquet
"""
from __future__ import annotations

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
SPLIT = pd.Timestamp("2026-01-01", tz="UTC")
O = OUT.as_posix()



def epoch_s(x) -> pd.Series:
    """Seconds since epoch for a datetime-like Series, whatever its resolution (ns / us / s)."""
    return pd.to_datetime(x, utc=True, format="ISO8601").dt.as_unit("s").astype("int64")

def boot(e: np.ndarray, rng, reps=300):
    if len(e) < 2:
        return np.nan, np.nan
    r = []
    for _ in range(reps):
        k = e[rng.integers(0, len(e), len(e))]
        r.append(k[:, 0].sum() / k[:, 1].sum())
    return tuple(np.quantile(r, [0.025, 0.975]))


def meta() -> pd.DataFrame:
    m = pd.read_csv(OUT / "trades_meta.csv").drop_duplicates("ticker", keep="last")
    m["oldest_ts"] = epoch_s(m.oldest.fillna("2100-01-01T00:00:00Z")) * 10**6
    return m


def population(con) -> pd.DataFrame:
    s = pd.read_parquet(OUT / "sample.parquet")
    s["E_ts"] = epoch_s(s.E)
    s["mfee"] = np.where(s.fee_type.str.contains("maker"), 0.0175 * s.fee_multiplier.astype(float), 0.0)
    s["tfee"] = 0.07 * s.fee_multiplier.astype(float)
    s["yes_won"] = s.result == "yes"
    s["test"] = s.close_time >= SPLIT
    con.register("s", s[["ticker", "event_ticker", "series", "cat", "E_ts", "mfee", "tfee", "yes_won", "test"]])
    df = con.execute(f"""
        with t as (select t.*, s.* exclude (ticker),
                      t.yes_px / 1e4 as yp, t.count / 100.0 as c, t.ts_us // 1000000 as ts
                   from read_parquet('{O}/trades/*.parquet') t join s using (ticker)
                   where t.yes_px between 100 and 9900),
        c as (select ticker, ts, (bid_c + ask_c) / 2e4 as mid from read_parquet('{O}/candles60/*.parquet')
              where bid_c > 0 and ask_c < 10000 and ask_c > bid_c),
        x as (select t.*, case when taker_yes then 1 - yp else yp end as q,
                     (taker_yes <> yes_won) as mwin, t.ts + 3600 as t1, t.ts + 86400 as t2, t.ts + 7 * 86400 as t3
              from t)
        select x.*, c1.mid as m1, c2.mid as m2, c3.mid as m3
        from x
        asof left join c c1 on x.ticker = c1.ticker and c1.ts <= x.t1
        asof left join c c2 on x.ticker = c2.ticker and c2.ts <= x.t2
        asof left join c c3 on x.ticker = c3.ticker and c3.ts <= x.t3
    """).df()
    df["p"] = 1 - df.q
    df["mpnl"] = df.c * (df.mwin.astype(float) - df.q - df.mfee * df.q * (1 - df.q))
    df["tpnl"] = df.c * ((~df.mwin).astype(float) - df.p - df.tfee * df.p * (1 - df.p))
    df["mcost"], df["tcost"] = df.c * df.q, df.c * df.p
    # markouts for the maker, in price points per contract: value of maker's side at the later mid minus q
    for k in ("m1", "m2", "m3"):
        side_mid = np.where(df.taker_yes, 1 - df[k], df[k])
        df[f"mk_{k}"] = side_mid - df.q
    hd = (df.E_ts - df.ts) / 86400
    df["hz"] = pd.cut(hd, [-1e9, 1 / 24, 0.25, 1, 3, 7, 30, 91, 1e9],
                      labels=["<1h", "1-6h", "6h-1d", "1-3d", "3d-1w", "1w-1m", "1-3m", "3m+"])
    df["qband"] = pd.cut(df.q, [0, 0.05, 0.15, 0.3, 0.5, 0.7, 0.85, 0.95, 1],
                         labels=["<5", "5-15", "15-30", "30-50", "50-70", "70-85", "85-95", "95+"])
    df["size"] = pd.cut(df.c, [0, 1.5, 9.5, 99.5, 999.5, 1e12], labels=["1", "2-9", "10-99", "100-999", "1000+"])
    et = pd.to_datetime(df.ts, unit="s", utc=True).dt.tz_convert("America/New_York")
    df["hour_et"] = pd.cut(et.dt.hour, [-1, 5, 9, 12, 16, 20, 23], labels=["0-5", "6-9", "10-12", "13-16", "17-20", "21-23"])
    df["weekend"] = et.dt.dayofweek >= 5
    df["split"] = np.where(df.test, "test", "train")
    return df


def summarize(df: pd.DataFrame, keys: list[str], rng, min_ev=10) -> pd.DataFrame:
    rows = []
    for k, g in df.groupby(keys, observed=True):
        k = k if isinstance(k, tuple) else (k,)
        e = g.groupby("event_ticker")[["mpnl", "mcost"]].sum()
        if len(e) < min_ev:
            continue
        lo, hi = boot(e.values, rng)
        w = g.c
        rows.append(dict(**dict(zip(keys, map(str, k))), trades=len(g), events=len(e), contracts=w.sum(),
                         q=np.average(g.q, weights=w), maker_ret=g.mpnl.sum() / g.mcost.sum(), lo=lo, hi=hi,
                         taker_ret=g.tpnl.sum() / g.tcost.sum(),
                         mk_1h=np.average(g.mk_m1.fillna(0), weights=w * g.mk_m1.notna()) if g.mk_m1.notna().any() else np.nan,
                         mk_1d=np.average(g.mk_m2.fillna(0), weights=w * g.mk_m2.notna()) if g.mk_m2.notna().any() else np.nan,
                         mk_1w=np.average(g.mk_m3.fillna(0), weights=w * g.mk_m3.notna()) if g.mk_m3.notna().any() else np.nan,
                         settle_pts=(g.mpnl.sum() / w.sum())))
    return pd.DataFrame(rows)


def simulate(con) -> pd.DataFrame:
    q = pd.read_parquet(OUT / "quotes.parquet")
    q = q[q.h.isin(["1d", "1w", "1m", "3m"]) & q.want_trades]
    m = meta()
    q = q.merge(m[["ticker", "truncated", "oldest_ts"]], on="ticker", how="inner")
    q = q[(q.truncated == 0) | (q.oldest_ts <= q.t * 10**6)]
    W = np.minimum(q.h_days / 2, 7) * 86400
    q["t_end"] = np.minimum(q.t + W, epoch_s(q.close_time)).astype("int64")
    q["L"] = np.where(q.bid + 0.01 < q.ask - 1e-9, q.bid + 0.01, q.bid).round(4)
    q["A"] = np.where(q.ask - 0.01 > q.bid + 1e-9, q.ask - 0.01, q.ask).round(4)
    con.register("o", q[["ticker", "h", "t", "t_end", "L", "A"]])
    f = con.execute(f"""
        select o.ticker, o.h,
               min(case when not tr.taker_yes and tr.yes_px / 1e4 <= o.L + 1e-9 then tr.ts_us end) as b_opt,
               min(case when not tr.taker_yes and tr.yes_px / 1e4 <  o.L - 1e-9 then tr.ts_us end) as b_pes,
               min(case when tr.taker_yes and tr.yes_px / 1e4 >= o.A - 1e-9 then tr.ts_us end) as a_opt,
               min(case when tr.taker_yes and tr.yes_px / 1e4 >  o.A + 1e-9 then tr.ts_us end) as a_pes
        from o join read_parquet('{O}/trades/*.parquet') tr
          on tr.ticker = o.ticker and tr.ts_us > o.t * 1000000 and tr.ts_us <= o.t_end * 1000000
        group by 1, 2
    """).df()
    q = q.merge(f, on=["ticker", "h"], how="left")
    mf = np.where(q.fee_type.str.contains("maker"), 0.0175 * q.fee_multiplier.astype(float), 0.0)
    yw = q.yes.astype(float).values
    fav_yes = (q.mid >= 0.5).values
    rows = []
    for side in ("fav", "dog"):
        buy_yes = fav_yes if side == "fav" else ~fav_yes
        px = np.where(buy_yes, q.L, 1 - q.A)
        pay = np.where(buy_yes, yw, 1 - yw)
        fo = np.where(buy_yes, q.b_opt.notna(), q.a_opt.notna())
        fp = np.where(buy_yes, q.b_pes.notna(), q.a_pes.notna())
        d = q[["ticker", "event_ticker", "series", "cat", "h", "split", "mid", "spread", "days_to_settle"]].copy()
        d["side"], d["px"], d["pay"], d["f_opt"], d["f_pes"] = side, px, pay, fo, fp
        d["pnl"] = pay - px - mf * px * (1 - px)
        d["cost"] = px
        rows.append(d)
    p = pd.concat(rows, ignore_index=True)
    p = p[(p.px > 0.005) & (p.px < 0.995)]
    p["band"] = pd.cut(p.px, [0, 0.15, 0.3, 0.5, 0.7, 0.85, 0.95, 1], labels=["<15", "15-30", "30-50", "50-70", "70-85", "85-95", "95+"])
    p.to_parquet(OUT / "sim_orders.parquet")
    return p


def summarize_sim(p: pd.DataFrame, keys: list[str], rng, min_ev=10) -> pd.DataFrame:
    rows = []
    for k, g in p.groupby(keys, observed=True):
        k = k if isinstance(k, tuple) else (k,)
        if g.event_ticker.nunique() < min_ev:
            continue
        r = dict(**dict(zip(keys, map(str, k))), orders=len(g), events=g.event_ticker.nunique(), px=g.px.mean(),
                 ret_all=g.pnl.sum() / g.cost.sum(), days=g.days_to_settle.mean())
        for rule in ("opt", "pes"):
            h = g[g[f"f_{rule}"]]
            e = h.groupby("event_ticker")[["pnl", "cost"]].sum().values
            lo, hi = boot(e, rng)
            r[f"fill_{rule}"] = len(h) / len(g)
            r[f"ret_{rule}"] = h.pnl.sum() / h.cost.sum() if len(h) else np.nan
            r[f"ci_{rule}"] = f"[{lo:+.3f},{hi:+.3f}]"
        rows.append(r)
    return pd.DataFrame(rows)


def main():
    pd.set_option("display.width", 260)
    pd.set_option("display.max_rows", 400)
    pd.set_option("display.max_columns", 30)
    rng = np.random.default_rng(2)
    con = duckdb.connect()
    con.execute("set threads to 4")
    con.execute("set memory_limit = '3GB'")
    df = population(con)
    df.drop(columns=["t1", "t2", "t3"]).to_parquet(OUT / "pop_trades.parquet")
    print(f"population: {len(df):,} trades, {df.c.sum():,.0f} contracts, {df.ticker.nunique():,} markets, "
          f"{df.event_ticker.nunique():,} events")
    ff = lambda v: f"{v:.3f}"  # noqa: E731
    for keys in (["split"], ["cat"], ["cat", "split"], ["hz"], ["hz", "split"], ["qband"], ["qband", "split"],
                 ["hz", "qband"], ["size"], ["size", "split"], ["hour_et"], ["weekend"], ["cat", "hz"],
                 ["cat", "qband"], ["cat", "size"]):
        t = summarize(df, keys, rng)
        t.to_csv(RES / f"structure_pop_{'_'.join(keys)}.csv", index=False)
        print(f"\nTest 4: maker side of sampled trades, by {keys}")
        print(t.to_string(index=False, float_format=ff))
    p = simulate(con)
    print(f"\nTest 3: {len(p):,} simulated orders")
    for keys in (["side", "h"], ["side", "h", "split"], ["side", "h", "band"], ["side", "cat", "h"]):
        t = summarize_sim(p, keys, rng)
        t.to_csv(RES / f"structure_sim_{'_'.join(keys)}.csv", index=False)
        print(f"\nTest 3: resting orders by {keys}")
        print(t.to_string(index=False, float_format=ff))


if __name__ == "__main__":
    main()
