"""MLB pre-game model: Elo baseline and logistic layer on pitcher / lineup / bullpen features.

    .venv/Scripts/python -m models.mlb.run            # tune-season table
    .venv/Scripts/python -m models.mlb.run --valid    # also 2025 vs Kalshi
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from models.mlb.data import MLB, TRAIN_END, TUNE, VALID, box, games, kalshi_prices
from models.mlb.elo import run_elo
from models.mlb.features import build
from models.nba.evaluate import logloss, paired_diff, score_table

FIRST_SCORED = 2008  # 2006-07 warm up the player ratings

GROUPS = {
    "elo": ["elo_diff", "postseason"],
    "sp": ["sp_x_h", "sp_x_a", "spf_h", "spf_a"],
    "lu": ["lu_x_h", "lu_x_a"],
    "pen": ["pen_x_h", "pen_x_a", "pen_fat_h", "pen_fat_a"],
    "xw": ["xw_diff"],
    "spc": ["spfip_h", "spfip_a", "spcon_h", "spcon_a", "spf_h", "spf_a"],
    "plat": ["lu_adv_h", "lu_adv_a"],
    "rest": ["sp_short_h", "sp_short_a", "sp_long_h", "sp_long_a"],
}


def design(d: pd.DataFrame, use: list[str]) -> pd.DataFrame:
    X = pd.DataFrame(index=d.index)
    X["elo_diff"] = (d.elo_h - d.elo_a) / 100
    X["postseason"] = d.postseason
    # pitcher quality scaled by his share of the game
    X["sp_x_h"], X["sp_x_a"] = d.sp_x_h * d.sp_f_h * 10, d.sp_x_a * d.sp_f_a * 10
    X["spf_h"], X["spf_a"] = d.sp_f_h, d.sp_f_a
    X["lu_x_h"], X["lu_x_a"] = d.lu_x_h * 10, d.lu_x_a * 10
    X["pen_x_h"], X["pen_x_a"] = d.pen_x_h * 10, d.pen_x_a * 10
    X["pen_fat_h"], X["pen_fat_a"] = d.pen_fat_h, d.pen_fat_a
    X["xw_diff"] = (d.xw_h - d.xw_a) * 10
    X["spfip_h"], X["spfip_a"] = d.sp_fip_h * d.sp_f_h, d.sp_fip_a * d.sp_f_a
    X["spcon_h"], X["spcon_a"] = d.sp_con_h * d.sp_f_h * 10, d.sp_con_a * d.sp_f_a * 10
    X["lu_adv_h"], X["lu_adv_a"] = d.lu_adv_h, d.lu_adv_a
    X["sp_short_h"], X["sp_short_a"] = (d.sp_rest_h <= 4).astype(float), (d.sp_rest_a <= 4).astype(float)
    X["sp_long_h"], X["sp_long_a"] = (d.sp_rest_h >= 10).astype(float), (d.sp_rest_a >= 10).astype(float)
    cols = [c for gname in use for c in GROUPS[gname]]
    return X[cols].fillna(0.0)


def fit_predict(d: pd.DataFrame, use: list[str]) -> np.ndarray:
    X = design(d, use)
    tr = ((d.season >= FIRST_SCORED) & (d.season <= TRAIN_END)).values
    lr = LogisticRegression(max_iter=5000).fit(X[tr], d.home_win[tr])
    return lr.predict_proba(X)[:, 1]


def elo_grid(g: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    rows = []
    tr = ((g.season >= FIRST_SCORED) & (g.season <= TRAIN_END)).values
    for k in (2, 3, 4, 6):
        for hca in (16, 24, 32):
            for carry in (0.5, 0.67, 0.8):
                e = run_elo(g, k=k, hca=hca, carry=carry)
                rows.append(dict(k=k, hca=hca, carry=carry, train=logloss(e.p_elo[tr].values, e.home_win[tr].values)))
    r = pd.DataFrame(rows).sort_values("train")
    best = r.iloc[0][["k", "hca", "carry"]].to_dict()
    return best, r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--valid", action="store_true")
    ap.add_argument("--hl", type=float, default=365.0)
    ap.add_argument("--hl-pit", type=float, default=None)
    a = ap.parse_args()
    pd.set_option("display.width", 200)
    g = games()
    b = box()
    best, grid = elo_grid(g)
    print("Elo grid (train log loss), best:", best)
    e = run_elo(g, **best)
    d = build(e, b, hl=a.hl, hl_pit=a.hl_pit)
    print(f"half-life: batters {a.hl:g} d, pitchers {a.hl_pit or a.hl:g} d")
    tu = (d.season == TUNE).values
    print(f"TUNE {TUNE}: home win rate {d.home_win[tu].mean():.3f}, constant {logloss(np.full(tu.sum(), d.home_win[d.season <= TRAIN_END].mean()), d.home_win[tu].values):.4f}")
    variants = {"elo": ["elo"], "elo+sp": ["elo", "sp"], "elo+sp+lu": ["elo", "sp", "lu"],
                "elo+sp+lu+pen": ["elo", "sp", "lu", "pen"], "elo+xw": ["elo", "xw"],
                "elo+xw+pen": ["elo", "xw", "pen"], "sp+lu+pen": ["sp", "lu", "pen"],
                "elo+spc+lu+pen": ["elo", "spc", "lu", "pen"],
                "elo+sp+lu+pen+plat": ["elo", "sp", "lu", "pen", "plat"],
                "elo+sp+lu+pen+rest": ["elo", "sp", "lu", "pen", "rest"],
                "elo+spc+lu+pen+plat+rest": ["elo", "spc", "lu", "pen", "plat", "rest"]}
    rows = []
    for name, use in variants.items():
        d[f"p_{name}"] = fit_predict(d, use)
        rows.append(dict(model=name, tune=logloss(d.loc[tu, f"p_{name}"].values, d.home_win[tu].values),
                         train=logloss(d.loc[(d.season >= FIRST_SCORED) & (d.season <= TRAIN_END), f"p_{name}"].values,
                                       d.home_win[(d.season >= FIRST_SCORED) & (d.season <= TRAIN_END)].values)))
    rows.append(dict(model="elo (raw)", tune=logloss(d.p_elo[tu].values, d.home_win[tu].values)))
    print(pd.DataFrame(rows).to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    keep = ["game_pk", "season", "date", "start", "home", "away", "home_win", "p_elo"] + [c for c in d if c.startswith("p_")]
    d[list(dict.fromkeys(keep))].to_parquet(MLB / "pred.parquet")
    d.to_parquet(MLB / "features.parquet")
    if a.valid:
        m = d.merge(kalshi_prices(), on="game_pk")
        v = m[m.season == VALID]
        cols = ["p_elo+sp+lu+pen", "p_elo+spc+lu+pen", "p_kalshi"]
        print(f"\nVALID {VALID} vs Kalshi")
        print(score_table(v, cols, by="offset_min").to_string(index=False, float_format=lambda x: f"{x:.4f}"))
        for off in sorted(v.offset_min.unique()):
            for c in cols[:-1]:
                r = paired_diff(v[v.offset_min == off], c, "p_kalshi")
                print(f"  T-{off:>4} {c:16s} minus Kalshi: {r['diff']:+.4f} [{r['lo']:+.4f}, {r['hi']:+.4f}] ({r['games']} games)")


if __name__ == "__main__":
    main()
