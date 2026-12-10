"""Official NBA injury reports (league PDFs on ak-static.cms.nba.com), parsed to one row per player listing.

The league publishes the report several times on each game day (2018-19 to 2020-21: 1, 5 and 8 PM ET;
from 2021-22: hourly 11 AM to 10 PM ET; newer files also every 15 minutes). We fetch a fixed set of hours per
game date, parse each PDF by word positions and store

  data/nba/injuries/season=YYYY/part-*.parquet
    report_ts (ET, from the PDF header), report_slot (the hour we asked for), game_date, game_time_et, matchup,
    team (abbreviation), player (as printed, "Last,First"), status (Out/Doubtful/Questionable/Probable/Available),
    reason

A report lists every player each team flags; players not listed are expected to play. Point-in-time use:
take the latest report_ts before the moment a prediction is made.

    .venv/Scripts/python scripts/nba_injuries.py --since 2018      # backfill
    .venv/Scripts/python scripts/nba_injuries.py                   # last 10 days (daily job)
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import logging
import re
import time
from pathlib import Path

import pandas as pd
import pdfplumber
import requests
from nba_api.stats.static import teams as nba_teams

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "nba" / "injuries"
DONE = OUT / "_done.txt"
BASE = "https://ak-static.cms.nba.com/referee/injury/Injury-Report_{d}_{t}.pdf"
SLOTS_OLD = ["01PM", "05PM", "08PM"]
SLOTS_NEW = ["11AM", "01PM", "05PM", "06PM", "07PM", "08PM", "09PM"]
ARCHIVE_START = dt.date(2018, 12, 15)  # earliest archived reports found (Jan 2019)
NEW_NAMES_FROM = dt.date(2025, 10, 1)  # HH_MM file names appear in 2025-26/2026-27
PAUSE_S = 1.5  # one request at a time; the CDN blocks bursts
STATUSES = {"Out", "Doubtful", "Questionable", "Probable", "Available"}
UA = {"User-Agent": "Mozilla/5.0"}
log = logging.getLogger("nba_injuries")

TEAMS = nba_teams.get_teams()
NOSPACE = {re.sub(r"[^a-z0-9]", "", t["full_name"].lower()): t["abbreviation"] for t in TEAMS}
NOSPACE.update({"laclippers": "LAC", "losangelesclippers": "LAC"})
ABBR_FIX = {"NOP": "NOP", "NOH": "NOP", "PHX": "PHX", "UTH": "UTA", "GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP"}

HEAD = {  # header token(s) -> column
    "gamedate": "date", "gametime": "time", "matchup": "matchup", "team": "team", "playername": "player",
    "category": "category", "reason": "reason", "currentstatus": "status", "previousstatus": "prev",
}


def columns(words: list[dict]) -> list[tuple[float, str]] | None:
    """Find the header line and return [(x0, column)] sorted by x."""
    by_line: dict[int, list[dict]] = {}
    for w in words:
        by_line.setdefault(round(w["top"]), []).append(w)
    for top, ws in sorted(by_line.items()):
        ws = sorted(ws, key=lambda w: w["x0"])
        toks = [re.sub(r"[^a-z]", "", w["text"].lower()) for w in ws]
        if "matchup" not in toks:
            continue
        cols, i = [], 0
        while i < len(ws):
            two = toks[i] + (toks[i + 1] if i + 1 < len(ws) else "")
            if two in HEAD and i + 1 < len(ws) and toks[i] not in HEAD:
                cols.append((ws[i]["x0"], HEAD[two])); i += 2
            elif toks[i] in HEAD:
                cols.append((ws[i]["x0"], HEAD[toks[i]])); i += 1
            else:
                i += 1
        return sorted(cols), top
    return None


def col_of(x: float, cols: list[tuple[float, str]]) -> str:
    name = cols[0][1]
    for x0, c in cols:
        if x >= x0 - 3:
            name = c
    return name


def team_abbr(text: str, matchup: str | None) -> str | None:
    key = re.sub(r"[^a-z0-9]", "", text.lower())
    cands = []
    if matchup and "@" in matchup:
        cands = [ABBR_FIX.get(a, a) for a in matchup.split("@")]
    for full, ab in NOSPACE.items():
        if full.startswith(key) or key.startswith(full):
            if not cands or ab in cands:
                return ab
    return None


def parse(pdf_bytes: bytes) -> tuple[str | None, list[dict]]:
    rows, state, report_ts = [], {"date": None, "time": None, "matchup": None, "team": None}, None
    cols = None
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            words = page.extract_words()
            if report_ts is None:
                m = re.search(r"Report:\s*(\d\d/\d\d/\d\d)\s*(\d\d:\d\d)\s*([AP]M)", " ".join(w["text"] for w in words[:12]))
                if m:
                    report_ts = dt.datetime.strptime(" ".join(m.groups()), "%m/%d/%y %I:%M %p").isoformat()
            hc = columns(words)
            if hc:
                cols, htop = hc
            elif cols is None:
                continue
            else:  # continuation page without a header: reuse the last page's columns
                htop = -1
            lines: dict[int, dict[str, list[str]]] = {}
            for w in words:
                if w["top"] <= htop + 2 or w["text"].startswith("Page"):
                    continue
                ln = lines.setdefault(round(w["top"]), {})
                ln.setdefault(col_of(w["x0"], cols), []).append(w["text"])
            for top in sorted(lines):
                ln = lines[top]
                if "date" in ln and re.match(r"\d\d/\d\d/\d{4}", ln["date"][0]):
                    state["date"] = ln["date"][0]
                if "time" in ln and re.match(r"\d\d:\d\d", ln["time"][0]):
                    state["time"] = ln["time"][0]
                if "matchup" in ln and "@" in ln["matchup"][0]:
                    state["matchup"] = ln["matchup"][0]
                    state["team"] = None
                if "team" in ln and ("player" in ln or "reason" in ln):
                    state["team"] = team_abbr("".join(ln["team"]), state["matchup"]) or state["team"]
                if "player" in ln and "," in "".join(ln["player"]):
                    st = [s for s in ln.get("status", []) if s in STATUSES]
                    rows.append(dict(game_date=state["date"], game_time_et=state["time"], matchup=state["matchup"],
                                     team=state["team"], player="".join(ln["player"]).replace(" ", ""),
                                     status=st[0] if st else None, reason=" ".join(ln.get("reason", []))))
    return report_ts, rows


def fetch(d: dt.date, slot: str) -> tuple[str, str | None, list[dict]]:
    """One report. Returns (url, report_ts or None if not available, rows). The CDN answers 403 both for
    missing files and when it throttles us, so the caller decides which it was."""
    names = [slot] + ([slot[:2] + "_00" + slot[2:]] if d >= NEW_NAMES_FROM else [])
    url = ""
    for name in names:
        url = BASE.format(d=d.isoformat(), t=name)
        for i in range(3):
            try:
                r = requests.get(url, headers=UA, timeout=30)
                break
            except requests.RequestException:
                time.sleep(5 * (i + 1))
        else:
            return url, None, []
        time.sleep(PAUSE_S)
        if r.status_code == 200 and r.content[:4] == b"%PDF":
            ts, rows = parse(r.content)
            return url, ts, rows
    return url, None, []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=int, default=None, help="season start year to backfill from (e.g. 2018)")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    OUT.mkdir(parents=True, exist_ok=True)
    tg = pd.read_parquet(ROOT / "data" / "nba" / "team_games.parquet", columns=["GAME_DATE", "SEASON"])
    dates = sorted(set(pd.to_datetime(tg.GAME_DATE).dt.date))
    today = dt.date.today()
    if args.since:
        lo = dt.date(args.since, 9, 1)
    else:
        lo = today - dt.timedelta(days=10)
        dates = sorted(set(dates) | {lo + dt.timedelta(days=i) for i in range(11)})
    dates = [d for d in dates if max(lo, ARCHIVE_START) <= d <= today]
    done = set(DONE.read_text().split()) if DONE.exists() else set()
    todo = [d for d in dates if f"{d}" not in done]
    log.info("%d game dates in range, %d still to fetch", len(dates), len(todo))
    n_rows, n_rep, dead, t0 = 0, 0, 0, time.time()
    with DONE.open("a") as fdone:
        for k, d in enumerate(todo, 1):
            buf = []
            for s in (SLOTS_OLD if d < dt.date(2021, 9, 1) else SLOTS_NEW):
                url, ts, rows = fetch(d, s)
                if ts:
                    n_rep += 1
                    for r in rows:
                        r.update(report_ts=ts, report_slot=s, slot_date=d.isoformat())
                    buf.extend(rows)
            if buf:
                dead = 0
                season = d.year if d.month >= 9 else d.year - 1
                out = OUT / f"season={season}"
                out.mkdir(exist_ok=True)
                pd.DataFrame(buf).to_parquet(out / f"part-{d}.parquet", compression="zstd")
                n_rows += len(buf)
                if d < today:
                    fdone.write(f"{d}\n"); fdone.flush()
            elif d >= dt.date(2019, 1, 10):  # every game date after this has archived reports
                dead += 1
            if dead >= 3:
                log.error("3 game dates in a row returned nothing: probably throttled. Stopping; rerun later.")
                break
            if k % 25 == 0:
                log.info("%d/%d dates, %d reports, %d rows, %.0fs", k, len(todo), n_rep, n_rows, time.time() - t0)
    log.info("done: %d reports, %d rows", n_rep, n_rows)


if __name__ == "__main__":
    main()
