"""In-play calibration and the three measurement pitfalls (work/inplay_snap.parquet, work/game_end.parquet).

Outputs: tables/tab_pitfall_close.tex, tables/tab_inplay.tex, figures/fig_inplay.pdf, work/inplay_*.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import style
from common import FIGS, LEAGUE, SERIES, SOCCER, TABLES, TAKER_FEE, US, WORK, boot_ratio, markets, platt

GROUP = {s: ("soccer" if s in SOCCER else "mlb" if s == "KXMLBGAME" else "us") for s in SERIES}
GLAB = {"us": "US clock sports", "mlb": "MLB", "soccer": "Soccer"}


def load():
    m = markets()
    q = pd.read_parquet(WORK / "inplay_snap.parquet").merge(m, on="ticker")
    q["mid"] = (q.bid + q.ask) / 2
    q["win"] = q.yes_won.astype(float)
    q["grp"] = q.series.map(GROUP)
    return q, m


def pitfall_close(m: pd.DataFrame) -> pd.DataFrame:
    ge = pd.read_parquet(WORK / "game_end.parquet")
    ev = m.drop_duplicates("event_ticker").merge(ge[["espn_id", "overtime"]], on="espn_id", how="left")
    ev["close_gap"] = (ev.close_ts - ev.last_play) / 60
    ev["duration"] = (ev.last_play - ev.first_play) / 60
    ev["home_won"] = ev.home_score > ev.away_score
    rows = []
    for s in SERIES:
        e = ev[ev.series == s]
        r = dict(series=s, league=LEAGUE[s], games=len(e), gap_med=e.close_gap.median(),
                 gap_p10=e.close_gap.quantile(.1), gap_p90=e.close_gap.quantile(.9),
                 dur_med=e.duration.median())
        if s == "KXMLBGAME":
            r["cond"] = "home team won vs lost"
            a, b = e[e.home_won], e[~e.home_won]
        elif s in SOCCER:
            r["cond"] = "draw vs decisive result"
            a, b = e[e.home_score == e.away_score], e[e.home_score != e.away_score]
        else:
            r["cond"] = "overtime vs regulation"
            a, b = e[e.overtime == True], e[e.overtime != True]  # noqa: E712
        r.update(share_a=len(a) / max(len(e), 1), dur_a=a.duration.median(), dur_b=b.duration.median(),
                 gap_a=a.close_gap.median(), gap_b=b.close_gap.median())
        rows.append(r)
    t = pd.DataFrame(rows)
    t.to_csv(WORK / "inplay_pitfall_close.csv", index=False)
    print(t.to_string())
    lines = [r"\begin{tabular}{l r r r l r r r}", r"\toprule",
             r"League & \multicolumn{1}{c}{Games} & \multicolumn{2}{c}{Last play to close (min)} & Split by outcome & "
             r"\multicolumn{1}{c}{Share} & \multicolumn{2}{c}{Game length (min)} \\",
             r"\cmidrule(lr){3-4} \cmidrule(lr){7-8}",
             r" & & \multicolumn{1}{c}{Median} & \multicolumn{1}{c}{10--90\%} & & & \multicolumn{1}{c}{Yes} & \multicolumn{1}{c}{No} \\",
             r"\midrule"]
    for r in t.itertuples():
        lines.append(f"{r.league} & {r.games:,} & {r.gap_med:.1f} & {max(r.gap_p10, 0):.0f}--{r.gap_p90:.0f} & {r.cond} & "
                     f"{100 * r.share_a:.0f}\\% & {r.dur_a:.0f} & {r.dur_b:.0f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_pitfall_close.tex").write_text("\n".join(lines))
    return t


def slopes(q: pd.DataFrame) -> pd.DataFrame:
    rows = []
    x = q[q.two_sided & q.mid.between(0.01, 0.99)]
    for (grp, clock, k), g in x.groupby(["grp", "clock", "k"]):
        if g.event_ticker.nunique() < 100:
            continue
        r = platt(g.mid.values, g.win.values, g.event_ticker.values, n=300)
        r.update(grp=grp, clock=clock, k=k, brier=((g.mid - g.win) ** 2).mean())
        rows.append(r)
    t = pd.DataFrame(rows)
    t.to_csv(WORK / "inplay_slopes.csv", index=False)
    print(t[["grp", "clock", "k", "games", "b", "b_lo", "b_hi"]].to_string())
    return t


def onesided(q: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (grp, clock, k), g in q.groupby(["grp", "clock", "k"]):
        one = g[~g.two_sided & g.cts.notna()]
        age2 = (one.t - one.c2ts) / 60
        rows.append(dict(grp=grp, clock=clock, k=k, markets=len(g), share_onesided=len(one) / max(len(g), 1),
                         age2_med=age2.median(), age_latest_med=((g.t - g.cts) / 60).median()))
    t = pd.DataFrame(rows)
    t.to_csv(WORK / "inplay_onesided.csv", index=False)
    print(t.to_string())
    return t


def late_fav(q: pd.DataFrame) -> pd.DataFrame:
    """Buy YES at the ask when it is 80-97c: 10 min before close_time (leaky clock) vs 10 min before the scheduled
    end vs at 90% of regulation elapsed (game state). Uses the prevailing quote (two-sided)."""
    rows = []
    sel = [("close", 10.0, "10 min before close_time (leaks)"), ("sched", 10.0, "10 min before scheduled end"),
           ("state", 0.9, "90% of regulation elapsed")]
    for clock, k, lab in sel:
        g = q[(q.clock == clock) & (q.k == k) & q.two_sided & q.ask.between(0.80, 0.97 - 1e-9)].copy()
        g["pnl"] = g.win - g.ask - TAKER_FEE * g.ask * (1 - g.ask)
        for (grp, sp), h in g.groupby(["grp", "split"]):
            ev = h.groupby("event_ticker")[["pnl", "ask"]].sum()
            e, lo, hi = boot_ratio(ev.pnl.values, ev.ask.values, seed=21)
            rows.append(dict(clock=lab, grp=grp, split=sp, markets=len(h), win_rate=h.win.mean(), ask=h.ask.mean(),
                             ret=e, lo=lo, hi=hi))
        ev = g.groupby("event_ticker")[["pnl", "ask"]].sum()
        for sp in ("train", "test"):
            ev = g[g.split == sp].groupby("event_ticker")[["pnl", "ask"]].sum()
            e, lo, hi = boot_ratio(ev.pnl.values, ev.ask.values, seed=22)
            rows.append(dict(clock=lab, grp="all", split=sp, markets=int((g.split == sp).sum()),
                             win_rate=g[g.split == sp].win.mean(), ask=g[g.split == sp].ask.mean(), ret=e, lo=lo, hi=hi))
    t = pd.DataFrame(rows)
    t.to_csv(WORK / "inplay_late_fav.csv", index=False)
    print(t.to_string())
    return t


def strength(q: pd.DataFrame) -> pd.DataFrame:
    """In-play Platt slope at 25/50/75% elapsed by the team's closing pre-game price (H11), team markets."""
    snap = pd.read_parquet(WORK / "pregame_snap.parquet")
    pre = snap[(snap.h == 0) & snap.two_sided].assign(pre=lambda d: (d.bid + d.ask) / 2)[["ticker", "pre"]]
    x = q[(q.clock == "state") & q.two_sided & q.mid.between(0.01, 0.99) & ~q.is_tie].merge(pre, on="ticker")
    x["pbin"] = pd.cut(x.pre, [0, .2, .35, .65, .8, 1], labels=["<20", "20-35", "35-65", "65-80", ">80"])
    rows = []
    for (grp, k, b), g in x.groupby(["grp", "k", "pbin"], observed=True):
        if g.event_ticker.nunique() < 150:
            continue
        r = platt(g.mid.values, g.win.values, g.event_ticker.values, n=300)
        r.update(grp=grp, k=k, pbin=b)
        rows.append(r)
    t = pd.DataFrame(rows)
    t.to_csv(WORK / "inplay_strength.csv", index=False)
    print(t[["grp", "k", "pbin", "games", "b", "b_lo", "b_hi"]].to_string())
    # tradability: buy YES at the ask 80-95c at 25% / 50% elapsed for pre-game favourites > 80c
    rows = []
    g = x[x.ask.between(0.80, 0.95) & (x.pre > 0.8) & x.k.isin([0.25, 0.5]) & (x.grp != "soccer")].copy()
    g["pnl"] = g.win - g.ask - TAKER_FEE * g.ask * (1 - g.ask)
    for (k, sp), h in g.groupby(["k", "split"]):
        ev = h.groupby("event_ticker")[["pnl", "ask"]].sum()
        e, lo, hi = boot_ratio(ev.pnl.values, ev.ask.values, seed=23)
        rows.append(dict(k=k, split=sp, markets=len(h), ret=e, lo=lo, hi=hi))
    pd.DataFrame(rows).to_csv(WORK / "inplay_strength_trade.csv", index=False)
    print(pd.DataFrame(rows).to_string())
    return t


def figure(sl: pd.DataFrame, st: pd.DataFrame):
    style.setup()
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_W, 2.4), gridspec_kw=dict(width_ratios=[1.1, 1, 1.1]))
    ks = [60, 30, 10, 5, 2]
    xs = np.arange(len(ks))
    ax = axes[0]
    for i, (clock, lab) in enumerate([("close", "Minutes before close_time"), ("sched", "Minutes before scheduled end")]):
        r = sl[(sl.grp == "us") & (sl.clock == clock)].set_index("k").reindex([float(k) for k in ks])
        ax.errorbar(xs + (i - 0.5) * 0.12, r.b, yerr=[r.b - r.b_lo, r.b_hi - r.b], fmt=style.MARKERS[i] + style.LINES[i],
                    color=style.PALETTE[i], ms=3.5, lw=0.9, mfc="white" if i else style.PALETTE[i], label=lab)
    ax.axhline(1, color=style.GREY, lw=0.6, zorder=0)
    ax.set_xticks(xs)
    ax.set_xticklabels([str(k) for k in ks])
    ax.set_xlabel("Minutes before the end")
    ax.set_ylabel("Platt slope $b$")
    ax.set_yscale("log")
    ax.set_yticks([0.8, 1, 1.5, 2, 3, 4])
    ax.set_yticklabels(["0.8", "1", "1.5", "2", "3", "4"])
    ax.legend(loc="upper left", fontsize=7)
    ax.set_title("(a) US clock sports: two clocks")
    ax = axes[1]
    fs = [0.25, 0.5, 0.75, 0.9]
    for i, grp in enumerate(["us", "mlb", "soccer"]):
        r = sl[(sl.grp == grp) & (sl.clock == "state")].set_index("k").reindex(fs)
        ax.errorbar(np.arange(4) + (i - 1) * 0.12, r.b, yerr=[r.b - r.b_lo, r.b_hi - r.b], fmt=style.MARKERS[i] + style.LINES[i],
                    color=style.PALETTE[i], ms=3.5, lw=0.9, mfc="white" if i == 1 else style.PALETTE[i], label=GLAB[grp])
    ax.axhline(1, color=style.GREY, lw=0.6, zorder=0)
    ax.set_xticks(range(4))
    ax.set_xticklabels(["25%", "50%", "75%", "90%"])
    ax.set_xlabel("Share of regulation elapsed")
    ax.set_ylabel("Platt slope $b$")
    ax.set_ylim(0.7, 1.4)
    ax.legend(loc="upper left", fontsize=7)
    ax.set_title("(b) Game-state clock")
    ax = axes[2]
    bins = ["<20", "20-35", "35-65", "65-80", ">80"]
    for i, k in enumerate([0.25, 0.5, 0.75]):
        r = st[(st.grp == "us") & (st.k == k)].set_index("pbin").reindex(bins)
        ax.errorbar(np.arange(5) + (i - 1) * 0.12, r.b, yerr=[r.b - r.b_lo, r.b_hi - r.b], fmt=style.MARKERS[i],
                    color=style.PALETTE[i], ms=3.5, lw=0.9, mfc="white" if i == 1 else style.PALETTE[i],
                    label=f"{int(k * 100)}% elapsed")
    ax.axhline(1, color=style.GREY, lw=0.6, zorder=0)
    ax.set_xticks(range(5))
    ax.set_xticklabels(bins)
    ax.set_xlabel("Team's closing pre-game price (cents)")
    ax.set_ylabel("Platt slope $b$")
    ax.set_ylim(0.6, 1.6)
    ax.legend(loc="upper left", fontsize=7)
    ax.set_title("(c) US clock sports by strength")
    fig.tight_layout(w_pad=0.8)
    fig.savefig(FIGS / "fig_inplay.pdf")


def table(sl: pd.DataFrame, lf: pd.DataFrame, os_: pd.DataFrame):
    lines = [r"\begin{tabular}{l l r r r r}", r"\toprule",
             r"Clock & Point & \multicolumn{1}{c}{Games} & \multicolumn{1}{c}{Platt slope $b$} & "
             r"\multicolumn{1}{c}{One-sided books} & \multicolumn{1}{c}{Age of last two-sided quote} \\",
             r" & & & & & \multicolumn{1}{c}{if one-sided (min)} \\", r"\midrule"]
    for clock, lab, ks in (("close", "close\\_time (leaks)", [60.0, 30.0, 10.0, 5.0, 2.0]),
                           ("sched", "Scheduled end", [60.0, 30.0, 10.0, 5.0, 2.0]),
                           ("state", "Game state", [0.25, 0.5, 0.75, 0.9])):
        for i, k in enumerate(ks):
            r = sl[(sl.grp == "us") & (sl.clock == clock) & (sl.k == k)]
            o = os_[(os_.grp == "us") & (os_.clock == clock) & (os_.k == k)]
            if r.empty:
                continue
            r, o = r.iloc[0], o.iloc[0]
            pt = f"{int(k)} min before" if clock != "state" else f"{int(100 * k)}\\% elapsed"
            lines.append(f"{lab if i == 0 else ''} & {pt} & {r.games:,} & {r.b:.2f} [{r.b_lo:.2f}, {r.b_hi:.2f}] & "
                         f"{100 * o.share_onesided:.1f}\\% & {o.age2_med:.1f} \\\\")
        lines.append(r"\addlinespace")
    lines[-1] = r"\bottomrule"
    lines += [r"\end{tabular}"]
    (TABLES / "tab_inplay.tex").write_text("\n".join(lines))
    lines = [r"\begin{tabular}{l r r r r}", r"\toprule",
             r"Entry point & \multicolumn{2}{c}{Before 2026} & \multicolumn{2}{c}{2026} \\",
             r"\cmidrule(lr){2-3} \cmidrule(lr){4-5}",
             r" & \multicolumn{1}{c}{Markets} & \multicolumn{1}{c}{Return per \$} & \multicolumn{1}{c}{Markets} & "
             r"\multicolumn{1}{c}{Return per \$} \\", r"\midrule"]
    for lab in dict.fromkeys(lf.clock):
        cells = []
        for sp in ("train", "test"):
            r = lf[(lf.clock == lab) & (lf.grp == "all") & (lf.split == sp)].iloc[0]
            cells.append(f"{r.markets:,} & {100 * r.ret:+.1f} [{100 * r.lo:+.1f}, {100 * r.hi:+.1f}]")
        lines.append(f"{lab.replace('%', chr(92) + '%').replace('close_time', 'close' + chr(92) + '_time')} & {cells[0]} & {cells[1]} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_late_fav.tex").write_text("\n".join(lines))


def main():
    q, m = load()
    pitfall_close(m)
    sl = slopes(q)
    os_ = onesided(q)
    lf = late_fav(q)
    st = strength(q)
    table(sl, lf, os_)
    figure(sl, st)


if __name__ == "__main__":
    main()
