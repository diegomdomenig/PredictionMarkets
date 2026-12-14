"""Download Trump's social posts from Roll Call Factbase (the settlement source of KXTRUTHSOCIAL / KXTRUTHSOCIALD).

    .venv/Scripts/python models/nowcast/truth_pull.py --since 2025-01-01      # backfill (about 1 req/s)
    .venv/Scripts/python models/nowcast/truth_pull.py --since 2026-12-01      # incremental top-up / forward logger

API: https://rollcall.com/api/factbase/social?person=trump&page=N (newest first, 50 per page, no key).
Writes data/nowcast/truth/factbase_posts.parquet (one row per post id; later pulls overwrite fields such as
deleted_flag), with first_seen_utc so a forward logger can measure Factbase ingestion lag.
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pmlab import DATA  # noqa: E402

API = "https://rollcall.com/api/factbase/social"
OUT = DATA / "nowcast" / "truth"
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (personal research)"


def get(page: int) -> dict:
    for i in range(6):
        try:
            r = S.get(API, params={"person": "trump", "page": page}, timeout=30)
            if r.status_code == 200:
                return r.json()
            print(f"HTTP {r.status_code} page {page}", flush=True)
        except requests.RequestException as e:
            print(f"{e} page {page}", flush=True)
        time.sleep(2 ** i)
    raise RuntimeError(f"page {page} failed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2025-01-01")
    ap.add_argument("--sleep", type=float, default=0.8)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    since = pd.Timestamp(a.since, tz="America/New_York")
    now = datetime.now(timezone.utc).isoformat()
    rows, page = [], 1
    while True:
        j = get(page)
        data = j.get("data") or []
        for x in data:
            soc = x.get("social") or {}
            rows.append({"id": x.get("id") or x.get("document_id"), "date": x.get("date"),
                         "platform": x.get("platform"), "deleted_flag": x.get("deleted_flag"),
                         "deleted_date": soc.get("deleted_date"), "media_type": x.get("media_type"),
                         "text": (x.get("text") or "")[:300], "in_reply_to": soc.get("in_reply_to_screen_name"),
                         "post_url": x.get("post_url"), "first_seen_utc": now})
        if not data:
            break
        oldest = pd.Timestamp(data[-1]["date"]).tz_convert("America/New_York")
        if page % 20 == 0:
            print(f"page {page}: oldest {oldest}", flush=True)
        if oldest < since:
            break
        page += 1
        time.sleep(a.sleep)
    new = pd.DataFrame(rows)
    path = OUT / "factbase_posts.parquet"
    if path.exists():
        old = pd.read_parquet(path)
        keep_first = old.set_index("id").first_seen_utc
        new["first_seen_utc"] = new.id.map(keep_first).fillna(new.first_seen_utc)
        new = pd.concat([old[~old.id.isin(new.id)], new], ignore_index=True)
    new = new.drop_duplicates("id", keep="last").sort_values("date")
    new.to_parquet(path)
    print(f"{len(new)} posts stored; {len(rows)} fetched this run")


if __name__ == "__main__":
    main()
