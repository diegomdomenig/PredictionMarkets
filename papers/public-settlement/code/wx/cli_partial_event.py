"""Event study: the afternoon preliminary CLI ("valid as of 4/5 PM local", issued ~17:30 ET) vs the Kalshi ladder.

    .venv/Scripts/python models/weather/cli_partial_event.py

For station-days in the TWC portal history (every 3rd day since Aug 14) that overlap the 1-minute live tier
(Oct 15+), take the bracket containing the preliminary high (low) and follow its mid from -60 to +120 min
around the NWS issuance time. If the market moves after issuance, the report is news to it; we also compute
the taker P&L of buying that bracket at the ask 1 and 5 minutes after issuance.
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SERIES_CLI, WD, OW, load_markets  # noqa: E402
from prices import boot_ci, load_candles, taker_fee  # noqa: E402

OFFS = [-60, -30, -10, -2, 0, 2, 5, 10, 15, 30, 60, 120]


def main():
    hi_series = {}
    for s, cli in SERIES_CLI.items():
        if s.startswith("KXLOWT"):
            continue
        hi_series.setdefault(cli, []).append(s)
    rows = []
    for f in glob.glob(str(WD / "twc" / "raw" / "K*.json")):
        j = json.load(open(f))
        icao, date = Path(f).stem.split("_")
        if date < "2026-10-15":
            continue
        part = [r for r in j.get("reports", []) if (r.get("coverage") or {}).get("kind") == "partial"
                and (r.get("coverage") or {}).get("asOfLocal") in ("4:00 PM", "5:00 PM")]
        if not part:
            continue
        # value and timestamp must come from the SAME product issuance: link the timeline entry by reportId
        # (referee M1: the first 'preliminary' timeline entry is often the 7-8 AM morning partial)
        prel = [t for t in j.get("timeline", []) if t["kind"] == "report" and t.get("reportId") == part[0]["id"]]
        if not prel:
            continue
        rows.append({"icao": icao, "date": pd.Timestamp(date), "issued": pd.Timestamp(part[0]["issuedAt"]),
                     "received": pd.Timestamp(part[0]["receivedAt"]), "as_of": part[0]["coverage"]["asOfLocal"],
                     "report_id": part[0]["id"], "p_hi": prel[0]["values"].get("highTemp"),
                     "p_lo": prel[0]["values"].get("lowTemp")})
    ev = pd.DataFrame(rows)
    out = []
    for kind in ("high", "low"):
        for cli, g in ev.groupby(ev.icao.str[1:]):
            ss = [s for s in SERIES_CLI if SERIES_CLI[s] == cli and (s.startswith("KXLOWT") == (kind == "low"))]
            for s in ss:
                try:
                    c = load_candles([s], subs=("candles1",))
                except ValueError:
                    continue
                m = load_markets([s])
                cby = {t: x.sort_values("ts") for t, x in c.groupby("ticker")}
                for r in g.itertuples(index=False):
                    v = r.p_hi if kind == "high" else r.p_lo
                    k = m[(m.date == r.date) & (m.lo <= v) & (m.hi >= v)]
                    if len(k) != 1 or k.ticker.iloc[0] not in cby:
                        continue
                    cg = cby[k.ticker.iloc[0]]
                    t0 = int(r.issued.timestamp())
                    rec = {"series": s, "kind": kind, "date": r.date, "y": k.y.iloc[0], "event_ticker": k.event_ticker.iloc[0],
                           "as_of": r.as_of, "report_id": r.report_id, "value": v,
                           "recv_lag_min": (r.received - r.issued).total_seconds() / 60,
                           "close_after_min": (k.close_time.iloc[0].timestamp() - t0) / 60}
                    for o in OFFS:
                        i = np.searchsorted(cg.ts.values, t0 + 60 * o, side="right") - 1
                        if i < 0:
                            break
                        b, a = cg.bid_c.values[i], cg.ask_c.values[i]
                        rec[f"mid{o}"] = (b + a) / 2
                        rec[f"ask{o}"] = a
                    out.append(rec)
    d = pd.DataFrame(out).dropna()
    d.to_parquet(OW / "cli_partial_event.parquet", index=False)
    print(f"events: {len(d)} | median NWS->TWC receive lag {d.recv_lag_min.median():.1f} min")
    for kind, g in d.groupby("kind"):
        print(f"\n{kind}: n={len(g)}, realised P(final bracket == preliminary bracket) = {g.y.mean():.3f}")
        print("  mean mid of the preliminary bracket by minutes from NWS issuance:")
        print("  " + " ".join(f"{o:+d}:{g[f'mid{o}'].mean():.3f}" for o in OFFS))
        for o in (2, 5, 15):
            px = g[f"ask{o}"]
            ok = (px < 1) & (px > 0)
            pnl = (g.y - px - taker_fee(px))[ok]
            lo, hi = boot_ci(g[ok].assign(p=pnl).reset_index(drop=True), lambda x: x.p.mean(), n=300)
            print(f"  buy at ask +{o} min: n={ok.sum()} avg ask {px[ok].mean():.3f} P&L/contract {100*pnl.mean():+.2f}c "
                  f"[{100*lo:+.2f},{100*hi:+.2f}]")


if __name__ == "__main__":
    main()
