"""Catalog Kalshi mention markets: metadata of every settled market in the 'Mentions' category (plus series
with MENTION in the ticker). Writes data/kalshi/mentions/markets.parquet and series.parquet.

    .venv/Scripts/python scripts/kalshi_mentions.py
"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pmlab import DATA  # noqa: E402
from pmlab.kalshi import Kalshi  # noqa: E402

OUT = DATA / "kalshi" / "mentions"
FIELDS = ["ticker", "event_ticker", "title", "yes_sub_title", "status", "result", "open_time", "close_time",
          "expected_expiration_time", "volume_fp", "open_interest_fp", "last_price_dollars", "rules_primary",
          "rules_secondary"]


def fetch(k: Kalshi, series: str) -> list[dict]:
    rows = {}
    for hist in (True, False):
        params = {} if hist else {"status": "settled"}
        try:
            for m in k.markets(series, historical=hist, **params):
                rows[m["ticker"]] = {**{f: m.get(f) for f in FIELDS}, "series": series, "historical": hist}
        except Exception as e:  # noqa: BLE001
            print(f"{series} ({'hist' if hist else 'live'}): {e}", flush=True)
    return list(rows.values())


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    k = Kalshi(rate=8)
    s = pd.DataFrame(k.get("/series")["series"])
    s = s[(s.category == "Mentions") | s.ticker.str.upper().str.contains("MENTION")]
    s[["ticker", "title", "category", "frequency"]].to_parquet(OUT / "series.parquet")
    print(f"{len(s)} series", flush=True)
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(lambda t: fetch(k, t), s.ticker))
    m = pd.DataFrame([r for rr in res for r in rr])
    m["volume"] = pd.to_numeric(m.volume_fp, errors="coerce")
    m.to_parquet(OUT / "markets.parquet")
    print(f"{len(m)} settled markets in {m.event_ticker.nunique()} events")


if __name__ == "__main__":
    main()
