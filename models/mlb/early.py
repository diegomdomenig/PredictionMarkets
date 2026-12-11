"""Early (pre-lineup) MLB model: the starting lineup is replaced by the team's mean lineup rating over its previous
N_PREV games. Starters stay as played (the probable pitcher is announced days ahead; late scratches are rare).
Compared with Kalshi at T-6 h, before lineups are posted.
    .venv/Scripts/python -m models.mlb.early [--season 2025]
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from models.mlb.check import check
from models.mlb.data import MLB, TUNE
from models.mlb.run import fit_predict
from models.nba.evaluate import logloss

N_PREV = 5


def projected_lineups(d: pd.DataFrame) -> pd.DataFrame:
    long = pd.concat([d[["game_pk", "start", "home_id", "lu_x_h"]].rename(columns={"home_id": "team", "lu_x_h": "lu"}).assign(side="h"),
                      d[["game_pk", "start", "away_id", "lu_x_a"]].rename(columns={"away_id": "team", "lu_x_a": "lu"}).assign(side="a")])
    long = long.sort_values(["team", "start", "game_pk"])
    long["proj"] = long.groupby("team").lu.transform(lambda s: s.shift(1).rolling(N_PREV, min_periods=1).mean())
    d = d.copy()
    for side in ("h", "a"):
        x = long[long.side == side].set_index("game_pk").proj
        d[f"lu_x_{side}"] = d.game_pk.map(x).fillna(0.0)
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=2025)
    a = ap.parse_args()
    d = pd.read_parquet(MLB / "features.parquet")
    e = projected_lineups(d)
    tu = (d.season == TUNE).values
    for name, use in (("V0", ["elo", "sp", "lu", "pen"]), ("V1", ["elo", "spc", "lu", "pen"])):
        d[f"p_{name}"] = fit_predict(d, use)
        e[f"p_{name}_early"] = fit_predict(e, use)
        print(f"{name}: tune 2024 log loss, actual lineups {logloss(d.loc[tu, f'p_{name}'].values, d.home_win[tu].values):.4f}, "
              f"projected {logloss(e.loc[tu, f'p_{name}_early'].values, e.home_win[tu].values):.4f}")
    e[["game_pk", "season", "date", "start", "home", "away", "home_win", "p_V0_early", "p_V1_early"]].to_parquet(MLB / "pred_early.parquet")
    for m in ("p_V0_early", "p_V1_early"):
        check(a.season, m, at=360, to=30, preds="pred_early.parquet")


if __name__ == "__main__":
    main()
