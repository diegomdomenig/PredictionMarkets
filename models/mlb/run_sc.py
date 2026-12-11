"""MLB model with Statcast features (2016+ scored; 2015 warms up the Statcast ratings).

Reads the box-score features saved by models.mlb.run (data/mlb/features.parquet), adds starter and lineup
Statcast ratings, and fits every variant on the same training seasons (2016-2023) so they are comparable.
    .venv/Scripts/python -m models.mlb.run_sc [--valid]
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from models.mlb.data import MLB, TRAIN_END, TUNE, VALID, box, kalshi_prices
from models.mlb.features import SLOT_W, lineups, starters
from models.mlb.run import design as box_design
from models.mlb.statcast import ratings
from models.nba.evaluate import logloss, paired_diff, score_table

FIRST = 2016
SC = {
    "sp_sc": ["sc_sp_xw_h", "sc_sp_xw_a", "sc_sp_csw_h", "sc_sp_csw_a", "sc_sp_velo_h", "sc_sp_velo_a"],
    "sp_xw": ["sc_sp_xw_h", "sc_sp_xw_a"],
    "lu_sc": ["sc_lu_xw_h", "sc_lu_xw_a", "sc_lu_whiff_h", "sc_lu_whiff_a"],
    "lu_xw": ["sc_lu_xw_h", "sc_lu_xw_a"],
}


def add_statcast(d: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    pit, bat = ratings(d)
    sp = starters(b).merge(pit, on=["game_pk", "pid"], how="left")
    lu = lineups(b).merge(bat, on=["game_pk", "pid"], how="left")
    lu["w"] = lu.slot.map(SLOT_W)
    agg = lu.fillna({"bs_xw": 0.0, "bs_whiff": 0.0, "bs_hard": 0.0}).groupby(["game_pk", "side"]).apply(
        lambda x: pd.Series({c: np.average(x[c], weights=x.w) for c in ["bs_xw", "bs_whiff", "bs_hard"]}),
        include_groups=False).reset_index()
    for side, sname in (("h", "home"), ("a", "away")):
        s = sp[sp.side == sname].set_index("game_pk")
        f = d[f"sp_f_{side}"]
        # starter quality scaled by his expected share of the game, like the box-score starter features
        d[f"sc_sp_xw_{side}"] = d.game_pk.map(s.ps_xw).fillna(0).values * f * 10
        d[f"sc_sp_csw_{side}"] = d.game_pk.map(s.ps_csw).fillna(0).values * f * 10
        d[f"sc_sp_velo_{side}"] = d.game_pk.map(s.ps_velo).fillna(0).values * f / 2
        l = agg[agg.side == sname].set_index("game_pk")
        d[f"sc_lu_xw_{side}"] = d.game_pk.map(l.bs_xw).fillna(0).values * 10
        d[f"sc_lu_whiff_{side}"] = d.game_pk.map(l.bs_whiff).fillna(0).values * 10
    return d


def fit_predict(d: pd.DataFrame, box_groups: list[str], sc_groups: list[str]) -> np.ndarray:
    X = box_design(d, box_groups)
    for gname in sc_groups:
        for c in SC[gname]:
            X[c] = d[c].fillna(0.0)
    tr = ((d.season >= FIRST) & (d.season <= TRAIN_END)).values
    return LogisticRegression(max_iter=5000).fit(X[tr], d.home_win[tr]).predict_proba(X)[:, 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--valid", action="store_true")
    a = ap.parse_args()
    d = pd.read_parquet(MLB / "features.parquet")
    d = add_statcast(d, box())
    tu = (d.season == TUNE).values
    print("sc feature sd (2024):", d.loc[tu, [c for v in SC.values() for c in v]].std().round(3).to_dict())
    variants = {
        "V0 (box)": (["elo", "sp", "lu", "pen"], []),
        "V1 (box, starter split)": (["elo", "spc", "lu", "pen"], []),
        "V0 + starter xwOBA": (["elo", "sp", "lu", "pen"], ["sp_xw"]),
        "V0 + starter statcast": (["elo", "sp", "lu", "pen"], ["sp_sc"]),
        "V0 + lineup xwOBA": (["elo", "sp", "lu", "pen"], ["lu_xw"]),
        "V0 + starter + lineup statcast": (["elo", "sp", "lu", "pen"], ["sp_sc", "lu_sc"]),
        "V1 + starter + lineup statcast": (["elo", "spc", "lu", "pen"], ["sp_sc", "lu_sc"]),
        "elo + pen + statcast only": (["elo", "pen"], ["sp_sc", "lu_sc"]),
    }
    rows = []
    for name, (bg, sg) in variants.items():
        d[f"p[{name}]"] = fit_predict(d, bg, sg)
        tr = ((d.season >= FIRST) & (d.season <= TRAIN_END)).values
        rows.append(dict(model=name, train=logloss(d.loc[tr, f"p[{name}]"].values, d.home_win[tr].values),
                         tune=logloss(d.loc[tu, f"p[{name}]"].values, d.home_win[tu].values)))
    print(f"train {FIRST}-{TRAIN_END}, tune {TUNE}")
    print(pd.DataFrame(rows).to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    keep = ["game_pk", "season", "date", "start", "home", "away", "home_win"] + [c for c in d if c.startswith("p[")]
    d[keep].to_parquet(MLB / "pred_sc.parquet")
    if a.valid:
        m = d.merge(kalshi_prices(), on="game_pk")
        v = m[m.season == VALID]
        cols = [f"p[{n}]" for n in variants]
        for off in (120, 30):
            print(f"\nVALID {VALID} vs Kalshi, T-{off}: Kalshi {logloss(v[v.offset_min == off].p_kalshi.values, v[v.offset_min == off].home_win.values):.4f}")
            for c in cols:
                r = paired_diff(v[v.offset_min == off], c, "p_kalshi")
                print(f"  {c:40s} {logloss(v[v.offset_min == off][c].values, v[v.offset_min == off].home_win.values):.4f}  minus Kalshi {r['diff']:+.4f} [{r['lo']:+.4f}, {r['hi']:+.4f}]")


if __name__ == "__main__":
    main()
