"""H8b: in-play price jumps (soccer by default; any league via --series) - momentum (under-reaction) or reversal (overshoot)? Real-time trigger only.

H8 conditions on ESPN goals, which only lists goals that stood (VAR-overturned goals are absent), and finds the
reaction time from prices. Both can bias toward "buy the scorer". Here the event is defined from the market
alone, as a live trader would see it:

    jump  = first trade in a market whose price differs from that market's VWAP over the window
            [t - 180 s, t - 60 s] by >= J (default 8c); 10 min cool-down per market.
            direction = sign of the move (up: buy YES, down: buy NO).
Only in-play jumps are used (between the first and last ESPN play of the game). Every jump counts, whether or
not ESPN later lists a goal; the share that line up with an ESPN goal (within [-150 s, +60 s]) is reported.

Outputs: return per $ to settlement after the 0.07 p(1-p) fee of
  quotes  buying in the jump direction at the last trade price at t + d (indicative)
  fills   real taker trades in the jump direction (and against it) by delay since the jump
with CIs by game bootstrap; split by whether the jump matches an ESPN goal, and train (<2026) / test (2026).

    .venv/Scripts/python analysis/h8b_soccer_jumps.py [--jump 0.08]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUTDIR = ROOT / "analysis" / "output"
R = ROOT.as_posix()
FEE = 0.07
SPLIT = int(pd.Timestamp("2026-01-01", tz="UTC").timestamp())
SOCCER_SERIES = ["KXEPLGAME", "KXLALIGAGAME", "KXSERIEAGAME", "KXBUNDESLIGAGAME", "KXLIGUE1GAME", "KXMLSGAME",
                 "KXUCLGAME", "KXUELGAME"]
DELAYS = [0, 5, 10, 20, 30, 60, 120, 300]
BUCKETS = [(0, 5), (5, 15), (15, 30), (30, 60), (60, 120), (120, 300), (300, 600)]


def boot(ev, n=1000, seed=0):
    P, C = ev.pnl.to_numpy(), ev.cost.to_numpy()
    idx = np.random.default_rng(seed).integers(0, len(ev), size=(n, len(ev)))
    bs = P[idx].sum(1) / C[idx].sum(1)
    return np.percentile(bs, 2.5), np.percentile(bs, 97.5)


def summarize(df, keys):
    rows = []
    for k, g in df.groupby(keys, observed=True):
        ev = g.groupby("event_ticker")[["pnl", "cost", "contracts", "n"]].sum()
        lo, hi = boot(ev)
        rows.append({**dict(zip(keys, k if isinstance(k, tuple) else (k,))), "games": len(ev), "trades": int(ev.n.sum()),
                     "usd": ev.cost.sum(), "avg_price": ev.cost.sum() / ev.contracts.sum(),
                     "ret_net": ev.pnl.sum() / ev.cost.sum(), "ci": f"[{lo:+.3f},{hi:+.3f}]"})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jump", type=float, default=0.08)
    ap.add_argument("--series", nargs="*", default=SOCCER_SERIES,
                    help="Kalshi series to scan (default: the 8 soccer competitions)")
    ap.add_argument("--tag", default="", help="suffix for output files")
    args = ap.parse_args()
    J = args.jump
    pd.set_option("display.width", 250)
    con = duckdb.connect()
    con.execute("set memory_limit = '12GB'")
    s = ",".join(f"'{x}'" for x in args.series)
    con.execute(f"""
    create temp table st as
    with m as (
        select ticker, event_ticker, result = 'yes' as yes_won
        from read_parquet('{R}/data/kalshi/markets/*.parquet', union_by_name = true)
        where series in ({s}) and result in ('yes', 'no')
    ),
    g as (select event_ticker, espn_id::varchar as espn_id, start_ts from '{R}/data/kalshi/games.parquet' where matched),
    ge as (select espn_id, min(ts) first_ts, max(ts) end_ts
           from read_parquet('{R}/data/espn/plays/*/*.parquet', hive_partitioning = true) where ts is not null group by 1)
    select m.ticker, m.event_ticker, m.yes_won, g.espn_id, g.start_ts, ge.first_ts, ge.end_ts,
           t.ts_us / 1e6 as ts, t.yes_px / 1e4 as px, t.count / 100.0 as c, t.taker_yes
    from read_parquet('{R}/data/kalshi/trades/*/*.parquet', hive_partitioning = false) t
    join m using (ticker) join g using (event_ticker) join ge using (espn_id)
    """)
    con.execute("""
    create temp table st2 as
    select *, sum(px * c) over w / nullif(sum(c) over w, 0) as ref
    from st
    window w as (partition by ticker order by ts range between 180 preceding and 60 preceding)
    """)
    cand = con.execute(f"""
    select ticker, event_ticker, espn_id, start_ts, yes_won, ts, px, ref, sign(px - ref) as dir
    from st2
    where ref is not null and abs(px - ref) >= {J} and ts between first_ts and end_ts
    order by ticker, ts
    """).df()
    # 10-minute cool-down per market
    keep, last = [], {}
    for i, (tk, ts) in enumerate(zip(cand.ticker.to_numpy(), cand.ts.to_numpy())):
        if ts - last.get(tk, -1e18) >= 600:
            keep.append(i)
            last[tk] = ts
    jumps = cand.iloc[keep].reset_index(drop=True)
    jumps["jid"] = np.arange(len(jumps))
    goals = con.execute(f"""
        select espn_id, ts as goal_ts from read_parquet('{R}/data/espn/plays/*/*.parquet', hive_partitioning = true)
        where scoring and ts is not null""").df()
    mg = jumps[["jid", "espn_id", "ts"]].merge(goals, on="espn_id")
    mg = mg[(mg.ts - mg.goal_ts).between(-150, 60)]
    jumps["espn_goal"] = jumps.jid.isin(mg.jid)
    jumps["split"] = np.where(jumps.start_ts < SPLIT, "train", "test")
    print(f"in-play jumps >= {J:.2f}: {len(jumps):,} in {jumps.event_ticker.nunique():,} games; "
          f"{jumps.espn_goal.mean():.1%} line up with an ESPN goal")
    con.register("jumps", jumps[["jid", "ticker", "event_ticker", "ts", "dir", "yes_won", "espn_goal", "split"]])

    # ---- quotes: last trade at t + d -----------------------------------------------------------------
    dl = ",".join(f"({d})" for d in DELAYS)
    q = con.execute(f"""
    with tg as (select jumps.*, d.d, jumps.ts + d.d as t from jumps, (values {dl}) d(d))
    select tg.jid, tg.event_ticker, tg.d, tg.dir, tg.yes_won, tg.espn_goal, tg.split, x.px
    from tg asof left join (select ticker, ts, px from st) x on tg.ticker = x.ticker and x.ts <= tg.t
    """).df()
    q = q[q.px.between(0.03, 0.97)].copy()
    q["p"] = np.where(q.dir > 0, q.px, 1 - q.px)
    q["win"] = np.where(q.dir > 0, q.yes_won, ~q.yes_won.astype(bool)).astype(float)
    q["pnl"] = q.win - q.p - FEE * q.px * (1 - q.px)
    q["cost"], q["contracts"], q["n"] = q.p, 1.0, 1
    print("\nBUY IN JUMP DIRECTION at last-trade price at t + d (indicative), all jumps")
    print(summarize(q, ["d"]).to_string(index=False, float_format=lambda x: f"{x:,.3f}"))
    print("\n  by ESPN-goal match and split, d = 30 s and 60 s")
    print(summarize(q[q.d.isin([30, 60])], ["d", "espn_goal", "split"]).to_string(index=False, float_format=lambda x: f"{x:,.3f}"))

    # ---- real taker fills --------------------------------------------------------------------------------
    cases = " ".join(f"when st.ts - j.ts >= {a} and st.ts - j.ts < {b} then '{a:03d}-{b:03d}s'" for a, b in BUCKETS)
    f = con.execute(f"""
    select j.event_ticker, j.espn_goal, j.split, case {cases} end as delay,
           case when (st.taker_yes and j.dir > 0) or (not st.taker_yes and j.dir < 0) then 'with jump' else 'against jump' end as direction,
           sum(st.c) as contracts,
           sum(st.c * case when st.taker_yes then st.px else 1 - st.px end) as cost,
           sum(st.c * ((st.taker_yes = j.yes_won)::int - case when st.taker_yes then st.px else 1 - st.px end
                       - {FEE} * st.px * (1 - st.px))) as pnl,
           count(*) as n
    from st join jumps j on st.ticker = j.ticker and st.ts >= j.ts and st.ts < j.ts + 600
    where st.px between 0.03 and 0.97
    group by all
    """).df()
    f = f[f.delay.notna()]
    fills = summarize(f, ["direction", "delay"])
    print("\nREAL TAKER FILLS by delay since the jump (all jumps)")
    print(fills.to_string(index=False, float_format=lambda x: f"{x:,.3f}"))
    fs = summarize(f[f.delay.isin(["015-030s", "030-060s", "060-120s"])], ["direction", "espn_goal", "split"])
    print("\n  15-120 s after the jump, by ESPN-goal match and split")
    print(fs.to_string(index=False, float_format=lambda x: f"{x:,.3f}"))
    tag = f"{int(J * 100):02d}c{args.tag}"
    jumps.to_csv(OUTDIR / f"h8b_jumps_{tag}.csv", index=False)
    summarize(q, ["d", "split"]).to_csv(OUTDIR / f"h8b_quotes_{tag}.csv", index=False)
    fills.to_csv(OUTDIR / f"h8b_fills_{tag}.csv", index=False)
    fs.to_csv(OUTDIR / f"h8b_fills_split_{tag}.csv", index=False)


if __name__ == "__main__":
    main()
