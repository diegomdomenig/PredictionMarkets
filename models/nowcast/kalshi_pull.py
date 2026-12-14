"""Generic Kalshi puller for the nowcast deep dive: market metadata, trades and hourly/1-min candles.

    .venv/Scripts/python models/nowcast/kalshi_pull.py meta  --name carbonarc --series-file data/nowcast/carbonarc/series.json
    .venv/Scripts/python models/nowcast/kalshi_pull.py meta  --name truth --series KXTRUTHSOCIAL KXTRUTHSOCIALD
    .venv/Scripts/python models/nowcast/kalshi_pull.py prices --name truth [--period 60] [--min-volume 1] [--no-trades]
    .venv/Scripts/python models/nowcast/kalshi_pull.py evcandles --name politics --series KXTRUTHSOCIAL --days-before 8

meta   -> data/nowcast/<name>/markets.parquet (settled + open, live + historical tiers, incl. expiration_value,
          rules, strike fields).
prices -> data/nowcast/<name>/candles_<period>.parquet and trades.parquet for markets with volume >= min-volume.
          Resumable (skips tickers already stored). Unauthenticated, rate 4 req/s.
Prices are stored in dollars (float), counts in contracts.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from pmlab import DATA  # noqa: E402
from pmlab.kalshi import Kalshi, iso_to_ts  # noqa: E402
from kalshi_backfill import candle_rows, process_market, trade_rows  # noqa: E402

FIELDS = ["ticker", "event_ticker", "title", "subtitle", "yes_sub_title", "no_sub_title", "status", "result",
          "open_time", "close_time", "expected_expiration_time", "expiration_time", "settlement_ts",
          "expiration_value", "settlement_value_dollars", "volume_fp", "open_interest_fp", "liquidity_dollars",
          "yes_bid_dollars", "yes_ask_dollars", "last_price_dollars", "strike_type", "floor_strike", "cap_strike",
          "functional_strike", "custom_strike", "rules_primary", "rules_secondary", "can_close_early",
          "early_close_condition", "price_level_structure"]


def pull_meta(k: Kalshi, name: str, series: list[str]) -> pd.DataFrame:
    rows = []
    for i, s in enumerate(series):
        seen = set()
        for hist in (True, False):
            try:
                for m in k.markets(s, historical=hist):
                    if m["ticker"] in seen:
                        continue
                    seen.add(m["ticker"])
                    r = {f: (json.dumps(m.get(f)) if isinstance(m.get(f), (dict, list)) else m.get(f)) for f in FIELDS}
                    r["series"] = s
                    r["historical"] = hist
                    rows.append(r)
            except Exception as e:  # noqa: BLE001
                print(f"{s} hist={hist}: {e}", flush=True)
        if i % 20 == 0:
            print(f"meta {i}/{len(series)} {s} rows={len(rows)}", flush=True)
    df = pd.DataFrame(rows)
    out = DATA / "nowcast" / name
    out.mkdir(parents=True, exist_ok=True)
    for c in ("volume_fp", "open_interest_fp", "liquidity_dollars", "yes_bid_dollars", "yes_ask_dollars",
              "last_price_dollars", "settlement_value_dollars", "floor_strike", "cap_strike"):
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df.to_parquet(out / "markets.parquet")
    print(f"{name}: {len(df)} markets, {df.event_ticker.nunique()} events, volume {df.volume_fp.sum():,.0f}")
    return df


def pull_prices(k: Kalshi, name: str, period: int, min_volume: float, want_trades: bool, status: str | None):
    out = DATA / "nowcast" / name
    m = pd.read_parquet(out / "markets.parquet")
    m = m[m.volume_fp >= min_volume]
    if status:
        m = m[m.status.isin(status.split(","))]
    cutoff_ts = iso_to_ts(k.cutoff()["trades_created_ts"])
    cpath, tpath = out / f"candles_{period}.parquet", out / "trades.parquet"
    cold = pd.read_parquet(cpath) if cpath.exists() else pd.DataFrame()
    told = pd.read_parquet(tpath) if tpath.exists() else pd.DataFrame()
    done = set(cold.ticker.unique()) if len(cold) else set()
    cs, ts = [cold], [told]
    todo = [r for r in m.itertuples() if r.ticker not in done]
    print(f"{name}: {len(todo)} markets to fetch", flush=True)
    for i, r in enumerate(todo):
        d = {"ticker": r.ticker, "_historical": bool(r.historical), "open_time": r.open_time,
             "close_time": r.close_time}
        try:
            # process_market fetches 1-min candles; for hourly we call candles directly
            if period == 1:
                tk, trades, candles = process_market(k, r.series, d, cutoff_ts, want_trades, True)
            else:
                open_ts, close_ts = iso_to_ts(r.open_time), iso_to_ts(r.close_time) + 3600
                hist = bool(r.historical)
                candles = k.candles(r.series, r.ticker, open_ts, close_ts, historical=hist, period=period)
                if not hist and open_ts < cutoff_ts:
                    candles += k.candles(r.series, r.ticker, open_ts, cutoff_ts, historical=True, period=period)
                trades = None
                if want_trades:
                    trades = list(k.trades(r.ticker, historical=hist))
                    if not hist and open_ts < cutoff_ts:
                        trades += list(k.trades(r.ticker, historical=True))
                tk = r.ticker
        except Exception as e:  # noqa: BLE001
            print(f"{r.ticker}: {e}", flush=True)
            continue
        c = pd.DataFrame(candle_rows(tk, candles))
        if len(c) == 0:
            c = pd.DataFrame({"ticker": [tk]})  # placeholder so resume skips it
        cs.append(c)
        if trades is not None:
            ts.append(pd.DataFrame(trade_rows(tk, trades)))
        if (i + 1) % 200 == 0 or i == len(todo) - 1:
            pd.concat(cs, ignore_index=True).to_parquet(cpath)
            if want_trades:
                pd.concat(ts, ignore_index=True).to_parquet(tpath)
            print(f"{i + 1}/{len(todo)} saved", flush=True)


def event_candles(k: Kalshi, series: str, event: str, start_ts: int, end_ts: int, period: int = 60) -> pd.DataFrame:
    """All markets of one event in one go (GET /series/{s}/events/{e}/candlesticks); follows adjusted_end_ts
    when the server truncates. Returns long rows: ticker, ts (period end), bid/ask/price close, volume, oi."""
    rows, t = [], start_ts
    while t < end_ts:
        j = k.get(f"/series/{series}/events/{event}/candlesticks", start_ts=t, end_ts=end_ts,
                  period_interval=period)
        if not j:
            break
        for tk, cs in zip(j.get("market_tickers") or [], j.get("market_candlesticks") or []):
            r = candle_rows(tk, cs or [])
            rows.append(pd.DataFrame(r))
        adj = j.get("adjusted_end_ts")
        if not adj or adj >= end_ts - period * 60:
            break
        t = adj
    if not rows:
        return pd.DataFrame()
    d = pd.concat(rows, ignore_index=True)
    for c in [c for c in d.columns if c.startswith(("bid_", "ask_", "px_"))]:
        d[c] = d[c] / 10_000
    d["volume"] = d["volume"] / 100
    d["oi"] = d["oi"] / 100
    return d.drop_duplicates(["ticker", "ts"])


def pull_event_candles(k: Kalshi, name: str, series: list[str], days_before: float, period: int,
                       min_volume: float = 1):
    """Candles for whole events (event endpoint for live tier, per-market historical endpoint otherwise),
    window [close - days_before, close + 1h]. -> data/nowcast/<name>/evcandles_<period>.parquet (resumable)."""
    out = DATA / "nowcast" / name
    m = pd.read_parquet(out / "markets.parquet")
    m = m[m.series.isin(series) & m.status.isin(["finalized", "settled", "determined"])]
    cutoff = iso_to_ts(k.cutoff()["market_settled_ts"])
    path = out / f"evcandles_{period}.parquet"
    old = pd.read_parquet(path) if path.exists() else pd.DataFrame(columns=["ticker"])
    done = set(old.ticker)
    parts = [old]
    evs = m.groupby(["series", "event_ticker"]).agg(close=("close_time", "max"), vol=("volume_fp", "sum")).reset_index()
    evs = evs[evs.vol >= min_volume].sort_values("close", ascending=False)
    for i, r in enumerate(evs.itertuples()):
        g = m[m.event_ticker == r.event_ticker]
        if g[g.volume_fp > 0].ticker.isin(done).all():
            continue
        end = iso_to_ts(r.close) + 3600
        start = int(end - days_before * 86400)
        try:
            c = _one_event(k, r, g, start, end, period, cutoff)
        except RuntimeError as e:  # rate-limit give-up: skip the event, a rerun resumes it
            print(f"skip {r.event_ticker}: {e}", flush=True)
            continue
        if len(c):
            parts.append(c)
        pd.concat(parts, ignore_index=True).to_parquet(path)
        if (i + 1) % 10 == 0 or i == len(evs) - 1:
            print(f"{name}: {i + 1}/{len(evs)} events", flush=True)
    pd.concat(parts, ignore_index=True).to_parquet(path)


def _one_event(k, r, g, start, end, period, cutoff):
    """One event's candles: event endpoint (live tier) or one historical call per traded market."""
    if iso_to_ts(r.close) >= cutoff:
        return event_candles(k, r.series, r.event_ticker, start, end, period)
    cs = []
    for tk in g[g.volume_fp > 0].ticker:
        cs.append(pd.DataFrame(candle_rows(tk, k.candles(r.series, tk, start, end, historical=True,
                                                         period=period))))
    c = pd.concat(cs, ignore_index=True) if cs else pd.DataFrame()
    if len(c):
        for col in [x for x in c.columns if x.startswith(("bid_", "ask_", "px_"))]:
            c[col] = c[col] / 10_000
        c["volume"] = c["volume"] / 100
        c["oi"] = c["oi"] / 100
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["meta", "prices", "evcandles"])
    ap.add_argument("--days-before", type=float, default=8)
    ap.add_argument("--name", required=True)
    ap.add_argument("--series", nargs="*")
    ap.add_argument("--series-file")
    ap.add_argument("--period", type=int, default=60)
    ap.add_argument("--min-volume", type=float, default=1)
    ap.add_argument("--no-trades", dest="trades", action="store_false")
    ap.add_argument("--status", default=None, help="e.g. finalized,settled")
    ap.add_argument("--rate", type=float, default=4)
    a = ap.parse_args()
    k = Kalshi(rate=a.rate)
    if a.what == "meta":
        series = list(a.series or [])
        if a.series_file:
            series += [x["ticker"] for x in json.loads(Path(a.series_file).read_text())]
        pull_meta(k, a.name, series)
    elif a.what == "evcandles":
        pull_event_candles(k, a.name, a.series, a.days_before, a.period)
    else:
        pull_prices(k, a.name, a.period, a.min_volume, a.trades, a.status)


if __name__ == "__main__":
    main()
