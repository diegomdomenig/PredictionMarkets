"""H14: can a MAKER capture the pre-game favourite bias (H1b/H9)?

Part A - population: the maker side of every pre-game trade (the counterparty of the H1b takers). Maker price
  q = 1 - taker price, maker fee 0.0175 q (1 - q), held to settlement. This is what all resting liquidity
  together earned; a new entrant gets a subset of these fills.

Part B - simulated resting orders, no model. For every settled game market, at T0 = 24 h / 6 h / 1 h before
  the first ESPN play, take the minute-candle quote (<= 60 min old) and post, one contract each:
    bid   at L = best bid + 1c if that is still below the ask, else at the best bid   -> long YES at L
    offer at A = best ask - 1c if that is still above the bid, else at the best ask   -> long NO at 1 - A
  Fill rules (cancelled at the first play if not filled):
    optimistic   first later trade at our price or better for the taker (bid: taker sells YES at <= L)
    pessimistic  first later trade THROUGH our price (bid: yes_px < L) - we are surely filled, but only
                 when the price has moved past us
  The truth lies between: improving the bid by 1c puts us first in the queue (optimistic is right), joining
  an existing level puts us at the back (pessimistic is closer).
  Reported by the T0 mid band of the market and the side; long the underdog = bid on a 20-50c market or
  offer on a 50-80c market (two-way US games). Also: return if EVERY order had filled at its price (no
  selection), so filled minus all = the adverse-selection cost; and the pre-game markout (mid at the first
  play minus our price, for our position).

Train = games before 2026, test = 2026 (as in H1b).

    .venv/Scripts/python analysis/h14_maker.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "analysis"))
from h6_game_state import R, SPLIT, boot, summarize  # noqa: E402

OUTDIR = ROOT / "analysis" / "output"
SOCCER = {"KXEPLGAME", "KXUCLGAME", "KXUELGAME", "KXLALIGAGAME", "KXSERIEAGAME", "KXBUNDESLIGAGAME",
          "KXLIGUE1GAME", "KXMLSGAME"}
MFEE = 0.0175
OFFSETS = (1440, 360, 60)


def band(x):
    return np.select([x < 0.2, x < 0.5, x < 0.8], ["03-20c", "20-50c", "50-80c"], "80-97c")


BASE = f"""
    m as (select ticker, event_ticker, series, result = 'yes' as yes_won
          from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true) where result in ('yes', 'no')),
    g as (select event_ticker, espn_id::varchar as espn_id, start_ts from '{R}/data/kalshi/games.parquet' where matched),
    f as (select espn_id, min(ts) as first_ts from read_parquet('{R}/data/espn/plays/*/*.parquet', hive_partitioning = true)
          where ts is not null group by 1)
"""


def part_a(con) -> pd.DataFrame:
    df = con.execute(f"""
    with {BASE},
    t as (select m.series, m.event_ticker, g.start_ts, t.count / 100.0 as c, t.yes_px / 1e4 as yp,
                 case when t.taker_yes then 1 - t.yes_px / 1e4 else t.yes_px / 1e4 end as q,
                 (t.taker_yes <> m.yes_won) as win
          from read_parquet('{R}/data/kalshi/trades/*/*.parquet', hive_partitioning = false) t
          join m using (ticker) join g using (event_ticker) join f using (espn_id)
          where t.yes_px between 300 and 9700 and t.ts_us / 1e6 < f.first_ts)
    select series, event_ticker, start_ts,
           case when q < 0.2 then '03-20c' when q < 0.5 then '20-50c' when q < 0.8 then '50-80c' else '80-97c' end as band,
           sum(c) as contracts, sum(c * q) as cost, sum(c * (win::int - q - {MFEE} * yp * (1 - yp))) as pnl, count(*) as n
    from t group by all
    """).df()
    df["split"] = np.where(df.start_ts < SPLIT, "train", "test")
    df["sport"] = np.where(df.series.isin(SOCCER), "soccer", "us")
    return summarize(df, ["sport", "band", "split"])


def orders(con) -> pd.DataFrame:
    """One row per (market, T0) with the quote at T0 and the mid just before the first play."""
    base = con.execute(f"""
    with {BASE}
    select m.ticker, m.event_ticker, m.series, m.yes_won, g.start_ts, f.first_ts
    from m join g using (event_ticker) join f using (espn_id)
    """).df()
    rows = []
    for off in OFFSETS:
        rows.append(base.assign(off=off, t=(base.first_ts - off * 60).astype("int64")))
    rows.append(base.assign(off=0, t=(base.first_ts - 60).astype("int64")))  # end-of-pregame mid for markouts
    o = pd.concat(rows, ignore_index=True)
    con.register("o", o[["ticker", "off", "t"]])
    q = con.execute(f"""
        with c as (select ticker, ts, bid_c / 1e4 as bid, ask_c / 1e4 as ask
                   from read_parquet('{R}/data/kalshi/candles/*/*.parquet', hive_partitioning = false)
                   where bid_c > 0 and ask_c < 10000 and ask_c > bid_c)
        select o.ticker, o.off, c.bid, c.ask, o.t - c.ts as age
        from o asof left join c on o.ticker = c.ticker and c.ts <= o.t
    """).df()
    q = q[q.age <= 3600]
    o = o.merge(q[["ticker", "off", "bid", "ask"]], on=["ticker", "off"])
    end = o[o.off == 0].assign(mid_end=lambda d: (d.bid + d.ask) / 2)[["ticker", "mid_end"]]
    o = o[o.off > 0].merge(end, on="ticker", how="left")
    o["mid"] = (o.bid + o.ask) / 2
    o["spread"] = o.ask - o.bid
    o["L"] = np.where(o.bid + 0.01 < o.ask - 1e-9, o.bid + 0.01, o.bid).round(4)
    o["A"] = np.where(o.ask - 0.01 > o.bid + 1e-9, o.ask - 0.01, o.ask).round(4)
    return o


def fills(con, o: pd.DataFrame) -> pd.DataFrame:
    out = []
    for s, os_ in o.groupby("series"):
        con.register("os_", os_[["ticker", "off", "t", "first_ts", "L", "A"]])
        f = con.execute(f"""
            select os_.ticker, os_.off,
                   min(case when not tr.taker_yes and tr.yes_px / 1e4 <= os_.L + 1e-9 then tr.ts_us end) as b_opt,
                   min(case when not tr.taker_yes and tr.yes_px / 1e4 <  os_.L - 1e-9 then tr.ts_us end) as b_pes,
                   min(case when tr.taker_yes and tr.yes_px / 1e4 >= os_.A - 1e-9 then tr.ts_us end) as a_opt,
                   min(case when tr.taker_yes and tr.yes_px / 1e4 >  os_.A + 1e-9 then tr.ts_us end) as a_pes
            from os_ join read_parquet('{R}/data/kalshi/trades/series={s}/*.parquet', hive_partitioning = false) tr
              on tr.ticker = os_.ticker and tr.ts_us > os_.t * 1000000 and tr.ts_us < os_.first_ts * 1000000
            group by 1, 2
        """).df()
        out.append(os_.merge(f, on=["ticker", "off"], how="left"))
        print(f"  fills {s}: {len(os_)} orders", flush=True)
    return pd.concat(out, ignore_index=True)


def part_b(o: pd.DataFrame) -> pd.DataFrame:
    """Long-format positions: one row per (order, side)."""
    yw = o.yes_won.astype(float).values
    bid = pd.DataFrame(dict(side="bid", px=o.L, pay=yw, mark=o.mid_end - o.L, f_opt=o.b_opt.notna(), f_pes=o.b_pes.notna()))
    off = pd.DataFrame(dict(side="offer", px=1 - o.A, pay=1 - yw, mark=o.A - o.mid_end, f_opt=o.a_opt.notna(), f_pes=o.a_pes.notna()))
    keep = o[["event_ticker", "series", "start_ts", "off", "mid", "spread"]].reset_index(drop=True)
    p = pd.concat([pd.concat([keep, bid.reset_index(drop=True)], axis=1),
                   pd.concat([keep, off.reset_index(drop=True)], axis=1)], ignore_index=True)
    p["band"] = band(p.mid.values)
    p["split"] = np.where(p.start_ts < SPLIT, "train", "test")
    p["sport"] = np.where(p.series.isin(SOCCER), "soccer", "us")
    p["pnl"] = p.pay - p.px - MFEE * p.px * (1 - p.px)
    p["cost"] = p.px
    p["contracts"], p["n"] = 1, 1
    return p


def summarize_b(p: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    rows = []
    for k, g in p.groupby(keys, observed=True):
        r = dict(zip(keys, k))
        r["orders"] = len(g)
        r["ret_all"] = g.pnl.sum() / g.cost.sum()
        for rule in ("opt", "pes"):
            h = g[g[f"f_{rule}"]]
            ev = h.groupby("event_ticker")[["pnl", "cost"]].sum()
            lo, hi = boot(ev) if len(ev) > 1 else (np.nan, np.nan)
            r[f"fill_{rule}"] = len(h) / len(g)
            r[f"ret_{rule}"] = h.pnl.sum() / h.cost.sum() if len(h) else np.nan
            r[f"ci_{rule}"] = f"[{lo:+.3f},{hi:+.3f}]"
            r[f"mark_{rule}"] = h.mark.mean()
        un = g[~g.f_opt]
        r["win_filled_opt"] = g[g.f_opt].pay.mean()
        r["win_unfilled"] = un.pay.mean() if len(un) else np.nan
        r["px"] = g.px.mean()
        rows.append(r)
    return pd.DataFrame(rows)


def main():
    pd.set_option("display.width", 300)
    pd.set_option("display.max_columns", 40)
    con = duckdb.connect()
    con.execute("set threads to 4")

    a = part_a(con)
    a = a.assign(ci=[f"[{x:+.3f},{y:+.3f}]" for x, y in zip(a.ci_lo, a.ci_hi)]).drop(columns=["ci_lo", "ci_hi"])
    print("\nPart A: maker side of every pre-game trade, by MAKER price band, after maker fee")
    print(a.to_string(index=False, float_format=lambda x: f"{x:,.3f}"))
    a.to_csv(OUTDIR / "h14_population.csv", index=False)

    o = orders(con)
    print(f"\n{len(o)} (market, T0) quotes; median spread {o.spread.median():.3f}")
    o = fills(con, o)
    o.to_parquet(OUTDIR / "h14_orders.parquet")
    p = part_b(o)
    p = p[p.band.isin(["20-50c", "50-80c"])]
    f = lambda x: f"{x:.3f}"  # noqa: E731
    s1 = summarize_b(p, ["sport", "off", "band", "side", "split"])
    print("\nPart B: resting one-contract orders from T0 to the first play, held to settlement, maker fee paid")
    print(s1.to_string(index=False, float_format=f))
    s1.to_csv(OUTDIR / "h14_rest.csv", index=False)
    # long-underdog in US two-way games, by league, test only
    us = p[(p.sport == "us") & (((p.band == "20-50c") & (p.side == "bid")) | ((p.band == "50-80c") & (p.side == "offer")))]
    s2 = summarize_b(us, ["series", "off", "split"])
    print("\nPart B, US leagues, long the underdog (bid on 20-50c or offer on 50-80c), by league")
    print(s2.to_string(index=False, float_format=f))
    s2.to_csv(OUTDIR / "h14_rest_dog_series.csv", index=False)


if __name__ == "__main__":
    main()
