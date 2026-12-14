"""Daily logger for the Carbon Arc public Prisms feed (settlement source of Kalshi's sector KPI markets).

    .venv/Scripts/python models/nowcast/carbonarc_logger.py           # one snapshot (idempotent per refresh)
    .venv/Scripts/python models/nowcast/carbonarc_logger.py --parse   # rebuild the long table from all snapshots

What it does
- GET https://api.carbonarc.co/v2/public-prisms (one ~700 KB unauthenticated request).
- Saves the raw JSON gzipped under data/nowcast/carbonarc/snapshots/<last_refreshed>_<fetch-utc>.json.gz, skipping the
  write when the feed's x-data-version / last_refreshed_at has not changed since the last saved snapshot.
- Appends a long table data/nowcast/carbonarc/mtd_long.parquet with one row per (snapshot, prism, entity, date)
  for the month-to-date yoy path, plus hist_yoy per completed month (first-print detection) and the day_counter
  (days_counted, counted_through, month_locks_at).

Schedule it needs: once a day at about 09:00 ET (the feed refreshes around 01:00-07:00 UTC), plus optionally a second
run at 18:00 ET to catch late refreshes. Wayback snapshots (2026-09-03 .. 2026-11-05) are parsed with --parse too
if they sit in data/nowcast/carbonarc/raw/.

TERMS OF USE: the feed carries Carbon Arc's TOU, which restricts automated access "for commercial purposes" and
allows use only for "non-commercial research or informational purposes in an individual capacity". One request a
day for research is the use this script is written for; read the TOU (in the JSON) before trading on it.
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from pmlab import DATA  # noqa: E402

URL = "https://api.carbonarc.co/v2/public-prisms"
OUT = DATA / "nowcast" / "carbonarc"
OUTW = Path(__file__).resolve().parents[2] / "out" / "nc" / "carbonarc"
OUTW.mkdir(parents=True, exist_ok=True)
SNAP = OUT / "snapshots"


def fetch() -> Path | None:
    SNAP.mkdir(parents=True, exist_ok=True)
    r = requests.get(URL, timeout=60, headers={"User-Agent": "Mozilla/5.0 (personal research)"})
    r.raise_for_status()
    j = r.json()
    refreshed = max((p.get("last_refreshed_at") or "") for p in j["prisms"])
    version = r.headers.get("x-data-version", "")
    tag = (refreshed[:19].replace(":", "").replace("-", "") or "na") + "_" + version.replace(".", "")
    if any(p.name.startswith(tag) for p in SNAP.glob("*.json.gz")):
        print(f"unchanged ({tag}); nothing saved")
        return None
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = SNAP / f"{tag}_{now}.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        json.dump(j, fh)
    print(f"saved {path.name}: {len(j['prisms'])} prisms, {sum(len(p['entities']) for p in j['prisms'])} entities")
    return path


def parse_one(j: dict, snap_name: str, fetched_utc: str) -> list[dict]:
    rows = []
    for p in j["prisms"]:
        dc = p.get("day_counter") or {}
        base = {"snapshot": snap_name, "fetched_utc": fetched_utc, "prism_id": p["prism_id"], "prism": p["title"],
                "category": p.get("category"), "insight": p.get("insight_label"),
                "last_refreshed_at": p.get("last_refreshed_at"), "data_through": p.get("data_through"),
                "lag_days": p.get("lag_days", dc.get("lag_days")), "days_counted": dc.get("days_counted"),
                "counted_through": dc.get("counted_through"), "month_locks_at": dc.get("month_locks_at"),
                "dc_month": dc.get("month")}
        for e in p["entities"]:
            eb = {**base, "entity": e["entity_name"], "entity_id": e.get("entity_id"),
                  "representation": e.get("entity_representation")}
            for x in e.get("mtd_yoy") or []:
                rows.append({**eb, "kind": "mtd_yoy", "date": x["date"], "value": x["value"]})
            for x in e.get("hist_yoy") or []:
                rows.append({**eb, "kind": "hist_yoy", "date": x["month"], "value": x["value"]})
    return rows


def parse_all() -> pd.DataFrame:
    rows = []
    for f in sorted(SNAP.glob("*.json.gz")):
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            rows += parse_one(json.load(fh), f.name, f.name.split("_")[-1].replace(".json.gz", ""))
    for f in sorted((OUT / "raw").glob("wayback_*.json")):
        ts = f.stem.split("_")[1]
        rows += parse_one(json.loads(f.read_text(encoding="utf-8")), f.name, ts[:8] + "T" + ts[8:] + "Z")
    df = pd.DataFrame(rows)
    df.to_parquet(OUTW / "mtd_long.parquet")
    print(f"mtd_long: {len(df)} rows from {df.snapshot.nunique()} snapshots")
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parse", action="store_true", help="only rebuild mtd_long.parquet")
    a = ap.parse_args()
    if not a.parse:
        fetch()
    parse_all()


if __name__ == "__main__":
    main()
