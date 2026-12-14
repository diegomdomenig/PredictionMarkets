"""Ladder / bracket internal consistency on hourly candles (whole events from sample.py -> ladders.parquet).

Threshold ladders (strike_type greater / greater_or_equal): P(above k) must fall with k. Arbitrage when the bid of a
  higher strike exceeds the ask of a lower strike: buy YES(low) at ask, buy NO(high) at 1 - bid -> pays >= 1.
  ('less' ladders: the mirror.)
Bracket events (exactly one market settled YES and all markets 'between' / tails): buying every bracket at the ask
  pays exactly 1; selling every bracket (buying every NO) pays n - 1.
  Arbitrage if sum(asks) < 1 or sum(bids) > 1, after taker fees 0.07 p (1 - p) per leg.
All quotes are the close-of-hour bid/ask of the same hourly candle across the event's markets (requires every leg
to have a two-sided quote in that hour).

    .venv/Scripts/python models/structure/fetch.py --what candles --sample data/structure/ladders.parquet
    .venv/Scripts/python models/structure/ladders.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pmlab import DATA  # noqa: E402

OUT = DATA / "structure"
RES = ROOT / "analysis" / "output"
FEE = 0.07



def epoch_s(x) -> pd.Series:
    """Seconds since epoch for a datetime-like Series, whatever its resolution (ns / us / s)."""
    return pd.to_datetime(x, utc=True, format="ISO8601").dt.as_unit("s").astype("int64")

def main():
    pd.set_option("display.width", 220)
    lad = pd.read_parquet(OUT / "ladders.parquet")
    con = duckdb.connect()
    con.register("l", lad[["ticker"]])
    c = con.execute(f"""select c.ticker, c.ts, c.bid_c / 1e4 as bid, c.ask_c / 1e4 as ask
                        from read_parquet('{OUT.as_posix()}/candles60/*.parquet') c join l using (ticker)""").df()
    c = c.merge(lad[["ticker", "event_ticker", "series", "cat", "strike_type", "floor_strike", "cap_strike", "result",
                     "close_time"]], on="ticker")
    c = c[c.ts < epoch_s(c.close_time)]
    c["bid"], c["ask"] = c.bid.fillna(0.0), c.ask.fillna(1.0)   # empty side: bid 0 / ask 1
    c["two"] = (c.bid > 0) & (c.ask < 1) & (c.ask > c.bid)
    print(f"{lad.event_ticker.nunique()} events, {len(lad)} markets, {len(c):,} market-hours with candles")

    # ---- threshold ladders
    th = c[c.strike_type.isin(["greater", "greater_or_equal", "less", "less_or_equal"]) & c.two].copy()
    th["k"] = th.floor_strike.astype(float).fillna(th.cap_strike.astype(float))
    th["up"] = th.strike_type.str.startswith("greater")
    rows = []
    for (ev, ts), g in th.groupby(["event_ticker", "ts"]):
        if len(g) < 2 or g.up.nunique() > 1 or g.k.nunique() < len(g):
            continue          # mixed directions or repeated strikes (date ladders): not a strike ladder
        g = g.sort_values("k")
        if not g.up.iloc[0]:          # 'less' ladder: P(below k) rises with k -> reverse to a decreasing ladder
            g = g.iloc[::-1]
        b, a = g.bid.values, g.ask.values
        # best violation: max over i<j of bid_j - ask_i  (j = less likely, should be cheaper)
        cummin_ask = np.minimum.accumulate(a)
        gap = b[1:] - cummin_ask[:-1]
        j = int(np.argmax(gap))
        i = int(np.argmin(a[: j + 1]))
        gross = gap[j]
        fee = FEE * a[i] * (1 - a[i]) + FEE * (1 - b[j + 1]) * b[j + 1]
        rows.append((ev, g.series.iloc[0], g.cat.iloc[0], ts, len(g), gross, gross - fee))
    mono = pd.DataFrame(rows, columns=["event_ticker", "series", "cat", "ts", "legs", "gross", "net"])
    # ---- brackets
    ev_ok = lad.groupby("event_ticker").agg(n=("ticker", "size"), yes=("result", lambda r: (r == "yes").sum()),
                                            between=("strike_type", lambda s: (s == "between").mean()))
    br_ev = ev_ok[(ev_ok.yes == 1) & (ev_ok.between >= 0.5)].index
    br = c[c.event_ticker.isin(br_ev)]
    nmk = lad.groupby("event_ticker").size()
    rows = []
    for (ev, ts), g in br.groupby(["event_ticker", "ts"]):
        if len(g) < nmk[ev]:
            continue          # every leg needs a candle in this hour (missing quotes count as bid 0 / ask 1)
        sa, sb = g.ask.sum(), g.bid.sum()
        fa = (FEE * g.ask * (1 - g.ask)).sum()
        fb = (FEE * g.bid * (1 - g.bid)).sum()
        rows.append((ev, g.series.iloc[0], g.cat.iloc[0], ts, len(g), sa, sb, 1 - sa - fa, sb - 1 - fb))
    bra = pd.DataFrame(rows, columns=["event_ticker", "series", "cat", "ts", "legs", "sum_ask", "sum_bid",
                                      "buyall_net", "sellall_net"])
    mono.to_parquet(OUT / "ladder_mono.parquet")
    bra.to_parquet(OUT / "ladder_brackets.parquet")

    print(f"\nThreshold ladders: {mono.event_ticker.nunique()} events, {len(mono):,} event-hours")
    print(f"  crossed (gross > 0): {(mono.gross > 0).mean():.2%} of event-hours, {mono[mono.gross > 0].event_ticker.nunique()} events")
    print(f"  net of taker fees > 0: {(mono.net > 0).mean():.2%}; > 1c: {(mono.net > 0.01).mean():.2%}")
    print(mono[mono.net > 0].groupby(["cat", "series"]).agg(hours=("ts", "size"), mean_net=("net", "mean"),
                                                            max_net=("net", "max")).to_string())
    print(f"\nBracket events: {bra.event_ticker.nunique()} events, {len(bra):,} event-hours with every leg quoted")
    if len(bra):
        print(bra[["legs", "sum_ask", "sum_bid", "buyall_net", "sellall_net"]].describe().round(3).to_string())
        print(f"  buy-all net > 0: {(bra.buyall_net > 0).mean():.2%}; sell-all net > 0: {(bra.sellall_net > 0).mean():.2%}")
        print(bra.groupby("cat")[["sum_ask", "sum_bid"]].median().round(3).to_string())
    summ = pd.DataFrame(dict(mono_hours=[len(mono)], mono_cross=[(mono.gross > 0).mean()],
                             mono_net=[(mono.net > 0).mean()], br_hours=[len(bra)],
                             br_buy=[(bra.buyall_net > 0).mean() if len(bra) else np.nan],
                             br_sell=[(bra.sellall_net > 0).mean() if len(bra) else np.nan]))
    summ.to_csv(RES / "structure_ladders.csv", index=False)


if __name__ == "__main__":
    main()
