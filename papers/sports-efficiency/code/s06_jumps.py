"""In-play price jumps, defined from the market alone (real-time trigger), in all 15 leagues.

Trades between the first and last ESPN play are collapsed to 1-second bars per market (VWAP numerator and
denominator, min, max and last price). A jump is the first bar whose min or max differs from the market's VWAP
over [t - 180 s, t - 60 s] by at least J = 8 cents; direction = sign of the move; 10-minute cool-down per market.
(analysis/h8b_soccer_jumps.py used the first trade instead of the first second; otherwise identical.)

Confirmation uses ESPN's score, not ESPN's play timestamps for the trigger (ESPN lists only goals that stood and
lags the market): with v = the YES team's score margin (team markets) or -|margin| (draw markets), from the
latest ESPN play at or before t - 60 s and at or before t + 180 s,
    confirmed     dv has the jump's sign       (a score in the direction of the move)
    unconfirmed   dv = 0                       (no score: VAR, cards, injuries, momentum, noise)
    contradicted  dv has the opposite sign
The classes use information up to 180 s after the jump and are descriptive (ex post). A second, early
classification uses the score 30 s after the trigger (conf30).
For each jump: the last trade price at offsets -60..+600 s (signed in the jump direction, relative to the
pre-jump VWAP), and every real taker fill in [t + 1, t + 600 s) with or against the jump (the trigger second,
whose trades define the jump, is excluded), held to settlement after the taker fee. For soccer goals, the lag from the jump to ESPN's timestamp of the goal.

Outputs: work/jumps.parquet, work/jump_fills.parquet
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import R, SERIES, TAKER_FEE, WORK, con, markets, trades_path, ESPN_LEAGUE

J = 0.08
OFFS = [-60, -30, -10, 0, 5, 10, 20, 30, 60, 120, 180, 300, 600]
# fills start in the second after the trigger second (the trigger trades themselves are excluded)
BUCKETS = [(1, 5), (5, 15), (15, 30), (30, 60), (60, 120), (120, 300), (300, 600)]


def main():
    m = markets()
    c = con(mem="3GB", threads=4)
    jumps_all, fills_all = [], []
    for s in SERIES:
        ms = m[m.series == s][["ticker", "event_ticker", "series", "split", "yes_won", "espn_id", "side",
                               "first_play", "last_play"]]
        c.register("ms", ms)
        c.execute(f"""
            create or replace temp table tr as
            select t.ticker, t.ts_us / 1e6 as ts, t.ts_us, t.yes_px, t.yes_px / 1e4 as px, t.count / 100.0 as c, t.taker_yes
            from {trades_path(s)} t join ms using (ticker)
            where t.ts_us / 1e6 between ms.first_play and ms.last_play
        """)
        c.execute("""
            create or replace temp table bars as
            select ticker, floor(ts)::bigint as sec, sum(px * c) as vn, sum(c) as vd, min(px) as pmin, max(px) as pmax,
                   arg_max(px, ts_us::hugeint * 100000 + yes_px) as plast  -- deterministic tie-break within a microsecond
            from tr group by 1, 2
        """)
        cand = c.execute(f"""
            with w as (
                select *, sum(vn) over win / nullif(sum(vd) over win, 0) as ref
                from bars
                window win as (partition by ticker order by sec range between 180 preceding and 60 preceding)
            )
            select ticker, sec, ref, pmin, pmax from w
            where ref is not null and (pmax - ref >= {J - 1e-9} or ref - pmin >= {J - 1e-9})
            order by ticker, sec
        """).df()
        keep, last = [], {}
        for i, (tk, t) in enumerate(zip(cand.ticker.to_numpy(), cand.sec.to_numpy())):
            if t - last.get(tk, -10**12) >= 600:
                keep.append(i)
                last[tk] = t
        jp = cand.iloc[keep].reset_index(drop=True)
        up = (jp.pmax - jp.ref) >= (jp.ref - jp.pmin)
        jp["dir"] = np.where(up, 1, -1)
        jp["px_trig"] = np.where(up, jp.pmax, jp.pmin)
        jp = jp.merge(ms, on="ticker")
        jp["jid"] = np.arange(len(jp)) + len(pd.concat(jumps_all)) if jumps_all else np.arange(len(jp))
        # ESPN score state before / after
        c.register("jp", jp[["jid", "espn_id", "sec"]])
        sc = c.execute(f"""
            with pl as (select espn_id, ts, max(home_score) as home_score, max(away_score) as away_score
                        from read_parquet('{R}/data/espn/plays/league={ESPN_LEAGUE[s]}/*.parquet')
                        where ts is not null group by 1, 2),  -- one state per timestamp (scores never fall)
                 a as (select jp.jid, jp.espn_id, jp.sec - 60 as t from jp),
                 b as (select jp.jid, jp.espn_id, jp.sec + 180 as t from jp),
                 e as (select jp.jid, jp.espn_id, jp.sec + 30 as t from jp)
            select a.jid, p1.home_score - p1.away_score as m0, p2.home_score - p2.away_score as m1,
                   p3.home_score - p3.away_score as m30
            from a asof left join pl p1 on a.espn_id = p1.espn_id and p1.ts <= a.t
                   join b using (jid)
                   asof left join pl p2 on b.espn_id = p2.espn_id and p2.ts <= b.t
                   join e using (jid)
                   asof left join pl p3 on e.espn_id = p3.espn_id and p3.ts <= e.t
        """).df()
        jp = jp.merge(sc, on="jid", how="left")
        sgn = np.where(jp.side == "away", -1, 1)
        v0 = np.where(jp.side == "draw", -np.abs(jp.m0), sgn * jp.m0)
        v1 = np.where(jp.side == "draw", -np.abs(jp.m1), sgn * jp.m1)
        dv = np.sign(v1 - v0) * jp.dir
        jp["conf"] = np.select([dv > 0, dv < 0], ["confirmed", "contradicted"], "unconfirmed")
        jp.loc[jp.m0.isna() | jp.m1.isna() | jp.side.isna(), "conf"] = "unknown"
        # early classification: ESPN score state 30 s after the trigger (what a trader with a live score feed
        # could know at +30 s; ESPN's wall-clock stamps are when plays happened, so this is an upper bound)
        v30 = np.where(jp.side == "draw", -np.abs(jp.m30), sgn * jp.m30)
        d30 = np.sign(v30 - v0) * jp.dir
        jp["conf30"] = np.select([d30 > 0, d30 < 0], ["confirmed", "contradicted"], "unconfirmed")
        jp.loc[jp.m0.isna() | jp.m30.isna() | jp.side.isna(), "conf30"] = "unknown"
        # soccer: ESPN goal timestamp relative to the jump
        gl = c.execute(f"""
            select espn_id, ts as goal_ts from read_parquet('{R}/data/espn/plays/league={ESPN_LEAGUE[s]}/*.parquet')
            where scoring and ts is not null""").df()
        mg = jp[["jid", "espn_id", "sec"]].merge(gl, on="espn_id")
        mg = mg[(mg.goal_ts - mg.sec).between(-60, 180)]
        lag = mg.assign(lag=mg.goal_ts - mg.sec).sort_values("lag").groupby("jid").lag.first()
        jp["espn_lag"] = jp.jid.map(lag)
        # price path: last trade at or before t + d
        tg = pd.concat([jp[["jid", "ticker", "sec"]].assign(d=d, t=jp.sec + d) for d in OFFS], ignore_index=True)
        c.register("tg", tg)
        path = c.execute("""
            select tg.jid, tg.d, b.plast from tg asof left join bars b on tg.ticker = b.ticker and b.sec <= tg.t
        """).df()
        pw = path.pivot(index="jid", columns="d", values="plast")
        pw.columns = [f"p{d}" for d in pw.columns]
        jp = jp.merge(pw, left_on="jid", right_index=True, how="left")
        jumps_all.append(jp)
        # real taker fills after the jump
        c.register("jj", jp[["jid", "ticker", "event_ticker", "split", "conf", "conf30", "dir", "sec", "yes_won", "last_play"]])
        cases = " ".join(f"when tr.ts - jj.sec >= {a} and tr.ts - jj.sec < {b} then '{a:03d}-{b:03d}s'" for a, b in BUCKETS)
        f = c.execute(f"""
            select jj.event_ticker, jj.split, jj.conf, jj.conf30, case {cases} end as delay,
                   case when (tr.taker_yes and jj.dir > 0) or (not tr.taker_yes and jj.dir < 0) then 'with' else 'against' end as direction,
                   sum(tr.c) as contracts,
                   sum(tr.c * case when tr.taker_yes then tr.px else 1 - tr.px end) as cost,
                   sum(tr.c * ((tr.taker_yes = jj.yes_won)::int - case when tr.taker_yes then tr.px else 1 - tr.px end)) as pnl_g,
                   sum(tr.c * tr.px * (1 - tr.px)) as fee_base, count(*) as n
            from tr join jj on tr.ticker = jj.ticker and tr.ts >= jj.sec + 1 and tr.ts < jj.sec + 600
            where tr.px between 0.03 and 0.97
            group by all
        """).df()
        f["series"] = s
        f["pnl"] = f.pnl_g - TAKER_FEE * f.fee_base
        fills_all.append(f)
        print(f"{s}: {len(jp):,} jumps in {jp.event_ticker.nunique():,} games; "
              f"{(jp.conf == 'confirmed').mean():.0%} confirmed", flush=True)
    pd.concat(jumps_all, ignore_index=True).to_parquet(WORK / "jumps.parquet")
    pd.concat(fills_all, ignore_index=True).to_parquet(WORK / "jump_fills.parquet")


if __name__ == "__main__":
    main()
