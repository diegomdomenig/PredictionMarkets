"""T3: Carbon Arc (Kalshi company-KPI ladders) -- restatements, MTD convergence, and model vs Kalshi at the
Wayback snapshot times, plus a live December 2026 'model vs book' sheet for forward paper-trading.

    .venv/Scripts/python models/nowcast/carbonarc_analysis.py map        # Kalshi market -> (prism, entity)
    .venv/Scripts/python models/nowcast/carbonarc_analysis.py prices     # event candles around snapshot times
    .venv/Scripts/python models/nowcast/carbonarc_analysis.py report     # tables
    .venv/Scripts/python models/nowcast/carbonarc_analysis.py live       # December ladder vs model (needs fresh meta)

Inputs: data/nowcast/carbonarc/markets.parquet (kalshi_pull.py meta), mtd_long.parquet (carbonarc_logger.py).
Settlement = first completed-month print (Kalshi expiration_value), NOT the current (restated) history.
"""
from __future__ import annotations

import argparse
import re
import sys
import urllib.parse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pmlab import DATA  # noqa: E402
from pmlab.kalshi import Kalshi, iso_to_ts  # noqa: E402

OUT = DATA / "nowcast" / "carbonarc"
SNAPS = {  # snapshot name -> UTC time it was public (Wayback capture time; our own fetch time for live)
    "wayback_20260903115616.json": "2026-09-03T11:56:16Z",
    "wayback_20261012095622.json": "2026-10-12T09:56:22Z",
    "wayback_20261014061654.json": "2026-10-14T06:16:54Z",
    "wayback_20261024182654.json": "2026-10-24T18:26:54Z",
    "wayback_20261105061824.json": "2026-11-05T06:18:24Z",
}
MONTHS = {"January": 1, "February": 2, "March": 3, "April": 4, "May": 5, "June": 6, "July": 7, "August": 8,
          "September": 9, "October": 10, "November": 11, "December": 12}


def kalshi_map() -> pd.DataFrame:
    m = pd.read_parquet(OUT / "markets.parquet")
    pid, ent, mon = [], [], []
    for r in m.itertuples():
        txt = (r.rules_secondary or "") + " " + (r.rules_primary or "")
        u = re.search(r"prism=([0-9a-f\-]{36})&entity=([^\s\)]+)", txt)
        pid.append(u[1] if u else None)
        ent.append(urllib.parse.unquote_plus(u[2]).rstrip(".") if u else None)
        mm = re.search(r"(?:for|at) (January|February|March|April|May|June|July|August|September|October|November|"
                       r"December) (\d{4})", r.title or "")
        mon.append(f"{mm[2]}-{MONTHS[mm[1]]:02d}" if mm else None)
    m["prism_id"], m["entity"], m["month"] = pid, ent, mon
    # fuzzy fallback: entity name in the title + metric category keyword (+ prism title when the rules name it)
    d = pd.read_parquet(OUT / "mtd_long.parquet")
    ents = d.drop_duplicates(["prism_id", "entity"])[["prism_id", "entity", "category", "prism"]]
    cat_kw = [("foot traffic", "Foot Traffic"), ("credit card", "Credit Card"), ("card spend", "Credit Card"),
              ("download", "App"), ("daily users", "App"), ("app user", "App"), ("point of sale", "Point of Sale"),
              ("pos ", "Point of Sale"), ("ad spend", "Advertising"), ("advertising", "Advertising"),
              ("tiktok", "TikTok Shop"), ("stream", "Streaming"), ("views", "Streaming")]
    norm = lambda x: re.sub(r"[^a-z0-9]", "", (x or "").lower())  # noqa: E731
    for i, r in m[m.prism_id.isna()].iterrows():
        title = (r.title or "").lower()
        rules = ((r.rules_secondary or "") + " " + (r.rules_primary or "")).lower()
        cat = next((c for kw, c in cat_kw if kw in title or kw in rules[:300]), None)
        cand = ents if cat is None else ents[ents.category == cat]
        nm = re.match(r"will (?:the )?(.+?)(?:'s)? (?:monthly |daily |sector )?(?:credit card|foot traffic|app |"
                      r"point of sale|pos |ad spend|tiktok|streaming|downloads|share)", title)
        name = norm(nm[1]) if nm else ""
        if not name:
            continue
        hits = cand[[norm(e) == name or (len(norm(e)) >= 5 and name.startswith(norm(e))) for e in cand.entity]]
        if len(hits) > 1:
            named = hits[[norm(pr) in norm(rules) for pr in hits.prism]]
            if len(named):
                hits = named
        if len(hits) > 1:  # prefer national prisms (no state name in the prism title)
            nat = hits[~hits.prism.str.contains(r" in [A-Z]", regex=True)]
            hits = nat if len(nat) else hits
        if len(hits) > 1:  # longest entity name wins (e.g. 'Dollar Tree' vs 'Dollar General')
            hits = hits.assign(L=hits.entity.str.len()).sort_values("L", ascending=False).head(1)
        if len(hits) == 1:
            m.loc[i, "prism_id"], m.loc[i, "entity"] = hits.prism_id.iloc[0], hits.entity.iloc[0]
    m["metric"] = np.where(m.title.str.contains("share", case=False, na=False), "share", "yoy")
    m["strike"] = pd.to_numeric(m.floor_strike, errors="coerce")
    m["settle"] = pd.to_numeric(m.expiration_value, errors="coerce")
    pct = m.title.str.contains("%", na=False)  # August 2026 POS ladders were quoted as % growth, not index
    m.loc[pct, "settle"] += 100
    m.loc[pct, "strike"] += 100
    m.to_parquet(OUT / "markets_mapped.parquet")
    print(m.groupby(["month", "metric"]).agg(events=("event_ticker", "nunique"), markets=("ticker", "size"),
                                            mapped=("prism_id", lambda x: x.notna().mean()),
                                            volume=("volume_fp", "sum"), settled=("settle", lambda x: x.notna().sum())))
    return m


def mtd_table() -> pd.DataFrame:
    d = pd.read_parquet(OUT / "mtd_long.parquet")
    return d


def prices(window_h: int = 8):
    """Hourly candles of every *mapped* event active at a snapshot time, +-window_h hours around it (event endpoint,
    live tier; per-market historical endpoint for events settled before the historical cutoff). Resumable: saves
    after every event to candles_snapshots.parquet and skips (snapshot, event) pairs already fetched."""
    m = pd.read_parquet(OUT / "markets_mapped.parquet")
    m = m[m.prism_id.notna()]
    k = Kalshi(rate=2)
    cutoff = iso_to_ts(k.cutoff()["market_settled_ts"])
    from kalshi_pull import event_candles
    from kalshi_backfill import candle_rows
    path = OUT / "candles_snapshots.parquet"
    old = pd.read_parquet(path) if path.exists() else pd.DataFrame(columns=["snapshot", "event_ticker"])
    done = set(zip(old.snapshot, old.event_ticker))
    rows = [old]
    for want_hist, (snap, ts) in [(h, x) for h in (False, True) for x in SNAPS.items()]:  # cheap live tier first
        t = iso_to_ts(ts)
        ev = m[(m.open_time.map(iso_to_ts) <= t) & (m.close_time.map(iso_to_ts) >= t)]
        for (series, event), g in ev.groupby(["series", "event_ticker"]):
            if g.volume_fp.sum() <= 0 or (snap, event) in done:
                continue
            hist = bool(g.historical.iloc[0]) and iso_to_ts(g.close_time.max()) < cutoff
            if hist != want_hist:
                continue
            try:
                if not hist:
                    c = event_candles(k, series, event, t - window_h * 3600, t + window_h * 3600, 60)
                else:
                    parts = []
                    for tk in g[g.volume_fp > 0].ticker:
                        cs = k.candles(series, tk, t - window_h * 3600, t + window_h * 3600, historical=True,
                                       period=60)
                        parts.append(pd.DataFrame(candle_rows(tk, cs)))
                    c = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
                    if len(c):
                        for col in [x for x in c.columns if x.startswith(("bid_", "ask_", "px_"))]:
                            c[col] = c[col] / 10_000
                        c["volume"] = c["volume"] / 100
            except RuntimeError as e:
                print(f"skip {event}: {e}", flush=True)
                continue
            if not len(c):
                c = pd.DataFrame({"ticker": [None]})
            c["snapshot"], c["event_ticker"] = snap, event
            rows.append(c)
            pd.concat(rows, ignore_index=True).to_parquet(path)
        print(snap, "historical" if want_hist else "live", "done", flush=True)
    pd.concat(rows, ignore_index=True).to_parquet(path)


def report():
    m = pd.read_parquet(OUT / "markets_mapped.parquet")
    d = mtd_table()
    d["key"] = d.prism_id + "|" + d.entity
    m["key"] = m.prism_id + "|" + m.entity
    hist = d[d.kind == "hist_yoy"].pivot_table(index=["key", "date"], columns="snapshot", values="value")
    live = [c for c in hist.columns if not c.startswith("wayback")][-1]
    # 1) restatement: settlement (first print) vs current history and vs the 2026-10-12/11-05 snapshot values
    st = m[m.settle.notna() & (m.metric == "yoy")].drop_duplicates("event_ticker")[["event_ticker", "key", "month",
                                                                                  "settle", "series"]]
    st = st.join(hist[[live, "wayback_20261105061824.json", "wayback_20261012095622.json"]],
                 on=["key", "month"])
    st["rev_now"] = st[live] - st.settle
    print("\n1) Settlement value (first print) vs Carbon Arc history today: restatement size")
    print(st.groupby("month").rev_now.describe().round(2).to_string())
    st.to_csv(OUT / "restatements.csv", index=False)

    # 2) MTD at snapshot -> settlement error, by days counted
    print("\n2) |settle - MTD(last date in snapshot)| at each Wayback snapshot, yoy markets")
    rows = []
    for snap in SNAPS:
        x = d[(d.snapshot == snap) & (d.kind == "mtd_yoy")]
        if x.empty:
            continue
        last = x.sort_values("date").groupby("key").tail(1)
        mon = last.date.str[:7]
        last = last.assign(month=mon.values)
        j = last.merge(st[["key", "month", "settle"]], on=["key", "month"])
        j["err"] = j.settle - j.value
        j["day"] = j.date.str[-2:].astype(int)
        j["snapshot"] = snap
        rows.append(j)
        for (mo, cat), jj in j.groupby(["month", "category"]):
            print(f"  {snap[8:16]} {mo} {cat[:12]:12s} n={len(jj):3d} day~{jj.day.median():.0f}"
                  f"  mean err {jj.err.mean():+.2f}  median {jj.err.median():+.2f}  median|err| {jj.err.abs().median():.2f}"
                  f"  p90|err| {jj.err.abs().quantile(.9):.2f}")
    err = pd.concat(rows) if rows else pd.DataFrame()
    err.to_parquet(OUT / "mtd_errors.parquet")

    # 3) model vs market at snapshot times
    cpath = OUT / "candles_snapshots.parquet"
    if not cpath.exists() or err.empty:
        return
    c = pd.read_parquet(cpath)
    c = c[c.ticker.notna()]
    out = []
    for snap, g in err.groupby("snapshot"):
        t = iso_to_ts(SNAPS[snap])
        # calibration only from *other* months (out of sample), per metric category, pooled fallback
        other = err[err.month != g.month.iloc[0]]
        cs = c[(c.snapshot == snap) & (c.ts <= t) & (c.ts > t - 3 * 3600)].sort_values("ts").groupby("ticker").tail(1)
        mk = m[m.key.isin(g.key) & (m.month == g.month.iloc[0]) & (m.metric == "yoy")]
        mk = mk.merge(g[["key", "value", "day", "category"]], on="key").merge(cs.drop(columns=["event_ticker"]), on="ticker", how="inner")
        bias, sig = [], []
        for cat, day in zip(mk.category, mk.day):
            o = other[(other.category == cat) & ((other.day <= 15) == (day <= 15))]  # same category, same half
            o = o if len(o) >= 5 else other[other.category == cat]
            o = o if len(o) >= 5 else other
            bias.append(o.err.median())
            sig.append(max(1.4826 * (o.err - o.err.median()).abs().median(), 0.3))
        mk["bias_used"], mk["sig_used"] = bias, sig
        mk["p_model"] = 1 - stats.norm.cdf((mk.strike - (mk.value + mk.bias_used)) / mk.sig_used)
        mk["p_naive"] = 1 - stats.norm.cdf((mk.strike - mk.value) / mk.sig_used)
        mk["mid"] = (mk.bid_c + mk.ask_c) / 2
        mk["y"] = (mk.settle > mk.strike).astype(float)
        mk["snapshot"] = snap
        out.append(mk)
    r = pd.concat(out)
    r = r[(r.ask_c > 0) & (r.bid_c < 1) & (r.ask_c > r.bid_c) & (r.ask_c - r.bid_c <= 0.25)]
    r.to_parquet(OUT / "model_vs_market.parquet")
    rng = np.random.default_rng(0)
    ll = lambda p, y: -(y * np.log(np.clip(p, .01, .99)) + (1 - y) * np.log(1 - np.clip(p, .01, .99)))  # noqa: E731
    print("\n3) model vs Kalshi mid at snapshot times (two-sided book, spread <= 25c; bias/sigma per category "
          "from other months)")
    for snap, g in list(r.groupby("snapshot")) + [("ALL", r)]:
        ev = g.assign(lm=ll(g.p_model, g.y), lk=ll(g.mid, g.y), ln=ll(g.p_naive, g.y)).groupby("event_ticker")[
            ["lm", "lk", "ln"]].mean()
        dd = (ev.lm - ev.lk).values
        bs = [rng.choice(dd, len(dd)).mean() for _ in range(2000)]
        print(f"  {snap[8:16]:8s} n={len(g):4d} events={g.event_ticker.nunique():3d} Brier model "
              f"{((g.p_model - g.y) ** 2).mean():.4f} naive-MTD {((g.p_naive - g.y) ** 2).mean():.4f} "
              f"mid {((g.mid - g.y) ** 2).mean():.4f} | logloss/event model-mid {dd.mean():+.3f} "
              f"[{np.percentile(bs, 2.5):+.3f},{np.percentile(bs, 97.5):+.3f}]")
    # does the ladder anchor on the displayed MTD? implied median vs MTD vs settle, per event
    imp = []
    for (snap, ev), g in r.groupby(["snapshot", "event_ticker"]):
        g = g.sort_values("strike")
        if len(g) < 2 or not ((g.mid > .5).any() and (g.mid < .5).any()):
            continue
        i = int(np.argmax(g.mid.values < .5))
        if i == 0:
            continue
        k0, k1, m0, m1 = g.strike.values[i - 1], g.strike.values[i], g.mid.values[i - 1], g.mid.values[i]
        med = k0 + (m0 - .5) / (m0 - m1) * (k1 - k0) if m0 != m1 else (k0 + k1) / 2
        imp.append({"snapshot": snap, "event": ev, "cat": g.category.iloc[0], "day": g.day.iloc[0],
                    "mtd": g.value.iloc[0], "model": g.value.iloc[0] + g.bias_used.iloc[0], "mkt": med,
                    "settle": g.settle.iloc[0]})
    imp = pd.DataFrame(imp)
    if len(imp):
        imp.to_parquet(OUT / "implied_vs_mtd.parquet")
        print("\n4) ladder-implied median vs displayed MTD vs MTD+bias: mean |x - settle| (events)")
        print(imp.assign(e_mtd=(imp.mtd - imp.settle).abs(), e_model=(imp.model - imp.settle).abs(),
                         e_mkt=(imp.mkt - imp.settle).abs(), mkt_minus_mtd=imp.mkt - imp.mtd,
                         settle_minus_mtd=imp.settle - imp.mtd)
              .groupby(["snapshot", "cat"])[["e_mtd", "e_model", "e_mkt", "mkt_minus_mtd", "settle_minus_mtd"]]
              .agg(["mean"]).round(2).assign(n=imp.groupby(["snapshot", "cat"]).size()).to_string())
    fee = lambda p: np.ceil(0.07 * 100 * p * (1 - p) - 1e-9) / 100  # noqa: E731  (per contract, 100-lot)
    for edge in (0.05, 0.10):
        by = r[r.p_model - r.ask_c - fee(r.ask_c) >= edge]
        sn = r[(1 - r.p_model) - (1 - r.bid_c) - fee(1 - r.bid_c) >= edge]
        pnl = pd.concat([by.assign(pnl=by.y - by.ask_c - fee(by.ask_c), cost=by.ask_c),
                         sn.assign(pnl=(1 - sn.y) - (1 - sn.bid_c) - fee(1 - sn.bid_c), cost=1 - sn.bid_c)])
        if len(pnl):
            ev = pnl.groupby("event_ticker").agg(p=("pnl", "sum"), c=("cost", "sum"))
            bs = [ev.sample(len(ev), replace=True, random_state=i).pipe(lambda x: x.p.sum() / x.c.sum())
                  for i in range(1000)]
            print(f"  taker edge>={edge}: {len(pnl)} trades in {len(ev)} events, return/$ {ev.p.sum() / ev.c.sum():+.3f} "
                  f"[{np.percentile(bs, 2.5):+.3f},{np.percentile(bs, 97.5):+.3f}], pnl/contract {pnl.pnl.mean():+.3f}")


def live():
    """December 2026 ladders vs the current MTD (latest logged snapshot), for forward paper-trading."""
    m = kalshi_map()
    d = mtd_table()
    d["key"] = d.prism_id + "|" + d.entity
    m["key"] = m.prism_id + "|" + m.entity
    snap = sorted(s for s in d.snapshot.unique() if not s.startswith("wayback"))[-1]
    x = d[(d.snapshot == snap) & (d.kind == "mtd_yoy")].sort_values("date").groupby("key").tail(1)
    err = pd.read_parquet(OUT / "mtd_errors.parquet")
    e8 = err[err.day <= 12]
    cal = e8.groupby("category").err.agg(bias="median", sig=lambda e: max(1.4826 * (e - e.median()).abs().median(), .3),
                                         n="size")
    print("per-category bias/sigma (early-month snapshots, all months):")
    print(cal.round(2).to_string())
    mk = m[(m.status == "active") & (m.metric == "yoy")].merge(x[["key", "value", "date", "category"]], on="key")
    mk = mk.join(cal[["bias", "sig"]], on="category")
    mk["bias"] = mk.bias.fillna(e8.err.median())
    mk["sig"] = mk.sig.fillna(1.4826 * (e8.err - e8.err.median()).abs().median())
    bias, sig = e8.err.median(), 1.4826 * (e8.err - e8.err.median()).abs().median()
    mk["p_model"] = 1 - stats.norm.cdf((mk.strike - (mk.value + mk.bias)) / mk.sig)
    mk["bid"], mk["ask"] = mk.yes_bid_dollars, mk.yes_ask_dollars
    mk["edge_buy"] = mk.p_model - mk.ask
    mk["edge_sell"] = mk.bid - mk.p_model
    cols = ["event_ticker", "entity", "category", "date", "value", "strike", "bid", "ask", "p_model", "edge_buy",
            "edge_sell",
            "volume_fp"]
    mk[cols].to_csv(OUT / f"live_{snap[:8]}.csv", index=False)
    print(f"pooled bias {bias:+.2f} sigma {sig:.2f}; PAPER ONLY: the backtest shows the ladder beats MTD+bias")
    print(mk.sort_values("edge_buy", ascending=False)[cols].head(15).round(3).to_string(index=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["map", "prices", "report", "live"])
    a = ap.parse_args()
    {"map": kalshi_map, "prices": prices, "report": report, "live": live}[a.what]()


if __name__ == "__main__":
    main()
