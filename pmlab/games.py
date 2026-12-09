"""Match Kalshi game events to ESPN games (start time, final score).

Kalshi event tickers look like KXNBAGAME-26DEC08SASMEM (date = local game date). Kalshi team codes differ
from ESPN's, so we match on (date +/- 1 day) and team names: each Kalshi market's `yes_sub_title`
("San Antonio", "Arsenal", "Tie") is scored against ESPN home/away names by word overlap.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import duckdb
import pandas as pd

from . import DATA

SERIES_TO_LEAGUE = {
    "KXNBAGAME": "nba", "KXWNBAGAME": "wnba", "KXNCAAMBGAME": "ncaamb", "KXNFLGAME": "nfl",
    "KXNCAAFGAME": "ncaaf", "KXNHLGAME": "nhl", "KXMLBGAME": "mlb", "KXEPLGAME": "epl", "KXUCLGAME": "ucl",
    "KXUELGAME": "uel", "KXLALIGAGAME": "laliga", "KXSERIEAGAME": "seriea", "KXBUNDESLIGAGAME": "bundesliga",
    "KXLIGUE1GAME": "ligue1", "KXMLSGAME": "mls",
}
# words that carry no identity ("St." is normalised to "state" before this applies)
STOP = {"fc", "cf", "sc", "ac", "the", "of", "de", "university", "afc", "club", "1", "04", "05", "09"}
TIE_WORDS = {"tie", "draw"}
# Kalshi market-ticker suffix codes -> name to match on (shared cities, or names ESPN spells differently)
CODE_NICK = {
    "nba": {"LAC": "Clippers", "LAL": "Lakers", "NYK": "Knicks", "BKN": "Nets"},
    "wnba": {"LV": "Aces", "LA": "Sparks"},
    "nfl": {"LAC": "Chargers", "LAR": "Rams", "LA": "Rams", "NYG": "Giants", "NYJ": "Jets"},
    "nhl": {"NYR": "Rangers", "NYI": "Islanders", "LA": "Kings"},
    "mlb": {"NYY": "Yankees", "NYM": "Mets", "LAD": "Dodgers", "LAA": "Angels", "CHC": "Cubs", "CWS": "White Sox",
            "CHW": "White Sox", "ATH": "Athletics"},
}
FULL, HALF = 2.0, 1.0
TICKER_RE = re.compile(r"-(\d{2}[A-Z]{3}\d{2})(\d{4})?[A-Z][A-Z0-9]*?(\d)?$")  # codes may hold digits (M05)
ET = ZoneInfo("America/New_York")


# word-level spellings that differ between Kalshi and ESPN (applied after accent stripping)
WORD_ALIAS = {"copenhagen": "kobenhavn", "cologne": "koln", "munich": "munchen", "zvezda": "red star",
              "crvena": "", "belgrade": "", "gladbach": "monchengladbach", "mgladbach": "monchengladbach"}


def norm_words(s: str | None) -> list[str]:
    if not s:
        return []
    s = s.replace("\u00f8", "o").replace("\u00d8", "O").replace("\u00b4", "").replace("'", "")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    w = [y for x in re.findall(r"[a-z0-9]+", s) for y in WORD_ALIAS.get(x, x).split()]
    # "Michigan St." -> michigan state, but "St. John's" -> saint johns
    return [("saint" if i == 0 else "state") if x == "st" else x for i, x in enumerate(w)]


def score(name: str, team: str, code: str | None = None, abbr: str | None = None) -> float:
    """Share of the Kalshi name's identifying words found in the ESPN team name, scaled to 0..2.
    An exact Kalshi-code == ESPN-abbreviation hit counts as a full match."""
    if code and abbr and code.upper() == abbr.upper():
        return FULL
    a = set(norm_words(name)) - STOP
    b = set(norm_words(team)) - STOP
    if not a or not b:
        return 0.0
    # either name may be the longer one ("Stade Brest 29" vs "Brest", "Mainz" vs "1. FSV Mainz 05")
    return FULL * len(a & b) / min(len(a), len(b))


def parse_ticker(event_ticker: str):
    """-> (date, 'HHMM' or None, game number) from e.g. KXMLBGAME-26MAY101335ATHBAL or ...-25APR18CWSBOS2"""
    m = TICKER_RE.search(event_ticker)
    if not m:
        return None, None, 1
    return datetime.strptime(m.group(1), "%y%b%d").date(), m.group(2), int(m.group(3) or 1)


def event_date(event_ticker: str):
    return parse_ticker(event_ticker)[0]


def match_series(series: str) -> pd.DataFrame:
    """One row per Kalshi event_ticker with ESPN start_ts, scores, and match quality.

    Each Kalshi team must match a different ESPN side (at least half its name words, or the exact abbreviation).
    Candidates are ranked by name score, then ticker date, ticker start time and doubleheader game number, and
    assigned one-to-one so an ESPN game is never used twice."""
    league = SERIES_TO_LEAGUE[series]
    con = duckdb.connect()
    mk = con.execute(f"""select event_ticker,
                                list(distinct yes_sub_title || '|' || split_part(ticker, '-', 3)) as teams
                         from '{(DATA / 'kalshi' / 'markets' / f'{series}.parquet').as_posix()}'
                         group by 1""").df()
    games = pd.read_parquet(DATA / "espn" / "games" / f"league={league}.parquet")
    games["d"] = pd.to_datetime(games.day).dt.date
    games["et"] = pd.to_datetime(games.start_ts, unit="s", utc=True).dt.tz_convert(ET)
    # doubleheader order among games with the same two teams on the same day
    games["pair"] = games.apply(lambda r: "|".join(sorted([str(r.home), str(r.away)])), axis=1)
    games["gnum"] = games.sort_values("start_ts").groupby(["d", "pair"]).cumcount() + 1
    by_day = {d: g for d, g in games.groupby("d")}
    nick = CODE_NICK.get(league, {})
    cands = []
    for ev, teams in zip(mk.event_ticker, mk.teams):
        d, hhmm, gnum = parse_ticker(ev)
        sides = []
        for t in teams:
            name, _, code = (t or "").partition("|")
            if not name or set(norm_words(name)) & TIE_WORDS:
                continue
            sides.append((nick.get(code, name), code))
        if not d or not sides:
            continue
        for dd in (d, d - timedelta(days=1), d + timedelta(days=1)):
            g = by_day.get(dd)
            if g is None:
                continue
            for r in g.itertuples():
                def sc(i, team, abbr):
                    return score(sides[i][0], team, sides[i][1], abbr)
                if len(sides) >= 2:
                    opts = [(sc(0, r.home, r.home_abbr), sc(1, r.away, r.away_abbr)),
                            (sc(0, r.away, r.away_abbr), sc(1, r.home, r.home_abbr))]
                    opts = [x + y for x, y in opts if min(x, y) >= HALF]
                    if not opts:
                        continue
                    s = max(opts)
                else:
                    s = max(sc(0, r.home, r.home_abbr), sc(0, r.away, r.away_abbr))
                    if s < HALF:
                        continue
                tie = 0.1 * abs((dd - d).days)
                if hhmm:
                    tie += abs((r.et.hour * 60 + r.et.minute) - (int(hhmm[:2]) * 60 + int(hhmm[2:]))) / 1440
                tie += 0.05 * (r.gnum != gnum)
                cands.append((s - tie, ev, r))
    cands.sort(key=lambda c: -c[0])
    got, used = {}, set()
    for s, ev, r in cands:
        if ev in got or r.espn_id in used:
            continue
        got[ev] = (s, r)
        used.add(r.espn_id)
    out = []
    for ev in mk.event_ticker:
        s, r = got.get(ev, (0.0, None))
        out.append(dict(event_ticker=ev, series=series, matched=r is not None, match_score=s,
                        espn_id=getattr(r, "espn_id", None), start_ts=getattr(r, "start_ts", None),
                        home=getattr(r, "home", None), away=getattr(r, "away", None),
                        home_score=getattr(r, "home_score", None), away_score=getattr(r, "away_score", None),
                        espn_status=getattr(r, "status", None)))
    return pd.DataFrame(out)


def build_game_table(series_list=None) -> pd.DataFrame:
    frames = []
    for s in series_list or SERIES_TO_LEAGUE:
        if (DATA / "kalshi" / "markets" / f"{s}.parquet").exists() and \
           (DATA / "espn" / "games" / f"league={SERIES_TO_LEAGUE[s]}.parquet").exists():
            frames.append(match_series(s))
    df = pd.concat(frames, ignore_index=True)
    (DATA / "kalshi" / "games.parquet").parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(DATA / "kalshi" / "games.parquet", compression="zstd")
    return df
