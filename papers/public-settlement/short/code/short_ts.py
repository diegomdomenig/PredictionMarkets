"""Short paper: headline figure and a few extra aggregates for the Truth Social weekly taker rule.

    .venv/Scripts/python papers/public-settlement/short/code/short_ts.py

Reads only outputs of the long paper's pipeline (no network, no new pulls):
  out/nc/bt_KXTRUTHSOCIAL_scored.parquet   (bracket x decision-time rows: model prob, bid, ask, outcome)
  out/ts_taker.csv                          (returns by horizon, train/test)
  data/nowcast/politics/evcandles_60.parquet (hourly candle volume, for a rough size indication)
  data/nowcast/politics/markets.parquet      (lifetime contract volume per bracket)
Writes: short/figures/fig_strategy.pdf and short/code/short_ts.log (aggregates only; no raw quotes).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SHORT = HERE.parent
LONGCODE = SHORT.parent / "code"
sys.path.insert(0, str(LONGCODE))
import pscommon as P  # noqa: E402
from ts_analysis import load, taker_legs  # noqa: E402

FIG = SHORT / "figures"
FIG.mkdir(exist_ok=True)
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    LOG.append(s)


def ret(g):
    return g.pnl.sum() / g.cost.sum()


def main():
    d = load("KXTRUTHSOCIAL")
    t = taker_legs(d)
    te = t[t.set == "test"].copy()
    log(f"test trades {len(te)}, events {te.event.nunique()}, return {ret(te):.4f}, "
        f"P&L $ {te.pnl.sum():.2f} on cost $ {te.cost.sum():.2f} (one contract per signal)")
    ev = te.groupby("event").agg(pnl=("pnl", "sum"), cost=("cost", "sum"), n=("pnl", "size"))
    log(f"per event: mean signals {ev.n.mean():.1f}, median {ev.n.median():.0f}; mean cost $ {ev.cost.mean():.2f}; "
        f"mean P&L $ {ev.pnl.mean():.2f}; mean price paid {te.cost.mean():.3f}")

    # price bands of the contract bought
    bands = pd.cut(te.cost, [0, 0.15, 0.5, 0.85, 1.0], labels=["<15c", "15-50c", "50-85c", ">85c"])
    for b, g in te.groupby(bands, observed=True):
        log(f"band {b}: trades {len(g)}, return {ret(g):+.3f}, share of P&L {g.pnl.sum() / te.pnl.sum():.2f}")
    for s, g in te.groupby("side"):
        log(f"side {s}: mean price {g.cost.mean():.3f}")
    sp = (te.ask - te.bid) * 100
    q = d[(d.set == "test") & d.bid.notna() & d.ask.notna() & (d.ask > d.bid)]
    sq = (q.ask - q.bid) * 100
    log(f"spread at signals (c): median {sp.median():.1f}, p25 {sp.quantile(.25):.1f}, p75 {sp.quantile(.75):.1f}; "
        f"all quoted test bracket-times: median {sq.median():.1f}, p75 {sq.quantile(.75):.1f}")
    log(f"brackets per weekly ladder: mean {d.groupby('event').ticker.nunique().mean():.1f}")

    # execution sensitivity: pay k cents worse than the quoted touch on every contract (fee unchanged)
    for k in (1, 2, 3):
        g = te.assign(pnl=te.pnl - k / 100, cost=te.cost + k / 100)
        e2 = g.groupby("event").agg(pnl=("pnl", "sum"), cost=("cost", "sum"))
        lo, hi = P.boot_ratio(e2.pnl.values, e2.cost.values)
        log(f"slippage {k}c: return {ret(g):+.4f} [{lo:+.3f}, {hi:+.3f}]")

    # power: events needed to reject zero (one-sided 5%, 80% power) at a given true return,
    # using the linearised ratio estimator with the test-period event dispersion
    r = ret(te)
    u = ev.pnl - r * ev.cost
    sd_u, mc = u.std(ddof=1), ev.cost.mean()
    for true_r in (0.205, 0.10, 0.084):
        n = ((1.645 + 0.842) * sd_u / (true_r * mc)) ** 2
        log(f"power: true return {true_r:.3f} -> about {np.ceil(n):.0f} weekly events")

    # size indication: hourly volume in the signalled bracket, decision hour and the next 6 hours
    c = pd.read_parquet(SHORT.parents[2] / "data" / "nowcast" / "politics" / "evcandles_60.parquet",
                        columns=["ticker", "ts", "volume"])
    c = c[c.ticker.str.startswith("KXTRUTHSOCIAL-")]
    cg = {k: g.sort_values("ts") for k, g in c.groupby("ticker")}
    v1, v6 = [], []
    for q in te.itertuples():
        g = cg.get(q.ticker)
        tt = (q.we - pd.Timedelta(hours=q.H)).timestamp()
        if g is None:
            v1.append(0.0)
            v6.append(0.0)
            continue
        v1.append(g.volume[(g.ts > tt - 3600) & (g.ts <= tt)].sum())
        v6.append(g.volume[(g.ts > tt) & (g.ts <= tt + 6 * 3600)].sum())
    v1, v6 = np.array(v1), np.array(v6)
    log(f"bracket volume, hour before signal: median {np.median(v1):.0f}, p25 {np.percentile(v1, 25):.0f}, "
        f"p75 {np.percentile(v1, 75):.0f} contracts; share zero {np.mean(v1 == 0):.2f}")
    log(f"bracket volume, 6 h after signal: median {np.median(v6):.0f}, p25 {np.percentile(v6, 25):.0f}, "
        f"p75 {np.percentile(v6, 75):.0f} contracts")
    m = pd.read_parquet(SHORT.parents[2] / "data" / "nowcast" / "politics" / "markets.parquet",
                        columns=["event_ticker", "series", "volume_fp", "result"])
    m = m[(m.series == "KXTRUTHSOCIAL") & m.result.isin(["yes", "no"])]
    vol = m.assign(v=pd.to_numeric(m.volume_fp, errors="coerce")).groupby("event_ticker").v.sum()
    evs = d.drop_duplicates("event")[["event", "set"]]
    evs["vol"] = evs.event.map(vol)
    for s, g in evs.groupby("set"):
        log(f"lifetime event volume ({s}, {len(g)} events): median {g.vol.median():,.0f}, "
            f"min {g.vol.min():,.0f}, max {g.vol.max():,.0f} contracts")

    # ------------------------------------------------------------------ figure
    P.style()
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    allev = t.groupby(["event", "set"]).agg(pnl=("pnl", "sum"), cost=("cost", "sum"), we=("we", "first")).reset_index()
    allev = allev.sort_values("we").reset_index(drop=True)
    tk = pd.read_csv(P.OUT / "ts_taker.csv")
    tk = tk[(tk.series == "weekly") & tk.rule.str.match(r"taker, H=\d+h")].copy()
    tk["H"] = tk.rule.str.extract(r"H=(\d+)h").astype(int)

    fig, ax = plt.subplots(1, 2, figsize=(P.TEXTWIDTH, 2.35), gridspec_kw={"width_ratios": [1.35, 1]})
    a = ax[0]
    x = pd.to_datetime(allev.we).dt.tz_convert(None) - pd.Timedelta("1D")  # last day of the count week
    for st, col in (("train", P.GREY), ("test", P.C1)):
        msk = (allev.set == st).values
        cum = allev.pnl.where(msk, 0).cumsum()
        start = cum[msk].index[0]
        base = cum.iloc[start - 1] if start > 0 else 0.0
        xs = np.r_[x[msk].iloc[0] - pd.Timedelta("7D"), x[msk]] if st == "train" else np.r_[x.iloc[start - 1], x[msk]]
        ys = np.r_[0.0, cum[msk]] if st == "train" else np.r_[base, cum[msk]]
        a.plot(xs, ys, color=col, lw=1.3, marker="o", ms=2.4,
               label="Training period (fit)" if st == "train" else "Test period (out of sample)")
    te_ev = allev[allev.set == "test"].reset_index(drop=True)
    half = pd.to_datetime(te_ev.we.iloc[len(te_ev) // 2]).tz_convert(None) - pd.Timedelta("1D")
    a.axvline(half - pd.Timedelta("3.5D"), color=P.INK, lw=0.5, ls=":")
    hv = pd.read_csv(P.OUT / "ts_halves.csv").ret.values  # written by the long paper's ts_analysis.py
    a.text(half - pd.Timedelta("7D"), 2, f"test, first half\n{100 * hv[0]:+.1f}%", ha="right", va="bottom",
           fontsize=6.5, color=P.INK)
    a.text(half + pd.Timedelta("1D"), 2, f"test, second half\n{100 * hv[1]:+.1f}%", ha="left", va="bottom",
           fontsize=6.5, color=P.INK)
    a.axhline(0, color=P.INK, lw=0.5)
    a.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[2, 4, 6, 8, 10, 12]))
    a.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    a.set_ylabel("Cumulative P&L (\\$)")
    a.set_xlabel("End of count week (2026)")
    a.legend(loc="upper left", fontsize=6.5)
    P.panel_label(a, "A")

    a = ax[1]
    Hs = [96, 72, 48, 24, 12, 6]
    for j, (st, col, mk) in enumerate((("train", P.GREY, "s"), ("test", P.C1, "o"))):
        g = tk[tk.set == st].set_index("H").reindex(Hs)
        xs = np.arange(len(Hs)) + (j - 0.5) * 0.24
        a.errorbar(xs, 100 * g.ret, yerr=[100 * (g.ret - g.lo), 100 * (g.hi - g.ret)], fmt=mk, color=col, ms=3.4,
                   lw=0.9, capsize=0, label="Training" if st == "train" else "Test")
    a.axhline(0, color=P.INK, lw=0.5)
    a.set_xticks(range(len(Hs)))
    a.set_xticklabels([str(h) for h in Hs])
    a.set_xlabel("Hours before the week closes ($H$)")
    a.set_ylabel("Return per dollar (%)")
    a.legend(loc="upper left", fontsize=6.5)
    P.panel_label(a, "B")
    fig.tight_layout(w_pad=1.6)
    fig.savefig(FIG / "fig_strategy.pdf")
    plt.close(fig)
    (HERE / "short_ts.log").write_text("\n".join(LOG) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
