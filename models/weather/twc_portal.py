"""Scrape The Weather Company's public Kalshi climate portal (weather.com/kalshi), the settlement source
of Kalshi daily temperature markets since 2026-08-14.

The portal's own page calls two JSON endpoints (found in its JS bundle):
  /kalshi/api/climate/primary?date=YYYY-MM-DD                 -> all ~69 stations, current value + status
  /kalshi/api/climate/primary/history?icao=KNYC&date=...      -> versions, timeline (preliminary -> official), raw CLI texts

    .venv/Scripts/python models/weather/twc_portal.py history --since 2026-08-14 --every 3
    .venv/Scripts/python models/weather/twc_portal.py snapshot            # one snapshot of today's/yesterday's board

history -> data/weather/twc/history.parquet (one row per station-date-timeline item) + raw json in twc/raw/
snapshot can be run on a schedule (e.g. every 10 min from 15:00 to 23:00 local) to log when preliminary
values appear; see the report for the logging plan.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import WD  # noqa: E402

BASE = "https://weather.com/kalshi/api/climate"
OUT = WD / "twc"
ICAOS = ["KNYC", "KMDW", "KMIA", "KAUS", "KLAX", "KDEN", "KPHL", "KATL", "KBOS", "KDFW", "KDCA", "KEWR", "KHOU",
         "KSAN", "KLAS", "KMSP", "KMSY", "KOKC", "KPHX", "KSAT", "KSDF", "KSEA", "KSFO", "KTTN", "KLGA"]
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (research)"


def get(url, params):
    for i in range(5):
        try:
            r = S.get(url, params=params, timeout=30)
            if r.status_code == 200:
                time.sleep(1.0)
                return r.json()
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(5 * (i + 1))
    return None


def history(since: str, every: int, until: str | None = None):
    raw = OUT / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    dates = pd.date_range(since, until or (pd.Timestamp.utcnow().normalize() - pd.Timedelta(days=1)).tz_localize(None))
    dates = [d for d in dates if d.toordinal() % every == 0]
    for d in dates:
        for icao in ICAOS:
            f = raw / f"{icao}_{d:%Y-%m-%d}.json"
            if f.exists():
                continue
            j = get(BASE + "/primary/history", {"icao": icao, "date": f"{d:%Y-%m-%d}"})
            if j is not None:
                f.write_text(json.dumps(j))
    rows = []
    for f in raw.glob("K*_*.json"):
        j = json.loads(f.read_text())
        icao, date = f.stem.split("_")
        cur = next((v for v in j.get("versions", []) if v.get("current")), {})
        for t in j.get("timeline", []):
            v = t.get("values") or {}
            rows.append({"icao": icao, "date": date, "kind": t.get("kind"), "at": t.get("at"), "status": t.get("status"),
                         "high": v.get("highTemp"), "low": v.get("lowTemp"), "after_final": t.get("afterFinal"),
                         "differs": json.dumps(t.get("reportDiffers")), "final_high": (cur.get("values") or {}).get("highTemp"),
                         "final_low": (cur.get("values") or {}).get("lowTemp"), "src_high": (cur.get("source") or {}).get("highTemp"),
                         "n_reports": len(j.get("reports", [])),
                         "coverage": json.dumps([r.get("coverage") for r in j.get("reports", [])])})
    df = pd.DataFrame(rows)
    df.to_parquet(OUT / "history.parquet", index=False)
    print("rows", len(df), "station-days", df.groupby(["icao", "date"]).ngroups)


def snapshot():
    (OUT / "snapshots").mkdir(parents=True, exist_ok=True)
    now = pd.Timestamp.utcnow()
    for d in (now.normalize() - pd.Timedelta(days=1), now.normalize()):
        j = get(BASE + "/primary", {"date": f"{d:%Y-%m-%d}"})
        if j:
            (OUT / "snapshots" / f"primary_{d:%Y-%m-%d}_{now:%Y%m%dT%H%M%S}.json").write_text(json.dumps(j))
            print("saved", d.date(), j.get("preliminaryReports"), "preliminary,", j.get("officialReports"), "official")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["history", "snapshot"])
    ap.add_argument("--since", default="2026-08-14")
    ap.add_argument("--until")
    ap.add_argument("--every", type=int, default=3)
    a = ap.parse_args()
    history(a.since, a.every, a.until) if a.what == "history" else snapshot()
