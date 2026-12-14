"""Public-information pre-game models (NBA, MLB) against the Kalshi price.

Model predictions are read from the files written by the project's model code (models/nba/run_v2.py ->
data/nba/pred_v2.parquet; models/mlb/run.py -> data/mlb/pred.parquet; models/mlb/early.py ->
data/mlb/pred_early.parquet); fitting is documented in reports/NBA model log.md and reports/MLB model log.md.
Every comparison with Kalshi below is recomputed here. Kalshi benchmark prices come from the models' own
point-in-time functions (mean of the home market mid and 1 - the away market mid, latest two-sided candle at most
60 min old, at offsets before the scheduled start).

Models (fixed before the holdout was looked at):
  NBA  V3-24h  (p_v3_24h): Elo + rest + player ratings + box-score profiles + context, all features cut at the
               day before (leak-free T-24 h model);  V3 (p_v3): same, same-day information.
  MLB  V1      (p_elo+spc+lu+pen): Elo + starting pitchers + actual lineups + bullpen (a T-2 h model);
       V1-early (p_V1_early): projected lineups (T-24 h / T-6 h model).
Seasons: NBA validation 2025-26, holdout 2026-27 to date; MLB validation 2025, holdout 2026.

Per (sport, season, horizon): paired log-loss difference model - Kalshi with a game bootstrap; a forecast-
encompassing logit  y ~ a + b_k logit(Kalshi) + b_m logit(model);  the share of the logit gap (model - Kalshi)
closed by the Kalshi price by T-30 min; and the pre-specified trading rule (buy at the ask when the model's edge
after the taker fee is at least x; hold to settlement).

Plan status (git history of reports/NBA model log.md and reports/MLB model log.md): the NBA plan (commit 6e0dce5)
fixed V3-24h against Kalshi at T-24 h and a 4c edge rule; the 2 h and 30 min NBA holdout rows are post hoc. The MLB
plan (commit aa246b0) fixed every MLB holdout row reported here and the 2c rule at the T-24 h ask.
Placebo: the same gap-closing regression with an Elo-only forecast in place of the model, and a joint regression on
both gaps (does the price move toward the model beyond what Elo alone predicts?).

Outputs: tables/tab_models.tex, tables/tab_models_trade.tex, work/models_*.csv
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from common import ROOT, TABLES, WORK, logistic_fit, logit

sys.path.insert(0, str(ROOT))
from models.mlb.data import kalshi_prices as mlb_prices  # noqa: E402
from models.nba.data import kalshi_prices as nba_prices  # noqa: E402

EPS = 1e-4


def ll(p, y):
    p = np.clip(p, EPS, 1 - EPS)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def fee(p):
    return 0.07 * p * (1 - p)


def compare(v: pd.DataFrame, model: str, n=2000, seed=0) -> dict:
    y = v.home_win.values.astype(float)
    d = ll(v[model].values, y) - ll(v.p_kalshi.values, y)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), (n, len(d)))
    bs = d[idx].mean(1)
    X = np.column_stack([logit(v.p_kalshi.values), logit(v[model].values)])
    w = logistic_fit(X, y)
    bw = np.array([logistic_fit(X[i], y[i]) for i in rng.integers(0, len(y), (300, len(y)))])
    return dict(games=len(v), ll_model=ll(v[model].values, y).mean(), ll_kalshi=ll(v.p_kalshi.values, y).mean(),
                diff=d.mean(), lo=np.quantile(bs, .025), hi=np.quantile(bs, .975),
                b_k=w[1], b_k_lo=np.quantile(bw[:, 1], .025), b_k_hi=np.quantile(bw[:, 1], .975),
                b_m=w[2], b_m_lo=np.quantile(bw[:, 2], .025), b_m_hi=np.quantile(bw[:, 2], .975))


def drift(a: pd.DataFrame, b: pd.DataFrame, model: str, key: str, n=1000) -> dict:
    x = a[[key, model, "p_kalshi"]].merge(b[[key, "p_kalshi"]], on=key, suffixes=("", "_to")).dropna()
    gx = logit(x[model].values) - logit(x.p_kalshi.values)
    gy = logit(x.p_kalshi_to.values) - logit(x.p_kalshi.values)
    rng = np.random.default_rng(1)
    sl = [np.polyfit(gx[i], gy[i], 1)[0] for i in (rng.integers(0, len(gx), len(gx)) for _ in range(n))]
    return dict(drift=np.polyfit(gx, gy, 1)[0], d_lo=np.quantile(sl, .025), d_hi=np.quantile(sl, .975), d_games=len(x))


def trade(v: pd.DataFrame, model: str, edge: float, n=2000) -> dict:
    d = v.dropna(subset=["home_ask", "away_ask"])
    eh = d[model] - d.home_ask - fee(d.home_ask)
    ea = (1 - d[model]) - d.away_ask - fee(d.away_ask)
    th = (eh >= edge) & (eh >= ea)
    ta = (ea >= edge) & ~th
    sel = (th | ta).values
    px = np.where(th, d.home_ask, d.away_ask)
    cost = px + fee(px)
    pay = np.where(th, d.home_win == 1, d.home_win == 0).astype(float)
    pnl, c = (pay - cost)[sel], cost[sel]
    if not len(pnl):
        return dict(bets=0)
    rng = np.random.default_rng(2)
    bs = [pnl[i].sum() / c[i].sum() for i in (rng.integers(0, len(pnl), len(pnl)) for _ in range(n))]
    return dict(bets=int(sel.sum()), ret=pnl.sum() / c.sum(), r_lo=np.quantile(bs, .025), r_hi=np.quantile(bs, .975))


def placebo(a: pd.DataFrame, b: pd.DataFrame, model: str, base: str, key: str, n=1000) -> dict:
    """Gap closed for an Elo-only forecast, and a joint regression of the later Kalshi move on both gaps."""
    x = a[[key, model, base, "p_kalshi"]].merge(b[[key, "p_kalshi"]], on=key, suffixes=("", "_to")).dropna()
    gm = logit(x[model].values) - logit(x.p_kalshi.values)
    ge = logit(x[base].values) - logit(x.p_kalshi.values)
    gy = logit(x.p_kalshi_to.values) - logit(x.p_kalshi.values)
    X = np.column_stack([np.ones(len(x)), gm, ge])
    rng = np.random.default_rng(1)
    se, jm, je = [], [], []
    for i in (rng.integers(0, len(x), len(x)) for _ in range(n)):
        se.append(np.polyfit(ge[i], gy[i], 1)[0])
        bj = np.linalg.lstsq(X[i], gy[i], rcond=None)[0]
        jm.append(bj[1]); je.append(bj[2])
    bj = np.linalg.lstsq(X, gy, rcond=None)[0]
    out = dict(games=len(x), elo_only=np.polyfit(ge, gy, 1)[0], joint_model=bj[1], joint_elo=bj[2])
    for k, z in (("elo_only", se), ("joint_model", jm), ("joint_elo", je)):
        out[k + "_lo"], out[k + "_hi"] = float(np.quantile(z, .025)), float(np.quantile(z, .975))
    return out


def main():
    rows, trades, plac = [], [], []
    # ---------------- NBA ----------------
    d = pd.read_parquet(ROOT / "data" / "nba" / "pred_v2.parquet")
    d = d.merge(pd.read_parquet(ROOT / "data" / "nba" / "pred_baseline.parquet")[["game_id", "p_elo"]], on="game_id")
    k = nba_prices(offsets_min=(1440, 120, 30))
    for season, lab in ((2025, "2025-26 (validation)"), (2026, "2026-27 (holdout)")):
        for off, model, mlab in ((1440, "p_v3_24h", "V3, day-before"), (120, "p_v3", "V3"), (30, "p_v3", "V3")):
            v = d.merge(k[k.offset_min == off], on="game_id")
            v = v[v.season == season].dropna(subset=["p_kalshi", model])
            r = compare(v, model)
            to = d.merge(k[k.offset_min == 30], on="game_id")
            r.update(drift(v, to[to.season == season], model, "game_id") if off != 30 else {})
            r.update(sport="NBA", season=lab, horizon=off, model=mlab,
                     plan="validation" if season == 2025 else ("pre-specified" if off == 1440 else "post hoc"))
            rows.append(r)
        v = d.merge(k[k.offset_min == 1440], on="game_id")
        v = v[v.season == season].dropna(subset=["p_kalshi", "p_v3_24h"])
        to = d.merge(k[k.offset_min == 30], on="game_id")
        plac.append(dict(sport="NBA", season=lab, horizon=1440, **placebo(v, to[to.season == season], "p_v3_24h", "p_elo", "game_id")))
        for e in (0.02, 0.04, 0.06):
            trades.append(dict(sport="NBA", season=lab, horizon=1440, edge=e, prereg=(e == 0.04 and season == 2026),
                               status="validation" if season == 2025 else ("pre-specified" if e == 0.04 else "post hoc"),
                               **trade(v, "p_v3_24h", e)))
    # ---------------- MLB ----------------
    p = pd.read_parquet(ROOT / "data" / "mlb" / "pred.parquet")
    pe = pd.read_parquet(ROOT / "data" / "mlb" / "pred_early.parquet")[["game_pk", "p_V1_early"]]
    p = p.merge(pe, on="game_pk")
    k = mlb_prices(offsets_min=(1440, 360, 120, 30))
    for season, lab in ((2025, "2025 (validation)"), (2026, "2026 (holdout)")):
        for off, model, mlab in ((1440, "p_V1_early", "V1, projected lineups"), (360, "p_V1_early", "V1, projected lineups"),
                                 (120, "p_elo+spc+lu+pen", "V1"), (30, "p_elo+spc+lu+pen", "V1")):
            v = p.merge(k[k.offset_min == off], on="game_pk")
            v = v[v.season == season].dropna(subset=["p_kalshi", model])
            if len(v) < 200:
                continue
            r = compare(v, model)
            to = p.merge(k[k.offset_min == 30], on="game_pk")
            r.update(drift(v, to[to.season == season], model, "game_pk") if off != 30 else {})
            r.update(sport="MLB", season=lab, horizon=off, model=mlab,
                     plan="validation" if season == 2025 else "pre-specified")
            if off in (1440, 360):
                plac.append(dict(sport="MLB", season=lab, horizon=off,
                                 **placebo(v, to[to.season == season], model, "p_elo", "game_pk")))
            rows.append(r)
        for off, model in ((1440, "p_V1_early"), (120, "p_elo+spc+lu+pen")):
            v = p.merge(k[k.offset_min == off], on="game_pk")
            v = v[v.season == season].dropna(subset=["p_kalshi", model])
            if len(v) < 200:
                continue
            for e in (0.02, 0.04):
                trades.append(dict(sport="MLB", season=lab, horizon=off, edge=e,
                                   prereg=(e == 0.02 and off == 1440 and season == 2026),
                                   status="validation" if season == 2025 else (
                                       "post hoc" if e != 0.02 else ("pre-specified" if off == 1440 else "secondary")),
                                   **trade(v, model, e)))
    t = pd.DataFrame(rows)
    tr = pd.DataFrame(trades)
    pl = pd.DataFrame(plac)
    pl.to_csv(WORK / "models_placebo.csv", index=False)
    print(pl.to_string())
    t.to_csv(WORK / "models_compare.csv", index=False)
    tr.to_csv(WORK / "models_trade.csv", index=False)
    pd.set_option("display.width", 250)
    print(t.to_string())
    print(tr.to_string())

    hz = {1440: "24 h", 360: "6 h", 120: "2 h", 30: "30 min"}
    lines = [r"\begin{tabular}{l l l r r r r r}", r"\toprule",
             r"Season & Status & Horizon & \multicolumn{1}{c}{Games} & \multicolumn{1}{c}{Log loss} & "
             r"\multicolumn{1}{c}{Model $-$ Kalshi} & \multicolumn{1}{c}{Model weight $b_m$} & "
             r"\multicolumn{1}{c}{Gap closed by T$-$30m} \\",
             r" & & & & \multicolumn{1}{c}{Kalshi} & \multicolumn{1}{c}{(log loss)} & & \\"]
    for sport, title in (("NBA", "NBA: model V3 (day-before version at 24 h)"),
                         ("MLB", "MLB: model V1 (projected lineups at 24 h and 6 h)")):
        lines += [r"\midrule", f"\\multicolumn{{8}}{{l}}{{\\emph{{{title}}}}} \\\\"]
        for r in t[t.sport == sport].itertuples():
            dr = f"{r.drift:.2f} [{r.d_lo:.2f}, {r.d_hi:.2f}]" if not pd.isna(getattr(r, "drift", np.nan)) else "--"
            lines.append(f"{r.season.split(' ')[0]} & {r.plan} & {hz[r.horizon]} & {r.games:,} & {r.ll_kalshi:.4f} & "
                         f"{r.diff:+.4f} [{r.lo:+.4f}, {r.hi:+.4f}] & {r.b_m:+.2f} [{r.b_m_lo:+.2f}, {r.b_m_hi:+.2f}] & {dr} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_models.tex").write_text("\n".join(lines))
    # trading rules: buy at the ask when the model's edge after the taker fee is at least x
    L = [r"\begin{tabular}{l l l r r r}", r"\toprule",
         r"Sport & Season & Rule & \multicolumn{1}{c}{Status} & \multicolumn{1}{c}{Bets} & \multicolumn{1}{c}{Return per \$ [95\% CI], \%} \\",
         r"\midrule"]
    for r in tr.itertuples():
        st = r.status
        L.append(f"{r.sport} & {r.season.split(' ')[0]} & edge $\\geq$ {100 * r.edge:.0f}\\textcent{{}} at T$-${hz[r.horizon]} & {st} & "
                 f"{r.bets:,} & {100 * r.ret:+.1f} [{100 * r.r_lo:+.1f}, {100 * r.r_hi:+.1f}] \\\\")
    L += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_models_trade.tex").write_text("\n".join(L))


if __name__ == "__main__":
    main()
