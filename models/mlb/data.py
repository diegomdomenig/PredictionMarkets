"""MLB game table, player box rows and Kalshi benchmark prices.

games()          one row per completed game (regular season + postseason), home perspective
box()            one row per player per game (batting and pitching lines, batting slot, pitcher order)
kalshi_prices()  Kalshi P(home win) at fixed times before the scheduled first pitch (MLB Stats API start time),
                 from 1-minute bid/ask candles of both team markets
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
MLB = ROOT / "data" / "mlb"
R = ROOT.as_posix()

# evaluation design, fixed before modelling (see reports/MLB model log.md). Seasons = calendar years.
TRAIN_END = 2023  # <= 2023: fit parameters
TUNE = 2024       # choose between variants (no Kalshi prices)
VALID = 2025      # compare with Kalshi (markets from mid-April 2025; opened ~11 h before first pitch)
TEST = 2026       # holdout: looked at once per finished model

NAME_FIX = {"Oakland Athletics": "Athletics", "Cleveland Indians": "Cleveland Guardians",
            "Florida Marlins": "Miami Marlins", "Tampa Bay Devil Rays": "Tampa Bay Rays",
            "Los Angeles Angels of Anaheim": "Los Angeles Angels", "Anaheim Angels": "Los Angeles Angels"}


def _read(kind: str) -> pd.DataFrame:
    parts = []
    for f in sorted((MLB / kind).glob("season=*.parquet")):
        x = pd.read_parquet(f)
        x["season"] = int(f.stem.split("=")[1])
        parts.append(x)
    return pd.concat(parts, ignore_index=True)


def games() -> pd.DataFrame:
    g = _read("games")
    g = g[g.coded.isin(["F", "O"]) & g.home_score.notna()].copy()
    g["season"] = g.season.astype(int)
    g["start"] = pd.to_datetime(g.start_utc, utc=True).dt.tz_localize(None)
    g["date"] = pd.to_datetime(g.official_date)
    g["home_win"] = (g.home_score > g.away_score).astype(int)
    g = g[g.home_score != g.away_score]  # a few suspended-then-abandoned ties
    g["postseason"] = (g.game_type != "R").astype(int)
    g = g.sort_values(["start", "game_pk"]).reset_index(drop=True)
    return g


def box() -> pd.DataFrame:
    return _read("box")


def kalshi_prices(offsets_min=(1440, 360, 120, 30), max_stale_min: int = 60) -> pd.DataFrame:
    con = duckdb.connect()
    ev = con.execute(f"""
        select k.event_ticker, k.start_ts, k.home as k_home, k.away as k_away, m.ticker, m.result
        from '{R}/data/kalshi/games.parquet' k
        join read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true) m using (event_ticker)
        where k.series = 'KXMLBGAME' and k.matched and m.result in ('yes', 'no')
    """).df()
    g = games()
    g["hn"] = g.home.replace(NAME_FIX)
    g["an"] = g.away.replace(NAME_FIX)
    e1 = ev.drop_duplicates("event_ticker").copy()
    e1["kt"] = pd.to_datetime(e1.start_ts, unit="s")
    # same teams, start times within 6 h (doubleheaders: nearest start)
    c = e1.merge(g[["game_pk", "hn", "an", "start", "home_win"]], left_on=["k_home", "k_away"], right_on=["hn", "an"])
    c["dt"] = (c.kt - c.start).abs()
    c = c[c.dt <= pd.Timedelta(hours=6)].sort_values("dt").drop_duplicates("event_ticker").drop_duplicates("game_pk")
    mk = ev.merge(c[["event_ticker", "game_pk", "home_win", "start"]], on="event_ticker")
    mk["is_home"] = (mk.result == "yes") == (mk.home_win == 1)  # identity of the home market only
    mk["t0"] = (mk.start - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1)  # MLB Stats API first pitch
    rows = []
    for off in offsets_min:
        mk_t = mk.assign(t=(mk.t0 - off * 60).astype("int64"))
        con.register("mk_t", mk_t[["game_pk", "ticker", "is_home", "t"]])
        q = con.execute(f"""
            with c as (select ticker, ts, bid_c / 1e4 as bid, ask_c / 1e4 as ask
                       from read_parquet('{R}/data/kalshi/candles/series=KXMLBGAME/*.parquet')
                       where bid_c > 0 and ask_c < 10000 and ask_c > bid_c)
            select mk_t.game_pk, mk_t.is_home, c.bid, c.ask, mk_t.t - c.ts as age
            from mk_t asof left join c on mk_t.ticker = c.ticker and c.ts <= mk_t.t
        """).df()
        q = q[q.age <= max_stale_min * 60]
        hm = q[q.is_home].drop_duplicates("game_pk").set_index("game_pk")
        aw = q[~q.is_home].drop_duplicates("game_pk").set_index("game_pk")
        d = pd.DataFrame(index=sorted(set(hm.index) | set(aw.index)))
        d["home_bid"], d["home_ask"] = hm.bid, hm.ask
        d["away_bid"], d["away_ask"] = aw.bid, aw.ask
        d["p_kalshi"] = pd.concat([(d.home_bid + d.home_ask) / 2, 1 - (d.away_bid + d.away_ask) / 2], axis=1).mean(axis=1)
        d["offset_min"] = off
        rows.append(d.rename_axis("game_pk").reset_index())
    out = pd.concat(rows, ignore_index=True)
    tick = mk.pivot_table(index="game_pk", columns="is_home", values="ticker", aggfunc="first")
    out["home_ticker"] = out.game_pk.map(tick.get(True))
    out["away_ticker"] = out.game_pk.map(tick.get(False))
    out["start_ts"] = out.game_pk.map(mk.groupby("game_pk").t0.first())
    return out
