"""Extra descriptive numbers and the headline figure for the short paper (short.tex).

Light: reads only existing caches of the long paper (data/cache/sim_*.csv, sim_orders.parquet), the sample and
universe metadata, and the small trade tapes of the 1w favourite-order markets. Nothing in the long paper is changed.

    .venv/Scripts/python papers/makers-horizon/short/code/short_extras.py

Outputs (papers/makers-horizon/short/): num_short.tex (macros), extras.json, fig_headline.pdf
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SHORT = HERE.parent
sys.path.insert(0, str(SHORT.parent / "code"))
from common import (CACHE, PALETTE, SRC, SPLIT, epoch_s, load_sample, recat, series_buffer, sql_list,  # noqa: E402
                    style, trade_glob, trades_meta, SHORT_SPORTS)

DAY = 86400


def order_times(o: pd.DataFrame, h_days: float) -> pd.DataFrame:
    """Rebuild decision time t = A - h and window end for simulated orders (s5: W = min(h/2, 7d), not past close)."""
    s = load_sample()[["ticker", "A", "close_time"]]
    o = o.merge(s, on="ticker", how="left")
    o["t"] = epoch_s(o.A) - int(h_days * DAY)
    o["t_end"] = np.minimum(o.t + int(min(h_days / 2, 7) * DAY), epoch_s(o.close_time))
    o["buy_yes"] = o.mid >= 0.5
    o["L"] = np.where(o.buy_yes, o.px, np.nan)          # YES bid
    o["Aq"] = np.where(o.buy_yes, np.nan, 1 - o.px)     # YES offer (= NO bid at px)
    return o


def through_volume(o: pd.DataFrame) -> pd.DataFrame:
    import duckdb
    con = duckdb.connect()
    con.execute("set threads to 2")
    con.execute("set memory_limit = '1500MB'")
    con.register("o", o[["ticker", "t", "t_end", "L", "Aq", "buy_yes"]])
    v = con.execute(f"""
        select o.ticker,
          sum(case when o.buy_yes and not tr.taker_yes and tr.yes_px / 1e4 <= o.L + 1e-9 then tr.count / 100.0
                   when not o.buy_yes and tr.taker_yes and tr.yes_px / 1e4 >= o.Aq - 1e-9 then tr.count / 100.0
                   else 0 end) as v_opt,
          sum(case when o.buy_yes and not tr.taker_yes and tr.yes_px / 1e4 < o.L - 1e-9 then tr.count / 100.0
                   when not o.buy_yes and tr.taker_yes and tr.yes_px / 1e4 > o.Aq + 1e-9 then tr.count / 100.0
                   else 0 end) as v_pes
        from o join read_parquet({sql_list(trade_glob())}) tr
          on tr.ticker = o.ticker and tr.ts_us > o.t * 1000000 and tr.ts_us <= o.t_end * 1000000
        group by 1""").df()
    o = o.merge(v, on="ticker", how="left").fillna({"v_opt": 0.0, "v_pes": 0.0})
    return o


def universe_opportunities() -> dict:
    """Markets in the (truncated) universe that were open one week before their scheduled end A, by calendar week
    of t = A - 7d in 2026. Volume >= 100 (as in the sampling frame); short-dated sports excluded."""
    u = pd.read_parquet(SRC / "universe.parquet",
                        columns=["ticker", "event_ticker", "series", "cat", "open_time", "close_time", "E", "volume"])
    u = u[u.volume >= 100]
    u["cat"] = recat(u)
    u = u[u.cat != SHORT_SPORTS]
    buf = series_buffer()
    u["A"] = u.E - pd.to_timedelta(u.series.map(buf).fillna(0), unit="s")
    t = u.A - pd.Timedelta(days=7)
    ok = (t >= u.open_time + pd.Timedelta(hours=1)) & (t < u.close_time)
    u = u[ok].assign(t=t[ok])
    u = u[(u.t >= SPLIT) & (u.t < pd.Timestamp("2026-11-30", tz="UTC"))]
    wk = u.t.dt.to_period("W")
    g = u.groupby(wk).agg(markets=("ticker", "size"), events=("event_ticker", "nunique"))
    return dict(univ_wk_markets_med=float(g.markets.median()), univ_wk_events_med=float(g.events.median()),
                univ_wk_markets_iqr=[float(g.markets.quantile(.25)), float(g.markets.quantile(.75))],
                univ_wk_events_iqr=[float(g.events.quantile(.25)), float(g.events.quantile(.75))],
                univ_weeks=int(len(g)), univ_markets_2026=int(len(u)), univ_events_2026=int(u.event_ticker.nunique()))


def sample_pass_rate() -> dict:
    """Of the sampled markets with a fetched trade tape that were open at A - 1w, how many yielded a valid 1w order."""
    s = load_sample()
    m = trades_meta()
    s = s[s.ticker.isin(set(m.ticker))]
    t = s.A - pd.Timedelta(days=7)
    ok = (t >= s.open_time + pd.Timedelta(hours=1)) & (t < s.close_time)
    return dict(sample_open_1w=int(ok.sum()), sample_open_1w_events=int(s[ok].event_ticker.nunique()))


def main():
    out = {}
    p = pd.read_parquet(CACHE / "sim_orders.parquet")
    f = p[(p.side == "fav") & (p.h == "1w")].copy()
    out.update(n1w=len(f), ev1w=int(f.event_ticker.nunique()),
               px_q=[float(x) for x in f.px.quantile([.1, .25, .5, .75, .9])],
               spread_med=float(f.spread.median()), days_med=float(f.days_to_settle.median()),
               days_mean=float(f.days_to_settle.mean()),
               n_makerfee=int((f.mfee > 0).sum()), share_no=float((f.mid < 0.5).mean()),
               cat_counts=f.cat.value_counts().to_dict(), band_counts=f.band.value_counts().sort_index().to_dict())
    # category returns (optimistic fills), descriptive
    fo = f[f.f_opt]
    cr = fo.groupby("cat").apply(lambda g: pd.Series(dict(n=len(g), ev=g.event_ticker.nunique(),
                                                          ret=g.pnl.sum() / g.cost.sum(), pnl=g.pnl.sum())),
                                 include_groups=False)
    out["cat_ret_1w_opt"] = cr.round(4).to_dict(orient="index")
    out["share_pnl_top_cat"] = cr.sort_values("pnl", ascending=False).pnl.cumsum().div(fo.pnl.sum()).round(3).to_dict()

    # rebuild order times, verify against stored fill flags, then volume through our price
    o = order_times(f, 7.0)
    o = through_volume(o)
    # verification of reconstruction: an order is an optimistic fill iff v_opt > 0
    out["check_fopt_match"] = float(((o.v_opt > 0) == o.f_opt).mean())
    out["check_fpes_match"] = float(((o.v_pes > 0) == o.f_pes).mean())
    fp = o[o.f_opt]
    out["vpes_q_filled"] = [float(x) for x in fp.v_pes.quantile([.25, .5, .75, .9])]
    out["vopt_q_filled"] = [float(x) for x in fp.v_opt.quantile([.25, .5, .75, .9])]
    out["vpes_dollar_med_filled"] = float((fp.v_pes * fp.px).median())
    out["vopt_dollar_med_filled"] = float((fp.v_opt * fp.px).median())
    out["share_filled_vpes_ge100"] = float((fp.v_pes >= 100).mean())
    # size-weighted return: each filled order scaled by the volume through its price (capped), to see whether
    # larger fills are worse (adverse selection grows with size)
    for cap in (10, 100, 1000):
        w = np.minimum(fp.v_pes, cap)
        out[f"ret_wt_vpes_cap{cap}"] = float((w * fp.pnl).sum() / (w * fp.cost).sum())
    out["ret_unwt_filled"] = float(fp.pnl.sum() / fp.cost.sum())
    # orders per week in the sample (2026 placements)
    tt = pd.to_datetime(o.t, unit="s", utc=True)
    o26 = o[tt >= SPLIT]
    out["sample_1w_orders_2026"] = int(len(o26))
    out.update(sample_pass_rate())
    out.update(universe_opportunities())

    (SHORT / "extras.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps(out, indent=1, default=str))

    # ---------------------------------------------------------------- macros for short.tex
    SB = pd.read_csv(CACHE / "sim_side_h_band.csv").set_index(["side", "h", "band"])
    F95S = pd.read_csv(CACHE / "sim_fav95_split.csv").set_index("split")
    EX95 = pd.read_csv(CACHE / "sim_fav_ex95_split.csv").set_index(["h", "split"])

    def pc(v, d=1):
        return f"{100 * v:+.{d}f}".replace("-", "\\textminus{}")

    def ci(r, lo="lo_opt", hi="hi_opt"):
        return f"{pc(r[lo])}, {pc(r[hi])}"

    pnl = cr.sort_values("pnl", ascending=False)
    shp = (pnl.pnl / fo.pnl.sum() * 100).round(0).astype(int)
    m = dict(
        shPxMed=f"{100 * out['px_q'][2]:.0f}", shPxLo=f"{100 * out['px_q'][1]:.0f}", shPxHi=f"{100 * out['px_q'][3]:.0f}",
        shPxPten=f"{100 * out['px_q'][0]:.0f}",
        shOneWOrders=f"{out['n1w']:,}", shOneWEvents=f"{out['ev1w']:,}",
        shSpreadMed=f"{100 * out['spread_med']:.1f}", shDaysMed=f"{out['days_med']:.1f}",
        shMakerFeeN=str(out["n_makerfee"]), shShareNo=f"{100 * out['share_no']:.0f}",
        shVpesMed=f"{out['vpes_q_filled'][1]:,.0f}", shVpesLo=f"{out['vpes_q_filled'][0]:,.0f}",
        shVpesHi=f"{out['vpes_q_filled'][2]:,.0f}", shVpesDollarMed=f"{out['vpes_dollar_med_filled']:,.0f}",
        shVoptMed=f"{out['vopt_q_filled'][1]:,.0f}",
        shRetCapTen=pc(out["ret_wt_vpes_cap10"]), shRetCapHundred=pc(out["ret_wt_vpes_cap100"]),
        shRetCapThousand=pc(out["ret_wt_vpes_cap1000"]),
        shUnivWkMarkets=f"{out['univ_wk_markets_med']:.0f}", shUnivWkEvents=f"{out['univ_wk_events_med']:.0f}",
        shUnivWkMarketsLo=f"{out['univ_wk_markets_iqr'][0]:.0f}", shUnivWkMarketsHi=f"{out['univ_wk_markets_iqr'][1]:.0f}",
        shUnivWkEventsLo=f"{out['univ_wk_events_iqr'][0]:.0f}", shUnivWkEventsHi=f"{out['univ_wk_events_iqr'][1]:.0f}",
        shSampleOpen=f"{out['sample_open_1w']:,}", shSampleOpenEv=f"{out['sample_open_1w_events']:,}",
        shPassShareEv=f"{100 * out['ev1w'] / out['sample_open_1w_events']:.0f}", shPassShare=f"{100 * out['n1w'] / out['sample_open_1w']:.0f}",
        shNCatPos=str(int((cr.pnl > 0).sum())), shNCat=str(len(cr)),
        shPnlMentions=str(shp["Mentions"]), shPnlEnt=str(shp["Entertainment"]), shPnlComm=str(shp["Commodities"]),
        shPnlEcon=str(shp["Economics"]), shPnlSci=str(shp["Science and Technology"]),
        shNEcon=str(out["cat_counts"]["Economics"]), shNSci=str(out["cat_counts"]["Science and Technology"]),
        shNMent=str(out["cat_counts"]["Mentions"]), shNPol=str(out["cat_counts"]["Politics"]),
        shNEnt=str(out["cat_counts"]["Entertainment"]),
    )
    for b, k in (("50-70", "Fifty"), ("70-85", "Seventy"), ("85-95", "EightyFive"), ("95+", "NinetyFive")):
        r = SB.loc[("fav", "1w", b)]
        m[f"shBand{k}"] = pc(r.ret_opt)
        m[f"shBand{k}CI"] = ci(r)
        m[f"shBand{k}N"] = str(int(r.orders))
    for sp, k in (("train", "Early"), ("test", "Late")):
        r = F95S.loc[sp]
        m[f"shNinetyFive{k}"] = pc(r.ret_opt)
        m[f"shNinetyFive{k}CI"] = ci(r)
        r = EX95.loc[("1w", sp)]
        m[f"shExNinetyFive{k}"] = pc(r.ret_opt)
        m[f"shExNinetyFive{k}CI"] = ci(r)
    m["shNinetyFiveDays"] = f"{pd.read_csv(CACHE / 'sim_fav95.csv').days.iloc[0]:.0f}"
    lines = [f"\\newcommand{{\\{k}}}{{{v}}}" for k, v in m.items()]
    (SHORT / "num_short.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ---------------------------------------------------------------- headline figure
    import matplotlib.pyplot as plt
    style()
    SH = pd.read_csv(CACHE / "sim_side_h.csv").set_index(["side", "h"])
    SP = pd.read_csv(CACHE / "sim_side_h_split.csv").set_index(["side", "h", "split"])
    SB = pd.read_csv(CACHE / "sim_side_h_band.csv").set_index(["side", "h", "band"])
    HS = ["1d", "1w", "1m", "3m"]
    fig, ax = plt.subplots(1, 2, figsize=(6.5, 2.45), gridspec_kw=dict(width_ratios=[1.25, 1]))
    a = ax[0]
    x = np.arange(len(HS))
    series = [("Pooled", SH.xs("fav", level="side"), PALETTE[6], "o", "k"),
              ("Placed 2024–25", SP.xs(("fav", "train"), level=["side", "split"]), PALETTE[0], "s", "white"),
              ("Placed 2026", SP.xs(("fav", "test"), level=["side", "split"]), PALETTE[1], "^", None)]
    for j, (lab, d, col, mk, mfc) in enumerate(series):
        d = d.reindex(HS)
        a.errorbar(x + (j - 1) * 0.2, 100 * d.ret_opt,
                   yerr=[100 * (d.ret_opt - d.lo_opt), 100 * (d.hi_opt - d.ret_opt)], fmt=mk, color=col,
                   mfc=mfc if mfc else col, label=lab, elinewidth=0.7, ms=3.8)
    a.axhline(0, color="0.5", lw=0.5, ls=":")
    a.set_xticks(x, ["1 day", "1 week", "1 month", "3 months"])
    a.set_xlabel("Time before scheduled end when the bid is placed")
    a.set_ylabel("Return per dollar filled (%)")
    a.set_ylim(-16, 20)
    a.set_title("(a) Favourite-side bids by horizon and period", loc="left")
    a.legend(loc="lower left", ncol=1, handletextpad=0.3)
    b = ax[1]
    bands = ["50-70", "70-85", "85-95", "95+"]
    d = SB.xs(("fav", "1w"), level=["side", "h"]).reindex(bands)
    xb = np.arange(len(bands))
    b.errorbar(xb, 100 * d.ret_opt, yerr=[100 * (d.ret_opt - d.lo_opt), 100 * (d.hi_opt - d.ret_opt)], fmt="o",
               color=PALETTE[6], elinewidth=0.7, ms=3.8)
    for xi, n, hi in zip(xb, d.orders, d.hi_opt):
        b.annotate(f"{int(n)} orders", (xi, 100 * hi + 1.2), ha="center", va="bottom", fontsize=6.5, color="0.35")
    b.axhline(0, color="0.5", lw=0.5, ls=":")
    b.set_xticks(xb, ["50–70", "70–85", "85–95", "95+"])
    b.set_xlabel("Limit price of the bid (cents)")
    b.set_ylim(-12, 40)
    b.set_xlim(-0.55, 3.55)
    b.set_title("(b) Bids one week out, by limit price", loc="left")
    fig.tight_layout(w_pad=1.5)
    fig.savefig(SHORT / "fig_headline.pdf")
    plt.close(fig)


if __name__ == "__main__":
    main()
