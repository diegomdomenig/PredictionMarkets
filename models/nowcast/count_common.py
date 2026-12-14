"""Shared helpers for the post-count nowcast (Polymarket Elon/Trump, Kalshi Truth Social).

Window parsing, point-in-time counters, and the negative-binomial remaining-count model.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
from scipy import stats

from pmlab import DATA

PC = DATA / "nowcast" / "polycounts"


def parse_window(desc) -> tuple[pd.Timestamp, pd.Timestamp]:
    if not isinstance(desc, str):
        return pd.NaT, pd.NaT
    m = re.search(r"from (\w+ \d+)(?:, (\d{4}))? (\d+:\d+ [AP]M) ET to (\w+ \d+), (\d{4}) (\d+:\d+ [AP]M) ET", desc)
    if not m:
        return pd.NaT, pd.NaT
    y2 = m[5]
    y1 = m[2] or y2
    s = pd.Timestamp(f"{m[1]} {y1} {m[3]}").tz_localize("America/New_York")
    e = pd.Timestamp(f"{m[4]} {y2} {m[6]}").tz_localize("America/New_York")
    if s > e:
        s = s - pd.DateOffset(years=1)
    return s.tz_convert("UTC"), e.tz_convert("UTC")


def windows() -> pd.DataFrame:
    e = pd.read_parquet(PC / "events.parquet")
    ev = e.drop_duplicates("slug").set_index("slug")[["who", "title", "ev_end", "created", "ev_volume", "desc_window"]]
    w = ev.desc_window.apply(parse_window)
    ev["ws"] = [x[0] for x in w]
    ev["we"] = [x[1] for x in w]
    # fallback (Trump wording "between X, 12:00 PM ET and Y, 2026, 12:00 PM ET"): title "Month D - Month D, YYYY",
    # noon ET to noon ET; checked against ev_end (= window end) below.
    for slug, r in ev[ev.ws.isna()].iterrows():
        m = re.search(r"(\w+ \d+) - (\w+ \d+), (\d{4})", r.title)
        if not m:
            continue
        e_ = pd.Timestamp(f"{m[2]} {m[3]} 12:00").tz_localize("America/New_York")
        s_ = pd.Timestamp(f"{m[1]} {m[3]} 12:00").tz_localize("America/New_York")
        if s_ > e_:
            s_ -= pd.DateOffset(years=1)
        if abs((e_.tz_convert("UTC") - pd.Timestamp(r.ev_end)).total_seconds()) <= 3600:
            ev.loc[slug, "ws"], ev.loc[slug, "we"] = s_.tz_convert("UTC"), e_.tz_convert("UTC")
    ev["dur_h"] = (ev.we - ev.ws).dt.total_seconds() / 3600
    win = e[e.final_yes == 1].drop_duplicates("slug").set_index("slug")[["lo", "hi", "bracket"]]
    return ev.join(win)


def posts(who: str) -> pd.DataFrame:
    p = pd.read_parquet(PC / f"posts_{who}.parquet")
    return p.sort_values("created").reset_index(drop=True)


def count_pit(p: pd.DataFrame, ws, t) -> int:
    """Posts created in [ws, t) that the tracker had imported by t (what a trader could see at t)."""
    return int(((p.created >= ws) & (p.created < t) & (p.imported <= t)).sum())


def count_final(p: pd.DataFrame, ws, we) -> int:
    return int(((p.created >= ws) & (p.created < we)).sum())


def nb_bracket_probs(n_obs: int, mu: float, k: float, brackets: list[tuple[float, float]]) -> np.ndarray:
    """P(final in [lo,hi]) when remaining ~ NegBin(mean mu, dispersion k: var = mu + mu^2/k)."""
    out = []
    mu = max(mu, 1e-6)
    p = k / (k + mu)
    for lo, hi in brackets:
        a = lo - n_obs  # remaining needed
        b = hi - n_obs
        if b < 0:
            out.append(0.0)
            continue
        cdf_b = 1.0 if np.isinf(b) else stats.nbinom.cdf(b, k, p)
        cdf_a = stats.nbinom.cdf(a - 1, k, p) if a > 0 else 0.0
        out.append(max(0.0, cdf_b - cdf_a))
    out = np.array(out)
    s = out.sum()
    return out / s if s > 0 else out


def poly_fee(p, rate=0.01):
    return rate * p * (1 - p)


def kalshi_taker_fee(p, contracts=100):
    return np.ceil(0.07 * contracts * p * (1 - p) * 100 - 1e-9) / 100 / contracts
