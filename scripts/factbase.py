"""Roll Call Factbase (free): transcript index, speaker-labelled transcripts, and the White House calendar.

    .venv/Scripts/python scripts/factbase.py index                  # all index pages -> index.parquet
    .venv/Scripts/python scripts/factbase.py docs --since 2025-07-01 --types Speech Remarks Interview
    .venv/Scripts/python scripts/factbase.py calendar --months 2026-06 2026-12

Writes data/mentions/factbase/{index.parquet, docs/<document_id>.parquet, calendar.parquet}. Resumable; ~1
request per second.
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pmlab import DATA  # noqa: E402

OUT = DATA / "mentions" / "factbase"
API = "https://rollcall.com/api/factbase/transcripts"
CAL = "https://media-cdn.rollcall.com/rss/json/{person}/calendar-{month}-{year}.json"
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (research script)"


def get(url, **params):
    for i in range(5):
        try:
            r = S.get(url, params=params, timeout=30)
            if r.status_code == 200:
                time.sleep(0.8)
                return r.json()
            print(f"HTTP {r.status_code} {url} {params}", flush=True)
        except requests.RequestException as e:
            print(f"{e} {url}", flush=True)
        time.sleep(2 ** i)
    raise RuntimeError(f"failed: {url} {params}")


def index(person: str):
    rows, page = [], 1
    while True:
        j = get(API, person=person, sort="date", page=page)
        for x in j["data"]:
            rows.append({k: x.get(k) for k in ("date", "document_id", "slug", "record_type", "media_type", "type",
                                                "record_title", "place", "speaker_id", "version", "factbase_url")}
                        | {"word_count": (x.get("document") or {}).get("word_count")})
        if page >= j["meta"]["total_pages"]:
            break
        page += 1
        if page % 20 == 0:
            print(f"index page {page}/{j['meta']['total_pages']}", flush=True)
    df = pd.DataFrame(rows).drop_duplicates("document_id")
    df.to_parquet(OUT / f"index_{person}.parquet")
    print(f"{len(df)} records; types:\n{df.record_type.value_counts().to_string()}")


def docs(person: str, since: str, until: str | None, types: list[str]):
    idx = pd.read_parquet(OUT / f"index_{person}.parquet")
    idx = idx[(idx.date >= since) & (idx.media_type != "Text")]
    if until:
        idx = idx[idx.date <= until]
    if types:
        idx = idx[idx.record_type.isin(types)]
    d = OUT / "docs"
    d.mkdir(parents=True, exist_ok=True)
    todo = [r for r in idx.itertuples() if not (d / f"{r.document_id}.parquet").exists()]
    print(f"{len(idx)} records, {len(todo)} to fetch", flush=True)
    for i, r in enumerate(todo):
        try:
            j = get(API, person=person, slug=r.slug, speaker_flag=1)
        except RuntimeError as e:
            print(e, flush=True)
            continue
        seg = pd.DataFrame([{"sequence": int(s.get("sequence") or 0), "speaker": str(s.get("speaker") or ""),
                             "text": str(s.get("text") or ""),
                             "time_start": (m.group(1) if (m := re.search(r"time_start'?\"?:\s*'?\"?([0-9:]+)", str(s.get("video")))) else None)}
                            for s in j.get("data", [])], columns=["sequence", "speaker", "text", "time_start"])
        seg["document_id"], seg["date"], seg["record_type"], seg["slug"] = r.document_id, r.date, r.record_type, r.slug
        seg.to_parquet(d / f"{r.document_id}.parquet")
        if (i + 1) % 50 == 0:
            print(f"docs {i + 1}/{len(todo)}", flush=True)


def calendar(person: str, first: str, last: str):
    rows = []
    for p in pd.period_range(first, last, freq="M"):
        try:
            j = get(CAL.format(person=person, month=p.strftime("%B").lower(), year=p.year))
        except RuntimeError as e:
            print(e)
            continue
        rows += j["data"]
    df = pd.DataFrame(rows)
    df = df[[c for c in ("date", "time", "time_formatted", "type", "details", "location", "coverage", "url", "video_url")
             if c in df]]
    df.to_parquet(OUT / f"calendar_{person}.parquet")
    print(f"{len(df)} calendar rows")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["index", "docs", "calendar"])
    ap.add_argument("--person", default="trump")
    ap.add_argument("--since", default="2025-01-20")
    ap.add_argument("--until")
    ap.add_argument("--types", nargs="*", default=[])
    ap.add_argument("--months", nargs=2, default=["2025-01", "2026-12"])
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.cmd == "index":
        index(a.person)
    elif a.cmd == "docs":
        docs(a.person, a.since, a.until, a.types)
    else:
        calendar(a.person, *a.months)
