"""Section 5.2/6 (weather microstructure): NBM run-release lag, preliminary-CLI event study, maker simulation,
Kalshi-Polymarket definitional basis, and the pre-registered late-day longshot holdout.

    (run first) wx/update_lag.py, wx/cli_partial_event.py, wx/maker_sim.py --series ... --tag live6,
                wx/basis_market.py, wx/late_calib.py --tag explore / --tag holdout
    .venv/Scripts/python papers/public-settlement/code/wx_micro.py

Outputs: tables/wx_micro.tex, tables/wx_maker.tex, figures/fig_wx_prelim.pdf, figures/fig_wx_basis.pdf, out/wx_micro_*.csv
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

OFFS = [-60, -30, -10, -2, 0, 2, 5, 10, 15, 30, 60, 120]


def slope(d, col, x="dp"):
    return np.polyfit(d[x], d[col], 1)[0]


def main():
    P.style()
    import matplotlib.pyplot as plt
    res = {}
    # ---------------- NBM release lag
    u = pd.read_parquet(OW / "update_lag.parquet").reset_index(drop=True)
    lag = []
    for w in ("pre[-120,-5]", "post[0,15]", "post[15,60]", "post[60,180]"):
        b = slope(u, w)
        lo, hi = P.cluster_boot(u, lambda z: slope(z, w), "event_ticker", n=1000)
        lag.append({"window": w, "slope": b, "lo": lo, "hi": hi, "mean_abs_dmid_c": 100 * u[w].abs().mean()})
    lag = P.record("wx_micro_update_lag", lag)
    print(f"update lag: {len(u)} run-bracket pairs, {u.event_ticker.nunique()} events\n", lag.round(3))
    res["lag_pairs"], res["lag_events"] = len(u), u.event_ticker.nunique()

    # ---------------- preliminary CLI event study (high ladders)
    e = pd.read_parquet(OW / "cli_partial_event.parquet")
    e = e[e.kind == "high"].reset_index(drop=True)
    path = []
    for o in OFFS:
        lo, hi = P.boot_mean(e[f"mid{o}"].values)
        path.append({"min": o, "mid": e[f"mid{o}"].mean(), "lo": lo, "hi": hi, "median": e[f"mid{o}"].median()})
    path = P.record("wx_micro_prelim_path", path)
    ylo, yhi = P.wilson(e.y.sum(), len(e))
    print(f"prelim: {len(e)} events; realised {e.y.mean():.3f} [{float(ylo):.3f},{float(yhi):.3f}]\n", path.round(3))
    tr = []
    for o in (2, 5, 15):
        px = e[f"ask{o}"]
        ok = (px < 1) & (px > 0)
        g = e[ok].assign(pnl=e.y[ok] - px[ok] - P.kalshi_taker_fee(px[ok]))
        lo, hi = P.boot_mean(g.pnl.values)
        tr.append({"delay_min": o, "n": len(g), "share_offered": ok.mean(), "ask": px[ok].mean(), "pnl_c": 100 * g.pnl.mean(),
                   "lo_c": 100 * lo, "hi_c": 100 * hi})
    tr = P.record("wx_micro_prelim_trade", tr)
    print(tr.round(3))
    # robustness (referee M1): per-event median, without the single largest |P&L| fill, share already near-certain
    ex = []
    for o in (2, 5, 15):
        px = e[f"ask{o}"]
        ok = (px < 1) & (px > 0)
        pnl = 100 * (e.y[ok] - px[ok] - P.kalshi_taker_fee(px[ok]))
        big = pnl.abs().idxmax()
        lo2, hi2 = P.boot_mean(pnl.drop(big).values)
        ex.append({"delay_min": o, "n": len(pnl), "median_c": pnl.median(), "mean_ex_largest_c": pnl.drop(big).mean(),
                   "lo_ex": lo2, "hi_ex": hi2, "largest_c": pnl[big], "n_neg": int((pnl < 0).sum()),
                   "signflip_p": P.signflip_p(pnl.values)})
        if o == 2:
            P.dump_events("prelim_cli_2min", e[ok].assign(pnl=pnl / 100, cost=px[ok]))
    ex = P.record("wx_micro_prelim_robust", ex)
    print(ex.round(3))
    res.update(prelim_share_ge99_m60=(e["mid-60"] >= 0.99).mean(), prelim_share_ge99_0=(e.mid0 >= 0.99).mean(),
               prelim_share_ge99_120=(e.mid120 >= 0.99).mean(), prelim_median_mid0=e.mid0.median(),
               prelim_failures=int((e.y == 0).sum()), prelim_as_of_4pm=int((e.as_of == "4:00 PM").sum()))
    print({k: v for k, v in res.items() if k.startswith("prelim")})
    res.update(prelim_n=len(e), prelim_y=e.y.mean(), prelim_mid0=e.mid0.mean(), prelim_mid_m60=e["mid-60"].mean(),
               prelim_mid_p120=e.mid120.mean(), prelim_recv_lag=e.recv_lag_min.median())

    # ---------------- maker simulation (referee M3): three quoting rules x time-to-live
    variants = [("naive", "Inside spread, both sides (model-free)", "maker_live6.parquet"),
                ("model", "Inside spread, model-favoured side only", "maker_live6_model.parquet"),
                ("fair", "Around model fair value (plan H-W4)", "maker_live6_fair.parquet")]
    mk = []
    for key, lab, f in variants:
        m = pd.read_parquet(OW / f)
        for ttl, tl in ((15, "15 min"), (60, "60 min"), (np.inf, "to close")):
            row = {"variant": key, "label": lab, "ttl": tl, "orders": len(m), "events": m.event_ticker.nunique()}
            for fl in ("opt", "pes"):
                filled = (m[f"fill_{fl}"] == 1) & (m[f"dt_{fl}"] <= ttl)
                h = m[filled].reset_index(drop=True)
                lo, hi = P.cluster_boot(h, lambda z: z.pnl_c.mean(), "event_ticker", n=1000)
                row.update({f"fill_{fl}": filled.mean(), f"pnl_{fl}": h.pnl_c.mean(), f"lo_{fl}": lo, f"hi_{fl}": hi,
                            f"mk60_{fl}": 100 * h[f"mk_{fl}"].mean()})
                if fl == "pes":
                    row["signflip_p"] = P.signflip_p(h.groupby("event_ticker").pnl_c.sum().values)
                    if key == "fair" and tl == "to close":
                        P.dump_events("maker_fair_close", h.assign(pnl=h.pnl_c / 100), cost=None)
            mk.append(row)
    mk = P.record("wx_micro_maker", mk)
    print(mk.round(3).to_string(index=False))
    by_city = []
    m = pd.read_parquet(OW / "maker_live6_fair.parquet")
    for c_, g in m.groupby("series"):
        h = g[g.fill_pes == 1]
        by_city.append({"series": c_, "orders": len(g), "fills": len(h), "pnl_pes": h.pnl_c.mean()})
    P.record("wx_micro_maker_fair_by_city", by_city)
    lines, last = [], None
    for q in mk.itertuples():
        if last is not None and q.variant != last:
            lines.append("\\addlinespace")
        lines.append(f"{q.label if q.variant != last else ''} & {q.ttl} & {q.orders:,} & "
                     f"{100*q.fill_opt:.0f} & {P.fmt(q.pnl_opt, 2, True)} & {P.ci(q.lo_opt, q.hi_opt)} & "
                     f"{100*q.fill_pes:.0f} & {P.fmt(q.pnl_pes, 2, True)} & {P.ci(q.lo_pes, q.hi_pes)} & "
                     f"{P.fmt(q.mk60_pes, 2, True)} \\\\".replace("& -", "& $-$"))
        last = q.variant
    body = ("\\begin{tabular}{@{}llrrrcrrcr@{}}\n\\toprule\n & Time & & \\multicolumn{3}{c}{Optimistic fill} & "
            "\\multicolumn{4}{c}{Pessimistic fill} \\\\\n\\cmidrule(lr){4-6}\\cmidrule(lr){7-10}\n"
            "Quoting rule & to live & Orders & Fill \\% & P\\&L & 95\\% CI & Fill \\% & P\\&L & 95\\% CI & Markout \\\\\n\\midrule\n"
            + "\n".join(lines) + "\n\\bottomrule\n\\end{tabular}\n")
    P.write_tex("wx_maker", body)

    # ---------------- cross-venue basis
    b = pd.read_parquet(OW / "basis_market.parquet")
    b["mid_n"] = b.mid / b.groupby(["event_ticker", "h"]).mid.transform("sum")
    b["hb"] = pd.cut(b.h, [-7, 0, 8, 12, 17], labels=["D$-$1 18--24h", "D 00--08h", "D 08--12h", "D 12--16h"])
    bs = []
    for hb, g in b.groupby("hb", observed=True):
        g = g.reset_index(drop=True)
        row = {"block": hb, "n": len(g), "events": g.event_ticker.nunique()}
        for c in ("mid_n", "fair_poly", "naive_poly"):
            row[c] = P.logloss(g[c], g.y).mean()
        g["dd"] = P.logloss(g.fair_poly, g.y) - P.logloss(g.mid_n, g.y)
        row["d_lo"], row["d_hi"] = P.cluster_boot(g, lambda z: z.dd.mean(), "event_ticker", n=500)
        row["d"] = g.dd.mean()
        bs.append(row)
    bs = P.record("wx_micro_basis", bs)
    print(bs.round(4))
    tk = []
    for thr in (0.05, 0.08, 0.12):
        legs = []
        for side in ("yes", "no"):
            px = b.ask if side == "yes" else 1 - b.bid
            fair = b.fair_poly if side == "yes" else 1 - b.fair_poly
            pay = b.y if side == "yes" else 1 - b.y
            s = fair - px - P.kalshi_taker_fee(px) >= thr
            legs.append(b[s].assign(pnl=pay[s] - px[s] - P.kalshi_taker_fee(px[s]), side=side))
        x = pd.concat(legs).sort_values("h").groupby(["ticker", "side"]).head(1).reset_index(drop=True)
        if thr == 0.05:
            P.dump_events("basis_5c", x.assign(cost=np.where(x.side == "yes", x.ask, 1 - x.bid)))
        lo, hi = P.cluster_boot(x, lambda z: z.pnl.mean(), "event_ticker", n=1000)
        tk.append({"edge": thr, "n": len(x), "events": x.event_ticker.nunique(), "pnl_c": 100 * x.pnl.mean(),
                   "lo_c": 100 * lo, "hi_c": 100 * hi})
    tk = P.record("wx_micro_basis_taker", tk)
    print(tk.round(3))
    res.update(basis_events=b.event_ticker.nunique(), basis_rows=len(b))
    # does the hourly-METAR definition reproduce Polymarket's resolved bracket? (referee 4.8)
    from common import WD
    pm = pd.read_parquet(WD / "polymarket" / "markets.parquet")
    bd = pd.read_parquet(OW / "basis_daily.parquet")
    ic = {"miami": "KMIA", "austin": "KAUS", "los-angeles": "KLAX", "denver": "KDEN"}
    w = pm[(pm.final_yes.astype(int) == 1) & pm.city.isin(ic)].copy()
    w["icao"], w["date"] = w.city.map(ic), pd.to_datetime(w.date)
    w = w.merge(bd.assign(date=pd.to_datetime(bd.date))[["icao", "date", "M_hi", "high"]], on=["icao", "date"])
    w["metar_ok"] = (w.lo <= w.M_hi) & (w.hi >= w.M_hi)
    w["cli_ok"] = (w.lo <= w.high) & (w.hi >= w.high)
    rep = w.groupby("city")[["metar_ok", "cli_ok"]].mean().assign(n=w.groupby("city").size())
    P.record("wx_micro_poly_reproduction", rep.reset_index())
    print(rep.round(3))
    res.update(poly_rep_n=len(w), poly_rep_metar=w.metar_ok.mean(), poly_rep_cli=w.cli_ok.mean())

    # ---------------- late-day longshots: exploratory sample vs pre-registered holdout
    late = []
    for tag in ("explore", "holdout"):
        s = pd.read_parquet(OW / f"late_calib_{tag}.parquet")
        g = s[(s.mid > 0.02) & (s.mid <= 0.10) & (s.hh >= 16)].sort_values("hh").groupby("ticker").head(1)
        g = g.reset_index(drop=True)
        lo, hi = P.cluster_boot(g, lambda z: z.r_yes.mean(), "event_ticker", n=1000)
        late.append({"sample": tag, "series": ",".join(sorted(s.series.unique())), "brackets": len(g),
                     "events": g.event_ticker.nunique(), "mid": g.mid.mean(), "ask": g.ask_c.mean(), "yes": g.y.mean(),
                     "pnl_c": 100 * g.r_yes.mean(), "lo_c": 100 * lo, "hi_c": 100 * hi})
        for ser, gg in g.groupby("series"):
            late.append({"sample": f"{tag}:{ser}", "brackets": len(gg), "events": gg.event_ticker.nunique(),
                         "mid": gg.mid.mean(), "yes": gg.y.mean(), "pnl_c": 100 * gg.r_yes.mean()})
        if tag == "holdout":
            P.dump_events("late_holdout", g.assign(pnl=g.r_yes, cost=g.ask_c))
    late = P.record("wx_micro_late", late)
    print(late.round(3).to_string(index=False))
    # power of the holdout (referee M12): chance of 0 hits in n brackets if the exploratory hit rate were true
    ex_, ho_ = late.set_index("sample").loc["explore"], late.set_index("sample").loc["holdout"]
    res["late_p0_if_explore"] = (1 - ex_.yes) ** int(ho_.brackets)
    res["late_explore_yes"] = ex_.yes
    print(f"P(0/{int(ho_.brackets)} | hit rate {ex_.yes:.3f}) = {res['late_p0_if_explore']:.3f}")
    # definitional explanation of late-day mispricing (referee M12): on days when the CLI high and the hourly-METAR
    # maximum fall in different brackets, does the ladder price the METAR bracket (Polymarket's definition)?
    lc = pd.concat([pd.read_parquet(OW / f"late_calib_{t}.parquet") for t in ("explore", "holdout")])
    bd = pd.read_parquet(OW / "basis_daily.parquet")
    bd["cli"] = bd.icao.str[1:]
    lc = lc.merge(bd[["cli", "date", "M_hi", "high"]], on=["cli", "date"], how="inner")
    lc = lc[lc.hh >= 17].copy()
    lc["inM"] = (lc.lo <= lc.M_hi) & (lc.hi >= lc.M_hi)
    lc["inC"] = (lc.lo <= lc.high) & (lc.hi >= lc.high)
    dis = lc.groupby("event_ticker").apply(lambda g: bool((g.inM != g.inC).any()))
    lc["disagree"] = lc.event_ticker.map(dis)
    lc["grp"] = np.select([lc.inM & lc.inC, lc.inM & ~lc.inC, ~lc.inM & lc.inC], ["both", "METAR only", "CLI only"],
                          "neither")
    mc = []
    for (dg, gr), g in lc.groupby(["disagree", "grp"]):
        g = g.reset_index(drop=True)
        lo, hi = P.cluster_boot(g, lambda z: z.mid.mean(), "event_ticker", n=1000) if g.event_ticker.nunique() > 1 else (np.nan, np.nan)
        mc.append({"disagree_day": dg, "bracket": gr, "snapshots": len(g), "events": g.event_ticker.nunique(),
                   "mid": g.mid.mean(), "mid_lo": lo, "mid_hi": hi, "yes": g.y.mean()})
    mc = P.record("wx_micro_late_metar", mc)
    print(mc.round(3).to_string(index=False))
    fav = lc[(lc.mid > 0.93) & (lc.mid <= 0.97)]
    res.update(late_events_17h=lc.event_ticker.nunique(), late_disagree_events=int(dis.sum()),
               late_fav_n=len(fav), late_fav_yes=fav.y.mean(), late_fav_events=fav.event_ticker.nunique(),
               late_fav_fail_events=fav[fav.y == 0].event_ticker.nunique(),
               late_fav_fail_top_event_share=(fav[fav.y == 0].event_ticker.value_counts().iloc[0] / max((fav.y == 0).sum(), 1)))
    print({k: v for k, v in res.items() if k.startswith("late")})

    # ---------------- combined table of the small mechanical tests
    L = lag.set_index("window")
    T = tk.set_index("edge")
    LT = late.set_index("sample")
    PR = tr.set_index("delay_min")
    def lr(key, lab, first=""):
        return (first, lab, "", f"{L.loc[key, 'slope']:+.3f}", P.ci(L.loc[key, 'lo'], L.loc[key, 'hi'], 3))

    def pr(d, lab):
        return ("", lab, f"{int(PR.loc[d, 'n'])}", f"{PR.loc[d, 'pnl_c']:+.2f}", P.ci(PR.loc[d, 'lo_c'], PR.loc[d, 'hi_c'], 2))

    PX = ex.set_index("delay_min")

    def prx(d, lab):
        return ("", lab, f"{int(PX.loc[d, 'n']) - 1}", f"{PX.loc[d, 'mean_ex_largest_c']:+.2f}",
                P.ci(PX.loc[d, 'lo_ex'], PX.loc[d, 'hi_ex'], 2))

    def br(e):
        return ("", f"edge $\\geq$ {int(round(100 * e))}\\textcent", f"{int(T.loc[e, 'n'])}", f"{T.loc[e, 'pnl_c']:+.2f}",
                P.ci(T.loc[e, 'lo_c'], T.loc[e, 'hi_c'], 2))

    def lt(s, lab):
        r_ = LT.loc[s]
        lo_, hi_ = r_.lo_c, r_.hi_c
        if r_.yes == 0:  # zero hits: the event bootstrap is degenerate; exact Clopper-Pearson for the hit rate
            from scipy import stats as _st
            lo_, hi_ = r_.pnl_c, r_.pnl_c + 100 * _st.beta.ppf(0.975, 1, int(r_.brackets))
            lab += "$^{\\ast}$"
        return ("", lab, f"{int(r_.brackets)}", f"{r_.pnl_c:+.2f}", P.ci(lo_, hi_, 2))

    blocks = [
        [("\\multicolumn{5}{@{}l}{\\emph{(a) NBM release: slope of mid change on model-probability change "
          f"({res['lag_pairs']:,} pairs, {res['lag_events']} events)}}}}",)] +
        [lr("pre[-120,-5]", "$-120$ to $-5$ min (placebo)"), lr("post[0,15]", "0 to $+15$ min"),
         lr("post[15,60]", "$+15$ to $+60$ min"), lr("post[60,180]", "$+60$ to $+180$ min")],
        [("\\multicolumn{5}{@{}l}{\\emph{(b) Preliminary CLI: buy the implied bracket at the ask, hold to settlement "
          "(\\textcent/contract)}}",)] + [pr(2, "$+2$ min after issuance"), pr(5, "$+5$ min"), pr(15, "$+15$ min"),
                                         prx(2, "$+2$ min, excluding the largest fill")],
        [("\\multicolumn{5}{@{}l}{\\emph{(c) Cross-venue basis: Kalshi taker toward the Polymarket-implied "
          "probability (\\textcent/contract)}}",)] + [br(0.05), br(0.08), br(0.12)],
        [("\\multicolumn{5}{@{}l}{\\emph{(d) Late longshots: buy YES on 2--10\\textcent{} brackets from 16h "
          "(\\textcent/contract)}}",)] +
        [lt("explore", "exploratory sample (NY, CHI, MIA, LAX)"), lt("holdout", "planned holdout (AUS, DEN)")],
    ]
    lines = []
    for i, b_ in enumerate(blocks):
        if i:
            lines.append("\\addlinespace")
        for r in b_:
            lines.append((r[0] if len(r) == 1 else " & ".join(r).replace("& -", "& $-$")) + " \\\\")
    P.write_tex("wx_lag", "\\begin{tabular}{@{}llrrc@{}}\n\\toprule\n & Window / rule & $n$ & Estimate & 95\\% CI \\\\\n"
                "\\midrule\n" + "\n".join(lines) + "\n\\bottomrule\n\\end{tabular}\n")
    P.record("wx_micro_summary", [res])

    # ---------------- figure: preliminary CLI event study + basis by hour block
    fig, ax = plt.subplots(1, 2, figsize=(P.TEXTWIDTH, 2.3), gridspec_kw={"width_ratios": [1.15, 1]})
    a = ax[0]
    a.fill_between(path["min"], path.lo, path.hi, color=P.C1, alpha=0.18, lw=0)
    a.plot(path["min"], path.mid, "-o", color=P.C1, ms=3, label="Mean mid, bracket implied by preliminary CLI")
    a.axhline(e.y.mean(), color=P.C2, ls="--", lw=1.0, label=f"Realised frequency ({e.y.mean():.2f})")
    a.axvline(0, color=P.INK, lw=0.6)
    a.set_xlabel("Minutes from NWS issuance of the preliminary CLI")
    a.set_ylabel("Mid of implied bracket")
    a.set_ylim(0.85, 1.005)
    a.set_xticks([-60, -30, 0, 30, 60, 90, 120])
    a.legend(loc="lower right", fontsize=6.3, frameon=False, bbox_to_anchor=(1.0, 0.0))
    P.panel_label(a, "A")
    a = ax[1]
    xs = np.arange(len(bs))
    for j, (c, lab, col, mkk) in enumerate((("mid_n", "Kalshi mid (normalised)", P.C1, "o"),
                                            ("fair_poly", "Polymarket-implied, mapped to CLI", P.C2, "s"),
                                            ("naive_poly", "Polymarket, label-matched", P.GREY, "^"))):
        a.plot(xs, bs[c], marker=mkk, color=col, label=lab, lw=1.0)
    a.set_xticks(xs)
    a.set_xticklabels([str(s).replace("$-$", "−").replace("--", "–") for s in bs.block], fontsize=6.8)
    a.set_ylabel("Log loss per Kalshi bracket")
    a.set_xlabel("Hour block (station LST)")
    a.legend(loc="upper left", fontsize=6.3)
    P.panel_label(a, "B")
    fig.tight_layout(w_pad=1.4)
    P.savefig(fig, "fig_wx_prelim_basis")


if __name__ == "__main__":
    main()
