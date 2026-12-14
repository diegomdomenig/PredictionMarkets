"""In-play jumps: event-study price paths and returns to taker fills after the jump (work/jumps.parquet,
work/jump_fills.parquet).

Two classifications (see s06): ex post, by the ESPN score change from t-60 s to t+180 s (descriptive only: the
classes are selected on the future, so moves inside the window are partly mechanical; we report the drift after
the window, +180 -> +600 s); and early, by the score change from t-60 s to t+30 s, with paths and taker fills
measured after +30 s.

Outputs: figures/fig_jumps.pdf, tables/tab_jumps.tex (ex post), tables/tab_jumps_early.tex (early),
         work/jumps_*.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import style
from common import FIGS, SERIES, SOCCER, TABLES, WORK, boot_ratio

GROUP = {s: ("soccer" if s in SOCCER else "mlb" if s == "KXMLBGAME" else "us") for s in SERIES}
GLAB = {"us": "US clock sports", "mlb": "MLB", "soccer": "Soccer"}
OFFS = [-60, -30, -10, 0, 5, 10, 20, 30, 60, 120, 180, 300, 600]


def main():
    j = pd.read_parquet(WORK / "jumps.parquet")
    j["grp"] = j.series.map(GROUP)
    j = j[j.conf != "unknown"]
    # signed path relative to the pre-jump VWAP, cents
    for d in OFFS:
        j[f"s{d}"] = 100 * j.dir * (j[f"p{d}"] - j.ref)
    j["strig"] = 100 * j.dir * (j.px_trig - j.ref)
    j["s180to600"] = j.s600 - j.s180
    j["s30to600"] = j.s600 - j.s30
    cnt = j.groupby(["grp", "conf"]).size().unstack()
    cnt.to_csv(WORK / "jumps_counts.csv")
    print(cnt)
    print("ESPN lag (s) of confirmed soccer goals:", j[(j.grp == "soccer") & (j.conf == "confirmed")].espn_lag.describe())
    lag = j[(j.grp == "soccer") & (j.conf == "confirmed")].espn_lag.dropna()
    pd.Series(dict(n=len(lag), median=lag.median(), p25=lag.quantile(.25), p75=lag.quantile(.75),
                   share_after=(lag > 0).mean())).to_csv(WORK / "jumps_espn_lag.csv")

    rows = []
    for (g, c), x in j.groupby(["grp", "conf"]):
        ev = x.groupby("event_ticker")
        for d in OFFS + ["trig", "180to600", "30to600"]:
            col = f"s{d}"
            e = ev[col].agg(["sum", "count"])
            e = e[e["count"] > 0]
            est, lo, hi = boot_ratio(e["sum"].values, e["count"].values, n=400, seed=41)
            rows.append(dict(grp=g, conf=c, d=d, mean=est, lo=lo, hi=hi, n=int(e["count"].sum())))
    path = pd.DataFrame(rows)
    path.to_csv(WORK / "jumps_path.csv", index=False)
    print(path[path.d.isin([0, 60, 600, "trig"])].to_string())

    # early classification (score at +30 s): paths after +30 s
    je = j[j.conf30 != "unknown"]
    cnt30 = je.groupby(["grp", "conf30"]).size().unstack()
    cnt30.to_csv(WORK / "jumps_counts_early.csv")
    rows = []
    for (g, c), x in je.groupby(["grp", "conf30"]):
        ev = x.groupby("event_ticker")
        for d in (30, 600, "30to600"):
            e = ev[f"s{d}"].agg(["sum", "count"])
            e = e[e["count"] > 0]
            est, lo, hi = boot_ratio(e["sum"].values, e["count"].values, n=400, seed=44)
            rows.append(dict(grp=g, conf30=c, d=d, mean=est, lo=lo, hi=hi, n=int(e["count"].sum())))
    path30 = pd.DataFrame(rows)
    path30.to_csv(WORK / "jumps_path_early.csv", index=False)

    # taker fills
    f = pd.read_parquet(WORK / "jump_fills.parquet")
    f["grp"] = f.series.map(GROUP)
    f = f[f.conf != "unknown"]
    rows = []
    win = f[f.delay.isin(["015-030s", "030-060s", "060-120s"])]
    for keys, x in win.groupby(["grp", "conf", "direction", "split"]):
        ev = x.groupby("event_ticker")[["pnl", "cost", "n"]].sum()
        est, lo, hi = boot_ratio(ev.pnl.values, ev.cost.values, seed=42)
        rows.append(dict(zip(["grp", "conf", "direction", "split"], keys), games=len(ev), trades=int(ev.n.sum()),
                         usd=ev.cost.sum(), ret=est, lo=lo, hi=hi))
    tf = pd.DataFrame(rows)
    tf.to_csv(WORK / "jumps_fills_15_120.csv", index=False)
    rows = []
    w30 = f[f.delay.isin(["030-060s", "060-120s"]) & (f.conf30 != "unknown")]
    for keys, x in w30.groupby(["grp", "conf30", "direction", "split"]):
        ev = x.groupby("event_ticker")[["pnl", "cost", "n"]].sum()
        est, lo, hi = boot_ratio(ev.pnl.values, ev.cost.values, seed=45)
        rows.append(dict(zip(["grp", "conf30", "direction", "split"], keys), games=len(ev), trades=int(ev.n.sum()),
                         usd=ev.cost.sum(), ret=est, lo=lo, hi=hi))
    tf30 = pd.DataFrame(rows)
    tf30.to_csv(WORK / "jumps_fills_early_30_120.csv", index=False)
    print(tf.to_string())
    rows = []
    for keys, x in f.groupby(["grp", "direction", "delay"]):
        ev = x.groupby("event_ticker")[["pnl", "cost"]].sum()
        est, lo, hi = boot_ratio(ev.pnl.values, ev.cost.values, n=400, seed=43)
        rows.append(dict(zip(["grp", "direction", "delay"], keys), ret=est, lo=lo, hi=hi, usd=ev.cost.sum()))
    fd = pd.DataFrame(rows)
    fd.to_csv(WORK / "jumps_fills_delay.csv", index=False)
    print(fd.to_string())

    # table (ex post, descriptive): counts, path, and drift after the classification window
    pc = lambda p, d: f"{p.loc[d, 'mean']:+.1f}"  # noqa: E731
    pci = lambda p, d: f"{p.loc[d, 'mean']:+.1f} [{p.loc[d, 'lo']:+.1f}, {p.loc[d, 'hi']:+.1f}]"  # noqa: E731
    lines = [r"\begin{tabular}{l l r r r r r r}", r"\toprule",
             r"Sport & ESPN score, $-$60 to +180 s & \multicolumn{1}{c}{Jumps} & "
             r"\multicolumn{4}{c}{Price move in jump direction (\textcent)} & \multicolumn{1}{c}{Drift after window} \\",
             r"\cmidrule(lr){4-7} \cmidrule(lr){8-8}",
             r" & & & \multicolumn{1}{c}{Trigger} & \multicolumn{1}{c}{+60 s} & \multicolumn{1}{c}{+180 s} & "
             r"\multicolumn{1}{c}{+600 s} & \multicolumn{1}{c}{+180 to +600 s} \\", r"\midrule"]
    for g in ("us", "mlb", "soccer"):
        for i, c in enumerate(("confirmed", "unconfirmed", "contradicted")):
            p = path[(path.grp == g) & (path.conf == c)].set_index("d")
            lines.append(f"{GLAB[g] if i == 0 else ''} & {c} & {int(cnt.loc[g, c]):,} & {pc(p, 'trig')} & {pc(p, 60)} & "
                         f"{pc(p, 180)} & {pc(p, 600)} & {pci(p, '180to600')} \\\\")
        if g != "soccer":
            lines.append(r"\addlinespace")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_jumps.tex").write_text("\n".join(lines))

    # table (early classification at +30 s): path after +30 s and taker fills 30-120 s, 2026 games
    lines = [r"\begin{tabular}{l l r r r r r}", r"\toprule",
             r"Sport & ESPN score, $-$60 to +30 s & \multicolumn{1}{c}{Jumps} & \multicolumn{2}{c}{Price move after +30 s (\textcent)} & "
             r"\multicolumn{2}{c}{Taker return, fills 30--120 s after (2026, \%)} \\",
             r"\cmidrule(lr){4-5} \cmidrule(lr){6-7}",
             r" & & & \multicolumn{1}{c}{Level at +30 s} & \multicolumn{1}{c}{+30 to +600 s} & "
             r"\multicolumn{1}{c}{With jump} & \multicolumn{1}{c}{Against jump} \\", r"\midrule"]
    for g in ("us", "mlb", "soccer"):
        for i, c in enumerate(("confirmed", "unconfirmed", "contradicted")):
            p = path30[(path30.grp == g) & (path30.conf30 == c)].set_index("d")
            cells = []
            for dr in ("with", "against"):
                r = tf30[(tf30.grp == g) & (tf30.conf30 == c) & (tf30.direction == dr) & (tf30.split == "test")]
                cells.append(f"{100 * r.iloc[0].ret:+.1f} [{100 * r.iloc[0].lo:+.1f}, {100 * r.iloc[0].hi:+.1f}]"
                             if len(r) and r.iloc[0].games >= 30 else "--")
            lines.append(f"{GLAB[g] if i == 0 else ''} & {c} & {int(cnt30.loc[g, c]):,} & {pc(p, 30)} & "
                         f"{pci(p, '30to600')} & {cells[0]} & {cells[1]} \\\\")
        if g != "soccer":
            lines.append(r"\addlinespace")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_jumps_early.tex").write_text("\n".join(lines))

    style.setup()
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_W, 2.6), sharey=True)
    xs = [d for d in OFFS if d >= -60]
    for ax, g in zip(axes, ("us", "mlb", "soccer")):
        for i, c in enumerate(("confirmed", "unconfirmed", "contradicted")):
            p = path[(path.grp == g) & (path.conf == c) & path.d.isin(xs)].copy()
            p["d"] = p.d.astype(int)
            p = p.sort_values("d")
            xx = np.sign(p.d) * np.sqrt(np.abs(p.d))
            ax.fill_between(xx, p.lo, p.hi, color=style.PALETTE[i], alpha=0.18, lw=0)
            ax.plot(xx, p["mean"], marker=style.MARKERS[i], ls=style.LINES[i], color=style.PALETTE[i], ms=2.8,
                    label=f"{c.capitalize()} (ESPN score, ex post)")
        style.hline(ax)
        ax.axvline(0, color=style.GREY, lw=0.5, ls=":")
        ax.axvspan(0, np.sqrt(180), color=style.GREY, alpha=0.08, lw=0)
        tk = [-60, -10, 0, 10, 60, 180, 600]
        ax.set_xticks(np.sign(tk) * np.sqrt(np.abs(tk)))
        ax.set_xticklabels([str(t) for t in tk])
        ax.set_title(GLAB[g])
    axes[0].set_ylabel("Price move in jump direction (cents)")
    h, l = axes[0].get_legend_handles_labels()
    fig.supxlabel("Seconds from the jump (square-root scale)", fontsize=9, y=0.165)
    fig.legend(h, l, loc="lower center", ncol=3, fontsize=7, bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(w_pad=0.6, rect=(0, 0.1, 1, 1))
    fig.savefig(FIGS / "fig_jumps.pdf")


if __name__ == "__main__":
    main()
