"""Shared paths, figure style, and inference helpers for the paper 'When the answer is public'.

Every figure/table script imports this module. Figures are vector PDFs in ../figures, LaTeX tables in ../tables,
intermediate results (CSV/parquet, never raw third-party data) in ../out.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import warnings
warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
PAPER = HERE.parent
ROOT = PAPER.parents[1]
DATA = ROOT / "data"
FIG = PAPER / "figures"
TAB = PAPER / "tables"
OUT = PAPER / "out"
for _p in (FIG, TAB, OUT):
    _p.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT))

# colour-blind-safe categorical slots (validated: dataviz validate_palette, all-pairs, light surface)
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
INK, GREY, LIGHT = "#191919", "#666666", "#bdbdbd"
MARKERS = ["o", "s", "^", "D", "v", "P"]

TEXTWIDTH = 6.5  # inches (1in margins on letter paper)


def style():
    import matplotlib as mpl
    mpl.rcParams.update({
        "font.family": "serif", "font.serif": ["STIXGeneral", "Times New Roman", "DejaVu Serif"],
        "mathtext.fontset": "stix", "font.size": 8.5, "axes.titlesize": 8.5, "axes.labelsize": 8.5,
        "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "legend.fontsize": 7.5, "legend.frameon": False,
        "axes.linewidth": 0.6, "axes.edgecolor": INK, "axes.labelcolor": INK, "xtick.color": INK,
        "ytick.color": INK, "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 2.5,
        "ytick.major.size": 2.5, "lines.linewidth": 1.1, "lines.markersize": 3.6, "axes.spines.top": False,
        "axes.spines.right": False, "axes.grid": False, "pdf.fonttype": 42, "savefig.bbox": "tight",
        "savefig.pad_inches": 0.02, "figure.dpi": 150, "axes.titlelocation": "left",
        "axes.prop_cycle": mpl.cycler(color=[C1, C2, C3, INK, GREY]),
    })


def savefig(fig, name: str):
    fig.savefig(FIG / f"{name}.pdf")
    import matplotlib.pyplot as plt
    plt.close(fig)
    print("figure ->", FIG / f"{name}.pdf")


def panel_label(ax, s):
    ax.text(-0.02, 1.04, s, transform=ax.transAxes, fontsize=9, fontweight="bold", va="bottom", ha="right")


# ------------------------------------------------------------------ inference
def cluster_boot(df: pd.DataFrame, stat, cluster: str, n: int = 2000, seed: int = 0) -> tuple[float, float]:
    """Percentile CI of stat(df) under resampling of whole clusters with replacement."""
    rng = np.random.default_rng(seed)
    idx = df.groupby(cluster).indices
    keys = list(idx)
    arr = [idx[k] for k in keys]
    vals = np.empty(n)
    for b in range(n):
        pick = rng.integers(0, len(keys), len(keys))
        vals[b] = stat(df.iloc[np.concatenate([arr[i] for i in pick])])
    return tuple(np.nanpercentile(vals, [2.5, 97.5]))


def boot_mean(x: np.ndarray, n: int = 4000, seed: int = 0) -> tuple[float, float]:
    """CI for the mean of per-cluster values (one value per event)."""
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    rng = np.random.default_rng(seed)
    m = x[rng.integers(0, len(x), (n, len(x)))].mean(1)
    return tuple(np.percentile(m, [2.5, 97.5]))


def boot_ratio(num: np.ndarray, den: np.ndarray, n: int = 4000, seed: int = 0) -> tuple[float, float]:
    """CI for sum(num)/sum(den) over clusters (return per dollar with event-level sums)."""
    num, den = np.asarray(num, float), np.asarray(den, float)
    rng = np.random.default_rng(seed)
    i = rng.integers(0, len(num), (n, len(num)))
    r = num[i].sum(1) / den[i].sum(1)
    return tuple(np.percentile(r, [2.5, 97.5]))


def wilson(k, n, z=1.96):
    k, n = np.asarray(k, float), np.asarray(n, float)
    p = np.where(n > 0, k / np.maximum(n, 1), np.nan)
    den = 1 + z ** 2 / n
    c = (p + z ** 2 / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2)) / den
    return c - h, c + h


def kalshi_taker_fee(p, contracts: int = 100):
    """Kalshi quadratic taker fee per contract, rounded up to the cent per order of `contracts`."""
    return np.ceil(0.07 * contracts * np.asarray(p) * (1 - np.asarray(p)) * 100 - 1e-9) / 100 / contracts


def logloss(p, y, eps=0.005):
    p = np.clip(np.asarray(p, float), eps, 1 - eps)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def platt(p, y):
    """Slope b of logit(P(y=1)) = a + b logit(p) (b > 1: prices too compressed toward 1/2)."""
    import statsmodels.api as sm
    p = np.clip(np.asarray(p, float), 0.01, 0.99)
    x = np.log(p / (1 - p))
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            r = sm.GLM(np.asarray(y, float), sm.add_constant(x), family=sm.families.Binomial()).fit()
        return float(r.params[1]), float(r.params[0])
    except Exception:  # noqa: BLE001
        return np.nan, np.nan


# ------------------------------------------------------------------ results registry
def record(name: str, rows: list[dict] | pd.DataFrame):
    """Save machine-readable results (used by NOTES.md and the cross-family figures)."""
    df = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows)
    df.to_csv(OUT / f"{name}.csv", index=False)
    return df


def fmt(x, d=2, sign=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "--"
    s = f"{x:+.{d}f}" if sign else f"{x:.{d}f}"
    return s.replace("-", "$-$") if s.startswith("-") else s


def ci(lo, hi, d=2):
    return f"[{fmt(lo, d, True)}, {fmt(hi, d, True)}]"


def write_tex(name: str, body: str):
    (TAB / f"{name}.tex").write_text(body, encoding="utf-8")
    print("table ->", TAB / f"{name}.tex")


# ------------------------------------------------------------------ small-cluster inference (referee M11)
def dump_events(name: str, df: pd.DataFrame, event: str = "event_ticker", pnl: str = "pnl", cost: str | None = "cost",
                **extra):
    """Write cluster-level sums (one row per event) for the cross-family test table: out/ev_<name>.csv.
    Columns: event, pnl (sum), cost (sum, or the trade count if cost is None), n (trades)."""
    g = df.groupby(event)
    e = pd.DataFrame({"pnl": g[pnl].sum(), "cost": g[cost].sum() if cost else g[pnl].size(), "n": g[pnl].size()})
    e.index.name = "event"
    for k, v in extra.items():
        e[k] = v
    e.to_csv(OUT / f"ev_{name}.csv")
    return e


def signflip_p(u: np.ndarray, n_draw: int = 99_999, seed: int = 0) -> float:
    """Two-sided wild-cluster (Rademacher sign-flip) p-value for H0: E[u_g] = 0, studentized.
    u_g is the cluster-level score (event P&L sum for a ratio of sums, event sum of loss differences for a mean).
    Exact enumeration when there are at most 16 clusters, otherwise n_draw random sign vectors. This is the
    restricted wild cluster bootstrap-t of Cameron, Gelbach and Miller (2008) for a cluster-level mean."""
    u = np.asarray(u, float)
    u = u[~np.isnan(u)]
    G = len(u)
    if G < 2:
        return np.nan

    def tstat(v):
        m = v.mean(axis=-1)
        s = v.std(axis=-1, ddof=1) / np.sqrt(G)
        return np.where(s > 0, m / np.where(s > 0, s, 1), 0.0)
    t0 = abs(float(tstat(u[None, :])[0]))
    if G <= 16:
        signs = ((np.arange(2 ** G)[:, None] >> np.arange(G)) & 1) * 2 - 1
    else:
        signs = np.random.default_rng(seed).choice([-1, 1], size=(n_draw, G))
    tb = np.abs(tstat(signs * u[None, :]))
    return float((np.sum(tb >= t0 - 1e-12) + (0 if G <= 16 else 1)) / (len(tb) + (0 if G <= 16 else 1)))


def boot_ratio_draws(num: np.ndarray, den: np.ndarray, n: int = 4000, seed: int = 0) -> np.ndarray:
    num, den = np.asarray(num, float), np.asarray(den, float)
    rng = np.random.default_rng(seed)
    i = rng.integers(0, len(num), (n, len(num)))
    return num[i].sum(1) / den[i].sum(1)
