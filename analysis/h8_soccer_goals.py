"""H8: soccer goal reactions on Kalshi - lag and overshoot.

Goals come from ESPN play-by-play (regulation only, own goals credited as ESPN lists them). ESPN's wallclock
lags the real goal, so the reaction time t* is taken from the market itself: the first trade in the scoring
team's market within [ESPN - 120 s, ESPN + 60 s] priced >= 2c above its pre-goal level (VWAP over
[ESPN - 300 s, ESPN - 60 s]). Goals without such a trade are dropped (reported).

Outputs (analysis/output/h8_*):
  timing    distribution of t* - ESPN wallclock
  path      scoring team's YES price at t* + d (last trade at or before), as share of the move completed
            relative to t* + 120 s, plus mean drift between delays
  fills     REAL taker trades in the scoring team's market by delay since t*: buying YES (with the goal) vs
            NO (against), return per $ to settlement after the 0.07 p(1-p) taker fee, CI by game bootstrap.
            Lag -> early "with" buyers profit; overshoot -> "against" buyers at 30-120 s profit.
  calib     buy the scoring team at the last-trade price at t* + d, hold to settlement (indicative: last trade
            may be bid or ask), by subgroup: go-ahead / equaliser / extend lead / pull back, and match minute.

    .venv/Scripts/python analysis/h8_soccer_goals.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pmlab.games import score  # noqa: E402

OUTDIR = ROOT / "analysis" / "output"
R = ROOT.as_posix()
FEE = 0.07
SOCCER_SERIES = ["KXEPLGAME", "KXLALIGAGAME", "KXSERIEAGAME", "KXBUNDESLIGAGAME", "KXLIGUE1GAME", "KXMLSGAME",
                 "KXUCLGAME", "KXUELGAME"]
DELAYS = [-30, 0, 5, 10, 20, 30, 60, 120, 300, 600]
BUCKETS = [(0, 5), (5, 15), (15, 30), (30, 60), (60, 120), (120, 300), (300, 600)]


def market_sides(con) -> pd.DataFrame:
    s = ",".join(f"'{x}'" for x in SOCCER_SERIES)
    mk = con.execute(f"""
        select m.ticker, m.event_ticker, m.yes_sub_title, split_part(m.ticker, '-', 3) as code, m.result,
               k.espn_id::varchar as espn_id, k.home, k.away
        from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true) m
        join '{R}/data/kalshi/games.parquet' k using (event_ticker)
        where k.matched and m.series in ({s}) and m.result in ('yes', 'no')""").df()

    def side(r):
        if r.code == "TIE" or "tie" in (r.yes_sub_title or "").lower():
            return "tie"
        h, a = score(r.yes_sub_title, r.home), score(r.yes_sub_title, r.away)
        return "home" if h > a else "away" if a > h else None
    mk["mside"] = mk.apply(side, axis=1)
    # three markets per game: infer a single unmapped team market from the other two
    for ev, g in mk.groupby("event_ticker"):
        miss = g[g.mside.isna()]
        if len(miss) == 1 and len(g) == 3:
            left = {"home", "away", "tie"} - set(g.mside.dropna())
            if len(left) == 1:
                mk.loc[miss.index, "mside"] = left.pop()
    return mk[mk.mside.notna()]


def boot(ev: pd.DataFrame, n=1000, seed=0):
    P, C = ev.pnl.to_numpy(), ev.cost.to_numpy()
    idx = np.random.default_rng(seed).integers(0, len(ev), size=(n, len(ev)))
    bs = P[idx].sum(1) / C[idx].sum(1)
    return np.percentile(bs, 2.5), np.percentile(bs, 97.5)


def summarize(df: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    rows = []
    for k, g in df.groupby(keys, observed=True):
        ev = g.groupby("event_ticker")[["pnl", "cost", "contracts", "n"]].sum()
        lo, hi = boot(ev)
        rows.append({**dict(zip(keys, k if isinstance(k, tuple) else (k,))), "games": len(ev), "trades": int(ev.n.sum()),
                     "usd": ev.cost.sum(), "avg_price": ev.cost.sum() / ev.contracts.sum(),
                     "ret_net": ev.pnl.sum() / ev.cost.sum(), "ci": f"[{lo:+.3f},{hi:+.3f}]"})
    return pd.DataFrame(rows)


def main():
    OUTDIR.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 250)
    con = duckdb.connect()
    mk = market_sides(con)
    con.register("mk", mk[["ticker", "event_ticker", "espn_id", "mside", "result"]])
    con.execute(f"""
    create temp table goals as
    with p as (
        select espn_id, ts, side, home_score, away_score, period, clock,
               try_cast(regexp_extract(clock, '^(\\d+)', 1) as int) as minute
        from read_parquet('{R}/data/espn/plays/*/*.parquet', hive_partitioning = true)
        where scoring and period in (1, 2) and ts is not null and side is not null
          and league in ('epl','laliga','seriea','bundesliga','ligue1','mls','ucl','uel')
    )
    select p.*, mk.ticker, mk.event_ticker, mk.result = 'yes' as scorer_won,
           case when p.side = 'home' then p.home_score - p.away_score else p.away_score - p.home_score end as lead_after,
           row_number() over () as gid
    from p join mk on mk.espn_id = p.espn_id and mk.mside = p.side
    """)
    con.execute(f"""
    create temp table gt as
    select g.gid, g.ticker, t.ts_us / 1e6 as ts, t.yes_px / 1e4 as px, t.count / 100.0 as c, t.taker_yes,
           t.ts_us / 1e6 - g.ts as rel
    from goals g join read_parquet('{R}/data/kalshi/trades/*/*.parquet', hive_partitioning = false) t
      on t.ticker = g.ticker and t.ts_us between (g.ts - 300) * 1000000 and (g.ts + 900) * 1000000
    """)
    con.execute("""
    create temp table anchor as
    with pre as (select gid, sum(px * c) / sum(c) as p_pre from gt where rel between -300 and -60 group by 1)
    select gt.gid, pre.p_pre, min(gt.ts) as t_star
    from gt join pre using (gid)
    where gt.rel between -120 and 60 and gt.px >= pre.p_pre + 0.02
    group by 1, 2
    """)
    n_goals = con.execute("select count(*) from goals").fetchall()[0][0]
    n_anchor = con.execute("select count(*) from anchor").fetchall()[0][0]
    g = con.execute("""select goals.*, anchor.p_pre, anchor.t_star, anchor.t_star - goals.ts as lag
                       from goals join anchor using (gid)""").df()
    print(f"goals in regulation with a Kalshi scoring-team market: {n_goals:,}; with a detectable reaction: {n_anchor:,}")
    print("\nTIMING: market reaction t* minus ESPN wallclock (s)")
    print(g.lag.describe(percentiles=[.1, .25, .5, .75, .9]).to_string())

    g["kind"] = np.select([g.lead_after == 1, g.lead_after == 0, g.lead_after >= 2, g.lead_after < 0],
                          ["go-ahead", "equaliser", "extend lead", "pull back"], "other")
    g["when"] = pd.cut(g.minute.fillna(0), [-1, 30, 60, 75, 200], labels=["0-30'", "31-60'", "61-75'", "76'+"])
    con.register("ga", g[["gid", "t_star", "p_pre", "kind", "when", "event_ticker", "scorer_won"]])

    # ---- price path at t* + d ----------------------------------------------------------------------
    dl = ",".join(f"({d})" for d in DELAYS)
    path = con.execute(f"""
    with tg as (select ga.*, d.d, ga.t_star + d.d as t from ga, (values {dl}) d(d))
    select tg.gid, tg.d, tg.kind, tg.when, tg.event_ticker, tg.scorer_won, tg.p_pre, x.px
    from tg asof left join (select gid, ts, px from gt) x on tg.gid = x.gid and x.ts <= tg.t
    """).df()
    wide = path.pivot_table(index="gid", columns="d", values="px")
    pre = g.set_index("gid").p_pre.reindex(wide.index)
    move = wide[120] - pre
    ok = move > 0.02
    frac = wide[ok].sub(pre[ok], axis=0).div(move[ok], axis=0)
    print("\nPATH: scoring team's price (last trade) at t* + d; share of the t*+120s move completed (median, IQR)")
    prow = pd.DataFrame({"median_price": wide.median(), "share_done_median": frac.median(),
                         "share_done_p25": frac.quantile(.25), "share_done_p75": frac.quantile(.75)})
    print(prow.to_string(float_format=lambda x: f"{x:.3f}"))
    drift = pd.DataFrame({f"{a}->{b}s": (wide[b] - wide[a]).describe()[["mean", "50%"]] for a, b in
                          [(0, 30), (30, 120), (60, 300), (120, 600), (300, 600)]}).T
    print("\nDRIFT of the scoring team's price between delays (cents x100):")
    print((drift * 100).to_string(float_format=lambda x: f"{x:+.2f}"))

    # ---- real taker fills by delay ---------------------------------------------------------------------
    cases = " ".join(f"when gt.ts - ga.t_star >= {a} and gt.ts - ga.t_star < {b} then '{a:03d}-{b:03d}s'"
                     for a, b in BUCKETS)
    f = con.execute(f"""
    select ga.event_ticker, ga.kind, ga.when,
           case {cases} end as delay,
           case when gt.taker_yes then 'with goal (buy scorer)' else 'against goal (fade)' end as direction,
           sum(gt.c) as contracts,
           sum(gt.c * case when gt.taker_yes then gt.px else 1 - gt.px end) as cost,
           sum(gt.c * ((gt.taker_yes = ga.scorer_won)::int - case when gt.taker_yes then gt.px else 1 - gt.px end
                       - {FEE} * gt.px * (1 - gt.px))) as pnl,
           count(*) as n
    from gt join ga using (gid)
    where gt.ts >= ga.t_star and gt.ts < ga.t_star + 600 and gt.px between 0.03 and 0.97
    group by all
    """).df()
    f = f[f.delay.notna()]
    fills = summarize(f, ["direction", "delay"])
    print("\nREAL TAKER FILLS in the scoring team's market, by delay since reaction (return per $ after fee)")
    print(fills.to_string(index=False, float_format=lambda x: f"{x:,.3f}"))
    fk = summarize(f[f.delay.isin(["030-060s", "060-120s"])], ["direction", "kind"])
    print("\n  30-120 s after the goal, by goal type")
    print(fk.to_string(index=False, float_format=lambda x: f"{x:,.3f}"))

    # ---- calibration: buy scorer at last trade price at t* + d -----------------------------------------
    path = path[path.px.between(0.03, 0.97)].copy()
    path["pnl"] = path.scorer_won.astype(float) - path.px - FEE * path.px * (1 - path.px)
    path["cost"], path["contracts"], path["n"] = path.px, 1.0, 1
    cal = summarize(path, ["d"])
    print("\nBUY SCORER at last-trade price at t* + d, hold to settlement (indicative)")
    print(cal.to_string(index=False, float_format=lambda x: f"{x:,.3f}"))
    calk = summarize(path[path.d == 30], ["kind"])
    print("\n  at t* + 30 s, by goal type")
    print(calk.to_string(index=False, float_format=lambda x: f"{x:,.3f}"))

    g.to_csv(OUTDIR / "h8_goals.csv", index=False)
    prow.to_csv(OUTDIR / "h8_path.csv")
    fills.to_csv(OUTDIR / "h8_fills.csv", index=False)
    fk.to_csv(OUTDIR / "h8_fills_kind.csv", index=False)
    cal.to_csv(OUTDIR / "h8_calib.csv", index=False)


if __name__ == "__main__":
    main()
