"""Daily Polymarket sports archiver.

Polymarket's Data API only guarantees 1-minute price history for >= 7 days, so this job runs daily and:
  1. snapshots metadata (rules text, outcomes, volume, liquidity-reward params, fees) for every sports
     market whose event ends within [now - LOOKBACK, now + 1 day);
  2. pulls 1-minute price history for the first outcome token of every market above --min-volume,
     incrementally from the last stored timestamp (state in data/polymarket/state.parquet).

    .venv/Scripts/python scripts/polymarket_daily.py               # normal daily run
    .venv/Scripts/python scripts/polymarket_daily.py --min-volume 500 --lookback-days 8
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pmlab import DATA, single_instance  # noqa: E402
from pmlab.polymarket import Polymarket  # noqa: E402
from pmlab.store import PartWriter, px  # noqa: E402

OUT = DATA / "polymarket"
STATE = OUT / "state.parquet"
log = logging.getLogger("polymarket_daily")

PRICE_SCHEMA = pa.schema([
    ("token", pa.string()),
    ("ts", pa.int64()),        # epoch seconds
    ("price", pa.int16()),     # 1/10000 $
    ("res", pa.int16()),       # resolution_seconds (60 normally; 0 = terminal/settlement point)
])

MARKET_FIELDS = ["id", "conditionId", "question", "slug", "sportsMarketType", "gameStartTime", "startDate",
                 "endDate", "closedTime", "createdAt", "active", "closed", "outcomes", "outcomePrices",
                 "clobTokenIds", "volumeNum", "volumeClob", "negRisk", "umaResolutionStatus", "resolutionSource",
                 "description", "orderPriceMinTickSize", "orderMinSize", "rewardsMinSize", "rewardsMaxSpread",
                 "holdingRewardsEnabled", "feesEnabled", "feeType", "feeSchedule", "makerBaseFee", "takerBaseFee",
                 "clearBookOnStart", "bestBid", "bestAsk", "spread", "lastTradePrice", "automaticallyResolved"]
EVENT_FIELDS = ["id", "slug", "title", "startDate", "endDate", "seriesSlug"]


def ts(s: str | None) -> int | None:
    if not s:
        return None
    s = s.replace("Z", "+00:00").replace(" ", "T")
    if s.endswith("+00"):
        s += ":00"
    try:
        return int(datetime.fromisoformat(s).timestamp())
    except ValueError:
        return None


def load_state() -> dict[str, dict]:
    if not STATE.exists():
        return {}
    t = pq.read_table(STATE).to_pylist()
    return {r["token"]: r for r in t}


def save_state(state: dict[str, dict]) -> None:
    rows = list(state.values())
    tmp = STATE.with_suffix(".tmp")
    pq.write_table(pa.Table.from_pylist(rows, schema=pa.schema([("token", pa.string()), ("last_ts", pa.int64()),
                                                                 ("complete", pa.bool_())])),
                   tmp, compression="zstd")
    tmp.replace(STATE)


def main():
    _lock = single_instance("polymarket_daily")  # noqa: F841
    ap = argparse.ArgumentParser()
    ap.add_argument("--lookback-days", type=float, default=8)
    ap.add_argument("--min-volume", type=float, default=1000)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--rate", type=float, default=15)
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(OUT / "daily.log")])
    pm = Polymarket(rate=args.rate)
    now = datetime.now(timezone.utc)
    run_date = now.strftime("%Y-%m-%d")
    t0 = time.time()

    # 1. metadata snapshot -------------------------------------------------------------
    rows, seen = [], set()
    for e in pm.events_ending_between(now - timedelta(days=args.lookback_days), now + timedelta(days=1)):
        for m in e.get("markets") or []:
            if m.get("id") in seen:
                continue
            seen.add(m.get("id"))
            r = {f: (None if m.get(f) is None else (m[f] if isinstance(m[f], str) else json.dumps(m[f])))
                 for f in MARKET_FIELDS}
            for f in EVENT_FIELDS:
                r["event_" + f] = None if e.get(f) is None else str(e.get(f))
            r["event_tags"] = json.dumps([t.get("slug") for t in e.get("tags") or []])
            r["snapshot_ts"] = int(now.timestamp())
            rows.append(r)
    mdir = OUT / "markets"
    mdir.mkdir(exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows), mdir / f"date={run_date}.parquet",
                   compression="zstd", compression_level=9)
    log.info("metadata: %d markets snapshotted in %.0fs", len(rows), time.time() - t0)

    # 2. 1-minute price history ---------------------------------------------------------
    state = load_state()
    floor = int((now - timedelta(days=args.lookback_days)).timestamp())
    tasks = []
    for r in rows:
        try:
            vol = float(r["volumeNum"] or 0)
            tokens = json.loads(r["clobTokenIds"] or "[]")
            tokens = json.loads(tokens) if isinstance(tokens, str) else tokens
        except (ValueError, TypeError):
            continue
        if vol < args.min_volume or not tokens:
            continue
        tok = tokens[0]
        st = state.get(tok)
        if st and st["complete"]:
            continue
        start = max(floor, (st["last_ts"] + 1) if st else 0, ts(r["createdAt"]) or 0)
        tasks.append((tok, start, r["closed"] == "true" or r["closed"] is True))
    log.info("prices: %d tokens to fetch (min volume $%.0f)", len(tasks), args.min_volume)

    writer = PartWriter(OUT / "prices_1m" / f"date={run_date}", PRICE_SCHEMA, delta_cols=("ts",), key_col="token")
    n_pts = 0

    def fetch(tok, start, closed):
        return tok, closed, pm.price_history(tok, start=start, bucket_seconds=60)

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(fetch, *t) for t in tasks]
        for i, f in enumerate(as_completed(futs), 1):
            try:
                tok, closed, pts = f.result()
            except Exception as e:  # noqa: BLE001
                log.error("price history failed: %s", e)
                continue
            if pts:
                writer.add(tok, {"token": [tok] * len(pts), "ts": [p["timestamp"] for p in pts],
                                 "price": [px(p["price"]) for p in pts],
                                 "res": [p.get("resolution_seconds") or 0 for p in pts]})
                n_pts += len(pts)
                last = max(p["timestamp"] for p in pts)
                settled = closed and any((p.get("resolution_seconds") == 0) for p in pts)
                prev = state.get(tok, {}).get("last_ts") or 0
                state[tok] = {"token": tok, "last_ts": max(last, prev), "complete": settled}
            if i % 500 == 0:
                log.info("prices: %d/%d tokens, %d points, %.0fs", i, len(tasks), n_pts, time.time() - t0)
    writer.flush()
    save_state(state)
    log.info("done: %d tokens, %d points, %.0fs total", len(tasks), n_pts, time.time() - t0)


if __name__ == "__main__":
    main()
