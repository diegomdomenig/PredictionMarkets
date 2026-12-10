"""Injury-report statuses per game, point-in-time, matched to NBA player ids.

statuses(g, p, hours_before=2): for every game with a report, the latest report published at least
`hours_before` hours before the scheduled tip (tip time as printed on the report), one row per listed
player: (game_id, team, pid, status). Players not listed are expected to play.
"""
from __future__ import annotations

import re
import unicodedata

import numpy as np
import pandas as pd

from models.nba.data import NBA

SUFFIX = re.compile(r"(jr|sr|ii|iii|iv|v)$")


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]", "", s.lower())


def _strip(k: str) -> str:
    return SUFFIX.sub("", k)


def api_keys(name: str) -> tuple[str, str]:
    first, _, rest = name.partition(" ")
    return _strip(_norm(first + rest)), _strip(_norm(rest.split(" ")[0] if rest else first))


def report_keys(name: str) -> tuple[str, str]:
    last, _, first = name.partition(",")
    return _strip(_norm(first + last)), _strip(_norm(re.sub(r"(Jr\.?|Sr\.?|III|II|IV)$", "", last)))


def tip_time(game_date: str, t: str) -> pd.Timestamp | None:
    m = re.match(r"(\d\d):(\d\d)", str(t))
    if not m:
        return None
    h, mi = int(m[1]), int(m[2])
    if h != 11 and h != 12:
        h += 12  # 1-10 -> PM; 11 -> AM; 12 -> noon
    return pd.Timestamp(pd.to_datetime(game_date, format="%m/%d/%Y")) + pd.Timedelta(hours=h, minutes=mi)


def load_reports() -> pd.DataFrame:
    r = pd.read_parquet(NBA / "injuries")
    r = r.dropna(subset=["team", "status", "game_date", "matchup"])
    r["report_ts"] = pd.to_datetime(r.report_ts)
    tips = {(d, t): tip_time(d, t) for d, t in r[["game_date", "game_time_et"]].drop_duplicates().itertuples(index=False)}
    r["tip"] = [tips[(d, t)] for d, t in zip(r.game_date, r.game_time_et)]
    r["date"] = pd.to_datetime(r.game_date, format="%m/%d/%Y")
    r[["key", "last"]] = pd.DataFrame([report_keys(n) for n in r.player], index=r.index)
    return r


def match_players(r: pd.DataFrame, p: pd.DataFrame) -> pd.Series:
    """pid for each report row: full-name key within the team-season, else unique last name in the team-season,
    else full-name key league-wide in that season."""
    pk = p[["pid", "name", "team", "season"]].drop_duplicates(["pid", "team", "season"]).copy()
    pk[["key", "last"]] = pd.DataFrame([api_keys(n) for n in pk.name], index=pk.index)
    season = np.where(r.date.dt.month >= 9, r.date.dt.year, r.date.dt.year - 1)
    from nba_api.stats.static import teams as nt
    tid = {t["abbreviation"]: t["id"] for t in nt.get_teams()}
    rr = pd.DataFrame({"key": r.key.values, "last": r["last"].values, "team": r.team.map(tid).values, "season": season},
                      index=r.index)
    a = rr.reset_index().merge(pk.drop_duplicates(["key", "team", "season"])[["key", "team", "season", "pid"]],
                               on=["key", "team", "season"], how="left").set_index("index").pid
    uniq_last = pk.groupby(["last", "team", "season"]).pid.agg(lambda s: s.iloc[0] if s.nunique() == 1 else np.nan)
    b = rr.reset_index().merge(uniq_last.rename("pid2").reset_index(), on=["last", "team", "season"], how="left").set_index("index").pid2
    c = rr.reset_index().merge(pk.drop_duplicates(["key", "season"])[["key", "season", "pid"]].rename(columns={"pid": "pid3"}),
                               on=["key", "season"], how="left").set_index("index").pid3
    return a.fillna(b).fillna(c)


def statuses(g: pd.DataFrame, p: pd.DataFrame, hours_before: float = 2.0, r: pd.DataFrame | None = None) -> pd.DataFrame:
    r = load_reports() if r is None else r
    r = r[r.report_ts <= r.tip - pd.Timedelta(hours=hours_before)]
    # latest qualifying report per game (date + matchup)
    last = r.groupby(["date", "matchup"]).report_ts.transform("max")
    r = r[r.report_ts == last].copy()
    r["pid"] = match_players(r, p)
    from nba_api.stats.static import teams as nt
    tid = {t["abbreviation"]: t["id"] for t in nt.get_teams()}
    r["team_id"] = r.team.map(tid)
    gg = g[["game_id", "date", "home_id", "away_id"]]
    m = r.merge(gg, on="date")
    m = m[(m.team_id == m.home_id) | (m.team_id == m.away_id)]
    # the report's matchup must be this game (guards against two games of one team on a date, which cannot happen)
    m = m.drop_duplicates(["game_id", "team_id", "player"])
    covered = m[["game_id"]].drop_duplicates().assign(has_report=True)
    out = m.dropna(subset=["pid"])[["game_id", "team_id", "pid", "status", "report_ts", "tip"]]
    out = out.rename(columns={"team_id": "team"}).astype({"pid": "int64"})
    return out, covered
