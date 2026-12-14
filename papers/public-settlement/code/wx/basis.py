"""Kalshi (NWS CLI max/min, LST day) vs Polymarket-style value (max/min of ROUTINE hourly METAR T-group,
deg C tenths -> deg F half-up, local CLOCK day incl. DST) at the same station.

    .venv/Scripts/python models/weather/basis.py

Prints, per station, the distribution of K - M (high) and M - K (low): how often the two venues' settlement
values differ and by how much. Also the LST-vs-clock-day effect alone (hourly max over LST day vs clock day).
Writes data/weather/basis_daily.parquet.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CLI_TZ, LST_OFFSET, WD, OW  # noqa: E402
from metar import half_up, load_obs  # noqa: E402
from nbm_model import load_cli  # noqa: E402


def daily(icao: str) -> pd.DataFrame:
    tz = CLI_TZ[icao[1:]]
    o = load_obs(icao)
    o = o[o.tf.notna()].copy()
    minute = o.valid.dt.minute
    routine_min = minute.mode().iloc[0]
    o["routine"] = (minute - routine_min).abs() <= 2
    o["clock_day"] = o.valid.dt.tz_convert(tz).dt.tz_localize(None).dt.normalize()
    o["lst_day"] = (o.valid + pd.Timedelta(hours=LST_OFFSET[tz])).dt.tz_localize(None).dt.normalize()
    o["f_hu"] = half_up(o.tf)
    r = o[o.routine]
    a = r.groupby("clock_day").f_hu.agg(M_hi="max", M_lo="min", n_routine="size")
    b = o.groupby("lst_day").f_hu.agg(A_hi_lst="max", A_lo_lst="min")      # all obs, LST day
    c = o.groupby("clock_day").f_hu.agg(A_hi_clk="max", A_lo_clk="min")    # all obs, clock day
    d = a.join(b, how="outer").join(c, how="outer")
    d.index.name = "date"
    d = d.reset_index()
    cli = load_cli(icao)
    d = d.merge(cli, on="date", how="inner")
    d["icao"] = icao
    d["dst"] = pd.to_datetime(d.date).dt.tz_localize(tz, nonexistent="shift_forward", ambiguous=True).map(lambda x: bool(x.dst()))
    return d


def main():
    out = []
    for f in sorted((WD / "iem" / "asos").glob("*.parquet")):
        d = daily(f.stem)
        d = d[d.n_routine >= 20]
        out.append(d)
        kh, kl = d.high - d.M_hi, d.M_lo - d.low
        print(f"{f.stem}: n={len(d)} | HIGH K-M: " + " ".join(f"{k}:{(kh == k).mean():.0%}" for k in range(-1, 4))
              + f" | mean {kh.mean():+.2f} | LOW M-K: " + " ".join(f"{k}:{(kl == k).mean():.0%}" for k in range(-1, 4))
              + f" | mean {kl.mean():+.2f}")
        dd = d[d.dst]
        print(f"      DST days n={len(dd)}: LST-day vs clock-day all-obs max differs {(dd.A_hi_lst != dd.A_hi_clk).mean():.1%},"
              f" min differs {(dd.A_lo_lst != dd.A_lo_clk).mean():.1%}")
    pd.concat(out).to_parquet(OW / "basis_daily.parquet", index=False)


if __name__ == "__main__":
    main()
