"""T1 (pre-registered): Polymarket weekly post-count brackets -- NegBin nowcast vs the market.

    .venv/Scripts/python models/nowcast/count_backtest.py --who elon
    .venv/Scripts/python models/nowcast/count_backtest.py --who trump      # counts from Roll Call Factbase

Needs (from poly_counts.py): events.parquet, posts_<who>.parquet, trades/<event_id>.parquet.
Pre-registration: research_notes/Deep dive/nowcast/preregistration.md (T1).

Per event and decision time t = window end - H:
  n_t       posts created in [ws, t) and imported by t (xtracker importedAt; Factbase: created + 10 min)
  model     remaining ~ NegBin(mu, k); mu = lambda_daily x hour-of-day-weighted remaining days;
            lambda = w x in-window rate + (1-w) x trailing-7d rate, w = elapsed / (elapsed + 48h);
            k fitted on train (MLE) for H <= 24 and H > 24.
  market    per bracket: median YES price of the last 10 trades in [t-60m, t), else last trade in [t-6h, t);
            normalised to sum 1 (needs >= 0.8 of mass observed; missing brackets set to 0.002).
Outputs data/nowcast/polycounts/bt_<who>.parquet (bracket rows) and prints the score / PnL tables.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, stats

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from onc import ONC, FACTBASE_CUTOFF  # noqa: E402
from count_common import PC, count_final, nb_bracket_probs, poly_fee, windows  # noqa: E402

HS = [120, 96, 72, 48, 24, 12, 6]
SPLIT = pd.Timestamp("2026-06-01", tz="UTC")
EDGE = 0.03


def load_posts(who: str) -> pd.DataFrame:
    if who == "elon":
        p = pd.read_parquet(PC / "posts_elon.parquet")
    else:
        f = pd.read_parquet(PC.parent / "truth" / "factbase_posts.parquet")
        f = f[f.platform == "Truth Social"]
        f = f[pd.to_datetime(f.date, utc=True) < FACTBASE_CUTOFF]
        p = pd.DataFrame({"created": pd.to_datetime(f.date, utc=True)})
        p["imported"] = p.created + pd.Timedelta("10min")
    p = p.sort_values("created").reset_index(drop=True)
    p["hod"] = p.created.dt.tz_convert("America/New_York").dt.hour
    return p


def hour_weights(t0: pd.Timestamp, t1: pd.Timestamp, share: np.ndarray) -> float:
    """Sum over [t0, t1) of the hour-of-day share (in 'days' units: 24 consecutive hours sum to 1)."""
    if t1 <= t0:
        return 0.0
    grid = pd.date_range(t0.floor("h"), t1, freq="h", tz="UTC")
    tot = 0.0
    for a in grid:
        lo, hi = max(a, t0), min(a + pd.Timedelta("1h"), t1)
        frac = (hi - lo).total_seconds() / 3600
        if frac > 0:
            tot += frac * share[a.tz_convert("America/New_York").hour]
    return tot


def features(p: pd.DataFrame, ws, we, t) -> dict:
    vis = p[(p.created < t) & (p.imported <= t)]
    n_t = int((vis.created >= ws).sum())
    last28 = vis[vis.created >= t - pd.Timedelta("28D")]
    share = np.bincount(last28.hod, minlength=24).astype(float) + 1.0
    share /= share.sum()
    el = hour_weights(ws, t, share)
    rem = hour_weights(t, we, share)
    r_in = n_t / el if el > 0.05 else np.nan
    n7 = int((vis.created >= t - pd.Timedelta("7D")).sum())
    r7 = n7 / 7.0
    elapsed_h = (t - ws).total_seconds() / 3600
    w = elapsed_h / (elapsed_h + 48)
    lam = r7 if np.isnan(r_in) else w * r_in + (1 - w) * r7
    return {"n_t": n_t, "mu": lam * rem, "r_in": r_in, "r7": r7, "rem_days": rem}


def market_at(book: dict, slug: str, t) -> tuple[float, float]:
    ts, px = book[slug]
    tt = t.value
    i = np.searchsorted(ts, tt, side="left")  # trades strictly before t
    if i == 0:
        return np.nan, np.nan
    j = np.searchsorted(ts, tt - 3600 * 10**9, side="left")
    if i - j > 0:
        return float(np.median(px[max(j, i - 10):i])), 0.0
    age = (tt - ts[i - 1]) / 3.6e12
    return (float(px[i - 1]), age) if age <= 6 else (np.nan, age)


def build(who: str) -> pd.DataFrame:
    ev = windows()
    ev = ev[(ev.who == who) & ev.ws.notna() & ev.lo.notna() & ((ev.we - ev.ws) / pd.Timedelta("1h")).between(166, 170)]
    br = pd.read_parquet(PC / "events.parquet")
    p = load_posts(who)
    ev = ev[ev.ws >= p.created.min() + pd.Timedelta("1D")]
    rows = []
    for slug, r in ev.iterrows():
        eid = br[br.slug == slug].event_id.iloc[0]
        f = PC / "trades" / f"{eid}.parquet"
        if not f.exists():
            continue
        tr = pd.read_parquet(f)
        if tr.empty:
            continue
        tr["ts"] = pd.to_datetime(tr.timestamp, unit="s", utc=True)
        tr["yes_px"] = np.where(tr.outcome == "Yes", tr.price, 1 - tr.price)
        tr = tr.sort_values("ts")
        b = br[br.slug == slug].copy()
        book = {ms: (g.ts.values.astype("datetime64[ns]").astype("int64"), g.yes_px.values)
                for ms, g in tr.groupby("slug")}
        final_n = count_final(p, r.ws, r.we)
        created = pd.Timestamp(r.created)
        for H in HS:
            t = r.we - pd.Timedelta(hours=H)
            if t <= max(r.ws - pd.Timedelta("1D"), created):
                continue
            fe = features(p, r.ws, r.we, t)
            for bb in b.itertuples():
                ms = _market_slug(bb, tr)
                px, age = market_at(book, ms, t) if ms else (np.nan, np.nan)
                rows.append({"who": who, "slug": slug, "we": r.we, "H": H, **fe, "lo": bb.lo, "hi": bb.hi,
                             "bracket": bb.bracket, "y": float(bb.final_yes == 1), "px": px, "age_h": age,
                             "final_n": final_n, "ev_volume": r.ev_volume})
    return pd.DataFrame(rows)


_slug_cache: dict = {}


def _market_slug(bb, tr) -> str | None:
    lo, hi = bb.lo, bb.hi
    cands = tr.slug.unique()
    if np.isinf(hi):
        key = f"-{int(lo)}"
        hits = [c for c in cands if c.endswith(key) or c.endswith(key + "-plus") or c.endswith(f"{int(lo)}plus")]
    elif lo == 0:
        hits = [c for c in cands if c.endswith(f"less-than-{int(hi) + 1}") or c.endswith(f"-0-{int(hi)}")
                or c.endswith(f"under-{int(hi) + 1}") or c.endswith(f"lt{int(hi) + 1}")]
    else:
        hits = [c for c in cands if c.endswith(f"-{int(lo)}-{int(hi)}")]
    return hits[0] if len(hits) == 1 else None


def fit_k(df: pd.DataFrame) -> float:
    d = df.drop_duplicates(["slug", "H"])
    d = d[(d.r7 > 1) & (d.mu > 1)]  # drop tracker-outage rows (no posts imported in the trailing week)
    rem = (d.final_n - d.n_t).clip(lower=0).values
    mu = d.mu.values

    def nll(logk):
        k = np.exp(logk)
        return -stats.nbinom.logpmf(rem, k, k / (k + mu)).sum()
    res = optimize.minimize_scalar(nll, bounds=(-1, 8), method="bounded")
    return float(np.exp(res.x))


def add_model(df: pd.DataFrame, ks: dict) -> pd.DataFrame:
    out = []
    for (slug, H), g in df.groupby(["slug", "H"], sort=False):
        k = ks["short"] if H <= 24 else ks["long"]
        g = g.copy()
        g["p_model"] = nb_bracket_probs(int(g.n_t.iloc[0]), float(g.mu.iloc[0]), k, list(zip(g.lo, g.hi)))
        obs = g.px.notna()
        mass = g.px[obs].sum()
        g["mkt_ok"] = obs.mean() >= 0.5 and 0.8 <= mass <= 1.25
        pm = g.px.fillna(0.002).clip(0.001, 0.999)
        g["p_mkt"] = pm / pm.sum()
        lm, lk = np.log(g.p_model.clip(1e-4, 1)), np.log(g.p_mkt.clip(1e-4, 1))
        bl = np.exp(0.5 * lm + 0.5 * lk)
        g["p_blend"] = bl / bl.sum()
        out.append(g)
    return pd.concat(out)


def scores(df: pd.DataFrame, label: str) -> pd.DataFrame:
    d = df[df.mkt_ok]
    rows = []
    rng = np.random.default_rng(0)
    for H, g in d.groupby("H"):
        ev = g.groupby("slug").apply(lambda x: pd.Series({
            "ll_model": -np.log(x.loc[x.y == 1, "p_model"].clip(1e-4).sum() or 1e-4),
            "ll_mkt": -np.log(x.loc[x.y == 1, "p_mkt"].clip(1e-4).sum() or 1e-4),
            "ll_blend": -np.log(x.loc[x.y == 1, "p_blend"].clip(1e-4).sum() or 1e-4),
            "br_model": ((x.p_model - x.y) ** 2).sum(), "br_mkt": ((x.p_mkt - x.y) ** 2).sum()}),
            include_groups=False)
        diff = (ev.ll_model - ev.ll_mkt).values
        bs = [rng.choice(diff, len(diff)).mean() for _ in range(2000)]
        rows.append({"set": label, "H": H, "events": len(ev), "ll_model": ev.ll_model.mean(),
                     "ll_mkt": ev.ll_mkt.mean(), "ll_blend": ev.ll_blend.mean(), "d_ll": diff.mean(),
                     "d_lo": np.percentile(bs, 2.5), "d_hi": np.percentile(bs, 97.5),
                     "br_model": ev.br_model.mean(), "br_mkt": ev.br_mkt.mean()})
    return pd.DataFrame(rows)


def trades_pnl(df: pd.DataFrame, label: str, half_spread: float, edge: float = EDGE) -> pd.DataFrame:
    d = df[df.mkt_ok & df.px.notna() & (df.age_h <= 1)].copy()
    pr = d.px.clip(0.001, 0.999)
    ask = (pr + half_spread).clip(upper=0.999)
    bid = (pr - half_spread).clip(lower=0.001)
    buy_yes = d.p_model - ask - poly_fee(ask) >= edge
    buy_no = (1 - d.p_model) - (1 - bid) - poly_fee(1 - bid) >= edge
    t1 = d[buy_yes].assign(side="YES", cost=ask[buy_yes], pnl=lambda x: x.y - x.cost - poly_fee(x.cost))
    t2 = d[buy_no].assign(side="NO", cost=1 - bid[buy_no], pnl=lambda x: (1 - x.y) - x.cost - poly_fee(x.cost))
    t = pd.concat([t1, t2])
    rows = []
    rng = np.random.default_rng(1)
    for (H, side), g in list(t.groupby(["H", "side"])) + [((0, "ALL"), t)]:
        ev = g.groupby("slug").agg(pnl=("pnl", "sum"), cost=("cost", "sum"))
        if len(ev) < 3:
            continue
        r = ev.pnl.sum() / ev.cost.sum()
        bs = []
        for _ in range(1000):
            s = ev.sample(len(ev), replace=True, random_state=int(rng.integers(1e9)))
            bs.append(s.pnl.sum() / s.cost.sum())
        rows.append({"set": label, "H": H, "side": side, "n": len(g), "events": len(ev), "ret": r,
                     "lo": np.percentile(bs, 2.5), "hi": np.percentile(bs, 97.5), "pnl_per_contract": g.pnl.mean()})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--who", default="elon")
    ap.add_argument("--rebuild", action="store_true")
    a = ap.parse_args()
    path = ONC / f"bt_{a.who}.parquet"
    if a.rebuild or not path.exists():
        df = build(a.who)
        df.to_parquet(path)
    df = pd.read_parquet(path)
    # data-quality filter (addendum to the pre-registration, decided before looking at scores):
    # drop events where >5% of the posts in the trailing week before close were imported >6h late
    # (tracker outage / backfill: the point-in-time count is then wrong, which is a data issue, not alpha).
    posts = load_posts(a.who)
    lag_h = (posts.imported - posts.created).dt.total_seconds() / 3600
    bad = []
    for we in df.drop_duplicates("slug")[["slug", "we"]].itertuples():
        m = (posts.created >= we.we - pd.Timedelta("7D")) & (posts.created < we.we)
        if m.sum() == 0 or (lag_h[m] > 6).mean() > 0.05:
            bad.append(we.slug)
    print(f"data-quality filter drops {len(bad)} events: {bad[:8]}")
    df = df[~df.slug.isin(bad)]
    print(f"{df.slug.nunique()} events, {len(df)} bracket-rows; unmatched bracket slugs: "
          f"{df.px.isna().mean():.1%} rows without price")
    train = df[df.we < SPLIT]
    ks = {"short": fit_k(train[train.H <= 24]), "long": fit_k(train[train.H > 24])}
    print("k (train):", ks)
    df = add_model(df, ks)
    df["set"] = np.where(df.we < SPLIT, "train", "test")
    df.to_parquet(ONC / f"bt_{a.who}_scored.parquet")
    pd.set_option("display.width", 200)
    sc = pd.concat([scores(df[df.set == s], s) for s in ("train", "test")])
    print("\nLOG LOSS (realised bracket), per event; d_ll = model - market (negative = model better)")
    print(sc.round(3).to_string(index=False))
    hs = 0.005 if a.who == "elon" else 0.015
    tp = pd.concat([trades_pnl(df[df.set == s], s, hs) for s in ("train", "test")])
    print(f"\nTAKER rule edge>={EDGE}, half-spread {hs}, fee 0.01 p(1-p): return per $ (event-bootstrap CI)")
    print(tp.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
