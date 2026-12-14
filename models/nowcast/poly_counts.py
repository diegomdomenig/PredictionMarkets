"""Polymarket post-count markets (Elon Musk # tweets, Trump # Truth Social posts) + xtracker post history.

    .venv/Scripts/python models/nowcast/poly_counts.py events      # gamma: all events/brackets of both series
    .venv/Scripts/python models/nowcast/poly_counts.py posts       # xtracker: full post history (both accounts)
    .venv/Scripts/python models/nowcast/poly_counts.py prices [--since 2025-11-01] [--bucket 300]   # only ~60 days kept at 300 s
    .venv/Scripts/python models/nowcast/poly_counts.py trades --who elon --since 2025-11-01     # full trade tape per event

Outputs in data/nowcast/polycounts/:
  events.parquet   one row per bracket market (event slug, window start/end, bracket lo/hi, yes token, outcome, fees)
  posts_<who>.parquet  xtracker posts (createdAt, importedAt) -- importedAt lets us rebuild the counter
                   point-in-time (a post is visible to the counter only after it is imported).
  prices.parquet   Polymarket price history (data-api v2 /prices-history, bucket seconds) for each Yes token,
                   from event creation to end. Resumable.
Public endpoints, no keys. Rate ~4 req/s.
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
from pmlab import DATA  # noqa: E402

OUT = DATA / "nowcast" / "polycounts"
GAMMA = "https://gamma-api.polymarket.com"
DATA_API = "https://data-api.polymarket.com"
XT = "https://xtracker.polymarket.com/api"
SERIES = {"elon": 10000, "trump": 11108}
HANDLES = {"elon": ("elonmusk", "X"), "trump": ("realDonaldTrump", "TRUTH_SOCIAL")}
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (personal research)", "Accept-Encoding": "gzip"})


def get(url, **params):
    for i in range(7):
        try:
            r = S.get(url, params=params, timeout=60)
            if r.status_code == 200:
                time.sleep(0.25)
                return r.json()
            print(f"HTTP {r.status_code} {url} {str(params)[:120]}", flush=True)
            if r.status_code == 404:
                return None
        except requests.RequestException as e:
            print(f"{e}", flush=True)
        time.sleep(2 ** i)
    raise RuntimeError(url)


def bracket(title: str) -> tuple[float, float]:
    t = title.replace(",", "").strip()
    if m := re.match(r"^<\s*(\d+)$", t):
        return 0, int(m[1]) - 1
    if m := re.match(r"^(\d+)\s*[-–]\s*(\d+)$", t):
        return int(m[1]), int(m[2])
    if m := re.match(r"^(\d+)\s*\+$", t) or re.match(r"^>\s*(\d+)$", t):
        return int(m[1]), float("inf")
    return float("nan"), float("nan")


def events():
    rows = []
    for who, sid in SERIES.items():
        for closed in ("true", "false"):
            off = 0
            while True:
                j = get(GAMMA + "/events", series_id=sid, closed=closed, limit=100, offset=off)
                if not j:
                    break
                for e in j:
                    desc = e.get("description") or ""
                    for m in e.get("markets") or []:
                        lo, hi = bracket(m.get("groupItemTitle") or "")
                        toks = json.loads(m.get("clobTokenIds") or "[]")
                        px = json.loads(m.get("outcomePrices") or "[]")
                        rows.append({"who": who, "event_id": e["id"], "slug": e["slug"], "title": e["title"],
                                     "ev_start": e.get("startDate"), "ev_end": e.get("endDate"),
                                     "created": e.get("creationDate") or e.get("createdAt"),
                                     "ev_volume": float(e.get("volume") or 0), "neg_risk": e.get("negRisk"),
                                     "market_id": m["id"], "bracket": m.get("groupItemTitle"), "lo": lo, "hi": hi,
                                     "yes_token": toks[0] if toks else None,
                                     "final_yes": float(px[0]) if px else None,
                                     "uma": m.get("umaResolutionStatus"), "volume": float(m.get("volumeNum") or 0),
                                     "fees_enabled": m.get("feesEnabled"), "fee_type": m.get("feeType"),
                                     "taker_base_fee": m.get("takerBaseFee"), "maker_base_fee": m.get("makerBaseFee"),
                                     "tick": m.get("orderPriceMinTickSize"), "closed": m.get("closed"),
                                     "desc_window": re.search(r"from (.+? ET) to (.+? ET)", desc)[0]
                                     if re.search(r"from (.+? ET) to (.+? ET)", desc) else None})
                off += len(j)
                if len(j) < 100:
                    break
    df = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT / "events.parquet")
    print(df.groupby("who").agg(events=("slug", "nunique"), markets=("market_id", "size"),
                                volume=("volume", "sum")))


def posts():
    OUT.mkdir(parents=True, exist_ok=True)
    for who, (h, plat) in HANDLES.items():
        j = get(f"{XT}/users/{h}/posts", platform=plat, startDate="2020-01-01", endDate="2030-01-01")
        d = pd.DataFrame(j["data"])
        d["created"] = pd.to_datetime(d.createdAt, utc=True, format="ISO8601")
        d["imported"] = pd.to_datetime(d.importedAt, utc=True, format="ISO8601")
        d = d[["id", "platformId", "created", "imported", "content"]]
        d["content"] = d.content.str[:200]
        d.to_parquet(OUT / f"posts_{who}.parquet")
        print(who, len(d), d.created.min(), d.created.max())


def prices(since: str, bucket: int):
    ev = pd.read_parquet(OUT / "events.parquet")
    ev = ev[(pd.to_datetime(ev.ev_end, utc=True) >= pd.Timestamp(since, tz="UTC")) & ev.yes_token.notna()]
    path = OUT / "prices.parquet"
    old = pd.read_parquet(path) if path.exists() else pd.DataFrame(columns=["token"])
    done = set(old.token.unique())
    parts = [old]
    todo = ev[~ev.yes_token.isin(done)]
    print(f"{len(todo)} tokens to fetch", flush=True)
    for i, r in enumerate(todo.itertuples()):
        start = int(pd.Timestamp(r.created).timestamp()) - 3600
        end = int(pd.Timestamp(r.ev_end).timestamp()) + 3600
        pts, t = [], start
        while t < end:
            t2 = min(end, t + 14 * 86400)
            cursor = None
            while True:
                j = get(DATA_API + "/v2/prices-history", token_id=r.yes_token, start=t, end=t2,
                        bucket_seconds=bucket, cursor=cursor) or {}
                pts += j.get("data") or []
                cursor = (j.get("pagination") or {}).get("next_cursor")
                if not cursor:
                    break
            t = t2
        d = pd.DataFrame(pts) if pts else pd.DataFrame({"timestamp": [], "price": []})
        d["token"] = r.yes_token
        parts.append(d[["token", "timestamp", "price"]] if len(d) else pd.DataFrame({"token": [r.yes_token]}))
        if (i + 1) % 100 == 0 or i == len(todo) - 1:
            pd.concat(parts, ignore_index=True).to_parquet(path)
            print(f"{i + 1}/{len(todo)}", flush=True)


def trades(since: str, who: str):
    """All trades of every event (data-api v2 /trades?event_id=, cursor pagination) -> trades/<event_id>.parquet.

    Kept columns: token_id, outcome (Yes/No), side (taker side), size, price, timestamp, slug, proxy_wallet.
    """
    ev = pd.read_parquet(OUT / "events.parquet")
    ev = ev[(pd.to_datetime(ev.ev_end, utc=True) >= pd.Timestamp(since, tz="UTC")) & (ev.who == who)]
    ev = ev[pd.to_datetime(ev.ev_end, utc=True) < pd.Timestamp.now(tz="UTC")]
    folder = OUT / "trades"
    folder.mkdir(parents=True, exist_ok=True)
    ids = ev.drop_duplicates("event_id").sort_values("ev_end", ascending=False).event_id.tolist()
    todo = [e for e in ids if not (folder / f"{e}.parquet").exists()]

    def one(eid):
        sess = requests.Session()
        sess.headers.update(S.headers)
        rows, cur = [], None
        while True:
            p = {"event_id": eid, "limit": 1000} if cur is None else {"event_id": eid, "cursor": cur}
            for i in range(7):
                try:
                    r = sess.get(DATA_API + "/v2/trades", params=p, timeout=60)
                    if r.status_code == 200:
                        j = r.json()
                        break
                    print(f"HTTP {r.status_code} {eid}", flush=True)
                except requests.RequestException as e:
                    print(e, flush=True)
                time.sleep(2 ** i)
            else:
                raise RuntimeError(eid)
            rows += j.get("data") or []
            cur = (j.get("pagination") or {}).get("next_cursor")
            if not cur:
                break
        d = pd.DataFrame(rows)
        if len(d):
            d = d[["token_id", "outcome", "side", "size", "price", "timestamp", "slug", "proxy_wallet"]]
            d["size"] = d["size"].astype("float32")
            d["price"] = d["price"].astype("float32")
        d.to_parquet(folder / f"{eid}.parquet")
        return eid, len(d)

    from concurrent.futures import ThreadPoolExecutor, as_completed
    with ThreadPoolExecutor(max_workers=4) as ex:
        for i, f in enumerate(as_completed([ex.submit(one, e) for e in todo])):
            try:
                eid, n = f.result()
                print(f"{i + 1}/{len(todo)} event {eid}: {n} trades", flush=True)
            except Exception as e:  # noqa: BLE001
                print(f"failed: {e}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["events", "posts", "prices", "trades"])
    ap.add_argument("--who", default="elon")
    ap.add_argument("--since", default="2025-11-01")
    ap.add_argument("--bucket", type=int, default=300)
    a = ap.parse_args()
    if a.what == "trades":
        trades(a.since, a.who)
        return
    {"events": events, "posts": posts}.get(a.what, lambda: prices(a.since, a.bucket))()


if __name__ == "__main__":
    main()
