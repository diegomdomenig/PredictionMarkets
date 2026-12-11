"""Day-before (T-24 h) model vs Kalshi on a given season: accuracy, line-move capture, hold-to-settlement trading.

Pre-registered for the 2026-27 holdout (2026-12-10): model p_v3_24h; threshold 4c edge after fee is the primary
trading result, others are shown for context.

    .venv/Scripts/python -m models.nba.holdout --season 2026 --model p_v3_24h
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from models.nba.data import NBA, kalshi_prices
from models.nba.evaluate import fee, logloss, paired_diff


def evaluate(season: int, model: str, edges=(0.02, 0.04, 0.06, 0.08), preds: str = "pred_v2.parquet") -> None:
    d = pd.read_parquet(NBA / preds)
    k = kalshi_prices(offsets_min=(1440, 30))
    w = k.pivot(index="game_id", columns="offset_min", values=["p_kalshi", "home_ask", "away_ask", "home_bid", "away_bid"])
    w.columns = [f"{a}_{b}" for a, b in w.columns]
    v = d.merge(w.reset_index(), on="game_id")
    v = v[v.season == season].dropna(subset=["p_kalshi_1440", "home_ask_1440", "away_ask_1440"]).copy()
    print(f"season {season}-{season - 1999:02d}, model {model}: {len(v)} games with a Kalshi price at T-24 h "
          f"({v.date.min():%Y-%m-%d} .. {v.date.max():%Y-%m-%d})")
    r = paired_diff(v.assign(k=v.p_kalshi_1440), model, "k")
    print(f"  log loss: model {logloss(v[model], v.home_win):.4f}, Kalshi T-24h {logloss(v.p_kalshi_1440, v.home_win):.4f}; "
          f"difference {r['diff']:+.4f} [{r['lo']:+.4f}, {r['hi']:+.4f}]")
    m = v.dropna(subset=["p_kalshi_30"])
    x, mv = m[model] - m.p_kalshi_1440, m.p_kalshi_30 - m.p_kalshi_1440
    rng = np.random.default_rng(0)
    bs = [np.polyfit(x.values[i], mv.values[i], 1)[0] for i in (rng.integers(0, len(m), len(m)) for _ in range(1000))]
    print(f"  price move T-24h -> T-30m on (model - market): slope {np.polyfit(x, mv, 1)[0]:.3f} "
          f"[{np.quantile(bs, .025):.3f}, {np.quantile(bs, .975):.3f}]")
    print("  buy at T-24h ask when model edge after fee >= x, hold to settlement:")
    for edge in edges:
        eh = v[model] - v.home_ask_1440 - fee(v.home_ask_1440)
        ea = (1 - v[model]) - v.away_ask_1440 - fee(v.away_ask_1440)
        th = (eh >= edge) & (eh >= ea)
        ta = (ea >= edge) & ~th
        sel = (th | ta).values
        px = np.where(th, v.home_ask_1440, v.away_ask_1440)
        cost = px + fee(px)
        pay = np.where(th, v.home_win, 1 - v.home_win).astype(float)
        pnl, c = (pay - cost)[sel], cost[sel]
        if not len(pnl):
            continue
        bsr = [pnl[i].sum() / c[i].sum() for i in (rng.integers(0, len(pnl), len(pnl)) for _ in range(2000))]
        print(f"    edge >= {edge:.2f}: {sel.sum():4d} bets, return {pnl.sum() / c.sum():+.2%} "
              f"[{np.quantile(bsr, .025):+.1%}, {np.quantile(bsr, .975):+.1%}]")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--model", default="p_v3_24h")
    ap.add_argument("--preds", default="pred_v2.parquet")
    a = ap.parse_args()
    evaluate(a.season, a.model, preds=a.preds)
