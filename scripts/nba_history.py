"""NBA team and player game logs from stats.nba.com (via nba_api), 1996-97 to the current season.

Writes
  data/nba/team_games.parquet    one row per team per game (box score totals, W/L, plus-minus)
  data/nba/player_games.parquet  one row per player per game played (box score line, minutes, plus-minus)
  data/nba/preseason_player_games.parquet  preseason player lines (who played for whom before opening night)

Season types: Regular Season, PlayIn (2020-21 on), Playoffs. Re-running refetches only seasons from --since
(default: the current season) and keeps the rest, so the daily job stays cheap.

    .venv/Scripts/python scripts/nba_history.py --since 1996        # full backfill
    .venv/Scripts/python scripts/nba_history.py                     # refresh current season
"""
from __future__ import annotations

import argparse
import datetime as dt
import logging
import time
from pathlib import Path

import pandas as pd
from nba_api.stats.endpoints import leaguegamelog

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "nba"
TYPES = ["Regular Season", "PlayIn", "Playoffs"]
log = logging.getLogger("nba_history")


def season_str(y: int) -> str:
    return f"{y}-{str(y + 1)[-2:]}"


def current_season_start(today: dt.date | None = None) -> int:
    today = today or dt.date.today()
    return today.year if today.month >= 9 else today.year - 1


def fetch(season: str, kind: str, stype: str, tries: int = 4) -> pd.DataFrame:
    for i in range(tries):
        try:
            df = leaguegamelog.LeagueGameLog(season=season, player_or_team_abbreviation=kind,
                                             season_type_all_star=stype, timeout=60).get_data_frames()[0]
            return df.assign(SEASON=season, SEASON_TYPE=stype)
        except Exception as e:  # network hiccups / throttling
            log.warning("%s %s %s attempt %d: %s", season, kind, stype, i + 1, e)
            time.sleep(5 * (i + 1))
    raise RuntimeError(f"failed {season} {kind} {stype}")


def tidy(df: pd.DataFrame) -> pd.DataFrame:
    df = df.drop(columns=[c for c in ["VIDEO_AVAILABLE", "FANTASY_PTS"] if c in df], errors="ignore")
    df["GAME_DATE"] = pd.to_datetime(df.GAME_DATE).dt.date
    df["HOME"] = df.MATCHUP.str.contains(" vs. ")
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=int, default=None, help="first season start year to (re)fetch")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    OUT.mkdir(parents=True, exist_ok=True)
    last = current_season_start()
    first = args.since or last
    for kind, name, types in [("T", "team_games", TYPES), ("P", "player_games", TYPES),
                              ("P", "preseason_player_games", ["Pre Season"])]:
        path = OUT / f"{name}.parquet"
        old = pd.read_parquet(path) if path.exists() else None
        parts = []
        for y in range(first, last + 1):
            for st in types:
                if st == "PlayIn" and y < 2020:
                    continue
                df = fetch(season_str(y), kind, st)
                if len(df):
                    parts.append(tidy(df))
                time.sleep(0.8)
            log.info("%s %s: %d rows so far", name, season_str(y), sum(map(len, parts)))
        new = pd.concat(parts, ignore_index=True)
        if old is not None:
            old = old[~old.SEASON.isin(new.SEASON.unique())]
            new = pd.concat([old, new], ignore_index=True)
        new = new.sort_values(["GAME_DATE", "GAME_ID"]).reset_index(drop=True)
        new.to_parquet(path, compression="zstd")
        log.info("wrote %s: %d rows, seasons %s..%s", path.name, len(new), new.SEASON.min(), new.SEASON.max())


if __name__ == "__main__":
    main()
