"""Count, index and KPI families on one footing: executive orders, AAA gas, Polymarket post counts, Carbon Arc KPIs,
mention-market base rates; plus the gas/EO/Carbon Arc convergence figure.

    .venv/Scripts/python papers/public-settlement/code/nowcast_misc.py

Inputs are the row-level backtest files written by code/nc/*.py and code/mentions_pilot.py (one row per strike x
decision time, with the model probability, the quote and the outcome). Every family is scored the same way:
  * Brier and binary log loss per strike (probabilities clipped to [0.005, 0.995]);
  * Delta = model minus market log loss per strike, CI by resampling events (ratio of event sums);
  * taker return per dollar under each family's own pre-specified rule (threshold given in the table), event-bootstrap CI.
Market probability: Kalshi mid (bid+ask)/2 of a two-sided quote; Polymarket ladder-normalised last price (mkt_ok rows).
Outputs: out/nc_summary.csv, tables/nc_summary.tex, out/nc_gas_median.csv, out/nc_eo_post.csv,
out/nc_carbonarc_restate.csv, figures/fig_nowcast.pdf
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pscommon as P  # noqa: E402

NC = P.OUT / "nc"
GAS = P.DATA / "nowcast" / "gas"


def kalshi_trades(d: pd.DataFrame, edge: float, ev="event") -> pd.DataFrame:
    fy, fn = P.kalshi_taker_fee(d.ask), P.kalshi_taker_fee(1 - d.bid)
    yes = d.p_model - d.ask - fy >= edge
    no = (1 - d.p_model) - (1 - d.bid) - fn >= edge
    return pd.concat([d[yes].assign(cost=d.ask[yes], pnl=d.y[yes] - d.ask[yes] - fy[yes]),
                      d[no].assign(cost=1 - d.bid[no], pnl=(1 - d.y[no]) - (1 - d.bid[no]) - fn[no])])


def poly_trades(d: pd.DataFrame, edge=0.03, hs=0.015) -> pd.DataFrame:
    fee = lambda p: 0.01 * p * (1 - p)  # noqa: E731
    d = d[d.px.notna() & (d.age_h <= 1)]
    ask, bid = (d.px + hs).clip(upper=0.999), (d.px - hs).clip(lower=0.001)
    yes = d.p_model - ask - fee(ask) >= edge
    no = (1 - d.p_model) - (1 - bid) - fee(1 - bid) >= edge
    return pd.concat([d[yes].assign(cost=ask[yes], pnl=d.y[yes] - ask[yes] - fee(ask[yes])),
                      d[no].assign(cost=1 - bid[no], pnl=(1 - d.y[no]) - (1 - bid[no]) - fee(1 - bid[no]))])


def score(name, channel, d: pd.DataFrame, trades: pd.DataFrame | None, rule: str, dump: str | None = None) -> dict:
    """d needs event, y, p_model, p_mkt."""
    d = d.assign(llm=P.logloss(d.p_model, d.y), llk=P.logloss(d.p_mkt, d.y))
    d["dd"] = d.llm - d.llk
    ev = d.groupby("event").agg(s=("dd", "sum"), n=("dd", "size"))
    lo, hi = P.boot_ratio(ev.s.values, ev.n.values)
    r = {"family": name, "channel": channel, "strikes": len(d), "events": d.event.nunique(),
         "brier_model": ((d.p_model - d.y) ** 2).mean(), "brier_mkt": ((d.p_mkt - d.y) ** 2).mean(),
         "ll_model": d.llm.mean(), "ll_mkt": d.llk.mean(), "d": d.dd.mean(), "lo": lo, "hi": hi, "rule": rule,
         "n_trades": 0, "ret": np.nan, "ret_lo": np.nan, "ret_hi": np.nan}
    if trades is not None and len(trades):
        te = trades.groupby("event").agg(pnl=("pnl", "sum"), cost=("cost", "sum"))
        rl, rh = P.boot_ratio(te.pnl.values, te.cost.values)
        r.update(n_trades=len(trades), trade_events=len(te), ret=te.pnl.sum() / te.cost.sum(), ret_lo=rl, ret_hi=rh,
                 signflip_p=P.signflip_p(te.pnl.values))
        if dump:
            P.dump_events(dump, trades, event="event")
    r["skill"] = 1 - r["ll_model"] / r["ll_mkt"]
    if dump:
        P.dump_events(dump + "_dll", d, event="event", pnl="dd", cost=None)
    return r


def summary() -> pd.DataFrame:
    rows = []
    # executive orders (Federal Register count; in-week nowcast vs post-week publication lag)
    e = pd.read_parquet(NC / "bt_KXEOWEEK.parquet")
    e = e[(e.ask > e.bid) & (e.bid > 0)].assign(p_mkt=lambda z: (z.bid + z.ask) / 2)
    for pw, lab in ((False, "EO count, in week"), (True, "EO count, after week end")):
        g = e[e.post_week == pw]
        rows.append(score(lab, "observable" if not pw else "rule", g, kalshi_trades(g, 0.03), "edge 3c",
                          dump="eo_post" if pw else "eo_in"))
    # gas: AAA national average, model at D-1 18:00 and 22:00 ET
    g = pd.read_parquet(NC / "bt_gasd.parquet").assign(p_mkt=lambda z: z.mid)
    for hh in (18, 22):
        x = g[g.hh == hh]
        rows.append(score(f"AAA gas, D$-$1 {hh}:00", "forecastable", x, kalshi_trades(x, 0.03), "edge 3c",
                          dump=f"gas_{hh}"))
    # Polymarket post counts (test period only, ladder-normalised market)
    for who, lab, hs in (("trump", "Trump posts (Polymarket)", 0.015), ("elon", "Musk posts (Polymarket)", 0.005)):
        d = pd.read_parquet(NC / f"bt_{who}_scored.parquet")
        d = d[(d.set == "test") & d.mkt_ok].rename(columns={"slug": "event"})
        rows.append(score(lab, "observable", d, poly_trades(d, hs=hs), f"edge 3c, half-spread {100 * hs:.1f}c",
                          dump=f"poly_{who}"))
    # Truth Social (Kalshi), test period, ladder-normalised mid
    for s, lab in (("KXTRUTHSOCIAL", "Truth Social weekly"), ("KXTRUTHSOCIALD", "Truth Social daily")):
        d = pd.read_parquet(NC / f"bt_{s}_scored.parquet")
        d = d[(d.set == "test") & d.mkt_ok]
        rows.append(score(lab, "observable", d, None, "see Table 7"))
    # Carbon Arc KPI ladders (all snapshots; no train/test split, model parameters fitted on earlier months)
    # point-in-time calibration (default) and the plan's cross-fitted calibration (uses later months: look-ahead)
    for f, lab, dmp in (("model_vs_market.parquet", "Company KPIs (Carbon Arc)", "carbonarc"),
                        ("model_vs_market_xfit.parquet", "Company KPIs, cross-fitted", "carbonarc_xfit")):
        c = pd.read_parquet(NC / "carbonarc" / f)
        c = c[(c.ask_c > c.bid_c) & (c.bid_c > 0) & (c.ask_c - c.bid_c <= 0.25)]
        c = c.rename(columns={"event_ticker": "event", "bid_c": "bid", "ask_c": "ask"}).assign(p_mkt=lambda z: z.mid)
        r_ = score(lab, "observable", c, kalshi_trades(c, 0.05), "edge 5c", dump=dmp)
        r_["snapshots"] = c.snapshot.nunique()
        # cluster by snapshot (all events in a snapshot share the same calibration error)
        t_ = kalshi_trades(c, 0.05)
        sn = t_.groupby("snapshot").agg(pnl=("pnl", "sum"), cost=("cost", "sum"))
        r_["ret_by_snapshot"] = ";".join(f"{k[8:16]}:{v.pnl / v.cost:+.3f}" for k, v in sn.iterrows())
        rows.append(r_)
    # mentions pilot: Laplace base rate (R1) vs mid at the pre-event snapshot
    m = pd.read_parquet(P.OUT / "mentions_pilot.parquet").dropna(subset=["mid", "p_r1"])
    m = m.rename(columns={"outcome": "y", "p_r1": "p_model"}).assign(p_mkt=lambda z: z.mid)
    rows.append(score("Mention words (base rate)", "forecastable", m, kalshi_trades(m, 0.05), "edge 5c",
                      dump="mentions_r1"))
    # secondary rules of the mention plan (R1 at 10c; R2 Poisson-rate model at 5c and 10c), for the text only
    m2 = pd.read_parquet(P.OUT / "mentions_pilot.parquet").dropna(subset=["mid", "p_r2"])
    m2 = m2.rename(columns={"outcome": "y", "p_r2": "p_model"}).assign(p_mkt=lambda z: z.mid)
    rows.append(score("Mention words, R1, edge 10c", "forecastable", m, kalshi_trades(m, 0.10), "edge 10c"))
    rows.append(score("Mention words, R2 rate model", "forecastable", m2, kalshi_trades(m2, 0.05), "edge 5c"))
    rows.append(score("Mention words, R2, edge 10c", "forecastable", m2, kalshi_trades(m2, 0.10), "edge 10c"))
    out = pd.DataFrame(rows)
    P.record("nc_summary", out)
    return out


def table(s: pd.DataFrame):
    order = ["Mention words (base rate)", "AAA gas, D$-$1 18:00", "AAA gas, D$-$1 22:00", "Truth Social weekly",
             "Truth Social daily", "Trump posts (Polymarket)", "Musk posts (Polymarket)", "Company KPIs (Carbon Arc)",
             "Company KPIs, cross-fitted", "EO count, in week", "EO count, after week end"]
    s = s.set_index("family").loc[order].reset_index()
    lines = []
    for r in s.itertuples():
        tr = (f"{r.n_trades} & {P.fmt(100 * r.ret, 1, True)} {P.ci(100 * r.ret_lo, 100 * r.ret_hi, 1)}"
              if r.n_trades else "-- & --")
        lines.append(f"{r.family} & {r.events} & {r.strikes:,} & {r.brier_model:.3f} & {r.brier_mkt:.3f} & "
                     f"{P.fmt(r.d, 3, True)} {P.ci(r.lo, r.hi, 3)} & {tr} \\\\")
    body = (r"\begin{tabular}{@{}lrrrrlrl@{}}" "\n" r"\toprule" "\n"
            r" & & & \multicolumn{2}{c}{Brier} & $\Delta$ log loss & \multicolumn{2}{c}{Taker rule} \\" "\n"
            r"\cmidrule(lr){4-5}\cmidrule(lr){7-8}" "\n"
            r"Family & Events & Strikes & Model & Market & per strike [95\% CI] & Trades & Return \% [95\% CI] \\"
            "\n" r"\midrule" "\n" + "\n".join(lines) + "\n" r"\bottomrule" "\n" r"\end{tabular}")
    P.write_tex("nc_summary", body)


def gas_median() -> pd.DataFrame:
    """Ladder-implied median of the next AAA print vs the realised print, by hour of D-1 (ET)."""
    m = pd.read_parquet(GAS / "markets.parquet")
    m = m[(m.series == "KXAAAGASD") & m.result.isin(["yes", "no"])]
    final = m.groupby("event_ticker").expiration_value.first().astype(float)
    strikes = m.set_index("ticker").floor_strike
    c = pd.read_parquet(GAS / "evcandles_KXAAAGASD.parquet")
    c = c[(c.ask_c > c.bid_c) & (c.bid_c > 0)].copy()
    c["mid"] = (c.bid_c + c.ask_c) / 2
    c["K"] = c.ticker.map(strikes)
    c["et"] = pd.to_datetime(c.ts, unit="s", utc=True).dt.tz_convert("America/New_York")
    prev = pd.read_parquet(NC / "bt_gasd.parquet").groupby("event").prev.first()
    rows = []
    for (ev, hr), g in c.groupby(["event", c.et.dt.floor("h")]):
        g = g.sort_values("ts").groupby("K").mid.last().sort_index()  # P(price > K), should decrease in K
        if len(g) < 4 or ev not in final.index:
            continue
        p = np.minimum.accumulate(g.values)
        if not (p[0] >= 0.5 >= p[-1]):
            continue
        j = np.argmax(p < 0.5)
        k0, k1, p0, p1 = g.index[j - 1], g.index[j], p[j - 1], p[j]
        med = k0 + (p0 - 0.5) / (p0 - p1) * (k1 - k0) if p0 > p1 else (k0 + k1) / 2
        rows.append({"event": ev, "hour": hr.hour, "date_et": hr.date(), "median": med, "final": final[ev],
                     "prev": prev.get(ev, np.nan)})
    d = pd.DataFrame(rows)
    # keep D-1 hours only (the trading day before the print)
    d = d[d.groupby("event").date_et.transform("min") == d.date_et]
    d["err_c"] = 100 * (d["median"] - d.final).abs()
    d["naive_c"] = 100 * (d.prev - d.final).abs()
    by = d.groupby("hour").agg(n=("err_c", "size"), err=("err_c", "mean"), med_err=("err_c", "median"),
                               naive=("naive_c", "mean")).reset_index()
    by = by[by.n >= 20]
    P.record("nc_gas_median", by)
    print("gas ladder-implied median |error| (cents) by ET hour of D-1:\n", by.round(3).to_string(index=False))
    b = pd.read_parquet(NC / "bt_gasd.parquet")
    e = b[b.hh == 22].groupby("event").agg(prev=("prev", "first"), mu=("mu", "first"), final=("final", "first"))
    print(f"gas model mean |err| {100 * (e.final - e.mu).abs().mean():.2f}c, no-change {100 * (e.final - e.prev).abs().mean():.2f}c,"
          f" events {len(e)}")
    return by


def eo_post() -> pd.DataFrame:
    e = pd.read_parquet(NC / "bt_KXEOWEEK.parquet")
    e = e[(e.ask > e.bid) & (e.bid > 0) & e.post_week].assign(mid=lambda z: (z.bid + z.ask) / 2)
    e["err"] = (e.mid - e.y).abs()
    by = e.groupby("days_after_ws").agg(n=("err", "size"), events=("event", "nunique"), err=("err", "mean")).reset_index()
    P.record("nc_eo_post", by)
    print("EO post-week |mid - outcome|:\n", by.round(4).to_string(index=False))
    return by


def carbon_restate() -> pd.DataFrame:
    """Aggregate only (data licence): revision of the settled first print in the current history, by settle month."""
    r = pd.read_csv(NC / "carbonarc" / "restatements.csv").dropna(subset=["rev_now"])
    r["m"] = r.month.astype(str).str[:7]
    agg = r.groupby("m").rev_now.agg(n="size", mean="mean", median="median",
                                     up=lambda s: (s > 0).mean(), down=lambda s: (s < 0).mean()).reset_index()
    tot = pd.DataFrame([{"m": "all", "n": len(r), "mean": r.rev_now.mean(), "median": r.rev_now.median(),
                         "up": (r.rev_now > 0).mean(), "down": (r.rev_now < 0).mean()}])
    agg = pd.concat([agg, tot], ignore_index=True)
    P.record("nc_carbonarc_restate", agg)
    print("Carbon Arc restatement (current history minus settled first print), aggregate:\n", agg.round(3).to_string(index=False))
    iv = pd.read_parquet(NC / "carbonarc" / "implied_vs_mtd.parquet")
    print("implied_vs_mtd columns", iv.columns.tolist())
    return r


def figure(gm, eo, r):
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 3, figsize=(P.TEXTWIDTH, 2.25))
    a = ax[0]
    a.plot(gm.hour, gm.err, color=P.C1, marker="o", ms=3, lw=1.2, label="ladder-implied median")
    a.axhline(gm.naive.mean(), color=P.GREY, lw=0.9, ls="--")
    a.text(gm.hour.min(), gm.naive.mean() + 0.05, "no-change forecast", color=P.GREY, fontsize=7, va="bottom")
    a.set_xlabel("hour of D$-$1 (ET)")
    a.set_ylabel("mean abs. error (cents/gal)")
    a.set_ylim(0, max(gm.naive.mean(), gm.err.max()) * 1.3)
    a.set_title("AAA gas: implied median vs print", fontsize=8)
    P.panel_label(a, "A")
    a = ax[1]
    a.plot(eo.days_after_ws, 100 * eo.err, color=P.C2, marker="s", ms=3, lw=1.2)
    a.set_xlabel("days after week start")
    a.set_ylabel("mean abs. (mid $-$ outcome), cents")
    a.set_ylim(0, None)
    a.set_title("Executive orders: after week end", fontsize=8)
    P.panel_label(a, "B")
    a = ax[2]
    v = r.rev_now.clip(-10, 30)
    a.hist(v, bins=np.arange(-10, 31, 1), color=P.C3, edgecolor="white", lw=0.4)
    a.axvline(0, color=P.INK, lw=0.8)
    a.set_xlabel("current value $-$ settled print (clipped)")
    a.set_ylabel("event-months")
    a.set_title("Company KPIs: later restatement", fontsize=8)
    P.panel_label(a, "C")
    fig.tight_layout()
    P.savefig(fig, "fig_nowcast")


def main():
    P.style()
    s = summary()
    print(s.round(4).to_string(index=False))
    table(s)
    gm = gas_median()
    eo = eo_post()
    r = carbon_restate()
    figure(gm, eo, r)


if __name__ == "__main__":
    main()
