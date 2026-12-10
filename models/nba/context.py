"""Game-context features: travel, time zones, altitude, home-court drift, the 2020 bubble.

Venue = the home team's arena (by the abbreviation used that season, so relocations are handled). Neutral-site
games (international, NBA Cup final) are treated as home games; they are rare.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# arena (lat, lon, UTC offset in standard time); approximate, one arena per abbreviation
ARENA = {
    "ATL": (33.757, -84.396, -5), "BOS": (42.366, -71.062, -5), "BKN": (40.683, -73.975, -5), "NJN": (40.733, -74.171, -5),
    "CHA": (35.225, -80.839, -5), "CHH": (35.225, -80.839, -5), "CHI": (41.881, -87.674, -6), "CLE": (41.496, -81.688, -5),
    "DAL": (32.790, -96.810, -6), "DEN": (39.749, -105.008, -7), "DET": (42.341, -83.055, -5), "GSW": (37.768, -122.388, -8),
    "HOU": (29.751, -95.362, -6), "IND": (39.764, -86.155, -5), "LAC": (34.043, -118.267, -8), "LAL": (34.043, -118.267, -8),
    "MEM": (35.138, -90.051, -6), "VAN": (49.278, -123.109, -8), "MIA": (25.781, -80.188, -5), "MIL": (43.045, -87.917, -6),
    "MIN": (44.980, -93.276, -6), "NOP": (29.949, -90.082, -6), "NOH": (29.949, -90.082, -6), "NOK": (35.463, -97.515, -6),
    "NYK": (40.751, -73.993, -5), "OKC": (35.463, -97.515, -6), "SEA": (47.622, -122.354, -8), "ORL": (28.539, -81.384, -5),
    "PHI": (39.901, -75.172, -5), "PHX": (33.446, -112.071, -7), "POR": (45.532, -122.667, -8), "SAC": (38.580, -121.500, -8),
    "SAS": (29.427, -98.438, -6), "TOR": (43.643, -79.379, -5), "UTA": (40.768, -111.901, -7), "WAS": (38.898, -77.021, -5),
}
HIGH = {"DEN", "UTA"}
BUBBLE = (pd.Timestamp("2020-07-30"), pd.Timestamp("2020-10-12"))


def _km(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dl = np.radians(lon2 - lon1)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def context(g: pd.DataFrame, hca_window: int = 2400) -> pd.DataFrame:
    d = g[["game_id", "date", "home", "away", "home_id", "away_id", "home_win"]].copy()
    loc = d.home.map(ARENA)
    d["lat"] = loc.map(lambda t: t[0] if isinstance(t, tuple) else np.nan)
    d["lon"] = loc.map(lambda t: t[1] if isinstance(t, tuple) else np.nan)
    d["tz"] = loc.map(lambda t: t[2] if isinstance(t, tuple) else np.nan)
    long = pd.concat([d[["game_id", "date", "home_id", "lat", "lon", "tz"]].rename(columns={"home_id": "team"}).assign(side="h"),
                      d[["game_id", "date", "away_id", "lat", "lon", "tz"]].rename(columns={"away_id": "team"}).assign(side="a")])
    long = long.sort_values(["team", "date", "game_id"])
    prev = long.groupby("team")[["lat", "lon", "tz", "date"]].shift(1)
    long["travel_km"] = _km(prev.lat, prev.lon, long.lat, long.lon)
    long.loc[(long.date - prev.date).dt.days > 4, "travel_km"] = 0.0  # long breaks: treat as rested at home
    long["tz_shift"] = (long.tz - prev.tz).fillna(0.0)
    out = pd.DataFrame({"game_id": d.game_id})
    for side in ("h", "a"):
        x = long[long.side == side].set_index("game_id")
        out[f"travel_{side}"] = out.game_id.map(x.travel_km).fillna(0.0) / 1000.0
        out[f"tzshift_{side}"] = out.game_id.map(x.tz_shift).fillna(0.0)
    out["altitude"] = d.home.isin(HIGH).astype(int).values
    out["bubble"] = d.date.between(*BUBBLE).astype(int).values
    # trailing home-court strength: log-odds of the home win rate over the previous hca_window games
    hw = d.home_win.shift(1).rolling(hca_window, min_periods=500).mean()
    out["hca_trail"] = np.log(hw / (1 - hw)).values
    return out
