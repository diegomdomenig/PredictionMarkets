"""One-shot snapshot of Kalshi Liquidity Incentive Programs (LIP) + the order books of incentivised markets.

Run it on a schedule (suggested: every 30 min, or hourly) to build a panel of reward pools and resting depth;
history of either is not available from the API. Public endpoints only, no auth.

What it stores (one file per run, UTC timestamp in the name):
  data/structure/lip/programs_<ts>.parquet   every incentive program returned for --status (default active),
                                             period_reward converted from centi-cents to dollars
  data/structure/lip/books_<ts>.parquet      one row per (market, side, price level) of the book of the sampled
                                             incentivised markets (yes bids and no bids, in dollars / contracts)
  data/structure/lip/summary_<ts>.parquet    per market: reward per day, target size, best bid/ask, depth inside
                                             the LIP qualifying window, the size needed to own X% of the score

LIP scoring (CFTC filing 2026-10-14, effective 2026-10-28): each second a snapshot; per side the reference price
is the first bid level where cumulative size reaches target/5; bids qualify until cumulative size reaches target;
score = size * 0.5^(ticks below reference). Snapshot excluded if either side lacks target size.
`qual_score_<side>` below is the sum of those scores in the current book; a new order of S contracts at the
reference price would earn S / (S + qual_score) of that side's half of the pool (ignoring queue effects).

    .venv/Scripts/python models/structure/lip_snapshot.py                     # programs + up to 400 books
    .venv/Scripts/python models/structure/lip_snapshot.py --max-books 0        # programs only
    .venv/Scripts/python models/structure/lip_snapshot.py --status all         # include ended programs
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pmlab import DATA  # noqa: E402
from pmlab.kalshi import Kalshi  # noqa: E402

OUT = DATA / "structure" / "lip"


def programs(k: Kalshi, status: str) -> pd.DataFrame:
    rows, cursor = [], None
    while True:
        j = k.get("/incentive_programs", status=status, limit=1000, cursor=cursor) or {}
        items = j.get("incentive_programs") or []
        rows.extend(items)
        cursor = j.get("next_cursor") or j.get("cursor")
        if not cursor or not items:
            break
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["reward_usd"] = df.period_reward.astype(float) / 1e4          # centi-cents -> $
    df["target_size"] = df.target_size_fp.astype(float)
    st, en = pd.to_datetime(df.start_date, utc=True, format="ISO8601"), pd.to_datetime(df.end_date, utc=True, format="ISO8601")
    df["days"] = (en - st).dt.total_seconds() / 86400
    df["reward_per_day"] = df.reward_usd / df.days.clip(lower=1 / 24)
    return df


def parse_book(tk: str, j: dict) -> pd.DataFrame:
    ob = (j or {}).get("orderbook_fp") or (j or {}).get("orderbook") or {}
    rows = []
    for side, key in (("yes", "yes_dollars"), ("no", "no_dollars")):
        for lvl in ob.get(key) or []:
            rows.append((tk, side, float(lvl[0]), float(lvl[1])))
    return pd.DataFrame(rows, columns=["ticker", "side", "price", "size"])


def lip_side(levels: pd.DataFrame, target: float, tick: float = 0.01, df_: float = 0.5) -> dict:
    """Score of the existing book on one side (bids sorted best first)."""
    lv = levels.sort_values("price", ascending=False)
    if lv.empty:
        return dict(best=np.nan, depth=0.0, ref=np.nan, qual=0.0, ok=False)
    cum = lv["size"].cumsum().values
    ref_i = int(np.searchsorted(cum, target / 5))
    ok = cum[-1] >= target
    ref = lv.price.values[min(ref_i, len(lv) - 1)]
    qual, acc = 0.0, 0.0
    for p, s in zip(lv.price.values, lv["size"].values):
        if acc >= target:
            break
        take = min(s, target - acc)
        n = max(0, round((ref - p) / tick))
        qual += take * df_ ** n
        acc += take
    return dict(best=lv.price.values[0], depth=cum[-1], ref=ref, qual=qual, ok=ok)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=float, default=2.0)
    ap.add_argument("--status", default="active")
    ap.add_argument("--max-books", type=int, default=400, help="order books to fetch (0 = none)")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    k = Kalshi(rate=args.rate, auth=False)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%MZ")
    p = programs(k, args.status)
    p["snap_ts"] = ts
    p.to_parquet(OUT / f"programs_{ts}.parquet")
    print(f"{len(p)} programs, {p.series_ticker.nunique() if len(p) else 0} series, "
          f"${p.reward_per_day.sum() if len(p) else 0:,.0f}/day in total", flush=True)
    if args.max_books <= 0 or p.empty:
        return
    act = p[p.incentive_type == "liquidity"].copy()
    act = act[pd.to_datetime(act.end_date, utc=True, format="ISO8601") > pd.Timestamp.now(tz="UTC")]
    # sample: the best-paid market of every event first, then the rest by reward per day
    act = act.sort_values("reward_per_day", ascending=False)
    first = act.drop_duplicates("event_ticker")
    rest = act[~act.index.isin(first.index)]
    pick = pd.concat([first, rest]).drop_duplicates("market_ticker").head(args.max_books)
    books, summ = [], []
    t0 = time.time()
    for r in pick.itertuples():
        j = k.get(f"/markets/{r.market_ticker}/orderbook", depth=0)
        b = parse_book(r.market_ticker, j)
        books.append(b)
        y, n = lip_side(b[b.side == "yes"], r.target_size), lip_side(b[b.side == "no"], r.target_size)
        summ.append(dict(market_ticker=r.market_ticker, series_ticker=r.series_ticker, event_ticker=r.event_ticker,
                         reward_per_day=r.reward_per_day, reward_usd=r.reward_usd, days=r.days,
                         target_size=r.target_size, yes_bid=y["best"], yes_ask=1 - n["best"] if n["best"] == n["best"] else np.nan,
                         depth_yes=y["depth"], depth_no=n["depth"], ref_yes=y["ref"], ref_no=n["ref"],
                         qual_score_yes=y["qual"], qual_score_no=n["qual"], target_met=y["ok"] and n["ok"],
                         snap_ts=ts))
    bk = pd.concat(books, ignore_index=True) if books else pd.DataFrame()
    bk["snap_ts"] = ts
    bk.to_parquet(OUT / f"books_{ts}.parquet")
    s = pd.DataFrame(summ)
    s["spread"] = s.yes_ask - s.yes_bid
    # $/day that one side-target-sized order at the reference price would earn if the book stayed like this
    for side in ("yes", "no"):
        s[f"usd_day_target_{side}"] = 0.5 * s.reward_per_day * s.target_size / (s.target_size + s[f"qual_score_{side}"])
    s.to_parquet(OUT / f"summary_{ts}.parquet")
    print(f"{len(s)} books in {time.time() - t0:.0f}s; median spread {s.spread.median():.3f}; "
          f"target met on both sides: {s.target_met.mean():.0%}", flush=True)


if __name__ == "__main__":
    main()
