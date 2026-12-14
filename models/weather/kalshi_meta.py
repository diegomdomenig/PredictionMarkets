"""Download Kalshi market metadata (incl. settled `expiration_value`) for weather series.

Writes data/weather/kalshi/markets/<SERIES>.parquet (historical tier + live tier, deduplicated).

    .venv/Scripts/python models/weather/kalshi_meta.py                # all daily/hourly temperature series
    .venv/Scripts/python models/weather/kalshi_meta.py KXHIGHNY KXHIGHCHI
    .venv/Scripts/python models/weather/kalshi_meta.py --pattern RAIN   # any series whose ticker contains RAIN

Public endpoints only (auth=False), rate <= 4 req/s.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pmlab import DATA  # noqa: E402
from pmlab.kalshi import Kalshi  # noqa: E402

OUT = DATA / "weather" / "kalshi" / "markets"
FIELDS = ["ticker", "event_ticker", "title", "yes_sub_title", "strike_type", "floor_strike", "cap_strike",
          "status", "result", "expiration_value", "open_time", "close_time", "expected_expiration_time",
          "settlement_ts", "occurrence_datetime", "volume_fp", "open_interest_fp", "last_price_dollars",
          "settlement_value_dollars", "rules_primary", "created_time"]


def series_list(pattern: str | None) -> list[str]:
    s = json.load(open(DATA / "weather" / "series_climate.json"))
    if pattern:
        return sorted(x["ticker"] for x in s if pattern in x["ticker"])
    keep = []
    for x in s:
        t = x["ticker"]
        if x["frequency"] in ("daily", "hourly") and ("HIGH" in t or "LOW" in t or "TEMP" in t):
            keep.append(t)
    return sorted(keep)


def fetch(k: Kalshi, series: str) -> pd.DataFrame:
    rows = {}
    for hist in (True, False):
        params = {} if hist else {"status": "settled"}
        for m in k.markets(series, historical=hist, **params):
            m["_hist"] = hist
            rows.setdefault(m["ticker"], m)
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame([{f: m.get(f) for f in FIELDS} | {"historical": m["_hist"]} for m in rows.values()])
    df["series"] = series
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("series", nargs="*")
    ap.add_argument("--pattern")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    k = Kalshi(rate=4, auth=False)
    for s in a.series or series_list(a.pattern):
        f = OUT / f"{s}.parquet"
        if f.exists() and not a.force:
            continue
        df = fetch(k, s)
        print(s, len(df), flush=True)
        if len(df):
            for c in df.columns:
                if df[c].dtype == object:
                    df[c] = df[c].map(lambda v: None if v is None else str(v))
            df.to_parquet(f, index=False)
        else:
            f.with_suffix(".empty").touch()


if __name__ == "__main__":
    main()
