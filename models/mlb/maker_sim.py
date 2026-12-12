"""Maker version of the MLB day-before strategy, simulated on the Kalshi trade tape (exploratory: the 2026
holdout has already been looked at).

At T-x (default 24 h), on the team the model rates at least `edge` above the Kalshi mid:
  post a bid on that team's YES at L = best bid + 1c (if still below the ask; else at the best bid).
  optimistic fill:  first later trade before first pitch in which a taker SELLS that YES at <= L
  pessimistic fill: first later trade at < L (the price traded through our level)
Held to settlement, maker fee 0.0175 p (1 - p), one contract per game. Also the markout to the T-30 min mid
(the price move captured, before fees) and the return if every order had filled (no selection).

    .venv/Scripts/python -m models.mlb.maker_sim --season 2026
"""
from __future__ import annotations

import argparse

import duckdb
import numpy as np
import pandas as pd

from models.mlb.data import MLB, R, kalshi_prices


def maker_fee(p):
    return 0.0175 * p * (1 - p)


def boot(pnl, c, n=2000):
    if len(pnl) < 2:
        return np.nan, np.nan
    rng = np.random.default_rng(0)
    bs = [pnl[i].sum() / c[i].sum() for i in (rng.integers(0, len(pnl), len(pnl)) for _ in range(n))]
    return np.quantile(bs, .025), np.quantile(bs, .975)


def run(season: int, model: str, at: int, edges=(0.0, 0.02, 0.04, 0.06), improve=0.01) -> pd.DataFrame:
    d = pd.read_parquet(MLB / "pred_early.parquet")
    k = kalshi_prices(offsets_min=(at, 30))
    end = k[k.offset_min == 30][["game_pk", "p_kalshi"]].rename(columns={"p_kalshi": "p_end"})
    v = d.merge(k[k.offset_min == at], on="game_pk").merge(end, on="game_pk", how="left")
    v = v[v.season == season].dropna(subset=["home_bid", "home_ask", "away_bid", "away_ask", "start_ts"]).copy()
    out = []
    con = duckdb.connect()
    for edge in edges:
        gap = v[model] - v.p_kalshi
        s = v[(gap >= edge) | (gap <= -edge)].copy()
        s["home_side"] = (gap >= edge)[s.index] if edge > 0 else (gap > 0)[s.index]
        s["ticker"] = np.where(s.home_side, s.home_ticker, s.away_ticker)
        bid = np.where(s.home_side, s.home_bid, s.away_bid)
        ask = np.where(s.home_side, s.home_ask, s.away_ask)
        s["L"] = np.where(bid + improve < ask - 1e-9, bid + improve, bid).round(4)
        s["t0"] = (s.start_ts - at * 60) * 1_000_000
        s["t1"] = s.start_ts * 1_000_000
        con.register("orders", s[["game_pk", "ticker", "L", "t0", "t1"]])
        f = con.execute(f"""
            select o.game_pk,
                   min(case when t.yes_px / 1e4 <= o.L + 1e-9 then t.ts_us end) as f_opt,
                   min(case when t.yes_px / 1e4 <  o.L - 1e-9 then t.ts_us end) as f_pes
            from orders o join read_parquet('{R}/data/kalshi/trades/series=KXMLBGAME/*.parquet') t
              on t.ticker = o.ticker and t.ts_us > o.t0 and t.ts_us < o.t1
            where not t.taker_yes
            group by 1
        """).df()
        s = s.merge(f, on="game_pk", how="left")
        pay = np.where(s.home_side, s.home_win, 1 - s.home_win).astype(float)
        p_end_side = np.where(s.home_side, s.p_end, 1 - s.p_end)
        cost = (s.L + maker_fee(s.L)).values
        r = dict(edge=edge, orders=len(s), ret_all=(pay - cost).sum() / cost.sum())
        for rule in ("opt", "pes"):
            m = s[f"f_{rule}"].notna().values
            lo, hi = boot((pay - cost)[m], cost[m])
            r[f"fill_{rule}"] = m.mean()
            r[f"ret_{rule}"] = (pay - cost)[m].sum() / cost[m].sum() if m.any() else np.nan
            r[f"ci_{rule}"] = f"[{lo:+.3f},{hi:+.3f}]"
            r[f"mark_{rule}"] = np.nanmean((p_end_side - s.L.values)[m])
        r["win_filled"] = pay[s.f_opt.notna().values].mean()
        r["win_unfilled"] = pay[s.f_opt.isna().values].mean() if s.f_opt.isna().any() else np.nan
        r["px"] = s.L.mean()
        out.append(r)
    return pd.DataFrame(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--model", default="p_V1_early")
    ap.add_argument("--at", type=int, default=1440)
    a = ap.parse_args()
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    print(run(a.season, a.model, a.at).to_string(index=False, float_format=lambda x: f"{x:.3f}"))
