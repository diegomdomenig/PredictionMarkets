"""Point-in-time batter and pitcher ratings from box-score lines.

For every player-game, the player's rates per plate appearance (batters) or batter faced (pitchers) over all his
EARLIER games, time-decayed (half-life HL_DAYS), each component shrunk toward the league rate with a pseudo-count
equal to the sample size at which that rate becomes reliable (published stabilisation points, not tuned):

    component   batter pseudo-PA   pitcher pseudo-BF
    SO               60                  70
    BB+HBP          120                 170
    1B              500                 800      (hits on balls in play are mostly noise for pitchers)
    2B+3B           600                1000
    HR              170                1300

The rates are combined into a wOBA-like run value per PA with standard linear weights:
    woba = 0.70 BB/HBP + 0.89 1B + 1.30 XBH + 2.05 HR
Starting pitchers also get an expected length (outs per start, decayed, shrunk toward 15 outs over 5 starts).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

HL_DAYS = 365.0
COMP = ["SO", "BBH", "1B", "XBH", "HR"]
PSEUDO_BAT = {"SO": 60, "BBH": 120, "1B": 500, "XBH": 600, "HR": 170}
PSEUDO_PIT = {"SO": 70, "BBH": 170, "1B": 800, "XBH": 1000, "HR": 1300}
WEIGHTS = {"SO": 0.0, "BBH": 0.70, "1B": 0.89, "XBH": 1.30, "HR": 2.05}
SP_OUTS_PRIOR, SP_OUTS_K = 15.0, 5.0


def components(b: pd.DataFrame, pre: str) -> pd.DataFrame:
    """Counts per row: n (PA or BF) and the five components, from batting ('b_') or pitching ('p_') columns."""
    n = b[f"{pre}PA"] if pre == "b_" else b[f"{pre}BF"]
    h, d2, d3, hr = b[f"{pre}H"], b[f"{pre}2B"], b[f"{pre}3B"], b[f"{pre}HR"]
    return pd.DataFrame({"n": n, "SO": b[f"{pre}SO"], "BBH": b[f"{pre}BB"] + b[f"{pre}HBP"],
                         "1B": h - d2 - d3 - hr, "XBH": d2 + d3, "HR": hr}).fillna(0.0).astype(float)


def decayed_prior(df: pd.DataFrame, cols: list[str], hl: float = HL_DAYS) -> pd.DataFrame:
    """For rows sorted by (pid, start): decayed sums of cols over the player's earlier rows (exclusive)."""
    lam = np.log(2) / hl
    t = (df.start - pd.Timestamp("2000-01-01")).dt.total_seconds().values / 86400.0
    t0 = df.groupby("pid").start.transform("min")
    tr = t - (t0 - pd.Timestamp("2000-01-01")).dt.total_seconds().values / 86400.0  # days since player's first row
    up = np.exp(lam * tr)
    out = {}
    for c in cols:
        x = df[c].values * up
        cs = pd.Series(x).groupby(df.pid.values).cumsum().values - x  # exclusive
        out[c] = cs / up
    return pd.DataFrame(out, index=df.index)


def league_rates(comp: pd.DataFrame, season: pd.Series) -> pd.DataFrame:
    """Previous season's league rate per component (first season: its own), per row."""
    s = comp.groupby(season.values)[["n"] + COMP].sum()
    lr = s[COMP].div(s.n, axis=0)
    prev = lr.shift(1).fillna(lr)
    return prev.reindex(season.values).set_index(comp.index)


def woba(rates: pd.DataFrame) -> pd.Series:
    return sum(WEIGHTS[c] * rates[c] for c in COMP)


def ratings(b: pd.DataFrame, g: pd.DataFrame, role: str, hl: float = HL_DAYS) -> pd.DataFrame:
    """role 'bat' or 'pit'. Returns per (game_pk, pid) the player's pre-game shrunk rates, woba, sample size."""
    pre, pseudo = ("b_", PSEUDO_BAT) if role == "bat" else ("p_", PSEUDO_PIT)
    col = "b_PA" if role == "bat" else "p_BF"
    x = b[b[col].fillna(0) > 0][["game_pk", "pid", "pitch_order"]].copy()
    c = components(b.loc[x.index], pre)
    x = pd.concat([x, c], axis=1).merge(g[["game_pk", "start", "season"]], on="game_pk")
    x = x.sort_values(["pid", "start", "game_pk"]).reset_index(drop=True)
    dec = decayed_prior(x, ["n"] + COMP, hl)
    lg = league_rates(x[["n"] + COMP], x.season)
    out = x[["game_pk", "pid"]].copy()
    out["n_prior"] = dec.n
    for k in COMP:
        out[k] = (dec[k] + pseudo[k] * lg[k]) / (dec.n + pseudo[k])
    out["woba"] = woba(out)
    out["lg_woba"] = woba(lg)
    for k in COMP:
        out[f"lg_{k}"] = lg[k].values
    if role == "pit":
        st = x.pitch_order.eq(1).astype(float)
        outs = b.loc[b[col].fillna(0) > 0, ["game_pk", "pid", "p_outs"]]
        x = x.merge(outs, on=["game_pk", "pid"], how="left")
        x["st_outs"] = x.p_outs.fillna(0) * st
        x["st"] = st
        d2 = decayed_prior(x, ["st_outs", "st"], hl)
        out["exp_outs"] = (d2.st_outs + SP_OUTS_K * SP_OUTS_PRIOR) / (d2.st + SP_OUTS_K)
        out["starts_prior"] = d2.st
        # days since the pitcher's previous appearance (any role), capped at 30
        prev = x.groupby("pid").start.shift(1)
        out["rest_days"] = ((x.start - prev).dt.total_seconds() / 86400).clip(upper=30).fillna(30).values
    return out
