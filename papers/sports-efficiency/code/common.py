"""Shared constants and helpers for the sports-efficiency paper.

Everything in the paper is produced by the scripts in this folder from the project's data on disk
(data/kalshi, data/espn, data/polymarket, data/nba, data/mlb). Intermediate results go to ../work/ (not
committed), final tables to ../tables/ and figures to ../figures/.

Sample definition (fixed, so that re-running later on a growing archive gives the same numbers):
  * settled binary game-winner markets (result yes/no) in the 15 series below;
  * game matched to ESPN, with at least one ESPN play carrying a wall-clock timestamp;
  * ESPN scheduled start before CUTOFF (2026-12-12 00:00 UTC);
  * train = games starting before 2026-01-01 UTC, test = games starting in 2026.
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
PAPER = Path(__file__).resolve().parents[1]
WORK = PAPER / "work"
TABLES = PAPER / "tables"
FIGS = PAPER / "figures"
for _d in (WORK, TABLES, FIGS):
    _d.mkdir(exist_ok=True)
R = ROOT.as_posix()

CUTOFF = int(pd.Timestamp("2026-12-12", tz="UTC").timestamp())
SPLIT = int(pd.Timestamp("2026-01-01", tz="UTC").timestamp())

TAKER_FEE = 0.07     # Kalshi taker fee: ceil(0.07 * C * p * (1 - p)) dollars per order of C contracts
MAKER_FEE = 0.0175   # maker fee on "quadratic_with_maker_fees" series

US = ["KXNBAGAME", "KXNFLGAME", "KXMLBGAME", "KXNHLGAME", "KXNCAAMBGAME", "KXNCAAFGAME", "KXWNBAGAME"]
SOCCER = ["KXEPLGAME", "KXLALIGAGAME", "KXUCLGAME", "KXMLSGAME", "KXSERIEAGAME", "KXBUNDESLIGAGAME",
          "KXLIGUE1GAME", "KXUELGAME"]
SERIES = US + SOCCER
LEAGUE = {"KXNBAGAME": "NBA", "KXNFLGAME": "NFL", "KXMLBGAME": "MLB", "KXNHLGAME": "NHL",
          "KXNCAAMBGAME": "NCAA men's basketball", "KXNCAAFGAME": "NCAA football", "KXWNBAGAME": "WNBA",
          "KXEPLGAME": "Premier League", "KXLALIGAGAME": "La Liga", "KXUCLGAME": "Champions League",
          "KXMLSGAME": "MLS", "KXSERIEAGAME": "Serie A", "KXBUNDESLIGAGAME": "Bundesliga",
          "KXLIGUE1GAME": "Ligue 1", "KXUELGAME": "Europa League"}
SHORT = {"KXNBAGAME": "NBA", "KXNFLGAME": "NFL", "KXMLBGAME": "MLB", "KXNHLGAME": "NHL",
         "KXNCAAMBGAME": "NCAAB", "KXNCAAFGAME": "NCAAF", "KXWNBAGAME": "WNBA", "KXEPLGAME": "EPL",
         "KXLALIGAGAME": "La Liga", "KXUCLGAME": "UCL", "KXMLSGAME": "MLS", "KXSERIEAGAME": "Serie A",
         "KXBUNDESLIGAGAME": "Bundesliga", "KXLIGUE1GAME": "Ligue 1", "KXUELGAME": "UEL"}
ESPN_LEAGUE = {"KXNBAGAME": "nba", "KXWNBAGAME": "wnba", "KXNCAAMBGAME": "ncaamb", "KXNFLGAME": "nfl",
               "KXNCAAFGAME": "ncaaf", "KXNHLGAME": "nhl", "KXMLBGAME": "mlb", "KXEPLGAME": "epl",
               "KXUCLGAME": "ucl", "KXUELGAME": "uel", "KXLALIGAGAME": "laliga", "KXSERIEAGAME": "seriea",
               "KXBUNDESLIGAGAME": "bundesliga", "KXLIGUE1GAME": "ligue1", "KXMLSGAME": "mls"}
BANDS = ["01-20c", "20-50c", "50-80c", "80-99c"]


def con(mem: str = "3GB", threads: int = 4) -> duckdb.DuckDBPyConnection:
    c = duckdb.connect()
    c.execute(f"set memory_limit = '{mem}'")
    c.execute(f"set threads to {threads}")
    tmp = WORK / "duckdb_tmp"
    tmp.mkdir(exist_ok=True)
    c.execute(f"set temp_directory = '{tmp.as_posix()}'")
    c.execute("set preserve_insertion_order = false")
    return c


def trades_path(series: str) -> str:
    return f"read_parquet('{R}/data/kalshi/trades/series={series}/*.parquet', hive_partitioning = false)"


def candles_path(series: str) -> str:
    return f"read_parquet('{R}/data/kalshi/candles/series={series}/*.parquet', hive_partitioning = false)"


def markets() -> pd.DataFrame:
    """The analysis sample, one row per market (built by 01_sample.py)."""
    return pd.read_parquet(WORK / "markets.parquet")


def band_sql(col: str) -> str:
    return (f"case when {col} < 0.2 then '01-20c' when {col} < 0.5 then '20-50c' "
            f"when {col} < 0.8 then '50-80c' else '80-99c' end")


def band(x) -> np.ndarray:
    x = np.asarray(x)
    return np.select([x < 0.2, x < 0.5, x < 0.8], BANDS[:3], BANDS[3])


def fee(p, rate=TAKER_FEE):
    return rate * p * (1 - p)


# ---------------------------------------------------------------------------------------------------------
# inference: everything in a game shares one outcome, so resample games
# ---------------------------------------------------------------------------------------------------------
def boot_ratio(num: np.ndarray, den: np.ndarray, n: int = 1000, seed: int = 0, q=(2.5, 97.5)):
    """Ratio of sums with a cluster bootstrap: num/den are per-game sums. Returns (estimate, lo, hi)."""
    num, den = np.asarray(num, float), np.asarray(den, float)
    if len(num) < 2:
        return (num.sum() / den.sum() if den.sum() else np.nan), np.nan, np.nan
    rng = np.random.default_rng(seed)
    est = num.sum() / den.sum()
    bs = np.empty(n)
    for i in range(0, n, 100):
        k = min(100, n - i)
        idx = rng.integers(0, len(num), size=(k, len(num)))
        bs[i:i + k] = num[idx].sum(1) / den[idx].sum(1)
    lo, hi = np.percentile(bs, q)
    return est, lo, hi


def boot_mean(x: np.ndarray, n: int = 1000, seed: int = 0, q=(2.5, 97.5)):
    """Mean of per-game values (equal weight per game) with a bootstrap over games."""
    x = np.asarray(x, float)
    if len(x) < 2:
        return (x.mean() if len(x) else np.nan), np.nan, np.nan
    rng = np.random.default_rng(seed)
    bs = np.empty(n)
    for i in range(0, n, 100):
        k = min(100, n - i)
        bs[i:i + k] = x[rng.integers(0, len(x), size=(k, len(x)))].mean(1)
    lo, hi = np.percentile(bs, q)
    return x.mean(), lo, hi


def ratio_table(df: pd.DataFrame, keys: list[str], num: str, den: str, game: str = "event_ticker",
                extra: dict | None = None, n: int = 1000) -> pd.DataFrame:
    """Per group: sum(num)/sum(den) with game-cluster bootstrap CI. extra = {out_name: column} sums to report."""
    rows = []
    for k, g in df.groupby(keys, observed=True):
        k = k if isinstance(k, tuple) else (k,)
        cols = [num, den] + list((extra or {}).values())
        ev = g.groupby(game)[list(dict.fromkeys(cols))].sum()
        est, lo, hi = boot_ratio(ev[num].to_numpy(), ev[den].to_numpy(), n=n)
        r = dict(zip(keys, k))
        r.update(games=len(ev), est=est, lo=lo, hi=hi)
        for name, col in (extra or {}).items():
            r[name] = ev[col].sum()
        rows.append(r)
    return pd.DataFrame(rows)


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def logistic_fit(X: np.ndarray, y: np.ndarray, iters: int = 50) -> np.ndarray:
    """Logistic regression with intercept by Newton-Raphson. X is (n, k) without the constant."""
    X = np.column_stack([np.ones(len(X)), X])
    w = np.zeros(X.shape[1])
    if X.shape[1] > 1:
        w[1] = 1.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-np.clip(X @ w, -30, 30)))
        H = X.T @ (X * (p * (1 - p))[:, None]) + 1e-9 * np.eye(X.shape[1])
        step = np.linalg.solve(H, X.T @ (y - p))
        w += step
        if np.abs(step).max() < 1e-9:
            break
    return w


def platt(mid, win, games, n: int = 500, seed: int = 0):
    """Platt calibration logit P(win) = a + b logit(mid). Returns dict with a, b and game-bootstrap CIs."""
    x, y = logit(mid)[:, None], np.asarray(win, float)
    a, b = logistic_fit(x, y)
    # sorted game ids (not order of appearance), so the bootstrap does not depend on input row order
    uniq, codes = np.unique(np.asarray(games).astype(str), return_inverse=True)
    order = np.argsort(codes, kind="stable")
    starts = np.searchsorted(codes[order], np.arange(len(uniq) + 1))
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(n):
        pick = rng.integers(0, len(uniq), len(uniq))
        rows = order[np.concatenate([np.arange(starts[i], starts[i + 1]) for i in pick])]
        bs.append(logistic_fit(x[rows], y[rows]))
    bs = np.array(bs)
    return dict(a=a, b=b, a_lo=np.percentile(bs[:, 0], 2.5), a_hi=np.percentile(bs[:, 0], 97.5),
                b_lo=np.percentile(bs[:, 1], 2.5), b_hi=np.percentile(bs[:, 1], 97.5), n=len(y), games=len(uniq))


def fmt_ci(est, lo, hi, scale=100, nd=1, sign=True):
    s = "+" if sign else ""
    return f"{est * scale:{s}.{nd}f} [{lo * scale:{s}.{nd}f}, {hi * scale:{s}.{nd}f}]"
