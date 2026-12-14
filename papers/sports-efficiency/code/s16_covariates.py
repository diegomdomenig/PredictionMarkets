"""Simple public covariates beyond the closing pre-game price (rebuild of analysis/h10_pregame_covariates.py, reduced).

Team markets (US and soccer), closing pre-game mid p. For each team (series x Kalshi team name), using only
earlier games in the sample:
  surprise_k   sum over the team's previous k games of (outcome - closing mid), k = 1, 3, 5
  streak       signed run of consecutive wins (+) or non-wins (-) entering the game
  rest_diff    own minus opponent days since the previous game (capped at 7)
Conditional calibration, one covariate at a time:  logit P(win) = a + b logit(p) + c z,  z = standardised x;
c with a game-bootstrap CI, separately in train and test. Null: c = 0.

Output: tables/tab_covariates.tex, work/covariates.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import TABLES, WORK, logistic_fit, logit, markets

COVS = ["surprise_1", "surprise_3", "surprise_5", "streak", "rest_diff"]
LAB = {"surprise_1": "Surprise, last game", "surprise_3": "Surprise, last 3 games", "surprise_5": "Surprise, last 5 games",
       "streak": "Win/loss streak", "rest_diff": "Rest-day difference"}


def main():
    m = markets()
    s = pd.read_parquet(WORK / "pregame_snap.parquet")
    s = s[(s.h == 0) & s.two_sided].assign(mid=lambda d: (d.bid + d.ask) / 2)[["ticker", "mid"]]
    d = m[m.side.isin(["home", "away"])].merge(s, on="ticker")
    d = d[d.mid.between(0.02, 0.98)].copy()
    d["win"] = d.yes_won.astype(float)
    d["team"] = d.series + "|" + d.yes_sub_title.fillna("")
    d = d.sort_values(["team", "start_ts"])
    d["res"] = d.win - d.mid
    g = d.groupby("team")
    for k in (1, 3, 5):
        d[f"surprise_{k}"] = g.res.transform(lambda x: x.shift(1).rolling(k, min_periods=k).sum())
    def streak(w):
        out, run = [], 0
        for v in w:
            out.append(run)
            run = (run + 1 if run >= 0 else 1) if v == 1 else (run - 1 if run <= 0 else -1)
        return pd.Series(out, index=w.index)
    d["streak"] = g.win.transform(streak)
    d["rest"] = (g.start_ts.diff() / 86400).clip(upper=7)
    opp = d[["event_ticker", "ticker", "rest"]]
    d = d.merge(opp.rename(columns={"ticker": "t2", "rest": "rest_opp"}), on="event_ticker")
    d = d[d.ticker != d.t2]
    d["rest_diff"] = (d.rest - d.rest_opp).clip(-7, 7)
    rows = []
    rng = np.random.default_rng(61)
    for cov in COVS:
        for sp in ("train", "test"):
            x = d[(d.split == sp)].dropna(subset=[cov])
            z = (x[cov] - x[cov].mean()) / x[cov].std()
            X = np.column_stack([logit(x.mid.values), z.values])
            y = x.win.values
            w = logistic_fit(X, y)
            uniq, codes = np.unique(x.event_ticker.astype(str), return_inverse=True)
            order = np.argsort(codes, kind="stable")
            starts = np.searchsorted(codes[order], np.arange(len(uniq) + 1))
            bs = []
            for _ in range(300):
                pick = rng.integers(0, len(uniq), len(uniq))
                rr = order[np.concatenate([np.arange(starts[i], starts[i + 1]) for i in pick])]
                bs.append(logistic_fit(X[rr], y[rr])[2])
            rows.append(dict(var=cov, split=sp, markets=len(x), games=len(uniq), c=w[2], lo=np.percentile(bs, 2.5),
                             hi=np.percentile(bs, 97.5), b=w[1]))
    t = pd.DataFrame(rows)
    t.to_csv(WORK / "covariates.csv", index=False)
    print(t.to_string())
    lines = [r"\begin{tabular}{l r r r r}", r"\toprule",
             r"Covariate (standardised) & \multicolumn{2}{c}{Before 2026} & \multicolumn{2}{c}{2026} \\",
             r"\cmidrule(lr){2-3} \cmidrule(lr){4-5}",
             r" & \multicolumn{1}{c}{Markets} & \multicolumn{1}{c}{$c$ (log-odds per SD)} & \multicolumn{1}{c}{Markets} & "
             r"\multicolumn{1}{c}{$c$ (log-odds per SD)} \\", r"\midrule"]
    for cov in COVS:
        a = t[(t["var"] == cov) & (t.split == "train")].iloc[0]
        b = t[(t["var"] == cov) & (t.split == "test")].iloc[0]
        lines.append(f"{LAB[cov]} & {a.markets:,} & {a.c:+.3f} [{a.lo:+.3f}, {a.hi:+.3f}] & {b.markets:,} & "
                     f"{b.c:+.3f} [{b.lo:+.3f}, {b.hi:+.3f}] \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_covariates.tex").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
