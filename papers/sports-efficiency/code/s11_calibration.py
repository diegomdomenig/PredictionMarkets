"""Pre-game calibration of the Kalshi mid (work/pregame_snap.parquet).

  * Platt slope / intercept by horizon before the first play, US leagues vs soccer, train vs test
  * calibration curve (5c bins) at the closing pre-game quote, with game-bootstrap CIs
  * accuracy (Brier, log loss) by horizon on a balanced panel of games quoted at every horizon
  * mid residuals (outcome - mid, cents) for favourites by subgroup: popular teams, home/away, weekday/weekend,
    prime time, spread tercile, soccer draws
Outputs: tables/tab_platt.tex, tables/tab_subgroups.tex, figures/fig_calibration.pdf, work/calib_*.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import style
from common import FIGS, SOCCER, SPLIT, TABLES, WORK, boot_ratio, markets, platt

HZ_LABEL = {1440: "24 h", 720: "12 h", 360: "6 h", 120: "2 h", 60: "1 h", 30: "30 min", 10: "10 min", 2: "2 min",
            0: "Close"}


def load() -> pd.DataFrame:
    m = markets()
    s = pd.read_parquet(WORK / "pregame_snap.parquet")
    s = s[s.two_sided].merge(m, on="ticker")
    s["mid"] = (s.bid + s.ask) / 2
    s["spread"] = s.ask - s.bid
    s["win"] = s.yes_won.astype(float)
    s["sport"] = np.where(s.series.isin(SOCCER), "soccer", "us")
    s = s[s.mid.between(0.01, 0.99)]
    return s


def platt_table(s: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (sport, h, sp), g in s.groupby(["sport", "h", "split"]):
        r = platt(g.mid.values, g.win.values, g.event_ticker.values, n=300)
        r.update(sport=sport, h=h, split=sp, brier=((g.mid - g.win) ** 2).mean())
        rows.append(r)
    for (h, sp), g in s.groupby(["h", "split"]):
        r = platt(g.mid.values, g.win.values, g.event_ticker.values, n=300)
        r.update(sport="all", h=h, split=sp, brier=((g.mid - g.win) ** 2).mean())
        rows.append(r)
    t = pd.DataFrame(rows)
    t.to_csv(WORK / "calib_platt.csv", index=False)
    write_platt_tex(t)
    print(t[t.sport != "all"][["sport", "h", "split", "games", "b", "b_lo", "b_hi", "a", "a_lo", "a_hi"]].to_string())
    return t


def write_platt_tex(t: pd.DataFrame):
    lines = [r"\begin{tabular}{l r r r r r r}", r"\toprule",
             r" & \multicolumn{3}{c}{Before 2026} & \multicolumn{3}{c}{2026} \\",
             r"\cmidrule(lr){2-4} \cmidrule(lr){5-7}",
             r"Horizon & \multicolumn{1}{c}{Games} & \multicolumn{1}{c}{Slope $b$} & \multicolumn{1}{c}{Brier} & "
             r"\multicolumn{1}{c}{Games} & \multicolumn{1}{c}{Slope $b$} & \multicolumn{1}{c}{Brier} \\"]
    for sport, lab in (("us", "US leagues"), ("soccer", "Soccer (team and draw markets)")):
        lines += [r"\midrule", f"\\multicolumn{{7}}{{l}}{{\\emph{{{lab}}}}} \\\\"]
        for h in [1440, 720, 360, 120, 60, 30, 10, 2, 0]:
            cells = []
            for sp in ("train", "test"):
                r = t[(t.sport == sport) & (t.h == h) & (t.split == sp)]
                if r.empty:
                    cells.append("-- & -- & --")
                    continue
                r = r.iloc[0]
                cells.append(f"{r.games:,} & {r.b:.3f} [{r.b_lo:.2f}, {r.b_hi:.2f}] & {r.brier:.4f}")
            lines.append(f"\\quad {HZ_LABEL[h]} & {cells[0]} & {cells[1]} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_platt.tex").write_text("\n".join(lines))


def curve(s: pd.DataFrame, n=500) -> pd.DataFrame:
    rows = []
    for (grp, sp, b), g in s.assign(bin=np.minimum((s.mid * 20).astype(int), 19)).groupby(["sport", "split", "bin"]):
        ev = g.assign(r=g.win - g.mid, one=1.0).groupby("event_ticker")[["r", "one", "mid"]].sum()
        e, lo, hi = boot_ratio(ev.r.values, ev.one.values, n=n, seed=4)
        rows.append(dict(sport=grp, split=sp, bin=b, mid=ev.mid.sum() / ev.one.sum(), markets=int(ev.one.sum()),
                         games=len(ev), resid=e, lo=lo, hi=hi))
    for (sp, b), g in s.assign(bin=np.minimum((s.mid * 20).astype(int), 19)).groupby(["split", "bin"]):
        ev = g.assign(r=g.win - g.mid, one=1.0).groupby("event_ticker")[["r", "one", "mid"]].sum()
        e, lo, hi = boot_ratio(ev.r.values, ev.one.values, n=n, seed=4)
        rows.append(dict(sport="all", split=sp, bin=b, mid=ev.mid.sum() / ev.one.sum(), markets=int(ev.one.sum()),
                         games=len(ev), resid=e, lo=lo, hi=hi))
    return pd.DataFrame(rows)


def band_resid(s: pd.DataFrame) -> pd.DataFrame:
    """Mean outcome minus mid by band at the closing quote (cents), US / soccer, train / test."""
    s = s.assign(band=pd.cut(s.mid, [0, .2, .5, .8, 1], labels=["01-20c", "20-50c", "50-80c", "80-99c"]))
    rows = []
    for keys, g in s.groupby(["sport", "band", "split"], observed=True):
        ev = g.assign(r=g.win - g.mid, one=1.0).groupby("event_ticker")[["r", "one"]].sum()
        e, lo, hi = boot_ratio(ev.r.values, ev.one.values, seed=5)
        rows.append(dict(zip(["sport", "band", "split"], keys), markets=int(ev.one.sum()), resid=e, lo=lo, hi=hi))
    return pd.DataFrame(rows)


def accuracy_panel(s: pd.DataFrame) -> pd.DataFrame:
    hs = [1440, 360, 120, 60, 30, 10, 2, 0]
    w = s[s.h.isin(hs)].pivot_table(index="ticker", columns="h", values="mid")
    keep = w.dropna().index
    p = s[s.ticker.isin(keep) & s.h.isin(hs)]
    rows = []
    for (sport, h), g in p.groupby(["sport", "h"]):
        pp = g.mid.clip(0.01, 0.99)
        ll = -(g.win * np.log(pp) + (1 - g.win) * np.log(1 - pp))
        ev = g.assign(b=(g.mid - g.win) ** 2, ll=ll, one=1.0).groupby("event_ticker")[["b", "ll", "one"]].sum()
        e, lo, hi = boot_ratio(ev.b.values, ev.one.values, seed=6)
        rows.append(dict(sport=sport, h=h, markets=len(g), games=g.event_ticker.nunique(), brier=e, b_lo=lo, b_hi=hi,
                         logloss=ev.ll.sum() / ev.one.sum(), spread=g.spread.mean()))
    t = pd.DataFrame(rows)
    t.to_csv(WORK / "calib_accuracy_panel.csv", index=False)
    print(t.to_string())
    return t


def subgroups(s: pd.DataFrame) -> pd.DataFrame:
    """Closing pre-game quote. Residual (outcome - mid, cents) for team markets, favourites (mid >= 0.5) vs
    underdogs; the popular-team ranking uses train-period pre-game volume only and is evaluated on test games."""
    c = s[(s.h == 0)].sort_values("ticker").copy()  # deterministic tie-breaking in the tercile ranks
    vol = pd.read_parquet(WORK / "team_volume_train.parquet").merge(markets()[["ticker", "series", "yes_sub_title"]], on="ticker")
    tv = vol.groupby(["series", "yes_sub_title"]).contracts.sum().reset_index()
    tv["pct"] = tv.groupby("series").contracts.rank(pct=True, ascending=False)
    pop = set(map(tuple, tv[tv.pct <= 0.2][["series", "yes_sub_title"]].values))
    c["popular"] = [(a, b) in pop for a, b in zip(c.series, c.yes_sub_title)]
    et = pd.to_datetime(c.start_ts, unit="s", utc=True).dt.tz_convert("America/New_York")
    c["weekend"] = et.dt.dayofweek >= 5
    c["prime"] = et.dt.hour >= 19
    c["fav"] = np.where(c.mid >= 0.5, "fav", "dog")
    c["sp_terc"] = c.groupby("sport").spread.transform(lambda x: pd.qcut(x.rank(method="first"), 3, labels=["tight", "mid", "wide"]))
    team = c[c.side.isin(["home", "away"])]
    rows = []

    def add(label, sub, fav=True):
        for f in (("fav", "dog") if fav else ("all",)):
            g = sub if f == "all" else sub[sub.fav == f]
            if g.event_ticker.nunique() < 50:
                continue
            ev = g.assign(r=g.win - g.mid, one=1.0).groupby("event_ticker")[["r", "one"]].sum()
            e, lo, hi = boot_ratio(ev.r.values, ev.one.values, seed=7)
            rows.append(dict(group=label, side=f, markets=len(g), games=len(ev), avg_mid=g.mid.mean(), resid=e, lo=lo, hi=hi))
    us = team[team.sport == "us"]
    so = team[team.sport == "soccer"]
    add("US, all games", us)
    add("US, pre-2026", us[us.split == "train"])
    add("US, 2026", us[us.split == "test"])
    add("US, 2026, popular team (top 20% pre-2026 volume)", us[(us.split == "test") & us.popular])
    add("US, 2026, other teams", us[(us.split == "test") & ~us.popular])
    add("US, home team", us[(us.side == "home") & (us.neutral != True)])  # noqa: E712
    add("US, away team", us[(us.side == "away") & (us.neutral != True)])  # noqa: E712
    add("US, weekend", us[us.weekend])
    add("US, weekday", us[~us.weekend])
    add("US, start 19:00 ET or later", us[us.prime])
    add("US, start before 19:00 ET", us[~us.prime])
    for t_ in ("tight", "mid", "wide"):
        add(f"US, spread tercile: {t_}", us[us.sp_terc == t_])
    add("Soccer, team markets", so)
    add("Soccer, 2026, popular team", so[(so.split == "test") & so.popular])
    add("Soccer, draw markets", c[c.side == "draw"], fav=False)
    t = pd.DataFrame(rows)
    t.to_csv(WORK / "calib_subgroups.csv", index=False)
    print(t.to_string())
    lines = [r"\begin{tabular}{l r r r r}", r"\toprule",
             r"Group & \multicolumn{2}{c}{Favourites (mid $\geq$ 50\textcent)} & \multicolumn{2}{c}{Underdogs (mid $<$ 50\textcent)} \\",
             r"\cmidrule(lr){2-3} \cmidrule(lr){4-5}",
             r" & \multicolumn{1}{c}{Markets} & \multicolumn{1}{c}{Outcome $-$ mid (\textcent)} & \multicolumn{1}{c}{Markets} & "
             r"\multicolumn{1}{c}{Outcome $-$ mid (\textcent)} \\", r"\midrule"]
    for gname in dict.fromkeys(t.group):
        f = t[(t.group == gname) & (t.side.isin(["fav", "all"]))]
        d = t[(t.group == gname) & (t.side == "dog")]
        fc = f"{f.iloc[0].markets:,} & {100 * f.iloc[0].resid:+.2f} [{100 * f.iloc[0].lo:+.2f}, {100 * f.iloc[0].hi:+.2f}]" if len(f) else "-- & --"
        dc = f"{d.iloc[0].markets:,} & {100 * d.iloc[0].resid:+.2f} [{100 * d.iloc[0].lo:+.2f}, {100 * d.iloc[0].hi:+.2f}]" if len(d) else "-- & --"
        if gname == "Soccer, draw markets":
            continue  # reported in the text (no favourite/underdog split)
        lines.append(f"{gname.replace('%', chr(92) + '%')} & {fc} & {dc} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_subgroups.tex").write_text("\n".join(lines))
    return t


def figure(cv: pd.DataFrame, pt: pd.DataFrame, acc: pd.DataFrame):
    style.setup()
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_W, 2.75), gridspec_kw=dict(width_ratios=[1.25, 1, 1]))
    ax = axes[0]
    for i, (sp, lab) in enumerate([("train", "Before 2026"), ("test", "2026")]):
        r = cv[(cv.sport == "all") & (cv.split == sp) & (cv.games >= 30)].sort_values("bin")
        x = 100 * r.mid + (i - 0.5) * 0.8
        ax.errorbar(x, 100 * r.resid, yerr=[100 * (r.resid - r.lo), 100 * (r.hi - r.resid)], fmt=style.MARKERS[i],
                    color=style.PALETTE[i], ms=3.2, lw=0.8, mfc="white" if i else style.PALETTE[i], label=lab)
    style.hline(ax)
    ax.set_xlabel("Closing pre-game mid (cents)")
    ax.set_ylabel("Win rate $-$ mid (pp)")
    ax.set_xlim(0, 100)
    ax.set_ylim(-8, 8)
    ax.legend(loc="lower left")
    ax.set_title("(a) Calibration at the close")
    ax = axes[1]
    hs = [1440, 360, 120, 60, 30, 10, 2, 0]
    xs = np.arange(len(hs))
    for i, (sport, lab) in enumerate([("us", "US leagues"), ("soccer", "Soccer")]):
        for j, sp in enumerate(("train", "test")):
            r = pt[(pt.sport == sport) & (pt.split == sp)].set_index("h").reindex(hs)
            off = (i * 2 + j - 1.5) * 0.09
            ax.errorbar(xs + off, r.b, yerr=[r.b - r.b_lo, r.b_hi - r.b], fmt=style.MARKERS[i], color=style.PALETTE[i],
                        ms=3, lw=0.7, mfc="white" if j else style.PALETTE[i],
                        label=f"{lab}, {'pre-2026' if sp == 'train' else '2026'}")
    ax.axhline(1, color=style.GREY, lw=0.6, zorder=0)
    ax.set_xticks(xs)
    ax.set_xticklabels(["24h", "6h", "2h", "1h", "30m", "10m", "2m", "0"], rotation=60)
    ax.set_xlabel("Time before first play")
    ax.set_ylabel("Platt slope $b$")
    ax.set_ylim(0.7, 1.3)
    ax.legend(loc="lower center", fontsize=6, ncol=2, handlelength=1.0, columnspacing=0.6, handletextpad=0.3)
    ax.set_title("(b) Slope by horizon")
    ax = axes[2]
    for i, (sport, lab) in enumerate([("us", "US leagues"), ("soccer", "Soccer")]):
        r = acc[acc.sport == sport].set_index("h").reindex(hs)
        base = r.brier.iloc[0]
        ax.plot(xs, 100 * (r.brier / base - 1), marker=style.MARKERS[i], color=style.PALETTE[i], ls=style.LINES[i], label=lab,
                ms=3.2)
    style.hline(ax)
    ax.set_xticks(xs)
    ax.set_xticklabels(["24h", "6h", "2h", "1h", "30m", "10m", "2m", "0"], rotation=60)
    ax.set_xlabel("Time before first play")
    ax.set_ylabel("Brier score vs 24 h (%)")
    ax.set_ylim(-1.6, 0.2)
    ax.legend(loc="center right")
    ax.set_title("(c) Information arrival")
    fig.tight_layout(w_pad=1.0)
    fig.savefig(FIGS / "fig_calibration.pdf")


def main():
    import sys
    if "--fig-only" in sys.argv:
        write_platt_tex(pd.read_csv(WORK / "calib_platt.csv"))
        figure(pd.read_csv(WORK / "calib_curve_close.csv"), pd.read_csv(WORK / "calib_platt.csv"),
               pd.read_csv(WORK / "calib_accuracy_panel.csv"))
        return
    s = load()
    print(s.groupby(["h", "sport"]).size().unstack())
    pt = platt_table(s)
    cv = curve(s[s.h == 0])
    cv.to_csv(WORK / "calib_curve_close.csv", index=False)
    br = band_resid(s[s.h == 0])
    br.to_csv(WORK / "calib_band_resid_close.csv", index=False)
    print(br.to_string())
    br30 = band_resid(s[s.h == 30])
    br30.to_csv(WORK / "calib_band_resid_30m.csv", index=False)
    acc = accuracy_panel(s)
    subgroups(s)
    figure(cv, pt, acc)


if __name__ == "__main__":
    main()
