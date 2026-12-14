"""Section 7: simulated resting orders (the H14 method applied across categories).

At t = A - h, h in {1d, 1w, 1m, 3m} (pre-registered), for every sampled market with a fetched trade tape and a
valid quote: rest a one-contract order to BUY the favourite side (separately: the longshot side)
  - favourite = YES if mid >= 0.5: bid for YES at L = bid + 1c if that is inside the spread, else at the bid;
  - favourite = NO: offer YES at A' = ask - 1c (or at the ask), i.e. buy NO at 1 - A'.
Window W = min(h/2, 7 days) (and not past close). Optimistic fill: first later trade at our price or better for the
taker on our side; pessimistic: first trade strictly through our price. Held to settlement; maker fee where the
series charges it. Orders whose window starts before the oldest fetched trade of a truncated tape are dropped.

Outputs: data/cache/sim_orders.parquet, data/cache/sim_*.csv, tables/tab_sim.tex, tables/tab_sim_split.tex,
         tables/num_sim.tex, figures/fig_sim.pdf
"""
from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd

from common import (CACHE, PALETTE, TAB, candle_glob, epoch_s, fees_at, ratio_boot, save_numbers, savefig, sql_list,
                    style, trade_glob, trades_meta)

HS = ["1d", "1w", "1m", "3m"]


def build() -> pd.DataFrame:
    q = pd.read_parquet(CACHE / "quotes_A.parquet")
    q["h"] = q.h.astype(str)
    q = q[q.h.isin(HS)]
    n0 = len(q)
    q = q[q.age <= 7200]                       # fresh quote at placement (referee M12): last candle ended <= 2h before t
    n_fresh = len(q)
    m = trades_meta()
    q = q.merge(m[["ticker", "truncated", "oldest_ts"]], on="ticker", how="inner")
    q = q[(q.truncated == 0) | (q.oldest_ts <= q.t)]
    W = np.minimum(q.h_days / 2, 7) * 86400
    close_ts = epoch_s(q.close_time)
    q["t_end"] = np.minimum(q.t + W, close_ts).astype("int64")
    q["L"] = np.where(q.bid + 0.01 < q.ask - 1e-9, q.bid + 0.01, q.bid).round(4)
    q["Aq"] = np.where(q.ask - 0.01 > q.bid + 1e-9, q.ask - 0.01, q.ask).round(4)
    con = duckdb.connect()
    con.execute("set threads to 3")
    con.execute("set memory_limit = '2500MB'")
    con.register("o", q[["ticker", "h", "t", "t_end", "L", "Aq"]])
    # marketability: the hourly candle covering t (first candle ending after t). If its lowest ask reached our bid
    # (or its highest bid reached our offer) the order may have been marketable at placement: flagged and dropped.
    mk = con.execute(f"""
        with c as (select ticker, ts, ask_l / 1e4 as ask_l, bid_h / 1e4 as bid_h from read_parquet({sql_list(candle_glob())}))
        select o.ticker, o.h, min(c.ask_l) filter (where c.ask_l > 0) as ask_l, max(c.bid_h) as bid_h
        from o join c on c.ticker = o.ticker and c.ts > o.t and c.ts <= o.t + 3600
        group by 1, 2""").df()
    q = q.merge(mk, on=["ticker", "h"], how="left")
    f = con.execute(f"""
        select o.ticker, o.h,
               min(case when not tr.taker_yes and tr.yes_px / 1e4 <= o.L + 1e-9 then tr.ts_us end) as b_opt,
               min(case when not tr.taker_yes and tr.yes_px / 1e4 <  o.L - 1e-9 then tr.ts_us end) as b_pes,
               min(case when tr.taker_yes and tr.yes_px / 1e4 >= o.Aq - 1e-9 then tr.ts_us end) as a_opt,
               min(case when tr.taker_yes and tr.yes_px / 1e4 >  o.Aq + 1e-9 then tr.ts_us end) as a_pes
        from o join read_parquet({sql_list(trade_glob())}) tr
          on tr.ticker = o.ticker and tr.ts_us > o.t * 1000000 and tr.ts_us <= o.t_end * 1000000
        group by 1, 2""").df()
    q = q.merge(f, on=["ticker", "h"], how="left")
    yw = q.yes.astype(float).values
    fav_yes = (q.mid >= 0.5).values
    _, q["mfee_t"] = fees_at(q.series, q.t, q.fee_type, q.fee_mult)    # maker fee in force at placement
    mkt_yes = (q.ask_l.notna() & (q.ask_l <= q.L + 1e-9)).values
    mkt_no = (q.bid_h.notna() & (q.bid_h >= q.Aq - 1e-9)).values
    rows = []
    for side in ("fav", "dog"):
        buy_yes = fav_yes if side == "fav" else ~fav_yes
        px = np.where(buy_yes, q.L, 1 - q.Aq)
        d = q[["ticker", "event_ticker", "series", "cat", "h", "split", "stratum", "mid", "spread", "days_to_settle",
               "mfee_t"]].rename(columns={"mfee_t": "mfee"}).copy()
        d["side"], d["px"] = side, px
        d["marketable"] = np.where(buy_yes, mkt_yes, mkt_no)
        d["pay"] = np.where(buy_yes, yw, 1 - yw)
        d["f_opt"] = np.where(buy_yes, q.b_opt.notna(), q.a_opt.notna())
        d["f_pes"] = np.where(buy_yes, q.b_pes.notna(), q.a_pes.notna())
        d["pnl"] = d.pay - px - d.mfee * px * (1 - px)
        d["cost"] = px
        rows.append(d)
    p = pd.concat(rows, ignore_index=True)
    p = p[(p.px > 0.005) & (p.px < 0.995)]
    p.attrs["n0"], p.attrs["n_fresh"] = n0, n_fresh
    p["band"] = pd.cut(p.px, [0, 0.15, 0.3, 0.5, 0.7, 0.85, 0.95, 1],
                       labels=["<15", "15-30", "30-50", "50-70", "70-85", "85-95", "95+"])
    return p


def summ(p, keys, rng, min_ev=10):
    rows = []
    for k, g in p.groupby(keys, observed=True):
        k = k if isinstance(k, tuple) else (k,)
        if g.event_ticker.nunique() < min_ev:
            continue
        e_all = g.groupby("event_ticker")[["pnl", "cost"]].sum().values
        alo, ahi = ratio_boot(e_all, rng)
        r = dict(**dict(zip(keys, map(str, k))), orders=len(g), events=g.event_ticker.nunique(), px=g.px.mean(),
                 ret_all=g.pnl.sum() / g.cost.sum(), all_lo=alo, all_hi=ahi, days=g.days_to_settle.mean())
        for rule in ("opt", "pes"):
            h = g[g[f"f_{rule}"]]
            nf = g[~g[f"f_{rule}"]]
            e = h.groupby("event_ticker")[["pnl", "cost"]].sum().values
            lo, hi = ratio_boot(e, rng)
            r[f"fill_{rule}"] = len(h) / len(g)
            r[f"ret_{rule}"] = h.pnl.sum() / h.cost.sum() if len(h) else np.nan
            r[f"lo_{rule}"], r[f"hi_{rule}"] = lo, hi
            r[f"ret_unf_{rule}"] = nf.pnl.sum() / nf.cost.sum() if len(nf) else np.nan
            r[f"nev_{rule}"] = h.event_ticker.nunique()
        rows.append(r)
    return pd.DataFrame(rows)


def main():
    from scipy.stats import beta
    rng = np.random.default_rng(41)
    p_all = build()
    n0, n_fresh = p_all.attrs["n0"], p_all.attrs["n_fresh"]
    p = p_all[~p_all.marketable].copy()
    p.to_parquet(CACHE / "sim_orders.parquet")
    print(f"{len(p):,} simulated orders, {p.event_ticker.nunique():,} events")
    out = {}
    for keys in (["side", "h"], ["side", "h", "split"], ["side", "h", "band"], ["side", "split"], ["side", "h", "stratum"]):
        t = summ(p, keys, rng)
        out["_".join(keys)] = t
        t.to_csv(CACHE / f"sim_{'_'.join(keys)}.csv", index=False)
    with_mkt = summ(p_all, ["side", "h"], rng).set_index(["side", "h"])
    f95 = summ(p[(p.side == "fav") & (p.band == "95+")].assign(all="95+"), ["all"], rng)
    f95s = summ(p[(p.side == "fav") & (p.band == "95+")], ["split"], rng)
    fx = summ(p[(p.side == "fav") & (p.band != "95+")], ["h", "split"], rng)
    f95.to_csv(CACHE / "sim_fav95.csv", index=False)
    f95s.to_csv(CACHE / "sim_fav95_split.csv", index=False)
    fx.to_csv(CACHE / "sim_fav_ex95_split.csv", index=False)

    SH = out["side_h"].set_index(["side", "h"])
    SP = out["side_h_split"].set_index(["side", "h", "split"])
    lines = []
    for side, lab in (("fav", "Favourite"), ("dog", "Longshot")):
        for h in HS:
            if (side, h) not in SH.index:
                continue
            r = SH.loc[(side, h)]
            lines.append(f"{lab if h == '1d' else ''} & {h} & {int(r.orders):,} ({int(r.events):,}) & "
                         f"{100 * r.fill_opt:.0f} / {100 * r.fill_pes:.0f} & "
                         f"{100 * r.ret_opt:+.1f} [{100 * r.lo_opt:+.1f}, {100 * r.hi_opt:+.1f}] & "
                         f"{100 * r.ret_pes:+.1f} [{100 * r.lo_pes:+.1f}, {100 * r.hi_pes:+.1f}] & "
                         f"{100 * r.ret_all:+.1f} & {100 * r.ret_unf_opt:+.1f} \\\\")
        if side == "fav":
            lines.append("\\addlinespace")
    (TAB / "tab_sim.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    lines = []
    for h in HS:
        cells = []
        for sp in ("train", "test"):
            if ("fav", h, sp) in SP.index:
                r = SP.loc[("fav", h, sp)]
                cells.append(f"{int(r.orders):,} ({int(r.events):,}) & "
                             f"{100 * r.ret_opt:+.1f} [{100 * r.lo_opt:+.1f}, {100 * r.hi_opt:+.1f}] & "
                             f"{100 * r.ret_pes:+.1f} [{100 * r.lo_pes:+.1f}, {100 * r.hi_pes:+.1f}]")
            else:
                cells.append("-- & -- & --")
        lines.append(f"{h} & " + " & ".join(cells) + " \\\\")
    (TAB / "tab_sim_split.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # analysis-plan rule: positive in both periods with the 2026 CI excluding 0 (or pooled CI excl 0 and same signs),
    # pessimistic fill >= 0 (capacity criterion not evaluable)
    rule = []
    for h in HS:
        for side in ("fav", "dog"):
            try:
                tr, te, po = SP.loc[(side, h, "train")], SP.loc[(side, h, "test")], SH.loc[(side, h)]
            except KeyError:
                continue
            ok = (tr.ret_opt > 0) and (te.ret_opt > 0) and ((te.lo_opt > 0) or (po.lo_opt > 0)) and (po.ret_pes >= 0)
            rule.append(dict(side=side, h=h, train=tr.ret_opt, test=te.ret_opt, test_lo=te.lo_opt, pooled_lo=po.lo_opt,
                             pes=po.ret_pes, passes=ok, train_lo=tr.lo_opt))
    rule = pd.DataFrame(rule)
    rule.to_csv(CACHE / "sim_rule.csv", index=False)

    # optimistic-only fills vs fills that also pass the pessimistic rule (why pes can exceed opt)
    fv = p[(p.side == "fav") & p.f_opt]
    both = fv[fv.f_pes]
    only = fv[~fv.f_pes]

    # 95c+ tail risk: exact binomial bound on the loss rate vs break-even loss rate
    F95 = f95.iloc[0]
    g95 = p[(p.side == "fav") & (p.band == "95+") & p.f_opt]
    nloss, nfill = int((g95.pay == 0).sum()), len(g95)
    cp_hi = beta.ppf(0.975, nloss + 1, nfill - nloss) if nfill else np.nan
    cp_hi1 = beta.ppf(0.95, nloss + 1, nfill - nloss) if nfill else np.nan
    be = 1 - (g95.px + g95.mfee * g95.px * (1 - g95.px)).mean()
    nums = dict(nSimOrders=f"{len(p):,}", nSimEvents=f"{p.event_ticker.nunique():,}",
                nSimCandidates=f"{n0:,}", nSimFresh=f"{n_fresh:,}",
                shareStale=f"{100 * (1 - n_fresh / n0):.0f}",
                shareMarketable=f"{100 * p_all.marketable.mean():.1f}",
                simFavOneWoptMkt=f"{100 * with_mkt.loc[('fav', '1w')].ret_opt:+.1f}",
                simNinetyFiveFilled=f"{nfill:,}", simNinetyFiveLosses=str(nloss),
                simNinetyFiveLossEvents=str(g95[g95.pay == 0].event_ticker.nunique()),
                simNinetyFiveFillEvents=f"{g95.event_ticker.nunique():,}",
                simNinetyFiveLossRate=f"{100 * nloss / max(nfill, 1):.1f}",
                simNinetyFiveCPHi=f"{100 * cp_hi:.1f}", simNinetyFiveCPHiOne=f"{100 * cp_hi1:.1f}",
                simNinetyFiveBreakEven=f"{100 * be:.1f}",
                simNinetyFiveWinsPerLoss=f"{(1 - g95.px.mean()) and g95.px.mean() / (1 - g95.px.mean()):.0f}",
                simOnlyOpt=f"{100 * only.pnl.sum() / only.cost.sum():+.1f}", simBothRules=f"{100 * both.pnl.sum() / both.cost.sum():+.1f}",
                simOnlyOptShare=f"{100 * len(only) / len(fv):.0f}",
                simUnfOneW=f"{100 * SH.loc[('fav', '1w')].ret_unf_opt:+.1f}",
                simUnfMin=f"{100 * SH.loc['fav'].ret_unf_opt.min():+.1f}", simUnfMax=f"{100 * SH.loc['fav'].ret_unf_opt.max():+.1f}",
                nRulePass=str(int(rule.passes.sum())), nRuleCells=str(len(rule)),
                nTrainSig=str(int((rule[rule.side == "fav"].train_lo > 0).sum())))
    for h, key in (("1d", "OneD"), ("1w", "OneW"), ("1m", "OneM"), ("3m", "ThreeM")):
        r = SH.loc[("fav", h)]
        nums[f"simFav{key}opt"] = f"{100 * r.ret_opt:+.1f}"
        nums[f"simFav{key}pes"] = f"{100 * r.ret_pes:+.1f}"
        nums[f"simFav{key}all"] = f"{100 * r.ret_all:+.1f}"
        nums[f"simFav{key}lo"] = f"{100 * r.lo_opt:+.1f}"
        nums[f"simFav{key}hi"] = f"{100 * r.hi_opt:+.1f}"
        for sp, sk in (("train", "train"), ("test", "test")):
            if ("fav", h, sp) in SP.index:
                rr = SP.loc[("fav", h, sp)]
                nums[f"simFav{key}{sk}"] = f"{100 * rr.ret_opt:+.1f}"
                nums[f"simFav{key}{sk}CI"] = f"[{100 * rr.lo_opt:+.1f}, {100 * rr.hi_opt:+.1f}]"
        r = SH.loc[("dog", h)]
        nums[f"simDog{key}opt"] = f"{100 * r.ret_opt:+.1f}"
    nums.update(simNinetyFiveOpt=f"{100 * F95.ret_opt:+.1f}", simNinetyFivePes=f"{100 * F95.ret_pes:+.1f}",
                simNinetyFiveOrders=f"{int(F95.orders):,}", simNinetyFiveLoOpt=f"{100 * F95.lo_opt:+.1f}",
                simNinetyFiveHiOpt=f"{100 * F95.hi_opt:+.1f}")
    save_numbers(nums, "sim")

    import matplotlib.pyplot as plt
    style()
    fig, ax = plt.subplots(1, 2, figsize=(6.5, 2.5), sharey=True)
    x = np.arange(len(HS))
    for a_, sp, title in ((ax[0], "train", "(a) Placed in 2024\u201325"), (ax[1], "test", "(b) Placed in 2026")):
        for j, (rule_, lab, col, mk) in enumerate((("opt", "Optimistic fill", PALETTE[0], "o"),
                                                    ("pes", "Pessimistic fill", PALETTE[1], "s"))):
            d = SP.xs(("fav", sp), level=["side", "split"]).reindex(HS)
            a_.errorbar(x + (j - 0.5) * 0.16, 100 * d[f"ret_{rule_}"],
                        yerr=[100 * (d[f"ret_{rule_}"] - d[f"lo_{rule_}"]), 100 * (d[f"hi_{rule_}"] - d[f"ret_{rule_}"])],
                        fmt=mk + "-", color=col, mfc="white" if rule_ == "pes" else col, label=lab, elinewidth=0.6)
        d = SP.xs(("fav", sp), level=["side", "split"]).reindex(HS)
        a_.plot(x, 100 * d.ret_all, "D:", color="0.4", mfc="white", ms=3, label="If every order filled")
        a_.axhline(0, color="0.5", lw=0.5, ls=":")
        a_.set_xticks(x, HS)
        a_.set_xlabel("Horizon at which the order is placed")
        a_.set_title(title, loc="left")
    ax[0].set_ylabel("Return per dollar (%)")
    ax[0].legend(loc="lower left")
    fig.tight_layout()
    savefig(fig, "fig_sim")
    for k, t in out.items():
        print(f"\n== {k}")
        print(t.round(3).to_string())
    print(f95.round(3).to_string())
    print(f95s.round(3).to_string())
    print(fx.round(3).to_string())
    print(rule.to_string())
    print(nums)


if __name__ == "__main__":
    main()
