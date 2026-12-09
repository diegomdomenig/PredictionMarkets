"""Play-by-play with wall-clock timestamps from ESPN's public summary API (no key), for every ESPN game that is
matched to a Kalshi event. Gives the real-time game state (period, clock, score) at any moment, the exact end
of the game, and the time of every goal / scoring play.

One request per game. Incremental: games already fetched (listed in _done_{league}.txt) are skipped; games
not yet final are retried on the next run.
Output: data/espn/plays/league={LEAGUE}/part-*.parquet
    columns: espn_id, seq, ts (unix s, from ESPN 'wallclock'), period, clock, home_score, away_score,
             scoring, side ('home'/'away'/None: team the play belongs to), type

Soccer summaries have no running score, only keyEvents; home/away score is rebuilt from goal events
(ESPN lists own goals under the team credited).

    .venv/Scripts/python scripts/espn_plays.py [leagues...] [--workers 6 --rate 10]
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pmlab import DATA, single_instance  # noqa: E402
from pmlab.games import SERIES_TO_LEAGUE  # noqa: E402
from pmlab.http import RateLimiter, get_json  # noqa: E402

BASE = "https://site.api.espn.com/apis/site/v2/sports"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from espn_schedule import LEAGUES  # noqa: E402

OUT = DATA / "espn" / "plays"
SOCCER = {"epl", "ucl", "uel", "laliga", "seriea", "bundesliga", "ligue1", "mls"}
log = logging.getLogger("espn_plays")
SCHEMA = pa.schema([
    ("espn_id", pa.string()), ("seq", pa.int32()), ("ts", pa.int64()), ("period", pa.int16()),
    ("clock", pa.string()), ("home_score", pa.int16()), ("away_score", pa.int16()), ("scoring", pa.bool_()),
    ("side", pa.string()), ("type", pa.string()),
])


def _ts(s):
    if not s:
        return None
    try:
        return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())
    except ValueError:
        return None


def _num(x):
    if isinstance(x, dict):
        x = x.get("number", x.get("value"))
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def parse(league: str, espn_id: str, j: dict) -> tuple[list[dict], bool]:
    comp = ((j.get("header") or {}).get("competitions") or [{}])[0]
    side_of = {str(c.get("id") or (c.get("team") or {}).get("id")): c.get("homeAway") for c in comp.get("competitors") or []}
    final = bool(((comp.get("status") or {}).get("type") or {}).get("completed"))
    if league in SOCCER:
        plays = j.get("keyEvents") or []
    else:
        plays = j.get("plays") or []
        if not plays and j.get("drives"):
            plays = [p for d in (j["drives"].get("previous") or []) for p in d.get("plays") or []]
    rows, hs, as_ = [], 0, 0
    for i, p in enumerate(plays):
        side = side_of.get(str((p.get("team") or {}).get("id")))
        typ = (p.get("type") or {}).get("text")
        scoring = bool(p.get("scoringPlay"))
        if league in SOCCER:
            if scoring and side:  # ESPN lists an own goal under the team it counts for
                hs, as_ = hs + (side == "home"), as_ + (side == "away")
            h, a = hs, as_
        else:
            h, a = _num(p.get("homeScore")), _num(p.get("awayScore"))
        rows.append(dict(espn_id=espn_id, seq=i, ts=_ts(p.get("wallclock")), period=_num(p.get("period")),
                         clock=(p.get("clock") or {}).get("displayValue"), home_score=h, away_score=a,
                         scoring=scoring, side=side, type=typ))
    return rows, final


def main():
    _lock = single_instance("espn_plays")  # noqa: F841
    ap = argparse.ArgumentParser()
    ap.add_argument("leagues", nargs="*")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--rate", type=float, default=10)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(DATA / "espn" / "plays.log")])
    games = pd.read_parquet(DATA / "kalshi" / "games.parquet")
    games = games[games.matched]
    games["league"] = games.series.map(SERIES_TO_LEAGUE)
    s, lim = requests.Session(), RateLimiter(args.rate)
    for lg in args.leagues or sorted(games.league.unique()):
        folder = OUT / f"league={lg}"
        folder.mkdir(parents=True, exist_ok=True)
        done_f = folder / "_done.txt"
        done = set(done_f.read_text().split()) if done_f.exists() else set()
        todo = sorted(set(games[games.league == lg].espn_id.astype(str)) - done)
        log.info("%s: %d games to fetch (%d done)", lg, len(todo), len(done))
        if not todo:
            continue
        path = LEAGUES[lg][0]
        path = path[0] if isinstance(path, list) else path  # summary endpoint works for qualifiers too

        def fetch(eid):
            j = get_json(s, f"{BASE}/{path}/summary", lim, params={"event": eid})
            return (eid, *parse(lg, eid, j)) if j else (eid, [], False)

        t0, buf, new_done, n = time.time(), [], [], 0
        with ThreadPoolExecutor(args.workers) as ex:
            for eid, rows, final in ex.map(fetch, todo):
                n += 1
                if final and rows:
                    buf.extend(rows)
                    new_done.append(eid)
                if len(buf) >= 500_000 or n == len(todo):
                    if buf:
                        part = folder / f"part-{int(time.time() * 1000)}.parquet"
                        pq.write_table(pa.Table.from_pylist(buf, schema=SCHEMA), part, compression="zstd",
                                       compression_level=9)
                    with done_f.open("a") as fh:
                        fh.write("".join(e + "\n" for e in new_done))
                    buf, new_done = [], []
                if n % 1000 == 0:
                    log.info("%s: %d/%d games, %.0fs", lg, n, len(todo), time.time() - t0)
        log.info("%s: finished %d games in %.0fs", lg, n, time.time() - t0)


if __name__ == "__main__":
    main()
