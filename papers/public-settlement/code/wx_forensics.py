"""Section 4: settlement forensics for Kalshi daily temperature markets.

    .venv/Scripts/python papers/public-settlement/code/wx_forensics.py

Inputs (all on disk, public sources):
  data/weather/kalshi/markets/*.parquet   Kalshi market metadata incl. expiration_value, settlement_ts
  data/weather/iem/cli/*.parquet          NWS CLI daily climate reports (IEM archive), final values
  data/weather/twc/raw/K*.json            The Weather Company portal history (every 3rd day since 2026-08-14)
  papers/public-settlement/out/wx/asos_parsed  ASOS/METAR observations (parsed by wx/metar.py via wx/basis.py)
  papers/public-settlement/out/wx/basis_daily.parquet  (wx/basis.py)
Outputs: tables/wx_forensics.tex, tables/wx_timeline.tex, figures/fig_wx_settlement.pdf, out/wx_forensics_*.csv
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "wx"))
import pscommon as P  # noqa: E402
from common import CLI_TZ, LST_OFFSET, TWC_SWITCH, WD, OW, load_markets  # noqa: E402
from metar import half_up, load_obs  # noqa: E402

END = pd.Timestamp("2026-12-12")


def kalshi_vs_cli():
    d = load_markets()
    d = d[d.cli.notna() & d.result.isin(["yes", "no"])]
    # missing strike_type (one 2025 market, e.g. KXHIGHHOU-25JAN26-T70): infer the tail side from the ticker
    miss = d.strike_type.isna() & d.ticker.str.contains(r"-T\d", regex=True)
    if miss.any():
        k = d.loc[miss, "ticker"].str.extract(r"-T(\d+(?:\.\d+)?)$")[0].astype(float)
        mids = d[~miss].groupby("event_ticker").floor_strike.median()
        top = k.values >= d.loc[miss, "event_ticker"].map(mids).values
        d.loc[miss, "lo"] = np.where(top, k.values + 1, -np.inf)
        d.loc[miss, "hi"] = np.where(top, np.inf, k.values - 1)
    yes = d[d.result == "yes"].groupby("event_ticker").agg(yes_lo=("lo", "min"), yes_hi=("hi", "max"),
                                                           n_yes=("ticker", "size"))
    ev = (d.groupby("event_ticker")
          .agg(series=("series", "first"), date=("date", "first"), cli=("cli", "first"), kind=("kind", "first"),
               kalshi=("expiration_value", "first"), settle=("settlement_ts", "max"), close=("close_time", "max"),
               vol=("volume_fp", "sum"), n_br=("ticker", "size"))
          .reset_index())
    ev = ev.merge(yes, on="event_ticker", how="left")
    ev["n_yes"] = ev.n_yes.fillna(0)
    clis = []
    for f in (WD / "iem" / "cli").glob("*.parquet"):
        c = pd.read_parquet(f)
        c["cli"] = f.stem[1:]
        clis.append(c)
    c = pd.concat(clis)
    c["date"] = pd.to_datetime(c.valid)
    ev = ev.merge(c[["cli", "date", "high", "low"]], on=["cli", "date"], how="left")
    ev["cli_val"] = ev.high.where(ev.kind == "high", ev.low)
    ev["diff"] = ev.kalshi - ev.cli_val
    # payoff-level audit (referee M6): does the CLI value fall in the bracket that settled YES?
    ev["cli_in_yes"] = (ev.n_yes == 1) & (ev.cli_val >= ev.yes_lo) & (ev.cli_val <= ev.yes_hi)
    ev["regime"] = np.where(ev.date >= TWC_SWITCH, "TWC", "NWS")
    ev = ev[(ev.date >= "2025-01-01") & (ev.date <= END)]
    ev.to_parquet(OW / "settle_vs_cli.parquet", index=False)
    return ev


def twc_history() -> tuple[pd.DataFrame, pd.DataFrame]:
    rows, late = [], []
    for f in glob.glob(str(WD / "twc" / "raw" / "K*.json")):
        j = json.load(open(f))
        icao, date = Path(f).stem.split("_")
        reps = {r["id"]: r for r in j.get("reports", [])}
        parts = sorted([r for r in j.get("reports", []) if (r.get("coverage") or {}).get("kind") == "partial"],
                       key=lambda r: r.get("issuedAt") or "9999")
        fulls = sorted([r for r in j.get("reports", []) if (r.get("coverage") or {}).get("kind") == "full"],
                       key=lambda r: r.get("issuedAt") or "9999")
        tl = j.get("timeline", [])
        cur = next((v for v in j.get("versions", []) if v.get("current")), {})
        fv = cur.get("values") or {}
        fin = [t for t in tl if t["kind"] == "finalized"]
        # first afternoon/evening partial (as of 4/5 PM local): the "preliminary CLI"
        aft = [r for r in parts if (r["coverage"].get("asOfLocal") or "").endswith("PM")]
        pv = {}
        if aft:
            t = next((t for t in tl if t.get("reportId") == aft[0]["id"]), None)
            pv = (t or {}).get("values") or {}
        for t in tl:
            if t.get("afterFinal") and t.get("reportDiffers"):
                for dd in t["reportDiffers"]:
                    if dd["key"] in ("highTemp", "lowTemp"):
                        late.append({"icao": icao, "date": date, "key": dd["key"], "reported": dd["reported"],
                                     "final": fv.get(dd["key"]), "at": t["at"]})
        rows.append({
            "icao": icao, "date": pd.Timestamp(date), "status": cur.get("status"), "by": cur.get("finalizedBy"),
            "src_high": (cur.get("source") or {}).get("highTemp"), "src_low": (cur.get("source") or {}).get("lowTemp"),
            "final_hi": fv.get("highTemp"), "final_lo": fv.get("lowTemp"),
            "part_asof": aft[0]["coverage"].get("asOfLocal") if aft else None,
            "part_issued": pd.Timestamp(aft[0]["issuedAt"]) if aft else pd.NaT,
            "part_recv": pd.Timestamp(aft[0]["receivedAt"]) if aft else pd.NaT,
            "p_hi": pv.get("highTemp"), "p_lo": pv.get("lowTemp"),
            "full_issued": pd.Timestamp(fulls[0]["issuedAt"]) if fulls else pd.NaT,
            "finalized_at": pd.Timestamp(fin[0]["at"]) if fin else pd.NaT,
            "frozen": any(t["status"] == "frozen" for t in tl), "revised": any(t["status"] == "revised" for t in tl),
            "n_reports": len(reps)})
    return pd.DataFrame(rows), pd.DataFrame(late)


def post_close_hour():
    """In daylight time the CLI day (LST) runs 01:00-00:59 local clock. Until the 17 March 2026 event date Kalshi's
    ladders closed at 23:59 (high) / 00:00 (low) local on DST days; from 18 March 2026 they close at 00:59/01:00.
    Share of DST days whose LST-day minimum (maximum) is strictly below (above) the extreme observed up to the
    close, i.e. set in the post-close hour. All ASOS observations, half-up whole degrees F."""
    out = []
    for f in sorted((WD / "iem" / "asos").glob("*.parquet")):
        icao = f.stem
        tz = CLI_TZ[icao[1:]]
        off = LST_OFFSET[tz]
        o = load_obs(icao)
        o = o[o.tf.notna()].copy()
        o["lst_day"] = (o.valid + pd.Timedelta(hours=off)).dt.tz_localize(None).dt.floor("D")
        o["lst_h"] = ((o.valid + pd.Timedelta(hours=off)).dt.tz_localize(None) - o.lst_day).dt.total_seconds() / 3600
        o["f"] = half_up(o.tf)
        for day, g in o.groupby("lst_day"):
            if len(g) < 20:
                continue
            dst = bool(pd.Timestamp(day + pd.Timedelta(hours=12)).tz_localize(tz).dst())
            pre = g[g.lst_h < 23] if dst else g
            out.append({"icao": icao, "date": day, "dst": dst,
                        "low_after": g.f.min() < pre.f.min(), "high_after": g.f.max() > pre.f.max()})
    return pd.DataFrame(out)


def main():
    P.style()
    import matplotlib.pyplot as plt
    ev = kalshi_vs_cli()
    x = ev[ev.cli_val.notna() & ev.kalshi.notna()]
    print(f"events 2025-01-01..{END.date()}: {len(ev)}; with Kalshi value and CLI: {len(x)}; "
          f"no Kalshi value: {ev.kalshi.isna().sum()}; no CLI match: {ev.cli_val.isna().sum()}")
    tab = x.groupby(["regime", "kind"]).agg(n=("diff", "size"), mism=("diff", lambda s: int((s != 0).sum())),
                                            mean_abs=("diff", lambda s: s.abs()[s != 0].mean()))
    tab["pct"] = 100 * tab.mism / tab.n
    print(tab)
    # payoff-level audit over every settled event with a CLI match, including the settled events whose API
    # expiration_value field is blank (referee M6)
    xc = ev[ev.cli_val.notna()]
    blank = xc[xc.kalshi.isna()]
    pay = xc.groupby("regime").agg(n=("cli_in_yes", "size"), payoff_mism=("cli_in_yes", lambda s: int((~s).sum())))
    print(f"payoff audit: {len(xc)} settled events with CLI; CLI outside the YES bracket in {int((~xc.cli_in_yes).sum())}"
          f" ({100*(~xc.cli_in_yes).mean():.3f}%)\n", pay)
    print(f"blank expiration_value but settled: {ev.kalshi.isna().sum()} events, {len(blank)} with CLI; CLI inside the"
          f" YES bracket in {int(blank.cli_in_yes.sum())}; by month:",
          ev[ev.kalshi.isna()].date.dt.to_period("M").value_counts().sort_index().to_dict())
    print("events with != 1 YES bracket:", int((xc.n_yes != 1).sum()))
    pm = xc[~xc.cli_in_yes]
    print("payoff-relevant mismatches:\n", pm[["event_ticker", "kalshi", "cli_val", "yes_lo", "yes_hi"]].to_string(index=False))
    mm = x[x["diff"] != 0].sort_values("date")
    mm[["event_ticker", "kind", "kalshi", "cli_val", "diff", "settle", "date"]].to_csv(P.OUT / "wx_forensics_mismatches.csv", index=False)
    print(mm[["event_ticker", "kalshi", "cli_val", "settle"]].to_string(index=False))
    # settlement lag after local midnight ET following the event day
    x2 = ev[ev.settle.notna() & (ev.date >= "2025-06-01")].copy()
    x2["lag_h"] = (x2.settle - (x2.date + pd.Timedelta(days=1)).dt.tz_localize("America/New_York")).dt.total_seconds() / 3600
    lag = x2.groupby("regime").lag_h.quantile([.1, .5, .9]).unstack()
    print("settlement lag (h after midnight ET):\n", lag.round(2))

    # ---- TWC portal timeline
    tw, late = twc_history()
    tw.to_csv(P.OUT / "wx_forensics_twc.csv", index=False)
    print(f"TWC station-days {len(tw)}; status {tw.status.value_counts().to_dict()}; finalizedBy {tw.by.value_counts().to_dict()}")
    print("source label high:", tw.src_high.value_counts(dropna=False).to_dict())
    print("frozen-at-deadline station-days:", tw[tw.frozen][["icao", "date", "status", "by", "final_hi", "final_lo"]].to_string(index=False))
    et = "America/New_York"

    def hrs(ts, base):  # hours after midnight ET of the event day
        return (ts - base).dt.total_seconds() / 3600
    base = tw.date.dt.tz_localize(et)
    tl = pd.DataFrame({"Preliminary CLI issued": hrs(tw.part_issued, base),
                       "Full CLI issued": hrs(tw.full_issued, base),
                       "TWC finalized": hrs(tw.finalized_at, base)})
    # Kalshi settlement for the same station-days (high series of that station)
    st = ev[ev.regime == "TWC"].copy()
    st["icao"] = "K" + st.cli
    st = st.groupby(["icao", "date"]).settle.min().reset_index()
    tw2 = tw.merge(st, on=["icao", "date"], how="left")
    tl["Kalshi settled"] = hrs(tw2.settle, tw2.date.dt.tz_localize(et))
    q = tl.quantile([.1, .5, .9]).T
    q["n"] = tl.notna().sum()
    print(q.round(2))
    q.to_csv(P.OUT / "wx_forensics_timeline.csv")
    # preliminary vs final (afternoon partials with a value)
    pv = tw[tw.p_hi.notna() & tw.final_hi.notna() & (tw.status == "official")].copy()
    pv["d_hi"] = pv.final_hi - pv.p_hi
    pv["d_lo"] = pv.final_lo - pv.p_lo
    asof = pv.part_asof.str.extract(r"^(\d+):")[0].astype(float)
    pv["asof_grp"] = np.where(asof <= 5, "4-5 PM", "6-8 PM")
    pf = {"n": len(pv), "hi_eq": (pv.d_hi == 0).mean(), "hi_up": (pv.d_hi > 0).mean(), "hi_dn": (pv.d_hi < 0).mean(),
          "lo_eq": (pv.d_lo == 0).mean(), "lo_dn": (pv.d_lo < 0).mean(), "lo_up": (pv.d_lo > 0).mean()}
    print("prelim vs final:", {k: round(v, 4) for k, v in pf.items()})
    by_asof = pv.groupby("part_asof").agg(n=("d_hi", "size"), hi_up=("d_hi", lambda s: (s > 0).mean()),
                                          lo_dn=("d_lo", lambda s: (s < 0).mean()))
    print(by_asof[by_asof.n >= 20].round(3))
    pv.to_csv(P.OUT / "wx_forensics_prelim.csv", index=False)
    late_all = late.copy()
    if len(late):  # referee M5: keep only items that carry a value and that value differs from the finalized one
        late = late[late.reported.notna() & late.final.notna() & (late.reported != late.final)]
        late = late.sort_values("at").drop_duplicates(["icao", "date", "key"], keep="last")
    print(f"after-final items flagged 'reportDiffers': {len(late_all)} rows; with a value different from the finalized"
          f" one: {len(late)} rows, {late.groupby(['icao', 'date']).ngroups if len(late) else 0} station-days")
    late.to_csv(P.OUT / "wx_forensics_afterfinal.csv", index=False)
    # Kalshi settlement on the frozen / after-final station-days
    ev["icao"] = "K" + ev.cli
    fr = tw[tw.frozen][["icao", "date", "final_hi", "final_lo", "by"]].merge(
        ev[["icao", "date", "kind", "event_ticker", "kalshi", "cli_val"]], on=["icao", "date"], how="left")
    print("frozen days vs Kalshi:\n", fr.to_string(index=False))
    fr.to_csv(P.OUT / "wx_forensics_frozen.csv", index=False)
    if len(late):
        la = late.copy()
        la["date"] = pd.to_datetime(la.date)
        la["kind"] = np.where(la.key == "highTemp", "high", "low")
        la = la.merge(ev[["icao", "date", "kind", "event_ticker", "kalshi", "cli_val"]], on=["icao", "date", "kind"], how="left")
        la["kalshi_eq_final"] = la.kalshi == la.final
        la["kalshi_eq_late"] = la.kalshi == la.reported
        la["iem_eq_final"] = la.cli_val == la.final
        la["iem_eq_late"] = la.cli_val == la.reported
        print(f"after-final station-days: {len(la)}; IEM final CLI equals the TWC finalized value in "
              f"{int(la.iem_eq_final.sum())}, equals the later item in {int(la.iem_eq_late.sum())}; Kalshi equals finalized "
              f"in {int(la.kalshi_eq_final.sum())}")
        print("after-final vs Kalshi:", la[["event_ticker", "final", "reported", "kalshi", "cli_val"]].to_string(index=False))
        la.to_csv(P.OUT / "wx_forensics_afterfinal_kalshi.csv", index=False)

    # ---- definitional gap: CLI value vs max of routine hourly METAR (Polymarket-style), and the post-close hour
    b = pd.read_parquet(OW / "basis_daily.parquet")
    b = b[b.n_routine >= 20]
    b["gap_hi"] = b.high - b.M_hi
    b["gap_lo"] = b.M_lo - b.low
    gap = b.groupby("icao").agg(n=("gap_hi", "size"), hi_ge1=("gap_hi", lambda s: (s >= 1).mean()),
                                hi_mean=("gap_hi", "mean"), lo_ge1=("gap_lo", lambda s: (s >= 1).mean()),
                                lo_mean=("gap_lo", "mean"))
    print(gap.round(3))
    gap.to_csv(P.OUT / "wx_forensics_gap.csv")
    pc = post_close_hour()
    pcs = pc[pc.dst].groupby("icao").agg(n=("low_after", "size"), low_after=("low_after", "mean"),
                                         high_after=("high_after", "mean"))
    print("post-close hour (DST days):\n", pcs.round(3), "\npooled", pc[pc.dst].low_after.mean().round(4),
          pc[pc.dst].high_after.mean().round(4))
    pcs.to_csv(P.OUT / "wx_forensics_postclose.csv")
    # scheduled local close per event (referee M2): on DST days the climate day ends 00:59 local; from the
    # 18 March 2026 event date Kalshi's ladders close at 00:59/01:00 local, before that at 23:59 (high) / 00:00 (low)
    ce = ev[ev.cli.isin(["NYC", "MDW", "MIA", "AUS", "LAX", "DEN", "PHL"]) & ev.close.notna()].copy()
    ce["tz"] = ce.cli.map(CLI_TZ)
    loc = [c.tz_convert(tz) for c, tz in zip(ce.close, ce.tz)]
    ce["lclose"] = [t.strftime("%H:%M") for t in loc]
    ce["dst"] = [bool(pd.Timestamp(d + pd.Timedelta(hours=12)).tz_localize(tz).dst()) for d, tz in zip(ce.date, ce.tz)]
    ce["early"] = ce.dst & ~ce.lclose.isin(["00:59", "01:00"])
    sched = (ce[ce.dst].assign(y=ce.date.dt.year, after_fix=ce.date >= "2026-03-18")
             .groupby(["kind", "y", "after_fix", "lclose"]).size().rename("events").reset_index())
    print("local close on DST days:\n", sched.to_string(index=False))
    sched.to_csv(P.OUT / "wx_forensics_close_schedule.csv", index=False)
    per = np.where(ce.date < "2026-03-18", "to 17 Mar 2026", "from 18 Mar 2026")
    tb = (ce[ce.dst].assign(per=per[ce.dst.values]).groupby(["kind", "per", "lclose"]).agg(
        events=("event_ticker", "size"), first=("date", "min"), last=("date", "max")).reset_index())
    tb = tb[tb.events >= 1].sort_values(["kind", "first"])
    pcr_k = {}
    lines = []
    for r_ in tb.itertuples():
        lines.append(f"{r_.kind} & {r_.first:%d %b %Y} -- {r_.last:%d %b %Y} & {r_.lclose} & {r_.events:,} \\\\")
    P.write_tex("wx_closes", "\\begin{tabular}{@{}llrr@{}}\n\\toprule\nLadder & Event dates (daylight time) & "
                "Local close & Events \\\\\n\\midrule\n" + "\n".join(lines) + "\n\\bottomrule\n\\end{tabular}\n")
    ce["icao"] = "K" + ce.cli
    pj = ce[ce.early].merge(pc[["icao", "date", "low_after", "high_after"]], on=["icao", "date"], how="inner")
    pj["set_after_close"] = np.where(pj.kind == "low", pj.low_after, pj.high_after)
    pcr_ = pj.groupby("kind").agg(events=("set_after_close", "size"), set_after=("set_after_close", "sum"),
                                  first=("date", "min"), last=("date", "max"))
    print("contracts that closed before the climate day ended (DST):\n", pcr_)
    pcr_.to_csv(P.OUT / "wx_forensics_postclose_contracts.csv")

    # ---- table: forensics summary
    def r(reg, kind):
        t = tab.loc[(reg, kind)]
        return t
    lines = []
    for reg, lab in (("NWS", "NWS era (to 2026-08-13)"), ("TWC", "TWC era (from 2026-08-14)")):
        for kind in ("high", "low"):
            t = r(reg, kind)
            lines.append(f"{lab if kind == 'high' else ''} & {kind} & {int(t.n):,} & {int(t.mism)} & {t.pct:.2f} \\\\")
    body = ("\\begin{tabular}{llrrr}\n\\toprule\nRegime & Ladder & Events & Value $\\neq$ CLI & \\% \\\\\n\\midrule\n"
            + "\n".join(lines) + "\n\\bottomrule\n\\end{tabular}\n")
    P.write_tex("wx_settle_vs_cli", body)
    stn = {"KNYC": "New York (Central Park)", "KMDW": "Chicago (Midway)", "KMIA": "Miami", "KAUS": "Austin",
           "KLAX": "Los Angeles", "KDEN": "Denver", "KPHL": "Philadelphia"}
    lines = []
    for icao, g in gap.iterrows():
        pcr = pcs.loc[icao] if icao in pcs.index else None
        lines.append(f"{stn.get(icao, icao)} & {int(g.n)} & {100*g.hi_ge1:.0f} & {g.hi_mean:+.2f} & {100*g.lo_ge1:.0f} & "
                     f"{g.lo_mean:+.2f} & {100*pcr.low_after:.1f} & {100*pcr.high_after:.1f} \\\\".replace("+-", "-"))
    body = ("\\begin{tabular}{lrrrrrrr}\n\\toprule\n & & \\multicolumn{2}{c}{High: CLI $-$ METAR} & "
            "\\multicolumn{2}{c}{Low: METAR $-$ CLI} & \\multicolumn{2}{c}{Set 00:00--00:59 (DST)} \\\\\n"
            "\\cmidrule(lr){3-4}\\cmidrule(lr){5-6}\\cmidrule(lr){7-8}\n"
            "Station & Days & \\% $\\geq 1$\\,\\textdegree F & Mean & \\% $\\geq 1$\\,\\textdegree F & Mean & \\% of lows & \\% of highs \\\\\n\\midrule\n"
            + "\n".join(lines) + "\n\\bottomrule\n\\end{tabular}\n")
    P.write_tex("wx_gap", body)
    # ---- appendix table: every event whose settled value differs from the IEM copy of the final CLI
    lat = la.set_index("event_ticker") if len(late) else pd.DataFrame()
    lines = []
    for m_ in mm.itertuples():
        note = []
        if m_.event_ticker in lat.index:
            q_ = lat.loc[[m_.event_ticker]].iloc[0]
            note.append(f"TWC finalized {q_.final:.0f}; later NWS item {q_.reported:.0f}, after Kalshi settled")
        lag_d = (m_.settle.tz_convert("America/New_York").normalize().tz_localize(None) - m_.date).days
        if lag_d > 2:
            note.append(f"settled {lag_d} days after the event day")
        pay = "no" if m_.cli_in_yes else "yes"
        lines.append(f"{m_.event_ticker} & {m_.kind} & {m_.kalshi:.0f} & {m_.cli_val:.0f} & {m_.diff:+.0f} & {pay} & "
                     f"{'; '.join(note)} \\\\".replace("& -", "& $-$"))
    body = ("\\begin{tabular}{@{}llrrrcp{5.4cm}@{}}\n\\toprule\nEvent & Ladder & Settled & CLI & Diff. & Payoff & Note \\\\\n"
            "\\midrule\n" + "\n".join(lines) + "\n\\bottomrule\n\\end{tabular}\n")
    P.write_tex("wx_mismatches", body)
    P.record("wx_forensics_summary", [{
        "events": len(ev), "matched": len(x), "no_kalshi_value": int(ev.kalshi.isna().sum()),
        "mism_nws": int(tab.loc["NWS"].mism.sum()), "n_nws": int(tab.loc["NWS"].n.sum()),
        "mism_twc": int(tab.loc["TWC"].mism.sum()), "n_twc": int(tab.loc["TWC"].n.sum()),
        "twc_days": len(tw), "twc_src_cli": int((tw.src_high == "cli").sum()), "twc_frozen": int(tw.frozen.sum()),
        "late_rows": len(late), "late_rows_flagged": len(late_all), "late_days": late.groupby(["icao", "date"]).ngroups,
        "late_iem_eq_final": int(la.iem_eq_final.sum()), "late_iem_eq_late": int(la.iem_eq_late.sum()),
        "pay_n": len(xc), "pay_mism": int((~xc.cli_in_yes).sum()), "blank_n": int(ev.kalshi.isna().sum()),
        "blank_cli": len(blank), "blank_in_yes": int(blank.cli_in_yes.sum()),
        "early_close_high_n": int(pcr_.loc["high", "events"]), "early_close_high_set": int(pcr_.loc["high", "set_after"]),
        "early_close_low_n": int(pcr_.loc["low", "events"]), "early_close_low_set": int(pcr_.loc["low", "set_after"]),
        **{f"pf_{k}": v for k, v in pf.items()},
        "lag_nws_p50": lag.loc["NWS", .5], "lag_twc_p50": lag.loc["TWC", .5],
        "postclose_low_pooled": pc[pc.dst].low_after.mean(), "postclose_high_pooled": pc[pc.dst].high_after.mean()}])

    # ---- figure: (a) timeline quantiles; (b) CLI-vs-METAR gap distribution; (c) prelim-vs-final
    fig, ax = plt.subplots(1, 3, figsize=(P.TEXTWIDTH, 2.2), gridspec_kw={"width_ratios": [1.35, 1, 1]})
    a = ax[0]
    names = ["Preliminary CLI issued", "Full CLI issued", "TWC finalized", "Kalshi settled"]
    for i, nm in enumerate(names):
        v = tl[nm].dropna()
        lo, md, hi = v.quantile([.1, .5, .9])
        a.plot([lo, hi], [i, i], color=P.INK, lw=1.2)
        a.plot(md, i, "o", color=P.C1, ms=4.5, zorder=3)
    a.axvline(24, color=P.GREY, lw=0.6, ls="--")
    a.text(23.6, 2.0, "midnight ET\n(end of event day)", fontsize=6.5, color=P.GREY, ha="right", va="center")
    a.set_yticks(range(4))
    a.set_yticklabels(names)
    a.invert_yaxis()
    a.set_xlabel("Hours after midnight ET on event day")
    a.set_xticks([12, 18, 24, 30, 36])
    P.panel_label(a, "A")
    a = ax[1]
    pooled_hi = b.gap_hi.clip(-1, 4).value_counts(normalize=True).sort_index()
    pooled_lo = b.gap_lo.clip(-1, 4).value_counts(normalize=True).sort_index()
    w = 0.38
    a.bar(pooled_hi.index - w / 2, pooled_hi.values, width=w, color=P.C1, label="High: CLI $-$ METAR max")
    a.bar(pooled_lo.index + w / 2, pooled_lo.values, width=w, color=P.C2, hatch="////", edgecolor="white", lw=0,
          label="Low: METAR min $-$ CLI")
    a.set_xticks(range(-1, 5))
    a.set_xticklabels(["$\\leq$-1", "0", "1", "2", "3", "$\\geq$4"])
    a.set_xlabel("Gap (\\textdegree F)".replace("\\textdegree ", "°"))
    a.set_ylabel("Share of station-days")
    a.set_ylim(0, 0.72)
    a.legend(loc="upper right", fontsize=6.3, handlelength=1.2, frameon=False)
    P.panel_label(a, "B")
    a = ax[2]
    vh = pv.d_hi.clip(-2, 3).value_counts(normalize=True).sort_index()
    vl = pv.d_lo.clip(-3, 2).value_counts(normalize=True).sort_index()
    a.bar(vh.index - w / 2, vh.values, width=w, color=P.C1, label="High")
    a.bar(vl.index + w / 2, vl.values, width=w, color=P.C2, hatch="////", edgecolor="white", lw=0, label="Low")
    a.set_yscale("log")
    a.set_ylim(1e-3, 1.0)
    a.set_xticks([-3, -2, -1, 0, 1, 2, 3])
    a.set_xlabel("Final $-$ preliminary (°F)")
    a.set_ylabel("Share (log scale)")
    a.legend(loc="upper left", fontsize=6.3, ncol=1, frameon=False, handlelength=1.2)
    P.panel_label(a, "C")
    fig.tight_layout(w_pad=1.2)
    P.savefig(fig, "fig_wx_settlement")


if __name__ == "__main__":
    main()
