"""Point-in-time Statcast ratings for pitchers and batters (2015+), same decay as the box-score ratings.

Per player-game sums, then decayed sums over the player's EARLIER games (players.decayed_prior), shrunk toward the
previous season's league rate with pseudo-counts:
  pitcher  xwOBA allowed per PA (300 PA), CSW = called strikes + whiffs per pitch (400 pitches),
           whiffs per swing (200 swings), fastball velocity (30 four-seamers / sinkers)
  batter   xwOBA per PA (250 PA), whiffs per swing (150 swings), hard-hit share of balls in play (100 BIP)
xwOBA per PA: expected wOBA from exit velocity and launch angle on balls in play, actual wOBA value otherwise
(walks, hit-by-pitch, strikeouts).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from models.mlb.data import MLB
from models.mlb.players import decayed_prior

SWING = {"swinging_strike", "swinging_strike_blocked", "foul", "foul_tip", "hit_into_play", "foul_bunt",
         "missed_bunt", "bunt_foul_tip", "hit_into_play_no_out", "hit_into_play_score"}
WHIFF = {"swinging_strike", "swinging_strike_blocked", "foul_tip", "missed_bunt"}
COLS = ["game_pk", "pitcher", "batter", "pitch_type", "release_speed", "type", "description", "launch_speed",
        "estimated_woba_using_speedangle", "woba_value", "woba_denom"]


def load() -> pd.DataFrame:
    parts = [pd.read_parquet(f, columns=COLS) for f in sorted((MLB / "statcast").glob("season=*/*.parquet"))]
    s = pd.concat(parts, ignore_index=True)
    desc = s.description.astype(str)
    s["swing"] = desc.isin(SWING).astype(float)
    s["whiff"] = desc.isin(WHIFF).astype(float)
    s["csw"] = (desc.eq("called_strike") | desc.isin(WHIFF)).astype(float)
    pa = s.woba_denom.fillna(0) > 0
    bip = s.type.eq("X")
    xv = np.where(bip & s.estimated_woba_using_speedangle.notna(), s.estimated_woba_using_speedangle, s.woba_value)
    s["pa"] = pa.astype(float)
    s["xw"] = np.where(pa, xv, 0.0)
    s["bip"] = bip.astype(float)
    s["hard"] = (bip & (s.launch_speed >= 95)).astype(float)
    fb = s.pitch_type.isin(["FF", "SI"]) & s.release_speed.notna()
    s["fb"] = fb.astype(float)
    s["velo"] = np.where(fb, s.release_speed, 0.0)
    s["pitches"] = 1.0
    return s


def _ratings(s: pd.DataFrame, g: pd.DataFrame, who: str, sums: list[str], pseudo: dict, prefix: str) -> pd.DataFrame:
    x = s.groupby(["game_pk", who], as_index=False)[sums].sum().rename(columns={who: "pid"})
    x = x.merge(g[["game_pk", "start", "season"]], on="game_pk").sort_values(["pid", "start", "game_pk"]).reset_index(drop=True)
    dec = decayed_prior(x, sums)
    tot = x.groupby("season")[sums].sum()
    out = x[["game_pk", "pid"]].copy()
    for k, (den, m) in pseudo.items():
        lr = tot[k] / tot[den]
        prev = lr.shift(1).fillna(lr).reindex(x.season.values).values
        out[f"{prefix}{k}"] = (dec[k].values + m * prev) / (dec[den].values + m) - prev
    out[f"{prefix}n"] = dec[pseudo["xw"][0]].values
    return out


def ratings(g: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    s = load()
    pit = _ratings(s, g, "pitcher", ["pa", "xw", "pitches", "csw", "swing", "whiff", "fb", "velo"],
                   {"xw": ("pa", 300), "csw": ("pitches", 400), "whiff": ("swing", 200), "velo": ("fb", 30)}, "ps_")
    bat = _ratings(s, g, "batter", ["pa", "xw", "swing", "whiff", "bip", "hard"],
                   {"xw": ("pa", 250), "whiff": ("swing", 150), "hard": ("bip", 100)}, "bs_")
    return pit, bat
