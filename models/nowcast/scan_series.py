"""Systematic scan of Kalshi series for "partially-observed settlement" candidates.

    .venv/Scripts/python models/nowcast/scan_series.py            # fetch + summarise
    .venv/Scripts/python models/nowcast/scan_series.py --summary  # summarise cached data only

Step 1: GET /series (all ~18k series) -> data/nowcast/series_all.json.
Step 2: for every recurring series (daily/weekly/monthly/hourly) and every custom/one-off series whose settlement
        source or title looks like a public running number, fetch one page (<=1000) of recently settled markets
        (live tier) and record events, markets, total volume, last close time.
Output: data/nowcast/series_scan.csv (one row per series), sorted by volume.
Public endpoints only, rate 4 req/s.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pmlab import DATA  # noqa: E402
from pmlab.kalshi import Kalshi  # noqa: E402

OUT = DATA / "nowcast"
SKIP_SRC = re.compile(r"Weather Company|National Weather Service|NWS |Climatolog|CF Benchmarks|^Pyth|Synoptic", re.I)
WITH_CUSTOM = False  # custom-frequency series were skipped in the 2026-12-13 run (rate limits); flip to include
KEYWORD = re.compile(r"how many|number of|posts?|tweets?|average|count|times|index|views|streams|downloads|"
                     r"spend|traffic|score|approval|ballot|orders|nominat|units|passengers|cases|flights|"
                     r"transits|price of|gas|rental|share", re.I)


def fetch_series(k: Kalshi) -> list[dict]:
    p = OUT / "series_all.json"
    if p.exists():
        return json.loads(p.read_text())
    s = k.get("/series")["series"]
    p.write_text(json.dumps(s))
    return s


def candidates(series: list[dict]) -> list[dict]:
    out = []
    for x in series:
        srcs = " | ".join((so.get("name") or "") for so in (x.get("settlement_sources") or []))
        if srcs and all(SKIP_SRC.search(so.get("name") or "") for so in x["settlement_sources"]):
            continue
        rec = x["frequency"] in ("daily", "weekly", "monthly", "hourly")
        if rec or (WITH_CUSTOM and x["frequency"] in ("custom",) and KEYWORD.search(x.get("title") or "")):
            out.append({**x, "_src": srcs})
    return out


def scan(k: Kalshi, cands: list[dict]) -> pd.DataFrame:
    rows = []
    cache = OUT / "series_scan_raw.jsonl"
    done = set()
    if cache.exists():
        for line in cache.read_text().splitlines():
            r = json.loads(line)
            rows.append(r)
            done.add(r["ticker"])
    with cache.open("a") as fh:
        for i, x in enumerate(cands):
            if x["ticker"] in done:
                continue
            j = k.get("/markets", series_ticker=x["ticker"], status="settled", limit=1000) or {}
            ms = j.get("markets") or []
            vol = sum(float(m.get("volume_fp") or 0) for m in ms)
            ev = {m["event_ticker"] for m in ms}
            r = {"ticker": x["ticker"], "title": x.get("title"), "category": x.get("category"),
                 "frequency": x["frequency"], "fee_type": x.get("fee_type"), "fee_mult": x.get("fee_multiplier"),
                 "source": x["_src"][:120], "n_markets": len(ms), "n_events": len(ev), "volume": vol,
                 "first_close": min((m["close_time"] for m in ms), default=None),
                 "last_close": max((m["close_time"] for m in ms), default=None),
                 "page_full": bool(j.get("cursor"))}
            fh.write(json.dumps(r) + "\n")
            rows.append(r)
            if i % 100 == 0:
                print(f"{i}/{len(cands)}", flush=True)
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    k = Kalshi(rate=2)
    s = fetch_series(k)
    c = candidates(s)
    print(f"{len(s)} series, {len(c)} candidates")
    if a.summary:
        df = pd.DataFrame([json.loads(x) for x in (OUT / "series_scan_raw.jsonl").read_text().splitlines()])
    else:
        df = scan(k, c)
    df["vol_per_event"] = df.volume / df.n_events.clip(lower=1)
    df = df.sort_values("volume", ascending=False)
    df.to_csv(OUT / "series_scan.csv", index=False)
    pd.set_option("display.width", 250, "display.max_colwidth", 60, "display.max_rows", 200)
    print(df[df.volume > 0].head(150)[["ticker", "title", "frequency", "source", "n_events", "volume",
                                       "vol_per_event", "last_close"]].to_string())


if __name__ == "__main__":
    main()
