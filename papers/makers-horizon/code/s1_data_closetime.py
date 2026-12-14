"""Section 3 (data) and Section 4.1 (close-time leakage).

Outputs
  tables/tab_sample.tex        universe vs sample by category and period (Table 1)
  tables/tab_earlyclose.tex    early-close rates by category and outcome, universe (Table 2)
  tables/num_data.tex          numbers quoted in the text
  data/cache/earlyclose.csv    per-category rates (used by fig_leakage in s2_calibration.py)

    .venv/Scripts/python papers/makers-horizon/code/s1_data_closetime.py
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import (CACHE, CATS, CATSHORT, SHORT_SPORTS, SRC, SPLIT, TOP, load_sample, recat, save_numbers,
                    series_buffer, trades_meta, TAB)


def main():
    u = pd.read_parquet(SRC / "universe.parquet")
    ser = pd.read_parquet(SRC / "series.parquet")
    mk = ser[ser.fee_type == "quadratic_with_maker_fees"]
    fee_nums = dict(nMakerFeeSeries=len(mk), nMakerFeeSports=int((mk.category == "Sports").sum()),
                    nComboFeeSeries=int((ser.fee_type == "quadratic_with_combo_maker_fees").sum()),
                    nHalfMult=int((ser.fee_multiplier == 0.5).sum()), nZeroMult=int((ser.fee_multiplier == 0).sum()))
    s = load_sample(include_short_sports=True)
    tm = trades_meta()
    s["has_trades"] = s.ticker.isin(set(tm.ticker))
    u["cat"] = recat(u)
    buf0 = series_buffer()
    u["A"] = u.E - pd.to_timedelta(u.series.map(buf0).fillna(0), unit="s")
    u["split"] = np.where(u.A < SPLIT, "train", "test")          # ex-ante period of a market
    el = u[u.volume >= 100]

    # ------------------------------------------------------------------ Table 1: sample design
    rows = []
    for cat in CATS + [SHORT_SPORTS]:
        r = {"Category": CATSHORT[cat]}
        uu, ee, ss = u[u.cat == cat], el[el.cat == cat], s[s.cat == cat]
        r["Series"] = uu.series.nunique()
        for sp, lab in (("train", "24--25"), ("test", "26")):
            r[f"U ev {lab}"] = ee[ee.split == sp].event_ticker.nunique()
            r[f"S ev {lab}"] = ss[ss.split == sp].event_ticker.nunique()
            r[f"S mk {lab}"] = (ss.split == sp).sum()
            r[f"T mk {lab}"] = ((ss.split == sp) & ss.has_trades).sum()
        rows.append(r)
    t = pd.DataFrame(rows)
    ex = t[t.Category == CATSHORT[SHORT_SPORTS]].copy()
    t = t[t.Category != CATSHORT[SHORT_SPORTS]]
    tot = t.drop(columns="Category").sum().to_dict()
    tot["Category"] = "Total (main analysis)"
    tot["Series"] = u[u.cat != SHORT_SPORTS].series.nunique()
    ex["Category"] = "Sports short-dated (excluded)"
    t = pd.concat([t, pd.DataFrame([tot]), ex], ignore_index=True)
    lines = []
    for r in t.itertuples(index=False):
        v = list(r)
        if v[0].startswith("Total") or v[0].startswith("Sports short"):
            lines.append("\\midrule")
        lines.append(" & ".join([str(v[0])] + [f"{int(x):,}" for x in v[1:]]) + " \\\\")
    (TAB / "tab_sample.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ------------------------------------------------------------------ buffer dispersion (referee M9)
    no = u[u.result == "no"].copy()
    no["d_h"] = (no.E - no.close_time).dt.total_seconds() / 3600
    med = no.groupby("series").d_h.transform("median")
    disp = (no.d_h - med).abs().groupby(no.series).quantile(0.9)
    nno = no.groupby("series").size()
    disp = disp[nno.reindex(disp.index) >= 5]
    dispersed = disp[disp > 24].index
    pd.Series(sorted(dispersed)).to_csv(CACHE / "dispersed_series.csv", index=False, header=["series"])
    s_ser = s[s.cat != SHORT_SPORTS]
    buf_nums = dict(nBufSeries=f"{len(disp):,}", nBufDispersed=f"{len(dispersed):,}",
                    shareBufDispersed=f"{100 * len(dispersed) / len(disp):.0f}",
                    nBufDispersedSample=f"{s_ser.series.isin(set(dispersed)).sum():,}",
                    shareBufDispersedSample=f"{100 * s_ser.series.isin(set(dispersed)).mean():.0f}",
                    bufMedianDays=f"{buf0.median() / 86400:.1f}")
    # top-up made ex ante (events with E in 2026 dropped) and sports reclassification counts
    top = pd.read_parquet(TOP / "topup_sample.parquet")
    late = top.groupby("event_ticker").E.max() >= SPLIT
    s_all = load_sample(include_short_sports=True)
    buf_nums.update(nTopupDroppedEvents=str(int(late.sum())),
                    nTopupDroppedMarkets=str(int(top.event_ticker.isin(set(late[late].index)).sum())),
                    nShortSportsMarkets=f"{(s_all.cat == SHORT_SPORTS).sum():,}",
                    nShortSportsEvents=f"{s_all[s_all.cat == SHORT_SPORTS].event_ticker.nunique():,}",
                    nSportsFutMarkets=f"{(s_all.cat == 'Sports futures').sum():,}",
                    nSportsFutEvents=f"{s_all[s_all.cat == 'Sports futures'].event_ticker.nunique():,}",
                    nOldSportsMarkets=f"{s_all.cat.isin([SHORT_SPORTS, 'Sports futures']).sum():,}",
                    sharePrePack=f"{100 * s_all.series.str.contains('PREPACK').sum() / s_all.cat.isin([SHORT_SPORTS, 'Sports futures']).sum():.0f}")

    # ------------------------------------------------------------------ Table 2: early close
    u["early_h"] = (u.A - u.close_time).dt.total_seconds() / 3600
    u["early"] = u.early_h > 1
    u["early_1d"] = u.early_h > 24
    rows = []
    for cat in CATS + ["All"]:
        g = u[u.cat != SHORT_SPORTS] if cat == "All" else u[u.cat == cat]
        y, n = g[g.result == "yes"], g[g.result == "no"]
        ey = y[y.early]
        rows.append(dict(cat=cat, markets=len(g), yes_share=(g.result == "yes").mean(),
                         early_yes=y.early.mean(), early_no=n.early.mean(),
                         early1d_yes=y.early_1d.mean(), early1d_no=n.early_1d.mean(),
                         med_days_early_yes=ey.early_h.median() / 24 if len(ey) else np.nan))
    ec = pd.DataFrame(rows)
    ec.to_csv(CACHE / "earlyclose.csv", index=False)
    lines = []
    for r in ec.itertuples():
        name = "All markets" if r.cat == "All" else CATSHORT[r.cat]
        if r.cat == "All":
            lines.append("\\midrule")
        lines.append(f"{name} & {r.markets:,} & {100 * r.yes_share:.1f} & {100 * r.early_yes:.1f} & "
                     f"{100 * r.early_no:.1f} & {100 * r.early1d_yes:.1f} & {100 * r.early1d_no:.1f} & "
                     f"{r.med_days_early_yes:.1f} \\\\")
    (TAB / "tab_earlyclose.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # within-event check: is E (expected expiration) the same for the YES and NO markets of one event?
    ev = u.groupby("event_ticker").agg(n=("ticker", "size"), ny=("result", lambda r: (r == "yes").sum()))
    ok = ev[(ev.n >= 2) & (ev.ny >= 1) & (ev.ny < ev.n)].index
    x = u[u.event_ticker.isin(ok)].copy()
    x["Eh"] = x.E.astype("int64") / 3.6e9
    x["Ch"] = x.close_time.astype("int64") / 3.6e9
    m = x.groupby(["event_ticker", "result"])[["Eh", "Ch"]].median().unstack()
    dE, dC = m["Eh"]["yes"] - m["Eh"]["no"], m["Ch"]["yes"] - m["Ch"]["no"]

    # logistic check: does early close predict YES within series (series fixed effects via demeaning)?
    s = s[s.cat != SHORT_SPORTS]
    nums = dict(
        nUniverseMarkets=f"{len(u):,}", nUniverseEvents=f"{u.event_ticker.nunique():,}",
        nUniverseSeries=f"{u.series.nunique():,}", nSeriesTotal=f"{len(ser):,}",
        nEligibleMarkets=f"{len(el):,}", nEligibleEvents=f"{el.event_ticker.nunique():,}",
        nUniverseTrain=f"{(u.split == 'train').sum():,}", nUniverseTest=f"{(u.split == 'test').sum():,}",
        nSampleMarkets=f"{len(s):,}", nSampleEvents=f"{s.event_ticker.nunique():,}", nSampleSeries=f"{s.series.nunique():,}",
        nMainMarkets=f"{(s.stratum == 'main').sum():,}", nMainEvents=f"{s[s.stratum == 'main'].event_ticker.nunique():,}",
        nTopupMarkets=f"{(s.stratum != 'main').sum():,}", nTopupEvents=f"{s[s.stratum != 'main'].event_ticker.nunique():,}",
        nTrainEvents=f"{s[s.split == 'train'].event_ticker.nunique():,}",
        nTrainEventsMain=f"{s[(s.split == 'train') & (s.stratum == 'main')].event_ticker.nunique():,}",
        nTestEvents=f"{s[s.split == 'test'].event_ticker.nunique():,}",
        nTradeMarkets=f"{s.has_trades.sum():,}", nTruncShare=f"{100 * tm.truncated.mean():.1f}",
        earlyYesAll=f"{100 * ec.iloc[-1].early_yes:.1f}", earlyNoAll=f"{100 * ec.iloc[-1].early_no:.1f}",
        earlyYesPol=f"{100 * ec.set_index('cat').loc['Politics', 'early_yes']:.0f}",
        earlyNoPol=f"{100 * ec.set_index('cat').loc['Politics', 'early_no']:.0f}",
        earlyYesEnt=f"{100 * ec.set_index('cat').loc['Entertainment', 'early_yes']:.0f}",
        earlyNoEnt=f"{100 * ec.set_index('cat').loc['Entertainment', 'early_no']:.0f}",
        earlyYesSci=f"{100 * ec.set_index('cat').loc['Science and Technology', 'early_yes']:.0f}",
        earlyNoSci=f"{100 * ec.set_index('cat').loc['Science and Technology', 'early_no']:.0f}",
        nWithinEvents=f"{len(m):,}", withinEsame=f"{100 * (dE.abs() <= 1).mean():.1f}",
        withinCloseEarlier=f"{100 * (dC < -1).mean():.1f}",
    )
    nums.update(fee_nums)
    nums.update(buf_nums)
    tt = t.set_index("Category").loc["Total (main analysis)"]
    nums.update(shareSampledEarly=f"{100 * tt['S ev 24--25'] / tt['U ev 24--25']:.0f}",
                shareSampledLate=f"{100 * tt['S ev 26'] / tt['U ev 26']:.1f}")
    save_numbers(nums, "data")
    print(t.to_string())
    print(ec.round(3).to_string())
    print(nums)


if __name__ == "__main__":
    main()
