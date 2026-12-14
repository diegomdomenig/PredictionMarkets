"""Section 6.3: the sports mirror image. Maker returns by maker price band in pre-game US game-winner markets.

Data on disk (project sports archive): every trade with taker side in KX{NBA,NFL,NCAAMB,NHL,MLB,NCAAF,WNBA}GAME,
pre-game only (trade time < ESPN scheduled start, so no in-game information), settled markets, ESPN-matched games.
Maker buys q = 1 - taker price; maker fee 0.0175 * fee_multiplier * q (1 - q) where the series charges makers;
taker fee 0.07 * fee_multiplier * p (1 - p). Train = games before 2026, test = 2026. Event = game.
Aggregated per (game, maker band) in DuckDB, one league at a time (memory), then event bootstrap.

Outputs: data/cache/sports_band_events.parquet, data/cache/sports_band.csv, tables/tab_sports.tex,
         tables/num_sports.tex
"""
from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd

from common import CACHE, MAKER, MAKER_QUAD_START, ROOT, TAB, TAKER, fee_history, ratio_boot, save_numbers

SERIES = ["KXNBAGAME", "KXNFLGAME", "KXNCAAMBGAME", "KXNHLGAME", "KXMLBGAME", "KXNCAAFGAME", "KXWNBAGAME"]
SPLIT = pd.Timestamp("2026-01-01", tz="UTC").timestamp()
D = (ROOT / "data").as_posix()
BANDS = ["<5", "5-15", "15-30", "30-50", "50-70", "70-85", "85-95", "95+"]


def fee_case(sr: str, cur_type: str, cur_mult: float):
    """SQL CASE expressions (in trade time ts, seconds) for the taker and maker fee coefficients of a series, following
    common.fees_at: documented changes where they exist, otherwise current fees with makers charged from
    MAKER_QUAD_START."""
    h = fee_history()
    h = h[h.series == sr].sort_values("ts")
    if len(h) == 0:
        m = MAKER * cur_mult if "maker" in cur_type else 0.0
        mk = f"case when ts < {int(MAKER_QUAD_START.timestamp())} then 0.0 else {m} end"
        return f"{TAKER * cur_mult}", mk
    tk, mk = [f"else {TAKER * 1.0}"], ["else 0.0"]
    for r in h.iloc[::-1].itertuples():
        mu = float(r.fee_multiplier)
        tk.insert(0, f"when ts >= {int(r.ts)} then {TAKER * mu}")
        mk.insert(0, f"when ts >= {int(r.ts)} then {MAKER * mu if 'maker' in r.fee_type else 0.0}")
    return "case " + " ".join(tk) + " end", "case " + " ".join(mk) + " end"


def aggregate() -> pd.DataFrame:
    s = pd.read_parquet(ROOT / "data/structure/series.parquet").set_index("series")
    con = duckdb.connect()
    con.execute("set threads to 3")
    con.execute("set memory_limit = '2500MB'")
    parts = []
    for sr in SERIES:
        mult = float(s.loc[sr, "fee_multiplier"])
        tf, mf = fee_case(sr, s.loc[sr, "fee_type"], mult)
        df = con.execute(f"""
        with m as (select ticker, event_ticker, result = 'yes' as yw from '{D}/kalshi/markets/{sr}.parquet'
                   where result in ('yes', 'no')),
             g as (select event_ticker, start_ts from '{D}/kalshi/games.parquet' where matched),
             t as (select m.event_ticker, g.start_ts, t.count / 100.0 as c, t.yes_px / 1e4 as yp, t.taker_yes, m.yw,
                          t.ts_us // 1000000 as ts
                   from read_parquet('{D}/kalshi/trades/series={sr}/*.parquet') t join m using (ticker)
                   join g using (event_ticker)
                   where t.yes_px between 100 and 9900 and t.ts_us / 1e6 < g.start_ts),
             x as (select *, case when taker_yes then 1 - yp else yp end as q, (taker_yes <> yw)::int as mw,
                          {tf} as tfc, {mf} as mfc from t)
        select event_ticker, min(start_ts) as start_ts,
               case when q < 0.05 then '<5' when q < 0.15 then '5-15' when q < 0.3 then '15-30'
                    when q < 0.5 then '30-50' when q < 0.7 then '50-70' when q < 0.85 then '70-85'
                    when q < 0.95 then '85-95' else '95+' end as qband,
               sum(c * q) as mcost, sum(c * (mw - q - mfc * q * (1 - q))) as mpnl,
               sum(c * (1 - q)) as tcost, sum(c * ((1 - mw) - (1 - q) - tfc * q * (1 - q))) as tpnl,
               sum(c * (mw - q)) as mpnl_gross,
               sum(c) as contracts
        from x group by event_ticker, qband
        """).df()
        df["series"] = sr
        parts.append(df)
        print(f"  {sr}: {df.contracts.sum() / 1e6:,.1f}M pre-game contracts", flush=True)
    df = pd.concat(parts, ignore_index=True)
    df["split"] = np.where(df.start_ts < SPLIT, "train", "test")
    return df


def main():
    rng = np.random.default_rng(51)
    f = CACHE / "sports_band_events_v2.parquet"
    df = pd.read_parquet(f) if f.exists() else aggregate()
    df.to_parquet(f)
    rows = []
    for keys in (["qband"], ["qband", "split"], ["split"]):
        for k, g in df.groupby(keys):
            k = k if isinstance(k, tuple) else (k,)
            e = g.groupby("event_ticker")[["mpnl", "mcost", "tpnl", "tcost"]].sum()
            lo, hi = ratio_boot(e[["mpnl", "mcost"]].values, rng)
            tlo, thi = ratio_boot(e[["tpnl", "tcost"]].values, rng)
            rows.append(dict(keys="+".join(keys), qband=k[0] if keys[0] == "qband" else "all",
                             split=k[-1] if "split" in keys else "all", events=len(e),
                             contracts=g.contracts.sum(), maker=g.mpnl.sum() / g.mcost.sum(), lo=lo, hi=hi,
                             taker=g.tpnl.sum() / g.tcost.sum(), tlo=tlo, thi=thi,
                             maker_gross=g.mpnl_gross.sum() / g.mcost.sum()))
    t = pd.DataFrame(rows)
    t.to_csv(CACHE / "sports_band.csv", index=False)
    B = t[t["keys"] == "qband+split"].set_index(["qband", "split"])
    P = t[t["keys"] == "qband"].set_index("qband")
    lines = []
    for b in BANDS:
        if b not in P.index:
            continue
        r = P.loc[b]
        f_ = lambda sp: (f"{100 * B.loc[(b, sp)].maker:+.1f} [{100 * B.loc[(b, sp)].lo:+.1f}, {100 * B.loc[(b, sp)].hi:+.1f}]"  # noqa: E731
                         if (b, sp) in B.index else "--")
        mirror = {"<5": "95+", "5-15": "85-95", "15-30": "70-85", "30-50": "50-70", "50-70": "30-50", "70-85": "15-30",
                  "85-95": "5-15", "95+": "<5"}[b]
        tr_ = P.loc[mirror]          # takers holding price band b = trades whose maker band is the mirror band
        lines.append(f"{b} & {r.contracts / 1e6:,.0f} & {f_('train')} & {f_('test')} & "
                     f"{100 * tr_.taker:+.1f} [{100 * tr_.tlo:+.1f}, {100 * tr_.thi:+.1f}] \\\\")
    (TAB / "tab_sports.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    S = t[t["keys"] == "split"].set_index("split")
    nums = dict(nSportsGames=f"{df.event_ticker.nunique():,}", nSportsContracts=f"{df.contracts.sum() / 1e9:.2f}",
                sportsMakerTest=f"{100 * S.loc['test'].maker:+.1f}", sportsMakerTrain=f"{100 * S.loc['train'].maker:+.1f}",
                sportsTakerDog=f"{100 * P.loc['50-70'].taker:+.1f}", sportsTakerFav=f"{100 * P.loc['30-50'].taker:+.1f}",
                sportsTakerDogCI=f"[{100 * P.loc['50-70'].tlo:+.1f}, {100 * P.loc['50-70'].thi:+.1f}]",
                sportsTakerFavCI=f"[{100 * P.loc['30-50'].tlo:+.1f}, {100 * P.loc['30-50'].thi:+.1f}]",
                sportsMakerDogPooled=f"{100 * P.loc['30-50'].maker:+.1f} [{100 * P.loc['30-50'].lo:+.1f}, {100 * P.loc['30-50'].hi:+.1f}]",
                sportsMakerFavPooled=f"{100 * P.loc['50-70'].maker:+.1f} [{100 * P.loc['50-70'].lo:+.1f}, {100 * P.loc['50-70'].hi:+.1f}]")
    for b, key in (("30-50", "ThirtyFifty"), ("50-70", "FiftySeventy"), ("15-30", "FifteenThirty"), ("70-85", "SeventyEightyFive")):
        for sp in ("train", "test"):
            nums[f"sports{key}{sp}"] = f"{100 * B.loc[(b, sp)].maker:+.1f}"
            nums[f"sports{key}{sp}CI"] = f"[{100 * B.loc[(b, sp)].lo:+.1f}, {100 * B.loc[(b, sp)].hi:+.1f}]"
    save_numbers(nums, "sports")
    print(t.round(4).to_string())
    print(nums)


if __name__ == "__main__":
    main()
