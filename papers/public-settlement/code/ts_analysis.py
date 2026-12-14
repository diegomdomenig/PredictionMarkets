"""Section 5.3: Kalshi Truth Social post-count ladders (KXTRUTHSOCIAL weekly, KXTRUTHSOCIALD daily) vs a
negative-binomial running-count nowcast from Roll Call Factbase (the settlement source).

    .venv/Scripts/python papers/public-settlement/code/nc/kalshi_counts.py --series KXTRUTHSOCIAL --rebuild
    .venv/Scripts/python papers/public-settlement/code/nc/kalshi_counts.py --series KXTRUTHSOCIAL --rebuild --lag-min 60
    .venv/Scripts/python papers/public-settlement/code/nc/kalshi_counts.py --series KXTRUTHSOCIALD --rebuild
    .venv/Scripts/python papers/public-settlement/code/ts_analysis.py

Reads out/nc/bt_<series>_scored.parquet (bracket x decision-time rows with p_model, normalised market p_mkt, bid,
ask, outcome). Pre-registered rules (research_notes/Deep dive/nowcast/preregistration.md, T2): taker buys YES at the
ask or NO at 1-bid when model edge after the Kalshi fee >= 3c; verdict needs BOTH a test log-loss gain with CI
excluding 0 AND a positive taker return with CI excluding 0. Everything else here is robustness, labelled as such.
Outputs: tables/ts_*.tex, figures/fig_ts.pdf, out/ts_*.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pscommon as P  # noqa: E402

ONC = P.OUT / "nc"
EDGE = 0.03


def load(tag: str) -> pd.DataFrame:
    d = pd.read_parquet(ONC / f"bt_{tag}_scored.parquet")
    return d


def ll_scores(d: pd.DataFrame) -> pd.DataFrame:
    d = d[d.mkt_ok]
    rows = []
    for (st, H), g in d.groupby(["set", "H"]):
        ev = g.groupby("event").apply(lambda x: pd.Series({
            "ll_model": -np.log(max(x.loc[x.y == 1, "p_model"].sum(), 1e-4)),
            "ll_mkt": -np.log(max(x.loc[x.y == 1, "p_mkt"].sum(), 1e-4))}), include_groups=False)
        ev["d"] = ev.ll_model - ev.ll_mkt
        lo, hi = P.boot_mean(ev.d.values)
        rows.append({"set": st, "H": H, "events": len(ev), "ll_model": ev.ll_model.mean(), "ll_mkt": ev.ll_mkt.mean(),
                     "d": ev.d.mean(), "lo": lo, "hi": hi})
    return pd.DataFrame(rows)


def taker_legs(d: pd.DataFrame, edge=EDGE) -> pd.DataFrame:
    d = d[d.bid.notna() & d.ask.notna() & (d.ask > d.bid)].copy()
    fy, fn = P.kalshi_taker_fee(d.ask), P.kalshi_taker_fee(1 - d.bid)
    by = d.p_model - d.ask - fy >= edge
    bn = (1 - d.p_model) - (1 - d.bid) - fn >= edge
    t = pd.concat([d[by].assign(side="YES", cost=d.ask[by], pnl=d.y[by] - d.ask[by] - fy[by]),
                   d[bn].assign(side="NO", cost=1 - d.bid[bn], pnl=(1 - d.y[bn]) - (1 - d.bid[bn]) - fn[bn])])
    return t


def ret(t: pd.DataFrame, seed=0):
    if t.event.nunique() < 3:
        return dict(n=len(t), events=t.event.nunique(), ret=np.nan, lo=np.nan, hi=np.nan, c=np.nan)
    ev = t.groupby("event").agg(pnl=("pnl", "sum"), cost=("cost", "sum"))
    lo, hi = P.boot_ratio(ev.pnl.values, ev.cost.values, seed=seed)
    return dict(n=len(t), events=len(ev), ret=ev.pnl.sum() / ev.cost.sum(), lo=lo, hi=hi, c=100 * t.pnl.mean())


def main():
    P.style()
    import matplotlib.pyplot as plt
    out_ll, out_tk = [], []
    for tag, lab in (("KXTRUTHSOCIAL", "weekly"), ("KXTRUTHSOCIAL_lag60", "weekly, 60-min visibility lag"),
                     ("KXTRUTHSOCIALD", "daily")):
        d = load(tag)
        # settlement reproduction
        chk = d.drop_duplicates("ticker")
        inb = (chk.final_n >= chk.lo) & (chk.final_n <= chk.hi)
        print(f"{tag}: {d.event.nunique()} events, settlement reproduced {(inb == (chk.y == 1)).mean():.4f} of "
              f"{len(chk)} strikes; split {d.groupby('set').event.nunique().to_dict()}")
        s = ll_scores(d)
        s["series"] = lab
        out_ll.append(s)
        t = taker_legs(d)
        for st, g in t.groupby("set"):
            out_tk.append({"series": lab, "set": st, "rule": "taker, all (pre-registered)", **ret(g)})
            for side, gg in g.groupby("side"):
                out_tk.append({"series": lab, "set": st, "rule": f"taker, {side} only", **ret(gg)})
            for H, gg in g.groupby("H"):
                out_tk.append({"series": lab, "set": st, "rule": f"taker, H={H}h", **ret(gg)})
            # robustness: one position per bracket (first signal, i.e. the longest horizon at which it fires)
            f1 = g.sort_values("H", ascending=False).groupby(["ticker", "side"]).head(1)
            out_tk.append({"series": lab, "set": st, "rule": "taker, first signal per bracket", **ret(f1)})
        for e in (0.05, 0.08):
            for st, g in taker_legs(d, e).groupby("set"):
                out_tk.append({"series": lab, "set": st, "rule": f"taker, edge >= {int(100*e)}c", **ret(g)})
    ll = pd.concat(out_ll)
    tk = pd.DataFrame(out_tk)
    P.record("ts_logloss", ll)
    P.record("ts_taker", tk)
    pd.set_option("display.width", 200)
    print(ll.round(3).to_string(index=False))
    print(tk.round(3).to_string(index=False))

    # calibration of the market (normalised mid) on Truth Social brackets, all horizons pooled, by set
    d = load("KXTRUTHSOCIAL")
    dd = d[d.mkt_ok].copy()
    for st, g in dd.groupby("set"):
        b, _ = P.platt(g.p_mkt, g.y)
        bm, _ = P.platt(g.p_model, g.y)
        print(f"weekly {st}: Platt slope market {b:.2f}, model {bm:.2f}")
    # per-event P&L (weekly, pre-registered taker rule), for the figure
    t = taker_legs(d)
    ev = t.groupby(["event", "set"]).agg(pnl=("pnl", "sum"), cost=("cost", "sum"), we=("we", "first")).reset_index()
    ev = ev.sort_values("we")
    fin = d.drop_duplicates("event").set_index("event").final_n
    ev["final_n"] = ev.event.map(fin)
    P.record("ts_event_pnl", ev)
    # robustness: split the test period into two halves by week end (is the test result one episode?)
    te = ev[ev.set == "test"].sort_values("we").reset_index(drop=True)
    halves = []
    for lab, g in (("test, first half", te.iloc[:len(te) // 2]), ("test, second half", te.iloc[len(te) // 2:])):
        lo, hi = P.boot_ratio(g.pnl.values, g.cost.values)
        halves.append({"half": lab, "events": len(g), "from": str(g.we.iloc[0])[:10], "to": str(g.we.iloc[-1])[:10],
                       "ret": g.pnl.sum() / g.cost.sum(), "lo": lo, "hi": hi, "pos_events": int((g.pnl > 0).sum())})
    print(pd.DataFrame(halves).round(3).to_string(index=False))
    P.record("ts_halves", halves)
    print(f"test events with signals {int((ev.set == 'test').sum())}, positive {(ev[ev.set == 'test'].pnl > 0).sum()}")
    # robustness of the weekly test result (referee 4.1): influence of single events, cheap contracts, 1-lot fees
    tt = t[t.set == "test"].copy()
    P.dump_events("ts_weekly", tt, event="event")
    td = taker_legs(load("KXTRUTHSOCIALD"))
    P.dump_events("ts_daily", td[td.set == "test"], event="event")
    evt = tt.groupby("event").agg(pnl=("pnl", "sum"), cost=("cost", "sum"))
    loo = [(evt.pnl.sum() - evt.pnl[k]) / (evt.cost.sum() - evt.cost[k]) for k in evt.index]
    top3 = evt.pnl.nlargest(3).index
    ex3 = evt.drop(top3)
    cheap = tt.cost < 0.15
    fy1 = P.kalshi_taker_fee(tt.ask, contracts=1)
    fn1 = P.kalshi_taker_fee(1 - tt.bid, contracts=1)
    fee100 = np.where(tt.side == "YES", P.kalshi_taker_fee(tt.ask), P.kalshi_taker_fee(1 - tt.bid))
    fee1 = np.where(tt.side == "YES", fy1, fn1)
    pnl1 = tt.pnl + fee100 - fee1
    rb = {"loo_min": min(loo), "loo_max": max(loo), "top3_share": evt.pnl[top3].sum() / evt.pnl.sum(),
          "ret_ex_top3": ex3.pnl.sum() / ex3.cost.sum(), "cheap_share_pnl": tt.pnl[cheap].sum() / tt.pnl.sum(),
          "cheap_trades": int(cheap.sum()), "ret_fee_1lot": pnl1.sum() / tt.cost.sum(),
          "ret_yes_fee_1lot": pnl1[tt.side == "YES"].sum() / tt.cost[tt.side == "YES"].sum(),
          "signflip_p": P.signflip_p(evt.pnl.values), "pos_events": int((evt.pnl > 0).sum()), "events": len(evt),
          "boot_share_le0": float((P.boot_ratio_draws(evt.pnl.values, evt.cost.values) <= 0).mean())}
    P.record("ts_robust", [rb])
    print({k: round(v, 4) if isinstance(v, float) else v for k, v in rb.items()})

    # ------------- figure: (A) log-loss difference by horizon, train vs test; (B) cumulative P&L per event
    fig, ax = plt.subplots(1, 2, figsize=(P.TEXTWIDTH, 2.45), gridspec_kw={"width_ratios": [1, 1.25]})
    a = ax[0]
    w = ll[ll.series == "weekly"]
    for j, (st, col, mk) in enumerate((("train", P.GREY, "s"), ("test", P.C1, "o"))):
        g = w[w.set == st].sort_values("H", ascending=False)
        xs = np.arange(len(g)) + (j - 0.5) * 0.22
        a.errorbar(xs, g.d, yerr=[g.d - g.lo, g.hi - g.d], fmt=mk, color=col, ms=3.6, lw=0.9, capsize=0,
                   label=f"{'Train (Feb--May 2026)' if st == 'train' else 'Test (Jun--Dec 2026)'}".replace("--", "–"))
    a.axhline(0, color=P.INK, lw=0.6)
    a.set_xticks(range(len(g)))
    a.set_xticklabels([f"{h}" for h in g.H])
    a.set_xlabel("Hours before the count window closes (H)")
    a.set_ylabel("Log loss, model $-$ market (nats/event)")
    a.legend(loc="upper right", fontsize=6.5, frameon=False)
    P.panel_label(a, "A")
    a = ax[1]
    e = ev.copy()
    xs = np.arange(len(e))
    cols = np.where(e.set == "test", P.C1, P.GREY)
    a.bar(xs, 100 * e.pnl / e.cost, color=cols, width=0.75, label="Return per event")
    split = int((e.set == "train").sum())
    for st, sl in (("train", slice(0, split)), ("test", slice(split, len(e)))):
        g = e.iloc[sl]
        a.plot(xs[sl], 100 * g.pnl.cumsum() / g.cost.cumsum(), color=P.INK, lw=1.1,
               label="Cumulative return within period" if st == "train" else None)
    a.axhline(0, color=P.INK, lw=0.5)
    a.axvline(split - 0.5, color=P.INK, lw=0.6, ls="--")
    a.text(split - 0.5, a.get_ylim()[1] * 0.92, "train | test", ha="center", fontsize=6.5)
    a.set_xlabel("Weekly events, in time order")
    a.set_ylabel("Return per dollar risked (%)")
    a.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=6.3, frameon=False)
    P.panel_label(a, "B")
    fig.tight_layout(w_pad=1.5)
    P.savefig(fig, "fig_ts")

    # ------------- tables
    lines = []
    for lab in ("weekly", "daily"):
        for st in ("train", "test"):
            g = ll[(ll.series == lab) & (ll.set == st)].sort_values("H", ascending=False)
            for q in g.itertuples():
                lines.append(f"{lab if (st == 'train' and q.H == g.H.max()) else ''} & {st if q.H == g.H.max() else ''} & {q.H} & {q.events} & "
                             f"{q.ll_mkt:.3f} & {q.ll_model:.3f} & {P.fmt(q.d, 3, True)} & {P.ci(q.lo, q.hi, 3)} \\\\")
            lines.append("\\addlinespace")
    body = ("\\begin{tabular}{llrrrrrc}\n\\toprule\nSeries & Period & $H$ (h) & Events & Market & Model & $\\Delta$ & 95\\% CI \\\\\n"
            "\\midrule\n" + "\n".join(lines[:-1]) + "\n\\bottomrule\n\\end{tabular}\n")
    P.write_tex("ts_logloss", body)
    keep = ["taker, all (pre-registered)", "taker, NO only", "taker, YES only", "taker, first signal per bracket",
            "taker, edge >= 5c", "taker, edge >= 8c"]
    lines = []
    for lab in ("weekly", "weekly, 60-min visibility lag", "daily"):
        rules = keep if lab == "weekly" else keep[:1]
        for rl in rules:
            cells = []
            for st in ("train", "test"):
                q = tk[(tk.series == lab) & (tk.set == st) & (tk.rule == rl)]
                if len(q):
                    q = q.iloc[0]
                    cells.append(f"{int(q.n)} & {P.fmt(100*q.ret, 1, True)} & {P.ci(100*q.lo, 100*q.hi, 1)}")
                else:
                    cells.append("-- & -- & --")
            lines.append(f"{lab} & {rl.replace('taker, ', '').replace('pre-registered', 'planned').replace('>=', '$\\geq$').replace('5c', '5\\textcent').replace('8c', '8\\textcent')} & " + " & ".join(cells) + " \\\\")
    body = ("\\begin{tabular}{llrrcrrc}\n\\toprule\n & & \\multicolumn{3}{c}{Train} & \\multicolumn{3}{c}{Test} \\\\\n"
            "\\cmidrule(lr){3-5}\\cmidrule(lr){6-8}\nSeries & Rule & Trades & Ret.\\ (\\%) & 95\\% CI & Trades & Ret.\\ (\\%) & 95\\% CI \\\\\n"
            "\\midrule\n" + "\n".join(lines) + "\n\\bottomrule\n\\end{tabular}\n")
    P.write_tex("ts_taker", body)
    # pooled weekly for the cross-family forest plot: H <= 24 and H > 24 (event-level mean of per-horizon deltas)
    pooled = []
    for lab, tag in (("weekly", "KXTRUTHSOCIAL"), ("daily", "KXTRUTHSOCIALD")):
        d = load(tag)
        d = d[d.mkt_ok]
        for st in ("train", "test"):
            g = d[d.set == st]
            ev = g.groupby(["event", "H"]).apply(lambda x: -np.log(max(x.loc[x.y == 1, "p_model"].sum(), 1e-4))
                                                 + np.log(max(x.loc[x.y == 1, "p_mkt"].sum(), 1e-4)),
                                                 include_groups=False).groupby("event").mean()
            lo, hi = P.boot_mean(ev.values)
            pooled.append({"family": f"Truth Social {lab} (Kalshi)", "setting": "all horizons", "period": st,
                           "events": len(ev), "d": ev.mean(), "lo": lo, "hi": hi, "metric": "multiclass"})
    P.record("ts_pooled", pooled)
    print(pd.DataFrame(pooled).round(3))


if __name__ == "__main__":
    main()
