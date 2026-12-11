"""Game-level features for the MLB model, point-in-time at first pitch (lineups and starters as announced).

Per side (h = home, a = away), all centred on the league rate (wOBA-like scale, runs per PA up to a factor ~1.2):
    sp_x     starting pitcher's pre-game rating (wOBA allowed minus league; higher = worse pitcher)
    sp_f     his expected share of the game: expected outs / 27, capped at 1
    pen_x    bullpen (all relief appearances of the team), decayed with half-life PEN_HL_DAYS, shrunk
    pen_fat  relievers' pitches in the team's games on the previous two days / 100
    lu_x     starting lineup's mean batter rating, weighted by batting-order slot (more PA at the top)
    xw       expected wOBA of this side's batters: lu_x + opponent's sp_x * sp_f + opponent's pen_x * (1 - sp_f)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from models.mlb.data import MLB
from models.mlb.players import COMP, PSEUDO_PIT, components, decayed_prior, league_rates, ratings, woba

PEN_HL_DAYS = 90.0
SLOT_W = {i: 1.0 - 0.025 * (i - 1) for i in range(1, 10)}  # ~4.65 PA for the leadoff hitter down to ~3.8


def starters(b: pd.DataFrame) -> pd.DataFrame:
    s = b[b.pitch_order == 1][["game_pk", "side", "pid"]]
    return s.drop_duplicates(["game_pk", "side"])


def lineups(b: pd.DataFrame) -> pd.DataFrame:
    o = pd.to_numeric(b.bat_order, errors="coerce")
    x = b[(o % 100 == 0) & (o >= 100) & (o <= 900)][["game_pk", "side", "pid"]].copy()
    x["slot"] = (o[x.index] // 100).astype(int)
    return x


def bullpen(b: pd.DataFrame, g: pd.DataFrame) -> pd.DataFrame:
    r = b[(b.pitch_order.fillna(0) > 1) & (b.p_BF.fillna(0) > 0)]
    c = components(r, "p_")
    c[["game_pk", "team_id"]] = r[["game_pk", "team_id"]].values
    c["pitches"] = r.p_pitches.fillna(0).values
    t = c.groupby(["game_pk", "team_id"], as_index=False)[["n"] + COMP + ["pitches"]].sum()
    # every team-game, including games where no reliever pitched
    allg = pd.concat([g[["game_pk", "home_id"]].rename(columns={"home_id": "team_id"}),
                      g[["game_pk", "away_id"]].rename(columns={"away_id": "team_id"})])
    t = allg.merge(t, on=["game_pk", "team_id"], how="left").fillna(0.0)
    t = t.merge(g[["game_pk", "start", "season", "date"]], on="game_pk")
    t = t.rename(columns={"team_id": "pid"}).sort_values(["pid", "start", "game_pk"]).reset_index(drop=True)
    dec = decayed_prior(t, ["n"] + COMP, PEN_HL_DAYS)
    lg = league_rates(t[["n"] + COMP], t.season)
    rates = pd.DataFrame({k: (dec[k] + PSEUDO_PIT[k] * lg[k]) / (dec.n + PSEUDO_PIT[k]) for k in COMP})
    t["pen_x"] = woba(rates) - woba(lg)
    # fatigue: relievers' pitches on the two previous calendar days
    day = t.date.values.astype("datetime64[D]").astype(np.int64)
    daily = t.groupby(["pid", "date"]).pitches.sum()
    key = pd.Series(daily.values, index=pd.MultiIndex.from_arrays(
        [daily.index.get_level_values(0), daily.index.get_level_values(1).values.astype("datetime64[D]").astype(np.int64)]))
    f = np.zeros(len(t))
    for lag in (1, 2):
        idx = pd.MultiIndex.from_arrays([t.pid.values, day - lag])
        f += key.reindex(idx).fillna(0).values
    t["pen_fat"] = f / 100.0
    return t.rename(columns={"pid": "team_id"})[["game_pk", "team_id", "pen_x", "pen_fat"]]


def build(g: pd.DataFrame, b: pd.DataFrame, hl: float = 365.0, hl_pit: float | None = None) -> pd.DataFrame:
    bat = ratings(b, g, "bat", hl)
    pit = ratings(b, g, "pit", hl_pit or hl)
    people = pd.read_parquet(MLB / "people.parquet")[["pid", "bats", "throws"]]
    sp = starters(b).merge(pit, on=["game_pk", "pid"], how="left").merge(people, on="pid", how="left")
    sp["sp_x"] = sp.woba - sp.lg_woba
    sp["sp_f"] = (sp.exp_outs / 27).clip(upper=1)
    # FIP-like part (strikeouts, walks/HBP, home runs) and contact part (singles, extra-base hits), vs league
    sp["sp_fip"] = (13 * (sp.HR - sp.lg_HR) + 3 * (sp.BBH - sp.lg_BBH) - 2 * (sp.SO - sp.lg_SO))
    sp["sp_con"] = 0.89 * (sp["1B"] - sp["lg_1B"]) + 1.30 * (sp.XBH - sp.lg_XBH)
    lu = lineups(b).merge(bat, on=["game_pk", "pid"], how="left").merge(people[["pid", "bats"]], on="pid", how="left")
    lu["x"] = lu.woba - lu.lg_woba
    lu["w"] = lu.slot.map(SLOT_W)
    # platoon: batter has the advantage against the opposing starter (switch hitters always do)
    opp = sp[["game_pk", "side", "throws"]].assign(side=lambda s: s.side.map({"home": "away", "away": "home"}))
    lu = lu.merge(opp, on=["game_pk", "side"], how="left")
    lu["adv"] = ((lu.bats == "S") | (lu.bats.notna() & lu.throws.notna() & (lu.bats != lu.throws))).astype(float)
    lux = lu.dropna(subset=["x"]).groupby(["game_pk", "side"]).apply(
        lambda d: pd.Series({"lu_x": np.average(d.x, weights=d.w), "lu_adv": np.average(d.adv, weights=d.w)}),
        include_groups=False).reset_index()
    pen = bullpen(b, g)
    d = g.copy()
    for side, tid in (("h", "home_id"), ("a", "away_id")):
        sname = "home" if side == "h" else "away"
        s = sp[sp.side == sname].set_index("game_pk")
        d[f"sp_x_{side}"] = d.game_pk.map(s.sp_x)
        d[f"sp_f_{side}"] = d.game_pk.map(s.sp_f)
        d[f"sp_n_{side}"] = d.game_pk.map(s.n_prior)
        d[f"sp_fip_{side}"] = d.game_pk.map(s.sp_fip)
        d[f"sp_con_{side}"] = d.game_pk.map(s.sp_con)
        d[f"sp_rest_{side}"] = d.game_pk.map(s.rest_days)
        l = lux[lux.side == sname].set_index("game_pk")
        d[f"lu_x_{side}"] = d.game_pk.map(l.lu_x)
        d[f"lu_adv_{side}"] = d.game_pk.map(l.lu_adv)
        p = pen.rename(columns={"team_id": tid})
        d = d.merge(p.rename(columns={"pen_x": f"pen_x_{side}", "pen_fat": f"pen_fat_{side}"}), on=["game_pk", tid], how="left")
    for c in ["sp_x_h", "sp_x_a", "lu_x_h", "lu_x_a", "pen_x_h", "pen_x_a", "pen_fat_h", "pen_fat_a",
              "sp_fip_h", "sp_fip_a", "sp_con_h", "sp_con_a"]:
        d[c] = d[c].fillna(0.0)
    for side in ("h", "a"):
        d[f"sp_f_{side}"] = d[f"sp_f_{side}"].fillna(15 / 27)
        d[f"sp_rest_{side}"] = d[f"sp_rest_{side}"].fillna(30)
        d[f"lu_adv_{side}"] = d[f"lu_adv_{side}"].fillna(0.5)
    d["xw_h"] = d.lu_x_h + d.sp_x_a * d.sp_f_a + d.pen_x_a * (1 - d.sp_f_a)
    d["xw_a"] = d.lu_x_a + d.sp_x_h * d.sp_f_h + d.pen_x_h * (1 - d.sp_f_h)
    return d
