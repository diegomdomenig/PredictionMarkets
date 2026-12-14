"""Point-in-time NBM (NBS text) features and an EMOS-style predictive distribution for the CLI daily high/low.

    .venv/Scripts/python models/weather/nbm_model.py            # fit on 2025, score 2026, write data/weather/model_probs.parquet

Model (per station x kind x decision time), fitted by maximum likelihood on train (2025) event dates:
    value ~ Normal(mu, sigma) discretised to whole degrees F
    mu    = a + b * txn + c * (tmp3_extreme - txn) + seasonal (sin/cos day-of-year)
    sigma = exp(d + e * log(xnd + 1))
where txn/xnd are NBM's 12-h max (min) and its standard deviation, tmp3_extreme is the max (min) of NBM's
3-hourly temperatures inside the LST climate day. Only runs with runtime + 2 h <= decision time are used.
Decision times without an NBM max/min for the day (later in the day) fall back to tmp3 features only.

Intraday decisions add observations (see intraday.py); this file handles the pre-day decision times.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CLI_TZ, LST_OFFSET, WD, OW  # noqa: E402

AVAIL_LAG_H = 2
DECS = {"T0_D-1_11h": -13, "T1_D-1_16h": -8, "T2_07h": 7}


def load_nbs(icao: str) -> pd.DataFrame:
    d = pd.read_parquet(WD / "iem" / "nbs" / f"{icao}.parquet")
    d["runtime"] = pd.to_datetime(d.runtime).dt.tz_localize("UTC").astype("datetime64[ns, UTC]")
    d["ftime"] = pd.to_datetime(d.ftime).dt.tz_localize("UTC").astype("datetime64[ns, UTC]")
    return d


def load_cli(icao: str) -> pd.DataFrame:
    c = pd.read_parquet(WD / "iem" / "cli" / f"{icao}.parquet")
    c["date"] = pd.to_datetime(c.valid)
    return c[["date", "high", "low"]].dropna()


def features(icao: str, dates: pd.DatetimeIndex, decs: dict[str, int] = DECS) -> pd.DataFrame:
    cli = icao[1:]
    off = LST_OFFSET[CLI_TZ[cli]]
    nbs = load_nbs(icao)
    nbs["rt_ns"] = nbs.runtime.astype("int64")
    runs = np.sort(nbs.rt_ns.unique())
    by_run = {r: g for r, g in nbs.groupby("rt_ns")}
    rows = []
    for D in dates:
        t0 = (pd.Timestamp(D) - pd.Timedelta(hours=off)).tz_localize("UTC")   # LST midnight in UTC
        for name, h in decs.items():
            t = t0 + pd.Timedelta(hours=h)
            i = np.searchsorted(runs, (t - pd.Timedelta(hours=AVAIL_LAG_H)).value, side="right") - 1
            if i < 0:
                continue
            run = pd.Timestamp(runs[i], tz="UTC")
            if t - run > pd.Timedelta(hours=14):
                continue
            g = by_run[runs[i]]
            gt = g[g.txn.notna()]
            dD = pd.Timestamp(D).tz_localize("UTC")
            r_max = gt[gt.ftime == dD + pd.Timedelta(days=1)]
            r_min = gt[gt.ftime == dD + pd.Timedelta(hours=12)]
            # the 12-h max/min drops out of runs issued after its period starts: fall back to older runs
            for back in (1, 2, 3):
                if (len(r_max) and len(r_min)) or i - back < 0:
                    break
                gb = by_run[runs[i - back]]
                gb = gb[gb.txn.notna()]
                if not len(r_max):
                    r_max = gb[gb.ftime == dD + pd.Timedelta(days=1)]
                if not len(r_min):
                    r_min = gb[gb.ftime == dD + pd.Timedelta(hours=12)]
            r_min2 = gt[gt.ftime == dD + pd.Timedelta(days=1, hours=12)]
            inday = g[(g.ftime >= t0) & (g.ftime <= t0 + pd.Timedelta(hours=24))]
            rows.append({
                "date": pd.Timestamp(D), "dec": name, "run": run, "lead_h": (t0 + pd.Timedelta(hours=15) - run).total_seconds() / 3600,
                "txn_max": r_max.txn.iloc[0] if len(r_max) else np.nan, "xnd_max": r_max.xnd.iloc[0] if len(r_max) else np.nan,
                "txn_min": r_min.txn.iloc[0] if len(r_min) else np.nan, "xnd_min": r_min.xnd.iloc[0] if len(r_min) else np.nan,
                "txn_min2": r_min2.txn.iloc[0] if len(r_min2) else np.nan,
                "tmp3_max": inday.tmp.max() if len(inday) else np.nan, "tmp3_min": inday.tmp.min() if len(inday) else np.nan,
                "tmp_end": inday.tmp.iloc[-1] if len(inday) else np.nan, "n3": len(inday),
            })
    f = pd.DataFrame(rows)
    f["icao"] = icao
    return f


def design(f: pd.DataFrame, kind: str):
    doy = f.date.dt.day_of_year.values
    s, c = np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)
    if kind == "high":
        base = f.txn_max.values
        ext = f.tmp3_max.values
        sd = f.xnd_max.values
    else:
        base = np.where(np.isnan(f.txn_min.values), f.tmp3_min.values, np.minimum(f.txn_min.values, f.tmp_end.values))
        ext = f.tmp3_min.values
        sd = f.xnd_min.values
    sd = np.where(np.isnan(sd), 2.0, sd)
    X = np.column_stack([np.ones_like(base), base, ext - base, s, c])
    Z = np.column_stack([np.ones_like(base), np.log(sd + 1)])
    return X, Z, base


def nll(theta, X, Z, y):
    k = X.shape[1]
    mu = X @ theta[:k]
    sig = np.exp(Z @ theta[k:])
    p = norm.cdf((y + 0.5 - mu) / sig) - norm.cdf((y - 0.5 - mu) / sig)
    return -np.sum(np.log(np.clip(p, 1e-9, None)))


def fit(X, Z, y):
    k = X.shape[1]
    th0 = np.zeros(k + Z.shape[1])
    th0[1] = 1.0
    th0[k] = np.log(2.5)
    r = minimize(nll, th0, args=(X, Z, y), method="L-BFGS-B")
    return r.x


def predict(theta, X, Z):
    k = X.shape[1]
    return X @ theta[:k], np.exp(Z @ theta[k:])


def bracket_prob(mu, sig, lo, hi):
    """P(lo <= round(value) <= hi) with whole-degree discretisation; lo/hi may be +-inf."""
    up = np.where(np.isinf(hi), 1.0, norm.cdf((hi + 0.5 - mu) / sig))
    dn = np.where(np.isinf(lo), 0.0, norm.cdf((lo - 0.5 - mu) / sig))
    return up - dn


def build(stations: list[str], train_end="2025-12-31"):
    out = []
    for icao in stations:
        if not (WD / "iem" / "nbs" / f"{icao}.parquet").exists():
            continue
        cli = load_cli(icao)
        dates = pd.DatetimeIndex(cli.date[(cli.date >= "2025-01-01")])
        f = features(icao, dates).merge(cli, on="date")
        for kind in ("high", "low"):
            for dec, g in f.groupby("dec"):
                X, Z, base = design(g, kind)
                y = g[kind].values.astype(float)
                ok = ~np.isnan(X).any(1)
                tr = ok & (g.date <= train_end).values
                if tr.sum() < 100:
                    continue
                th = fit(X[tr], Z[tr], y[tr])
                mu, sig = predict(th, X, Z)
                o = g[["date", "dec", "run", "lead_h"]].copy()
                o["icao"], o["kind"], o["mu"], o["sig"], o["y_val"], o["nbm"] = icao, kind, mu, sig, y, base
                o = o[ok]
                out.append(o)
                te = ok & (g.date > train_end).values
                mae_n = np.nanmean(np.abs(y[te] - base[te]))
                mae_m = np.nanmean(np.abs(y[te] - mu[te]))
                print(f"{icao} {kind} {dec}: train n={tr.sum()} test n={te.sum()} | MAE raw NBM {mae_n:.2f} EMOS {mae_m:.2f}"
                      f" | mean sigma {np.mean(sig[te]):.2f} | PIT-cover80 {np.mean(np.abs(y[te]-mu[te]) < 1.2816*sig[te]):.2f}")
    res = pd.concat(out, ignore_index=True)
    res.to_parquet(OW / "model_pre.parquet", index=False)
    return res


def adaptive(dates, y, base, xnd, hl, c, known_lag_days=2):
    """Decaying-average bias correction (operational-MOS style): bias and error variance are EWMAs of
    past (y - base) over days <= D - known_lag_days (CLI for D-2 is published by the D-1 afternoon)."""
    s = pd.Series(y - base, index=pd.DatetimeIndex(dates)).sort_index()
    s = s[~s.index.duplicated()].asfreq("D")
    b = s.ewm(halflife=hl, min_periods=10, ignore_na=True).mean().shift(known_lag_days)
    v = ((s - s.ewm(halflife=hl, min_periods=10, ignore_na=True).mean()) ** 2).ewm(halflife=hl, min_periods=10, ignore_na=True).mean().shift(known_lag_days)
    bias = b.reindex(pd.DatetimeIndex(dates)).values
    sd = np.sqrt(v.reindex(pd.DatetimeIndex(dates)).values)
    med = np.nanmedian(xnd) if np.isfinite(xnd).any() else 2.0
    xs = np.where(np.isnan(xnd), med, xnd)
    sig = c * np.sqrt(0.5 * sd ** 2 + 0.5 * xs ** 2)
    sig = np.where(np.isnan(sig), np.nan, np.maximum(0.8, sig))
    return base + bias, sig


def ll_int(y, mu, sig):
    p = norm.cdf((y + 0.5 - mu) / sig) - norm.cdf((y - 0.5 - mu) / sig)
    return np.log(np.clip(p, 1e-6, None))


def build_adaptive(stations: list[str], train_end="2025-12-31", decs=DECS, tag="pre"):
    out = []
    for icao in stations:
        if not (WD / "iem" / "nbs" / f"{icao}.parquet").exists():
            continue
        cli = load_cli(icao)
        dates = pd.DatetimeIndex(cli.date[(cli.date >= "2025-01-01")])
        f = features(icao, dates, decs).merge(cli, on="date")
        for kind in ("high", "low"):
            for dec, g in f.groupby("dec"):
                g = g.sort_values("date")
                _, _, base = design(g, kind)
                xnd = (g.xnd_max if kind == "high" else g.xnd_min).values.astype(float)
                y = g[kind].values.astype(float)
                ok = ~np.isnan(base)
                if ok.sum() < 150:
                    continue
                tr = (g.date <= train_end).values
                best = None
                for hl in (10, 20, 40, 80):
                    for c in (0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.25, 1.4, 1.6):
                        mu, sig = adaptive(g.date[ok], y[ok], base[ok], xnd[ok], hl, c)
                        m = tr[ok] & ~np.isnan(mu) & ~np.isnan(sig)
                        L = ll_int(y[ok][m], mu[m], sig[m]).mean()
                        if best is None or L > best[0]:
                            best = (L, hl, c)
                _, hl, c = best
                mu, sig = adaptive(g.date[ok], y[ok], base[ok], xnd[ok], hl, c)
                o = g[ok][["date", "dec", "run", "lead_h"]].copy()
                o["icao"], o["kind"], o["mu"], o["sig"], o["y_val"], o["nbm"] = icao, kind, mu, sig, y[ok], base[ok]
                o = o[~np.isnan(o.mu) & ~np.isnan(o.sig)]
                out.append(o)
                te = o.date > train_end
                print(f"{icao} {kind} {dec}: hl={hl} c={c} | test MAE raw {np.mean(np.abs(o.y_val-o.nbm)[te]):.2f} "
                      f"adaptive {np.mean(np.abs(o.y_val-o.mu)[te]):.2f} | sigma {o.sig[te].mean():.2f} | "
                      f"cover80 {np.mean((np.abs(o.y_val-o.mu) < 1.2816*o.sig)[te]):.2f} | test ll {ll_int(o.y_val[te], o.mu[te], o.sig[te]).mean():.3f}",
                      flush=True)
    res = pd.concat(out, ignore_index=True)
    res.to_parquet(OW / f"model_{tag}.parquet", index=False)
    return res


if __name__ == "__main__":
    st = sys.argv[1:] or ["KNYC", "KMDW", "KMIA", "KAUS", "KLAX", "KDEN", "KPHL"]
    build_adaptive(st)
