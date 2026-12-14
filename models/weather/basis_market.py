"""Cross-venue basis: Kalshi (CLI value) vs Polymarket (hourly-METAR max) daily highs at the SAME station.

    .venv/Scripts/python models/weather/basis_market.py

1. Joint law of K (Kalshi CLI high) and M (Polymarket-definition high) per station, fitted on 2025 obs
   (basis.py output): transition P(K - M = j).
2. Every hour from D-1 18:00 to D 16:00 local standard time, Polymarket bracket prices (normalised) -> pmf of M
   (uniform within each 2-degree bracket) -> implied Kalshi pmf -> "fair_from_poly" for each Kalshi bracket.
3. Compare with the Kalshi mid: log loss of (a) Kalshi mid, (b) fair_from_poly, (c) naive label-matching
   (Kalshi bracket priced at Polymarket's probability of M in the same range), and taker returns at the Kalshi
   touch when fair_from_poly differs by >= 5c + fee.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CLI_TZ, LST_OFFSET, WD, load_markets  # noqa: E402
from prices import boot_ci, load_candles, taker_fee  # noqa: E402

CITY = {"miami": ("KXHIGHMIA", "KMIA"), "austin": ("KXHIGHAUS", "KAUS"), "los-angeles": ("KXHIGHLAX", "KLAX"),
        "denver": ("KXHIGHDEN", "KDEN"), "atlanta": ("KXHIGHTATL", "KATL"), "houston": ("KXHIGHTHOU", "KHOU"),
        "seattle": ("KXHIGHTSEA", "KSEA"), "san-francisco": ("KXHIGHTSFO", "KSFO")}
TEMPS = np.arange(-30, 131)


def transition(icao: str):
    b = pd.read_parquet(WD / "basis_daily.parquet")
    b = b[(b.icao == icao) & (pd.to_datetime(b.date) < "2026-01-01")]
    if len(b) < 100:          # station without our ASOS history: pool the stations we have
        b = pd.read_parquet(WD / "basis_daily.parquet")
        b = b[pd.to_datetime(b.date) < "2026-01-01"]
    j = (b.high - b.M_hi).clip(-2, 4).astype(int)
    t = j.value_counts(normalize=True).reindex(range(-2, 5), fill_value=0.0)
    return t


def pmf_from_brackets(lo, hi, p):
    pm = np.zeros(len(TEMPS))
    for a, b, q in zip(lo, hi, p):
        a = max(a, TEMPS[0]) if a > -1e8 else b - 1
        b = min(b, TEMPS[-1]) if b < 1e8 else a + 1
        idx = (TEMPS >= a) & (TEMPS <= b)
        if idx.any():
            pm[idx] += q / idx.sum()
    return pm / pm.sum() if pm.sum() > 0 else pm


def main():
    pm = pd.read_parquet(WD / "polymarket" / "markets.parquet")
    pp = pd.read_parquet(WD / "polymarket" / "prices.parquet")
    pp = pp.sort_values("ts")
    pby = {t: g for t, g in pp.groupby("token")}
    rows = []
    for city, (series, icao) in CITY.items():
        km = load_markets([series])
        km = km[(km.date >= "2026-10-15") & km.y.notna()]
        if not len(km):
            continue
        try:
            kc = load_candles([series], subs=("candles1",))
        except ValueError:
            continue
        kc = kc[kc.ticker.isin(set(km.ticker))].sort_values("ts")
        kby = {t: g for t, g in kc.groupby("ticker")}
        T = transition(icao)
        off = LST_OFFSET[CLI_TZ[icao[1:]]]
        for D, g in pm[pm.city == city].groupby("date"):
            k = km[km.date == D]
            if not len(k):
                continue
            t0 = int((pd.Timestamp(D) - pd.Timedelta(hours=off)).tz_localize("UTC").timestamp())
            for h in range(-6, 17):
                t = t0 + 3600 * h
                pr = []
                for tok in g.token:
                    x = pby.get(tok)
                    if x is None:
                        pr.append(np.nan)
                        continue
                    i = np.searchsorted(x.ts.values, t, side="right") - 1
                    pr.append(x.price.values[i] if i >= 0 else np.nan)
                pr = np.array(pr)
                if np.isnan(pr).any() or pr.sum() < 0.5:
                    continue
                pr = pr / pr.sum()
                pM = pmf_from_brackets(g.lo.values, g.hi.values, pr)
                pK = np.convolve(pM, T.values)[2:2 + len(TEMPS)]       # shift: index j=-2..4
                pK = pK / pK.sum()
                for mk in k.itertuples(index=False):
                    c = kby.get(mk.ticker)
                    if c is None:
                        continue
                    i = np.searchsorted(c.ts.values, t, side="right") - 1
                    if i < 0:
                        continue
                    bid, ask = c.bid_c.values[i], c.ask_c.values[i]
                    if not (0 < bid and ask < 1 and ask - bid <= 0.2):
                        continue
                    inb = (TEMPS >= mk.lo) & (TEMPS <= mk.hi)
                    rows.append({"city": city, "date": D, "h": h, "event_ticker": mk.event_ticker, "ticker": mk.ticker,
                                 "bid": bid, "ask": ask, "mid": (bid + ask) / 2, "y": mk.y,
                                 "fair_poly": pK[inb].sum(), "naive_poly": pM[inb].sum()})
    d = pd.DataFrame(rows)
    d.to_parquet(WD / "out" / "basis_market.parquet", index=False)
    if not len(d):
        print("no overlap yet")
        return
    d["mid_n"] = d.mid / d.groupby(["event_ticker", "h"]).mid.transform("sum")

    def ll(p, y):
        p = np.clip(p, .005, .995)
        return -(y * np.log(p) + (1 - y) * np.log(1 - p))
    print(f"overlap: {d.event_ticker.nunique()} Kalshi events, {len(d)} bracket-hours, cities {sorted(d.city.unique())}")
    d["hb"] = pd.cut(d.h, [-7, 0, 8, 12, 17], labels=["D-1 18-24h", "D 00-08h", "D 08-12h", "D 12-16h"])
    t = d.groupby("hb", observed=True).apply(lambda x: pd.Series({
        "n": len(x), "ll_kalshi": ll(x.mid_n, x.y).mean(), "ll_fair_poly": ll(x.fair_poly, x.y).mean(),
        "ll_naive_poly": ll(x.naive_poly, x.y).mean(),
        "mean(kalshi-fair)": (x.mid_n - x.fair_poly).mean(), "mean|kalshi-fair|": (x.mid_n - x.fair_poly).abs().mean(),
        "mean|kalshi-naive|": (x.mid_n - x.naive_poly).abs().mean()}))
    print(t.round(4).to_string())
    for thr in (0.05, 0.08, 0.12):
        out = []
        for side in ("yes", "no"):
            if side == "yes":
                px = d.ask
                sig = d.fair_poly - px - taker_fee(px) >= thr
                pay = d.y
            else:
                px = 1 - d.bid
                sig = (1 - d.fair_poly) - px - taker_fee(px) >= thr
                pay = 1 - d.y
            x = d[sig].copy()
            x["pnl"] = pay[sig] - px[sig] - taker_fee(px[sig])
            x["ret"] = x.pnl / px[sig]
            x["side"] = side
            out.append(x)
        x = pd.concat(out)
        x = x.sort_values("h").groupby(["ticker", "side"]).head(1)        # first signal per market/side only
        if len(x) > 10:
            lo, hi = boot_ci(x.reset_index(drop=True), lambda z: z.pnl.mean(), n=300)
            print(f"taker vs fair_from_poly, edge>={thr}: n={len(x)} events={x.event_ticker.nunique()} "
                  f"P&L/contract {100*x.pnl.mean():+.2f}c [{100*lo:+.2f},{100*hi:+.2f}] ret/$ {x.ret.mean():+.3f}")


if __name__ == "__main__" and len(sys.argv) == 1:
    main()


def reverse():
    """Kalshi ladder -> implied distribution of the Polymarket value M; compare with Polymarket prices on
    Polymarket outcomes (would a Polymarket trader gain by using Kalshi as the reference?)."""
    pm = pd.read_parquet(WD / "polymarket" / "markets.parquet")
    pp = pd.read_parquet(WD / "polymarket" / "prices.parquet").sort_values("ts")
    pby = {t: g for t, g in pp.groupby("token")}
    b = pd.read_parquet(WD / "basis_daily.parquet")
    rows = []
    for city, (series, icao) in CITY.items():
        bb = b[(b.icao == icao) & (pd.to_datetime(b.date) < "2026-01-01")]
        if len(bb) < 100:
            bb = b[pd.to_datetime(b.date) < "2026-01-01"]
        R = (bb.M_hi - bb.high).clip(-4, 2).astype(int).value_counts(normalize=True).reindex(range(-4, 3), fill_value=0.0)
        km = load_markets([series])
        km = km[(km.date >= "2026-10-15") & km.y.notna()]
        try:
            kc = load_candles([series], subs=("candles1",))
        except ValueError:
            continue
        kby = {t: g.sort_values("ts") for t, g in kc.groupby("ticker")}
        off = LST_OFFSET[CLI_TZ[icao[1:]]]
        for D, g in pm[pm.city == city].groupby("date"):
            k = km[km.date == D]
            if not len(k) or not k.ticker.isin(kby.keys()).all():
                continue
            t0 = int((pd.Timestamp(D) - pd.Timedelta(hours=off)).tz_localize("UTC").timestamp())
            for h in range(-6, 17):
                t = t0 + 3600 * h
                mids = []
                for mk in k.itertuples(index=False):
                    c = kby[mk.ticker]
                    i = np.searchsorted(c.ts.values, t, side="right") - 1
                    mids.append((c.bid_c.values[i] + c.ask_c.values[i]) / 2 if i >= 0 else np.nan)
                mids = np.array(mids)
                if np.isnan(mids).any():
                    continue
                pK = pmf_from_brackets(k.lo.values, k.hi.values, mids / mids.sum())
                pM = np.convolve(pK, R.values)[4:4 + len(TEMPS)]
                pM = pM / pM.sum()
                for mk in g.itertuples(index=False):
                    x = pby.get(mk.token)
                    if x is None:
                        continue
                    i = np.searchsorted(x.ts.values, t, side="right") - 1
                    if i < 0:
                        continue
                    inb = (TEMPS >= mk.lo) & (TEMPS <= mk.hi)
                    rows.append({"city": city, "date": D, "h": h, "slug": mk.slug, "poly": x.price.values[i],
                                 "fair_kalshi": pM[inb].sum(), "y": float(mk.final_yes)})
    d = pd.DataFrame(rows)

    def ll(p, y):
        p = np.clip(p, .005, .995)
        return -(y * np.log(p) + (1 - y) * np.log(1 - p))
    d["hb"] = pd.cut(d.h, [-7, 0, 8, 12, 17], labels=["D-1 18-24h", "D 00-08h", "D 08-12h", "D 12-16h"])
    print(f"\nREVERSE (Polymarket outcomes): {d.slug.nunique()} events")
    print(d.groupby("hb", observed=True).apply(lambda x: pd.Series({
        "n": len(x), "ll_poly": ll(x.poly, x.y).mean(), "ll_kalshi_implied": ll(x.fair_kalshi, x.y).mean()})).round(4).to_string())
    for thr in (0.05, 0.10):
        s1 = d[d.fair_kalshi - d.poly >= thr]
        s2 = d[d.poly - d.fair_kalshi >= thr]
        pnl = pd.concat([(s1.y - s1.poly - 0.01), ((1 - s2.y) - (1 - s2.poly) - 0.01)])
        print(f"  Polymarket trade at price +1c toward Kalshi-implied fair, edge>={thr}: n={len(pnl)} P&L/contract {100*pnl.mean():+.2f}c")


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "reverse":
    reverse()
