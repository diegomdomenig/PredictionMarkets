"""AAA national gas price ladders (KXAAAGASD daily, KXAAAGASW Monday value) vs an AR + RBOB nowcast.

    .venv/Scripts/python models/nowcast/gas_backtest.py candles      # live-tier event candles (light: 1 call/event)
    .venv/Scripts/python models/nowcast/gas_backtest.py report

Settlement: AAA national average regular on the settlement date ("strictly greater than $X"), Kalshi expiration_value.
The daily market for date D opens D-1 08:00 ET and closes D-1 23:59 ET; AAA's value for D-1 is public by then, so this
is a one-day-ahead forecast of the AAA change.

AAA history: Kalshi expiration values (data/nowcast/gas/aaa_from_settles.parquet; complete daily since 2026-06).
RBOB: Yahoo RB=F daily closes (data/nowcast/gas/rbob_yahoo.json); the D-1 close (14:30 ET) is known at decision time.

Model (pre-specified before looking at Kalshi prices): Delta_D = a + b1 Delta_{D-1} + b2 Delta_{D-2}
+ c x (RBOB 5-day change, lagged 1..5 days, in $/gal) fitted by OLS on 2026-06-01..2026-10-13 (train);
P(AAA_D > K) = 1 - Phi((K - AAA_{D-1} - Delta_hat) / sigma), sigma = train residual sd (t-dist df=5 for tails).
Test: events closing after the Kalshi historical cutoff (2026-10-14), decision times 18:00 and 22:00 ET on D-1.
Benchmark: Kalshi mid from the last 1-hour candle. Taker at ask/bid with the Kalshi taker fee, edge >= 3c.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from onc import ONC, FACTBASE_CUTOFF  # noqa: E402
from count_common import kalshi_taker_fee  # noqa: E402
from pmlab import DATA  # noqa: E402

G = DATA / "nowcast" / "gas"
TRAIN_END = pd.Timestamp("2026-10-13")
EDGE = 0.03


def candles():
    from pmlab.kalshi import Kalshi
    from kalshi_pull import event_candles
    from pmlab.kalshi import iso_to_ts
    k = Kalshi(rate=1, auth=False)
    m = pd.read_parquet(G / "markets.parquet")
    cutoff = iso_to_ts(k.cutoff()["market_settled_ts"])
    m = m[(m.series == "KXAAAGASD") & m.result.isin(["yes", "no"])]
    evs = m.groupby("event_ticker").close_time.max()
    evs = evs[evs.map(iso_to_ts) >= cutoff]
    path = G / "evcandles_KXAAAGASD.parquet"
    old = pd.read_parquet(path) if path.exists() else pd.DataFrame(columns=["event"])
    parts = [old]
    for i, (ev, close) in enumerate(evs.items()):
        if ev in set(old.event):
            continue
        end = iso_to_ts(close) + 600
        c = event_candles(k, "KXAAAGASD", ev, end - 20 * 3600, end, 60)
        if len(c):
            c["event"] = ev
            parts.append(c)
        if i % 10 == 9:
            pd.concat(parts, ignore_index=True).to_parquet(path)
            print(f"{i + 1}/{len(evs)}", flush=True)
    pd.concat(parts, ignore_index=True).to_parquet(path)


def rbob() -> pd.Series:
    j = json.load(open(G / "rbob_yahoo.json"))["chart"]["result"][0]
    ts = pd.to_datetime(j["timestamp"], unit="s", utc=True).tz_convert("America/New_York").normalize().tz_localize(None)
    return pd.Series(j["indicators"]["quote"][0]["close"], index=ts).dropna().groupby(level=0).last()


def design() -> pd.DataFrame:
    a = pd.read_parquet(G / "aaa_from_settles.parquet").aaa.asfreq("D")
    r = rbob().reindex(pd.date_range(a.index.min(), a.index.max())).ffill()
    d = a.diff()
    x = pd.DataFrame({"aaa": a, "prev": a.shift(1), "d": d, "d1": d.shift(1), "d2": d.shift(2)})
    for L in range(1, 6):  # RBOB 5-day change ending L days before D (D-1 close known at decision time)
        x[f"r{L}"] = (r.shift(L) - r.shift(L + 5))
    x["rb"] = x[[f"r{L}" for L in range(1, 6)]].mean(axis=1)
    return x.dropna()


def fit(x: pd.DataFrame):
    tr = x[(x.index >= "2026-06-01") & (x.index <= TRAIN_END)]
    X = np.c_[np.ones(len(tr)), tr.d1, tr.d2, tr.rb]
    b = np.linalg.lstsq(X, tr.d, rcond=None)[0]
    res = tr.d - X @ b
    X0 = np.c_[np.ones(len(tr)), tr.d1, tr.d2]
    b0 = np.linalg.lstsq(X0, tr.d, rcond=None)[0]
    print(f"train n={len(tr)}  coef [a,b1,b2,c]={np.round(b, 4)}  resid sd={res.std():.4f}  "
          f"AR-only resid sd={(tr.d - X0 @ b0).std():.4f}  naive sd={tr.d.std():.4f}")
    return b, float(res.std())


def report():
    x = design()
    b, sd = fit(x)
    m = pd.read_parquet(G / "markets.parquet")
    m = m[(m.series == "KXAAAGASD") & m.result.isin(["yes", "no"])].copy()
    m["date"] = pd.to_datetime(m.event_ticker.str.split("-").str[1].str[:7], format="%y%b%d")
    c = pd.read_parquet(G / "evcandles_KXAAAGASD.parquet")
    rows = []
    for (ev, date), g in m.groupby(["event_ticker", "date"]):
        if date not in x.index:
            continue
        r = x.loc[date]
        mu = r.prev + b @ np.r_[1, r.d1, r.d2, r.rb]
        for hh in (18, 22):
            t = (pd.Timestamp(date) - pd.Timedelta("1D") + pd.Timedelta(hours=hh)).tz_localize("America/New_York")
            tt = t.timestamp()
            cc = c[(c.event == ev) & (c.ts <= tt) & (c.ts > tt - 3 * 3600)].sort_values("ts").groupby("ticker").last()
            for mk in g.itertuples():
                if mk.ticker not in cc.index:
                    continue
                q = cc.loc[mk.ticker]
                if not (q.ask_c > q.bid_c > 0):
                    continue
                p = 1 - stats.t.cdf((mk.floor_strike - mu) / sd, df=5)
                rows.append({"event": ev, "date": date, "hh": hh, "ticker": mk.ticker, "K": mk.floor_strike,
                             "prev": r.prev, "mu": mu, "final": r.aaa, "y": float(mk.result == "yes"),
                             "p_model": p, "bid": q.bid_c, "ask": q.ask_c, "mid": (q.bid_c + q.ask_c) / 2})
    d = pd.DataFrame(rows)
    d.to_parquet(ONC / "bt_gasd.parquet")
    print(f"test rows {len(d)}, events {d.event.nunique()}, median spread {(d.ask - d.bid).median():.3f}")
    rng = np.random.default_rng(0)
    for hh, g in d.groupby("hh"):
        pm, pk = g.p_model.clip(0.005, 0.995), g.mid.clip(0.005, 0.995)
        g = g.assign(ll_m=-(g.y * np.log(pm) + (1 - g.y) * np.log(1 - pm)),
                     ll_k=-(g.y * np.log(pk) + (1 - g.y) * np.log(1 - pk)),
                     br_m=(g.p_model - g.y) ** 2, br_k=(g.mid - g.y) ** 2)
        ev = g.groupby("event")[["ll_m", "ll_k", "br_m", "br_k"]].sum()
        dd = (ev.ll_m - ev.ll_k).values
        bs = [rng.choice(dd, len(dd)).mean() for _ in range(2000)]
        print(f"{hh}:00 ET  n={len(g)} ev={len(ev)}  logloss/mkt model {g.ll_m.mean():.4f} market {g.ll_k.mean():.4f}  "
              f"Brier model {g.br_m.mean():.4f} market {g.br_k.mean():.4f}  d_ll/event {dd.mean():+.3f} "
              f"[{np.percentile(bs, 2.5):+.3f},{np.percentile(bs, 97.5):+.3f}]")
        by = g.p_model - g.ask - kalshi_taker_fee(g.ask) >= EDGE
        bn = (1 - g.p_model) - (1 - g.bid) - kalshi_taker_fee(1 - g.bid) >= EDGE
        t = pd.concat([g[by].assign(cost=g.ask, pnl=lambda z: z.y - z.cost - kalshi_taker_fee(z.cost)),
                       g[bn].assign(cost=1 - g.bid, pnl=lambda z: (1 - z.y) - z.cost - kalshi_taker_fee(z.cost))])
        if len(t):
            e = t.groupby("event").agg(pnl=("pnl", "sum"), cost=("cost", "sum"))
            bs = [e.sample(len(e), replace=True, random_state=i).pipe(lambda s: s.pnl.sum() / s.cost.sum())
                  for i in range(1000)]
            print(f"   taker edge>={EDGE}: trades {len(t)} events {len(e)} ret/$ {e.pnl.sum() / e.cost.sum():+.3f} "
                  f"[{np.percentile(bs, 2.5):+.3f},{np.percentile(bs, 97.5):+.3f}]  pnl/contract {t.pnl.mean():+.4f}")
        # market-implied median vs model mean vs truth
    e = d[d.hh == 22].groupby("event").agg(prev=("prev", "first"), mu=("mu", "first"), final=("final", "first"))
    print(f"model mean abs err {np.abs(e.final - e.mu).mean():.4f}, naive (no change) {np.abs(e.final - e.prev).mean():.4f}")


if __name__ == "__main__":
    {"candles": candles, "report": report}[sys.argv[1]]()
