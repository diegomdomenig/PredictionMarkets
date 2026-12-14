"""Intraday model: distribution of the final CLI high/low given observations so far + latest NBM run.

    .venv/Scripts/python models/weather/intraday.py      # writes data/weather/model_intraday.parquet

Target: j = final - L (high) or L - final (low), where L is the running max (min) so far in the LST climate day,
from hourly METAR T-groups (rounded half-up to whole F) and 6-hour max/min groups fully inside the day, using
only observations valid <= decision time - 10 min. j in {0..11, 12+}.
Features: decision hour, cur-L, NBM remaining-day extreme - L, NBM day max/min (earliest run of the day) - L,
cur - NBM(now) anomaly, season, station. Pooled HistGradientBoostingClassifier, train = 2025 (5-fold by date
for in-sample predictions), test = 2026 predicted by the model fitted on all of 2025.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import GroupKFold

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CLI_TZ, LST_OFFSET, WD, OW  # noqa: E402
from metar import half_up, load_obs  # noqa: E402
from nbm_model import load_cli, load_nbs  # noqa: E402

DECS_I = {"T2_07h": 7, "T3_11h": 11, "T4_14h": 14, "T5_17h": 17, "T6_20h": 20,
          **{f"h{h:02d}": h for h in (13, 15, 16, 18, 19, 21, 22, 23)}}
JMAX = 12
STATIONS = ["KNYC", "KMDW", "KMIA", "KAUS", "KLAX", "KDEN", "KPHL"]


def feats_station(icao: str) -> pd.DataFrame:
    off = LST_OFFSET[CLI_TZ[icao[1:]]]
    obs = load_obs(icao)
    obs = obs[~obs.speci | obs.tf.notna()]
    ov = obs.valid.astype("datetime64[ns, UTC]").values.astype("int64")
    nbs = load_nbs(icao)
    nbs["rt"] = nbs.runtime.values.astype("int64")
    runs = np.sort(nbs.rt.unique())
    by_run = {r: g for r, g in nbs.groupby("rt")}
    cli = load_cli(icao)
    cli = cli[cli.date >= "2025-01-01"]
    rows = []
    H = 3600 * 10**9
    for D, hi, lo in cli[["date", "high", "low"]].itertuples(index=False):
        t0 = (pd.Timestamp(D) - pd.Timedelta(hours=off)).tz_localize("UTC").value
        # earliest-morning NBM run (available by 05 LST) for the day's 12h max/min
        i0 = np.searchsorted(runs, t0 + 5 * H - 2 * H, side="right") - 1
        g0 = by_run[runs[i0]] if i0 >= 0 else None
        dD = pd.Timestamp(D).tz_localize("UTC")
        txn_max = txn_min = np.nan
        if g0 is not None:
            a = g0[g0.ftime == dD + pd.Timedelta(days=1)]
            b = g0[g0.ftime == dD + pd.Timedelta(hours=12)]
            txn_max = a.txn.iloc[0] if len(a) else np.nan
            txn_min = b.txn.iloc[0] if len(b) else np.nan
        for name, h in DECS_I.items():
            t = t0 + h * H
            j0, j1 = np.searchsorted(ov, t0, "left"), np.searchsorted(ov, t - H // 6, "right")
            o = obs.iloc[j0:j1]
            if len(o) < max(2, h // 2):
                continue
            Lh, Ll = half_up(o.tf.max()), half_up(o.tf.min())
            # 6-h groups reported at least 6 h after t0 cover periods inside the day
            o6 = o[(o.valid.values.astype("datetime64[ns]").astype("int64") >= t0 + 6 * H - H // 6)]
            if o6.max6f.notna().any():
                Lh = max(Lh, half_up(o6.max6f.max()))
            if o6.min6f.notna().any():
                Ll = min(Ll, half_up(o6.min6f.min()))
            cur = o.tf.iloc[-1]
            i = np.searchsorted(runs, t - 2 * H, side="right") - 1
            if i < 0:
                continue
            g = by_run[runs[i]]
            fv = g.ftime.values.astype("datetime64[ns]").astype("int64")
            rem = g[(fv > t) & (fv <= t0 + 24 * H)]
            k = np.argmin(np.abs(fv - t))
            rows.append({"icao": icao, "date": D, "dec": name, "hour": h, "y_hi": hi, "y_lo": lo, "Lh": Lh, "Ll": Ll,
                         "cur": cur, "rem_max": rem.tmp.max() if len(rem) else np.nan,
                         "rem_min": rem.tmp.min() if len(rem) else np.nan, "nbm_now": g.tmp.iloc[k],
                         "txn_max": txn_max, "txn_min": txn_min, "n_rem": len(rem)})
    return pd.DataFrame(rows)


def xy(f: pd.DataFrame, kind: str):
    doy = pd.to_datetime(f.date).dt.day_of_year.values
    st = f.icao.astype("category").cat.codes.values
    if kind == "high":
        L = f.Lh.values
        X = np.column_stack([f.hour, f.cur - L, f.rem_max - L, f.txn_max - L, f.cur - f.nbm_now,
                             np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25), st])
        j = f.y_hi.values - L
    else:
        L = f.Ll.values
        X = np.column_stack([f.hour, L - f.cur, L - f.rem_min, L - f.txn_min, f.nbm_now - f.cur,
                             np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25), st])
        j = L - f.y_lo.values
    return X, np.clip(j, 0, JMAX), L


def main():
    fs = []
    for icao in STATIONS:
        if (WD / "iem" / "asos" / f"{icao}.parquet").exists() and (WD / "iem" / "nbs" / f"{icao}.parquet").exists():
            fs.append(feats_station(icao))
            print(icao, len(fs[-1]), flush=True)
    f = pd.concat(fs, ignore_index=True)
    f["date"] = pd.to_datetime(f.date)
    f.to_parquet(OW / "intraday_feats.parquet", index=False)
    out = []
    for kind in ("high", "low"):
        X, j, L = xy(f, kind)
        neg = (j < 0).mean()
        j = np.maximum(j, 0).astype(int)
        tr = (f.date <= "2025-12-31").values
        P = np.zeros((len(f), JMAX + 1))
        mk = lambda: HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=15,
                                                    min_samples_leaf=40, categorical_features=[7], random_state=0)
        gk = GroupKFold(n_splits=5)
        idx = np.where(tr)[0]
        for a, b in gk.split(idx, groups=f.date.values[idx]):
            m = mk().fit(X[idx[a]], j[idx[a]])
            P[np.ix_(idx[b], m.classes_)] = m.predict_proba(X[idx[b]])
        m = mk().fit(X[tr], j[tr])
        P[np.ix_(np.where(~tr)[0], m.classes_)] = m.predict_proba(X[~tr])
        o = f[["icao", "date", "dec"]].copy()
        o["kind"], o["L"] = kind, L
        for k in range(JMAX + 1):
            o[f"p{k}"] = P[:, k]
        o["j"] = j
        out.append(o)
        te = ~tr
        ll = -np.log(np.clip(P[np.arange(len(j)), j], 1e-6, None))
        print(f"{kind}: share final beyond running extreme wrong side {neg:.3%}; test log-score by dec:")
        print(pd.DataFrame({"dec": f.dec, "ll": ll, "te": te, "j0": j == 0}).groupby(["dec", "te"]).agg(
            ll=("ll", "mean"), p_set=("j0", "mean")).round(3).to_string())
    pd.concat(out, ignore_index=True).to_parquet(OW / "model_intraday_raw.parquet", index=False)


if __name__ == "__main__" and len(sys.argv) == 1:
    main()


# ---------------------------------------------------------------- parametric censored model (used downstream)
from scipy.optimize import minimize  # noqa: E402
from scipy.stats import norm  # noqa: E402


def _design_param(f: pd.DataFrame, kind: str):
    sgn = 1.0 if kind == "high" else -1.0
    L = (f.Lh if kind == "high" else f.Ll).values.astype(float)
    cur = f.cur.values.astype(float)
    rem = (f.rem_max if kind == "high" else f.rem_min).values.astype(float)
    txn = (f.txn_max if kind == "high" else f.txn_min).values.astype(float)
    rem = np.where(np.isnan(rem), cur, rem)
    txn = np.where(np.isnan(txn), rem, txn)
    anom = cur - f.nbm_now.values.astype(float)
    st = pd.get_dummies(f.icao).values.astype(float)
    # work in "signed" space so a low is a max of -T
    X = np.column_stack([st, sgn * rem, sgn * txn, sgn * anom, sgn * cur])
    return X, sgn * L


def _probs(theta, X, sL, y=None, kmax=None):
    k = X.shape[1]
    mu = X @ theta[:k]
    s = np.exp(theta[k])
    if y is not None:
        sy = y
        p_at = norm.cdf((sL + 0.5 - mu) / s)
        p_above = norm.cdf((sy + 0.5 - mu) / s) - norm.cdf((sy - 0.5 - mu) / s)
        return np.where(sy <= sL, p_at, p_above)
    return mu, s


def fit_param(f: pd.DataFrame, kind: str, train_end="2025-12-31"):
    """Per decision time: final (signed) = max(L, R), R ~ N(X theta, s). Returns frame of (mu, s, L) per row."""
    out = []
    for dec, g in f.groupby("dec"):
        X, sL = _design_param(g, kind)
        y = (g.y_hi if kind == "high" else -g.y_lo).values.astype(float)
        ok = ~np.isnan(X).any(1) & ~np.isnan(y) & ~np.isnan(sL)
        tr = ok & (g.date <= train_end).values
        nst = X.shape[1] - 4
        th0 = np.r_[np.zeros(nst), 0.5, 0.3, 0.3, 0.2, np.log(2.0)]
        nll = lambda th: -np.sum(np.log(np.clip(_probs(th, X[tr], sL[tr], y[tr]), 1e-9, None)))
        r = minimize(nll, th0, method="L-BFGS-B")
        mu, s = _probs(r.x, X, sL)
        o = g[["icao", "date", "dec"]].copy()
        o["kind"], o["mu_s"], o["s"], o["L_s"], o["y_s"], o["ok"] = kind, mu, s, sL, y, ok
        out.append(o[ok])
        te = ok & ~tr
        llt = -np.log(np.clip(_probs(r.x, X[te], sL[te], y[te]), 1e-9, None)).mean()
        lltr = -np.log(np.clip(_probs(r.x, X[tr], sL[tr], y[tr]), 1e-9, None)).mean()
        print(f"  {kind} {dec}: sigma {s:.2f} | log-score train {lltr:.3f} test {llt:.3f} | coef rem,txn,anom,cur "
              f"{np.round(r.x[nst:nst+4], 2)}", flush=True)
    return pd.concat(out, ignore_index=True)


def bracket_prob_param(mu_s, s, L_s, lo, hi, kind):
    """P(lo <= final <= hi) where signed final = max(L_s, R), R ~ N(mu_s, s); lo/hi in real degrees."""
    if kind == "low":
        lo, hi = -hi, -lo
    lo = np.maximum(lo, L_s)          # values below the running extreme are impossible
    up = np.where(np.isinf(hi), 1.0, norm.cdf((hi + 0.5 - mu_s) / s))
    dn = np.where(lo <= L_s, 0.0, norm.cdf((lo - 0.5 - mu_s) / s))
    p = np.where(hi < L_s, 0.0, up - dn)
    return np.clip(p, 0, 1)


def main_param():
    f = pd.read_parquet(OW / "intraday_feats.parquet")
    res = pd.concat([fit_param(f, k) for k in ("high", "low")], ignore_index=True)
    res.to_parquet(OW / "model_intraday.parquet", index=False)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "param":
    main_param()
