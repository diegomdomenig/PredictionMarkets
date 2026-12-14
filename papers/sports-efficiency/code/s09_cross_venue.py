"""Kalshi vs Polymarket on the same games (rebuild of analysis/h13_cross_venue.py on the paper sample).

Polymarket: 1-minute price history per outcome token (CLOB prices-history; one price per minute, no bid/ask),
kept by the archive for about a week per daily run, plus daily market-metadata snapshots (Gamma API). Moneyline
markets are matched to Kalshi game markets with the matcher of analysis/h13_cross_venue.py (start within 3 h of
Polymarket's gameStartTime, both team names must match; soccer Yes/No markets to the Kalshi team or tie market).

Grid: every minute from 6 h before the scheduled start to the last ESPN play. Kalshi: prevailing quote (latest
1-min candle, two-sided). Polymarket: latest price point at most 120 s old, mapped to the Kalshi contract.
Markets whose median |gap| exceeds 10c are name-mapping errors (e.g. two Los Angeles teams) and are dropped.

Measures: |Kalshi mid - Polymarket| by phase; share of minutes with the Polymarket price inside Kalshi's
bid-ask; apparent arbitrage (Kalshi bid > PM + x or Kalshi ask < PM - x) and the length of such episodes;
lead-lag of 1-minute changes in play (both lags jointly, game-clustered SEs); accuracy 30 min before the start.

Outputs: tables/tab_cross_venue.tex, work/xv_*.csv, figures/fig_cross_venue.pdf
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

import style
from common import CUTOFF, FIGS, R, ROOT, TABLES, WORK, con, markets

sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT))
from h13_cross_venue import match, pm_markets  # noqa: E402


def ols_cluster(y, X, groups):
    X = np.column_stack([np.ones(len(X)), X])
    XtX_inv = np.linalg.inv(X.T @ X)
    b = XtX_inv @ X.T @ y
    e = y - X @ b
    meat = np.zeros((X.shape[1], X.shape[1]))
    for g in np.unique(groups):
        i = groups == g
        s = X[i].T @ e[i]
        meat += np.outer(s, s)
    V = XtX_inv @ meat @ XtX_inv
    return b, np.sqrt(np.diag(V))


def main():
    c = con(mem="3GB", threads=4)
    pr = f"read_parquet('{R}/data/polymarket/prices_1m/*/*.parquet', hive_partitioning = false)"
    lo, hi = c.execute(f"select min(ts), max(ts) from {pr}").fetchall()[0]
    pm = pm_markets(c)
    m = markets()
    km = m[(m.start_ts >= lo) & (m.start_ts <= min(hi, CUTOFF))].copy()
    km["win"] = km.yes_won
    km = km[["ticker", "event_ticker", "series", "yes_sub_title", "code", "win", "start_ts", "home", "away", "espn_id",
             "last_play"]]
    mp = match(pm, km.drop(columns="last_play"))
    km = km.merge(mp, on="ticker")
    print(f"Polymarket window {pd.to_datetime(lo, unit='s')} .. {pd.to_datetime(hi, unit='s')}; matched {len(km)} markets, "
          f"{km.event_ticker.nunique()} games")
    c.register("km", km[["ticker", "event_ticker", "series", "win", "start_ts", "last_play", "token", "sign"]])
    grid = c.execute(f"""
    with g as (select km.*, unnest(range((km.start_ts - 6 * 3600) // 60 * 60, km.last_play, 60)) as t from km),
    cd as (select ticker, ts, bid_c / 1e4 as bid, ask_c / 1e4 as ask
           from read_parquet('{R}/data/kalshi/candles/*/*.parquet', hive_partitioning = false)
           where ticker in (select ticker from km)),
    p as (select token, ts, price / 1e4 as pp from {pr} where token in (select token from km)),
    gk as (select g.*, cd.bid, cd.ask from g asof left join cd on g.ticker = cd.ticker and cd.ts <= g.t)
    select gk.ticker, gk.event_ticker, gk.series, gk.win, gk.start_ts, gk.t, gk.bid, gk.ask,
           case when gk.t - p.ts <= 120 then (case when gk.sign = 1 then p.pp else 1 - p.pp end) end as pmp
    from gk asof left join p on gk.token = p.token and p.ts <= gk.t
    """).df()
    grid = grid[(grid.bid > 0) & (grid.ask < 1) & (grid.ask > grid.bid) & grid.pmp.notna()].copy()
    grid["kmid"] = (grid.bid + grid.ask) / 2
    grid["phase"] = np.where(grid.t < grid.start_ts, "pre", "in")
    grid["gap"] = grid.kmid - grid.pmp
    med = grid.groupby("ticker").gap.apply(lambda s: s.abs().median())
    bad = med[med > 0.10].index
    print(f"dropping {len(bad)} of {len(med)} markets with median |gap| > 10c")
    dr = grid[grid.ticker.isin(bad)].groupby(["ticker", "event_ticker", "series"]).agg(
        minutes=("t", "size"), med_abs_gap=("gap", lambda x: x.abs().median()), kmid=("kmid", "median"),
        pmp=("pmp", "median")).reset_index()
    dr.to_csv(WORK / "xv_dropped.csv", index=False)  # listed in NOTES.md (checked by hand)
    grid = grid[~grid.ticker.isin(bad)]
    grid.to_parquet(WORK / "xv_grid.parquet")
    info = dict(window_lo=str(pd.to_datetime(lo, unit="s")), window_hi=str(pd.to_datetime(hi, unit="s")),
                markets=grid.ticker.nunique(), games=grid.event_ticker.nunique(), minutes=len(grid), dropped=len(bad),
                matched_markets=len(med))
    print(info)
    pd.Series(info).to_csv(WORK / "xv_info.csv")
    print(grid.groupby("series").event_ticker.nunique())

    rows = []
    for ph, g in list(grid.groupby("phase")) + [("all", grid)]:
        a = g.gap.abs()
        inside = ((g.pmp >= g.bid - 1e-9) & (g.pmp <= g.ask + 1e-9)).mean()
        r = dict(phase=ph, minutes=len(g), games=g.event_ticker.nunique(), mean_gap=g.gap.mean(), mae=a.mean(),
                 p50=a.quantile(.5), p90=a.quantile(.9), p99=a.quantile(.99), inside=inside,
                 spread=(g.ask - g.bid).mean())
        for x in (0.02, 0.03, 0.05):
            hit = (g.bid > g.pmp + x) | (g.ask < g.pmp - x)
            r[f"arb{int(x * 100)}"] = hit.mean()
        rows.append(r)
    gaps = pd.DataFrame(rows)
    gaps.to_csv(WORK / "xv_gaps.csv", index=False)
    print(gaps.to_string())

    # episodes of apparent arbitrage > 3c: consecutive minutes per market
    g = grid.sort_values(["ticker", "t"]).copy()
    g["hit"] = (g.bid > g.pmp + 0.03) | (g.ask < g.pmp - 0.03)
    g["new"] = g.hit & ~(g.groupby("ticker").hit.shift(1, fill_value=False) & (g.groupby("ticker").t.diff() == 60))
    g["ep"] = g.new.cumsum()
    ep = g[g.hit].groupby("ep").agg(phase=("phase", "first"), length=("t", "size"))
    eps = ep.groupby("phase").length.describe(percentiles=[.5, .9, .99])
    eps.to_csv(WORK / "xv_episodes.csv")
    pre = g[g.hit & (g.phase == "pre")].groupby("ep").agg(
        ticker=("ticker", "first"), series=("series", "first"), start=("t", "min"), minutes=("t", "size"),
        to_start_min=("start_ts", "first"), kbid=("bid", "median"), kask=("ask", "median"), pmp=("pmp", "median"))
    pre["to_start_min"] = (pre.to_start_min - pre.start) / 60
    pre["start"] = pd.to_datetime(pre.start, unit="s")
    pre.to_csv(WORK / "xv_pre_episodes.csv", index=False)
    print(pre.to_string())
    print(eps)

    # lead-lag in play: dK_t on dK_{t-1}, dPM_{t-1}; dPM_t on dPM_{t-1}, dK_{t-1}
    ll = grid[grid.phase == "in"].sort_values(["ticker", "t"]).copy()
    cont = ll.groupby("ticker").t.diff() == 60
    ll["dk"] = ll.groupby("ticker").kmid.diff().where(cont)
    ll["dp"] = ll.groupby("ticker").pmp.diff().where(cont)
    ll["dk1"] = ll.groupby("ticker").dk.shift(1)
    ll["dp1"] = ll.groupby("ticker").dp.shift(1)
    ll = ll.dropna(subset=["dk", "dp", "dk1", "dp1"])
    grp = np.unique(ll.event_ticker.astype(str), return_inverse=True)[1]
    bk, sk = ols_cluster(ll.dk.values, ll[["dk1", "dp1"]].values, grp)
    bp, sp_ = ols_cluster(ll.dp.values, ll[["dp1", "dk1"]].values, grp)
    b0, s0 = ols_cluster(ll.dp.values, ll[["dk"]].values, grp)
    lead = pd.DataFrame([
        dict(eq="Kalshi change", own_lag=bk[1], own_se=sk[1], cross_lag=bk[2], cross_se=sk[2]),
        dict(eq="Polymarket change", own_lag=bp[1], own_se=sp_[1], cross_lag=bp[2], cross_se=sp_[2]),
        dict(eq="contemporaneous PM on Kalshi", own_lag=b0[1], own_se=s0[1], cross_lag=np.nan, cross_se=np.nan,
             corr=np.corrcoef(ll.dk, ll.dp)[0, 1])])
    lead["obs"] = len(ll)
    lead.to_csv(WORK / "xv_leadlag.csv", index=False)
    print(lead.to_string())

    # accuracy 30 min before the scheduled start
    snap = grid[(grid.t <= grid.start_ts - 1800) & (grid.t > grid.start_ts - 1800 - 300)].sort_values("t").groupby("ticker").last()
    y = snap.win.astype(float).values

    def lls(p):
        p = np.clip(p, 0.005, 0.995)
        return -(y * np.log(p) + (1 - y) * np.log(1 - p))
    dB = (snap.kmid.values - y) ** 2 - (snap.pmp.values - y) ** 2
    ev = np.unique(snap.event_ticker.astype(str), return_inverse=True)[1]
    rng = np.random.default_rng(31)
    G = ev.max() + 1
    sums = np.bincount(ev, dB, G)
    cnt = np.bincount(ev, None, G)
    bs = [sums[i].sum() / cnt[i].sum() for i in (rng.integers(0, G, G) for _ in range(2000))]
    acc = dict(markets=len(snap), games=G, brier_k=((snap.kmid - y) ** 2).mean(), brier_p=((snap.pmp - y) ** 2).mean(),
               ll_k=lls(snap.kmid.values).mean(), ll_p=lls(snap.pmp.values).mean(), d=dB.mean(),
               d_lo=np.quantile(bs, .025), d_hi=np.quantile(bs, .975))
    pd.Series(acc).to_csv(WORK / "xv_accuracy.csv")
    print(acc)
    fees = pm[pm.conditionId.isin(mp.conditionId)][["feesEnabled", "takerBaseFee"]].astype(str).value_counts()
    fees.to_csv(WORK / "xv_pm_fees.csv")
    print(fees)

    # table
    G2 = gaps.set_index("phase")
    lines = [r"\begin{tabular}{l r r r}", r"\toprule", r" & \multicolumn{1}{c}{Pre-game} & \multicolumn{1}{c}{In play} & \multicolumn{1}{c}{All} \\", r"\midrule"]
    def row(lab, f):
        lines.append(lab + " & " + " & ".join(f(G2.loc[p]) for p in ("pre", "in", "all")) + r" \\")
    row("Matched market-minutes", lambda r: f"{int(r.minutes):,}")
    row("Games", lambda r: f"{int(r.games):,}")
    row(r"Mean Kalshi mid $-$ Polymarket (\textcent)", lambda r: f"{100 * r.mean_gap:+.2f}")
    row(r"Median $|$gap$|$ (\textcent)", lambda r: f"{100 * r.p50:.1f}")
    row(r"90th percentile $|$gap$|$ (\textcent)", lambda r: f"{100 * r.p90:.1f}")
    row(r"99th percentile $|$gap$|$ (\textcent)", lambda r: f"{100 * r.p99:.1f}")
    row(r"Mean Kalshi spread (\textcent)", lambda r: f"{100 * r.spread:.2f}")
    row(r"Polymarket price inside Kalshi bid--ask", lambda r: f"{100 * r.inside:.1f}\\%")
    for x in (2, 3, 5):
        row(f"Kalshi quote crosses Polymarket by $>${x}\\textcent", lambda r, x=x: f"{100 * r[f'arb{x}']:.2f}\\%")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_cross_venue.tex").write_text("\n".join(lines))

    # figure: distribution of the gap, pre vs in play; and an example scatter of mids at T-30 min
    style.setup()
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_W, 2.4))
    ax = axes[0]
    bins = np.arange(-5.5, 5.6, 1.0)
    for i, (ph, lab) in enumerate([("pre", "Pre-game"), ("in", "In play")]):
        x = 100 * grid[grid.phase == ph].gap.clip(-5, 5)
        h, _ = np.histogram(x, bins=bins)
        ax.step(bins[:-1] + 0.5, 100 * h / h.sum(), where="mid", color=style.PALETTE[i], ls=style.LINES[i], label=lab, lw=1.1)
    ax.set_xlabel("Kalshi mid $-$ Polymarket price (cents, clipped at $\\pm$5)")
    ax.set_ylabel("Share of market-minutes (%)")
    ax.set_yscale("log")
    ax.legend(loc="upper right")
    ax.set_title("(a) Price gap, every matched minute")
    ax = axes[1]
    ax.plot([0, 100], [0, 100], color=style.GREY, lw=0.6, zorder=0)
    ax.scatter(100 * snap.pmp, 100 * snap.kmid, s=4, color=style.BLUE, alpha=0.5, lw=0)
    ax.set_xlabel("Polymarket price (cents)")
    ax.set_ylabel("Kalshi mid (cents)")
    ax.set_title("(b) 30 minutes before the start")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.set_aspect("equal")
    fig.tight_layout()
    fig.savefig(FIGS / "fig_cross_venue.pdf")


if __name__ == "__main__":
    main()
