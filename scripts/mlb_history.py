"""MLB history from the public MLB Stats API (statsapi.mlb.com, no key).

Per season:
  data/mlb/games/season=YYYY.parquet   one row per game (regular season + postseason): ids, start time (UTC), teams,
                                       score, venue, day/night, doubleheader, probable pitchers, weather/wind text
  data/mlb/box/season=YYYY.parquet     one row per player per game: batting order slot, position, batting line,
                                       pitching line, pitcher order (1 = starting pitcher)
  data/mlb/people.parquet              handedness and birth date for every player seen

Resumable: a season is skipped if both files exist, except with --since (refetch from that season on).
    .venv/Scripts/python scripts/mlb_history.py                 # 2006..current
    .venv/Scripts/python scripts/mlb_history.py --since 2026
"""
from __future__ import annotations

import argparse
import datetime as dt
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "mlb"
API = "https://statsapi.mlb.com/api/v1"
FIRST = 2006
WORKERS = 4
PAUSE_S = 0.15
GAME_TYPES = "R,F,D,L,W"  # regular season, wild card, division series, LCS, World Series

BAT = {"plateAppearances": "PA", "atBats": "AB", "hits": "H", "doubles": "2B", "triples": "3B", "homeRuns": "HR",
       "baseOnBalls": "BB", "intentionalWalks": "IBB", "hitByPitch": "HBP", "strikeOuts": "SO", "sacFlies": "SF",
       "sacBunts": "SH", "runs": "R", "rbi": "RBI", "stolenBases": "SB", "caughtStealing": "CS",
       "groundIntoDoublePlay": "GIDP"}
PIT = {"outs": "outs", "battersFaced": "BF", "hits": "H", "doubles": "2B", "triples": "3B", "homeRuns": "HR",
       "baseOnBalls": "BB", "intentionalWalks": "IBB", "hitByPitch": "HBP", "strikeOuts": "SO", "runs": "R",
       "earnedRuns": "ER", "numberOfPitches": "pitches", "gamesStarted": "GS"}

log = logging.getLogger("mlb_history")
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (research script)"


def get(url: str, params: dict | None = None, tries: int = 5) -> dict:
    for i in range(tries):
        try:
            r = S.get(url, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()
            log.warning("%s -> %s", url, r.status_code)
        except requests.RequestException as e:
            log.warning("%s -> %s", url, e)
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"failed: {url}")


def schedule(season: int) -> pd.DataFrame:
    d = get(f"{API}/schedule", {"sportId": 1, "season": season, "gameType": GAME_TYPES,
                                 "hydrate": "probablePitcher,venue"})
    rows = []
    for day in d.get("dates", []):
        for g in day["games"]:
            st = g["status"]
            h, a = g["teams"]["home"], g["teams"]["away"]
            rows.append(dict(
                game_pk=g["gamePk"], season=season, game_type=g["gameType"], official_date=g.get("officialDate"),
                start_utc=g["gameDate"], status=st.get("detailedState"), coded=st.get("codedGameState"),
                double_header=g.get("doubleHeader"), game_number=g.get("gameNumber"), day_night=g.get("dayNight"),
                venue_id=g.get("venue", {}).get("id"), venue=g.get("venue", {}).get("name"),
                home_id=h["team"]["id"], home=h["team"]["name"], away_id=a["team"]["id"], away=a["team"]["name"],
                home_score=h.get("score"), away_score=a.get("score"),
                home_prob_sp=(h.get("probablePitcher") or {}).get("id"),
                away_prob_sp=(a.get("probablePitcher") or {}).get("id"),
                resumed_from=g.get("resumedFrom"), series_game=g.get("seriesGameNumber"),
                scheduled_innings=g.get("scheduledInnings")))
    df = pd.DataFrame(rows)
    # one row per gamePk: suspended games appear twice (original and resumed date); keep the final one
    df = df.sort_values("start_utc").drop_duplicates("game_pk", keep="last")
    return df


def boxscore(pk: int) -> tuple[list[dict], dict]:
    time.sleep(PAUSE_S)
    d = get(f"{API}/game/{pk}/boxscore")
    rows = []
    for side in ("home", "away"):
        t = d["teams"][side]
        porder = {pid: i + 1 for i, pid in enumerate(t.get("pitchers", []))}
        for key, pl in t["players"].items():
            pid = pl["person"]["id"]
            bat = pl.get("stats", {}).get("batting", {}) or {}
            pit = pl.get("stats", {}).get("pitching", {}) or {}
            if not bat and not pit:
                continue
            r = dict(game_pk=pk, side=side, team_id=t["team"]["id"], pid=pid, name=pl["person"].get("fullName"),
                     pos=pl.get("position", {}).get("abbreviation"), bat_order=pl.get("battingOrder"),
                     pitch_order=porder.get(pid))
            for k, c in BAT.items():
                r["b_" + c] = bat.get(k)
            for k, c in PIT.items():
                r["p_" + c] = pit.get(k)
            rows.append(r)
    info = {i.get("label"): i.get("value") for i in d.get("info", []) if isinstance(i, dict) and i.get("label")}
    meta = dict(game_pk=pk, weather=info.get("Weather"), wind=info.get("Wind"), first_pitch=info.get("First pitch"),
                attendance=info.get("Att"), duration=info.get("T"))
    return rows, meta


def season_done(y: int) -> bool:
    return (OUT / "games" / f"season={y}.parquet").exists() and (OUT / "box" / f"season={y}.parquet").exists()


def fetch_season(y: int) -> None:
    t0 = time.time()
    sc = schedule(y)
    fin = sc[sc.coded.isin(["F", "O"])]  # final (O = completed early / game over)
    pks = fin.game_pk.tolist()
    rows, metas = [], []
    with ThreadPoolExecutor(WORKERS) as ex:
        for i, (r, m) in enumerate(ex.map(boxscore, pks)):
            rows += r
            metas.append(m)
            if (i + 1) % 500 == 0:
                log.info("%d: %d/%d boxscores, %.0fs", y, i + 1, len(pks), time.time() - t0)
    games = sc.merge(pd.DataFrame(metas), on="game_pk", how="left")
    (OUT / "games").mkdir(parents=True, exist_ok=True)
    (OUT / "box").mkdir(parents=True, exist_ok=True)
    games.to_parquet(OUT / "games" / f"season={y}.parquet")
    pd.DataFrame(rows).to_parquet(OUT / "box" / f"season={y}.parquet")
    log.info("%d done: %d games (%d final), %d player rows, %.0fs", y, len(sc), len(pks), len(rows), time.time() - t0)


def people() -> None:
    box = pd.concat([pd.read_parquet(f, columns=["pid"]) for f in (OUT / "box").glob("season=*.parquet")])
    ids = sorted(box.pid.unique())
    rows = []
    for i in range(0, len(ids), 200):
        d = get(f"{API}/people", {"personIds": ",".join(map(str, ids[i:i + 200]))})
        for p in d.get("people", []):
            rows.append(dict(pid=p["id"], name=p.get("fullName"), birth_date=p.get("birthDate"),
                             bats=(p.get("batSide") or {}).get("code"), throws=(p.get("pitchHand") or {}).get("code"),
                             debut=p.get("mlbDebutDate"), pos=(p.get("primaryPosition") or {}).get("abbreviation")))
        time.sleep(PAUSE_S)
    pd.DataFrame(rows).to_parquet(OUT / "people.parquet")
    log.info("people: %d", len(rows))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=int, help="refetch seasons from this one on")
    ap.add_argument("--first", type=int, default=FIRST)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    last = dt.date.today().year
    for y in range(a.first, last + 1):
        if season_done(y) and not (a.since and y >= a.since):
            continue
        fetch_season(y)
    people()


if __name__ == "__main__":
    main()
