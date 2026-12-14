"""H-W5: the post-close hour. In daylight time the CLI (LST) day ends 00:59 local, but Kalshi trading ends 23:59.
Does the low ladder at the close price the chance that the minimum falls further in the extra hour?

    .venv/Scripts/python models/weather/lst_test.py

Uses 1-min candles for KXLOWT* in the last 5 h before close (candles1_late: targeted DST days Mar 9-Oct 13 2026,
all post-close-drop days plus random controls; candles1: live tier Oct 15+), ASOS obs and CLI finals.
At t = close - 10 min (23:49 local) we compute the running LST-day minimum from obs (rounded half-up) and the
market probability that the final low is BELOW the running-min bracket (sum of mids of brackets strictly
below). Compare with the realised frequency. Control: standard-time days (no extra hour).
Note: the targeted DST sample over-represents drop days (all of them + ~25 controls per station), so
frequencies are re-weighted to the population rate from the full ASOS history.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CLI_TZ, LST_OFFSET, SERIES_CLI, WD, load_markets  # noqa: E402
from metar import half_up, load_obs  # noqa: E402
from prices import boot_ci, load_candles, taker_fee  # noqa: E402

SER = ["KXLOWTNYC", "KXLOWTCHI", "KXLOWTMIA", "KXLOWTLAX", "KXLOWTAUS", "KXLOWTDEN", "KXLOWTPHIL"]


def main():
    m = load_markets(SER)
    m = m[m.y.notna() & (m.date >= "2026-03-01")]
    c = load_candles(SER, subs=("candles1_late", "candles1"))
    c = c[c.ticker.isin(set(m.ticker))].sort_values("ts")
    cby = {t: g for t, g in c.groupby("ticker")}
    lst = pd.read_parquet(WD / "lst_window_days.parquet")
    rows = []
    for s in SER:
        icao = "K" + SERIES_CLI[s]
        tz = CLI_TZ[icao[1:]]
        o = load_obs(icao)
        o = o[o.tf.notna()]
        ov = o.valid.values.astype("datetime64[ns]").astype("int64") // 10**9
        for (ev, D), g in m[m.series == s].groupby(["event_ticker", "date"]):
            if not g.ticker.isin(cby.keys()).all():
                continue
            close = int(g.close_time.max().timestamp())
            t = close - 600
            t0 = int((pd.Timestamp(D) - pd.Timedelta(hours=LST_OFFSET[tz])).tz_localize("UTC").timestamp())
            sel = (ov >= t0) & (ov <= t - 600)
            if sel.sum() < 15:
                continue
            run_min = half_up(o.tf.values[sel].min())
            dst = bool(pd.Timestamp(D).tz_localize(tz).dst()) or bool((pd.Timestamp(D) + pd.Timedelta(hours=12)).tz_localize(tz).dst())
            q = []
            for mk in g.itertuples(index=False):
                cg = cby[mk.ticker]
                i = np.searchsorted(cg.ts.values, t, side="right") - 1
                if i < 0:
                    q = []
                    break
                q.append((mk.ticker, mk.lo, mk.hi, cg.bid_c.values[i], cg.ask_c.values[i], mk.y))
            if not q:
                continue
            q = pd.DataFrame(q, columns=["ticker", "lo", "hi", "bid", "ask", "y"])
            q["mid"] = (q.bid + q.ask) / 2
            below = q[q.hi < run_min]
            final = g.expiration_value.iloc[0]
            rows.append({"series": s, "event_ticker": ev, "date": D, "dst": dst, "run_min": run_min, "final": final,
                         "drop": final < run_min, "p_below_mid": below.mid.sum(), "p_below_ask": below.ask.sum(),
                         "n_below": len(below), "ask_below_min": below.ask.min() if len(below) else np.nan,
                         "q": q.to_dict("records")})
    d = pd.DataFrame(rows)
    d.to_parquet(WD / "out" / "lst_test.parquet", index=False)
    pop = lst.assign(series=lst.icao.map({"K" + v: k for k, v in SERIES_CLI.items() if k in SER})).groupby("series").B.mean()
    d["w"] = 1.0
    late = d.date < "2026-10-14"
    # targeted DST sample: re-weight drop vs non-drop days to population B-rate per station
    for s, g in d[late & d.dst].groupby("series"):
        b = pop.get(s, 0.09)
        nd, nn = g.drop.sum(), (~g.drop).sum()
        if nd and nn:
            d.loc[g.index[g.drop], "w"] = b / nd
            d.loc[g.index[~g.drop], "w"] = (1 - b) / nn
    print(f"events: {len(d)} (DST {d.dst.sum()}, standard time {(~d.dst).sum()})")
    for dst, g in d.groupby("dst"):
        w = g.w / g.w.sum()
        print(f"{'DST' if dst else 'standard time'}: n={len(g)} | weighted P(final < running min at 23:49) realised "
              f"{np.sum(w * g.drop):.3f} | market P(below) mid {np.sum(w * g.p_below_mid):.3f} ask-sum {np.sum(w * g.p_below_ask):.3f}")
        print(g.groupby("drop").agg(n=("drop", "size"), p_mid=("p_below_mid", "mean"), p_ask=("p_below_ask", "mean")).round(3).to_string())
    # trade: buy the bracket just below the running min at the ask (one contract), held to settlement
    tr = []
    for r in d.itertuples(index=False):
        q = pd.DataFrame(r.q)
        b = q[q.hi < r.run_min].sort_values("hi")
        if not len(b):
            continue
        x = b.iloc[-1]
        if x.ask >= 1 or x.ask <= 0:
            continue
        tr.append({"series": r.series, "event_ticker": r.event_ticker, "dst": r.dst, "w": r.w, "ask": x.ask,
                   "pnl": x.y - x.ask - taker_fee(x.ask), "y": x.y})
    t = pd.DataFrame(tr)
    for dst, g in t.groupby("dst"):
        w = g.w / g.w.sum()
        print(f"buy next-lower bracket at ask, {'DST' if dst else 'std'}: n={len(g)} avg ask {g.ask.mean():.3f} "
              f"weighted win {np.sum(w*g.y):.3f} weighted P&L/contract {100*np.sum(w*g.pnl):+.2f}c")


if __name__ == "__main__":
    main()
