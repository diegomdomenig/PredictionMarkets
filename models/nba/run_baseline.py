"""Baseline: margin-of-victory Elo, then a logistic layer adding rest / schedule density.

    .venv/Scripts/python -m models.nba.run_baseline
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from models.nba.data import TEST, TRAIN_END, TUNE, VALID, games, kalshi_prices
from models.nba.elo import run_elo
from models.nba.evaluate import bet_sim, logloss, paired_diff, score_table

FIRST_SCORED = 2000  # seasons before this only warm up the ratings


def features(d: pd.DataFrame) -> pd.DataFrame:
    x = pd.DataFrame(index=d.index)
    x["elo_diff"] = (d.elo_h - d.elo_a) / 100
    x["b2b_h"] = (d.rest_h <= 1).astype(int)
    x["b2b_a"] = (d.rest_a <= 1).astype(int)
    x["rest3_h"] = (d.rest_h >= 3).astype(int)
    x["rest3_a"] = (d.rest_a >= 3).astype(int)
    x["dense_h"] = (d.g4d_h >= 3).astype(int)
    x["dense_a"] = (d.g4d_a >= 3).astype(int)
    x["playoff"] = (d.stype == "Playoffs").astype(int) * x.elo_diff
    return x


def main():
    pd.set_option("display.width", 200)
    g = games()
    train = lambda d: d[(d.season >= FIRST_SCORED) & (d.season <= TRAIN_END)]
    # 1) Elo hyper-parameters by training-season log loss
    best = None
    for k, hca, carry in itertools.product([15, 20, 25], [50, 70, 90], [0.6, 0.75, 0.9]):
        e = run_elo(g, k=k, hca=hca, carry=carry)
        ll = logloss(train(e).p_elo, train(e).home_win)
        if best is None or ll < best[0]:
            best = (ll, k, hca, carry)
    ll, k, hca, carry = best
    print(f"Elo grid best on train {FIRST_SCORED}-{TRAIN_END}: K={k} HCA={hca} carry={carry} logloss={ll:.4f}")
    e = run_elo(g, k=k, hca=hca, carry=carry)
    # 2) logistic layer (fit on training seasons)
    X = features(e)
    tr = train(e).index
    lr = LogisticRegression(max_iter=1000).fit(X.loc[tr], e.loc[tr, "home_win"])
    e["p_elo_rest"] = lr.predict_proba(X)[:, 1]
    print("logistic coefficients:", dict(zip(X.columns, np.round(lr.coef_[0], 3))), "intercept", round(lr.intercept_[0], 3))
    e["p_home_rate"] = train(e).home_win.mean()
    cols = ["p_home_rate", "p_elo", "p_elo_rest"]
    print(f"\nTUNE season {TUNE}-{TUNE + 1 - 2000:02d}, all games")
    print(score_table(e[e.season == TUNE], cols).to_string(index=False, float_format=lambda v: f"{v:.4f}"))

    # 3) against Kalshi on the validation season
    kp = kalshi_prices()
    m = e.merge(kp, on="game_id")
    v = m[m.season == VALID]
    print(f"\nVALID season {VALID}-{VALID + 1 - 2000:02d}: same games as Kalshi, by snapshot time before tip")
    print(score_table(v, ["p_elo_rest", "p_kalshi"], by="offset_min").to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    for off in (1440, 120, 30):
        d = paired_diff(v[v.offset_min == off], "p_elo_rest", "p_kalshi")
        print(f"  T-{off:>4} min: logloss(model) - logloss(Kalshi) = {d['diff']:+.4f} [{d['lo']:+.4f}, {d['hi']:+.4f}] on {d['games']} games")
    print("\n  trading sim (buy at Kalshi ask when model edge after fee >= x), validation season, T-120 min:")
    for edge in (0.02, 0.05, 0.10):
        print("   ", edge, bet_sim(v[v.offset_min == 120], "p_elo_rest", edge))
    e[["game_id", "season", "p_elo", "p_elo_rest", "elo_h", "elo_a"]].to_parquet("data/nba/pred_baseline.parquet")


if __name__ == "__main__":
    main()
