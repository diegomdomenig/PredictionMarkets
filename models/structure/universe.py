"""Cross-category market universe for the horizon / maker-structure deep dive.

Step 1 (done once, ~1 request): all series with category, fee_type, fee_multiplier and lifetime volume
  -> data/structure/series.parquet   (written by `--series-only` or automatically)
Step 2: settled markets of the selected series (historical tier + live settled), compact metadata
  -> data/structure/markets/<series>.parquet  (resumable: series already on disk are skipped)

Selection: every non-sports series with lifetime volume >= 50k contracts, plus sports futures
(annual / one_off / weekly / monthly frequency) with volume >= 1M. MVE combo series are excluded.
High-frequency series (15-min, hourly, daily) are capped at 3 pages per tier (the most recent ~3,000
markets), other series at 30 pages; truncation is recorded.

    .venv/Scripts/python models/structure/universe.py            # rate 4 req/s
    .venv/Scripts/python models/structure/universe.py --rate 3
"""
from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pmlab import DATA, single_instance  # noqa: E402
from pmlab.kalshi import Kalshi  # noqa: E402

OUT = DATA / "structure"
FIELDS = ["ticker", "event_ticker", "market_type", "strike_type", "floor_strike", "cap_strike", "yes_sub_title",
          "title", "created_time", "open_time", "close_time", "expected_expiration_time", "settlement_ts",
          "result", "volume_fp", "open_interest_fp", "last_price_dollars", "can_close_early", "status",
          "latest_expiration_time", "early_close_condition"]
HF = {"fifteen_min", "hourly", "daily"}


def fetch_series_list(k: Kalshi) -> pd.DataFrame:
    s = k.get("/series", include_volume="true")["series"]
    df = pd.DataFrame([dict(series=x["ticker"], title=x.get("title"), category=x.get("category"),
                            frequency=x.get("frequency"), fee_type=x.get("fee_type"),
                            fee_multiplier=x.get("fee_multiplier"), volume=float(x.get("volume_fp") or 0),
                            tags=",".join(x.get("tags") or [])) for x in s])
    df.to_parquet(OUT / "series.parquet")
    return df


def select(s: pd.DataFrame) -> pd.DataFrame:
    s = s[~s.series.str.startswith("KXMVE")]
    ns = s[(s.category != "Sports") & (s.volume >= 5e4)]
    sp = s[(s.category == "Sports") & s.frequency.isin(["annual", "one_off", "weekly", "monthly"]) & (s.volume >= 1e6)]
    sel = pd.concat([ns, sp]).sort_values("volume", ascending=False)
    # round-robin over categories (largest series first within each) so a partial run is balanced
    sel["rk"] = sel.groupby("category").cumcount()
    return sel.sort_values(["rk", "volume"], ascending=[True, False]).drop(columns="rk")


def pages(k: Kalshi, path: str, max_pages: int, **params):
    out, cursor, trunc = [], None, False
    for i in range(max_pages):
        j = k.get(path, cursor=cursor, limit=1000, **params)
        items = (j or {}).get("markets") or []
        out.extend(items)
        cursor = (j or {}).get("cursor")
        if not cursor or not items:
            break
    else:
        trunc = bool(cursor)
    return out, trunc


def one_series(k: Kalshi, row) -> str:
    f = OUT / "markets" / f"{row.series}.parquet"
    if f.exists():
        return f"{row.series}: cached"
    mp = 2 if row.frequency in HF else 30
    h, th = pages(k, "/historical/markets", mp, series_ticker=row.series)
    l, tl = pages(k, "/markets", mp, series_ticker=row.series, status="settled")
    seen, rows = set(), []
    for tier, items in (("hist", h), ("live", l)):
        for m in items:
            if m["ticker"] in seen or m.get("result") not in ("yes", "no"):
                continue
            seen.add(m["ticker"])
            r = {c: (None if m.get(c) is None else str(m.get(c))) for c in FIELDS}
            r["tier"] = tier
            rows.append(r)
    df = pd.DataFrame(rows, columns=FIELDS + ["tier"])
    df["series"] = row.series
    df["truncated"] = th or tl
    df.to_parquet(f)
    return f"{row.series}: {len(df)} markets{' (truncated)' if th or tl else ''}"


def main():
    _lock = single_instance("structure_universe")  # noqa: F841
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=float, default=4.0)
    ap.add_argument("--series-only", action="store_true")
    args = ap.parse_args()
    (OUT / "markets").mkdir(parents=True, exist_ok=True)
    k = Kalshi(rate=args.rate, auth=False)
    s = pd.read_parquet(OUT / "series.parquet") if (OUT / "series.parquet").exists() else fetch_series_list(k)
    if args.series_only:
        return
    sel = select(s)
    print(f"{len(sel)} series selected", flush=True)
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=2) as ex:
        for i, msg in enumerate(ex.map(lambda r: one_series(k, r), sel.itertuples())):
            if i % 50 == 0 or "truncated" in msg:
                print(f"[{i}/{len(sel)} {time.time() - t0:.0f}s] {msg}", flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
