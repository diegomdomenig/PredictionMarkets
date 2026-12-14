"""Build the analysis sample: one row per settled Kalshi game-winner market, with its ESPN game.

Output: work/markets.parquet, work/events_all.parquet (all events incl. unmatched, for the sample table),
        work/espn_check.csv (Kalshi winner vs ESPN final score).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import CUTOFF, ESPN_LEAGUE, R, SERIES, SPLIT, WORK, con
import sys
sys.path.insert(0, R)
from pmlab.games import score  # noqa: E402  (team-name similarity used by the original matcher)


def main():
    c = con()
    s = ",".join(f"'{x}'" for x in SERIES)
    mk = c.execute(f"""
        select ticker, event_ticker, series, yes_sub_title, split_part(ticker, '-', 3) as code, result,
               epoch(cast(close_time as timestamptz)) as close_ts,
               epoch(cast(open_time as timestamptz)) as open_ts
        from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true)
        where series in ({s})
    """).df()
    g = pd.read_parquet(f"{R}/data/kalshi/games.parquet")
    ge = c.execute(f"""
        select espn_id, min(ts) as first_play, max(ts) as last_play, count(*) as n_plays
        from read_parquet('{R}/data/espn/plays/*/*.parquet', hive_partitioning = true)
        where ts is not null group by 1""").df()
    eg = c.execute(f"""select espn_id, neutral, league from read_parquet('{R}/data/espn/games/*.parquet')""").df()
    eg = eg.drop_duplicates("espn_id")
    ev = g.merge(ge, on="espn_id", how="left").merge(eg, on="espn_id", how="left")

    # all events (for the sample table): settled status and matching
    evs = mk.groupby("event_ticker").agg(series=("series", "first"),
                                         settled=("result", lambda r: r.isin(["yes", "no"]).all()),
                                         n_markets=("ticker", "size")).reset_index()
    evs = evs.merge(ev[["event_ticker", "matched", "start_ts", "first_play"]], on="event_ticker", how="left")
    evs.to_parquet(WORK / "events_all.parquet")

    m = mk[mk.result.isin(["yes", "no"])].merge(
        ev[ev.matched][["event_ticker", "espn_id", "start_ts", "home", "away", "home_score", "away_score",
                        "first_play", "last_play", "n_plays", "neutral"]], on="event_ticker")
    m = m[m.first_play.notna() & (m.start_ts < CUTOFF)].copy()
    m["yes_won"] = m.result == "yes"
    m["is_tie"] = (m.code == "TIE") | m.yes_sub_title.fillna("").str.lower().str.contains(r"\btie\b|draw")

    def side(r):
        if r.is_tie:
            return "draw"
        h, a = score(r.yes_sub_title, r.home), score(r.yes_sub_title, r.away)
        return "home" if h > a else "away" if a > h else None
    m["side"] = m.apply(side, axis=1)
    m["split"] = np.where(m.start_ts < SPLIT, "train", "test")
    m["first_play"] = m.first_play.astype("int64")
    m["last_play"] = m.last_play.astype("int64")
    m["start_ts"] = m.start_ts.astype("int64")

    # winner check against ESPN's final score (team markets only)
    t = m[m.side.isin(["home", "away"]) & m.home_score.notna()].copy()
    diff = t.home_score - t.away_score
    t["espn_yes"] = np.where(t.side == "home", diff > 0, diff < 0)
    t["espn_tie"] = diff == 0
    chk = t[~t.espn_tie].groupby("series").apply(lambda d: pd.Series(dict(
        markets=len(d), agree=(d.espn_yes == d.yes_won).mean())), include_groups=False)
    chk.to_csv(WORK / "espn_check.csv")
    print(chk.to_string())

    keep = ["ticker", "event_ticker", "series", "yes_sub_title", "code", "yes_won", "is_tie", "side", "close_ts",
            "open_ts", "espn_id", "start_ts", "first_play", "last_play", "n_plays", "home", "away", "home_score",
            "away_score", "neutral", "split"]
    m[keep].to_parquet(WORK / "markets.parquet")
    print(f"markets {len(m):,}, events {m.event_ticker.nunique():,}; "
          f"train events {m[m.split == 'train'].event_ticker.nunique():,}, test {m[m.split == 'test'].event_ticker.nunique():,}")
    print(m.groupby("series").event_ticker.nunique().to_string())


if __name__ == "__main__":
    main()
