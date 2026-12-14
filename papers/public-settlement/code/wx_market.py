"""Section 5.1/5.2 (weather): public-model forecasts vs the Kalshi ladder, and calibration of the ladder.

    .venv/Scripts/python papers/public-settlement/code/wx_market.py

Needs wx/compare_market.py --all-hours output (out/wx/compare_pre_all.parquet): one row per bracket x decision time
with the two-sided Kalshi quote, ladder-normalised mid, the model probability and the outcome.
Model: adaptive bias-corrected NBM (pre-day) and the average of a gradient-boosted and a censored-normal METAR
nowcast (intraday), all fitted on 2025 only (wx/nbm_model.py, wx/intraday.py).
Outputs: tables/wx_model_vs_market.tex, figures/fig_wx_calibration.pdf, out/wx_market_*.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "wx"))
import pscommon as P  # noqa: E402
from common import OW  # noqa: E402

GROUP = {"T0_D-1_11h": "D$-$1, 11h", "T1_D-1_16h": "D$-$1, 16h", "T2_07h": "D, 07h", "T3_11h": "D, 11h",
         "h13": "D, 13h", "T4_14h": "D, 14h", "h15": "D, 15h", "h16": "D, 16h", "T5_17h": "D, 17h",
         "h18": "D, 18--23h", "h19": "D, 18--23h", "T6_20h": "D, 18--23h", "h21": "D, 18--23h",
         "h22": "D, 18--23h", "h23": "D, 18--23h"}
ORDER = ["D$-$1, 11h", "D$-$1, 16h", "D, 07h", "D, 11h", "D, 13h", "D, 14h", "D, 15h", "D, 16h", "D, 17h",
         "D, 18--23h"]


def taker(x: pd.DataFrame, edge=0.05) -> pd.DataFrame:
    fy, fn = P.kalshi_taker_fee(x.ask_c), P.kalshi_taker_fee(1 - x.bid_c)
    yes = x.p - x.ask_c - fy >= edge
    no = (1 - x.p) - (1 - x.bid_c) - fn >= edge
    t = pd.concat([x[yes].assign(cost=x.ask_c[yes], pnl=x.y[yes] - x.ask_c[yes] - fy[yes]),
                   x[no].assign(cost=1 - x.bid_c[no], pnl=(1 - x.y[no]) - (1 - x.bid_c[no]) - fn[no])])
    return t


def main():
    P.style()
    import matplotlib.pyplot as plt
    x = pd.read_parquet(OW / "compare_pre_all.parquet")
    x["grp"] = x.dec.map(GROUP)
    x["ll_mid"] = P.logloss(x.mid_n, x.y)
    x["ll_mod"] = P.logloss(x.p, x.y)
    x["d"] = x.ll_mod - x.ll_mid
    rows = []
    for (per, g), d in x.groupby(["period", "grp"]):
        ev = d.groupby("event_ticker").agg(d=("d", "sum"), n=("d", "size"))
        # per-bracket mean difference, CI by resampling events
        lo, hi = P.boot_ratio(ev.d.values, ev.n.values)
        t = taker(d)
        te = t.groupby("event_ticker").agg(pnl=("pnl", "sum"), cost=("cost", "sum"))
        tlo, thi = P.boot_ratio(te.pnl.values, te.cost.values) if len(te) >= 5 else (np.nan, np.nan)
        if per == "test":
            P.dump_events(f"wx_taker_{g.replace('$-$', 'm').replace(', ', '_').replace('--', '_')}", t)
            P.dump_events(f"wx_dll_{g.replace('$-$', 'm').replace(', ', '_').replace('--', '_')}", d, pnl="d", cost=None)
        # robustness (referee M11): the six cities share a common day, so also resample calendar dates
        dd_ = d.assign(day=d.date.astype(str)).groupby("day").agg(d=("d", "sum"), n=("d", "size"))
        dlo, dhi = P.boot_ratio(dd_.d.values, dd_.n.values)
        rows.append({"period": per, "grp": g, "brackets": len(d), "events": d.event_ticker.nunique(),
                     "ll_mid": d.ll_mid.mean(), "ll_model": d.ll_mod.mean(), "d": d.d.mean(), "lo": lo, "hi": hi,
                     "brier_mid": ((d.mid_n - d.y) ** 2).mean(), "brier_model": ((d.p - d.y) ** 2).mean(),
                     "spread": d.spread.mean(), "n_trades": len(t), "ret": te.pnl.sum() / te.cost.sum() if len(te) else np.nan,
                     "ret_lo": tlo, "ret_hi": thi, "skill": 1 - d.ll_mod.mean() / d.ll_mid.mean(),
                     "days": d.date.nunique(), "lo_date": dlo, "hi_date": dhi})
    r = pd.DataFrame(rows)
    r["o"] = r.grp.map({g: i for i, g in enumerate(ORDER)})
    r = r.sort_values(["period", "o"])
    P.record("wx_market_by_time", r)
    print(r.drop(columns="o").round(3).to_string(index=False))
    # pooled test summary (pre-day / intraday) for the cross-family figure
    pooled = []
    for lab, m in (("pre-day", x.dec.isin(["T0_D-1_11h", "T1_D-1_16h"])), ("intraday 07-16h", x.grp.isin(ORDER[2:8])),
                   ("late 17-23h", x.grp.isin(ORDER[8:]))):
        for per in ("train", "test"):
            d = x[m & (x.period == per)]
            ev = d.groupby("event_ticker").agg(d=("d", "sum"), n=("d", "size"))
            lo, hi = P.boot_ratio(ev.d.values, ev.n.values)
            pooled.append({"family": "Weather (Kalshi)", "setting": lab, "period": per, "events": len(ev),
                           "brackets": len(d), "d": d.d.mean(), "lo": lo, "hi": hi})
    P.record("wx_market_pooled", pooled)
    print(pd.DataFrame(pooled).round(3))
    # full-ladder multiclass log loss of the realised bracket (referee M10): all quoted brackets, one-sided included
    fl = pd.read_parquet(OW / "compare_pre_all_ladder.parquet")
    fl["grp"] = fl.dec.map(GROUP)
    fl["lm"] = -np.log(np.clip(fl.pm, 0.005, 1))
    fl["lp"] = -np.log(np.clip(fl.pp, 0.005, 1))
    fl["d"] = fl.lp - fl.lm
    fr = []
    for (per, g), d in fl.groupby(["period", "grp"]):
        ev = d.groupby("event_ticker").agg(d=("d", "sum"), n=("d", "size"))
        lo, hi = P.boot_ratio(ev.d.values, ev.n.values)
        fr.append({"period": per, "grp": g, "events": len(ev), "ll_market": d.lm.mean(), "ll_model": d.lp.mean(),
                   "d": d.d.mean(), "lo": lo, "hi": hi, "skill": 1 - d.lp.mean() / d.lm.mean(),
                   "realised_two_sided": d.two_sided.mean(), "brackets_quoted": d.n_br.mean(),
                   "brackets_two_sided": d.n_two.mean()})
    fr = pd.DataFrame(fr)
    fr["o"] = fr.grp.map({g: i for i, g in enumerate(ORDER)})
    fr = fr.sort_values(["period", "o"]).drop(columns="o")
    P.record("wx_market_full_ladder", fr)
    print("full ladder (multiclass, realised bracket):\n", fr.round(3).to_string(index=False))
    fl_lines = []
    for q in fr.itertuples():
        fl_lines.append(f"{q.period} & {q.grp} & {q.events} & {q.ll_market:.3f} & {q.ll_model:.3f} & {P.fmt(q.d, 3, True)} & "
                        f"{P.ci(q.lo, q.hi, 3)} & {q.brackets_two_sided:.1f} & {100*q.realised_two_sided:.0f} \\\\")
    P.write_tex("wx_full_ladder", "\\begin{tabular}{llrrrrcrr}\n\\toprule\n"
                "Period & Decision time (LST) & Events & Market & Model & $\\Delta$ & 95\\% CI & Quoted$^a$ & Settled$^b$ (\\%) \\\\\n"
                "\\midrule\n" + "\n".join(fl_lines) + "\n\\bottomrule\n\\end{tabular}\n")
    # robustness: test period, New York (the only training city) versus the other five cities
    rob = []
    t_ = x[x.period == "test"]
    for ny, g0 in t_.groupby(t_.series == "KXHIGHNY"):
        for gr, d in g0.groupby("grp"):
            ev = d.groupby("event_ticker").agg(d=("d", "sum"), n=("d", "size"))
            lo, hi = P.boot_ratio(ev.d.values, ev.n.values)
            rob.append({"sample": "New York" if ny else "other cities", "grp": gr, "events": len(ev),
                        "d": d.d.mean(), "lo": lo, "hi": hi})
    rob = pd.DataFrame(rob)
    P.record("wx_market_by_city_group", rob)
    print(rob.round(3).to_string(index=False))

    # blend test: does the model add to the mid out of sample? (fit on train pre-day, evaluate test)
    import statsmodels.api as sm

    def lg(p):
        p = np.clip(p, 0.01, 0.99)
        return np.log(p / (1 - p))
    bl = []
    for dec in ("T0_D-1_11h", "T1_D-1_16h"):
        g = x[x.dec == dec]
        tr, te = g[g.period == "train"], g[g.period == "test"]
        X = sm.add_constant(np.column_stack([lg(tr.mid_n), lg(tr.p)]))
        f = sm.GLM(tr.y.values, X, family=sm.families.Binomial()).fit()
        pb = f.predict(sm.add_constant(np.column_stack([lg(te.mid_n), lg(te.p)])))
        bl.append({"dec": dec, "b_mid": f.params[1], "b_model": f.params[2], "ll_test_mid": P.logloss(te.mid_n, te.y).mean(),
                   "ll_test_blend": P.logloss(pb, te.y).mean()})
    P.record("wx_market_blend", bl)
    print(pd.DataFrame(bl).round(4))

    # calibration of the (unnormalised) mid by horizon group, test period
    cal = []
    bins = [0, .03, .07, .15, .3, .5, .7, .85, .93, .97, 1.0]
    for lab, m in (("Day before (D$-$1 11h/16h)", x.dec.isin(["T0_D-1_11h", "T1_D-1_16h"])),
                   ("Event day 07–16h", x.grp.isin(ORDER[2:8])), ("Event day 17–23h", x.grp.isin(ORDER[8:]))):
        for per in ("train", "test"):
            d = x[m & (x.period == per)].copy()
            d["b"] = pd.cut(d.mid, bins)
            t = d.groupby("b", observed=True).agg(n=("y", "size"), k=("y", "sum"), mid=("mid", "mean"))
            lo, hi = P.wilson(t.k, t.n)
            t["yes"], t["lo"], t["hi"] = t.k / t.n, lo, hi
            b, a = P.platt(d.mid, d.y)
            ci = P.cluster_boot(d, lambda z: P.platt(z.mid, z.y)[0], "event_ticker", n=300)
            t["grp"], t["period"], t["platt"], t["platt_lo"], t["platt_hi"] = lab, per, b, ci[0], ci[1]
            t["events"] = d.event_ticker.nunique()
            cal.append(t.reset_index())
    cal = pd.concat(cal)
    P.record("wx_market_calibration", cal.astype({"b": str}))
    print(cal.groupby(["grp", "period"])[["platt", "platt_lo", "platt_hi", "events"]].first().round(2))

    fig, ax = plt.subplots(1, 3, figsize=(P.TEXTWIDTH, 2.25), sharey=True)
    for i, (lab, g) in enumerate(cal[cal.period == "test"].groupby("grp", sort=False)):
        a = ax[i]
        a.plot([0, 1], [0, 1], color=P.LIGHT, lw=0.8, zorder=0)
        g = g[g.n >= 10]
        a.errorbar(g.mid, g.yes, yerr=[(g.yes - g.lo).clip(lower=0), (g.hi - g.yes).clip(lower=0)], fmt="o", color=P.C1, ms=3.5, lw=0.8, capsize=0)
        a.set_title(lab, fontsize=8)
        a.text(0.97, 0.05, f"Platt slope {g.platt.iloc[0]:.2f}\n[{g.platt_lo.iloc[0]:.2f}, {g.platt_hi.iloc[0]:.2f}]\n"
               f"{int(g.events.iloc[0])} events, {int(g.n.sum()):,} quotes", transform=a.transAxes, ha="right",
               va="bottom", fontsize=6.5)
        a.set_xlabel("Kalshi mid")
        a.set_xlim(0, 1)
        a.set_ylim(0, 1)
        a.set_aspect("equal")
    ax[0].set_ylabel("Realised frequency")
    fig.tight_layout(w_pad=0.8)
    P.savefig(fig, "fig_wx_calibration")

    # LaTeX table (test period; train in the appendix CSV)
    t = r[r.period == "test"]
    lines = []
    for q in t.itertuples():
        lines.append(f"{q.grp} & {q.events} & {q.brackets:,} & {q.ll_mid:.3f} & {q.ll_model:.3f} & {P.fmt(q.d, 3, True)} & "
                     f"{P.ci(q.lo, q.hi, 3)} & {q.n_trades} & {P.fmt(100*q.ret, 1, True)} & {P.ci(100*q.ret_lo, 100*q.ret_hi, 1)} \\\\")
    body = ("\\begin{tabular}{lrrrrrcrrc}\n\\toprule\n & & & \\multicolumn{4}{c}{Log loss per bracket} & "
            "\\multicolumn{3}{c}{Taker rule (edge $\\geq$ 5\\textcent{} + fee)} \\\\\n\\cmidrule(lr){4-7}\\cmidrule(lr){8-10}\n"
            "Decision time (LST) & Events & Brackets & Mid & Model & $\\Delta$ & 95\\% CI & Trades & Ret.\\ (\\%) & 95\\% CI \\\\\n"
            "\\midrule\n" + "\n".join(lines) + "\n\\bottomrule\n\\end{tabular}\n")
    P.write_tex("wx_model_vs_market", body)


if __name__ == "__main__":
    main()
