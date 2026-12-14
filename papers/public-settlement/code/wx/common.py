"""Shared helpers for the weather deep dive: load Kalshi weather metadata into tidy event/bracket tables."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from pmlab import DATA  # noqa: E402

WD = DATA / "weather"
MK = WD / "kalshi" / "markets"
OW = Path(__file__).resolve().parents[2] / "out" / "wx"
TWC_SWITCH = pd.Timestamp("2026-08-14")

# CLI code in rules -> (ICAO, IANA tz)
CLI_TZ = {
    "NYC": "America/New_York", "MDW": "America/Chicago", "MIA": "America/New_York", "AUS": "America/Chicago",
    "LAX": "America/Los_Angeles", "DEN": "America/Denver", "PHL": "America/New_York", "ATL": "America/New_York",
    "BOS": "America/New_York", "DFW": "America/Chicago", "DCA": "America/New_York", "EWR": "America/New_York",
    "HOU": "America/Chicago", "SAN": "America/Los_Angeles", "LAS": "America/Los_Angeles",
    "MSP": "America/Chicago", "MSY": "America/Chicago", "OKC": "America/Chicago", "PHX": "America/Phoenix",
    "SAT": "America/Chicago", "SDF": "America/New_York", "SEA": "America/Los_Angeles",
    "SFO": "America/Los_Angeles", "TTN": "America/New_York", "LGA": "America/New_York",
}
# standard-time UTC offsets (hours) used by the CLI "LST" day
LST_OFFSET = {"America/New_York": -5, "America/Chicago": -6, "America/Denver": -7, "America/Los_Angeles": -8,
              "America/Phoenix": -7}

# series -> CLI station code (stable per series; rules text names "(CLIxxx)" since mid-2026)
_C = {"NY": "NYC", "NYC": "NYC", "CHI": "MDW", "MIA": "MIA", "AUS": "AUS", "LAX": "LAX", "DEN": "DEN", "PHIL": "PHL",
      "ATL": "ATL", "BOS": "BOS", "DAL": "DFW", "DC": "DCA", "EWR": "EWR", "HOU": "HOU", "SAN": "SAN", "LV": "LAS",
      "MIN": "MSP", "NOLA": "MSY", "OKC": "OKC", "PHX": "PHX", "SATX": "SAT", "SDF": "SDF", "SEA": "SEA", "SFO": "SFO",
      "TTN": "TTN"}
SERIES_CLI = {}
for _k, _v in _C.items():
    for _p in ("KXHIGH", "KXHIGHT", "KXLOWT"):
        SERIES_CLI[_p + _k] = _v
SERIES_CLI.pop("KXHIGHTNYC", None)
SERIES_CLI["KXHIGHHOU"] = "HOU"

MON = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}


def event_date(ev: str) -> pd.Timestamp | None:
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})$", ev)
    if not m:
        return None
    return pd.Timestamp(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))


def load_markets(series: list[str] | None = None, daily_only: bool = True) -> pd.DataFrame:
    fs = sorted(MK.glob("*.parquet"))
    out = []
    for f in fs:
        s = f.stem
        if series and s not in series:
            continue
        if daily_only and not (s.startswith("KXHIGH") or s.startswith("KXLOW")):
            continue
        d = pd.read_parquet(f)
        out.append(d)
    d = pd.concat(out, ignore_index=True)
    d["date"] = d.event_ticker.map(event_date)
    d["cli"] = d.series.map(lambda x: SERIES_CLI.get(x))
    d["kind"] = np.where(d.series.str.startswith("KXLOW"), "low", "high")
    for c in ("floor_strike", "cap_strike", "expiration_value", "volume_fp", "open_interest_fp", "last_price_dollars"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    for c in ("open_time", "close_time", "settlement_ts", "expected_expiration_time"):
        d[c] = pd.to_datetime(d[c], format="ISO8601", utc=True)
    d["y"] = (d.result == "yes").astype(float)
    d.loc[~d.result.isin(["yes", "no"]), "y"] = np.nan
    # bracket bounds in whole degrees: YES iff lo <= value <= hi
    lo = np.where(d.strike_type == "between", d.floor_strike,
                  np.where(d.strike_type == "greater", d.floor_strike + 1, -np.inf))
    hi = np.where(d.strike_type == "between", d.cap_strike,
                  np.where(d.strike_type == "less", d.cap_strike - 1, np.inf))
    d["lo"], d["hi"] = lo, hi
    return d
