"""Information cut-offs for predictions made the day before a game.

A prediction made 24 h before tip (date D, ~7 pm ET) cannot use games played on D-1, which end after it.
Only teams on a back-to-back have such a game. For them, every team-level feature (Elo, rating strength,
box aggregates) is replaced by its value before that D-1 game, which used information up to D-2.
Rest and schedule features are known in advance and are kept.
"""
from __future__ import annotations

import pandas as pd

PAIRS = [("elo_h", "elo_a"), ("str_h", "str_a")]


def side_pairs(d: pd.DataFrame) -> list[tuple[str, str]]:
    box = [(c, "bxa_" + c[4:]) for c in d.columns if c.startswith("bxh_")]
    return PAIRS + box


def lag_back_to_back(d: pd.DataFrame) -> pd.DataFrame:
    pairs = side_pairs(d)
    h = d[["game_id", "date", "home_id"] + [a for a, _ in pairs]].rename(columns={"home_id": "team"})
    h.columns = ["game_id", "date", "team"] + [f"f{i}" for i in range(len(pairs))]
    a = d[["game_id", "date", "away_id"] + [b for _, b in pairs]].rename(columns={"away_id": "team"})
    a.columns = h.columns
    long = pd.concat([h.assign(side="h"), a.assign(side="a")]).sort_values(["team", "date", "game_id"])
    fcols = [f"f{i}" for i in range(len(pairs))]
    prev = long.groupby("team")[fcols + ["date"]].shift(1)
    b2b = (long.date - prev.date).dt.days == 1
    long.loc[b2b, fcols] = prev.loc[b2b, fcols].values
    out = d.copy()
    for side, cols in (("h", [a for a, _ in pairs]), ("a", [b for _, b in pairs])):
        x = long[long.side == side].set_index("game_id")
        for i, c in enumerate(cols):
            out[c] = out.game_id.map(x[f"f{i}"])
    out["str_diff"] = out.str_h - out.str_a
    for c in [c for c in d.columns if c.startswith("bxh_")]:
        out["bx_" + c[4:]] = out[c] - out["bxa_" + c[4:]]
    return out
