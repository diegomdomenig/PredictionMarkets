"""Cross-family forest plot: public-data model minus market log loss per strike (test period), grouped by channel.

    .venv/Scripts/python papers/public-settlement/code/cross_family.py

Needs out/wx_market_pooled.csv (wx_market.py) and out/nc_summary.csv (nowcast_misc.py). Both use the same metric:
binary log loss per strike/bracket, probabilities clipped to [0.005, 0.995], 95% CI from resampling events.
Positive = the market is more accurate than the public-data model.
Outputs: figures/fig_forest.pdf, out/forest_rows.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pscommon as P  # noqa: E402


def rows() -> pd.DataFrame:
    w = pd.read_csv(P.OUT / "wx_market_pooled.csv")
    w = w[w.period == "test"]
    lab = {"pre-day": ("Weather, day before (NBM)", "Forecastable"),
           "intraday 07-16h": ("Weather, event day 07–16h", "Observable"),
           "late 17-23h": ("Weather, event day 17–23h", "Observable")}
    x = pd.read_parquet(P.OUT / "wx" / "compare_pre_all.parquet")
    x = x[x.period == "test"]
    pre = x.dec.isin(["T0_D-1_11h", "T1_D-1_16h"])
    late = x.dec.isin(["T5_17h", "h18", "h19", "T6_20h", "h21", "h22", "h23"])
    sk = {}
    for k, m in (("pre-day", pre), ("intraday 07-16h", ~pre & ~late), ("late 17-23h", late)):
        g = x[m]
        sk[k] = 1 - P.logloss(g.p, g.y).mean() / P.logloss(g.mid_n, g.y).mean()
    out = [{"label": lab[r.setting][0], "channel": lab[r.setting][1], "events": r.events, "n": r.brackets,
            "d": r.d, "lo": r.lo, "hi": r.hi, "skill": sk[r.setting]} for r in w.itertuples()]
    s = pd.read_csv(P.OUT / "nc_summary.csv")
    ch = {"Mention words (base rate)": "Forecastable", "AAA gas, D$-$1 18:00": "Forecastable",
          "AAA gas, D$-$1 22:00": "Forecastable", "EO count, after week end": "Observable"}
    for r in s.itertuples():
        out.append({"label": r.family.replace("$-$", "−"), "channel": ch.get(r.family, "Observable"),
                    "events": r.events, "n": r.strikes, "d": r.d, "lo": r.lo, "hi": r.hi, "skill": r.skill})
    d = pd.DataFrame(out)
    order = ["Weather, day before (NBM)", "AAA gas, D−1 18:00", "AAA gas, D−1 22:00", "Mention words (base rate)",
             "Weather, event day 07–16h", "Weather, event day 17–23h", "Truth Social weekly", "Truth Social daily",
             "Trump posts (Polymarket)", "Musk posts (Polymarket)", "Company KPIs (Carbon Arc)", "EO count, in week",
             "EO count, after week end"]
    d = d.set_index("label").loc[order].reset_index()
    P.record("forest_rows", d)
    return d


def figure(d: pd.DataFrame):
    import matplotlib.pyplot as plt
    fig, a = plt.subplots(figsize=(P.TEXTWIDTH, 3.6))
    y = []
    pos, last = 0, None
    for r in d.itertuples():
        if last is not None and r.channel != last:
            pos += 0.8
        y.append(pos)
        pos += 1
        last = r.channel
    d = d.assign(y=y)
    for r in d.itertuples():
        col = P.C1 if r.channel == "Forecastable" else P.C2
        mk = "o" if r.channel == "Forecastable" else "s"
        a.errorbar(r.d, r.y, xerr=[[r.d - r.lo], [r.hi - r.d]], fmt=mk, color=col, ms=4, lw=1.1, capsize=0)
        a.text(0.995, r.y, f"{r.events} ev / {r.n:,} obs.   skill {r.skill:+.2f}".replace("-", "−"),
               transform=a.get_yaxis_transform(), ha="right", va="center", fontsize=6.3, color=P.GREY)
    a.axvline(0, color=P.INK, lw=0.7)
    a.set_yticks(d.y)
    a.set_yticklabels(d.label)
    a.invert_yaxis()
    a.set_xlim(-0.42, 1.95)
    a.set_xlabel("Log loss per strike-time observation, public-data model $-$ market (positive: market more accurate)")
    fy = d[d.channel == "Forecastable"].y
    oy = d[d.channel == "Observable"].y
    a.text(-0.40, fy.min() - 0.55, "Forecastable from public models", fontsize=7, color=P.INK, va="bottom", style="italic")
    a.text(-0.40, oy.min() - 0.55, "Observable as it accumulates", fontsize=7, color=P.INK, va="bottom", style="italic")
    a.set_ylim(d.y.max() + 0.6, -1.0)
    fig.tight_layout()
    P.savefig(fig, "fig_forest")


def main():
    P.style()
    d = rows()
    print(d.round(4).to_string(index=False))
    figure(d)


if __name__ == "__main__":
    main()
