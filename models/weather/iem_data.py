"""Free observation/forecast archives from Iowa Environmental Mesonet (IEM), politely rate-limited.

    .venv/Scripts/python models/weather/iem_data.py cli   KNYC KMDW ...   # NWS CLI daily climate reports (2024-2026)
    .venv/Scripts/python models/weather/iem_data.py nbs   KNYC ...        # NBM text (NBS) runs 00/06/12/18Z incl. TXN/XND
    .venv/Scripts/python models/weather/iem_data.py asos  KNYC ...        # ASOS/METAR obs (tmpf + raw METAR) 2025-2026
    .venv/Scripts/python models/weather/iem_data.py all                   # every station in STATIONS

Outputs under data/weather/iem/{cli,nbs,asos}/<ICAO>.parquet. Re-running skips files that exist.
IEM throttles aggressive clients; we sleep between requests and back off on "Too many requests".
"""
from __future__ import annotations

import io
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pmlab import DATA  # noqa: E402

OUT = DATA / "weather" / "iem"
S = requests.Session()
S.headers["User-Agent"] = "research-client"

# Kalshi US daily temperature stations (ICAO) -> Kalshi city code used in series tickers.
STATIONS = {
    "KNYC": "NY", "KMDW": "CHI", "KMIA": "MIA", "KAUS": "AUS", "KLAX": "LAX", "KDEN": "DEN", "KPHL": "PHIL",
    "KATL": "ATL", "KBOS": "BOS", "KDFW": "DAL", "KDCA": "DC", "KEWR": "EWR", "KHOU": "HOU", "KSAN": "SAN",
    "KLAS": "LV", "KMSP": "MIN", "KMSY": "NOLA", "KOKC": "OKC", "KPHX": "PHX", "KSAT": "SATX", "KSDF": "SDF",
    "KSEA": "SEA", "KSFO": "SFO", "KTTN": "TTN", "KLGA": "LGA",
}


def _get(url, params, tries=8):
    for i in range(tries):
        try:
            r = S.get(url, params=params, timeout=120)
        except requests.RequestException:
            time.sleep(5 * (i + 1))
            continue
        if r.status_code == 200 and "Too many requests" not in r.text[:200]:
            time.sleep(1.5)
            return r
        time.sleep(10 * (i + 1))
    raise RuntimeError(f"IEM failed {url} {params}")


def cli(icao: str) -> pd.DataFrame:
    rows = []
    for y in (2024, 2025, 2026):
        j = _get("https://mesonet.agron.iastate.edu/json/cli.py", {"station": icao, "year": y}).json()
        rows += j.get("results", [])
    df = pd.DataFrame(rows)
    keep = ["station", "valid", "product", "high", "high_time", "low", "low_time", "precip", "snow",
            "high_normal", "low_normal"]
    df = df[[c for c in keep if c in df.columns]].copy()
    for c in ("high", "low", "precip", "snow", "high_normal", "low_normal"):
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def nbs(icao: str, start="2024-12-01", end="2026-12-14") -> pd.DataFrame:
    """NBM text runs; only rows with TXN (12h max/min) kept to stay small."""
    out = []
    for s, e in zip(pd.date_range(start, end, freq="MS"), list(pd.date_range(start, end, freq="MS"))[1:] + [pd.Timestamp(end)]):
        r = _get("https://mesonet.agron.iastate.edu/cgi-bin/request/mos.py",
                 {"station": icao, "model": "NBS", "sts": s.strftime("%Y-%m-%dT00:00Z"),
                  "ets": e.strftime("%Y-%m-%dT00:00Z"), "format": "csv"})
        df = pd.read_csv(io.StringIO(r.text))
        if len(df):
            df = df[["runtime", "ftime", "tmp", "txn", "xnd", "dpt", "sky", "wsp", "p06", "p12"]]
            out.append(df)
    df = pd.concat(out, ignore_index=True)
    df["station"] = icao
    return df


def asos(icao: str, start="2025-01-01", end="2026-12-14") -> pd.DataFrame:
    sid = icao[1:] if icao.startswith("K") else icao
    out = []
    for s, e in zip(pd.date_range(start, end, freq="QS"), list(pd.date_range(start, end, freq="QS"))[1:] + [pd.Timestamp(end)]):
        r = _get("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py",
                 {"station": sid, "data": ["tmpf", "metar"], "tz": "Etc/UTC", "format": "onlycomma",
                  "latlon": "no", "missing": "empty", "trace": "empty", "report_type": [3, 4],
                  "year1": s.year, "month1": s.month, "day1": s.day,
                  "year2": e.year, "month2": e.month, "day2": e.day})
        df = pd.read_csv(io.StringIO(r.text))
        out.append(df)
    df = pd.concat(out, ignore_index=True)
    df["station"] = icao
    return df


def main():
    kind = sys.argv[1]
    st = sys.argv[2:] or list(STATIONS)
    if st == ["all"]:
        st = list(STATIONS)
    kinds = ["cli", "nbs", "asos"] if kind == "all" else [kind]
    for k in kinds:
        (OUT / k).mkdir(parents=True, exist_ok=True)
        for icao in st:
            f = OUT / k / f"{icao}.parquet"
            if f.exists():
                continue
            df = {"cli": cli, "nbs": nbs, "asos": asos}[k](icao)
            df.to_parquet(f, index=False)
            print(k, icao, len(df), flush=True)


if __name__ == "__main__":
    main()
