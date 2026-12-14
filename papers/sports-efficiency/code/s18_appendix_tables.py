"""Appendix tables built from results computed earlier (no new estimation).

Tables:  tab_robust.tex     (robustness of the 50-80c pre-game taker loss; from s17's robust_fav*.csv)
         tab_markouts.tex   (pre-game half-spread and markouts by trade size; from s12's decomp_markouts_size.csv)
         tab_jump_delay.tex (unconditional taker returns after jumps by delay; from s14's jumps_fills_delay.csv)
Also:    work/xv_by_league.csv (games in the cross-venue sample by league, cited in the text)
         work/candle_continuity.csv (share of gaps between consecutive one-minute candles after which the next
         candle opens at the previous close: evidence that candles are written only when something changes)
"""
from __future__ import annotations

import pandas as pd

from common import LEAGUE, SERIES, TABLES, WORK, candles_path, con


def ci(e, lo, hi, scale=100, d=1, sign=True):
    f = f"{{:+.{d}f}}" if sign else f"{{:.{d}f}}"
    return f"{f.format(scale * e)} [{f.format(scale * lo)}, {f.format(scale * hi)}]"


def robust():
    r = pd.read_csv(WORK / "robust_fav.csv")
    q = pd.read_csv(WORK / "robust_fav_quarter.csv")
    b = pd.read_csv(WORK / "returns_band.csv")
    b = b[(b.phase == "pre") & (b.band == "50-80c")].set_index("split")
    lines = [r"\begin{tabular}{l r r}", r"\toprule",
             r"Specification & \multicolumn{1}{c}{2025} & \multicolumn{1}{c}{2026} \\", r"\midrule"]
    lines.append(f"Baseline (dollar-weighted) & {ci(b.loc['train','net'], b.loc['train','n_lo'], b.loc['train','n_hi'])}"
                 f" & {ci(b.loc['test','net'], b.loc['test','n_lo'], b.loc['test','n_hi'])} \\\\")
    rr = r.set_index(["check", "split"])
    for chk, lab in [("equal weight per game", "Equal weight per game"),
                     ("MLB fee multiplier 0.5", "MLB taker fee at half rate")]:
        a, t = rr.loc[(chk, "train")], rr.loc[(chk, "test")]
        lines.append(f"{lab} & {ci(a.est, a.lo, a.hi)} & {ci(t.est, t.lo, t.hi)} \\\\")
    lo_a, hi_a = rr.loc[("leave one league out: min", "train")], rr.loc[("leave one league out: max", "train")]
    lo_t, hi_t = rr.loc[("leave one league out: min", "test")], rr.loc[("leave one league out: max", "test")]
    lines.append(f"Leave one league out: range & {100 * lo_a.est:+.1f} to {100 * hi_a.est:+.1f} & "
                 f"{100 * lo_t.est:+.1f} to {100 * hi_t.est:+.1f} \\\\")
    ra, rt = rr.loc[("extra cost if every fill rounded up by 0.5c", "train")], \
        rr.loc[("extra cost if every fill rounded up by 0.5c", "test")]
    lines.append(f"Extra cost if every fill paid $+0.5$\\textcent{{}} & {100 * ra.est:+.3f} & {100 * rt.est:+.3f} \\\\")
    lines += [r"\addlinespace", r"\multicolumn{3}{l}{\emph{By calendar quarter of the game}} \\"]
    for x in q.itertuples():
        col = ci(x.est, x.lo, x.hi)
        a, t = (col, "") if x.quarter.startswith("2025") else ("", col)
        lines.append(f"\\quad {x.quarter} ({x.games:,} games, \\${x.usd / 1e6:,.0f}m) & {a} & {t} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_robust.tex").write_text("\n".join(lines))


def markouts():
    m = pd.read_csv(WORK / "decomp_markouts_size.csv")
    lab = {"a<10": "1--9", "b10-99": "10--99", "c100-999": "100--999", "d1000+": "1,000+"}
    lines = [r"\begin{tabular}{l l r r r r r}", r"\toprule",
             r"Contracts & Period & \multicolumn{1}{c}{Games} & \multicolumn{1}{c}{Half-spread} & "
             r"\multicolumn{1}{c}{Markout 5 min} & \multicolumn{1}{c}{Markout 30 min} & "
             r"\multicolumn{1}{c}{Markout to start} \\", r"\midrule"]
    for s in ["a<10", "b10-99", "c100-999", "d1000+"]:
        for sp in ["train", "test"]:
            x = m[(m["size"] == s) & (m.split == sp)].iloc[0]
            name = lab[s] if sp == "train" else ""
            lines.append(f"{name} & {'Pre-2026' if sp == 'train' else '2026'} & {x.games:,.0f} & {x.spread:+.2f} & "
                         f"{ci(x.d5, x.d5_lo, x.d5_hi, 1, 2)} & {ci(x.d30, x.d30_lo, x.d30_hi, 1, 2)} & "
                         f"{ci(x.drift, x.drift_lo, x.drift_hi, 1, 2)} \\\\")
        if s != "d1000+":
            lines.append(r"\addlinespace")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_markouts.tex").write_text("\n".join(lines))


def jump_delay():
    d = pd.read_csv(WORK / "jumps_fills_delay.csv")
    grp = {"us": "US clock sports", "mlb": "MLB", "soccer": "Soccer"}
    delays = sorted(d.delay.unique())
    dl = {x: "--".join(str(int(v)) for v in x.rstrip("s").split("-")) + " s" for x in delays}
    lines = [r"\begin{tabular}{l l r r r r}", r"\toprule",
             r" & & \multicolumn{2}{c}{With the jump} & \multicolumn{2}{c}{Against the jump} \\",
             r"\cmidrule(lr){3-4} \cmidrule(lr){5-6}",
             r"Sport & Delay & \multicolumn{1}{c}{Return (\%)} & \multicolumn{1}{c}{\$m} & "
             r"\multicolumn{1}{c}{Return (\%)} & \multicolumn{1}{c}{\$m} \\", r"\midrule"]
    for g in ["us", "mlb", "soccer"]:
        for i, de in enumerate(delays):
            w = d[(d.grp == g) & (d.direction == "with") & (d.delay == de)].iloc[0]
            a = d[(d.grp == g) & (d.direction == "against") & (d.delay == de)].iloc[0]
            lines.append(f"{grp[g] if i == 0 else ''} & {dl[de]} & {ci(w.ret, w.lo, w.hi)} & {w.usd / 1e6:,.0f} & "
                         f"{ci(a.ret, a.lo, a.hi)} & {a.usd / 1e6:,.0f} \\\\")
        if g != "soccer":
            lines.append(r"\addlinespace")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_jump_delay.tex").write_text("\n".join(lines))


def xv_league():
    g = pd.read_parquet(WORK / "xv_grid.parquet", columns=["event_ticker", "series"])
    out = g.groupby("series").event_ticker.nunique().rename("games").reset_index()
    out["league"] = out.series.map(LEAGUE)
    out.sort_values("games", ascending=False).to_csv(WORK / "xv_by_league.csv", index=False)
    print(out.to_string())


def candle_continuity():
    c = con(mem="3GB", threads=4)
    rows = []
    for ser in SERIES:
        r = c.execute(f"""
        with x as (select ticker, ts, bid_o, ask_o,
                          lag(ts) over w as pts, lag(bid_c) over w as pbid, lag(ask_c) over w as pask
                   from {candles_path(ser)} window w as (partition by ticker order by ts))
        select count(*) filter (where ts - pts > 60) as gaps,
               count(*) filter (where ts - pts > 60 and bid_o = pbid and ask_o = pask) as same
        from x where pts is not null""").fetchone()
        rows.append(dict(series=ser, gaps=r[0], same=r[1]))
    d = pd.DataFrame(rows)
    d.loc[len(d)] = dict(series="all", gaps=d.gaps.sum(), same=d.same.sum())
    d["share"] = d.same / d.gaps
    d.to_csv(WORK / "candle_continuity.csv", index=False)
    print(d.to_string())


def main():
    robust()
    markouts()
    jump_delay()
    xv_league()
    candle_continuity()


if __name__ == "__main__":
    main()
