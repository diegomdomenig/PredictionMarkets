"""1-minute candles and trades for chosen Kalshi mention events.

    .venv/Scripts/python scripts/kalshi_mention_prices.py KXTRUMPMENTION-26OCT27 ...

Writes data/kalshi/mentions/candles/<event>.parquet and trades/<event>.parquet.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kalshi_backfill import candle_rows, process_market, trade_rows  # noqa: E402
from pmlab import DATA  # noqa: E402
from pmlab.kalshi import Kalshi, iso_to_ts  # noqa: E402

OUT = DATA / "kalshi" / "mentions"


def main(events: list[str]):
    k = Kalshi(rate=8)
    cutoff_ts = iso_to_ts(k.cutoff()["trades_created_ts"])
    m = pd.read_parquet(OUT / "markets.parquet")
    for ev in events:
        if (OUT / "candles" / f"{ev}.parquet").exists():
            continue
        mk = m[m.event_ticker == ev]
        cs, ts = [], []
        for r in mk.itertuples():
            d = {"ticker": r.ticker, "_historical": bool(r.historical), "open_time": r.open_time, "close_time": r.close_time}
            tk, trades, candles = process_market(k, r.series, d, cutoff_ts, True, True)
            ts.append(pd.DataFrame(trade_rows(tk, trades)))
            cs.append(pd.DataFrame(candle_rows(tk, candles)))
        for name, parts in (("candles", cs), ("trades", ts)):
            (OUT / name).mkdir(parents=True, exist_ok=True)
            pd.concat(parts, ignore_index=True).to_parquet(OUT / name / f"{ev}.parquet")
        print(f"{ev}: {len(mk)} markets, {sum(map(len, cs))} candles, {sum(map(len, ts))} trades", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
