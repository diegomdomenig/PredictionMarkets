"""Shared helpers for the makers-horizon paper: paths, sample, ex-ante horizon anchor, quote panel, estimators,
bootstrap, figure style. Every script in this folder imports from here.

Data sources (read-only):
  data/structure/universe.parquet, sample.parquet, candles60/, trades/, trades_meta.csv   (project deep dive)
  papers/makers-horizon/data/topup_sample.parquet, candles60/, trades/, trades_meta.csv     (2024-25 top-up, topup.py)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

PAPER = Path(__file__).resolve().parents[1]
ROOT = PAPER.parents[1]
SRC = ROOT / "data" / "structure"
TOP = PAPER / "data"
FIG = PAPER / "figures"
TAB = PAPER / "tables"
CACHE = PAPER / "data" / "cache"
for d in (FIG, TAB, CACHE):
    d.mkdir(parents=True, exist_ok=True)

SPLIT = pd.Timestamp("2026-01-01", tz="UTC")
H = {"1h": 1 / 24, "6h": 0.25, "1d": 1, "3d": 3, "1w": 7, "2w": 14, "1m": 30, "3m": 91, "6m": 182, "12m": 365}
HLAB = list(H)
TAKER, MAKER = 0.07, 0.0175
CATS = ["Climate and Weather", "Commodities", "Crypto", "Economics", "Elections", "Entertainment", "Financials",
        "Mentions", "Other", "Politics", "Science and Technology", "Sports futures"]
SHORT_SPORTS = "Sports short-dated"     # game props, quarter lines, single matches, tournaments, NFL pre-packs
PERIODS = {"train": "2024\u201325", "test": "2026"}   # internal codes kept from the analysis plan; labels in the paper
INTEREST_START = pd.Timestamp("2024-10-10", tz="UTC")   # Kalshi starts paying interest on open positions
MAKER_QUAD_START = pd.Timestamp("2025-07-08", tz="UTC")  # first fee schedule with the 0.0175 quadratic maker fee
CATSHORT = {"Climate and Weather": "Weather", "Commodities": "Commodities", "Crypto": "Crypto",
            "Economics": "Economics", "Elections": "Elections", "Entertainment": "Entertainment",
            "Financials": "Financials", "Mentions": "Mentions", "Other": "Other", "Politics": "Politics",
            "Science and Technology": "Sci/Tech", "Sports futures": "Sports futures", SHORT_SPORTS: "Sports short-dated"}


def candle_glob() -> list[str]:
    g = [f"{SRC.as_posix()}/candles60/*.parquet"]
    if list((TOP / "candles60").glob("*.parquet")):
        g.append(f"{(TOP / 'candles60').as_posix()}/*.parquet")
    return g


def trade_glob() -> list[str]:
    g = [f"{SRC.as_posix()}/trades/*.parquet"]
    if list((TOP / "trades").glob("*.parquet")):
        g.append(f"{(TOP / 'trades').as_posix()}/*.parquet")
    return g


def sql_list(globs: list[str]) -> str:
    return "[" + ", ".join(f"'{g}'" for g in globs) + "]"


def epoch_s(x) -> pd.Series:
    return pd.to_datetime(x, utc=True, format="ISO8601").dt.as_unit("s").astype("int64")


def series_buffer() -> pd.Series:
    """Structural settlement buffer per series: median (E - close_time) over NO-resolved markets (which run to
    their deadline). Uses no market's own outcome; E = expected_expiration_time (not moved by an early close)."""
    u = pd.read_parquet(SRC / "universe.parquet", columns=["series", "result", "E", "close_time"])
    no = u[u.result == "no"]
    return ((no.E - no.close_time).dt.total_seconds().clip(lower=0)).groupby(no.series).median()


def recat(df: pd.DataFrame) -> pd.Series:
    """Sports 'futures' in the universe include game props, quarter lines, single matches, short tournaments and NFL
    pre-packaged parlays. Keep as 'Sports futures' only markets with a scheduled life of at least 30 days that are not
    pre-packs; everything else is 'Sports short-dated' (reported separately, excluded from pooled results)."""
    life = (df.E - df.open_time).dt.total_seconds() / 86400
    short = (df.cat == "Sports futures") & ((life < 30) | df.series.str.contains("PREPACK|SGP|PARLAY|MVE"))
    return pd.Series(np.where(short, SHORT_SPORTS, df.cat), index=df.index)


def event_types(u: pd.DataFrame | None = None) -> pd.Series:
    """Event structure from the universe: single (one market), ladder (thresholds), bracket (mutually exclusive
    ranges), multi (other multi-market events, mostly multi-candidate / custom)."""
    if u is None:
        u = pd.read_parquet(SRC / "universe.parquet", columns=["event_ticker", "strike_type"])
    g = u.groupby("event_ticker").agg(n=("strike_type", "size"),
                                      thr=("strike_type", lambda x: x.isin(["greater", "greater_or_equal", "less",
                                                                             "less_or_equal"]).mean()),
                                      btw=("strike_type", lambda x: (x == "between").mean()))
    t = np.select([g.n == 1, g.thr >= 0.5, g.btw >= 0.5], ["single", "ladder", "bracket"], "multi")
    return pd.Series(t, index=g.index)


def load_sample(include_topup: bool = True, include_short_sports: bool = False) -> pd.DataFrame:
    """Sample of settled markets. Period of a MARKET (Table 1, weights) is defined ex ante by the scheduled end A;
    quote- and trade-based exhibits re-define the period by quote / trade time (see quote_panel, s4, s5).
    Top-up eligibility is made ex ante: top-up events whose scheduled expiration E is in 2026 are dropped (the draw
    used close_time < 2026, which is outcome-dependent)."""
    s = pd.read_parquet(SRC / "sample.parquet").assign(stratum="main")
    if include_topup and (TOP / "topup_sample.parquet").exists():
        t = pd.read_parquet(TOP / "topup_sample.parquet")
        t = t[[c for c in s.columns if c in t.columns]]
        late = t.groupby("event_ticker").E.transform("max") >= SPLIT
        t = t[~late]
        s = pd.concat([s, t], ignore_index=True)
    s = s.drop_duplicates("ticker")
    buf = series_buffer()
    s["buffer_s"] = s.series.map(buf).fillna(0)
    s["A"] = s.E - pd.to_timedelta(s.buffer_s, unit="s")       # ex-ante scheduled end
    s["split"] = np.where(s.A < SPLIT, "train", "test")
    s["cat"] = recat(s)
    if not include_short_sports:
        s = s[s.cat != SHORT_SPORTS]
    s["etype"] = s.event_ticker.map(event_types()).fillna("single")
    s["yes"] = (s.result == "yes").astype(int)
    s["fee_mult"] = s.fee_multiplier.astype(float)
    s["mfee"] = np.where(s.fee_type.str.contains("maker"), MAKER * s.fee_mult, 0.0)
    s["tfee"] = TAKER * s.fee_mult
    return s.reset_index(drop=True)


def fee_history() -> pd.DataFrame:
    """Documented series fee changes (GET /series/fee_changes?show_historical=true, fetched once, stored in
    data/raw/fee_changes.json). Records start in Sept 2025."""
    import json
    f = TOP / "raw" / "fee_changes.json"
    r = pd.DataFrame(json.loads(f.read_text())["series_fee_change_arr"])
    r["ts"] = epoch_s(r.scheduled_ts)
    return r.rename(columns={"series_ticker": "series"})[["series", "ts", "fee_type", "fee_multiplier"]]


def fees_at(series: pd.Series, ts: pd.Series, fee_type: pd.Series, fee_mult: pd.Series, mode: str = "history"):
    """Taker and maker fee coefficients in force at time ts (epoch seconds) for each row.
    mode 'history' (baseline): documented fee changes where they exist; before a series' first documented change it
      is assumed to be quadratic, multiplier 1, no maker fee; series that charge makers today but have no documented
      change are assumed to have charged the 0.0175 quadratic maker fee from MAKER_QUAD_START (first fee schedule
      containing it; a flat 0.25c maker fee on some series from about April 2025 is ignored).
    mode 'current': today's fee type and multiplier applied to every trade (the earlier version of this paper).
    mode 'nomaker': current taker fees, no maker fees."""
    cur_m = np.where(fee_type.str.contains("maker").values, MAKER * fee_mult.values.astype(float), 0.0)
    cur_t = TAKER * fee_mult.values.astype(float)
    if mode == "current":
        return cur_t, cur_m
    if mode == "nomaker":
        return cur_t, np.zeros(len(series))
    h = fee_history()
    d = pd.DataFrame({"series": series.values, "ts": np.asarray(ts, dtype="int64"), "i": np.arange(len(series))})
    tf, mf = cur_t.copy(), cur_m.copy()
    has = d.series.isin(set(h.series)).values
    # series with documented history: state = last record at or before ts; before the first record: default state
    dd = d[has].sort_values("ts")
    hh = h.sort_values("ts")
    j = pd.merge_asof(dd, hh, on="ts", by="series", direction="backward")
    st = j.fee_type.fillna("quadratic")
    mu = j.fee_multiplier.fillna(1.0).astype(float)
    tf[j.i.values] = TAKER * mu.values
    mf[j.i.values] = np.where(st.str.contains("maker").values, MAKER * mu.values, 0.0)
    # undocumented maker-fee series: no maker fee before MAKER_QUAD_START
    early = (~has) & (d.ts.values < int(MAKER_QUAD_START.timestamp()))
    mf[early] = 0.0
    return tf, mf


def _pps_incl(w: np.ndarray, n: int) -> np.ndarray:
    """First-order inclusion probabilities of a size-n draw proportional to w without replacement (capped at 1)."""
    pi = np.zeros_like(w, dtype=float)
    fixed = np.zeros(len(w), bool)
    for _ in range(len(w) + 1):
        rem = n - fixed.sum()
        free = ~fixed
        if rem <= 0 or not free.any():
            break
        p = rem * w[free] / w[free].sum()
        if (p <= 1).all():
            pi[free] = p
            break
        idx = np.where(free)[0][p > 1]
        fixed[idx] = True
    pi[fixed] = 1.0
    return pi


def inclusion_weights(s: pd.DataFrame) -> pd.Series:
    """Approximate inverse inclusion-probability weight for every sampled market, relative to the truncated
    eligible universe (volume >= 100). Event level: probability-proportional-to-size approximation of the
    Efraimidis-Spirakis draw with weight 1 + ln(1 + life), conditional on the realised number of sampled events per
    series, for the original draw and (for 2024-25 events) the top-up draw, combined as p0 + (1 - p0) p1.
    Market level: min(4, N_e) / N_e. Returns 1 / probability (indexed like s)."""
    u = pd.read_parquet(SRC / "universe.parquet", columns=["ticker", "event_ticker", "series", "volume", "life_d",
                                                           "close_time"])
    el = u[u.volume >= 100]
    ev = el.groupby(["series", "event_ticker"]).agg(life=("life_d", "max"), close=("close_time", "max")).reset_index()
    ev["w"] = 1 + np.log1p(ev.life.clip(lower=0))
    s0 = pd.read_parquet(SRC / "sample.parquet")
    n0 = s0.groupby("series").event_ticker.nunique()
    ev["p0"] = 0.0
    for sr, g in ev.groupby("series"):
        if sr in n0.index:
            ev.loc[g.index, "p0"] = _pps_incl(g.w.values, int(n0[sr]))
    ev["p1"] = 0.0
    if (TOP / "topup_sample.parquet").exists():
        t = pd.read_parquet(TOP / "topup_sample.parquet")
        n1 = t.groupby("series").event_ticker.nunique()
        el1 = ev[(ev.close < SPLIT) & ~ev.event_ticker.isin(set(s0.event_ticker))]
        for sr, g in el1.groupby("series"):
            if sr in n1.index:
                ev.loc[g.index, "p1"] = _pps_incl(g.w.values, int(n1[sr]))
    ev["pe"] = ev.p0 + (1 - ev.p0) * ev.p1
    Ne = el.groupby("event_ticker").size()
    pe = ev.set_index("event_ticker").pe.reindex(s.event_ticker).values
    ne = Ne.reindex(s.event_ticker).values.astype(float)
    pm = np.minimum(4, ne) / ne
    w = 1 / (pe * pm)
    return pd.Series(np.where(np.isfinite(w) & (w > 0), w, np.nan), index=s.index)


def trades_meta() -> pd.DataFrame:
    ms = [pd.read_csv(SRC / "trades_meta.csv")]
    if (TOP / "trades_meta.csv").exists():
        ms.append(pd.read_csv(TOP / "trades_meta.csv"))
    m = pd.concat(ms).drop_duplicates("ticker", keep="last")
    m["oldest_ts"] = epoch_s(m.oldest.fillna("2100-01-01T00:00:00Z"))
    return m


def quote_panel(anchor: str = "A", s: pd.DataFrame | None = None, horizons: dict | None = None) -> pd.DataFrame:
    """One row per (market, horizon): last hourly candle whose period END <= t (fully known at t), two-sided
    (bid > 0, ask < 1, ask > bid), age <= 2h for h < 1d else <= 24h. t = anchor - h; market must be open at t
    (t >= open + 1h and t < close_time). anchor 'A' = ex-ante scheduled end, 'close' = close_time (leaky)."""
    import duckdb
    s = load_sample() if s is None else s
    horizons = H if horizons is None else horizons
    anc = s.A if anchor == "A" else (s.E if anchor == "E" else s.close_time)
    rows = []
    for name, d in horizons.items():
        t = anc - pd.to_timedelta(d, unit="D")
        ok = (t >= s.open_time + pd.Timedelta(hours=1)) & (t < s.close_time)
        rows.append(s[ok].assign(h=name, h_days=d, t=epoch_s(t[ok])))
    q = pd.concat(rows, ignore_index=True)
    con = duckdb.connect()
    con.execute("set threads to 3")
    con.execute("set memory_limit='2GB'")
    con.register("q", q[["ticker", "h", "t"]])
    c = con.execute(f"""
        with c as (select ticker, ts, bid_c / 1e4 as bid, ask_c / 1e4 as ask
                   from read_parquet({sql_list(candle_glob())})
                   where bid_c > 0 and ask_c < 10000 and ask_c > bid_c)
        select q.ticker, q.h, c.bid, c.ask, q.t - c.ts as age
        from q asof left join c on q.ticker = c.ticker and c.ts <= q.t""").df()
    q = q.merge(c, on=["ticker", "h"], how="left")
    maxage = np.where(q.h_days < 1, 2 * 3600, 24 * 3600)
    q = q[q.bid.notna() & (q.age <= maxage)].copy()
    q["mid"] = (q.bid + q.ask) / 2
    q["spread"] = q.ask - q.bid
    q["days_to_settle"] = (epoch_s(q.settlement_ts) - q.t) / 86400
    q["days_to_E"] = (epoch_s(q.E) - q.t) / 86400            # scheduled (outcome-independent) holding period
    q["split"] = np.where(q.t < SPLIT.timestamp(), "train", "test")   # period by quote (decision) time
    q["h"] = pd.Categorical(q.h, list(horizons), ordered=True)
    return q


# ----------------------------------------------------------------------------------------------- estimators
def logit_fit(x: np.ndarray, y: np.ndarray, w=None, iters=30):
    X = np.column_stack([np.ones_like(x), x])
    w = np.ones_like(x) if w is None else w
    beta = np.array([0.0, 1.0])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(X @ beta)))
        g = X.T @ (w * (y - p))
        Hm = (X * (w * p * (1 - p))[:, None]).T @ X
        try:
            step = np.linalg.solve(Hm, g)
        except np.linalg.LinAlgError:
            return np.array([np.nan, np.nan])
        beta = beta + step
        if np.abs(step).max() < 1e-9:
            break
    return beta


def event_index(ev: np.ndarray):
    codes, uniq = pd.factorize(ev)
    order = np.argsort(codes, kind="stable")
    bounds = np.searchsorted(codes[order], np.arange(len(uniq) + 1))
    return [order[bounds[i]:bounds[i + 1]] for i in range(len(uniq))]


def calib(g: pd.DataFrame, reps: int, rng, w=None) -> dict:
    """Calibration of the mid: logit P(yes) = a + b logit(mid); YES premium = mean(mid - outcome) in points.
    95% CIs: bootstrap over events (whole events resampled)."""
    m = g.mid.clip(0.01, 0.99).values
    x, y = np.log(m / (1 - m)), g.yes.values.astype(float)
    w = np.ones_like(x) if w is None else np.asarray(w, float)
    a, b = logit_fit(x, y, w)
    prem = np.average(m - y, weights=w)
    idx = event_index(g.event_ticker.values)
    bs = []
    for _ in range(reps):
        ii = np.concatenate([idx[i] for i in rng.integers(0, len(idx), len(idx))])
        aa, bb = logit_fit(x[ii], y[ii], w[ii])
        bs.append((aa, bb, np.average(m[ii] - y[ii], weights=w[ii])))
    bs = np.array(bs)
    ok = np.isfinite(bs).all(1) & (np.abs(bs[:, 1]) < 50)
    nfail = int((~ok).sum())
    bs = bs[ok]
    qq = lambda j, p: np.quantile(bs[:, j], p) if len(bs) else np.nan  # noqa: E731
    return dict(n=len(g), events=len(idx), a=a, a_lo=qq(0, .025), a_hi=qq(0, .975), b=b, b_lo=qq(1, .025),
                b_hi=qq(1, .975), prem=prem, prem_lo=qq(2, .025), prem_hi=qq(2, .975),
                p_b_gt1=np.mean(bs[:, 1] <= 1) if len(bs) else np.nan, fail=nfail / reps,
                brier=np.average((m - y) ** 2, weights=w), mid=np.average(m, weights=w), ybar=np.average(y, weights=w))


def ratio_boot(e: np.ndarray, rng, reps=500):
    """e: (events x 2) array of (pnl, cost) sums; CI for sum(pnl)/sum(cost), resampling events."""
    if len(e) < 2:
        return np.nan, np.nan
    k = rng.integers(0, len(e), (reps, len(e)))
    r = e[k, 0].sum(1) / e[k, 1].sum(1)
    return tuple(np.quantile(r, [0.025, 0.975]))


def band_maker(q):
    return pd.cut(q, [0, 0.05, 0.15, 0.3, 0.5, 0.7, 0.85, 0.95, 1],
                  labels=["<5", "5-15", "15-30", "30-50", "50-70", "70-85", "85-95", "95+"])


# ----------------------------------------------------------------------------------------------- figure style
PALETTE = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000", "#F0E442"]
MARKERS = ["o", "s", "^", "D", "v", "P", "X", "*"]


def style():
    import matplotlib as mpl
    mpl.rcParams.update({
        "font.family": "serif", "font.serif": ["DejaVu Serif", "Times New Roman"], "mathtext.fontset": "dejavuserif",
        "font.size": 8.5, "axes.titlesize": 9, "axes.labelsize": 8.5, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
        "legend.fontsize": 7.5, "axes.linewidth": 0.6, "lines.linewidth": 1.1, "lines.markersize": 3.5,
        "xtick.major.width": 0.5, "ytick.major.width": 0.5, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
        "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
        "savefig.bbox": "tight", "savefig.pad_inches": 0.02, "pdf.fonttype": 42, "axes.grid": False,
        "errorbar.capsize": 1.5, "figure.dpi": 150})


def savefig(fig, name):
    fig.savefig(FIG / f"{name}.pdf")
    import matplotlib.pyplot as plt
    plt.close(fig)


def fmt_ci(v, lo, hi, d=2, pct=False):
    if pct:
        return f"{100 * v:+.{d}f} [{100 * lo:+.{d}f}, {100 * hi:+.{d}f}]"
    return f"{v:.{d}f} [{lo:.{d}f}, {hi:.{d}f}]"


def write_tex(df: pd.DataFrame, name: str, **kw):
    """Write a booktabs tabular (body only) to tables/<name>.tex; the paper adds caption/label."""
    s = df.to_latex(index=kw.pop("index", False), escape=kw.pop("escape", True), **kw)

    (TAB / f"{name}.tex").write_text(s, encoding="utf-8")


if __name__ == "__main__":
    s = load_sample()
    print(s.groupby(["stratum", "split"]).agg(m=("ticker", "size"), e=("event_ticker", "nunique")))
    sys.exit(0)


def save_numbers(d: dict, name: str):
    """Write key numbers quoted in the text as LaTeX macros: tables/num_<name>.tex (\\newcommand{\\<key>}{<val>}).
    Keys must be letters only."""
    import json
    lines = []
    for k, v in d.items():
        assert k.isalpha(), k
        lines.append(f"\\newcommand{{\\{k}}}{{{v}}}")
    (TAB / f"num_{name}.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (CACHE / f"num_{name}.json").write_text(json.dumps(d, indent=1, default=str))
