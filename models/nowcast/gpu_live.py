"""Polymarket monthly-average GPU rental index ladders (Ornn OCPI H100/H200/B200): partially-known mean.

    .venv/Scripts/python models/nowcast/gpu_live.py [--month 2026-12]

- Ornn public API (free, trailing ~3 months daily): https://data.ornn.com/api/public-index/gpu/<GPU>/index-history
- Polymarket event "<gpu>-average-rental-price-in-<month>-<year>" (zero-fee markets), live best bid/ask from gamma.
Model: final mean = (sum of known days + remaining days x L) / N, with L = mean of the last 7 daily values; the
error of the remaining-days mean is calibrated on the history by the same rule (all start days, same horizon).
Also appends the Ornn history + ladder snapshot to data/nowcast/gpu/ (run daily as a logger: there is no
settled monthly-average event before December 2026, so the only test is forward).
"""
from __future__ import annotations

import argparse
import calendar
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pmlab import DATA  # noqa: E402

OUT = DATA / "nowcast" / "gpu"
GPUS = {"h100": "H100%20SXM", "h200": "H200", "b200": "B200"}
H = {"User-Agent": "Mozilla/5.0 (personal research)", "Accept-Encoding": "gzip"}


def ornn(g: str) -> pd.Series:
    j = requests.get(f"https://data.ornn.com/api/public-index/gpu/{GPUS[g]}/index-history", headers=H, timeout=30).json()
    s = pd.Series({pd.Timestamp(x["timestamp"]).tz_convert("America/New_York").date(): x["index_value"]
                   for x in j["data"]}).sort_index()
    s.index = pd.to_datetime(s.index)
    return s


def calib(s: pd.Series, remaining: int, look: int = 7) -> tuple[float, float]:
    """bias, sd of (mean of next `remaining` days - mean of last `look` days) over the history."""
    v = s.values
    errs = [v[i:i + remaining].mean() - v[i - look:i].mean() for i in range(look, len(v) - remaining + 1)]
    e = np.array(errs)
    return float(np.median(e)), float(1.4826 * np.median(np.abs(e - np.median(e))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--month", default=datetime.now(timezone.utc).strftime("%Y-%m"))
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    y, mth = map(int, a.month.split("-"))
    ndays = calendar.monthrange(y, mth)[1]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%MZ")
    rows = []
    for g in GPUS:
        s = ornn(g)
        s.to_csv(OUT / f"ornn_{g}_{stamp}.csv")
        known = s[(s.index.year == y) & (s.index.month == mth)]
        # a day is final once the next day's value is published -> the last value may still change
        rem = ndays - len(known)
        bias, sd = calib(s, max(rem, 1))
        L = s.iloc[-7:].mean()
        mean_hat = (known.sum() + rem * L) / ndays  # no trend term (historical drift kept only as a column)
        sd_mean = sd * rem / ndays
        slug = f"{g}-average-rental-price-in-{calendar.month_name[mth].lower()}-{y}"
        ev = requests.get("https://gamma-api.polymarket.com/events", params={"slug": slug}, headers=H, timeout=30).json()
        if not ev:
            print(g, "no event", slug)
            continue
        for m in ev[0]["markets"]:
            k = float(m["groupItemTitle"].replace("Above $", ""))
            # resolution rounds the mean to the cent: "above k" means rounded mean >= k + 0.01
            p = 1 - stats.norm.cdf((k + 0.005 - mean_hat) / max(sd_mean, 1e-4))
            rows.append({"gpu": g, "strike": k, "known_days": len(known), "known_mean": known.mean(),
                         "last7": L, "hist_drift": bias, "mean_hat": mean_hat, "sd_mean": sd_mean, "p_model": p,
                         "bid": float(m.get("bestBid") or np.nan), "ask": float(m.get("bestAsk") or np.nan),
                         "volume": float(m.get("volumeNum") or 0), "ts": stamp})
    df = pd.DataFrame(rows)
    df["edge_buy"] = df.p_model - df.ask
    df["edge_sell"] = df.bid - df.p_model
    path = OUT / "ladder_log.csv"
    df.to_csv(path, mode="a", header=not path.exists(), index=False)
    pd.set_option("display.width", 200)
    print(df.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
