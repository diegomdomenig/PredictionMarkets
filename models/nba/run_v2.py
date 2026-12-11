"""Model v2: Elo + rest + player ratings (ridge) + box-score profiles, weighted by expected minutes.

Minutes variants
  recent  point-in-time expected minutes (EWMA of recent minutes)                -> a real model
  avail   expected minutes of the players who actually played (oracle for injury information) -> upper bound

    .venv/Scripts/python -m models.nba.run_v2 --lam 5 --hl 365
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from models.nba import availability, injuries
from models.nba.asof import lag_back_to_back
from models.nba.box import box_rates, team_box
from models.nba.context import context
from models.nba.data import NBA, TRAIN_END, TUNE, VALID, games, kalshi_prices
from models.nba.elo import run_elo
from models.nba.evaluate import bet_sim, logloss, paired_diff, score_table
from models.nba.players import availability_oracle, expected_minutes, fit_ratings, player_games, team_strength
from models.nba.ratings_box import ratings_box_cached
from models.nba.run_baseline import features

FIRST_SCORED = 2003


def ratings_cached(g, p, lam, hl):
    path = NBA / f"ratings_lam{lam:g}_hl{hl:g}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    r = fit_ratings(g, p, lam=lam, halflife_days=hl)
    r.to_parquet(path)
    return r


def design_matrix(e: pd.DataFrame, use: list[str]) -> pd.DataFrame:
    X = features(e)
    if "elo" not in use:
        X = X.drop(columns=["elo_diff", "playoff"])
    if "rapm" in use:
        X["str_diff"] = e.str_diff
    if "ctx" in use:
        for c in ["travel_h", "travel_a", "tzshift_h", "tzshift_a", "altitude", "bubble", "hca_trail"]:
            X[c] = e[c]
        X["hca_trail"] = X.hca_trail.fillna(0.2)
    if "box" in use:
        for c in [c for c in e.columns if c.startswith("bx_")]:  # home-minus-away differences only
            X[c] = e[c] / 10
    return X.fillna(0.0)


def fit_predict(e: pd.DataFrame, use: list[str], C: float = 1.0) -> np.ndarray:
    X = design_matrix(e, use)
    tr = ((e.season >= FIRST_SCORED) & (e.season <= TRAIN_END)).values
    lr = LogisticRegression(max_iter=5000, C=C).fit(X[tr], e.home_win[tr])
    return lr.predict_proba(X)[:, 1]


def build(lam: float, hl: float, reports: bool = False, box_prior: bool = False) -> dict[str, pd.DataFrame]:
    g = games()
    p = player_games()
    e = run_elo(g, k=20, hca=70, carry=0.6)
    r = ratings_box_cached(g, p, lam, hl) if box_prior else ratings_cached(g, p, lam, hl)
    rates = box_rates()
    mr = expected_minutes(g, p)
    ctx = context(g)
    pan = availability.panel(g, p)
    st, cov = injuries.statuses(g, p, hours_before=2.0)
    prates = availability.play_rates(pan, st, cov)
    variants = [("recent", mr, "exp_min"), ("oracle", availability_oracle(mr, p), "avail_min"),
                ("pplay", availability.expected(pan, prates, use_reports=False), "exp_min")]
    if reports:
        variants.append(("pplay_rep2h", availability.expected(pan, prates, st, cov, use_reports=True), "exp_min"))
    out = {}
    for name, mins, col in variants:
        s = team_strength(g, r, mins, col)
        b = team_box(g, rates, mins, col)
        d = e.merge(s, on="game_id", how="left").merge(b, on="game_id", how="left").merge(ctx, on="game_id", how="left")
        d["str_diff"] = d.str_h - d.str_a
        out[name] = d
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lam", type=float, default=5)
    ap.add_argument("--hl", type=float, default=365)
    ap.add_argument("--valid", action="store_true", help="also score the 2025-26 season against Kalshi")
    ap.add_argument("--reports", action="store_true", help="add the injury-report (T-2 h) minutes variant")
    ap.add_argument("--box-prior", action="store_true", help="player ratings with a box-score prior (ratings_box)")
    ap.add_argument("--out", default="pred_v2.parquet")
    args = ap.parse_args()
    pd.set_option("display.width", 220)
    data = build(args.lam, args.hl, args.reports, args.box_prior)
    variants = {"elo": ["elo"], "elo+rapm": ["elo", "rapm"], "elo+box": ["elo", "box"],
                "elo+rapm+box": ["elo", "rapm", "box"], "rapm+box": ["rapm", "box"],
                "elo+rapm+box+ctx": ["elo", "rapm", "box", "ctx"]}
    rows = []
    preds = {}
    for mname, d in data.items():
        for vname, use in variants.items():
            pr = fit_predict(d, use)
            tu = (d.season == TUNE).values
            rows.append(dict(minutes=mname, model=vname, tune_logloss=logloss(pr[tu], d.home_win[tu])))
            preds[(mname, vname)] = pr
    res = pd.DataFrame(rows).pivot(index="model", columns="minutes", values="tune_logloss")
    print(f"TUNE {TUNE}-{TUNE - 1999:02d} log loss (lam={args.lam:g}, half-life={args.hl:g} d, box prior={args.box_prior})")
    print(res.to_string(float_format=lambda v: f"{v:.4f}"))
    d = data["recent"].assign(p_v2=preds[("recent", "elo+rapm+box")], p_oracle=preds[("oracle", "elo+rapm+box")],
                              p_v3=preds[("recent", "elo+rapm+box+ctx")])
    # day-before version: same fitted model shape, features as of D-2 for teams on a back-to-back
    d24 = lag_back_to_back(data["recent"])
    d["p_v2_24h"] = fit_predict(d24, ["elo", "rapm", "box"])
    d["p_v3_24h"] = fit_predict(d24, ["elo", "rapm", "box", "ctx"])
    d["p_v3_oracle"] = preds[("oracle", "elo+rapm+box+ctx")]
    d["p_v3_pplay"] = preds[("pplay", "elo+rapm+box+ctx")]
    cols = ["p_v2", "p_v2_24h", "p_v3", "p_v3_24h", "p_oracle", "p_v3_oracle", "p_v3_pplay"]
    if "pplay_rep2h" in data:
        d["p_v3_rep2h"] = preds[("pplay_rep2h", "elo+rapm+box+ctx")]
        cols.append("p_v3_rep2h")
    d[["game_id", "season", "date", "home", "away", "home_win", "rest_h", "rest_a"] + cols].to_parquet(NBA / args.out)
    if args.valid:
        m = d.merge(kalshi_prices(), on="game_id")
        v = m[m.season == VALID]
        print(f"\nVALID {VALID}-{VALID - 1999:02d} vs Kalshi")
        mc = [c for c in ("p_v3", "p_v3_pplay", "p_v3_rep2h", "p_v3_oracle") if c in d]
        print(score_table(v, mc + ["p_kalshi"], by="offset_min").to_string(index=False, float_format=lambda x: f"{x:.4f}"))
        for off in (120, 30):
            for c in mc:
                r = paired_diff(v[v.offset_min == off], c, "p_kalshi")
                print(f"  T-{off:>4} {c:9s} minus Kalshi: {r['diff']:+.4f} [{r['lo']:+.4f}, {r['hi']:+.4f}] ({r['games']} games)")
        for edge in (0.03, 0.06, 0.10):
            print("  trade T-120, edge", edge, bet_sim(v[v.offset_min == 120], mc[-2] if len(mc) > 2 else mc[0], edge))


if __name__ == "__main__":
    main()
