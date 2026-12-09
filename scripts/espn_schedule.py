"""Game schedule + results from ESPN's public scoreboard API (no key). Gives exact start times,
which Kalshi does not expose, plus final scores.

Incremental: days already fetched (and at least 2 days old) are skipped.
Output: data/espn/games/league={LEAGUE}.parquet

    .venv/Scripts/python scripts/espn_schedule.py                 # all leagues since 2025-04-01
    .venv/Scripts/python scripts/espn_schedule.py --start 2025-09-01 nfl
"""
from __future__ import annotations

import argparse
import logging
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pmlab import DATA, single_instance  # noqa: E402
from pmlab.http import RateLimiter, get_json  # noqa: E402

BASE = "https://site.api.espn.com/apis/site/v2/sports"
# our league key -> (espn path, extra params, Kalshi series)
LEAGUES = {
    "nba": ("basketball/nba", {}, "KXNBAGAME"),
    "wnba": ("basketball/wnba", {}, "KXWNBAGAME"),
    "ncaamb": ("basketball/mens-college-basketball", {"groups": 50}, "KXNCAAMBGAME"),
    "nfl": ("football/nfl", {}, "KXNFLGAME"),
    "ncaaf": ("football/college-football", [{"groups": 80}, {"groups": 81}], "KXNCAAFGAME"),  # FBS + FCS
    "nhl": ("hockey/nhl", {}, "KXNHLGAME"),
    "mlb": ("baseball/mlb", {}, "KXMLBGAME"),
    "epl": ("soccer/eng.1", {}, "KXEPLGAME"),
    "ucl": (["soccer/uefa.champions", "soccer/uefa.champions_qual"], {}, "KXUCLGAME"),
    "uel": (["soccer/uefa.europa", "soccer/uefa.europa_qual"], {}, "KXUELGAME"),
    "laliga": ("soccer/esp.1", {}, "KXLALIGAGAME"),
    "seriea": ("soccer/ita.1", {}, "KXSERIEAGAME"),
    "bundesliga": ("soccer/ger.1", {}, "KXBUNDESLIGAGAME"),
    "ligue1": ("soccer/fra.1", {}, "KXLIGUE1GAME"),
    "mls": ("soccer/usa.1", {}, "KXMLSGAME"),
}
OUT = DATA / "espn" / "games"
log = logging.getLogger("espn")
SCHEMA = pa.schema([
    ("league", pa.string()), ("espn_id", pa.string()), ("day", pa.string()), ("start_ts", pa.int64()),
    ("status", pa.string()), ("completed", pa.bool_()), ("name", pa.string()),
    ("home", pa.string()), ("home_abbr", pa.string()), ("home_score", pa.int32()),
    ("away", pa.string()), ("away_abbr", pa.string()), ("away_score", pa.int32()),
    ("neutral", pa.bool_()), ("period", pa.int32()),
])


def parse(league: str, day: str, j: dict) -> list[dict]:
    rows = []
    for e in j.get("events") or []:
        if not e.get("date"):
            continue  # occasional TBD placeholder events
        comp = (e.get("competitions") or [{}])[0]
        cs = {c.get("homeAway"): c for c in comp.get("competitors") or []}
        h, a = cs.get("home", {}), cs.get("away", {})

        def score(c):
            try:
                return int(float(c.get("score")))
            except (TypeError, ValueError):
                return None
        st = e.get("status", {})
        rows.append(dict(
            league=league, espn_id=str(e.get("id")), day=day,
            start_ts=int(datetime.fromisoformat(e["date"].replace("Z", "+00:00")).timestamp()),
            status=st.get("type", {}).get("name"), completed=bool(st.get("type", {}).get("completed")),
            name=e.get("name"),
            home=h.get("team", {}).get("displayName"), home_abbr=h.get("team", {}).get("abbreviation"),
            home_score=score(h),
            away=a.get("team", {}).get("displayName"), away_abbr=a.get("team", {}).get("abbreviation"),
            away_score=score(a), neutral=bool(comp.get("neutralSite")), period=st.get("period"),
        ))
    return rows


def main():
    _lock = single_instance("espn_schedule")  # noqa: F841
    ap = argparse.ArgumentParser()
    ap.add_argument("leagues", nargs="*")
    ap.add_argument("--start", default="2025-04-01")
    ap.add_argument("--rate", type=float, default=10)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    OUT.mkdir(parents=True, exist_ok=True)
    s, lim = requests.Session(), RateLimiter(args.rate)
    today = date.today()
    days = []
    d = date.fromisoformat(args.start)
    while d <= today + timedelta(days=1):
        days.append(d)
        d += timedelta(days=1)

    for lg in args.leagues or LEAGUES:
        path, extra, _ = LEAGUES[lg]
        f = OUT / f"league={lg}.parquet"
        old = pq.read_table(f).to_pylist() if f.exists() else []
        fresh_cut = (today - timedelta(days=2)).strftime("%Y%m%d")
        side = OUT / f"_days_{lg}.txt"
        seen_days = set(side.read_text().split()) if side.exists() else set()
        have = {r["day"] for r in old if r["day"] < fresh_cut} | {x for x in seen_days if x < fresh_cut}
        keep = [r for r in old if r["day"] < fresh_cut]
        todo = [x.strftime("%Y%m%d") for x in days if x.strftime("%Y%m%d") not in have]

        variants = [(pth, ex_) for pth in (path if isinstance(path, list) else [path])
                    for ex_ in (extra if isinstance(extra, list) else [extra])]

        def fetch(day):
            # limit=1000 makes ESPN silently truncate football to 25 games; 500 returns everything
            return [r for pth, ex_ in variants
                    for r in parse(lg, day, get_json(s, f"{BASE}/{pth}/scoreboard", lim,
                                                     params={"dates": day, "limit": 500, **ex_}) or {})]
        with ThreadPoolExecutor(6) as ex:
            new = [r for rows in ex.map(fetch, todo) for r in rows]
        side.write_text("\n".join(sorted(have | set(todo))))  # also remembers days with no games
        rows = keep + new
        rows = list({(r["espn_id"]): r for r in rows}.values())
        pq.write_table(pa.Table.from_pylist(rows, schema=SCHEMA), f, compression="zstd")
        log.info("%s: %d days fetched, %d games total", lg, len(todo), len(rows))


if __name__ == "__main__":
    main()
