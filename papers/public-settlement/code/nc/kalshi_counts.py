"""T2 (pre-registered): Kalshi Trump Truth Social post-count ladders vs a NegBin nowcast from Roll Call Factbase.

    .venv/Scripts/python models/nowcast/kalshi_counts.py --series KXTRUTHSOCIAL     # weekly (Sun-Sat ET)
    .venv/Scripts/python models/nowcast/kalshi_counts.py --series KXTRUTHSOCIALD    # daily (00:00-23:59 ET)

Needs: data/nowcast/politics/markets.parquet + evcandles_60.parquet (kalshi_pull.py) and
data/nowcast/truth/factbase_posts.parquet (truth_pull.py).

Settlement (rules_secondary, checked 44/44 weekly and 73/73 daily against Factbase): Truths, ReTruths and Quote Truths
counted by Roll Call, replies only if Roll Call captures them, posts deleted as of midnight after the window excluded.

Point in time: Factbase has no ingestion timestamp, so a post is assumed visible 10 minutes after creation. Posts
deleted later are still visible at t; the model counts all visible posts and scales by (1 - train deletion rate).

Model: remaining ~ NegBin(mu, k), mu from count_backtest.features (hour-of-day weighted, in-window/7-day rate blend),
k fitted on train events by MLE. Market: last 1-hour candle ending <= t (bid/ask close); mid normalised across the
ladder is the benchmark. Taker: buy at ask (YES) or at 1-bid (NO) when model edge after the Kalshi taker fee >= EDGE.
Maker (H14-style): join the best bid on the side the model likes; filled if a later candle in the next FILL_H hours
traded at our price (optimistic: price low <= our bid) or through it (pessimistic: price low < our bid); maker fee
0.0175 C p(1-p) assumed (conservative).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from count_backtest import features, fit_k  # noqa: E402
from onc import ONC, FACTBASE_CUTOFF  # noqa: E402
from count_common import kalshi_taker_fee, nb_bracket_probs  # noqa: E402
from pmlab import DATA  # noqa: E402

POL = DATA / "nowcast" / "politics"
SPLIT = pd.Timestamp("2026-06-01", tz="UTC")
EDGE = 0.03
FILL_H = 6
LAG_MIN = 10  # assumed Factbase/Truth visibility lag (minutes); --lag-min overrides
HS = {"KXTRUTHSOCIAL": [96, 72, 48, 24, 12, 6], "KXTRUTHSOCIALD": [12, 6, 3]}


def maker_fee(p):
    return np.ceil(0.0175 * 100 * p * (1 - p) * 100 - 1e-9) / 100 / 100


def load_posts() -> tuple[pd.DataFrame, pd.DataFrame]:
    f = pd.read_parquet(DATA / "nowcast" / "truth" / "factbase_posts.parquet")
    f = f[f.platform == "Truth Social"]
    f = f[pd.to_datetime(f.date, utc=True) < FACTBASE_CUTOFF]
    p = pd.DataFrame({"created": pd.to_datetime(f.date, utc=True), "deleted": f.deleted_flag.fillna(False).astype(bool)})
    p["imported"] = p.created + pd.Timedelta(minutes=LAG_MIN)
    p = p.sort_values("created").reset_index(drop=True)
    p["hod"] = p.created.dt.tz_convert("America/New_York").dt.hour
    return p, p[~p.deleted].reset_index(drop=True)


def window(rule: str) -> tuple[pd.Timestamp, pd.Timestamp]:
    m = re.search(r"from (\w+ \d+, \d{4}) to (\w+ \d+, \d{4})", rule)
    if m:
        s, e = pd.Timestamp(m[1]), pd.Timestamp(m[2]) + pd.Timedelta("1D")
    else:
        m = re.search(r" on (\w+ \d+, \d{4})", rule)
        s = pd.Timestamp(m[1])
        e = s + pd.Timedelta("1D")
    tz = "America/New_York"
    return s.tz_localize(tz).tz_convert("UTC"), e.tz_localize(tz).tz_convert("UTC")


def bracket(r) -> tuple[float, float]:
    if r.strike_type == "less":
        return 0, r.cap_strike - 1
    if r.strike_type == "greater":
        return r.floor_strike + 1, np.inf
    if r.strike_type == "greater_or_equal":
        return r.floor_strike, np.inf
    return r.floor_strike, r.cap_strike


def build(series: str) -> pd.DataFrame:
    m = pd.read_parquet(POL / "markets.parquet")
    m = m[(m.series == series) & m.result.isin(["yes", "no"])]
    c = pd.read_parquet(POL / "evcandles_60.parquet")
    c = c[c.ticker.str.startswith(series + "-")].sort_values("ts")
    cg = {tk: g for tk, g in c.groupby("ticker")}
    p_all, p_ok = load_posts()
    rows = []
    for ev, g in m.groupby("event_ticker"):
        ws, we = window(g.rules_primary.iloc[0])
        if ws < p_all.created.min() + pd.Timedelta("8D"):
            continue
        final_n = int(((p_ok.created >= ws) & (p_ok.created < we)).sum())
        for H in HS[series]:
            t = we - pd.Timedelta(hours=H)
            fe = features(p_all, ws, we, t)
            for r in g.itertuples():
                lo, hi = bracket(r)
                cc = cg.get(r.ticker)
                bid = ask = np.nan
                fut = None
                if cc is not None:
                    tt = t.timestamp()
                    past = cc[cc.ts <= tt]
                    if len(past) and tt - past.ts.iloc[-1] <= 3 * 3600:
                        bid, ask = past.bid_c.iloc[-1], past.ask_c.iloc[-1]
                    fut = cc[(cc.ts > tt) & (cc.ts <= tt + FILL_H * 3600)]
                rows.append({"series": series, "event": ev, "we": we, "H": H, **fe, "ticker": r.ticker,
                             "lo": lo, "hi": hi, "y": float(r.result == "yes"), "final_n": final_n,
                             "exp_value": r.expiration_value, "bid": bid, "ask": ask,
                             "fut_lo": fut.px_l.min() if fut is not None and len(fut) else np.nan,
                             "fut_hi": fut.px_h.max() if fut is not None and len(fut) else np.nan,
                             "vol": r.volume_fp})
    return pd.DataFrame(rows)


def add_model(df: pd.DataFrame, ks: dict, keep: float) -> pd.DataFrame:
    out = []
    for (ev, H), g in df.groupby(["event", "H"], sort=False):
        g = g.copy()
        k = ks["short"] if H <= 24 else ks["long"]
        n_adj = int(round(g.n_t.iloc[0] * keep))
        g["p_model"] = nb_bracket_probs(n_adj, float(g.mu.iloc[0]) * keep, k, list(zip(g.lo, g.hi)))
        ok = g.bid.notna() & g.ask.notna() & (g.ask > g.bid)
        mid = ((g.bid.fillna(0) + g.ask.fillna(0)) / 2).where(ok)
        g["mid"] = mid
        g["mkt_ok"] = ok.mean() >= 0.7 and 0.85 <= mid.sum() <= 1.2
        pm = mid.fillna(0.005).clip(0.001, 0.999)
        g["p_mkt"] = pm / pm.sum()
        out.append(g)
    return pd.concat(out)


def boot_ci(ev: pd.DataFrame, num: str, den: str | None, rng, n=2000):
    vals = []
    for _ in range(n):
        s = ev.sample(len(ev), replace=True, random_state=int(rng.integers(1e9)))
        vals.append(s[num].sum() / (s[den].sum() if den else len(s)))
    return np.percentile(vals, 2.5), np.percentile(vals, 97.5)


def scores(d: pd.DataFrame) -> pd.DataFrame:
    d = d[d.mkt_ok]
    rows, rng = [], np.random.default_rng(0)
    for (st, H), g in d.groupby(["set", "H"]):
        ev = g.groupby("event").apply(lambda x: pd.Series({
            "ll_model": -np.log(max(x.loc[x.y == 1, "p_model"].sum(), 1e-4)),
            "ll_mkt": -np.log(max(x.loc[x.y == 1, "p_mkt"].sum(), 1e-4)),
            "br_model": ((x.p_model - x.y) ** 2).sum(), "br_mkt": ((x.p_mkt - x.y) ** 2).sum()}),
            include_groups=False)
        ev["d"] = ev.ll_model - ev.ll_mkt
        lo, hi = boot_ci(ev, "d", None, rng)
        rows.append({"set": st, "H": H, "events": len(ev), "ll_model": ev.ll_model.mean(), "ll_mkt": ev.ll_mkt.mean(),
                     "d_ll": ev.d.mean(), "d_lo": lo, "d_hi": hi, "br_model": ev.br_model.mean(),
                     "br_mkt": ev.br_mkt.mean()})
    return pd.DataFrame(rows)


def pnl(d: pd.DataFrame) -> pd.DataFrame:
    d = d[d.bid.notna() & d.ask.notna() & (d.ask > d.bid)].copy()
    legs = []
    # taker
    by = d.p_model - d.ask - kalshi_taker_fee(d.ask) >= EDGE
    bn = (1 - d.p_model) - (1 - d.bid) - kalshi_taker_fee(1 - d.bid) >= EDGE
    legs.append(d[by].assign(kind="taker", side="YES", cost=d.ask, fill=1.0,
                             pnl=lambda x: x.y - x.cost - kalshi_taker_fee(x.cost)))
    legs.append(d[bn].assign(kind="taker", side="NO", cost=1 - d.bid, fill=1.0,
                             pnl=lambda x: (1 - x.y) - x.cost - kalshi_taker_fee(x.cost)))
    # maker: join the bid on the side we like
    my = (d.p_model - d.bid - maker_fee(d.bid) >= EDGE) & (d.bid >= 0.01)
    mn = ((1 - d.p_model) - (1 - d.ask) - maker_fee(1 - d.ask) >= EDGE) & (d.ask <= 0.99)
    for mode, strict in (("maker_opt", False), ("maker_pes", True)):
        fy = (d.fut_lo < d.bid) if strict else (d.fut_lo <= d.bid)
        fn = (d.fut_hi > d.ask) if strict else (d.fut_hi >= d.ask)
        legs.append(d[my & fy].assign(kind=mode, side="YES", cost=d.bid, fill=1.0,
                                      pnl=lambda x: x.y - x.cost - maker_fee(x.cost)))
        legs.append(d[mn & fn].assign(kind=mode, side="NO", cost=1 - d.ask, fill=1.0,
                                      pnl=lambda x: (1 - x.y) - x.cost - maker_fee(x.cost)))
    t = pd.concat(legs)
    rows, rng = [], np.random.default_rng(1)
    for (st, kind), g in t.groupby(["set", "kind"]):
        for side, gg in list(g.groupby("side")) + [("ALL", g)]:
            ev = gg.groupby("event").agg(pnl=("pnl", "sum"), cost=("cost", "sum"))
            if len(ev) < 3:
                continue
            lo, hi = boot_ci(ev, "pnl", "cost", rng, 1000)
            rows.append({"set": st, "kind": kind, "side": side, "n": len(gg), "events": len(ev),
                         "ret": ev.pnl.sum() / ev.cost.sum(), "lo": lo, "hi": hi, "pnl_per_ct": gg.pnl.mean()})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", default="KXTRUTHSOCIAL")
    ap.add_argument("--rebuild", action="store_true")
    ap.add_argument("--lag-min", type=int, default=10, help="robustness: assume posts visible only after N min")
    a = ap.parse_args()
    global LAG_MIN
    LAG_MIN = a.lag_min
    path = ONC / (f"bt_{a.series}.parquet" if LAG_MIN == 10 else f"bt_{a.series}_lag{LAG_MIN}.parquet")
    if a.rebuild or not path.exists():
        build(a.series).to_parquet(path)
    df = pd.read_parquet(path)
    # sanity: model bracket of the final count agrees with Kalshi's result
    chk = df.drop_duplicates("ticker")
    inb = (chk.final_n >= chk.lo) & (chk.final_n <= chk.hi)
    print(f"{df.event.nunique()} events; settlement reproduced on {(inb == (chk.y == 1)).mean():.1%} of markets; "
          f"{df.bid.isna().mean():.1%} rows without quotes")
    df["set"] = np.where(df.we < SPLIT, "train", "test")
    p_all, _ = load_posts()
    tr_p = p_all[p_all.created < SPLIT]
    keep = 1 - tr_p.deleted.mean()
    train = df[df.set == "train"]
    if train.event.nunique() < 5:  # Kalshi weekly started 2026-02; if too few train events, fit on first half
        cut = df.drop_duplicates("event").we.median()
        df["set"] = np.where(df.we < cut, "train", "test")
        train = df[df.set == "train"]
        print(f"few events before {SPLIT.date()}: split moved to {cut}")
    ks = {"short": fit_k(train[train.H <= 24].rename(columns={"event": "slug"})),
          "long": fit_k(train[train.H > 24].rename(columns={"event": "slug"})) if (train.H > 24).any() else np.nan}
    if np.isnan(ks["long"]):
        ks["long"] = ks["short"]
    print(f"k (train) {ks}; deletion keep-rate {keep:.3f}")
    df = add_model(df, ks, keep)
    df.to_parquet(ONC / f"bt_{a.series}_scored.parquet" if LAG_MIN == 10 else ONC / f"bt_{a.series}_lag{LAG_MIN}_scored.parquet")
    pd.set_option("display.width", 220)
    print("\nLOG LOSS per event (d_ll = model - market, negative = model better)")
    print(scores(df).round(3).to_string(index=False))
    print(f"\nPnL per $ (taker at ask, Kalshi fee; maker join-bid, {FILL_H}h fill window), event-bootstrap CI")
    print(pnl(df).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
