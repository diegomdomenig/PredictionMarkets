"""Team Elo for MLB (margin-of-victory version, in the style of FiveThirtyEight's MLB Elo, without pitchers)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def run_elo(g: pd.DataFrame, k: float = 4.0, hca: float = 24.0, carry: float = 0.67, mean: float = 1500.0,
            mov: bool = True) -> pd.DataFrame:
    """g sorted by start. Returns g with elo_h, elo_a (pre-game) and p_elo."""
    elo: dict[int, float] = {}
    last_season: dict[int, int] = {}
    eh = np.empty(len(g))
    ea = np.empty(len(g))
    for i, (h, a, s, hs, as_) in enumerate(zip(g.home_id.values, g.away_id.values, g.season.values,
                                               g.home_score.values, g.away_score.values)):
        for t in (h, a):
            if t not in elo:
                elo[t] = mean
            elif last_season[t] != s:
                elo[t] = mean + carry * (elo[t] - mean)
            last_season[t] = s
        rh, ra = elo[h], elo[a]
        eh[i], ea[i] = rh, ra
        p = 1 / (1 + 10 ** (-(rh + hca - ra) / 400))
        y = 1.0 if hs > as_ else 0.0
        mult = 1.0
        if mov:
            m = abs(hs - as_)
            dr = (rh + hca - ra) * (1 if y else -1)
            mult = np.log(m + 1) * 2.2 / (dr * 0.001 + 2.2)
        d = k * mult * (y - p)
        elo[h] = rh + d
        elo[a] = ra - d
    out = g.copy()
    out["elo_h"], out["elo_a"] = eh, ea
    out["p_elo"] = 1 / (1 + 10 ** (-(eh + hca - ea) / 400))
    return out
