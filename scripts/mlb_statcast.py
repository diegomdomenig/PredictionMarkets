"""Statcast pitch-level data from Baseball Savant's public CSV search, 2015 onward (regular season + postseason).

Writes data/mlb/statcast/season=YYYY/part-<first date>.parquet, one file per chunk of CHUNK_DAYS days, keeping
only the columns the model uses. Resumable (existing chunk files are skipped). Savant returns at most 25,000 rows
per query; a chunk that hits the cap is split into single days.
    .venv/Scripts/python scripts/mlb_statcast.py [--first 2015] [--last 2026]
"""
from __future__ import annotations

import argparse
import io
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "mlb" / "statcast"
URL = "https://baseballsavant.mlb.com/statcast_search/csv"
CHUNK_DAYS = 4
CAP = 25000
WORKERS = 2
KEEP = ["game_pk", "game_date", "pitcher", "batter", "stand", "p_throws", "inning_topbot", "inning", "at_bat_number",
        "pitch_number", "balls", "strikes", "pitch_type", "release_speed", "release_spin_rate", "release_extension",
        "pfx_x", "pfx_z", "plate_x", "plate_z", "zone", "type", "description", "events", "bb_type", "launch_speed",
        "launch_angle", "estimated_woba_using_speedangle", "woba_value", "woba_denom", "game_type"]

log = logging.getLogger("mlb_statcast")
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (research script)"


def query(d0: str, d1: str, tries: int = 5) -> pd.DataFrame:
    params = {"all": "true", "type": "details", "hfGT": "R|F|D|L|W|", "game_date_gt": d0, "game_date_lt": d1,
              "player_type": "pitcher"}
    for i in range(tries):
        try:
            r = S.get(URL, params=params, timeout=180)
            if r.status_code == 200:
                txt = r.content.decode("utf-8-sig")
                if not txt.strip():
                    return pd.DataFrame(columns=KEEP)
                df = pd.read_csv(io.StringIO(txt), low_memory=False)
                return df[[c for c in KEEP if c in df.columns]]
            log.warning("%s..%s -> %s", d0, d1, r.status_code)
        except (requests.RequestException, pd.errors.ParserError) as e:
            log.warning("%s..%s -> %s", d0, d1, e)
        time.sleep(10 * (i + 1))
    raise RuntimeError(f"failed {d0}..{d1}")


def chunk(dates: list[pd.Timestamp], season: int) -> int:
    path = OUT / f"season={season}" / f"part-{dates[0]:%Y-%m-%d}.parquet"
    if path.exists():
        return -1
    df = query(f"{dates[0]:%Y-%m-%d}", f"{dates[-1]:%Y-%m-%d}")
    if len(df) >= CAP:
        df = pd.concat([query(f"{d:%Y-%m-%d}", f"{d:%Y-%m-%d}") for d in dates], ignore_index=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path)
    return len(df)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--first", type=int, default=2015)
    ap.add_argument("--last", type=int, default=2026)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    games = pd.concat([pd.read_parquet(f, columns=["official_date", "coded"]).assign(season=int(f.stem.split("=")[1]))
                       for f in (ROOT / "data" / "mlb" / "games").glob("season=*.parquet")])
    games = games[games.coded.isin(["F", "O"])]
    for y in range(a.first, a.last + 1):
        days = sorted(pd.to_datetime(games[games.season == y].official_date).unique())
        chunks = [days[i:i + CHUNK_DAYS] for i in range(0, len(days), CHUNK_DAYS)]
        t0, n = time.time(), 0
        with ThreadPoolExecutor(WORKERS) as ex:
            for k in ex.map(lambda c: chunk(c, y), chunks):
                n += max(k, 0)
        log.info("%d done: %d chunks, %d new pitches, %.0fs", y, len(chunks), n, time.time() - t0)


if __name__ == "__main__":
    main()
