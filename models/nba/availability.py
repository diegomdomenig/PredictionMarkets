"""Expected minutes = P(plays) x minutes when he plays, point-in-time.

panel(): one row per (game, team, candidate player) with
    m_play   EWMA of the player's minutes in games he played for this team this season (prior games only),
             or his start-of-season prior (last season's minutes per game) before his first appearance
    miss     number of consecutive team games he has missed going into this game (0 = played the last one)
P(plays) comes from empirical rates estimated on training seasons:
    no report         by miss bin
    report, listed    by status
    report, unlisted  by miss bin (unlisted players almost always play unless they have been out)
exp_min = P x m_play, rescaled to 240 per team.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from models.nba.data import TRAIN_END
from models.nba.players import roster_prior

MISS_BINS = [-1, 0, 1, 2, 5, 10, 1000]
MISS_LABELS = ["0", "1", "2", "3-5", "6-10", "11+"]


def panel(g: pd.DataFrame, p: pd.DataFrame, halflife: float = 4.0) -> pd.DataFrame:
    priors = roster_prior(p)
    gl = pd.concat([g[["game_id", "date", "season", "home_id"]].rename(columns={"home_id": "team"}),
                    g[["game_id", "date", "season", "away_id"]].rename(columns={"away_id": "team"})])
    rows = []
    for (team, season), tg in gl.groupby(["team", "season"]):
        tg = tg.sort_values("date")
        pm = p[(p.team == team) & (p.season == season)]
        mat = pm.pivot_table(index="game_id", columns="pid", values="min", aggfunc="sum").reindex(tg.game_id)
        prior = priors.get((int(team), int(season)), pd.Series(dtype=float))
        cols = mat.columns.union(prior.index)
        mat = mat.reindex(columns=cols)
        played = mat.fillna(0) > 0
        # minutes when playing: EWMA over played games only, carried forward, from prior games
        mp = mat.where(played).ewm(halflife=halflife, ignore_na=True).mean().ffill().shift(1)
        first = mp.notna()
        pr = prior.reindex(cols)
        mp = mp.where(first, pd.DataFrame(np.broadcast_to(pr.values, mp.shape), index=mp.index, columns=cols))
        # consecutive misses before each game (players with only a prior start at 0)
        pl = played.values.astype(int)
        miss = np.zeros_like(pl)
        run = np.zeros(pl.shape[1], dtype=int)
        seen = pr.notna().values.copy()
        for i in range(pl.shape[0]):
            miss[i] = np.where(seen, run, -1)
            run = np.where(pl[i] == 1, 0, run + 1)
            seen = seen | (pl[i] == 1)
        df = pd.DataFrame({
            "game_id": np.repeat(mp.index.values, len(cols)),
            "pid": np.tile(cols.values, len(mp)),
            "m_play": mp.values.ravel(),
            "miss": miss.ravel(),
            "played": pl.ravel(),
        })
        df = df[(df.miss >= 0) & df.m_play.notna()]
        df["team"] = team
        df["season"] = season
        rows.append(df)
    out = pd.concat(rows, ignore_index=True)
    out["miss_bin"] = pd.cut(out.miss, MISS_BINS, labels=MISS_LABELS).astype(str)
    return out


def play_rates(pan: pd.DataFrame, st: pd.DataFrame, covered: pd.DataFrame) -> dict:
    """Empirical P(plays) on training seasons, from games with and without injury reports."""
    tr = pan[pan.season <= TRAIN_END].merge(st[["game_id", "team", "pid", "status"]], on=["game_id", "team", "pid"], how="left")
    tr = tr.merge(covered, on="game_id", how="left")
    tr["has_report"] = tr.has_report.fillna(False).astype(bool)
    rates = {
        "none": tr.groupby("miss_bin").played.mean().to_dict(),
        "status": tr[tr.status.notna()].groupby("status").played.mean().to_dict(),
        "unlisted": tr[tr.has_report & tr.status.isna()].groupby("miss_bin").played.mean().to_dict(),
    }
    return rates


def expected(pan: pd.DataFrame, rates: dict, st: pd.DataFrame | None = None, covered: pd.DataFrame | None = None,
             use_reports: bool = True) -> pd.DataFrame:
    d = pan
    if use_reports and st is not None:
        d = d.merge(st[["game_id", "team", "pid", "status"]], on=["game_id", "team", "pid"], how="left")
        d = d.merge(covered, on="game_id", how="left")
        d["has_report"] = d.has_report.fillna(False).astype(bool)
        p_status = d.status.map(rates["status"])
        p_unl = d.miss_bin.map(rates["unlisted"])
        p_none = d.miss_bin.map(rates["none"])
        d["p_play"] = np.where(d.status.notna(), p_status, np.where(d.has_report, p_unl, p_none))
    else:
        d = d.assign(p_play=d.miss_bin.map(rates["none"]))
    d["exp_min"] = d.p_play * d.m_play
    tot = d.groupby(["game_id", "team"]).exp_min.transform("sum")
    d["exp_min"] = d.exp_min * 240.0 / tot
    return d[["game_id", "team", "pid", "exp_min", "p_play"]]
