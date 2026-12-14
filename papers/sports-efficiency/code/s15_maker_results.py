"""Who earns the spread: maker side of the tape (population) and simulated resting orders (work/maker_orders.parquet).

Outputs: tables/tab_maker_sim.tex, figures/fig_maker.pdf, work/maker_*.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import style
from common import FIGS, MAKER_FEE, SOCCER, TABLES, WORK, band, boot_ratio

HZ = {1440: "24 h", 360: "6 h", 60: "1 h"}


def positions() -> pd.DataFrame:
    o = pd.read_parquet(WORK / "maker_orders.parquet")
    o = o[~o.is_tie].reset_index(drop=True)
    o["mid"] = (o.bid + o.ask) / 2
    yw = o.yes_won.astype(float).values
    keep = o[["event_ticker", "series", "split", "h", "mid"]]
    b = keep.assign(side="bid", px=o.L.values, pay=yw, mark=(o.mid_end - o.L).values,
                    f_opt=o.b_opt.notna().values, f_pes=o.b_pes.notna().values)
    a = keep.assign(side="offer", px=(1 - o.A).values, pay=1 - yw, mark=(o.A - o.mid_end).values,
                    f_opt=o.a_opt.notna().values, f_pes=o.a_pes.notna().values)
    p = pd.concat([b, a], ignore_index=True)
    p["band"] = band(p.mid.values)
    p["sport"] = np.where(p.series.isin(SOCCER), "soccer", "us")
    p["hold"] = np.select([((p.band == "20-50c") & (p.side == "bid")) | ((p.band == "50-80c") & (p.side == "offer")),
                           ((p.band == "50-80c") & (p.side == "bid")) | ((p.band == "20-50c") & (p.side == "offer"))],
                          ["underdog", "favourite"], "other")
    p["pnl"] = p.pay - p.px - MAKER_FEE * p.px * (1 - p.px)
    # Kalshi rounds fees up to the next cent per order: a one-contract order pays 1c whatever its price
    p["pnl_r"] = p.pay - p.px - 0.01
    return p[p.hold != "other"]


def summarize(p: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    rows = []
    for k, g in p.groupby(keys):
        r = dict(zip(keys, k if isinstance(k, tuple) else (k,)), orders=len(g), px=g.px.mean())
        ev = g.groupby("event_ticker")[["pnl", "px"]].sum()
        r["all"], r["all_lo"], r["all_hi"] = boot_ratio(ev.pnl.values, ev.px.values, seed=51)
        for rule in ("opt", "pes"):
            h = g[g[f"f_{rule}"]]
            evr = h.groupby("event_ticker")[["pnl_r", "px"]].sum()
            r[rule + "_r"], r[rule + "_r_lo"], r[rule + "_r_hi"] = boot_ratio(evr.pnl_r.values, evr.px.values, seed=53)
            ev = h.groupby("event_ticker")[["pnl", "px"]].sum()
            r[f"fill_{rule}"] = len(h) / len(g)
            r[rule], r[rule + "_lo"], r[rule + "_hi"] = boot_ratio(ev.pnl.values, ev.px.values, seed=52)
            r[f"mark_{rule}"] = 100 * h.mark.mean()
        r["win_unfilled_minus_filled"] = g[~g.f_opt].pay.mean() - g[g.f_opt].pay.mean()
        rows.append(r)
    return pd.DataFrame(rows)


def main():
    p = positions()
    s = summarize(p, ["sport", "hold", "h", "split"])
    s.to_csv(WORK / "maker_sim.csv", index=False)
    pd.set_option("display.width", 250)
    print(s.to_string())
    pool = summarize(p, ["sport", "hold", "split"])
    pool.to_csv(WORK / "maker_sim_pooled.csv", index=False)
    print(pool.to_string())

    f = lambda r, k: f"{100 * r[k]:+.1f} [{100 * r[k + '_lo']:+.1f}, {100 * r[k + '_hi']:+.1f}]"  # noqa: E731
    lines = [r"\begin{tabular}{l r r r r r r}", r"\toprule",
             r" & & & \multicolumn{3}{c}{2026 games} & \multicolumn{1}{c}{2025 games} \\",
             r"\cmidrule(lr){4-6} \cmidrule(lr){7-7}",
             r"Posted & \multicolumn{1}{c}{Orders} & \multicolumn{1}{c}{Fill rate} & "
             r"\multicolumn{1}{c}{All filled} & \multicolumn{1}{c}{Optimistic} & "
             r"\multicolumn{1}{c}{Pessimistic} & \multicolumn{1}{c}{Optimistic} \\", r"\midrule"]
    for hold in ("underdog", "favourite"):
        lines.append(f"\\multicolumn{{7}}{{l}}{{\\emph{{US leagues, long the {hold}}}}} \\\\")
        for h in (1440, 360, 60):
            te = s[(s.sport == "us") & (s.hold == hold) & (s.h == h) & (s.split == "test")].iloc[0]
            tr = s[(s.sport == "us") & (s.hold == hold) & (s.h == h) & (s.split == "train")].iloc[0]
            lines.append(f"\\quad {HZ[h]} before & {te.orders:,} & {100 * te.fill_opt:.0f}\\% / {100 * te.fill_pes:.0f}\\% & "
                         f"{f(te, 'all')} & {f(te, 'opt')} & {f(te, 'pes')} & {f(tr, 'opt')} \\\\")
        lines.append(r"\addlinespace")
    lines.append(r"\multicolumn{7}{l}{\emph{Soccer, three posting times pooled}} \\")
    for hold in ("underdog", "favourite"):
        te = pool[(pool.sport == "soccer") & (pool.hold == hold) & (pool.split == "test")].iloc[0]
        tr = pool[(pool.sport == "soccer") & (pool.hold == hold) & (pool.split == "train")].iloc[0]
        lines.append(f"\\quad Long the {hold} & {te.orders:,} & {100 * te.fill_opt:.0f}\\% / {100 * te.fill_pes:.0f}\\% & "
                     f"{f(te, 'all')} & {f(te, 'opt')} & {f(te, 'pes')} & {f(tr, 'opt')} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_maker_sim.tex").write_text("\n".join(lines))

    # appendix: the same orders with the per-order fee rounded up to 1 cent
    lines = [r"\begin{tabular}{l r r r r}", r"\toprule",
             r" & \multicolumn{2}{c}{Fee $0.0175\,p(1-p)$} & \multicolumn{2}{c}{Fee rounded up to 1\textcent} \\",
             r"\cmidrule(lr){2-3} \cmidrule(lr){4-5}",
             r"Posted & \multicolumn{1}{c}{Optimistic} & \multicolumn{1}{c}{Pessimistic} & \multicolumn{1}{c}{Optimistic} & "
             r"\multicolumn{1}{c}{Pessimistic} \\", r"\midrule"]
    for hold in ("underdog", "favourite"):
        lines.append(f"\\multicolumn{{5}}{{l}}{{\\emph{{US leagues, long the {hold}, 2026 games}}}} \\\\")
        for h in (1440, 360, 60):
            te = s[(s.sport == "us") & (s.hold == hold) & (s.h == h) & (s.split == "test")].iloc[0]
            lines.append(f"\\quad {HZ[h]} before & {f(te, 'opt')} & {f(te, 'pes')} & {f(te, 'opt_r')} & {f(te, 'pes_r')} \\\\")
        if hold == "underdog":
            lines.append(r"\addlinespace")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_maker_round.tex").write_text("\n".join(lines))

    # figure: (a) same price band, different role: gross return to holding a side, pre-game, all leagues, 2026
    rb = pd.read_csv(WORK / "returns_role_band.csv")
    style.setup()
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_W, 2.5))
    ax = axes[0]
    bands = ["20-50c", "50-80c", "80-99c"]
    x = np.arange(len(bands))
    k = 0
    for i, role in enumerate(("taker", "maker")):
        for j, (col, lo, hi, lab) in enumerate((("gross", "g_lo", "g_hi", "gross"), ("net", "n_lo", "n_hi", "net of fee"))):
            r = rb[(rb.phase == "pre") & (rb.sport == "all") & (rb.split == "test") & (rb.role == role)]
            r = r.set_index("band").reindex(bands)
            ax.errorbar(x + (k - 1.5) * 0.13, 100 * r[col], yerr=[100 * (r[col] - r[lo]), 100 * (r[hi] - r[col])],
                        fmt=style.MARKERS[i], color=style.PALETTE[i], mfc="white" if j else style.PALETTE[i], ms=3.8,
                        lw=0.9, label=f"{role.capitalize()}-held, {lab}")
            k += 1
    style.hline(ax)
    ax.set_xticks(x)
    ax.set_xticklabels([b.replace("c", "\u00a2").replace("-", "\u2013") for b in bands])
    ax.set_xlabel("Price of the side held")
    ax.set_ylabel("Return per \\$ (%)")
    ax.legend(loc="upper right", fontsize=6)
    ax.set_title("(a) Same band, different role (pre-game, 2026)")
    ax = axes[1]
    for i, hold in enumerate(("underdog", "favourite")):
        r = s[(s.sport == "us") & (s.hold == hold) & (s.split == "test")].set_index("h").reindex([1440, 360, 60])
        xx = np.arange(3)
        for j, (rule, lab, mk) in enumerate((("all", "every order", "o"), ("opt", "optimistic", "s"), ("pes", "pessimistic", "^"))):
            off = (i * 3 + j - 2.5) * 0.11
            ax.errorbar(xx + off, 100 * r[rule], yerr=[100 * (r[rule] - r[rule + "_lo"]), 100 * (r[rule + "_hi"] - r[rule])],
                        fmt=mk, color=style.PALETTE[i], mfc="white" if j == 2 else style.PALETTE[i], ms=3.5, lw=0.8,
                        label=f"Long {hold}, {lab}")
    style.hline(ax)
    ax.set_xticks(range(3))
    ax.set_xticklabels(["24 h", "6 h", "1 h"])
    ax.set_xlabel("Order posted before the first play")
    ax.set_ylabel("Return per \\$ after maker fee (%)")
    ax.set_title("(b) Simulated one-contract orders, US, 2026")
    ax.legend(loc="upper center", fontsize=6, ncol=2, bbox_to_anchor=(0.5, -0.28), frameon=False)
    fig.tight_layout()
    fig.savefig(FIGS / "fig_maker.pdf")


if __name__ == "__main__":
    main()
