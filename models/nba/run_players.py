"""Player-rating model vs Elo baseline.

For each rating setting (ridge lambda, time-decay half-life): fit point-in-time ratings, build team strength from
expected minutes ("recent", point-in-time) and from actual minutes ("actual", oracle upper bound), then fit a
logistic layer on training seasons and score the tune season.

    .venv/Scripts/python -m models.nba.run_players
"""
from __future__ import annotations

import itertools
import time

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from models.nba.data import NBA, TRAIN_END, TUNE, games
from models.nba.elo import run_elo
from models.nba.evaluate import logloss, score_table
from models.nba.players import expected_minutes, fit_ratings, player_games, team_strength
from models.nba.run_baseline import features

FIRST_SCORED = 2003


def layer(e: pd.DataFrame, cols: list[str]) -> np.ndarray:
    X = features(e)
    for c in cols:
        X[c] = e[c]
    X = X.fillna(0.0)
    tr = (e.season >= FIRST_SCORED) & (e.season <= TRAIN_END)
    lr = LogisticRegression(max_iter=2000).fit(X[tr], e.loc[tr, "home_win"])
    return lr.predict_proba(X)[:, 1], dict(zip(X.columns, np.round(lr.coef_[0], 3)))


def main():
    import sys
    grid = [tuple(float(v) for v in a.split(',')) for a in sys.argv[1:]] or list(itertools.product([10, 30, 100], [365]))
    pd.set_option("display.width", 220)
    g = games()
    p = player_games()
    e = run_elo(g, k=20, hca=70, carry=0.6)
    e["p_elo_rest"], _ = layer(e, [])
    mins_recent = expected_minutes(g, p)
    mins_actual = p[["game_id", "team", "pid", "min"]].rename(columns={"min": "act_min"})
    rows = []
    for lam, hl in grid:
        t = time.time()
        r = fit_ratings(g, p, lam=lam, halflife_days=hl)
        for name, mins, col in [("recent", mins_recent, "exp_min"), ("actual", mins_actual, "act_min")]:
            s = team_strength(g, r, mins, col)
            d = e.merge(s, on="game_id", how="left")
            d["str_diff"] = d.str_h - d.str_a
            d["pr"], coefs = layer(d, ["str_diff"])
            # player strength alone (+ home + rest), no Elo
            d2 = d.assign(elo_h=0.0, elo_a=0.0)
            d["pr_noelo"], _ = layer(d2, ["str_diff"])
            tu = d[d.season == TUNE]
            rows.append(dict(lam=lam, hl=hl, minutes=name, ll_players_elo=logloss(tu.pr, tu.home_win),
                             ll_players_only=logloss(tu.pr_noelo, tu.home_win), ll_elo=logloss(tu.p_elo_rest, tu.home_win),
                             coef_str=coefs["str_diff"], coef_elo=coefs["elo_diff"]))
            print(rows[-1], f"{time.time() - t:.0f}s", flush=True)
    res = pd.DataFrame(rows)
    print(res.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    out = NBA / "players_grid.csv"
    res.to_csv(out, mode="a", header=not out.exists(), index=False)


if __name__ == "__main__":
    main()
