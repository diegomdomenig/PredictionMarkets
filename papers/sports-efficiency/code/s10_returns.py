"""Sample table and taker / maker returns from the trade tape (work/trade_cells.parquet).

Tables:  tab_sample.tex (Table 1), tab_returns_band.tex (taker returns by phase x band, train/test, gross/net),
         tab_fav_detail.tex (pre-game 50-80c taker: by horizon, sport group, YES/NO side, size, league)
CSV:     work/returns_*.csv with everything that goes into the text.
Figure:  fig_returns_bucket.pdf (taker return per $ by 5c price bucket, pre-game and in play, train vs test)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import style
from common import (FIGS, LEAGUE, MAKER_FEE, SERIES, SOCCER, TABLES, TAKER_FEE, WORK, boot_mean, boot_ratio, markets,
                    US)

BAND_OF_B5 = {b: ("01-20c" if b < 4 else "20-50c" if b < 10 else "50-80c" if b < 16 else "80-99c") for b in range(20)}


def load() -> pd.DataFrame:
    d = pd.read_parquet(WORK / "trade_cells.parquet")
    d = d[(d.b5 >= 0) & (d.b5 <= 19)]
    d["band"] = d.b5.map(BAND_OF_B5)
    d["sport"] = np.where(d.series.isin(SOCCER), "soccer", "us")
    for c in ("series", "split", "phase", "hz", "tside", "size"):
        d[c] = d[c].astype(str)
    return d


def taker_net(g):
    return g.payoff - g.cost - TAKER_FEE * g.fee_base


def summarize(d: pd.DataFrame, keys: list[str], n=1000) -> pd.DataFrame:
    d = d.assign(pnl_g=d.payoff - d.cost, pnl_n=d.payoff - d.cost - TAKER_FEE * d.fee_base)
    rows = []
    for k, g in d.groupby(keys, observed=True):
        k = k if isinstance(k, tuple) else (k,)
        ev = g.groupby("event_ticker")[["pnl_g", "pnl_n", "cost", "n", "contracts", "fee_base"]].sum()
        eg, glo, ghi = boot_ratio(ev.pnl_g.values, ev.cost.values, n=n, seed=1)
        en, nlo, nhi = boot_ratio(ev.pnl_n.values, ev.cost.values, n=n, seed=1)
        # two-sided bootstrap p-value for net return = 0 (share of draws on the other side, doubled)
        rng = np.random.default_rng(2)
        idx = rng.integers(0, len(ev), size=(n, len(ev)))
        bs = ev.pnl_n.values[idx].sum(1) / ev.cost.values[idx].sum(1)
        pval = min(1.0, 2 * min((bs <= 0).mean(), (bs >= 0).mean()))
        bg = ev.pnl_g.values[idx].sum(1) / ev.cost.values[idx].sum(1)
        pg = min(1.0, 2 * min((bg <= 0).mean(), (bg >= 0).mean()))
        rows.append(dict(zip(keys, k), games=len(ev), trades=int(ev.n.sum()), usd=ev.cost.sum(),
                         avg_p=ev.cost.sum() / ev.contracts.sum(),
                         gross=eg, g_lo=glo, g_hi=ghi, net=en, n_lo=nlo, n_hi=nhi, p=pval, p_g=pg,
                         fee_drag=TAKER_FEE * ev.fee_base.sum() / ev.cost.sum()))
    return pd.DataFrame(rows)


def holm(p: pd.Series) -> pd.Series:
    order = np.argsort(p.values)
    m = len(p)
    adj = np.empty(m)
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, (m - rank) * p.values[i])
        adj[i] = min(1.0, run)
    return pd.Series(adj, index=p.index)


def sample_table(d: pd.DataFrame):
    m = markets()
    ev_all = pd.read_parquet(WORK / "events_all.parquet")
    chk = pd.read_csv(WORK / "espn_check.csv", index_col=0)
    rows = []
    for s in SERIES:
        ms = m[m.series == s]
        ds = d[d.series == s]
        ea = ev_all[(ev_all.series == s)]
        first = pd.to_datetime(ms.start_ts.min(), unit="s")
        last = pd.to_datetime(ms.start_ts.max(), unit="s")
        rows.append(dict(league=LEAGUE[s], events_listed=len(ea), events=ms.event_ticker.nunique(),
                         train=ms[ms.split == "train"].event_ticker.nunique(),
                         test=ms[ms.split == "test"].event_ticker.nunique(),
                         trades=ds.n.sum() / 1e6, notional=ds.cost.sum() / 1e9,
                         pre_share=ds[ds.phase == "pre"].cost.sum() / ds.cost.sum(),
                         agree=chk.loc[s, "agree"], first=first.strftime("%b %Y"), last=last.strftime("%b %Y")))
    t = pd.DataFrame(rows)
    tot = dict(league="Total", events_listed=t.events_listed.sum(), events=t.events.sum(), train=t.train.sum(),
               test=t.test.sum(), trades=t.trades.sum(), notional=t.notional.sum(),
               pre_share=d[d.phase == "pre"].cost.sum() / d.cost.sum(),
               agree=(chk.agree * chk.markets).sum() / chk.markets.sum(), first="", last="")
    t = pd.concat([t, pd.DataFrame([tot])], ignore_index=True)
    t.to_csv(WORK / "tab_sample.csv", index=False)
    lines = [r"\begin{tabular}{l r r r r r r r r l}", r"\toprule",
             r"League & \multicolumn{1}{c}{Events} & \multicolumn{1}{c}{Sample} & \multicolumn{1}{c}{Pre-2026} & "
             r"\multicolumn{1}{c}{2026} & \multicolumn{1}{c}{Trades} & \multicolumn{1}{c}{Notional} & "
             r"\multicolumn{1}{c}{Pre-game} & \multicolumn{1}{c}{ESPN} & First game \\",
             r" & listed & games & games & games & (m) & (\$bn) & share & agree & \\", r"\midrule"]
    for r in t.itertuples():
        if r.league == "Total":
            lines.append(r"\midrule")
        lines.append(f"{r.league} & {r.events_listed:,} & {r.events:,} & {r.train:,} & {r.test:,} & {r.trades:.1f} & "
                     f"{r.notional:.2f} & {100 * r.pre_share:.0f}\\% & {100 * r.agree:.1f}\\% & {r.first} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_sample.tex").write_text("\n".join(lines))
    print(t.to_string())


def returns_tables(d: pd.DataFrame):
    pre_in = d[d.phase.isin(["pre", "in"])]
    t = summarize(pre_in, ["phase", "band", "split"])
    t["p_holm"] = np.nan
    t["p_holm_g"] = np.nan
    for (ph, sp), g in t.groupby(["phase", "split"]):
        t.loc[g.index, "p_holm"] = holm(g.p)
        t.loc[g.index, "p_holm_g"] = holm(g.p_g)
    # appendix table: bootstrap p-values (two-sided, 1,000 game draws), Holm-adjusted within phase x period
    fp = lambda v: "$<$0.001" if v < 0.001 else f"{v:.3f}"  # noqa: E731
    lines = [r"\begin{tabular}{l l r r r r}", r"\toprule",
             r" & & \multicolumn{2}{c}{2025} & \multicolumn{2}{c}{2026} \\",
             r"\cmidrule(lr){3-4} \cmidrule(lr){5-6}",
             r"Phase & Band & \multicolumn{1}{c}{Gross $=0$} & \multicolumn{1}{c}{Net $=0$} & "
             r"\multicolumn{1}{c}{Gross $=0$} & \multicolumn{1}{c}{Net $=0$} \\", r"\midrule"]
    for ph, lab in (("pre", "Pre-game"), ("in", "In play")):
        for i, b in enumerate(["01-20c", "20-50c", "50-80c", "80-99c"]):
            tr = t[(t.phase == ph) & (t.band == b) & (t.split == "train")].iloc[0]
            te = t[(t.phase == ph) & (t.band == b) & (t.split == "test")].iloc[0]
            lines.append(f"{lab if i == 0 else ''} & {b.replace('c', '')}\\textcent & {fp(tr.p_holm_g)} & {fp(tr.p_holm)} & "
                         f"{fp(te.p_holm_g)} & {fp(te.p_holm)} \\\\")
        if ph == "pre":
            lines.append(r"\addlinespace")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_band_tests.tex").write_text("\n".join(lines))
    t.to_csv(WORK / "returns_band.csv", index=False)
    print(t.to_string())
    # also all phases pooled, and post
    summarize(d, ["phase", "split"]).to_csv(WORK / "returns_phase.csv", index=False)
    summarize(d, ["phase"]).to_csv(WORK / "returns_phase_all.csv", index=False)

    lines = [r"\begin{tabular}{l l r r r r r}", r"\toprule",
             r"Phase & Band & \multicolumn{1}{c}{Notional} & \multicolumn{2}{c}{Games before 2026} & "
             r"\multicolumn{2}{c}{2026 games} \\",
             r"\cmidrule(lr){4-5} \cmidrule(lr){6-7}",
             r" & & (\$m) & \multicolumn{1}{c}{Gross} & \multicolumn{1}{c}{Net of fee} & \multicolumn{1}{c}{Gross} & "
             r"\multicolumn{1}{c}{Net of fee} \\", r"\midrule"]
    for ph, lab in (("pre", "Pre-game"), ("in", "In play")):
        for i, b in enumerate(["01-20c", "20-50c", "50-80c", "80-99c"]):
            tr = t[(t.phase == ph) & (t.band == b) & (t.split == "train")].iloc[0]
            te = t[(t.phase == ph) & (t.band == b) & (t.split == "test")].iloc[0]
            usd = (tr.usd + te.usd) / 1e6
            cell = lambda r, a, lo, hi: f"{100 * r[a]:+.1f} [{100 * r[lo]:+.1f}, {100 * r[hi]:+.1f}]"  # noqa: E731
            lines.append(f"{lab if i == 0 else ''} & {b.replace('c', '')}\\textcent & {usd:,.0f} & "
                         f"{cell(tr, 'gross', 'g_lo', 'g_hi')} & {cell(tr, 'net', 'n_lo', 'n_hi')} & "
                         f"{cell(te, 'gross', 'g_lo', 'g_hi')} & {cell(te, 'net', 'n_lo', 'n_hi')} \\\\")
        if ph == "pre":
            lines.append(r"\addlinespace")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_returns_band.tex").write_text("\n".join(lines))
    return t


def fav_detail(d: pd.DataFrame):
    f = d[(d.phase == "pre") & (d.band == "50-80c")]
    out = []
    for name, keys, sub in [
        ("All", ["split"], f),
        ("Hours before first play", ["hz", "split"], f),
        ("Sport group", ["sport", "split"], f),
        ("Contract bought", ["tside", "split"], f),
        ("Trade size (contracts)", ["size", "split"], f),
        ("League", ["series", "split"], f),
    ]:
        s = summarize(sub, keys)
        s["block"] = name
        s["level"] = s[keys[0]] if len(keys) > 1 else "All"
        out.append(s)
    t = pd.concat(out, ignore_index=True)
    t.to_csv(WORK / "returns_fav_detail.csv", index=False)
    lab = {"<1h": "$<$1 h", "1-6h": "1--6 h", "6-24h": "6--24 h", ">24h": "$>$24 h", "us": "US leagues",
           "soccer": "Soccer", "YES": "YES contract", "NO": "NO contract", "a<10": "$<$10",
           "b10-99": "10--99", "c100-999": "100--999", "d1000+": "$\\geq$1,000"}
    lab.update(LEAGUE)
    order = {"Hours before first play": [">24h", "6-24h", "1-6h", "<1h"], "Sport group": ["us", "soccer"],
             "Contract bought": ["YES", "NO"], "Trade size (contracts)": ["a<10", "b10-99", "c100-999", "d1000+"],
             "League": [s for s in SERIES], "All": ["All"]}
    lines = [r"\begin{tabular}{l r r r r r}", r"\toprule",
             r" & \multicolumn{2}{c}{Before 2026} & \multicolumn{3}{c}{2026} \\",
             r"\cmidrule(lr){2-3} \cmidrule(lr){4-6}",
             r" & \multicolumn{1}{c}{Games} & \multicolumn{1}{c}{Net return} & \multicolumn{1}{c}{Games} & "
             r"\multicolumn{1}{c}{\$m} & \multicolumn{1}{c}{Net return} \\", r"\midrule"]
    for blk in ["All", "Hours before first play", "Sport group", "Contract bought", "Trade size (contracts)", "League"]:
        tb = t[t.block == blk]
        if blk != "All":
            lines.append(r"\addlinespace" + "\n" + f"\\multicolumn{{6}}{{l}}{{\\emph{{{blk}}}}} \\\\")
        for lv in order[blk]:
            tr = tb[(tb.level == lv) & (tb.split == "train")]
            te = tb[(tb.level == lv) & (tb.split == "test")]
            if te.empty or te.iloc[0].games < 30:
                continue
            te = te.iloc[0]
            trs = (f"{tr.iloc[0].games:,} & {100 * tr.iloc[0].net:+.1f} [{100 * tr.iloc[0].n_lo:+.1f}, {100 * tr.iloc[0].n_hi:+.1f}]"
                   if len(tr) and tr.iloc[0].games >= 30 else r"-- & --")
            name = "All pre-game trades, 50--80\\textcent" if lv == "All" else "\\quad " + lab.get(lv, lv)
            lines.append(f"{name} & {trs} & {te.games:,} & {te.usd / 1e6:,.0f} & "
                         f"{100 * te.net:+.1f} [{100 * te.n_lo:+.1f}, {100 * te.n_hi:+.1f}] \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_fav_detail.tex").write_text("\n".join(lines))


def maker_population(d: pd.DataFrame):
    """Maker side of every pre-game trade: maker price q = 1 - p, maker fee 0.0175 q (1-q)."""
    x = d[d.phase.isin(["pre", "in"])].copy()
    x["mcost"] = x.contracts - x.cost                    # sum c (1 - p)
    x["mpay"] = x.contracts - x.payoff                   # maker wins when the taker loses
    x["mb5"] = 19 - x.b5
    x["mband"] = x.mb5.map(BAND_OF_B5)
    rows = []
    for (ph, sport, mb, sp), g in x.groupby(["phase", "sport", "mband", "split"]):
        ev = g.groupby("event_ticker")[["mcost", "mpay", "fee_base"]].sum()
        ev["pn"] = ev.mpay - ev.mcost - MAKER_FEE * ev.fee_base
        ev["pg"] = ev.mpay - ev.mcost
        e, lo, hi = boot_ratio(ev.pn.values, ev.mcost.values, seed=3)
        eg, glo, ghi = boot_ratio(ev.pg.values, ev.mcost.values, seed=3)
        rows.append(dict(phase=ph, sport=sport, band=mb, split=sp, games=len(ev), usd=ev.mcost.sum(),
                         gross=eg, g_lo=glo, g_hi=ghi, net=e, n_lo=lo, n_hi=hi))
    t = pd.DataFrame(rows)
    t.to_csv(WORK / "returns_maker_population.csv", index=False)
    print(t[t.phase == "pre"].to_string())
    # totals: who earns the spread. Dollar P&L by role and phase (net of fees)
    tot = d.groupby(["phase", "split"]).agg(cost=("cost", "sum"), payoff=("payoff", "sum"), contracts=("contracts", "sum"),
                                            fee_base=("fee_base", "sum")).reset_index()
    tot["taker_pnl_gross"] = tot.payoff - tot.cost
    tot["taker_fee"] = TAKER_FEE * tot.fee_base
    tot["maker_fee"] = MAKER_FEE * tot.fee_base
    tot["maker_pnl_gross"] = -tot.taker_pnl_gross
    tot.to_csv(WORK / "returns_pnl_totals.csv", index=False)
    print(tot.to_string())


def role_band(d: pd.DataFrame):
    """Return to holding a side at a given price band, by who initiated the trade (M3 of the referee report).

    Taker-held in band B: the taker bought a side priced in B (cost sum c p, payoff sum c y, taker fee).
    Maker-held in band B: the maker's side is priced in B, i.e. the taker bought the complement (19 - b5):
    cost sum c (1 - p), payoff sum c (1 - y), maker fee. Same games, same price band, different role.
    Dollar-weighted (ratio of sums) and equal-weighted per game (mean of per-game returns), gross and net."""
    x = d[d.phase.isin(["pre", "in"])].copy()
    tk = x.assign(role="taker", band=x.b5.map(BAND_OF_B5), c_=x.cost, p_=x.payoff, f_=TAKER_FEE * x.fee_base)
    mk = x.assign(role="maker", band=(19 - x.b5).map(BAND_OF_B5), c_=x.contracts - x.cost, p_=x.contracts - x.payoff,
                  f_=MAKER_FEE * x.fee_base)
    y = pd.concat([tk, mk], ignore_index=True)[["event_ticker", "phase", "sport", "split", "role", "band", "c_", "p_", "f_"]]
    y = pd.concat([y, y.assign(sport="all")], ignore_index=True)
    rows = []
    for (ph, sport, sp, role, b), g in y.groupby(["phase", "sport", "split", "role", "band"]):
        ev = g.groupby("event_ticker")[["c_", "p_", "f_"]].sum()
        ev = ev[ev.c_ > 0]
        pg, pn = (ev.p_ - ev.c_).values, (ev.p_ - ev.c_ - ev.f_).values
        r = dict(phase=ph, sport=sport, split=sp, role=role, band=b, games=len(ev), usd=ev.c_.sum())
        r["gross"], r["g_lo"], r["g_hi"] = boot_ratio(pg, ev.c_.values, seed=6)
        r["net"], r["n_lo"], r["n_hi"] = boot_ratio(pn, ev.c_.values, seed=6)
        r["ew_gross"], r["ewg_lo"], r["ewg_hi"] = boot_mean(pg / ev.c_.values, seed=7)
        r["ew_net"], r["ewn_lo"], r["ewn_hi"] = boot_mean(pn / ev.c_.values, seed=7)
        rows.append(r)
    t = pd.DataFrame(rows)
    t.to_csv(WORK / "returns_role_band.csv", index=False)
    cell = lambda r, a, lo, hi: f"{100 * r[a]:+.1f} [{100 * r[lo]:+.1f}, {100 * r[hi]:+.1f}]"  # noqa: E731
    lines = [r"\begin{tabular}{l l r r r r r r}", r"\toprule",
             r" & & \multicolumn{4}{c}{Dollar-weighted} & \multicolumn{2}{c}{Equal weight per game, gross} \\",
             r"\cmidrule(lr){3-6} \cmidrule(lr){7-8}",
             r"Side held & Period & \multicolumn{1}{c}{Taker, gross} & \multicolumn{1}{c}{Maker, gross} & "
             r"\multicolumn{1}{c}{Taker, net} & \multicolumn{1}{c}{Maker, net} & \multicolumn{1}{c}{Taker} & "
             r"\multicolumn{1}{c}{Maker} \\", r"\midrule"]
    for b in ["20-50c", "50-80c", "80-99c"]:
        for sp in ("train", "test"):
            q = t[(t.phase == "pre") & (t.sport == "all") & (t.split == sp) & (t.band == b)].set_index("role")
            tr, mr = q.loc["taker"], q.loc["maker"]
            name = (b.replace("c", "") + r"\textcent") if sp == "train" else ""
            lines.append(f"{name} & {'Pre-2026' if sp == 'train' else '2026'} & {cell(tr, 'gross', 'g_lo', 'g_hi')} & {cell(mr, 'gross', 'g_lo', 'g_hi')} & "
                         f"{cell(tr, 'net', 'n_lo', 'n_hi')} & {cell(mr, 'net', 'n_lo', 'n_hi')} & "
                         f"{cell(tr, 'ew_gross', 'ewg_lo', 'ewg_hi')} & {cell(mr, 'ew_gross', 'ewg_lo', 'ewg_hi')} \\\\")
        if b != "80-99c":
            lines.append(r"\addlinespace")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_role_band.tex").write_text("\n".join(lines))
    print(t[(t.phase == "pre") & (t.sport == "all")].to_string())


def fig_buckets(d: pd.DataFrame):
    style.setup()
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_W, 2.6), sharey=True)
    for ax, ph, title in zip(axes, ["pre", "in"], ["Pre-game", "In play"]):
        x = d[(d.phase == ph) & (d.b5 >= 1) & (d.b5 <= 18)]
        s = summarize(x, ["b5", "split"], n=400)
        s.to_csv(WORK / f"returns_bucket_{ph}.csv", index=False)
        for i, (sp, lab) in enumerate([("train", "Games before 2026"), ("test", "2026 games")]):
            r = s[s.split == sp].sort_values("b5")
            xc = r.b5 * 5 + 2.5 + (i - 0.5) * 1.2
            ax.errorbar(xc, 100 * r.net, yerr=[100 * (r.net - r.n_lo), 100 * (r.n_hi - r.net)], fmt=style.MARKERS[i],
                        color=style.PALETTE[i], ms=3.5, lw=0.8, label=lab, mfc="white" if i else style.PALETTE[i])
        style.hline(ax)
        ax.set_title(title)
        ax.set_xlabel("Price paid by the taker (cents)")
        ax.set_xticks(range(0, 101, 20))
        ax.set_xlim(3, 97)
    axes[0].set_ylabel("Return per \\$ after taker fee (%)")
    axes[0].set_ylim(-60, 35)
    axes[0].legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(FIGS / "fig_returns_bucket.pdf")


def main():
    d = load()
    sample_table(d)
    returns_tables(d)
    fav_detail(d)
    maker_population(d)
    role_band(d)
    fig_buckets(d)


if __name__ == "__main__":
    main()
