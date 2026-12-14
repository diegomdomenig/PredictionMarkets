"""Settlement forensics: Kalshi settled value vs the NWS CLI report (IEM archive), before/after the TWC switch.

    .venv/Scripts/python models/weather/settlement_forensics.py

Needs data/weather/kalshi/markets/*.parquet (kalshi_meta.py) and data/weather/iem/cli/*.parquet (iem_data.py cli).
Writes data/weather/settle_vs_cli.parquet and prints summary tables.
Also reports settlement timing (settlement_ts in ET) and markets that settled with no expiration_value.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import TWC_SWITCH, WD, load_markets  # noqa: E402


def main():
    d = load_markets()
    d = d[d.cli.notna() & d.result.isin(["yes", "no"])]
    ev = (d.groupby("event_ticker")
          .agg(series=("series", "first"), date=("date", "first"), cli=("cli", "first"), kind=("kind", "first"),
               kalshi=("expiration_value", "first"), kalshi_n=("expiration_value", "nunique"),
               settle=("settlement_ts", "max"), vol=("volume_fp", "sum"))
          .reset_index())
    clis = []
    for f in (WD / "iem" / "cli").glob("*.parquet"):
        c = pd.read_parquet(f)
        c["cli"] = f.stem[1:]
        clis.append(c)
    c = pd.concat(clis)
    c["date"] = pd.to_datetime(c.valid)
    ev = ev.merge(c[["cli", "date", "high", "low", "product", "high_time", "low_time"]], on=["cli", "date"], how="left")
    ev["cli_val"] = ev.high.where(ev.kind == "high", ev.low)
    ev["diff"] = ev.kalshi - ev.cli_val
    ev["regime"] = (ev.date >= TWC_SWITCH).map({True: "TWC (>= Aug 14 2026)", False: "NWS CLI"})
    ev["settle_et"] = ev.settle.dt.tz_convert("America/New_York")
    ev.to_parquet(WD / "settle_vs_cli.parquet", index=False)

    x = ev[ev.cli_val.notna() & ev.kalshi.notna() & (ev.date >= "2025-01-01")]
    print("events with both values:", len(x), "| kalshi value missing:", ev.kalshi.isna().sum(),
          "| no CLI match:", ev.cli_val.isna().sum())
    t = x.groupby(["regime", "kind"]).agg(n=("diff", "size"), mismatch=("diff", lambda s: (s != 0).sum()),
                                          mean_diff=("diff", "mean")).reset_index()
    t["mismatch_pct"] = 100 * t.mismatch / t.n
    print(t.to_string(index=False))
    print("\nmismatches by series/regime:")
    m = x[x["diff"] != 0]
    print(m.groupby(["series", "regime"]).size().to_string())
    print("\nall mismatches (date >= 2025):")
    print(m[["event_ticker", "kind", "kalshi", "cli_val", "diff", "product", "settle_et"]].sort_values("event_ticker")
          .to_string(index=False))
    print("\nsettlement hour ET distribution by regime:")
    x2 = ev[ev.date >= "2025-06-01"].copy()
    x2["lag_h"] = (x2.settle - (x2.date + pd.Timedelta(days=1)).dt.tz_localize("America/New_York")).dt.total_seconds() / 3600
    print(x2.groupby("regime").lag_h.describe(percentiles=[.1, .5, .9, .99]).to_string())


if __name__ == "__main__":
    main()
