"""Player ratings with a box-score prior ("box-prior RAPM"), point-in-time.

At each weekly refit date D, using only games before D (same window and time decay as players.fit_ratings):
    x_i   player i's box-score profile: decayed per-48 rates (PTS, FGA, FTA, FG3M, FG3A, AST, OREB, DREB, STL,
          BLK, TOV, PF), shrunk toward the league rate with K_SHRINK pseudo-minutes, plus decayed minutes per game
          (coaches give good players minutes). Centred on the minutes-weighted league average.
    rating_i = x_i . beta + u_i
    margin_g = hca + sum_home (min/48) rating_i - sum_away (min/48) rating_j + e
beta (box-score weights) is estimated jointly and barely penalised; u_i (the player's deviation from what his box
score implies) is ridge-penalised with lam. A low-minute player is therefore rated by his box score, not by a
league-wide constant.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve

from models.nba.data import NBA
from models.nba.players import REFIT_DAYS, design

BOX = ["PTS", "FGA", "FTA", "FG3M", "FG3A", "AST", "OREB", "DREB", "STL", "BLK", "TOV", "PF"]
K_SHRINK = 250.0       # pseudo-minutes toward the league rate
MPG_PSEUDO_GAMES = 3.0  # pseudo-games toward MPG_PRIOR
MPG_PRIOR = 12.0
BETA_RIDGE = 1.0        # tiny penalty on the box weights, for numerical stability


def box_logs() -> pd.DataFrame:
    b = pd.read_parquet(NBA / "player_games.parquet", columns=["PLAYER_ID", "GAME_ID", "GAME_DATE", "MIN"] + BOX)
    b = b.rename(columns={"PLAYER_ID": "pid", "GAME_ID": "game_id", "MIN": "min"})
    b["date"] = pd.to_datetime(b.GAME_DATE)
    return b[b["min"] > 0].drop(columns=["GAME_DATE"]).sort_values("date").reset_index(drop=True)


def profiles(b: pd.DataFrame, D64, window_days: int, halflife_days: float) -> pd.DataFrame:
    """Box profile per player from games in [D - window, D), decayed; centred, one column per feature."""
    d = b.date.values
    lo = np.searchsorted(d, D64 - np.timedelta64(window_days, "D"))
    hi = np.searchsorted(d, D64)
    w_ = b.iloc[lo:hi]
    age = (D64 - w_.date.values).astype("timedelta64[D]").astype(float)
    w = 0.5 ** (age / halflife_days)
    W = pd.DataFrame({c: w_[c].values * w for c in BOX + ["min"]})
    W["pid"] = w_.pid.values
    W["gw"] = w
    s = W.groupby("pid").sum()
    league = s[BOX].sum() / s["min"].sum()  # per minute
    x = pd.DataFrame(index=s.index)
    for c in BOX:
        x[c] = (s[c] + K_SHRINK * league[c]) / (s["min"] + K_SHRINK) * 48
    x["MPG"] = (s["min"] + MPG_PSEUDO_GAMES * MPG_PRIOR) / (s["gw"] + MPG_PSEUDO_GAMES)
    mw = s["min"] / s["min"].sum()
    return x - (x.mul(mw, axis=0)).sum()


def fit_ratings_box(g: pd.DataFrame, p: pd.DataFrame, lam: float = 30.0, halflife_days: float = 365.0,
                    window_days: int = 3 * 365, clip_margin: float = 30.0,
                    first_refit: str = "2001-10-01") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (ratings: refit, pid, rating, box_part, wmin, hca;  betas: refit + one column per feature)."""
    g = g.sort_values("date").reset_index(drop=True)
    X, pids = design(g, p)
    b = box_logs()
    y_all = np.clip(g.home_pts.values - g.away_pts.values, -clip_margin, clip_margin).astype(float)
    dates = g.date.values
    absmin = abs(X)
    out, betas = [], []
    refits = pd.date_range(first_refit, g.date.max() + pd.Timedelta(days=1), freq=f"{REFIT_DAYS}D")
    for D in refits:
        D64 = np.datetime64(D)
        m = (dates < D64) & (dates >= D64 - np.timedelta64(window_days, "D"))
        if m.sum() < 500:
            continue
        idx = np.flatnonzero(m)
        age = (D64 - dates[idx]).astype("timedelta64[D]").astype(float)
        w = 0.5 ** (age / halflife_days)
        used = np.flatnonzero(np.asarray(absmin[idx].sum(axis=0)).ravel() > 0)
        Xs = X[idx][:, used]
        prof = profiles(b, D64, window_days, halflife_days).reindex(pids[used]).fillna(0.0)
        Z = Xs @ prof.values  # game-level box aggregates (home minus away)
        k = Z.shape[1]
        Xa = sp.hstack([Xs, sp.csr_matrix(Z), sp.csr_matrix(np.ones((len(idx), 1)))]).tocsr()
        Wd = sp.diags(w)
        A = (Xa.T @ Wd @ Xa).tocsr()
        pen = np.r_[np.full(len(used), lam), np.full(k, BETA_RIDGE), 0.0]
        A = A + sp.diags(pen)
        sol = spsolve(A.tocsc(), Xa.T @ (w * y_all[idx]))
        u, beta, hca = sol[:len(used)], sol[len(used):len(used) + k], sol[-1]
        box_part = prof.values @ beta
        mins = np.asarray(absmin[idx][:, used].multiply(w[:, None]).sum(axis=0)).ravel() * 48
        out.append(pd.DataFrame({"refit": D, "pid": pids[used], "rating": u + box_part, "box_part": box_part,
                                 "wmin": mins, "hca": hca}))
        betas.append(pd.Series(beta, index=prof.columns).rename(D))
    return pd.concat(out, ignore_index=True), pd.DataFrame(betas)


def ratings_box_cached(g, p, lam, hl):
    path = NBA / f"ratings_box_lam{lam:g}_hl{hl:g}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    r, bt = fit_ratings_box(g, p, lam=lam, halflife_days=hl)
    r.to_parquet(path)
    bt.to_parquet(NBA / f"betas_box_lam{lam:g}_hl{hl:g}.parquet")
    return r
