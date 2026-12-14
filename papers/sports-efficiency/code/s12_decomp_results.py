"""Decomposition of pre-game taker returns (work/decomp_cells.parquet) into half-spread, pre-game drift,
closing-mid residual and fee; markouts at 5 and 30 minutes by trade size.

Outputs: tables/tab_decomp.tex, figures/fig_decomp.pdf, work/decomp_*.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import style
from common import FIGS, SOCCER, TABLES, TAKER_FEE, WORK, boot_ratio

BAND_OF_B5 = {b: ("01-20c" if b < 4 else "20-50c" if b < 10 else "50-80c" if b < 16 else "80-99c") for b in range(20)}
COMP = [("spread", "Half-spread"), ("drift", "Pre-game drift"), ("resid", "Closing-mid residual"), ("fee", "Fee")]


def load():
    d = pd.read_parquet(WORK / "decomp_cells.parquet")
    d = d[(d.b5 >= 0) & (d.b5 <= 19)]
    d["band"] = d.b5.map(BAND_OF_B5)
    d["sport"] = np.where(d.series.isin(SOCCER), "soccer", "us")
    d["fee"] = -TAKER_FEE * d.fee_base_ok
    d["total"] = d.spread + d.drift + d.resid + d.fee
    return d


def decompose(d: pd.DataFrame, keys: list[str], n=1000) -> pd.DataFrame:
    rows = []
    for k, g in d.groupby(keys, observed=True):
        k = k if isinstance(k, tuple) else (k,)
        ev = g.groupby("event_ticker")[["spread", "drift", "resid", "fee", "total", "cost_ok", "c_ok", "n", "n_ok"]].sum()
        r = dict(zip(keys, k), games=len(ev), usd=ev.cost_ok.sum(), coverage=ev.n_ok.sum() / ev.n.sum(),
                 avg_p=ev.cost_ok.sum() / ev.c_ok.sum())
        for comp in ("spread", "drift", "resid", "fee", "total"):
            e, lo, hi = boot_ratio(ev[comp].values, ev.cost_ok.values, n=n, seed=11)
            r[comp], r[comp + "_lo"], r[comp + "_hi"] = e, lo, hi
            r[comp + "_c"] = 100 * ev[comp].sum() / ev.c_ok.sum()  # cents per contract
        rows.append(r)
    return pd.DataFrame(rows)


def markouts(d: pd.DataFrame, keys: list[str], n=1000) -> pd.DataFrame:
    rows = []
    for k, g in d.groupby(keys, observed=True):
        k = k if isinstance(k, tuple) else (k,)
        ev = g.groupby("event_ticker")[["spread", "d5", "c5", "d30", "c30", "drift", "resid", "c_ok"]].sum()
        r = dict(zip(keys, k), games=len(ev))
        for comp, w in (("spread", "c_ok"), ("d5", "c5"), ("d30", "c30"), ("drift", "c_ok"), ("resid", "c_ok")):
            e, lo, hi = boot_ratio(ev[comp].values, ev[w].values, n=n, seed=12)
            r[comp], r[comp + "_lo"], r[comp + "_hi"] = 100 * e, 100 * lo, 100 * hi
        rows.append(r)
    return pd.DataFrame(rows)


def main():
    d = load()
    t = decompose(d, ["band", "split"])
    t.to_csv(WORK / "decomp_band.csv", index=False)
    print(t[["band", "split", "games", "usd", "coverage", "avg_p", "spread", "drift", "resid", "resid_lo", "resid_hi", "fee", "total"]].to_string())
    ts = decompose(d, ["sport", "band", "split"])
    ts.to_csv(WORK / "decomp_sport_band.csv", index=False)
    print(ts[["sport", "band", "split", "games", "spread", "drift", "resid", "resid_lo", "resid_hi", "fee", "total"]].to_string())
    mk = markouts(d, ["size", "split"])
    mk.to_csv(WORK / "decomp_markouts_size.csv", index=False)
    print(mk.to_string())
    mkb = markouts(d, ["band", "split"])
    mkb.to_csv(WORK / "decomp_markouts_band.csv", index=False)

    # table: per band, train and test, components in % of dollars invested
    lines = [r"\begin{tabular}{l l r r r r r r}", r"\toprule",
             r"Band & Sample & \multicolumn{1}{c}{Half-spread} & \multicolumn{1}{c}{Pre-game drift} & "
             r"\multicolumn{1}{c}{Closing-mid residual} & \multicolumn{1}{c}{Fee} & \multicolumn{1}{c}{Total} & "
             r"\multicolumn{1}{c}{Coverage} \\", r"\midrule"]
    for b in ["01-20c", "20-50c", "50-80c", "80-99c"]:
        for sp in ("train", "test"):
            r = t[(t.band == b) & (t.split == sp)].iloc[0]
            lines.append(f"{b.replace('c', '') + chr(92) + 'textcent' if sp == 'train' else ''} & {'Pre-2026' if sp == 'train' else '2026'} & "
                         f"{100 * r.spread:+.2f} & {100 * r.drift:+.2f} & "
                         f"{100 * r.resid:+.2f} [{100 * r.resid_lo:+.1f}, {100 * r.resid_hi:+.1f}] & {100 * r.fee:+.2f} & "
                         f"{100 * r.total:+.2f} & {100 * r.coverage:.1f}\\% \\\\")
        if b != "80-99c":
            lines.append(r"\addlinespace")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_decomp.tex").write_text("\n".join(lines))

    style.setup()
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_W, 2.6), sharey=True)
    colors = [style.GREY, style.TEAL, style.BLUE, style.ORANGE]
    hatches = ["", "////", "", "...."]
    bands = ["01-20c", "20-50c", "50-80c", "80-99c"]
    for ax, sp, title in zip(axes, ("train", "test"), ("Games before 2026", "2026 games")):
        r = t[t.split == sp].set_index("band").reindex(bands)
        x = np.arange(len(bands))
        w = 0.17
        for j, (comp, lab) in enumerate(COMP):
            off = (j - 1.5) * w
            if comp == "resid":
                ax.bar(x + off, 100 * r[comp], w * 0.92, color=colors[j], hatch=hatches[j], edgecolor="white", lw=0,
                       label=lab, yerr=[100 * (r[comp] - r[comp + "_lo"]), 100 * (r[comp + "_hi"] - r[comp])],
                       error_kw=dict(lw=0.7, ecolor=style.INK))
            else:
                ax.bar(x + off, 100 * r[comp], w * 0.92, color=colors[j], hatch=hatches[j], edgecolor="white", lw=0,
                       label=lab)
        ax.plot(x, 100 * r.total, "D", color=style.INK, ms=4, mfc="white", label="Total (net return)")
        style.hline(ax)
        ax.set_xticks(x)
        ax.set_xticklabels([b.replace("c", "¢").replace("-", "–").lstrip("0") for b in bands])
        ax.set_xlabel("Price band of the contract bought")
        ax.set_title(title)
    axes[0].set_ylabel("Return per \\$ invested (%)")
    axes[0].set_ylim(-50, 25)
    axes[1].legend(loc="lower right", fontsize=7)
    fig.tight_layout()
    fig.savefig(FIGS / "fig_decomp.pdf")


if __name__ == "__main__":
    main()
