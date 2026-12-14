"""H-W4 maker simulation (H14 method) on Kalshi weather ladders, from 1-minute candles (live tier, Oct 15 2026+).

    .venv/Scripts/python models/weather/maker_sim.py [--series ...] [--use-model]

At each decision time T (station LST) and for every bracket with a two-sided quote, place one resting order
per side, held to market close:
    bid  = best bid + 1c if spread >= 2c else best bid      (we buy YES)
    offer= best ask - 1c if spread >= 2c else best ask      (we sell YES)
Fill (optimistic)  = first later minute whose traded high (offer) / low (bid) reaches our price (volume > 0).
Fill (pessimistic) = first later minute that trades THROUGH our price by >= 1c.
P&L held to settlement; weather series have fee_type "quadratic" (no maker fee). Return per $ of capital at risk
(price paid for a bid, 1-price for an offer). Markout = mid 60 min after the fill minus fill price (signed).
--fair (analysis plan H-W4): bid at min(fair - 2c, inside bid), offer at max(fair + 2c, inside offer), fair = model p.
--use-model: only quote the side our model favours (p_model >= mid for bids, <= mid for offers).
Fill delays (dt_opt, dt_pes, minutes) are stored so that a finite time-to-live (cancel if unfilled after N minutes)
can be applied afterwards; "held to close" is the special case N = infinity (referee M3).
Event-clustered bootstrap CIs.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import WD, OW  # noqa: E402
from prices import boot_ci, load_candles, snapshots  # noqa: E402

DECS = {"T1_D-1_16h": -8, "T2_07h": 7, "T3_11h": 11, "h13": 13, "h15": 15, "T5_17h": 17}


def simulate(series, use_model=False, fair=False):
    snap = snapshots(series, DECS)
    snap = snap[(snap.date >= "2026-10-15") & snap.two_sided].copy()
    if use_model or fair:
        from compare_market import model_probs
        snap = model_probs(snap)
    c = load_candles(series, subs=("candles1",))
    c = c[c.ticker.isin(set(snap.ticker))].sort_values(["ticker", "ts"])
    c["px_h"] = c.px_h / 10_000
    c["px_l"] = c.px_l / 10_000
    c["mid"] = (c.bid_c + c.ask_c) / 2
    by = {t: g for t, g in c.groupby("ticker")}
    rows = []
    for r in snap.itertuples(index=False):
        g = by.get(r.ticker)
        if g is None:
            continue
        after = g[g.ts > r.ts]
        tr = after[after.volume > 0]
        b, a = r.bid_c, r.ask_c
        improve = (a - b) >= 0.02 - 1e-9
        qb = round(b + 0.01, 2) if improve else b
        qa = round(a - 0.01, 2) if improve else a
        if fair:  # analysis plan H-W4: bid at min(fair - 2c, best bid + 1c), offer at max(fair + 2c, best ask - 1c)
            if not np.isfinite(r.p):
                continue
            qb = round(min(np.floor(100 * (r.p - 0.02) + 1e-9) / 100, qb), 2)
            qa = round(max(np.ceil(100 * (r.p + 0.02) - 1e-9) / 100, qa), 2)
        for side, q in (("bid", qb), ("offer", qa)):
            if q < 0.01 or q > 0.99:
                continue
            if use_model:
                if side == "bid" and not (r.p >= r.mid):
                    continue
                if side == "offer" and not (r.p <= r.mid):
                    continue
            if side == "bid":
                hit_o = tr[tr.px_l <= q + 1e-9]
                hit_p = tr[tr.px_l <= q - 0.01 + 1e-9]
                pnl = r.y - q
                cap = q
            else:
                hit_o = tr[tr.px_h >= q - 1e-9]
                hit_p = tr[tr.px_h >= q + 0.01 - 1e-9]
                pnl = q - r.y
                cap = 1 - q
            rec = {"pnl_c": 100 * pnl, "event_ticker": r.event_ticker, "ticker": r.ticker, "series": r.series, "dec": r.dec, "side": side,
                   "q": q, "mid": r.mid, "spread": a - b, "improve": improve, "y": r.y, "ret_all": pnl / cap}
            for lab, h in (("opt", hit_o), ("pes", hit_p)):
                if len(h):
                    t_f = h.ts.iloc[0]
                    m60 = g[g.ts <= t_f + 3600].mid.iloc[-1]
                    rec[f"fill_{lab}"] = 1
                    rec[f"ret_{lab}"] = pnl / cap
                    rec[f"mk_{lab}"] = (m60 - q) if side == "bid" else (q - m60)
                    rec[f"dt_{lab}"] = (t_f - r.ts) / 60  # minutes from placement to fill (for time-to-live cuts)
                else:
                    rec[f"dt_{lab}"] = np.nan
                    rec[f"fill_{lab}"] = 0
                    rec[f"ret_{lab}"] = np.nan
                    rec[f"mk_{lab}"] = np.nan
            rows.append(rec)
    return pd.DataFrame(rows)


def report(o: pd.DataFrame, label: str):
    o = o.copy()
    o["bucket"] = pd.cut(o.mid, [0, .1, .3, .7, .9, 1], labels=["<10c", "10-30c", "30-70c", "70-90c", ">90c"])
    print(f"\n===== {label}: {len(o)} orders, {o.event_ticker.nunique()} events =====")
    rows = []
    for (side, bk), g in o.groupby(["side", "bucket"], observed=True):
        fo, fp = g[g.fill_opt == 1], g[g.fill_pes == 1]
        rec = {"side": side, "bucket": bk, "n": len(g), "fill_opt": g.fill_opt.mean(), "fill_pes": g.fill_pes.mean(),
               "pnl_all_c": g.pnl_c.mean(), "pnl_opt_c": fo.pnl_c.mean(), "pnl_pes_c": fp.pnl_c.mean(),
               "ret_pes": fp.ret_pes.mean(), "mk60_opt_c": 100 * fo.mk_opt.mean(), "mk60_pes_c": 100 * fp.mk_pes.mean()}
        if len(fp) > 30:
            lo, hi = boot_ci(fp.reset_index(drop=True), lambda d: d.pnl_c.mean(), n=300)
            rec["pnl_pes_ci"] = f"[{lo:+.2f},{hi:+.2f}]"
        rows.append(rec)
    print(pd.DataFrame(rows).round(3).to_string(index=False))
    for lab in ("opt", "pes"):
        f = o[o[f"fill_{lab}"] == 1]
        lo, hi = boot_ci(f.reset_index(drop=True), lambda d: d.pnl_c.mean(), n=300)
        print(f"ALL {lab}: fills {len(f)} ({len(f)/len(o):.0%}) P&L per filled contract {f.pnl_c.mean():+.2f}c [{lo:+.2f},{hi:+.2f}]"
              f" | markout60 {100*f[f'mk_{lab}'].mean():+.2f}c | ret/$ {f[f'ret_{lab}'].mean():+.4f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", nargs="*", default=["KXHIGHNY", "KXHIGHCHI", "KXHIGHMIA", "KXHIGHLAX", "KXHIGHAUS",
                                                     "KXHIGHDEN", "KXHIGHPHIL"])
    ap.add_argument("--use-model", action="store_true")
    ap.add_argument("--fair", action="store_true", help="plan H-W4: quote around the model fair value")
    ap.add_argument("--tag", default="main")
    a = ap.parse_args()
    o = simulate(a.series, a.use_model, a.fair)
    OW.mkdir(parents=True, exist_ok=True)
    suf = "_fair" if a.fair else ("_model" if a.use_model else "")
    o.to_parquet(OW / f"maker_{a.tag}{suf}.parquet", index=False)
    report(o, a.tag + suf)
    for dec, g in o.groupby("dec"):
        f = g[g.fill_pes == 1]
        print(f"  {dec}: orders {len(g)} pes fills {len(f)} P&L {f.pnl_c.mean():+.2f}c mk60 {100*f.mk_pes.mean():+.2f}c"
              f" | opt {g[g.fill_opt==1].pnl_c.mean():+.2f}c mk60 {100*g[g.fill_opt==1].mk_opt.mean():+.2f}c")


if __name__ == "__main__":
    main()
