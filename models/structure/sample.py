"""Stratified sample of settled Kalshi markets across categories (input to fetch.py).

Reads data/structure/markets/*.parquet + series.parquet, writes
  data/structure/universe.parquet   all eligible settled binary markets (compact)
  data/structure/sample.parquet     calibration / maker sample: per series up to EV_CAP events (long-lived events
                                    over-weighted), up to 4 markets per event, ~TARGET markets per category;
                                    `want_trades` marks the trade-tape sub-sample
  data/structure/ladders.parquet    whole events (threshold / bracket ladders) for the consistency test

    .venv/Scripts/python models/structure/sample.py
"""
from __future__ import annotations

import glob
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pmlab import DATA  # noqa: E402

OUT = DATA / "structure"
TARGET = 600          # markets per category in the calibration sample
EV_CAP = 30           # events per series
MK_CAP = 4            # markets per event
TRADE_FRAC = 0.35     # share of sampled markets whose trade tape is fetched
SEED = 20261213


def load_universe() -> pd.DataFrame:
    ms = pd.concat([pd.read_parquet(f) for f in glob.glob(str(OUT / "markets" / "*.parquet"))], ignore_index=True)
    s = pd.read_parquet(OUT / "series.parquet")
    ms = ms.merge(s[["series", "category", "frequency", "fee_type", "fee_multiplier"]], on="series", how="left")
    for c in ["open_time", "close_time", "expected_expiration_time", "latest_expiration_time", "settlement_ts",
              "created_time"]:
        ms[c] = pd.to_datetime(ms[c], utc=True, errors="coerce", format="ISO8601")
    ms["volume"] = ms.volume_fp.astype(float)
    ms["E"] = ms.expected_expiration_time.fillna(ms.close_time)
    ms = ms[(ms.market_type == "binary") & ms.result.isin(["yes", "no"])
            & (ms.close_time >= "2024-01-01") & (ms.close_time < "2026-12-13")]
    ms["life_d"] = (ms.E - ms.open_time).dt.total_seconds() / 86400
    ms["cat"] = np.where(ms.category == "Sports", "Sports futures", ms.category)
    small = {"Health", "World", "Social", "Transportation", "Companies", "Education", "Business", "Culture", "Exotics"}
    ms["cat"] = np.where(ms.cat.isin(small), "Other", ms.cat)
    return ms


def main():
    rng = np.random.default_rng(SEED)
    ms = load_universe()
    keep = ["ticker", "event_ticker", "series", "cat", "category", "frequency", "fee_type", "fee_multiplier", "tier",
            "strike_type", "floor_strike", "cap_strike", "open_time", "close_time", "E", "latest_expiration_time",
            "settlement_ts", "result", "volume", "life_d", "title", "yes_sub_title"]
    ms[keep].to_parquet(OUT / "universe.parquet")
    print(f"universe: {len(ms):,} settled binary markets, {ms.event_ticker.nunique():,} events, {ms.series.nunique():,} series")
    print(ms.groupby("cat").agg(markets=("ticker", "size"), events=("event_ticker", "nunique"),
                                series=("series", "nunique"), vol=("volume", "sum")).to_string())

    el = ms[ms.volume >= 100]
    # one row per event with a weight favouring long-lived events
    ev = el.groupby(["cat", "series", "event_ticker"]).agg(life=("life_d", "max")).reset_index()
    ev["w"] = 1 + np.log1p(ev.life.clip(lower=0))
    ev["u"] = rng.random(len(ev)) ** (1 / ev.w)            # weighted sampling without replacement (Efraimidis-Spirakis)
    ev = ev.sort_values("u", ascending=False)
    ev = ev.groupby("series").head(EV_CAP)
    nmk = el.groupby("event_ticker").size().to_dict()
    picks = []
    for cat, g in ev.groupby("cat"):
        # round-robin over series so one series cannot dominate a category
        g = g.assign(rk=g.groupby("series").cumcount()).sort_values(["rk", "u"], ascending=[True, False])
        chosen, n = [], 0
        for r in g.itertuples():
            k = min(MK_CAP, nmk[r.event_ticker])
            chosen.append(r.event_ticker)
            n += k
            if n >= TARGET:
                break
        picks.extend(chosen)
    sm = el[el.event_ticker.isin(set(picks))]
    sm = sm.assign(u=rng.random(len(sm))).sort_values("u").groupby("event_ticker").head(MK_CAP).drop(columns="u")
    sm["want_trades"] = rng.random(len(sm)) < TRADE_FRAC
    sm[keep + ["want_trades"]].to_parquet(OUT / "sample.parquet")
    print(f"\nsample: {len(sm):,} markets, {sm.event_ticker.nunique():,} events, {sm.series.nunique():,} series; "
          f"{sm.want_trades.sum():,} with trades")
    print(sm.groupby("cat").agg(markets=("ticker", "size"), events=("event_ticker", "nunique"),
                                series=("series", "nunique"), life_med=("life_d", "median"),
                                life_gt30=("life_d", lambda x: (x > 30).sum())).to_string())

    # ladders: whole events of threshold / bracket ladders, non high-frequency series, >= 5 markets
    hf = {"fifteen_min", "hourly"}
    lad = ms[~ms.frequency.isin(hf) & ms.strike_type.isin(["greater", "less", "between", "greater_or_equal",
                                                           "less_or_equal"])]
    sz = lad.groupby("event_ticker").agg(n=("ticker", "size"), vol=("volume", "sum"), series=("series", "first"))
    sz = sz[(sz.n >= 5) & (sz.n <= 30) & (sz.vol >= 5000)].reset_index()
    sz = sz.assign(u=rng.random(len(sz))).sort_values("u").groupby("series").head(3).head(400)
    lad = lad[lad.event_ticker.isin(set(sz.event_ticker))]
    lad[keep].to_parquet(OUT / "ladders.parquet")
    print(f"\nladders: {len(lad):,} markets in {lad.event_ticker.nunique()} events, {lad.series.nunique()} series")


if __name__ == "__main__":
    main()
