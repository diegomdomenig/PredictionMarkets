"""Download the history of Kalshi incentive programs (all statuses), newest first, until --since or --max-pages.

    .venv/Scripts/python models/structure/lip_history.py --since 2026-06-01 --max-pages 400
Output: data/structure/lip/history.parquet (period_reward converted from centi-cents to $)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pmlab import DATA  # noqa: E402
from pmlab.kalshi import Kalshi  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", default="all")
    ap.add_argument("--since", default="2026-06-01")
    ap.add_argument("--max-pages", type=int, default=400)
    ap.add_argument("--rate", type=float, default=1.5)
    args = ap.parse_args()
    k = Kalshi(rate=args.rate, auth=False)
    rows, cursor = [], None
    for i in range(args.max_pages):
        j = k.get("/incentive_programs", status=args.status, limit=1000, cursor=cursor) or {}
        items = j.get("incentive_programs") or []
        rows.extend(items)
        cursor = j.get("next_cursor")
        oldest = min((x["start_date"] for x in items), default="")
        if i % 10 == 0:
            print(f"page {i}: {len(rows)} programs, oldest start {oldest}", flush=True)
        if not cursor or not items or oldest < args.since:
            break
    df = pd.DataFrame(rows).drop_duplicates("id")
    df["reward_usd"] = df.period_reward.astype(float) / 1e4
    df["target_size"] = df.target_size_fp.astype(float)
    out = DATA / "structure" / "lip" / "history.parquet"
    df.to_parquet(out)
    print(f"{len(df)} programs, {df.series_ticker.nunique()} series, starts {df.start_date.min()} .. {df.start_date.max()}")


if __name__ == "__main__":
    main()
