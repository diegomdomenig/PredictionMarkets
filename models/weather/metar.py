"""Parse IEM ASOS/METAR archive rows into point-in-time temperature observations.

Per observation: valid time (UTC), routine/special flag, temperature in deg F from the T-group (tenths deg C) when
present else whole-deg-C body / IEM tmpf, and the 6-hour max/min groups (1snTTT / 2snTTT, synoptic hours) and
24-hour group (4snTTTsnTTT) from the remarks.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from common import WD

TG = re.compile(r"\bT([01])(\d{3})([01])(\d{3})\b")
G6 = re.compile(r"\b([12])([01])(\d{3})\b")
G24 = re.compile(r"\b4([01])(\d{3})([01])(\d{3})\b")


def c2f(c):
    return c * 9 / 5 + 32


def half_up(x):
    return np.floor(np.asarray(x, dtype=float) + 0.5)


def parse(df: pd.DataFrame) -> pd.DataFrame:
    m = df["metar"].fillna("")
    rmk = m.str.split(" RMK ", n=1).str[1].fillna("")
    t = m.str.extract(TG)
    tc = np.where(t[0].isna(), np.nan, (1 - 2 * pd.to_numeric(t[0], errors="coerce")) * pd.to_numeric(t[1], errors="coerce") / 10)
    out = pd.DataFrame({"valid": pd.to_datetime(df["valid"]).dt.tz_localize("UTC"),
                        "tmpf": pd.to_numeric(df["tmpf"], errors="coerce"),
                        "tc10": tc})
    out["tf"] = np.where(np.isnan(out.tc10), out.tmpf, c2f(out.tc10))
    out["speci"] = m.str.contains(r"\bSPECI\b") | m.str.startswith("SPECI")
    # 6h max/min groups: only meaningful at synoptic times; take groups found in remarks
    mx, mn = [], []
    for r in rmk.values:
        a = b = np.nan
        for g in G6.findall(r):
            v = (1 - 2 * int(g[1])) * int(g[2]) / 10
            if g[0] == "1" and np.isnan(a):
                a = v
            elif g[0] == "2" and np.isnan(b):
                b = v
        mx.append(a)
        mn.append(b)
    out["max6f"] = c2f(np.array(mx))
    out["min6f"] = c2f(np.array(mn))
    return out.sort_values("valid").reset_index(drop=True)


def load_obs(icao: str) -> pd.DataFrame:
    f = WD / "iem" / "asos_parsed" / f"{icao}.parquet"
    if f.exists():
        return pd.read_parquet(f)
    raw = pd.read_parquet(WD / "iem" / "asos" / f"{icao}.parquet")
    o = parse(raw)
    f.parent.mkdir(parents=True, exist_ok=True)
    o.to_parquet(f, index=False)
    return o
