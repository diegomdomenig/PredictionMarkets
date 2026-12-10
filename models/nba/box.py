"""Point-in-time box-score profiles and their minutes-weighted team aggregates.

For each player-game: the player's per-48-minute rates over his previous ROLL games (any team, across seasons),
shrunk toward the league average with K_SHRINK pseudo-minutes. The current game is never included.
Team aggregate for a game = sum over players of (minutes / 48) * rate, with expected or actual minutes.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from models.nba.data import NBA

STATS = ["PTS", "FGA", "FTA", "FG3M", "AST", "OREB", "DREB", "STL", "BLK", "TOV", "PF", "PLUS_MINUS"]
ROLL = 40
K_SHRINK = 300.0


def box_rates() -> pd.DataFrame:
    p = pd.read_parquet(NBA / "player_games.parquet", columns=["PLAYER_ID", "GAME_ID", "GAME_DATE", "MIN"] + STATS)
    p = p.rename(columns={"PLAYER_ID": "pid", "GAME_ID": "game_id", "MIN": "min"})
    p["date"] = pd.to_datetime(p.GAME_DATE)
    p = p.sort_values(["pid", "date", "game_id"]).reset_index(drop=True)
    grp = p.groupby("pid")
    smin = grp["min"].transform(lambda s: s.rolling(ROLL, min_periods=1).sum().shift(1)).fillna(0.0)
    out = p[["pid", "game_id"]].copy()
    tot_min = p["min"].sum()
    for c in STATS:
        avg48 = p[c].sum() / tot_min * 48  # league-average rate per 48 minutes (whole sample; a constant)
        s = grp[c].transform(lambda x: x.rolling(ROLL, min_periods=1).sum().shift(1)).fillna(0.0)
        out[f"r_{c}"] = (s * 48 + K_SHRINK * avg48) / (smin + K_SHRINK)
    out["prior_min"] = smin
    return out


def team_box(g: pd.DataFrame, rates: pd.DataFrame, minutes: pd.DataFrame, mincol: str) -> pd.DataFrame:
    """Home-minus-away minutes-weighted box aggregates per game: columns bx_<stat>."""
    m = minutes.merge(rates, on=["game_id", "pid"], how="left")
    rcols = [c for c in rates.columns if c.startswith("r_")]
    for c in rcols:  # players with no rate row (should be rare): league average via column mean
        m[c] = m[c].fillna(rates[c].mean())
    w = m[mincol] / 48.0
    agg = m[["game_id", "team"]].copy()
    for c in rcols:
        agg[c] = w * m[c]
    agg = agg.groupby(["game_id", "team"]).sum().reset_index()
    gd = g[["game_id", "home_id", "away_id"]]
    h = gd.merge(agg.rename(columns={"team": "home_id"}), on=["game_id", "home_id"], how="left")
    a = gd.merge(agg.rename(columns={"team": "away_id"}), on=["game_id", "away_id"], how="left")
    out = pd.DataFrame({"game_id": gd.game_id})
    for c in rcols:
        out["bxh_" + c[2:]] = h[c].values
        out["bxa_" + c[2:]] = a[c].values
        out["bx_" + c[2:]] = (h[c] - a[c]).values
    return out
