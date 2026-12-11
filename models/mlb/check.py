"""Kalshi comparison for an MLB prediction column: log loss, price drift toward the model, hold-to-settlement returns.

    .venv/Scripts/python -m models.mlb.check --season 2025 --model "p_elo+sp+lu+pen" --at 120
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from models.mlb.data import MLB, kalshi_prices
from models.nba.evaluate import fee, logloss, paired_diff


def lg(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def check(season: int, model: str, at: int = 120, to: int = 30, edges=(0.01, 0.02, 0.03, 0.05), preds="pred.parquet"):
    d = pd.read_parquet(MLB / preds)
    k = kalshi_prices()
    a = d.merge(k[k.offset_min == at], on="game_pk")
    a = a[a.season == season].dropna(subset=["p_kalshi"])
    r = paired_diff(a, model, "p_kalshi")
    print(f"season {season}, {model}, at T-{at}: {len(a)} games; log loss model {logloss(a[model].values, a.home_win.values):.4f}"
          f" Kalshi {logloss(a.p_kalshi.values, a.home_win.values):.4f}; diff {r['diff']:+.4f} [{r['lo']:+.4f}, {r['hi']:+.4f}]")
    b = a.merge(k[k.offset_min == to][["game_pk", "p_kalshi"]], on="game_pk", suffixes=("", "_to")).dropna(subset=["p_kalshi_to"])
    x, y = lg(b[model].values) - lg(b.p_kalshi.values), lg(b.p_kalshi_to.values) - lg(b.p_kalshi.values)
    rng = np.random.default_rng(0)
    sl = [np.polyfit(x[i], y[i], 1)[0] for i in (rng.integers(0, len(x), len(x)) for _ in range(1000))]
    print(f"  price move T-{at} -> T-{to} on (model - market), logit: slope {np.polyfit(x, y, 1)[0]:.3f} "
          f"[{np.quantile(sl, .025):.3f}, {np.quantile(sl, .975):.3f}]  ({len(b)} games)")
    print("  buy at the ask when model edge after taker fee >= x, hold to settlement:")
    for e in edges:
        dd = a.dropna(subset=["home_ask", "away_ask"])
        eh = dd[model] - dd.home_ask - fee(dd.home_ask)
        ea = (1 - dd[model]) - dd.away_ask - fee(dd.away_ask)
        th = (eh >= e) & (eh >= ea)
        ta = (ea >= e) & ~th
        cost = np.where(th, dd.home_ask + fee(dd.home_ask), np.where(ta, dd.away_ask + fee(dd.away_ask), 0))
        pay = np.where(th, dd.home_win == 1, np.where(ta, dd.home_win == 0, 0)).astype(float)
        sel = (th | ta).values
        pnl, c = (pay - cost)[sel], cost[sel]
        bs = [pnl[i].sum() / c[i].sum() for i in (rng.integers(0, len(pnl), len(pnl)) for _ in range(2000))] if len(pnl) else [np.nan]
        print(f"    edge >= {e:.2f}: {sel.sum():4d} bets, return {pnl.sum() / max(c.sum(), 1e-9):+.2%} "
              f"[{np.quantile(bs, .025):+.1%}, {np.quantile(bs, .975):+.1%}]")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--model", default="p_elo+sp+lu+pen")
    ap.add_argument("--at", type=int, default=120)
    ap.add_argument("--to", type=int, default=30)
    ap.add_argument("--preds", default="pred.parquet")
    a = ap.parse_args()
    check(a.season, a.model, a.at, a.to, preds=a.preds)
