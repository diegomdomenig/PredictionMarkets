"""H13: Kalshi vs Polymarket on the same games - price gaps, apparent arbitrage, lead-lag, accuracy.

Preliminary: Polymarket 1-min history only reaches back ~8 days per daily run, so the sample is the window the
archive covers. Polymarket game-winner markets (sportsMarketType = moneyline) are matched to Kalshi markets:
  - US-style: one market with outcomes [A, B]; we store the price of A's token. Kalshi team market for A
    gets p, for B gets 1 - p.
  - Soccer: three Yes/No markets "Will X win on ...?" / "... end in a draw?"; matched to the Kalshi team / Tie
    market.
Game identity via the ESPN match of the Kalshi event (start within 3 h of Polymarket gameStartTime) and team
names (pmlab.games.score).

Per matched market, on a 1-min grid from start - 6 h to the ESPN end: Kalshi bid/ask (latest candle <= 120 s
old) and the Polymarket price (latest point <= 120 s old; Polymarket's history is a single price series,
no bid/ask, so "arbitrage" here is indicative only).

Outputs:
  gaps       |Kalshi mid - Polymarket| by phase (pre / in), percentiles
  arb        share of minutes where Kalshi bid > PM + x or Kalshi ask < PM - x (x = 2c, 3c, 5c)
  leadlag    in play: regress 1-min Kalshi mid change on the previous minute's Polymarket change and vice versa
  accuracy   at start - 30 min: Brier score and log loss of Kalshi mid vs Polymarket price on the same markets

    .venv/Scripts/python analysis/h13_cross_venue.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pmlab.games import SERIES_TO_LEAGUE, score  # noqa: E402

OUTDIR = ROOT / "analysis" / "output"
R = ROOT.as_posix()


def pm_markets(con) -> pd.DataFrame:
    pm = con.execute(f"""
        select distinct on (conditionId) conditionId, question, outcomes, clobTokenIds, gameStartTime, event_title,
               event_seriesSlug, negRisk, volumeNum, feesEnabled, takerBaseFee
        from read_parquet('{R}/data/polymarket/markets/*.parquet', union_by_name = true)
        where sportsMarketType = 'moneyline' and gameStartTime is not null
        order by conditionId, snapshot_ts desc
    """).df()
    pm["token0"] = pm.clobTokenIds.map(lambda s: json.loads(s)[0] if s else None)
    pm["outs"] = pm.outcomes.map(lambda s: json.loads(s) if s else [])
    pm["start"] = pd.to_datetime(pm.gameStartTime, utc=True, format="mixed").dt.as_unit("s").astype("int64")
    return pm


def kalshi_markets(con, lo: int, hi: int) -> pd.DataFrame:
    return con.execute(f"""
        select m.ticker, m.event_ticker, m.series, m.yes_sub_title, split_part(m.ticker, '-', 3) as code,
               m.result = 'yes' as win, k.start_ts, k.home, k.away, k.espn_id::varchar as espn_id
        from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true) m
        join '{R}/data/kalshi/games.parquet' k using (event_ticker)
        where k.matched and m.result in ('yes', 'no') and k.start_ts between {lo} and {hi}
    """).df()


def match(pm: pd.DataFrame, km: pd.DataFrame) -> pd.DataFrame:
    """-> rows (ticker, token, sign): Kalshi YES price ~ PM price if sign = +1, 1 - PM price if -1."""
    out = []
    km = km.copy()
    km["is_tie"] = (km.code == "TIE") | km.yes_sub_title.fillna("").str.lower().str.contains("tie")
    by_ev = {e: g for e, g in km.groupby("event_ticker")}
    ev_start = km.groupby("event_ticker").agg(start=("start_ts", "first"), home=("home", "first"), away=("away", "first"))

    def side_of(k):  # which ESPN side a Kalshi team market is for
        return "home" if score(k.yes_sub_title, k.home) >= score(k.yes_sub_title, k.away) else "away"
    for r in pm.itertuples():
        title = r.event_title or r.question or ""
        if "(W)" in title or " vs" not in title or not r.token0:
            continue
        cand = ev_start[(ev_start.start - r.start).abs() <= 3 * 3600]
        t1, t2 = title.split(" vs")[0], title.split(" vs")[1].lstrip(". ")
        best, bs = None, 0.0
        for ev, c in cand.iterrows():
            # both teams must match (min of the two scores), same orientation
            s = max(min(score(t1, c.home), score(t2, c.away)), min(score(t1, c.away), score(t2, c.home)))
            if s > bs:
                best, bs = ev, s
        if best is None or bs < 1:
            continue
        c = ev_start.loc[best]
        g = by_ev[best]
        if r.outs[:2] == ["Yes", "No"]:  # soccer-style: one Yes/No market per outcome
            q = r.question or ""
            if "draw" in q.lower():
                hit = [(k, 1) for k in g[g.is_tie].ticker]
            else:
                m = re.match(r"Will (.+?) win", q)
                if not m:
                    continue
                pside = "home" if score(m[1], c.home) >= score(m[1], c.away) else "away"
                hit = [(k.ticker, 1) for k in g[~g.is_tie].itertuples() if side_of(k) == pside]
        elif len(r.outs) == 2:
            a = r.outs[0]
            aside = "home" if score(a, c.home) >= score(a, c.away) else "away"
            hit = [(k.ticker, 1 if side_of(k) == aside else -1) for k in g[~g.is_tie].itertuples()]
        else:
            continue
        for t, sg in hit:
            out.append(dict(ticker=t, token=r.token0, sign=sg, conditionId=r.conditionId, mscore=bs,
                            vol=float(r.volumeNum or 0)))
    out = pd.DataFrame(out)
    # one Polymarket market per Kalshi ticker: best name match, then highest volume
    return out.sort_values(["mscore", "vol"], ascending=False).drop_duplicates("ticker")


def main():
    OUTDIR.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 250)
    con = duckdb.connect()
    pr = f"read_parquet('{R}/data/polymarket/prices_1m/*/*.parquet', hive_partitioning = false)"
    lo, hi = con.execute(f"select min(ts), max(ts) from {pr}").fetchall()[0]
    pm = pm_markets(con)
    km = kalshi_markets(con, lo, hi)
    mp = match(pm, km)
    km = km.merge(mp, on="ticker")
    print(f"Polymarket window {pd.to_datetime(lo, unit='s')} .. {pd.to_datetime(hi, unit='s')}; "
          f"matched Kalshi markets: {len(km):,} in {km.event_ticker.nunique():,} games")
    print(km.groupby("series").event_ticker.nunique().rename("games").to_string())
    km["start_ts"] = km.start_ts.astype("int64")
    con.register("km", km[["ticker", "event_ticker", "series", "win", "start_ts", "espn_id", "token", "sign"]])
    grid = con.execute(f"""
    with ge as (select espn_id::varchar as espn_id, max(ts)::bigint as end_ts from read_parquet('{R}/data/espn/plays/*/*.parquet', hive_partitioning = true)
                where ts is not null group by 1),
    g as (select km.*, coalesce(ge.end_ts, km.start_ts + 4 * 3600) as end_ts,
                 unnest(range((km.start_ts - 6 * 3600) // 60 * 60, coalesce(ge.end_ts, km.start_ts + 4 * 3600), 60)) as t
          from km left join ge using (espn_id)),
    c as (select ticker, ts, bid_c / 1e4 as bid, ask_c / 1e4 as ask
          from read_parquet('{R}/data/kalshi/candles/*/*.parquet', hive_partitioning = false)
          where bid_c > 0 and ask_c < 10000 and ask_c > bid_c and ticker in (select ticker from km)),
    p as (select token, ts, price / 1e4 as pp from {pr} where token in (select token from km)),
    gk as (select g.*, c.bid, c.ask, c.ts as kts from g asof left join c on g.ticker = c.ticker and c.ts <= g.t)
    select gk.ticker, gk.event_ticker, gk.series, gk.win, gk.start_ts, gk.end_ts, gk.t, gk.bid, gk.ask, gk.sign,
           case when gk.t - gk.kts <= 120 then (gk.bid + gk.ask) / 2 end as kmid,
           case when gk.t - p.ts <= 120 then (case when gk.sign = 1 then p.pp else 1 - p.pp end) end as pmp
    from gk asof left join p on gk.token = p.token and p.ts <= gk.t
    """).df()
    grid = grid[grid.kmid.notna() & grid.pmp.notna()].copy()
    grid["phase"] = np.where(grid.t < grid.start_ts, "pre", "in")
    grid["gap"] = grid.kmid - grid.pmp
    # name-matching errors (e.g. 'Los Angeles' Clippers vs Lakers, PSG vs Paris FC) show up as a constant gap
    med = grid.groupby("ticker").gap.apply(lambda s: s.abs().median())
    bad = med[med > 0.10].index
    print(f"dropping {len(bad)} of {len(med)} markets with median |gap| > 10c (team mapping errors): {list(bad)}")
    grid = grid[~grid.ticker.isin(bad)]
    print(f"\nminutes with both prices fresh: {len(grid):,}")
    grid.to_parquet(ROOT / "data" / "h13_grid.parquet")

    gaps = grid.groupby("phase").gap.agg(n="size", mean="mean", abs_mean=lambda s: s.abs().mean(),
                                         p50=lambda s: s.abs().quantile(.5), p90=lambda s: s.abs().quantile(.9),
                                         p99=lambda s: s.abs().quantile(.99))
    print("\nGAP Kalshi mid - Polymarket price (probability units)")
    print(gaps.to_string(float_format=lambda v: f"{v:.4f}"))
    rows = []
    for x in (0.02, 0.03, 0.05):
        for ph, g in grid.groupby("phase"):
            hit = (g.bid > g.pmp + x) | (g.ask < g.pmp - x)
            rows.append(dict(phase=ph, threshold=x, share_minutes=hit.mean(), games=g[hit].event_ticker.nunique()))
    arb = pd.DataFrame(rows)
    print("\nAPPARENT ARBITRAGE: Kalshi bid > PM + x or Kalshi ask < PM - x (PM has no bid/ask: indicative)")
    print(arb.to_string(index=False, float_format=lambda v: f"{v:.4f}"))

    ll = grid[grid.phase == "in"].sort_values(["ticker", "t"]).copy()
    ll["dk"] = ll.groupby("ticker").kmid.diff()
    ll["dp"] = ll.groupby("ticker").pmp.diff()
    ll["dk_prev"] = ll.groupby("ticker").dk.shift(1)
    ll["dp_prev"] = ll.groupby("ticker").dp.shift(1)
    ll = ll.dropna(subset=["dk", "dp", "dk_prev", "dp_prev"])

    def ols(y, x):
        X = np.column_stack([np.ones(len(x)), x])
        return np.linalg.lstsq(X, y, rcond=None)[0][1]
    lead = pd.DataFrame([
        dict(model="dKalshi(t) on dPM(t-1)", beta=ols(ll.dk, ll.dp_prev), corr=np.corrcoef(ll.dk, ll.dp_prev)[0, 1]),
        dict(model="dPM(t) on dKalshi(t-1)", beta=ols(ll.dp, ll.dk_prev), corr=np.corrcoef(ll.dp, ll.dk_prev)[0, 1]),
        dict(model="contemporaneous", beta=ols(ll.dp, ll.dk), corr=np.corrcoef(ll.dp, ll.dk)[0, 1]),
    ])
    print(f"\nLEAD-LAG in play (1-min changes, {len(ll):,} obs): positive beta on the lag = that venue leads")
    print(lead.to_string(index=False, float_format=lambda v: f"{v:.4f}"))

    snap = grid[(grid.t >= grid.start_ts - 1800 - 60) & (grid.t <= grid.start_ts - 1800)].groupby("ticker").last()
    y = snap.win.astype(float)

    def lls(p):
        p = p.clip(0.005, 0.995)
        return -(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()
    acc = pd.DataFrame([dict(venue="Kalshi mid", markets=len(snap), brier=((snap.kmid - y) ** 2).mean(), logloss=lls(snap.kmid)),
                        dict(venue="Polymarket", markets=len(snap), brier=((snap.pmp - y) ** 2).mean(), logloss=lls(snap.pmp))])
    print("\nACCURACY at start - 30 min (same markets)")
    print(acc.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    fees = pm[pm.conditionId.isin(mp.conditionId)][["feesEnabled", "takerBaseFee"]].value_counts().head()
    print("\nPolymarket fee fields on matched markets:\n", fees.to_string())
    for k, v in dict(gaps=gaps.reset_index(), arb=arb, leadlag=lead, accuracy=acc).items():
        v.to_csv(OUTDIR / f"h13_{k}.csv", index=False)


if __name__ == "__main__":
    main()
