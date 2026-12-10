"""Maker version of the day-before strategy, simulated on the Kalshi trade tape.

At T-24 h, on the side the model rates at least `edge` above the mid (side = home or away team market):
  post a bid at L = best bid + 1c (if that is still below the ask; else at the best bid).
  Filled at the first later trade in that market, before T-30 min, in which a taker SOLD that team's YES
  at a price <= L (we are at the top of the queue at L, having improved the bid).
  Unfilled orders are cancelled at T-30 min.
Filled orders are held to settlement; Kalshi maker fee 0.0175 p (1-p). One contract per game.
Fill assumptions are optimistic about queue position and ignore our own price impact.

    .venv/Scripts/python -m models.nba.maker_sim --season 2025
"""
from __future__ import annotations

import argparse

import duckdb
import numpy as np
import pandas as pd

from models.nba.data import NBA, R, kalshi_prices


def maker_fee(p):
    return 0.0175 * p * (1 - p)


def run(season: int, model: str, edges=(0.02, 0.04, 0.06), improve: float = 0.01) -> pd.DataFrame:
    d = pd.read_parquet(NBA / "pred_v2.parquet")
    k = kalshi_prices(offsets_min=(1440,))
    v = d.merge(k, on="game_id")
    v = v[(v.season == season)].dropna(subset=["home_bid", "home_ask", "away_bid", "away_ask", "start_ts"]).copy()
    v["mid_h"] = v.p_kalshi
    out = []
    con = duckdb.connect()
    for edge in edges:
        gap = v[model] - v.mid_h
        side_home = gap >= edge
        side_away = gap <= -edge
        s = v[side_home | side_away].copy()
        s["home_side"] = side_home[s.index]
        s["ticker"] = np.where(s.home_side, s.home_ticker, s.away_ticker)
        bid = np.where(s.home_side, s.home_bid, s.away_bid)
        ask = np.where(s.home_side, s.home_ask, s.away_ask)
        s["L"] = np.where(bid + improve < ask - 1e-9, bid + improve, bid)
        s["t0"] = (s.start_ts - 1440 * 60) * 1_000_000
        s["t1"] = (s.start_ts - 30 * 60) * 1_000_000
        con.register("orders", s[["game_id", "ticker", "L", "t0", "t1"]])
        f = con.execute(f"""
            select o.game_id, min(t.ts_us) as fill_ts
            from orders o join read_parquet('{R}/data/kalshi/trades/series=KXNBAGAME/*.parquet') t
              on t.ticker = o.ticker and t.ts_us > o.t0 and t.ts_us < o.t1
            where not t.taker_yes and t.yes_px / 1e4 <= o.L + 1e-9
            group by 1
        """).df()
        s = s.merge(f, on="game_id", how="left")
        filled = s.fill_ts.notna()
        pay = np.where(s.home_side, s.home_win, 1 - s.home_win).astype(float)
        cost = (s.L + maker_fee(s.L)).values
        pnl = (pay - cost)[filled.values]
        c = cost[filled.values]
        rng = np.random.default_rng(0)
        bs = [pnl[i].sum() / c[i].sum() for i in (rng.integers(0, len(pnl), len(pnl)) for _ in range(2000))] if len(pnl) else [np.nan]
        out.append(dict(edge=edge, orders=len(s), filled=int(filled.sum()), fill_rate=filled.mean(),
                        avg_price=float(s.L[filled].mean()), win_rate=float(pay[filled.values].mean()),
                        ret=pnl.sum() / c.sum() if len(pnl) else np.nan,
                        lo=np.quantile(bs, .025), hi=np.quantile(bs, .975),
                        unfilled_win_rate=float(pay[~filled.values].mean()) if (~filled).any() else np.nan))
    return pd.DataFrame(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--model", default="p_v3_24h")
    a = ap.parse_args()
    pd.set_option("display.width", 200)
    print(run(a.season, a.model).to_string(index=False, float_format=lambda x: f"{x:.3f}"))
