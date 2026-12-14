"""Cross-family table of trading tests (test period), with small-cluster inference and a multiple-testing adjustment.

    .venv/Scripts/python papers/public-settlement/code/primary_tests.py

Reads the event-level files out/ev_<test>.csv written by wx_market.py, wx_micro.py, ts_analysis.py, nowcast_misc.py
and rt_analysis.py (one row per event: summed P&L, summed cost or trade count), plus three source files for the
exact binomial tests. For every test:
  * estimate = sum(P&L) / sum(cost) (return per dollar) or sum(P&L) / trades (cents per contract or order);
  * 95% CI = percentile bootstrap over events (4,000 draws), plus the share of draws <= 0;
  * p = two-sided wild-cluster (Rademacher sign-flip, studentized) p-value on the event P&L sums, exact enumeration
    with <= 16 events (referee M11: the first version used a normal approximation to the percentile interval);
  * for the three rules that buy near-certain or long-shot contracts (payoffs far from symmetric, where a sign-flip
    test is not valid) p is an exact two-sided binomial test of the hit rate against the break-even rate;
  * q = Benjamini-Hochberg over all rows (plan-specified and exploratory together).
Outputs: out/primary_tests.csv, tables/primary_tests.tex
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "wx"))
import pscommon as P  # noqa: E402
from common import OW  # noqa: E402

PCT, CENT = "\\% per \\$", "\\textcent"


def bh(p: np.ndarray) -> np.ndarray:
    n = len(p)
    o = np.argsort(p)
    q = np.empty(n)
    q[o] = np.minimum.accumulate((p[o] * n / np.arange(1, n + 1))[::-1])[::-1]
    return np.minimum(q, 1)


def two_sided_binom(k: int, n: int, p0: float) -> float:
    return float(min(1.0, 2 * min(stats.binom.cdf(k, n, p0), stats.binom.sf(k - 1, n, p0))))


def main():
    rows = []

    def from_events(name, plan, channel, test, unit, scale=100.0):
        e = pd.read_csv(P.OUT / f"ev_{name}.csv")
        draws = scale * P.boot_ratio_draws(e.pnl.values, e.cost.values)
        rows.append({"plan": plan, "channel": channel, "test": test, "unit": unit, "trades": int(e.n.sum()),
                     "events": len(e), "est": scale * e.pnl.sum() / e.cost.sum(),
                     "lo": np.percentile(draws, 2.5), "hi": np.percentile(draws, 97.5),
                     "share_le0": float((draws <= 0).mean()), "p": P.signflip_p(e.pnl.values), "p_kind": "wild"})

    # ---- plan-specified tests (weather H-W3/H-W4/H-W6/H-W7, nowcast T1/T2, mentions R1)
    for key, lab in (("Dm1_16h", "D$-$1 16h"), ("D_07h", "D 07h"), ("D_11h", "D 11h"), ("D_14h", "D 14h"),
                     ("D_17h", "D 17h")):
        from_events(f"wx_taker_{key}", True, "Forecastable" if "m1" in key else "Observable",
                    f"Weather: model taker vs ladder, {lab}", PCT)
    from_events("maker_fair_close", True, "Observable", "Weather: quotes around model fair value (pessimistic)",
                CENT + "/order")
    # late long-shot holdout: exact binomial (zero hits)
    lt = pd.read_csv(P.OUT / "wx_micro_late.csv").set_index("sample").loc["holdout"]
    k, n = int(round(lt.yes * lt.brackets)), int(lt.brackets)
    s_ = pd.read_parquet(OW / "late_calib_holdout.parquet")
    g = s_[(s_.mid > 0.02) & (s_.mid <= 0.10) & (s_.hh >= 16)].sort_values("hh").groupby("ticker").head(1)
    be = float((g.ask_c + P.kalshi_taker_fee(g.ask_c)).mean())
    cp_hi = stats.beta.ppf(0.975, k + 1, n - k)
    rows.append({"plan": True, "channel": "Observable", "test": "Weather: late long-shots, holdout cities",
                 "unit": CENT + "/contract", "trades": n, "events": int(lt.events), "est": lt.pnl_c, "lo": lt.pnl_c,
                 "hi": lt.pnl_c + 100 * cp_hi, "share_le0": np.nan, "p": two_sided_binom(k, n, be), "p_kind": "exact"})
    from_events("basis_5c", True, "Rules", "Weather: Kalshi toward Polymarket-implied (CLI vs METAR)",
                CENT + "/contract")
    # basis dump has cost = price; report cents per contract instead of return per dollar
    e = pd.read_csv(P.OUT / "ev_basis_5c.csv")
    d_ = 100 * P.boot_ratio_draws(e.pnl.values, e.n.values)
    rows[-1].update(est=100 * e.pnl.sum() / e.n.sum(), lo=np.percentile(d_, 2.5), hi=np.percentile(d_, 97.5),
                    share_le0=float((d_ <= 0).mean()))
    from_events("poly_elon", True, "Observable", "Musk posts, Polymarket (plan primary)", PCT)
    from_events("poly_trump", True, "Observable", "Trump posts, Polymarket (plan secondary)", PCT)
    from_events("ts_weekly", True, "Observable", "Truth Social weekly, Kalshi", PCT)
    from_events("ts_daily", True, "Observable", "Truth Social daily, Kalshi", PCT)
    from_events("mentions_r1", True, "Forecastable", "Mention words, base rate R1 (pilot)", PCT)
    # ---- exploratory (not in a written plan, or plan says exploratory), same BH family
    from_events("carbonarc", False, "Observable", "Company KPIs, point-in-time calibration", PCT)
    from_events("eo_in", False, "Observable", "Executive orders, in week", PCT)
    from_events("eo_post", False, "Rules", "Executive orders, after week end", PCT)
    from_events("gas_18", False, "Forecastable", "AAA gas price, D$-$1 18:00", PCT)
    # preliminary CLI (+2 min): exact binomial on the hit rate vs the average break-even rate
    ev = pd.read_parquet(OW / "cli_partial_event.parquet")
    ev = ev[ev.kind == "high"]
    px = ev.ask2[(ev.ask2 > 0) & (ev.ask2 < 1)]
    y = ev.y[px.index]
    pnl = 100 * (y - px - P.kalshi_taker_fee(px))
    draws = np.random.default_rng(0).choice(pnl.values, (4000, len(pnl))).mean(1)
    rows.append({"plan": False, "channel": "Observable", "test": "Weather: buy bracket of preliminary CLI, +2 min",
                 "unit": CENT + "/contract", "trades": len(pnl), "events": len(pnl), "est": pnl.mean(),
                 "lo": np.percentile(draws, 2.5), "hi": np.percentile(draws, 97.5),
                 "share_le0": float((draws <= 0).mean()),
                 "p": two_sided_binom(int(y.sum()), len(y), float((px + P.kalshi_taker_fee(px)).mean())), "p_kind": "exact"})
    # Rotten Tomatoes favourites, test period: film-level exact test (selected from a 22-cell grid)
    rt = pd.read_csv(P.OUT / "rt_tails.csv")
    r = rt[(rt["tail"].str.startswith("Favourites")) & (rt["set"] == "test")].iloc[0]
    miss_hi = stats.beta.ppf(0.975, int(r.losers) + 1, int(r.strikes) - int(r.losers))
    rows.append({"plan": False, "channel": "Observable", "test": "Rotten Tomatoes favourites 90--97\\textcent, 1--3 days",
                 "unit": CENT + "/contract", "trades": int(r.strikes), "events": int(r.films), "est": r.pnl_c,
                 "lo": r.pnl_c - 100 * miss_hi, "hi": r.pnl_c, "share_le0": np.nan,
                 "p": two_sided_binom(int(r.films_with_loss), int(r.films), float(r.breakeven_miss)), "p_kind": "exact"})
    d = pd.DataFrame(rows)
    d["q"] = bh(d.p.values)
    d["few"] = d.events <= 15
    P.record("primary_tests", d)
    pd.set_option("display.width", 250)
    print(d.drop(columns=["unit"]).round(4).to_string(index=False))

    lines = []
    for plan, title in ((True, "(a) Specified in the written analysis plans"), (False, "(b) Exploratory")):
        lines.append(f"\\multicolumn{{9}}{{@{{}}l}}{{\\emph{{{title}}}}} \\\\")
        for r in d[d.plan == plan].itertuples():
            tag = "$^{\\dagger}$" if r.few else ""
            pk = "$^{e}$" if r.p_kind == "exact" else ""
            sh = "--" if np.isnan(r.share_le0) else f"{r.share_le0:.3f}"
            lines.append(re.sub(r"& -(\d)", r"& $-$\1",
                                f"\\quad {r.test}{tag} & {r.channel.lower()} & {r.unit} & {r.events} & {r.trades:,} & "
                                f"{P.fmt(r.est, 1, True)} & {P.ci(r.lo, r.hi, 1)} & {sh} & {r.p:.3f}{pk} & {r.q:.3f} \\\\"))
        lines.append("\\addlinespace")
    body = ("\\begin{tabular}{@{}lllrrrcrrr@{}}\n\\toprule\nTest (test period) & Channel & Unit & Events & Trades & "
            "Estimate & 95\\% CI & Boot.\\ $\\leq 0$ & $p$ & $q$ \\\\\n\\midrule\n" + "\n".join(lines[:-1])
            .replace("\\multicolumn{9}", "\\multicolumn{10}") + "\n\\bottomrule\n\\end{tabular}\n")
    P.write_tex("primary_tests", body)


if __name__ == "__main__":
    main()
