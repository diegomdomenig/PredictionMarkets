"""Point-in-time player ratings and roster-weighted team strength.

Ratings: game-level, minutes-weighted ridge regression ("box-free RAPM"):
    margin_g = hca + sum_{i in home} (min_i / 48) r_i - sum_{j in away} (min_j / 48) r_j + e
r_i = points per 48 minutes above an average player. Fitted every REFIT_DAYS on games strictly before the refit
date, with exponential time-decay weights, shrunk toward a prior mean (new players are assumed slightly below
average). A game on date D uses the latest refit on or before D, so it never sees its own result.

Team strength for a game: sum over the team's players of expected minutes / 48 * rating. Expected minutes:
  "recent": EWMA of the player's minutes over the team's previous games this season (0 when he did not play),
            rescaled to 240 team minutes. Point-in-time.
  "actual": the minutes he actually played in this game. NOT point-in-time (an oracle for availability):
            used only to measure how much perfect lineup information could be worth.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve

from models.nba.data import NBA, games

REFIT_DAYS = 7


def player_games() -> pd.DataFrame:
    p = pd.read_parquet(NBA / "player_games.parquet",
                        columns=["PLAYER_ID", "PLAYER_NAME", "TEAM_ID", "GAME_ID", "GAME_DATE", "MIN", "PLUS_MINUS", "SEASON"])
    p = p.rename(columns={"PLAYER_ID": "pid", "PLAYER_NAME": "name", "TEAM_ID": "team", "GAME_ID": "game_id",
                          "MIN": "min", "PLUS_MINUS": "pm"})
    p["date"] = pd.to_datetime(p.GAME_DATE)
    p["season"] = p.SEASON.str[:4].astype(int)
    return p.drop(columns=["GAME_DATE", "SEASON"])


def design(g: pd.DataFrame, p: pd.DataFrame):
    """Sparse matrix rows = games, cols = players; +min/48 for home players, -min/48 for away players."""
    gi = pd.Series(np.arange(len(g)), index=g.game_id.values)
    pids = np.sort(p.pid.unique())
    pj = pd.Series(np.arange(len(pids)), index=pids)
    pp = p[p.game_id.isin(gi.index)]
    home_team = g.set_index("game_id").home_id
    sign = np.where(pp.team.values == home_team.reindex(pp.game_id.values).values, 1.0, -1.0)
    X = sp.csr_matrix((sign * pp["min"].values / 48.0, (gi[pp.game_id].values, pj[pp.pid].values)),
                      shape=(len(g), len(pids)))
    return X, pids


def fit_ratings(g: pd.DataFrame, p: pd.DataFrame, lam: float = 30.0, halflife_days: float = 365.0,
                window_days: int = 3 * 365, prior: float = -1.0, clip_margin: float = 30.0,
                first_refit: str = "2001-10-01") -> pd.DataFrame:
    """Returns long table (refit_date, pid, rating, minutes_in_window)."""
    g = g.sort_values("date").reset_index(drop=True)
    X, pids = design(g, p)
    y_all = np.clip(g.home_pts.values - g.away_pts.values, -clip_margin, clip_margin).astype(float)
    dates = g.date.values
    out = []
    refits = pd.date_range(first_refit, g.date.max() + pd.Timedelta(days=1), freq=f"{REFIT_DAYS}D")
    absmin = abs(X)
    for D in refits:
        D64 = np.datetime64(D)
        m = (dates < D64) & (dates >= D64 - np.timedelta64(window_days, "D"))
        if m.sum() < 500:
            continue
        idx = np.flatnonzero(m)
        age = (D64 - dates[idx]).astype("timedelta64[D]").astype(float)
        w = 0.5 ** (age / halflife_days)
        Xs = X[idx]
        used = np.flatnonzero(np.asarray(absmin[idx].sum(axis=0)).ravel() > 0)
        Xs = Xs[:, used]
        # columns: players, then the home-court intercept (not penalized)
        Xa = sp.hstack([Xs, sp.csr_matrix(np.ones((len(idx), 1)))]).tocsr()
        # shrink toward the prior: y - X*prior, solve for deviation
        y = y_all[idx] - Xs @ np.full(len(used), prior)
        W = sp.diags(w)
        A = (Xa.T @ W @ Xa).tolil()
        for k in range(len(used)):
            A[k, k] += lam
        b = Xa.T @ (w * y)
        sol = spsolve(A.tocsc(), b)
        mins = np.asarray(absmin[idx][:, used].multiply(w[:, None]).sum(axis=0)).ravel() * 48
        out.append(pd.DataFrame({"refit": D, "pid": pids[used], "rating": sol[:-1] + prior, "wmin": mins,
                                 "hca": sol[-1]}))
    return pd.concat(out, ignore_index=True)


def preseason_games() -> pd.DataFrame:
    path = NBA / "preseason_player_games.parquet"
    if not path.exists():
        return pd.DataFrame(columns=["pid", "team", "date", "min", "season"])
    q = pd.read_parquet(path, columns=["PLAYER_ID", "TEAM_ID", "GAME_DATE", "MIN", "SEASON"])
    q = q.rename(columns={"PLAYER_ID": "pid", "TEAM_ID": "team", "MIN": "min"})
    q["date"] = pd.to_datetime(q.GAME_DATE)
    q["season"] = q.SEASON.str[:4].astype(int)
    return q.drop(columns=["GAME_DATE", "SEASON"])


PRESEASON_MPG_FACTOR = 0.6  # preseason minutes understate regular-season roles for stars, overstate for others


def roster_prior(p: pd.DataFrame, use_preseason: bool = True) -> dict[tuple[int, int], pd.Series]:
    """Start-of-season rotation guess per (team, season), point-in-time at the first regular-season game.

    Team: the player's most recent appearance before that date, preseason games of the new season included
    (so off-season signings and trades are known once the player has played a preseason game).
    Minutes: last season's regular-season minutes per game (>= 5 games), else PRESEASON_MPG_FACTOR x his
    preseason minutes per game (rookies, players returning from long absences)."""
    out = {}
    pre = preseason_games() if use_preseason else None
    starts = p.groupby("season").date.min()
    for s, d0 in starts.items():
        before = p[p.date < d0][["pid", "team", "date", "min", "season"]]
        if before.empty:
            continue
        pres = pre[(pre.season == s) & (pre.date < d0)] if pre is not None else None
        apps = pd.concat([before, pres]) if pres is not None and len(pres) else before
        last = apps.sort_values("date").groupby("pid").tail(1).set_index("pid").team
        prev = before[before.season == s - 1]
        mpg = prev.groupby("pid")["min"].agg(["mean", "size"])
        mpg = mpg[mpg["size"] >= 5]["mean"]
        if pres is not None and len(pres):
            pre_mpg = pres.groupby("pid")["min"].mean() * PRESEASON_MPG_FACTOR
            mpg = mpg.combine_first(pre_mpg[pre_mpg > 0])
        df = pd.DataFrame({"team": last.reindex(mpg.index), "mpg": mpg}).dropna()
        for team, t in df.groupby("team"):
            out[(int(team), int(s))] = t.mpg * 240.0 / t.mpg.sum()
    return out


def expected_minutes(g: pd.DataFrame, p: pd.DataFrame, halflife_games: float = 4.0, prior_k: float = 3.0) -> pd.DataFrame:
    """Point-in-time expected minutes per (game_id, team, pid).

    EWMA over the team's earlier games this season, blended with the start-of-season roster prior with weight
    prior_k / (prior_k + games played so far), then rescaled to 240 team minutes."""
    priors = roster_prior(p) if prior_k > 0 else {}
    rows = []
    gl = pd.concat([g[["game_id", "date", "season", "home_id"]].rename(columns={"home_id": "team"}),
                    g[["game_id", "date", "season", "away_id"]].rename(columns={"away_id": "team"})])
    for (team, season), tg in gl.groupby(["team", "season"]):
        tg = tg.sort_values("date")
        pm = p[(p.team == team) & (p.season == season)]
        if pm.empty:
            continue
        mat = pm.pivot_table(index="game_id", columns="pid", values="min", aggfunc="sum").reindex(tg.game_id).fillna(0.0)
        # players who have not yet appeared for the team are excluded (not 0) until their first game
        appeared = (mat > 0).cumsum().shift(1).fillna(0) > 0
        ew = mat.ewm(halflife=halflife_games).mean().shift(1)
        ew = ew.where(appeared)
        tot = ew.sum(axis=1).replace(0, np.nan)
        ew = ew.mul(240.0 / tot, axis=0)
        prior = priors.get((int(team), int(season)))
        if prior is not None:
            cols = ew.columns.union(prior.index)
            ew = ew.reindex(columns=cols)
            n = np.arange(len(ew), dtype=float)
            a = prior_k / (prior_k + n)
            has = ew.notna().any(axis=1).values
            a = np.where(has, a, 1.0)
            pr = prior.reindex(cols).fillna(0.0).values
            comb = a[:, None] * pr[None, :] + (1 - a)[:, None] * ew.fillna(0.0).values
            ew = pd.DataFrame(comb, index=ew.index, columns=cols)
            ew = ew.mul(240.0 / ew.sum(axis=1).replace(0, np.nan), axis=0)
        s = ew.stack().rename("exp_min").reset_index()
        s["team"] = team
        rows.append(s[s.exp_min > 0.5])
    return pd.concat(rows, ignore_index=True)


def team_strength(g: pd.DataFrame, ratings: pd.DataFrame, minutes: pd.DataFrame, mincol: str) -> pd.DataFrame:
    """Sum of minutes/48 * latest point-in-time rating, per game and side. minutes: (game_id, team, pid, mincol)."""
    gd = g[["game_id", "date", "home_id", "away_id"]]
    m = minutes.merge(gd, on="game_id")
    # latest refit on or before the game date
    refits = np.sort(ratings.refit.unique())
    pos = np.searchsorted(refits, m.date.values, side="right") - 1
    m = m[pos >= 0].copy()
    m["refit"] = refits[pos[pos >= 0]]
    m = m.merge(ratings[["refit", "pid", "rating"]], on=["refit", "pid"], how="left")
    m["rating"] = m.rating.fillna(ratings.rating.quantile(0.25))  # never-seen players: below-average prior
    m["contrib"] = m[mincol] / 48.0 * m.rating
    s = m.groupby(["game_id", "team"]).contrib.sum().rename("strength").reset_index()
    out = gd.merge(s.rename(columns={"team": "home_id", "strength": "str_h"}), on=["game_id", "home_id"], how="left")
    out = out.merge(s.rename(columns={"team": "away_id", "strength": "str_a"}), on=["game_id", "away_id"], how="left")
    return out[["game_id", "str_h", "str_a"]]


def availability_oracle(exp_min: pd.DataFrame, p: pd.DataFrame) -> pd.DataFrame:
    """Expected minutes restricted to players who actually played, rescaled to 240 per team.

    Not point-in-time: it stands in for perfect injury / rest information (who plays), without leaking how
    minutes were split during the game (which depends on the score, e.g. starters resting in blowouts).
    Players who played but had no expected minutes (first game for the team) get their season-average share
    later; here they get the team's median expected minutes.
    """
    played = p.loc[p["min"] > 0, ["game_id", "team", "pid"]]
    m = played.merge(exp_min, on=["game_id", "team", "pid"], how="left")
    med = m.groupby(["game_id", "team"]).exp_min.transform("median")
    m["exp_min"] = m.exp_min.fillna(med).fillna(240 / 9)
    tot = m.groupby(["game_id", "team"]).exp_min.transform("sum")
    m["avail_min"] = m.exp_min * 240.0 / tot
    return m[["game_id", "team", "pid", "avail_min"]]
