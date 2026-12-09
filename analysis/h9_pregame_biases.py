"""H9: pre-game pricing biases by market type - draws, home/away, popular teams, weekend, primetime.

One snapshot per market at ESPN start - 30 min: the latest 1-min candle with a two-sided quote, at most 2 min
old. For each group:
  resid      mean(outcome - mid) in cents: > 0 = underpriced at the mid
  buy_yes    return per $ of buying YES at the ask, after the 0.07 p(1-p) taker fee
  buy_no     return per $ of buying NO at (1 - bid), after fee
95% CIs by bootstrap over games. Groups:
  draw          soccer "Tie" markets vs team markets
  venue         home vs away team (neutral-site games excluded)
  popular       team in its league's top 20% by pre-game contracts traded in TRAIN games (< 2026) - the
                ranking uses no test-period information; results shown for TEST games only
  weekend       Sat/Sun vs weekday (US Eastern date of the start)
  primetime     US leagues: start 19:00-23:59 Eastern vs earlier

    .venv/Scripts/python analysis/h9_pregame_biases.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pmlab.games import score  # noqa: E402

OUTDIR = ROOT / "analysis" / "output"
R = ROOT.as_posix()
FEE = 0.07
SPLIT = int(pd.Timestamp("2026-01-01", tz="UTC").timestamp())
SOCCER = {"KXEPLGAME", "KXLALIGAGAME", "KXSERIEAGAME", "KXBUNDESLIGAGAME", "KXLIGUE1GAME", "KXMLSGAME",
          "KXUCLGAME", "KXUELGAME"}


def snapshot(con) -> pd.DataFrame:
    return con.execute(f"""
    with m as (
        select m.ticker, m.event_ticker, m.series, m.yes_sub_title, split_part(m.ticker, '-', 3) as code,
               m.result = 'yes' as win, k.start_ts, k.home, k.away, k.espn_id::varchar as espn_id
        from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true) m
        join '{R}/data/kalshi/games.parquet' k using (event_ticker)
        where k.matched and m.result in ('yes', 'no')
    ),
    tg as (select *, start_ts - 1800 as t from m),
    c as (
        select ticker, ts, bid_c / 1e4 as bid, ask_c / 1e4 as ask
        from read_parquet('{R}/data/kalshi/candles/*/*.parquet', hive_partitioning = false)
        where bid_c > 0 and ask_c < 10000 and ask_c > bid_c
    )
    select tg.*, c.bid, c.ask, (c.bid + c.ask) / 2 as mid, tg.t - c.ts as stale
    from tg asof join c on tg.ticker = c.ticker and c.ts <= tg.t
    """).df()


def summarize(d: pd.DataFrame, keys: list[str], n=1000, seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for k, g in d.groupby(keys, observed=True):
        ev = g.groupby("event_ticker").agg(r=("resid", "sum"), m=("one", "sum"),
                                           py=("pnl_yes", "sum"), cy=("ask", "sum"),
                                           pn=("pnl_no", "sum"), cn=("cost_no", "sum"))
        idx = rng.integers(0, len(ev), size=(n, len(ev)))

        def ci(num, den, scale=1.0):
            bs = scale * ev[num].to_numpy()[idx].sum(1) / ev[den].to_numpy()[idx].sum(1)
            return f"[{np.percentile(bs, 2.5):+.3f},{np.percentile(bs, 97.5):+.3f}]"
        rows.append({**dict(zip(keys, k if isinstance(k, tuple) else (k,))), "games": len(ev), "markets": len(g),
                     "avg_mid": g.mid.mean(), "win_rate": g.win.mean(),
                     "resid_c": 100 * ev.r.sum() / ev.m.sum(), "resid_ci": ci("r", "m", 100),
                     "buy_yes": ev.py.sum() / ev.cy.sum(), "yes_ci": ci("py", "cy"),
                     "buy_no": ev.pn.sum() / ev.cn.sum(), "no_ci": ci("pn", "cn")})
    return pd.DataFrame(rows)


def main():
    OUTDIR.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 250)
    con = duckdb.connect()
    d = snapshot(con)
    d = d[(d.stale <= 120) & d.mid.between(0.02, 0.98)].copy()
    d["win"] = d.win.astype(float)
    d["one"] = 1.0
    d["resid"] = d.win - d.mid
    d["pnl_yes"] = d.win - d.ask - FEE * d.ask * (1 - d.ask)
    d["cost_no"] = 1 - d.bid
    d["pnl_no"] = (1 - d.win) - d.cost_no - FEE * d.bid * (1 - d.bid)
    d["soccer"] = d.series.isin(SOCCER)
    d["split"] = np.where(d.start_ts < SPLIT, "train", "test")

    def side(r):
        if r.code == "TIE" or "tie" in (r.yes_sub_title or "").lower():
            return "draw"
        h, a = score(r.yes_sub_title, r.home), score(r.yes_sub_title, r.away)
        return "home" if h > a else "away" if a > h else None
    d["side"] = d.apply(side, axis=1)
    et = pd.to_datetime(d.start_ts, unit="s", utc=True).dt.tz_convert("America/New_York")
    d["weekend"] = np.where(et.dt.day_of_week >= 5, "weekend", "weekday")
    d["primetime"] = np.where(et.dt.hour >= 19, "19:00+ ET", "before 19:00 ET")
    neutral = con.execute(f"select distinct espn_id, neutral from read_parquet('{R}/data/espn/games/*.parquet')").df()
    d = d.merge(neutral.drop_duplicates("espn_id"), on="espn_id", how="left")
    # popularity ranked on TRAIN games only
    vol = con.execute(f"""
        select m.series, m.yes_sub_title as team, sum(t.count / 100.0) as contracts
        from read_parquet('{R}/data/kalshi/trades/*/*.parquet', hive_partitioning = false) t
        join read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true) m using (ticker)
        join '{R}/data/kalshi/games.parquet' k using (event_ticker)
        where k.matched and k.start_ts < {SPLIT} and t.ts_us / 1e6 < k.start_ts and split_part(m.ticker, '-', 3) <> 'TIE'
        group by all""").df()
    vol["rank_pct"] = vol.groupby("series").contracts.rank(pct=True, ascending=False)
    pop = set(zip(vol[vol.rank_pct <= 0.2].series, vol[vol.rank_pct <= 0.2].team))
    d["popular"] = [("popular" if (s, t) in pop else "other") for s, t in zip(d.series, d.yes_sub_title)]

    ff = lambda x: f"{x:,.3f}"  # noqa: E731
    out = {}
    print(f"markets with a fresh quote 30 min before start: {len(d):,} ({d.event_ticker.nunique():,} games)")
    out["draw"] = summarize(d[d.soccer], ["side", "split"])
    print("\nSOCCER: draw vs team markets (resid in cents; returns per $ after fee)")
    print(out["draw"].to_string(index=False, float_format=ff))
    out["draw_band"] = summarize(d[d.soccer & (d.side == "draw")].assign(
        band=lambda x: pd.cut(x.mid, [0, .22, .27, .32, 1], labels=["<22c", "22-27c", "27-32c", ">32c"])), ["band"])
    print("\n  draw markets by price")
    print(out["draw_band"].to_string(index=False, float_format=ff))
    teams = d[d.side.isin(["home", "away"]) & (d.neutral != True)]  # noqa: E712
    out["venue"] = summarize(teams, ["soccer", "side"])
    print("\nHOME vs AWAY (team markets, non-neutral)")
    print(out["venue"].to_string(index=False, float_format=ff))
    tm = d[d.side.isin(["home", "away"])]
    out["popular"] = summarize(tm[tm.split == "test"], ["soccer", "popular"])
    print("\nPOPULAR TEAMS (top 20% by 2025 pre-game volume) - TEST games (2026) only")
    print(out["popular"].to_string(index=False, float_format=ff))
    out["popular_fav"] = summarize(tm[(tm.split == "test")].assign(fav=lambda x: np.where(x.mid >= 0.5, "fav", "dog")),
                                   ["popular", "fav"])
    print("\n  by favourite / underdog")
    print(out["popular_fav"].to_string(index=False, float_format=ff))
    out["weekend"] = summarize(tm.assign(fav=lambda x: np.where(x.mid >= 0.5, "fav", "dog")), ["soccer", "weekend", "fav"])
    print("\nWEEKEND vs WEEKDAY (team markets)")
    print(out["weekend"].to_string(index=False, float_format=ff))
    out["primetime"] = summarize(tm[~tm.soccer].assign(fav=lambda x: np.where(x.mid >= 0.5, "fav", "dog")),
                                 ["primetime", "fav"])
    print("\nPRIMETIME (US leagues, team markets)")
    print(out["primetime"].to_string(index=False, float_format=ff))
    for k, v in out.items():
        v.to_csv(OUTDIR / f"h9_{k}.csv", index=False)


if __name__ == "__main__":
    main()
