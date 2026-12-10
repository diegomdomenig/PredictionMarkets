"""Scoring helpers: log loss, Brier, paired bootstrap of model vs Kalshi, simple trading simulation."""
from __future__ import annotations

import numpy as np
import pandas as pd

EPS = 1e-4


def logloss(p, y) -> float:
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())


def brier(p, y) -> float:
    return float(((np.asarray(p, float) - np.asarray(y, float)) ** 2).mean())


def score_table(df: pd.DataFrame, cols: list[str], y: str = "home_win", by: str | None = None) -> pd.DataFrame:
    rows = []
    groups = df.groupby(by) if by else [("all", df)]
    for key, d in groups:
        for c in cols:
            dd = d.dropna(subset=[c])
            rows.append({by or "set": key, "model": c, "games": len(dd), "logloss": logloss(dd[c], dd[y]),
                         "brier": brier(dd[c], dd[y]), "acc": float(((dd[c] > .5) == (dd[y] == 1)).mean())})
    return pd.DataFrame(rows)


def paired_diff(df: pd.DataFrame, a: str, b: str, y: str = "home_win", n_boot: int = 2000, seed: int = 0) -> dict:
    """Log-loss of a minus log-loss of b on the same games (negative = a better), with a bootstrap CI over games."""
    d = df.dropna(subset=[a, b])
    pa = np.clip(d[a].values, EPS, 1 - EPS); pb = np.clip(d[b].values, EPS, 1 - EPS); yy = d[y].values
    la = -(yy * np.log(pa) + (1 - yy) * np.log(1 - pa))
    lb = -(yy * np.log(pb) + (1 - yy) * np.log(1 - pb))
    diff = la - lb
    rng = np.random.default_rng(seed)
    bs = diff[rng.integers(0, len(diff), (n_boot, len(diff)))].mean(axis=1)
    return {"games": len(d), "diff": diff.mean(), "lo": np.quantile(bs, .025), "hi": np.quantile(bs, .975)}


def fee(p):
    return 0.07 * p * (1 - p)


def bet_sim(df: pd.DataFrame, pcol: str, edge: float = 0.03, y: str = "home_win") -> dict:
    """Buy one contract on whichever side the model rates at least `edge` above the Kalshi ask, after fee."""
    d = df.dropna(subset=[pcol, "home_ask", "away_ask"]).copy()
    eh = d[pcol] - d.home_ask - fee(d.home_ask)
    ea = (1 - d[pcol]) - d.away_ask - fee(d.away_ask)
    take_h = (eh >= edge) & (eh >= ea)
    take_a = (ea >= edge) & ~take_h
    cost = np.where(take_h, d.home_ask + fee(d.home_ask), np.where(take_a, d.away_ask + fee(d.away_ask), 0))
    pay = np.where(take_h, d[y] == 1, np.where(take_a, d[y] == 0, 0)).astype(float)
    n = int(take_h.sum() + take_a.sum())
    pnl = (pay - cost)[(take_h | take_a).values]
    return {"bets": n, "staked": float(cost.sum()), "pnl": float(pnl.sum()),
            "roi": float(pnl.sum() / cost.sum()) if n else np.nan}
