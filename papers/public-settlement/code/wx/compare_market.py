"""Model vs Kalshi market at fixed decision times (pre-registered test H-W3) + market calibration (H-W2).

    .venv/Scripts/python models/weather/compare_market.py [--model pre|intraday] [--series KXHIGHNY ...]

Inputs: candles (kalshi_prices.py), model file data/weather/model_<tag>.parquet (nbm_model.py / intraday.py).
Outputs: printed tables; data/weather/out/compare_<tag>.parquet (one row per market x decision time).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import WD, OW  # noqa: E402
from nbm_model import bracket_prob  # noqa: E402
from prices import DEC_HOURS, boot_ci, snapshots, taker_fee  # noqa: E402

MAIN = ["KXHIGHNY", "KXHIGHCHI", "KXHIGHMIA", "KXHIGHLAX", "KXHIGHAUS", "KXHIGHDEN", "KXHIGHPHIL"]


def model_probs(snap: pd.DataFrame) -> pd.DataFrame:
    """Attach p = model probability for each market snapshot.
    T1: pre-day NBM adaptive model. T2: mean of pre-day, intraday GBM, intraday parametric. T3+: mean of the two
    intraday models (all fitted on 2025 only; 2025 rows are out-of-fold for the GBM)."""
    from intraday import JMAX, bracket_prob_param
    key = ["cli", "kind", "date", "dec"]
    pre = pd.read_parquet(OW / "model_pre.parquet")
    pre["cli"] = pre.icao.str[1:]
    x = snap.merge(pre[key + ["mu", "sig"]], on=key, how="left")
    x["p_pre"] = bracket_prob(x.mu.values, x.sig.values, x.lo.values, x.hi.values)
    par = pd.read_parquet(OW / "model_intraday.parquet")
    par["cli"] = par.icao.str[1:]
    x = x.merge(par[key + ["mu_s", "s", "L_s"]], on=key, how="left")
    x["p_par"] = np.nan
    for kind in ("high", "low"):
        m = (x.kind == kind) & x.mu_s.notna()
        x.loc[m, "p_par"] = bracket_prob_param(x.mu_s[m].values, x.s[m].values, x.L_s[m].values,
                                               x.lo[m].values, x.hi[m].values, kind)
    gb = pd.read_parquet(OW / "model_intraday_raw.parquet")
    gb["cli"] = gb.icao.str[1:]
    pc = [f"p{k}" for k in range(JMAX + 1)]
    x = x.merge(gb[key + ["L"] + pc], on=key, how="left")
    P = x[pc].values
    Lv = x.L.values
    vals = np.where((x.kind == "high").values[:, None], Lv[:, None] + np.arange(JMAX + 1), Lv[:, None] - np.arange(JMAX + 1))
    lo, hi = x.lo.values[:, None], x.hi.values[:, None]
    inb = (vals >= lo) & (vals <= hi)
    # the last class is "JMAX or more": count it if the bracket is open-ended on that side
    tail_hi = (x.kind == "high").values & np.isinf(x.hi.values)
    tail_lo = (x.kind == "low").values & np.isinf(x.lo.values)
    inb[:, JMAX] = inb[:, JMAX] | ((tail_hi | tail_lo) & ((vals[:, JMAX] >= x.lo.values) & (vals[:, JMAX] <= x.hi.values) |
                                                         (tail_hi & (vals[:, JMAX] >= x.lo.values)) | (tail_lo & (vals[:, JMAX] <= x.hi.values))))
    x["p_gbm"] = np.where(np.isnan(Lv), np.nan, (P * inb).sum(1))
    x["p"] = np.where(x.dec.isin(["T0_D-1_11h", "T1_D-1_16h"]), x.p_pre,
                      np.where(x.dec == "T2_07h", x[["p_pre", "p_gbm", "p_par"]].mean(1, skipna=False),
                               x[["p_gbm", "p_par"]].mean(1, skipna=False)))
    return x


def ll(p, y):
    p = np.clip(p, 0.005, 0.995)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="pre")
    ap.add_argument("--series", nargs="*", default=MAIN)
    ap.add_argument("--edge", type=float, default=0.05)
    ap.add_argument("--all-hours", action="store_true")
    ap.add_argument("--live-only", action="store_true", help="only events from the 1-min live tier (Oct 15+)")
    a = ap.parse_args()
    OW.mkdir(parents=True, exist_ok=True)
    from intraday import DECS_I
    hours = {**DEC_HOURS, **DECS_I} if a.all_hours else DEC_HOURS
    snap = snapshots(a.series, hours)
    if a.live_only:
        snap = snap[snap.date >= "2026-10-15"]
    x = model_probs(snap)
    # full-ladder multiclass score (referee M10): every bracket with any quote, not only two-sided ones; the market
    # vector is the ladder-normalised mid (one-sided quotes included), the model vector is renormalised to sum 1
    f = x[x.p.notna() & x.bid_c.notna() & x.ask_c.notna()].copy()
    f["mid_any"] = (f.bid_c + f.ask_c) / 2
    gk = ["event_ticker", "dec"]
    f["pm"] = f.mid_any / f.groupby(gk).mid_any.transform("sum")
    f["pp"] = f.p / f.groupby(gk).p.transform("sum")
    f["n_br"] = f.groupby(gk).ticker.transform("size")
    f["n_two"] = f.groupby(gk).two_sided.transform("sum")
    full = f[f.y == 1][gk + ["series", "date", "period", "pm", "pp", "n_br", "n_two", "two_sided"]]
    full.to_parquet(OW / f"compare_{a.model}{'_all' if a.all_hours else ''}_ladder.parquet", index=False)
    x = x[x.two_sided & x.p.notna()].copy()
    # normalise the market ladder to sum 1 (removes overround) for a fair probability comparison
    x["mid_n"] = x.mid / x.groupby(["event_ticker", "dec"]).mid.transform("sum")
    x.to_parquet(OW / f"compare_{a.model}{'_all' if a.all_hours else ''}.parquet", index=False)

    print("=== H-W3: model vs market (two-sided quotes) ===")
    rows = []
    for (dec, per), g in x.groupby(["dec", "period"]):
        rows.append({"dec": dec, "period": per, "n_mk": len(g), "n_ev": g.event_ticker.nunique(),
                     "brier_mid": np.mean((g.mid_n - g.y) ** 2), "brier_model": np.mean((g.p - g.y) ** 2),
                     "ll_mid": ll(g.mid_n, g.y).mean(), "ll_model": ll(g.p, g.y).mean(),
                     "spread": g.spread.mean(), "overround": g.groupby("event_ticker").mid.sum().mean()})
    print(pd.DataFrame(rows).round(4).to_string(index=False))

    # blend: logit(y) ~ a + b logit(mid_n) + c logit(p), fit on train, evaluate on test
    from sklearn.linear_model import LogisticRegression
    def lg(p):
        p = np.clip(p, 0.01, 0.99)
        return np.log(p / (1 - p))
    print("\n=== blend (fit train, eval test) ===")
    for dec, g in x.groupby("dec"):
        tr, te = g[g.period == "train"], g[g.period == "test"]
        if len(tr) < 200 or len(te) < 200:
            continue
        m = LogisticRegression(C=1e6).fit(np.column_stack([lg(tr.mid_n), lg(tr.p)]), tr.y)
        pb = m.predict_proba(np.column_stack([lg(te.mid_n), lg(te.p)]))[:, 1]
        print(f"{dec}: coef mid {m.coef_[0][0]:.2f} model {m.coef_[0][1]:.2f} | test ll mid {ll(te.mid_n, te.y).mean():.4f} "
              f"blend {ll(pb, te.y).mean():.4f} model {ll(te.p, te.y).mean():.4f}")

    print(f"\n=== taker rule: edge >= {a.edge} + fee, 1 contract at the touch ===")
    out = []
    for side in ("yes", "no"):
        if side == "yes":
            px = x.ask_c
            sig = x.p - px - taker_fee(px) >= a.edge
            pay = x.y
        else:
            px = 1 - x.bid_c
            sig = (1 - x.p) - px - taker_fee(px) >= a.edge
            pay = 1 - x.y
        t = x[sig].copy()
        t["ret"] = (pay[sig] - px[sig] - taker_fee(px[sig])) / px[sig]
        t["side"] = side
        out.append(t)
    t = pd.concat(out)
    for (dec, per), g in t.groupby(["dec", "period"]):
        ci = boot_ci(g, lambda d: d.ret.mean(), n=300) if len(g) > 20 else (np.nan, np.nan)
        print(f"{dec:12s} {per:5s} n={len(g):4d} ev={g.event_ticker.nunique():4d} ret/$ {g.ret.mean():+.3f} [{ci[0]:+.3f},{ci[1]:+.3f}]"
              f" avg px {(g.ask_c.where(g.side=='yes', 1-g.bid_c)).mean():.2f}")


if __name__ == "__main__":
    main()
