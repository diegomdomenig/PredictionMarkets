"""Section 5.1-5.2: close-time leakage (paired) and the calibration term structure.

Quote panel: hourly-candle mid at t = anchor - h (see common.quote_panel). Primary anchor: ex-ante scheduled end
A = expected_expiration_time - series settlement buffer. The period of a quote is defined by the quote (decision)
time t, not by close_time. Robustness: anchor E (no buffer), anchor close_time (leaky), spread <= 10c, original sample
only, approximate inverse-inclusion weights, dropping series whose buffer is dispersed.

Level measures (referee M4): YES premium at the mid, at the bid (conservative), for mid < / >= 50c, by event structure
(single market / threshold ladder / bracket / other multi-market), and the logistic intercept a.

Outputs
  data/cache/quotes_A.parquet, quotes_close.parquet           quote panels (git-ignored)
  data/cache/calib_*.csv                                        all calibration cells
  tables/tab_calib_pooled.tex, tab_calib_period.tex, tab_leak_paired.tex, tab_level.tex, tab_calib_cat.tex,
         tab_calib_robust.tex, tab_oos.tex, num_calib.tex
  figures/fig_leakage.pdf, fig_term_structure.pdf, fig_reliability.pdf, fig_calib_heatmap.pdf

    .venv/Scripts/python papers/makers-horizon/code/s2_calibration.py [--reps 500]
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from common import (CACHE, CATS, CATSHORT, HLAB, INTEREST_START, PALETTE, TAB, calib, event_index,
                    inclusion_weights, load_sample, logit_fit, quote_panel, save_numbers, savefig, style)

HB = {"$\\le$6h": ["1h", "6h"], "1--3d": ["1d", "3d"], "1w--1m": ["1w", "2w", "1m"], "3--12m": ["3m", "6m", "12m"]}
HBMAP = {h: k for k, v in HB.items() for h in v}


def cells(q, keys, reps, rng, min_ev=15, w=None):
    rows = []
    for k, g in q.groupby(keys, observed=True):
        k = k if isinstance(k, tuple) else (k,)
        if g.event_ticker.nunique() < min_ev:
            continue
        ww = None if w is None else w[g.index]
        rows.append(dict(**dict(zip(keys, map(str, k))), **calib(g, reps, rng, ww)))
    return pd.DataFrame(rows)


def _stats(m, y):
    m = np.clip(m, 0.01, 0.99)
    a, b = logit_fit(np.log(m / (1 - m)), y)
    return a, b, np.mean(m - y)


def period_diff(q, reps, rng, min_ev=10):
    """Per horizon: slope and premium in each period (by quote time) and the 2026 - 2024-25 difference, with a joint
    event bootstrap (events resampled once, both periods recomputed)."""
    rows = []
    for h, g in q.groupby("h", observed=True):
        g = g.reset_index(drop=True)
        n = g.groupby("split").event_ticker.nunique()
        if n.get("train", 0) < min_ev or n.get("test", 0) < min_ev:
            continue
        idx = event_index(g.event_ticker.values)
        m, y, sp = g.mid.values, g.yes.values.astype(float), (g.split == "test").values
        def stat(ii):
            s0, s1 = ii[~sp[ii]], ii[sp[ii]]
            a0, b0, p0 = _stats(m[s0], y[s0])
            a1, b1, p1 = _stats(m[s1], y[s1])
            return [b0, b1, b1 - b0, p0, p1, p1 - p0]
        pt = stat(np.arange(len(g)))
        bs = np.array([stat(np.concatenate([idx[i] for i in rng.integers(0, len(idx), len(idx))])) for _ in range(reps)])
        bs = bs[np.isfinite(bs).all(1) & (np.abs(bs[:, :3]) < 50).all(1)]
        lo, hi = np.quantile(bs, .025, axis=0), np.quantile(bs, .975, axis=0)
        names = ["b0", "b1", "db", "p0", "p1", "dp"]
        r = dict(h=str(h), ev0=int(n["train"]), ev1=int(n["test"]))
        for j, nm in enumerate(names):
            r[nm], r[nm + "_lo"], r[nm + "_hi"] = pt[j], lo[j], hi[j]
        r["p_dp"] = 2 * min(np.mean(bs[:, 5] <= 0), np.mean(bs[:, 5] >= 0))
        rows.append(r)
    return pd.DataFrame(rows)


def paired_leak(qa, qc, reps, rng, cats=None):
    """Same (market, horizon) pairs quoted under both anchors: difference close-anchor minus A-anchor in slope and
    premium, paired event bootstrap."""
    a = qa[["ticker", "h", "event_ticker", "cat", "mid", "yes"]]
    c = qc[["ticker", "h", "mid"]].rename(columns={"mid": "mid_c"})
    x = a.merge(c, on=["ticker", "h"])
    if cats is not None:
        x = x[x.cat.isin(cats)]
    rows = []
    for h in HLAB[:7]:
        g = x[x.h.astype(str) == h].reset_index(drop=True)
        if g.event_ticker.nunique() < 15:
            continue
        idx = event_index(g.event_ticker.values)
        ma, mc, y = g.mid.values, g.mid_c.values, g.yes.values.astype(float)
        def stat(ii):
            _, ba, pa = _stats(ma[ii], y[ii])
            _, bc, pc = _stats(mc[ii], y[ii])
            return [ba, bc, bc - ba, pa, pc, pc - pa]
        pt = stat(np.arange(len(g)))
        bs = np.array([stat(np.concatenate([idx[i] for i in rng.integers(0, len(idx), len(idx))])) for _ in range(reps)])
        bs = bs[np.isfinite(bs).all(1) & (np.abs(bs[:, :3]) < 50).all(1)]
        lo, hi = np.quantile(bs, .025, axis=0), np.quantile(bs, .975, axis=0)
        r = dict(h=h, events=g.event_ticker.nunique(), n=len(g))
        for j, nm in enumerate(["bA", "bC", "db", "pA", "pC", "dp"]):
            r[nm], r[nm + "_lo"], r[nm + "_hi"] = pt[j], lo[j], hi[j]
        rows.append(r)
    return pd.DataFrame(rows)


def joint_leak(qa, qc, reps, rng, cats=None):
    """Full panels under both anchors (not restricted to common markets): the leak works through WHICH markets and
    quotes enter at horizon h. Joint event bootstrap: events resampled once, both panels recomputed."""
    if cats is not None:
        qa, qc = qa[qa.cat.isin(cats)], qc[qc.cat.isin(cats)]
    rows = []
    for h in HLAB[:7]:
        ga = qa[qa.h.astype(str) == h].reset_index(drop=True)
        gc = qc[qc.h.astype(str) == h].reset_index(drop=True)
        if ga.event_ticker.nunique() < 15 or gc.event_ticker.nunique() < 15:
            continue
        evs = pd.Index(sorted(set(ga.event_ticker) | set(gc.event_ticker)))
        ca, cc = evs.get_indexer(ga.event_ticker), evs.get_indexer(gc.event_ticker)
        oa, oc = np.argsort(ca, kind="stable"), np.argsort(cc, kind="stable")
        ba = np.searchsorted(ca[oa], np.arange(len(evs) + 1))
        bc = np.searchsorted(cc[oc], np.arange(len(evs) + 1))
        ma, ya, mc, yc = ga.mid.values, ga.yes.values.astype(float), gc.mid.values, gc.yes.values.astype(float)
        def stat(k):
            ii = np.concatenate([oa[ba[i]:ba[i + 1]] for i in k])
            jj = np.concatenate([oc[bc[i]:bc[i + 1]] for i in k])
            _, bA, pA = _stats(ma[ii], ya[ii])
            _, bC, pC = _stats(mc[jj], yc[jj])
            return [bA, bC, bC - bA, pA, pC, pC - pA]
        pt = stat(np.arange(len(evs)))
        bs = np.array([stat(rng.integers(0, len(evs), len(evs))) for _ in range(reps)])
        bs = bs[np.isfinite(bs).all(1) & (np.abs(bs[:, :3]) < 50).all(1)]
        lo, hi = np.quantile(bs, .025, axis=0), np.quantile(bs, .975, axis=0)
        onlyc = ~gc.ticker.isin(set(ga.ticker))
        r = dict(h=h, evA=ga.event_ticker.nunique(), evC=gc.event_ticker.nunique(), nA=len(ga), nC=len(gc),
                 only_c=onlyc.mean(), only_c_yes=gc[onlyc].yes.mean() if onlyc.any() else np.nan)
        for j, nm in enumerate(["bA", "bC", "db", "pA", "pC", "dp"]):
            r[nm], r[nm + "_lo"], r[nm + "_hi"] = pt[j], lo[j], hi[j]
        rows.append(r)
    return pd.DataFrame(rows)


def reliability(q, h_list, rng, reps=300):
    """Binned reliability: mean outcome by mid bins, event-bootstrap CI."""
    bins = [0, .05, .15, .3, .5, .7, .85, .95, 1]
    out = []
    for name, hs in h_list.items():
        g = q[q.h.isin(hs)].reset_index(drop=True)
        g["bin"] = pd.cut(g.mid, bins, labels=False, include_lowest=True)
        idx = event_index(g.event_ticker.values)
        y, b, m = g.yes.values.astype(float), g.bin.values, g.mid.values
        nb = len(bins) - 1
        def stat(ii):
            sy = np.bincount(b[ii], weights=y[ii], minlength=nb)
            sm = np.bincount(b[ii], weights=m[ii], minlength=nb)
            n = np.bincount(b[ii], minlength=nb)
            with np.errstate(invalid="ignore", divide="ignore"):
                return sy / n, sm / n, n
        fy, fm, n = stat(np.arange(len(g)))
        bs = np.array([stat(np.concatenate([idx[i] for i in rng.integers(0, len(idx), len(idx))]))[0] for _ in range(reps)])
        lo, hi = np.nanquantile(bs, .025, axis=0), np.nanquantile(bs, .975, axis=0)
        for j in range(nb):
            out.append(dict(hb=name, bin=j, mid=fm[j], freq=fy[j], lo=lo[j], hi=hi[j], n=n[j]))
    return pd.DataFrame(out)


def oos(q):
    """Pre-registered benchmark: recalibration fitted on 2024-25 quotes (by horizon bin), scored on 2026 quotes."""
    rows = []
    for hb, hs in HB.items():
        g = q[q.h.astype(str).isin(hs)]
        tr, te = g[g.split == "train"], g[g.split == "test"]
        if tr.event_ticker.nunique() < 15 or te.event_ticker.nunique() < 15:
            continue
        mt, mtt = tr.mid.clip(0.01, 0.99).values, te.mid.clip(0.01, 0.99).values
        a, b = logit_fit(np.log(mt / (1 - mt)), tr.yes.values.astype(float))
        pr = 1 / (1 + np.exp(-(a + b * np.log(mtt / (1 - mtt)))))
        y = te.yes.values.astype(float)
        ll = lambda p: -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))  # noqa: E731
        rows.append(dict(hb=hb, n=len(te), events=te.event_ticker.nunique(), a=a, b=b,
                         brier_raw=np.mean((mtt - y) ** 2), brier_rec=np.mean((pr - y) ** 2),
                         ll_raw=ll(mtt), ll_rec=ll(pr)))
    return pd.DataFrame(rows)


def ci(v, lo, hi, d=1, scale=100, sign=True):
    f = f"{{:{'+' if sign else ''}.{d}f}}"
    return f"{f.format(scale * v)} [{f.format(scale * lo)}, {f.format(scale * hi)}]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=500)
    args = ap.parse_args()
    rng = np.random.default_rng(11)
    s = load_sample()
    qa = quote_panel("A", s)
    qc = quote_panel("close", s)
    qe = quote_panel("E", s)
    qa.to_parquet(CACHE / "quotes_A.parquet")
    qc.to_parquet(CACHE / "quotes_close.parquet")
    print(f"quotes A: {len(qa):,} rows, {qa.ticker.nunique():,} markets, {qa.event_ticker.nunique():,} events")
    qa["hb"] = qa.h.astype(str).map(HBMAP)

    pooled = cells(qa, ["h"], args.reps, rng)
    split = cells(qa, ["h", "split"], args.reps, rng)
    pdiff = period_diff(qa, args.reps, rng)
    close = cells(qc, ["h"], args.reps, rng)
    eanc = cells(qe, ["h"], args.reps, rng)
    tight = cells(qa[qa.spread <= 0.10], ["h"], args.reps, rng)
    main_only = cells(qa[qa.stratum == "main"], ["h"], args.reps, rng)
    disp = set(pd.read_csv(CACHE / "dispersed_series.csv").series)
    nodisp = cells(qa[~qa.series.isin(disp)], ["h"], args.reps, rng)
    w = inclusion_weights(qa)
    dw = cells(qa, ["h"], args.reps, rng, w=w)
    cat = cells(qa, ["cat", "hb"], max(200, args.reps // 2), rng)
    cat_h = cells(qa, ["cat", "h"], 200, rng)
    for name, d in dict(pooled=pooled, split=split, pdiff=pdiff, close=close, E=eanc, tight=tight, main=main_only,
                        nodisp=nodisp, dw=dw, cat=cat, cat_h=cat_h).items():
        d.to_csv(CACHE / f"calib_{name}.csv", index=False)

    # ---------------- leakage, paired
    ec0 = pd.read_csv(CACHE / "earlyclose.csv")
    ec0 = ec0[ec0.cat != "All"]
    LEAKY = list(ec0[(ec0.early_yes - ec0.early_no) > 0.10].cat)
    NONLEAKY = [c for c in CATS if c not in LEAKY]
    pl = paired_leak(qa, qc, args.reps, rng, LEAKY)
    pn = paired_leak(qa, qc, args.reps, rng, NONLEAKY)
    pp = paired_leak(qa, qc, args.reps, rng)
    jl = joint_leak(qa, qc, args.reps, rng, LEAKY)
    jn = joint_leak(qa, qc, args.reps, rng, NONLEAKY)
    jp = joint_leak(qa, qc, args.reps, rng)
    for nm, d in (("leaky", pl), ("nonleaky", pn), ("all", pp), ("jleaky", jl), ("jnonleaky", jn), ("jall", jp)):
        d.to_csv(CACHE / f"leak_paired_{nm}.csv", index=False)

    # ---------------- level measures by horizon bin
    lv = []
    variants = {
        "Mid (primary)": (qa, "mid"),
        "Bid (conservative)": (qa, "bid"),
        "Mid, spread $\\le$ 5\\textcent": (qa[qa.spread <= 0.05], "mid"),
        "Mid $<$ 50\\textcent": (qa[qa.mid < 0.5], "mid"),
        "Mid $\\ge$ 50\\textcent": (qa[qa.mid >= 0.5], "mid"),
        "Single-market events": (qa[qa.etype == "single"], "mid"),
        "Threshold ladders": (qa[qa.etype == "ladder"], "mid"),
        "Brackets": (qa[qa.etype == "bracket"], "mid"),
        "Other multi-market events": (qa[qa.etype == "multi"], "mid"),
    }
    for lab, (d, col) in variants.items():
        for hb in HB:
            g = d[d.hb == hb]
            if g.event_ticker.nunique() < 15:
                continue
            r = calib(g.assign(mid=g[col]), max(200, args.reps // 2), rng)
            lv.append(dict(variant=lab, hb=hb, **r))
    lv = pd.DataFrame(lv)
    lv.to_csv(CACHE / "calib_level.csv", index=False)
    rel = reliability(qa, {"1h–6h": ["1h", "6h"], "1d–3d": ["1d", "3d"], "1w–1m": ["1w", "2w", "1m"],
                           "3m–12m": ["3m", "6m", "12m"]}, rng)
    rel.to_csv(CACHE / "reliability.csv", index=False)
    ob = oos(qa)
    ob.to_csv(CACHE / "calib_oos.csv", index=False)

    # carry: 2024-25 long-horizon quotes before vs after interest on positions; composition checks (3m)
    long_tr = qa[(qa.hb == "3--12m") & (qa.split == "train")]
    pre = long_tr[long_tr.t < INTEREST_START.timestamp()]
    post = long_tr[long_tr.t >= INTEREST_START.timestamp()]
    cpre, cpost = calib(pre, args.reps, rng), calib(post, args.reps, rng)
    q3 = qa[qa.h.astype(str) == "3m"]
    both = [c for c in CATS if all(q3[(q3.cat == c) & (q3.split == sp)].event_ticker.nunique() >= 3 for sp in ("train", "test"))]
    comp = {}
    for nm, d in (("noecon", q3[q3.cat != "Economics"]), ("both", q3[q3.cat.isin(both)])):
        for sp in ("train", "test"):
            comp[(nm, sp)] = calib(d[d.split == sp], args.reps, rng)

    # ------------------------------------------------------------------ tables
    P = pooled.set_index("h").loc[HLAB]
    lines = []
    for h, r in P.iterrows():
        lines.append(f"{h} & {int(r.events):,} & {int(r.n):,} & {r.b:.2f} & [{r.b_lo:.2f}, {r.b_hi:.2f}] & "
                     f"{r.a:+.2f} & [{r.a_lo:+.2f}, {r.a_hi:+.2f}] & {100 * r.prem:+.1f} & "
                     f"[{100 * r.prem_lo:+.1f}, {100 * r.prem_hi:+.1f}] \\\\")
    (TAB / "tab_calib_pooled.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    D = pdiff.set_index("h")
    lines = []
    for h in HLAB:
        if h not in D.index:
            continue
        r = D.loc[h]
        lines.append(f"{h} & {int(r.ev0)} / {int(r.ev1)} & {ci(r.b0, r.b0_lo, r.b0_hi, 2, 1, False)} & "
                     f"{ci(r.b1, r.b1_lo, r.b1_hi, 2, 1, False)} & {ci(r.db, r.db_lo, r.db_hi, 2, 1)} & "
                     f"{ci(r.p0, r.p0_lo, r.p0_hi)} & {ci(r.p1, r.p1_lo, r.p1_hi)} & {ci(r.dp, r.dp_lo, r.dp_hi)} \\\\")
    (TAB / "tab_calib_period.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    lines = []
    PL, PN, PP = pl.set_index("h"), pn.set_index("h"), pp.set_index("h")
    JL, JN, JP = jl.set_index("h"), jn.set_index("h"), jp.set_index("h")
    for h in HLAB[:7]:
        if h not in JL.index:
            continue
        a_, b_, c_, pa_ = JL.loc[h], JN.loc[h], JP.loc[h], PL.loc[h]
        lines.append(f"{h} & {int(a_.evA)} / {int(a_.evC)} & {100 * a_.only_c:.0f} & {100 * a_.pA:+.1f} & {100 * a_.pC:+.1f} & "
                     f"{ci(a_.dp, a_.dp_lo, a_.dp_hi)} & {ci(pa_.dp, pa_.dp_lo, pa_.dp_hi)} & "
                     f"{ci(b_.dp, b_.dp_lo, b_.dp_hi)} & {ci(c_.db, c_.db_lo, c_.db_hi, 2, 1)} \\\\")
    (TAB / "tab_leak_paired.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    L = lv.set_index(["variant", "hb"])
    lines = []
    for lab in variants:
        cellsx = []
        for hb in HB:
            if (lab, hb) in L.index:
                r = L.loc[(lab, hb)]
                cellsx.append(f"{ci(r.prem, r.prem_lo, r.prem_hi)} ({int(r.events)})")
            else:
                cellsx.append("--")
        lines.append(f"{lab} & " + " & ".join(cellsx) + " \\\\")
    lines.append("\\midrule")
    cellsx = []
    for hb in HB:
        r = L.loc[("Mid (primary)", hb)]
        cellsx.append(f"{ci(r.a, r.a_lo, r.a_hi, 2, 1)}")
    lines.append("Intercept $a$ (mid) & " + " & ".join(cellsx) + " \\\\")
    (TAB / "tab_level.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    C = cat.set_index(["cat", "hb"])
    lines = []
    for c in CATS:
        cellsx = []
        for hb in HB:
            if (c, hb) in C.index:
                r = C.loc[(c, hb)]
                star = "$^\\dagger$" if (not (r.b_lo <= 1 <= r.b_hi)) and r.fail < 0.05 else ""
                bb = f"{r.b:.2f}" if r.b < 3 else "$>$3"
                if r.fail >= 0.05:
                    bb += "$^\\ddagger$"
                cellsx.append(f"{bb}{star} & {100 * r.prem:+.1f} & {int(r.events)}")
            else:
                cellsx.append("-- & -- & --")
        lines.append(f"{CATSHORT[c]} & " + " & ".join(cellsx) + " \\\\")
    (TAB / "tab_calib_cat.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    R = {k: d.set_index("h") for k, d in dict(primary=pooled, E=eanc, tight=tight, main=main_only, nodisp=nodisp,
                                              dw=dw, close=close).items()}
    labels = dict(primary="Primary: scheduled end $A$", E="Anchor $E$ (no buffer)", tight="Spread $\\le$ 10\\textcent",
                  main="Original sample only", nodisp="Drop series with dispersed buffer",
                  dw="Approx.\\ inverse-inclusion weights", close="Anchor close\\_time (leaky)")
    lines = []
    for k, lab in labels.items():
        lines.append(f"{lab} & " + " & ".join(f"{R[k].loc[h].b:.2f}" if h in R[k].index else "--" for h in HLAB) + " \\\\")
    lines.append("\\midrule")
    lines.append("\\multicolumn{11}{l}{\\emph{Panel B: YES premium (points)}} \\\\")
    for k, lab in labels.items():
        lines.append(f"{lab} & " + " & ".join(f"{100 * R[k].loc[h].prem:+.1f}" if h in R[k].index else "--" for h in HLAB) + " \\\\")
    (TAB / "tab_calib_robust.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    lines = []
    for r in ob.itertuples():
        lines.append(f"{r.hb} & {r.n:,} & {r.events:,} & {r.b:.2f} & {r.brier_raw:.4f} & {r.brier_rec:.4f} & "
                     f"{r.ll_raw:.4f} & {r.ll_rec:.4f} \\\\")
    (TAB / "tab_oos.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # multiple testing summary for category cells (cells with >= 5% failed bootstrap fits are not counted)
    ok = cat.fail < 0.05
    sig = ((cat.b_lo > 1) | (cat.b_hi < 1)) & ok
    SP = split.set_index(["h", "split"])
    nums = dict(
        nQuoteRows=f"{len(qa):,}", nQuoteMarkets=f"{qa.ticker.nunique():,}", nQuoteEvents=f"{qa.event_ticker.nunique():,}",
        nCatCells=str(len(cat)), nCatCellsSig=str(int(sig.sum())), nCatCellsAbove=str(int(((cat.b_lo > 1) & ok).sum())),
        nCatCellsBelow=str(int(((cat.b_hi < 1) & ok).sum())), nCatCellsFail=str(int((~ok).sum())),
        bOneH=f"{P.loc['1h'].b:.2f}", bOneHclose=f"{close.set_index('h').loc['1h'].b:.2f}",
        bOneW=f"{P.loc['1w'].b:.2f}", bOneWlo=f"{P.loc['1w'].b_lo:.2f}", bOneWhi=f"{P.loc['1w'].b_hi:.2f}",
        bTwoW=f"{P.loc['2w'].b:.2f}", bOneM=f"{P.loc['1m'].b:.2f}", bThreeM=f"{P.loc['3m'].b:.2f}",
        bSixM=f"{P.loc['6m'].b:.2f}", bTwelveM=f"{P.loc['12m'].b:.2f}",
        premOneH=f"{100 * P.loc['1h'].prem:.1f}", premOneD=f"{100 * P.loc['1d'].prem:.1f}",
        premOneW=f"{100 * P.loc['1w'].prem:.1f}", premOneM=f"{100 * P.loc['1m'].prem:.1f}",
        premThreeM=f"{100 * P.loc['3m'].prem:.1f}", premThreeMlo=f"{100 * P.loc['3m'].prem_lo:.1f}",
        premThreeMhi=f"{100 * P.loc['3m'].prem_hi:.1f}", premSixM=f"{100 * P.loc['6m'].prem:.1f}",
        premTwelveM=f"{100 * P.loc['12m'].prem:.1f}",
        premMin=f"{100 * P.prem.iloc[:9].min():.1f}", premMax=f"{100 * P.prem.iloc[:9].max():.1f}",
        nPremSig=str(int((P.prem_lo > 0).sum())),
        meanMid=f"{100 * qa.mid.mean():.0f}", shareCheap=f"{100 * (qa.mid < 0.5).mean():.0f}",
        shareSingle=f"{100 * (qa.etype == 'single').mean():.0f}", shareLadder=f"{100 * (qa.etype == 'ladder').mean():.0f}",
        shareBracket=f"{100 * (qa.etype == 'bracket').mean():.0f}", shareMulti=f"{100 * (qa.etype == 'multi').mean():.0f}",
        nNoDispSeries=f"{len(disp):,}",
        premPreInterest=ci(cpre["prem"], cpre["prem_lo"], cpre["prem_hi"]), nPreInterest=f"{cpre['events']}",
        premPostInterest=ci(cpost["prem"], cpost["prem_lo"], cpost["prem_hi"]), nPostInterest=f"{cpost['events']}",
        sharePreInterest=f"{100 * len(pre) / max(len(long_tr), 1):.0f}",
    )
    for (nm, sp), r in comp.items():
        key = {"noecon": "NoEcon", "both": "BothCats"}[nm] + {"train": "Early", "test": "Late"}[sp]
        nums[f"premThreeM{key}"] = ci(r["prem"], r["prem_lo"], r["prem_hi"])
    nums["nBothCats"] = str(len(both))
    for h, key in (("1h", "OneH"), ("1d", "OneD"), ("3d", "ThreeD"), ("1w", "OneW"), ("2w", "TwoW"), ("1m", "OneM"),
                   ("3m", "ThreeM"), ("6m", "SixM"), ("12m", "TwelveM")):
        if h in D.index:
            r = D.loc[h]
            nums[f"pEarly{key}"] = ci(r.p0, r.p0_lo, r.p0_hi)
            nums[f"pLate{key}"] = ci(r.p1, r.p1_lo, r.p1_hi)
            nums[f"pDiff{key}"] = ci(r.dp, r.dp_lo, r.dp_hi)
            nums[f"bEarly{key}"] = ci(r.b0, r.b0_lo, r.b0_hi, 2, 1, False)
            nums[f"bLate{key}"] = ci(r.b1, r.b1_lo, r.b1_hi, 2, 1, False)
    nums["nEarlyPremSig"] = str(int((D.p0_lo > 0).sum()))
    nums["nLatePremSig"] = str(int((D.p1_lo > 0).sum()))
    nums["nDiffPremSig"] = str(int(((D.dp_lo > 0) | (D.dp_hi < 0)).sum()))
    nums["nDiffSlopeSig"] = str(int(((D.db_lo > 0) | (D.db_hi < 0)).sum()))
    nums["nPeriodH"] = str(len(D))
    nums["earlyPremSigList"] = ", ".join(D.index[D.p0_lo > 0])
    for h, key in (("1h", "OneH"), ("1d", "OneD"), ("1w", "OneW"), ("2w", "TwoW"), ("1m", "OneM")):
        if h in JL.index:
            r = JL.loc[h]
            nums[f"jOnlyC{key}"] = f"{100 * r.only_c:.0f}"
            nums[f"jOnlyCYes{key}"] = f"{100 * r.only_c_yes:.0f}"
    for nm, d in (("Leak", PL), ("NonLeak", PN), ("All", PP), ("JLeak", JL), ("JNonLeak", JN), ("JAll", JP)):
        for h, key in (("1h", "OneH"), ("6h", "SixH"), ("1d", "OneD"), ("1w", "OneW")):
            if h in d.index:
                r = d.loc[h]
                nums[f"dp{nm}{key}"] = ci(r.dp, r.dp_lo, r.dp_hi)
                nums[f"db{nm}{key}"] = ci(r.db, r.db_lo, r.db_hi, 2, 1)
                nums[f"pA{nm}{key}"] = f"{100 * r.pA:+.1f}"
                nums[f"pC{nm}{key}"] = f"{100 * r.pC:+.1f}"
                nums[f"bA{nm}{key}"] = f"{r.bA:.2f}"
                nums[f"bC{nm}{key}"] = f"{r.bC:.2f}"
    nums["leakyCats"] = ", ".join(CATSHORT[c] for c in LEAKY)
    for lab, key in (("Mid (primary)", "Mid"), ("Bid (conservative)", "Bid"), ("Mid $<$ 50\\textcent", "Cheap"),
                     ("Mid $\\ge$ 50\\textcent", "Dear"), ("Single-market events", "Single"), ("Brackets", "Bracket"),
                     ("Threshold ladders", "Ladder"), ("Other multi-market events", "Multi")):
        for hb, hk in (("$\\le$6h", "Short"), ("1--3d", "Days"), ("1w--1m", "Weeks"), ("3--12m", "Months")):
            if (lab, hb) in L.index:
                r = L.loc[(lab, hb)]
                nums[f"lv{key}{hk}"] = ci(r.prem, r.prem_lo, r.prem_hi)
    for hb, hk in (("$\\le$6h", "Short"), ("1--3d", "Days"), ("1w--1m", "Weeks"), ("3--12m", "Months")):
        r = L.loc[("Mid (primary)", hb)]
        nums[f"intercept{hk}"] = ci(r.a, r.a_lo, r.a_hi, 2, 1)
    tr = R["primary"]
    nums["bRobMin"] = f"{min(R[k].loc[h].b for k in ('E', 'tight', 'main', 'nodisp', 'dw') for h in ('1w', '2w', '1m')):.2f}"
    nums["bRobMax"] = f"{max(R[k].loc[h].b for k in ('E', 'tight', 'main', 'nodisp', 'dw') for h in ('1w', '2w', '1m')):.2f}"
    nums["oosBrierGain"] = f"{100 * (1 - ob.brier_rec / ob.brier_raw).max():.1f}"
    nums["oosBrierLoss"] = f"{100 * (1 - ob.brier_rec / ob.brier_raw).min():.1f}"
    nums["oosNBetter"] = str(int((ob.brier_rec < ob.brier_raw).sum()))
    nums["oosN"] = str(len(ob))
    save_numbers(nums, "calib")

    # ------------------------------------------------------------------ figures
    import matplotlib.pyplot as plt
    style()
    x = np.arange(len(HLAB))
    ec = pd.read_csv(CACHE / "earlyclose.csv")
    ec = ec[ec.cat != "All"].sort_values("early_yes")
    fig, ax = plt.subplots(1, 3, figsize=(6.5, 2.75), gridspec_kw=dict(width_ratios=[1.05, 1, 1]))
    yy = np.arange(len(ec))
    ax[0].hlines(yy, ec.early_no * 100, ec.early_yes * 100, color="0.75", lw=0.8)
    ax[0].plot(ec.early_yes * 100, yy, "o", color=PALETTE[1], label="Resolved YES")
    ax[0].plot(ec.early_no * 100, yy, "s", mfc="white", color=PALETTE[0], label="Resolved NO")
    ax[0].set_yticks(yy, [CATSHORT[c] for c in ec.cat])
    ax[0].set_xlabel("Closed early (% of markets)")
    ax[0].legend(loc="lower right", handletextpad=0.2)
    ax[0].set_title("(a) Early close", loc="left")
    LH = HLAB[:7]
    xl = np.arange(len(LH))
    d = JL.reindex(LH)
    for col, lab, colr, mk, ls, off in (("A", "Anchor $A$ (scheduled)", PALETTE[0], "o", "-", -0.08),
                                         ("C", "Anchor close_time", PALETTE[1], "s", "--", 0.08)):
        v, lo, hi = d[f"b{col}"], d[f"b{col}_lo"], d[f"b{col}_hi"]
        ax[1].errorbar(xl + off, v, yerr=[v - lo, hi - v], fmt=mk + ls, color=colr, mfc="white" if mk == "s" else colr,
                       lw=0.9, elinewidth=0.6, label=lab)
        v, lo, hi = 100 * d[f"p{col}"], 100 * d[f"p{col}_lo"], 100 * d[f"p{col}_hi"]
        ax[2].errorbar(xl + off, v, yerr=[v - lo, hi - v], fmt=mk + ls, color=colr, mfc="white" if mk == "s" else colr,
                       lw=0.9, elinewidth=0.6, label=lab)
    ax[1].axhline(1, color="0.5", lw=0.5, ls=":")
    ax[2].axhline(0, color="0.5", lw=0.5, ls=":")
    for a_ in ax[1:]:
        a_.set_xticks(xl, LH)
        a_.set_xlabel("Horizon before end")
    ax[1].set_ylabel("Calibration slope $b$")
    ax[2].set_ylabel("YES premium (pts)")
    h_, l_ = ax[2].get_legend_handles_labels()
    fig.legend(h_, l_, loc="lower center", ncol=2, bbox_to_anchor=(0.62, 0.0), handletextpad=0.3)
    ax[1].set_title("(b) Slope, leaky cats.", loc="left")
    ax[2].set_title("(c) Premium, leaky cats.", loc="left")
    fig.tight_layout(w_pad=0.8, rect=(0, 0.09, 1, 1))
    savefig(fig, "fig_leakage")

    fig, ax = plt.subplots(1, 2, figsize=(6.5, 2.9))
    Sx = split.set_index(["split", "h"])
    for j, (sp, lab, col, mk) in enumerate((("all", "Pooled", "black", "o"), ("train", "2024–25", PALETTE[0], "s"),
                                            ("test", "2026", PALETTE[1], "^"))):
        d = pooled.set_index("h").reindex(HLAB) if sp == "all" else Sx.loc[sp].reindex(HLAB)
        off = (j - 1) * 0.12
        lo, hi = d.b_lo.clip(0.55, 1.95), d.b_hi.clip(0.55, 1.95)
        ax[0].errorbar(x + off, d.b, yerr=[d.b - lo, hi - d.b], fmt=mk + "-", color=col, label=lab,
                       mfc=col if sp == "all" else "white", lw=0.9 if sp == "all" else 0.6, elinewidth=0.5)
        for xi, (bh, bl) in enumerate(zip(d.b_hi, d.b_lo)):
            if np.isfinite(bh) and bh > 1.95:
                ax[0].annotate("", xy=(xi + off, 2.0), xytext=(xi + off, 1.9),
                               arrowprops=dict(arrowstyle="->", color=col, lw=0.5))
            if np.isfinite(bl) and bl < 0.55:
                ax[0].annotate("", xy=(xi + off, 0.5), xytext=(xi + off, 0.6),
                               arrowprops=dict(arrowstyle="->", color=col, lw=0.5))
        ax[1].errorbar(x + off, 100 * d.prem, yerr=[100 * (d.prem - d.prem_lo), 100 * (d.prem_hi - d.prem)],
                       fmt=mk + "-", color=col, label=lab, mfc=col if sp == "all" else "white",
                       lw=0.9 if sp == "all" else 0.6, elinewidth=0.5)
    ax[0].set_ylim(0.5, 2.0)
    ax[0].axhline(1, color="0.5", lw=0.5, ls=":")
    ax[1].axhline(0, color="0.5", lw=0.5, ls=":")
    for a_ in ax:
        a_.set_xticks(x, HLAB)
        a_.set_xlabel("Horizon before scheduled end")
    ax[0].set_ylabel("Calibration slope $b$")
    ax[1].set_ylabel("YES premium (pts)")
    ax[0].set_title("(a) Slope ($b>1$: too compressed)", loc="left")
    ax[1].set_title("(b) Level: mean mid minus outcome", loc="left")
    h_, l_ = ax[0].get_legend_handles_labels()
    fig.legend(h_, l_, loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.0))
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    savefig(fig, "fig_term_structure")

    fig, axs = plt.subplots(1, 4, figsize=(6.5, 1.9), sharey=True)
    for a_, (hb, g) in zip(axs, rel.groupby("hb", sort=False)):
        g = g[g.n >= 20]
        a_.plot([0, 1], [0, 1], color="0.6", lw=0.5, ls=":")
        a_.errorbar(g.mid, g.freq, yerr=[g.freq - g.lo, g.hi - g.freq], fmt="o-", color=PALETTE[0], lw=0.8,
                    elinewidth=0.5, ms=2.8)
        a_.set_title(hb, loc="left")
        a_.set_xlabel("Mid price")
        a_.set_xlim(0, 1)
        a_.set_ylim(-0.02, 1.02)
        a_.set_aspect("equal")
    axs[0].set_ylabel("Share resolved YES")
    fig.tight_layout(w_pad=0.6)
    savefig(fig, "fig_reliability")

    HL2 = [h for h in HLAB if h in set(cat_h.h)]
    M = cat_h.pivot(index="cat", columns="h", values="b").reindex(index=CATS, columns=HL2)
    cat_h["sig"] = ((cat_h.b_lo > 1) | (cat_h.b_hi < 1)) & (cat_h.fail < 0.05)
    SIG = cat_h.pivot(index="cat", columns="h", values="sig").reindex(index=CATS, columns=HL2)
    FAIL = cat_h.pivot(index="cat", columns="h", values="fail").reindex(index=CATS, columns=HL2)
    fig, ax = plt.subplots(figsize=(6.5, 3.3))
    Lg = np.log2(M.clip(0.25, 4).astype(float))
    im = ax.imshow(Lg, cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            v = M.iloc[i, j]
            if np.isfinite(v):
                bold = bool(SIG.iloc[i, j]) if pd.notna(SIG.iloc[i, j]) else False
                sep = pd.notna(FAIL.iloc[i, j]) and FAIL.iloc[i, j] >= 0.05
                txt = (f"{v:.2f}" if v < 3 else ">3") + ("*" if bold else "") + ("‡" if sep else "")
                ax.text(j, i, txt, ha="center", va="center", fontsize=6.3,
                        color="white" if abs(np.log2(max(min(v, 4), 0.25))) > 0.6 else "black",
                        fontweight="bold" if bold else "normal")
    ax.set_xticks(range(len(HL2)), HL2)
    ax.set_yticks(range(len(CATS)), [CATSHORT[c] for c in CATS])
    ax.set_xlabel("Horizon before scheduled end")
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.01, ticks=[-1, -0.5, 0, 0.5, 1])
    cb.ax.set_yticklabels(["0.5", "0.71", "1", "1.41", "2"])
    cb.set_label("Slope $b$ (log scale)")
    for sp_ in ax.spines.values():
        sp_.set_visible(False)
    fig.tight_layout()
    savefig(fig, "fig_calib_heatmap")
    print(pooled.round(3).to_string())
    print(pdiff.round(3).to_string())
    print(pl.round(3).to_string()); print(pn.round(3).to_string()); print(pp.round(3).to_string())
    print(lv[["variant", "hb", "events", "prem", "prem_lo", "prem_hi", "a"]].round(3).to_string())
    print(ob.round(4).to_string())
    print(cat.round(3).to_string())
    print(nums)


if __name__ == "__main__":
    main()
