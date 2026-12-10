"""Margin-of-victory Elo for NBA teams (FiveThirtyEight-style), keyed by franchise id.

Ratings are updated game by game in date order; the probability stored for a game is computed before that game,
so it only uses earlier results. Between seasons ratings regress toward the mean.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def run_elo(g: pd.DataFrame, k: float = 20.0, hca: float = 70.0, carry: float = 0.75, mov: bool = True,
            mean: float = 1505.0) -> pd.DataFrame:
    """g: games() output sorted by date. Returns g with elo_h, elo_a (pre-game) and p_elo (P home win)."""
    rating: dict[int, float] = {}
    last_season: dict[int, int] = {}
    eh = np.empty(len(g)); ea = np.empty(len(g)); p = np.empty(len(g))
    H, A = g.home_id.values, g.away_id.values
    S = g.season.values
    hp, ap = g.home_pts.values, g.away_pts.values
    for i in range(len(g)):
        h, a, s = H[i], A[i], S[i]
        for t in (h, a):
            r = rating.get(t, mean)
            if t in last_season and last_season[t] != s:
                r = mean + carry * (r - mean)
            rating[t] = r
            last_season[t] = s
        rh, ra = rating[h], rating[a]
        d = rh + hca - ra
        ph = 1.0 / (1.0 + 10 ** (-d / 400))
        eh[i], ea[i], p[i] = rh, ra, ph
        y = 1.0 if hp[i] > ap[i] else 0.0
        if mov:
            margin = abs(hp[i] - ap[i])
            dw = d if y == 1 else -d  # elo difference from the winner's side (incl. home edge)
            mult = (margin + 3) ** 0.8 / (7.5 + 0.006 * dw)
        else:
            mult = 1.0
        delta = k * mult * (y - ph)
        rating[h] = rh + delta
        rating[a] = ra - delta
    return g.assign(elo_h=eh, elo_a=ea, p_elo=p)
