"""Table 1: the market families, their settlement sources, samples and train/test splits (counts from the analysis files).

    .venv/Scripts/python papers/public-settlement/code/samples.py
Outputs: tables/samples.tex, out/samples.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pscommon as P  # noqa: E402

NC = P.OUT / "nc"


def span(s: pd.Series) -> str:
    s = pd.to_datetime(s)
    return f"{s.min():%b %Y}--{s.max():%b %Y}"


def main():
    rows = []
    f = pd.read_csv(P.OUT / "wx_forensics_summary.csv").iloc[0]
    rows.append(("Temperature, high/low (audit)", "Kalshi", "NWS CLI; TWC from Aug 2026",
                 "Jan 2025--Dec 2026", f"{int(f.events):,}", "--", "descriptive"))
    x = pd.read_parquet(P.OUT / "wx" / "compare_pre_all.parquet")
    rows.append(("Temperature, daily high, 6 cities", "Kalshi", "as above", span(x.date),
                 f"{x.event_ticker.nunique():,}", f"{x.ticker.nunique():,}",
                 f"{x[x.period == 'train'].event_ticker.nunique()} / {x[x.period == 'test'].event_ticker.nunique()}"))
    # test-sample coverage by city (referee M10): New York every second day; the other cities only from the
    # one-minute live tier (mid-October 2026)
    cov = (x[x.period == "test"].groupby("series").agg(events=("event_ticker", "nunique"), first=("date", "min"),
                                                         last=("date", "max")).reset_index())
    P.record("samples_wx_cities", cov.astype({"first": str, "last": str}))
    print(cov.to_string(index=False))
    for s, lab in (("KXTRUTHSOCIAL", "Truth Social posts, weekly"), ("KXTRUTHSOCIALD", "Truth Social posts, daily")):
        d = pd.read_parquet(NC / f"bt_{s}_scored.parquet")
        n = d.drop_duplicates("event").set.value_counts()
        rows.append((lab, "Kalshi", "Roll Call Factbase", span(d.we.dt.tz_localize(None)), f"{d.event.nunique()}",
                     f"{d.ticker.nunique()}", f"{n.get('train', 0)} / {n.get('test', 0)}"))
    for w, lab in (("trump", "Trump posts, weekly"), ("elon", "Musk posts, weekly")):
        d = pd.read_parquet(NC / f"bt_{w}_scored.parquet")
        n = d.drop_duplicates("slug").set.value_counts()
        rows.append((lab, "Polymarket", "xtracker Post Counter", span(d.we.dt.tz_localize(None)),
                     f"{d.slug.nunique()}", f"{d.drop_duplicates(['slug', 'bracket']).shape[0]:,}",
                     f"{n.get('train', 0)} / {n.get('test', 0)}"))
    e = pd.read_parquet(NC / "bt_KXEOWEEK.parquet")
    rows.append(("Executive orders, weekly", "Kalshi", "Federal Register",
                 span(e.t.dt.tz_localize(None)), f"{e.event.nunique()}", f"{e.drop_duplicates(['event', 'K']).shape[0]}",
                 "no fit"))
    g = pd.read_parquet(NC / "bt_gasd.parquet")
    rows.append(("AAA gas price, daily", "Kalshi", "AAA", span(g.date), f"{g.event.nunique()}",
                 f"{g.ticker.nunique()}", "fit Jun--Oct"))
    c = pd.read_parquet(NC / "carbonarc" / "model_vs_market.parquet")
    rows.append(("Company KPIs (year-on-year)", "Kalshi", "Carbon Arc, first print", "Oct--Nov 2026",
                 f"{c.event_ticker.nunique()}", f"{c.ticker.nunique():,}", "earlier months"))
    r = pd.read_parquet(NC / "rt_snapshots.parquet")
    n = r.drop_duplicates("event_ticker").set.value_counts()
    rows.append(("Rotten Tomatoes score", "Kalshi", "Tomatometer at expiry", span(pd.to_datetime(r.close).dt.tz_localize(None)),
                 f"{r.event_ticker.nunique()}", f"{r.ticker.nunique():,}", f"{n.get('train', 0)} / {n.get('test', 0)}"))
    m = pd.read_parquet(P.OUT / "mentions_pilot.parquet")
    rows.append(("Mentions (pilot)", "Kalshi", "transcript / video", "Jul--Nov 2026",
                 f"{m.event.nunique()}", f"{len(m.dropna(subset=['mid', 'p_r1']))}", "pilot"))
    d = pd.DataFrame(rows, columns=["family", "venue", "source", "period", "events", "strikes", "split"])
    P.record("samples", d)
    print(d.to_string(index=False))
    body = ("\\begin{tabular}{@{}llllrrl@{}}\n\\toprule\nFamily & Venue & Settlement source & Period & Events & "
            "Strikes & Train / test \\\\\n\\midrule\n" +
            "\n".join(" & ".join(r) + " \\\\" for r in rows) + "\n\\bottomrule\n\\end{tabular}\n")
    P.write_tex("samples", body)


if __name__ == "__main__":
    main()
