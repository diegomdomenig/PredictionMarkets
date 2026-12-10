"""NBA game table and Kalshi benchmark prices.

games()          one row per game, home perspective: game_id, season (start year), stype, date, home/away team ids
                 and abbreviations, points, home_win, rest days
kalshi_prices()  Kalshi home-win probability at fixed times before the scheduled tip (ESPN start time), from
                 1-minute bid/ask candles of both team markets
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
NBA = ROOT / "data" / "nba"
R = ROOT.as_posix()

# evaluation design (fixed up front, see reports/NBA model log.md). Seasons are named by start year.
TRAIN_END = 2023   # <= 2023-24: fit model parameters
TUNE = 2024        # 2024-25: choose between model variants on accuracy (Kalshi covers only its playoffs)
VALID = 2025       # 2025-26: compare with Kalshi prices (full season on Kalshi); look sparingly
TEST = 2026        # 2026-27 to date + live paper trading: final holdout, touched once per finished model


def season_year(s: str) -> int:
    return int(s[:4])


def games() -> pd.DataFrame:
    tg = pd.read_parquet(NBA / "team_games.parquet")
    tg["date"] = pd.to_datetime(tg.GAME_DATE)
    h = tg[tg.HOME]
    a = tg[~tg.HOME]
    g = h.merge(a, on="GAME_ID", suffixes=("_h", "_a"))
    out = pd.DataFrame({
        "game_id": g.GAME_ID, "season": g.SEASON_h.map(season_year), "stype": g.SEASON_TYPE_h, "date": g.date_h,
        "home_id": g.TEAM_ID_h, "away_id": g.TEAM_ID_a, "home": g.TEAM_ABBREVIATION_h, "away": g.TEAM_ABBREVIATION_a,
        "home_name": g.TEAM_NAME_h, "away_name": g.TEAM_NAME_a,
        "home_pts": g.PTS_h, "away_pts": g.PTS_a,
    })
    out["home_win"] = (out.home_pts > out.away_pts).astype(int)
    out = out.sort_values(["date", "game_id"]).reset_index(drop=True)
    # rest: days since the team's previous game (any season type); 10 = first game of the season or long break
    long = pd.concat([out[["game_id", "date", "home_id"]].rename(columns={"home_id": "team"}).assign(side="h"),
                      out[["game_id", "date", "away_id"]].rename(columns={"away_id": "team"}).assign(side="a")])
    long = long.sort_values(["team", "date"])
    long["rest"] = long.groupby("team").date.diff().dt.days.clip(upper=10).fillna(10)
    long["g3"] = long.groupby("team").date.transform(lambda s: _games_in_window(s, 4))  # games in last 4 days incl. this
    for side in ("h", "a"):
        x = long[long.side == side].set_index("game_id")
        out[f"rest_{side}"] = out.game_id.map(x.rest)
        out[f"g4d_{side}"] = out.game_id.map(x.g3)
    return out


def _games_in_window(dates: pd.Series, days: int) -> pd.Series:
    d = dates.values.astype("datetime64[D]").astype(np.int64)
    lo = np.searchsorted(d, d - days + 1, side="left")
    return pd.Series(np.arange(len(d)) - lo + 1, index=dates.index)


def nickname(name: str) -> str:
    return name.split()[-1].lower()


def kalshi_prices(offsets_min=(1440, 120, 30), max_stale_min: int = 60) -> pd.DataFrame:
    """Kalshi P(home win) per NBA game at each offset before the scheduled tip.

    For each team market: the last 1-minute candle at or before T with a two-sided quote, at most max_stale_min
    old. p_home = mean of the home market's mid and 1 - the away market's mid (when both exist). Also returns
    the home market's ask/bid and the away market's ask/bid, for trading simulations.
    """
    con = duckdb.connect()
    ev = con.execute(f"""
        select k.event_ticker, k.start_ts, k.home as espn_home, k.away as espn_away,
               m.ticker, m.result
        from '{R}/data/kalshi/games.parquet' k
        join read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true) m using (event_ticker)
        where k.series = 'KXNBAGAME' and k.matched and m.result in ('yes', 'no')
    """).df()
    g = games()
    ev["date"] = pd.to_datetime(ev.start_ts, unit="s", utc=True).dt.tz_convert("US/Eastern").dt.tz_localize(None).dt.normalize()
    ev["hn"], ev["an"] = ev.espn_home.map(nickname), ev.espn_away.map(nickname)
    g["hn"], g["an"] = g.home_name.map(nickname), g.away_name.map(nickname)
    e1 = ev.drop_duplicates("event_ticker").merge(g[["game_id", "date", "hn", "an", "home_win"]], on=["date", "hn", "an"])
    # which market is the home team's: the one whose result equals the realized home result (identity only)
    mk = ev.merge(e1[["event_ticker", "game_id", "home_win"]], on="event_ticker")
    mk["is_home"] = (mk.result == "yes") == (mk.home_win == 1)
    rows = []
    for off in offsets_min:
        mk_t = mk.assign(t=(mk.start_ts - off * 60).astype("int64"))
        con.register("mk_t", mk_t[["game_id", "ticker", "is_home", "t"]])
        q = con.execute(f"""
            with c as (select ticker, ts, bid_c / 1e4 as bid, ask_c / 1e4 as ask
                       from read_parquet('{R}/data/kalshi/candles/series=KXNBAGAME/*.parquet')
                       where bid_c > 0 and ask_c < 10000 and ask_c > bid_c)
            select mk_t.game_id, mk_t.is_home, c.bid, c.ask, mk_t.t - c.ts as age
            from mk_t asof left join c on mk_t.ticker = c.ticker and c.ts <= mk_t.t
        """).df()
        q = q[q.age <= max_stale_min * 60]
        hm = q[q.is_home].set_index("game_id")
        aw = q[~q.is_home].set_index("game_id")
        d = pd.DataFrame(index=sorted(set(hm.index) | set(aw.index)))
        d["home_bid"], d["home_ask"] = hm.bid, hm.ask
        d["away_bid"], d["away_ask"] = aw.bid, aw.ask
        mid_h = (d.home_bid + d.home_ask) / 2
        mid_a = 1 - (d.away_bid + d.away_ask) / 2
        d["p_kalshi"] = pd.concat([mid_h, mid_a], axis=1).mean(axis=1)
        d["offset_min"] = off
        rows.append(d.rename_axis("game_id").reset_index())
    out = pd.concat(rows, ignore_index=True)
    tick = mk.pivot_table(index="game_id", columns="is_home", values="ticker", aggfunc="first")
    out["home_ticker"] = out.game_id.map(tick.get(True))
    out["away_ticker"] = out.game_id.map(tick.get(False))
    out["start_ts"] = out.game_id.map(mk.groupby("game_id").start_ts.first())
    return out
