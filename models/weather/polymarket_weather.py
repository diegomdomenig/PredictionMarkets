"""Polymarket daily temperature markets (same airport stations as Kalshi in several US cities).

    .venv/Scripts/python models/weather/polymarket_weather.py --cities miami austin los-angeles denver --since 2026-01-01 --every 4

For each city/date: gamma event metadata (bracket bounds from groupItemTitle) and 10-minute price history per
bracket (Polymarket data API; "price" is the last/mid style series, no bid/ask).
Outputs data/weather/polymarket/markets.parquet and prices.parquet (appends; resumable by event slug).

Resolution definition differs from Kalshi: max of ROUTINE hourly METAR T-group temperatures on the local
CLOCK day (DST applied), deg C tenths -> deg F rounded half up. Kalshi: NWS CLI max (continuous ASOS, LST day).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import WD  # noqa: E402
from pmlab.polymarket import Polymarket  # noqa: E402

OUT = WD / "polymarket"
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december"]


def bounds(title: str):
    t = title.replace("°", "").replace("F", "").strip()
    if "below" in t:
        return -1e9, float(re.findall(r"-?\d+", t)[0])
    if "higher" in t or "above" in t:
        return float(re.findall(r"-?\d+", t)[0]), 1e9
    m = re.match(r"\s*(-?\d+)\s*-\s*(-?\d+)", t)
    return float(m.group(1)), float(m.group(2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cities", nargs="+", default=["miami", "austin", "los-angeles", "denver"])
    ap.add_argument("--kind", default="highest")
    ap.add_argument("--since", default="2026-01-01")
    ap.add_argument("--until", default="2026-12-12")
    ap.add_argument("--every", type=int, default=4)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    pm = Polymarket(rate=3)
    mf, pf = OUT / "markets.parquet", OUT / "prices.parquet"
    M = pd.read_parquet(mf) if mf.exists() else pd.DataFrame()
    P = pd.read_parquet(pf) if pf.exists() else pd.DataFrame()
    done = set(M.slug) if len(M) else set()
    newm, newp = [], []
    for d in pd.date_range(a.since, a.until):
        if d.toordinal() % a.every:
            continue
        for c in a.cities:
            slug = f"{a.kind}-temperature-in-{c}-on-{MONTHS[d.month-1]}-{d.day}-{d.year}"
            if slug in done:
                continue
            r = requests.get("https://gamma-api.polymarket.com/events", params={"slug": slug}, timeout=30).json()
            time.sleep(0.3)
            if not r:
                continue
            e = r[0]
            st = re.findall(r"\(([A-Z]{4})\)", e["markets"][0].get("description", ""))
            for m in e["markets"]:
                lo, hi = bounds(m.get("groupItemTitle") or m["question"])
                tok = json.loads(m["clobTokenIds"])[0]
                outcome = json.loads(m.get("outcomePrices") or "[null]")[0]
                newm.append({"slug": slug, "city": c, "date": d, "station": st[0] if st else None, "title": m.get("groupItemTitle"),
                             "lo": lo, "hi": hi, "token": tok, "final_yes": outcome, "volume": float(m.get("volume") or 0),
                             "created": e.get("creationDate"), "end": e.get("endDate")})
                start = int(pd.Timestamp(e.get("creationDate") or d - pd.Timedelta(days=3)).timestamp())
                h = pm.price_history(tok, start=start, end=int((d + pd.Timedelta(days=2)).timestamp()), bucket_seconds=600)
                for x in h:
                    newp.append({"token": tok, "ts": int(x["timestamp"]), "price": float(x["price"])})
        if newm and len(newm) > 300:
            M = pd.concat([M, pd.DataFrame(newm)], ignore_index=True); P = pd.concat([P, pd.DataFrame(newp)], ignore_index=True)
            M.to_parquet(mf, index=False); P.to_parquet(pf, index=False); newm, newp = [], []
            print(d.date(), "events", M.slug.nunique(), "price rows", len(P), flush=True)
    if newm:
        M = pd.concat([M, pd.DataFrame(newm)], ignore_index=True); P = pd.concat([P, pd.DataFrame(newp)], ignore_index=True)
        M.to_parquet(mf, index=False); P.to_parquet(pf, index=False)
    print("done events", M.slug.nunique() if len(M) else 0)


if __name__ == "__main__":
    main()
