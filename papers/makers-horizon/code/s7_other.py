"""Section 8: newly listed markets, ladder / bracket consistency (null), and a descriptive note on the Liquidity
Incentive Program (LIP).

New listings: quote (last hourly candle ending <= t, two-sided, age <= 2h) at open + 1h / 6h / 24h / 72h for markets
whose scheduled life is >= 4 days (so the same markets enter every age; t also < close - 1h). Calibration slope,
YES premium, median spread, event bootstrap.

Ladders: whole threshold / bracket events (data/structure/ladders.parquet, candles in data/structure/candles60).
Same logic as models/structure/ladders.py (copied, outputs redirected here).

LIP: program history from GET /incentive_programs (data/structure/lip/history.parquet, period_reward in
centi-cents -> $). Aggregates by month, type and category only (no series list, no profitability analysis).

Outputs: tables/tab_newlisting.tex, tab_lip.tex, num_other.tex; figures/fig_lip.pdf; data/cache/newlisting.csv
"""
from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd

from common import (CACHE, H, PALETTE, SRC, TAB, calib, candle_glob, epoch_s, load_sample, save_numbers, savefig,
                    series_buffer, sql_list, style)

AGES = {"+1h": 1, "+6h": 6, "+24h": 24, "+72h": 72}
FEE = 0.07


def new_listings(rng):
    s = load_sample()
    s = s[(s.A - s.open_time) >= pd.Timedelta(days=4)]
    rows = []
    for name, hh in AGES.items():
        t = s.open_time + pd.Timedelta(hours=hh)
        ok = t < s.close_time - pd.Timedelta(hours=1)
        rows.append(s[ok].assign(age=name, t=epoch_s(t[ok])))
    q = pd.concat(rows, ignore_index=True)
    con = duckdb.connect()
    con.register("q", q[["ticker", "age", "t"]])
    c = con.execute(f"""
        with c as (select ticker, ts, bid_c / 1e4 as bid, ask_c / 1e4 as ask
                   from read_parquet({sql_list(candle_glob())})
                   where bid_c > 0 and ask_c < 10000 and ask_c > bid_c)
        select q.ticker, q.age, c.bid, c.ask, q.t - c.ts as agec
        from q asof left join c on q.ticker = c.ticker and c.ts <= q.t""").df()
    q = q.merge(c, on=["ticker", "age"])
    q = q[q.bid.notna() & (q.agec <= 7200)].copy()
    q["mid"], q["spread"] = (q.bid + q.ask) / 2, q.ask - q.bid
    # balanced panel: markets quoted at all four ages
    n = q.groupby("ticker").age.nunique()
    qb = q[q.ticker.isin(n[n == 4].index)]
    nt = q[q.spread <= 0.10].groupby("ticker").age.nunique()
    qt = q[q.ticker.isin(nt[nt == 4].index) & (q.spread <= 0.10)]
    out = []
    for panel, d in (("all", q), ("balanced", qb), ("tight", qt)):
        for a in AGES:
            g = d[d.age == a]
            r = calib(g, 300, rng)
            out.append(dict(panel=panel, age=a, **r, spread=g.spread.median(), spread_mean=g.spread.mean()))
    o = pd.DataFrame(out)
    o.to_csv(CACHE / "newlisting.csv", index=False)
    lines = []
    for r in o[o.panel == "balanced"].itertuples():
        lines.append(f"{r.age} & {r.n:,} & {r.events:,} & {100 * r.spread:.0f} & {100 * r.spread_mean:.1f} & "
                     f"{r.b:.2f} [{r.b_lo:.2f}, {r.b_hi:.2f}] & {100 * r.prem:+.1f} [{100 * r.prem_lo:+.1f}, {100 * r.prem_hi:+.1f}] \\\\")
    (TAB / "tab_newlisting.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return o


def ladders():
    lad = pd.read_parquet(SRC / "ladders.parquet")
    con = duckdb.connect()
    con.execute("set threads to 3")
    con.register("l", lad[["ticker"]])
    c = con.execute(f"""select c.ticker, c.ts, c.bid_c / 1e4 as bid, c.ask_c / 1e4 as ask
                        from read_parquet('{SRC.as_posix()}/candles60/*.parquet') c join l using (ticker)""").df()
    c = c.merge(lad[["ticker", "event_ticker", "series", "cat", "strike_type", "floor_strike", "cap_strike", "result",
                     "close_time"]], on="ticker")
    c = c[c.ts < epoch_s(c.close_time)]
    c["bid"], c["ask"] = c.bid.fillna(0.0), c.ask.fillna(1.0)
    c["two"] = (c.bid > 0) & (c.ask < 1) & (c.ask > c.bid)
    th = c[c.strike_type.isin(["greater", "greater_or_equal", "less", "less_or_equal"]) & c.two].copy()
    th["k"] = th.floor_strike.astype(float).fillna(th.cap_strike.astype(float))
    th["up"] = th.strike_type.str.startswith("greater")
    rows = []
    for (ev, ts), g in th.groupby(["event_ticker", "ts"]):
        if len(g) < 2 or g.up.nunique() > 1 or g.k.nunique() < len(g):
            continue
        g = g.sort_values("k")
        if not g.up.iloc[0]:
            g = g.iloc[::-1]
        b, a = g.bid.values, g.ask.values
        cm = np.minimum.accumulate(a)
        gap = b[1:] - cm[:-1]
        j = int(np.argmax(gap))
        i = int(np.argmin(a[: j + 1]))
        fee = FEE * a[i] * (1 - a[i]) + FEE * (1 - b[j + 1]) * b[j + 1]
        rows.append((ev, ts, gap[j], gap[j] - fee))
    mono = pd.DataFrame(rows, columns=["event_ticker", "ts", "gross", "net"])
    ev_ok = lad.groupby("event_ticker").agg(n=("ticker", "size"), yes=("result", lambda r: (r == "yes").sum()),
                                            between=("strike_type", lambda s: (s == "between").mean()))
    br_ev = ev_ok[(ev_ok.yes == 1) & (ev_ok.between >= 0.5)].index
    br = c[c.event_ticker.isin(br_ev)]
    nmk = lad.groupby("event_ticker").size()
    rows = []
    for (ev, ts), g in br.groupby(["event_ticker", "ts"]):
        if len(g) < nmk[ev]:
            continue
        sa, sb = g.ask.sum(), g.bid.sum()
        fa, fb = (FEE * g.ask * (1 - g.ask)).sum(), (FEE * g.bid * (1 - g.bid)).sum()
        rows.append((ev, ts, sa, sb, 1 - sa - fa, sb - 1 - fb))
    bra = pd.DataFrame(rows, columns=["event_ticker", "ts", "sum_ask", "sum_bid", "buy", "sell"])
    res = dict(ladEvents=f"{lad.event_ticker.nunique()}", ladMarkets=f"{len(lad):,}",
               monoEvents=f"{mono.event_ticker.nunique()}", monoHours=f"{len(mono):,}",
               monoCross=f"{100 * (mono.gross > 0).mean():.2f}", monoNet=f"{100 * (mono.net > 0).mean():.2f}",
               monoNetOneC=f"{100 * (mono.net > 0.01).mean():.2f}",
               brEvents=f"{bra.event_ticker.nunique()}", brHours=f"{len(bra):,}",
               brSumAsk=f"{bra.sum_ask.median():.2f}", brSumBid=f"{bra.sum_bid.median():.2f}",
               brBuy=f"{100 * (bra.buy > 0).mean():.2f}", brSell=f"{100 * (bra.sell > 0).mean():.2f}",
               brMaxNet=f"{100 * max(bra.buy.max(), bra.sell.max()):.1f}")
    # brackets: overround of the mids and calibration after within-event normalisation (referee M4)
    buf = series_buffer()
    lad2 = lad.copy()
    lad2["A_ts"] = epoch_s(lad2.E - pd.to_timedelta(lad2.series.map(buf).fillna(0), unit="s"))
    rows = []
    cc = c[c.two].sort_values("ts")
    for hname in ("1h", "1d", "1w"):
        hd = H[hname]
        tq = lad2[lad2.event_ticker.isin(br_ev)][["ticker", "event_ticker", "A_ts", "result"]].copy()
        tq["t"] = (tq.A_ts - hd * 86400).astype("int64")
        m = pd.merge_asof(tq.sort_values("t"), cc[["ticker", "ts", "bid", "ask"]].rename(columns={"ts": "t"}),
                          on="t", by="ticker", direction="backward", tolerance=7200 if hd < 1 else 86400)
        m = m[m.bid.notna()]
        full = m.groupby("event_ticker").ticker.count() == nmk.reindex(m.event_ticker.unique()).values
        m = m[m.event_ticker.isin(full[full].index)].copy()
        if m.event_ticker.nunique() < 5:
            continue
        m["mid"] = (m.bid + m.ask) / 2
        m["yes"] = (m.result == "yes").astype(int)
        m["mid_n"] = m.mid / m.groupby("event_ticker").mid.transform("sum")
        r_raw = calib(m, 300, np.random.default_rng(7))
        r_n = calib(m.assign(mid=m.mid_n), 300, np.random.default_rng(7))
        rows.append(dict(h=hname, events=m.event_ticker.nunique(), sum_mid=m.groupby("event_ticker").mid.sum().median(),
                         prem=r_raw["prem"], b_raw=r_raw["b"], b_norm=r_n["b"], b_norm_lo=r_n["b_lo"], b_norm_hi=r_n["b_hi"]))
    bn = pd.DataFrame(rows)
    bn.to_csv(CACHE / "bracket_norm.csv", index=False)
    print(bn.round(3).to_string())
    if len(bn):
        B = bn.set_index("h")
        for hname, key in (("1h", "OneH"), ("1d", "OneD"), ("1w", "OneW")):
            if hname in B.index:
                res[f"brNormEv{key}"] = str(int(B.loc[hname].events))
                res[f"brSumMid{key}"] = f"{B.loc[hname].sum_mid:.2f}"
                res[f"brPrem{key}"] = f"{100 * B.loc[hname].prem:+.1f}"
                res[f"brSlopeRaw{key}"] = f"{B.loc[hname].b_raw:.2f}"
                res[f"brSlopeNorm{key}"] = f"{B.loc[hname].b_norm:.2f} [{B.loc[hname].b_norm_lo:.2f}, {B.loc[hname].b_norm_hi:.2f}]"
    return res


def lip():
    h = pd.read_parquet(SRC / "lip" / "history.parquet")
    h = h[h.incentive_type == "liquidity"].copy()
    s = pd.read_parquet(SRC / "series.parquet")[["series", "category"]]
    h = h.merge(s, left_on="series_ticker", right_on="series", how="left")
    st = pd.to_datetime(h.start_date, utc=True, format="ISO8601")
    en = pd.to_datetime(h.end_date, utc=True, format="ISO8601")
    h["days"] = ((en - st).dt.total_seconds() / 86400).clip(lower=1 / 24)
    h["month"] = st.dt.strftime("%Y-%m")
    h["per_day"] = h.reward_usd / h.days
    h["kind"] = h.incentive_description.replace({"": "unlabelled"}).where(
        h.incentive_description.isin(["series_lip", "new_event", "long_dated", ""]), "manual/other")
    h["kind"] = h.kind.replace({"": "unlabelled"})
    m = h.groupby("month").agg(programs=("id", "size"), series=("series_ticker", "nunique"),
                               markets=("market_ticker", "nunique"), reward=("reward_usd", "sum"))
    m.to_csv(CACHE / "lip_month.csv")
    k = h.groupby("kind").agg(programs=("id", "size"), reward=("reward_usd", "sum"))
    h["category"] = h.category.where(h.category.isin(["Economics", "Entertainment", "Financials", "Climate and Weather",
                                                       "Politics", "Elections", "Sports", "Mentions",
                                                       "Science and Technology", "Crypto", "Commodities"]), "Other")
    cat = h.groupby("category").agg(programs=("id", "size"), series=("series_ticker", "nunique"),
                                    reward=("reward_usd", "sum")).sort_values("reward", ascending=False)
    cat.to_csv(CACHE / "lip_cat.csv")
    lines = []
    for c_, r in cat.iterrows():
        lines.append(f"{c_} & {int(r.programs):,} & {int(r.series):,} & {r.reward / 1e6:.2f} & {100 * r.reward / cat.reward.sum():.0f} \\\\")
    lines.append("\\midrule")
    lines.append(f"Total & {cat.programs.sum():,} & {h.series_ticker.nunique():,} & {cat.reward.sum() / 1e6:.2f} & 100 \\\\")
    (TAB / "tab_lip.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    res = dict(lipPrograms=f"{len(h):,}", lipSeries=f"{h.series_ticker.nunique():,}",
               lipMarkets=f"{h.market_ticker.nunique():,}", lipReward=f"{h.reward_usd.sum() / 1e6:.1f}",
               lipPaidShare=f"{100 * h.paid_out.mean():.0f}", lipFirst=st.min().strftime("%Y-%m-%d"),
               lipLast=st.max().strftime("%Y-%m-%d"),
               lipMedianDay=f"{h.per_day.median():.0f}", lipTargetThousand=f"{100 * (h.target_size == 1000).mean():.0f}",
               lipDiscountHalf=f"{100 * (h.discount_factor_bps == 5000).mean():.1f}",
               lipNewEvent=f"{k.loc['new_event'].reward / 1e6:.1f}" if "new_event" in k.index else "0",
               lipNewEventPrograms=f"{int(k.loc['new_event'].programs):,}" if "new_event" in k.index else "0",
               lipPeakMonth=m.reward.idxmax(), lipPeakReward=f"{m.reward.max() / 1e6:.1f}")
    import matplotlib.pyplot as plt
    style()
    mm = m[m.index >= "2026-05"]
    fig, ax = plt.subplots(figsize=(4.3, 2.2))
    ax.bar(range(len(mm)), mm.reward / 1e6, color=PALETTE[0], width=0.6)
    ax.set_xticks(range(len(mm)), [x[2:] for x in mm.index])
    ax.set_ylabel("Scheduled rewards (USD m)")
    ax.set_xlabel("Programme start month")
    ax2 = ax.twinx()
    ax2.plot(range(len(mm)), mm.programs / 1e3, "o-", color=PALETTE[1], ms=3)
    ax2.set_ylabel("Programmes (thousands)", color=PALETTE[1])
    ax2.spines["right"].set_visible(True)
    ax2.tick_params(axis="y", colors=PALETTE[1])
    fig.tight_layout()
    savefig(fig, "fig_lip")
    print(m.to_string())
    print(k.to_string())
    print(cat.to_string())
    return res


def main():
    rng = np.random.default_rng(61)
    o = new_listings(rng)
    print(o.round(3).to_string())
    B = o[o.panel == "balanced"].set_index("age")
    nums = dict(nlMarkets=f"{int(B.loc['+1h'].n):,}", nlEvents=f"{int(B.loc['+1h'].events):,}",
                nlSpreadOne=f"{100 * B.loc['+1h'].spread:.0f}", nlSpreadSeventyTwo=f"{100 * B.loc['+72h'].spread:.0f}",
                nlSlopeOne=f"{B.loc['+1h'].b:.2f}", nlSlopeOneLo=f"{B.loc['+1h'].b_lo:.2f}",
                nlSlopeOneHi=f"{B.loc['+1h'].b_hi:.2f}", nlSlopeSeventyTwo=f"{B.loc['+72h'].b:.2f}",
                nlPremOne=f"{100 * B.loc['+1h'].prem:.1f}", nlPremSeventyTwo=f"{100 * B.loc['+72h'].prem:.1f}")
    T = o[o.panel == "tight"].set_index("age")
    if len(T):
        nums.update(nlTightMarkets=f"{int(T.loc['+1h'].n):,}", nlTightEvents=f"{int(T.loc['+1h'].events):,}",
                    nlTightSlopeOne=f"{T.loc['+1h'].b:.2f} [{T.loc['+1h'].b_lo:.2f}, {T.loc['+1h'].b_hi:.2f}]",
                    nlTightSlopeSeventyTwo=f"{T.loc['+72h'].b:.2f}",
                    nlTightPremOne=f"{100 * T.loc['+1h'].prem:+.1f} [{100 * T.loc['+1h'].prem_lo:+.1f}, {100 * T.loc['+1h'].prem_hi:+.1f}]",
                    nlTightPremSeventyTwo=f"{100 * T.loc['+72h'].prem:+.1f}")
    nums.update(ladders())
    nums.update(lip())
    save_numbers(nums, "other")
    print(nums)


if __name__ == "__main__":
    main()
