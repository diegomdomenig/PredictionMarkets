"""Section 5.4: Rotten Tomatoes ladders (Kalshi KXRT and legacy per-film series): calibration by horizon and the
'tails are overpriced once the score is public' pattern, with honest small-sample bounds.

    .venv/Scripts/python papers/public-settlement/code/nc/rt_calibration.py report
    .venv/Scripts/python papers/public-settlement/code/rt_analysis.py

Reads out/nc/rt_snapshots.parquet (strike x horizon quotes measured from the SCHEDULED expiration) and
out/nc/rt_rules.csv (pre-registered tail rules, T4). No Rotten Tomatoes data are used: this is a pure
calibration test of the ladder.
Outputs: figures/fig_rt.pdf, tables/rt_tails.tex, out/rt_*.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pscommon as P  # noqa: E402

ONC = P.OUT / "nc"


def cp_upper(k, n, a=0.05):
    """One-sided (1 - a) Clopper-Pearson upper bound (referee M4: the first version returned the 97.5% bound)."""
    return 1.0 if k >= n else stats.beta.ppf(1 - a, k + 1, n - k)


def main():
    P.style()
    import matplotlib.pyplot as plt
    s = pd.read_parquet(ONC / "rt_snapshots.parquet")
    d = s[s.two_sided].copy()
    print(f"{s.event_ticker.nunique()} films, {s.ticker.nunique()} strikes, two-sided snapshots {len(d)}")
    bins = [0, .05, .1, .2, .35, .5, .65, .8, .9, .95, 1]
    d["b"] = pd.cut(d.mid, bins)
    cal = d.groupby(["h", "b"], observed=True).agg(n=("y", "size"), k=("y", "sum"), mid=("mid", "mean"),
                                                   films=("event_ticker", "nunique")).reset_index()
    lo, hi = P.wilson(cal.k, cal.n)
    cal["yes"], cal["lo"], cal["hi"] = cal.k / cal.n, lo, hi
    P.record("rt_calibration", cal.astype({"b": str}))
    sl = []
    for (h, st), g in d.groupby(["h", "set"]):
        b, a = P.platt(g.mid, g.y)
        ci = P.cluster_boot(g.reset_index(drop=True), lambda z: P.platt(z.mid, z.y)[0], "event_ticker", n=300)
        sl.append({"h": h, "set": st, "n": len(g), "films": g.event_ticker.nunique(), "platt": b, "lo": ci[0], "hi": ci[1],
                   "brier": ((g.mid - g.y) ** 2).mean(), "mean_mid": g.mid.mean(), "mean_y": g.y.mean()})
    sl = P.record("rt_platt", sl)
    print(sl.round(3).to_string(index=False))

    # tails 1-3 days out: pooled, one observation per strike (the earliest of 3d/1d in which it qualifies)
    tails = []
    t13 = d[d.h.isin(["3d", "1d"])].copy()
    t13["ord"] = t13.h.map({"3d": 0, "1d": 1})
    for lab, lo_, hi_, side in (("Favourites, mid 0.90--0.97", 0.90, 0.97, "yes"), ("Longshots, mid 0.03--0.10", 0.03, 0.10, "no")):
        g = t13[(t13.mid >= lo_) & (t13.mid < hi_)].sort_values("ord").groupby("ticker").head(1)
        for st in ("train", "test", "all"):
            gg = g if st == "all" else g[g.set == st]
            win = gg.y if side == "yes" else 1 - gg.y
            cost = gg.ask if side == "yes" else 1 - gg.bid
            fee = P.kalshi_taker_fee(cost)
            losers = int((win == 0).sum())
            films = gg.event_ticker.nunique()
            film_loss = int(gg.assign(w=win).groupby("event_ticker").w.min().eq(0).sum())
            be_miss = 1 - (cost + fee).mean()          # break-even miss rate per contract at the average cost
            tails.append({"tail": lab, "set": st, "strikes": len(gg), "films": films, "mean_mid": gg.mid.mean(),
                          "implied_win": (gg.mid if side == "yes" else 1 - gg.mid).mean(), "realised_win": win.mean(),
                          "losers": losers, "films_with_loss": film_loss, "cp_upper_miss_strike": cp_upper(losers, len(gg)),
                          "cp_upper_miss_film": cp_upper(film_loss, films), "breakeven_miss": be_miss,
                          "pnl_c": 100 * (win - cost - fee).mean(), "avg_cost": cost.mean(),
                          # exact one-sided p of observing <= `losers` misses if the true miss rate were break-even:
                          # strikes independent (n = strikes) and fully dependent within film (n = films)
                          "p_exact_strike": stats.binom.cdf(losers, len(gg), be_miss),
                          "p_exact_film": stats.binom.cdf(film_loss, films, be_miss)})
            if st == "test" and side == "yes":
                P.dump_events("rt_favourites", gg.assign(pnl=win - cost - fee, cost=cost))
    tails = P.record("rt_tails", tails)
    print(tails.round(4).to_string(index=False))
    rules = pd.read_csv(ONC / "rt_rules.csv")
    print(rules[rules.h.isin(["1d", "3d"])].round(3).to_string(index=False))
    print(f"rule grid in rt_rules.csv: {len(rules)} cells ({rules.h.nunique()} horizons)")
    P.record("rt_grid", [{"cells": len(rules), "horizons": rules.h.nunique()}])

    # ---------------- figure: calibration at 7d, 3d, 1d (train+test pooled), Wilson 95% intervals
    fig, ax = plt.subplots(1, 3, figsize=(P.TEXTWIDTH, 2.3), sharey=True)
    for i, h in enumerate(["7d", "3d", "1d"]):
        a = ax[i]
        g = cal[(cal.h == h) & (cal.n >= 8)]
        a.plot([0, 1], [0, 1], color=P.LIGHT, lw=0.8, zorder=0)
        a.errorbar(g.mid, g.yes, yerr=[(g.yes - g.lo).clip(lower=0), (g.hi - g.yes).clip(lower=0)], fmt="o", color=P.C1,
                   ms=3.5, lw=0.8, capsize=0)
        q = sl[sl.h == h]
        txt = "\n".join(f"{r.set}: slope {r.platt:.2f} [{r.lo:.2f}, {r.hi:.2f}]" for r in q.itertuples())
        a.text(0.97, 0.04, txt, transform=a.transAxes, ha="right", va="bottom", fontsize=6.2)
        a.set_title({"7d": "7 days before settlement", "3d": "3 days before", "1d": "1 day before"}[h], fontsize=8)
        a.set_xlabel("Kalshi mid")
        a.set_xlim(0, 1)
        a.set_ylim(0, 1.02)
        a.set_aspect("equal")
    ax[0].set_ylabel("Realised frequency")
    fig.tight_layout(w_pad=0.8)
    P.savefig(fig, "fig_rt")

    # ---------------- table
    lines = []
    for q in tails.itertuples():
        lines.append(f"{q.tail if q.set == 'train' else ''} & {q.set} & {q.strikes} & {q.films} & {q.implied_win:.3f} & "
                     f"{q.realised_win:.3f} & {q.losers} & {q.cp_upper_miss_strike:.3f} & {q.breakeven_miss:.3f} & "
                     f"{P.fmt(q.pnl_c, 2, True)} \\\\")
        if q.set == "all":
            lines.append("\\addlinespace")
    body = ("\\begin{tabular}{llrrrrrrrr}\n\\toprule\n & & & & \\multicolumn{2}{c}{Win rate} & & \\multicolumn{2}{c}{Miss rate} & \\\\\n"
            "\\cmidrule(lr){5-6}\\cmidrule(lr){8-9}\nTail (1--3 days out) & Period & Strikes & Films & Implied & Realised & Losses & "
            "95\\% upper$^{a}$ & Break-even & P\\&L (\\textcent) \\\\\n\\midrule\n" + "\n".join(lines[:-1]) + "\n\\bottomrule\n\\end{tabular}\n")
    P.write_tex("rt_tails", body)


if __name__ == "__main__":
    main()
