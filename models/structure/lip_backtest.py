"""LIP backtest: would resting liquidity on incentivised markets have paid, reward + spread - adverse selection?

prepare : pick settled markets that had a liquidity program (from lip/history.parquet), fetch their metadata,
          write data/structure/lip_sample.parquet (input to fetch.py for candles and trades)
simulate: for every program window, each hour re-post S contracts on BOTH sides at the touch (YES bid = best bid,
          NO bid = 1 - best ask, taken from the previous hourly candle close). Fills from the trade tape in that hour:
            optimistic  we are first in the queue: taker volume at or through our price fills us (up to S)
            pessimistic we are last: only taker volume strictly through our price fills us (up to S)
          Filled contracts are held to settlement (maker fee per series). Reward is NOT observable historically
          (competing depth unknown), so we report the break-even reward share: the share of the program pool a
          1000-lot two-sided quoter would need to cover the fill P&L, and compare it with the shares implied by
          today's order books (lip_econ.py).

    .venv/Scripts/python models/structure/lip_backtest.py prepare --per-series 6
    .venv/Scripts/python models/structure/fetch.py --what candles --sample data/structure/lip_sample.parquet
    .venv/Scripts/python models/structure/fetch.py --what trades  --sample data/structure/lip_sample.parquet --max-pages 20
    .venv/Scripts/python models/structure/lip_backtest.py simulate --size 1000
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pmlab import DATA  # noqa: E402
from pmlab.kalshi import Kalshi  # noqa: E402

OUT = DATA / "structure"
RES = ROOT / "analysis" / "output"
FIELDS = ["ticker", "event_ticker", "open_time", "close_time", "expected_expiration_time", "settlement_ts", "result",
          "volume_fp", "market_type"]



def epoch_s(x) -> pd.Series:
    """Seconds since epoch for a datetime-like Series, whatever its resolution (ns / us / s)."""
    return pd.to_datetime(x, utc=True, format="ISO8601").dt.as_unit("s").astype("int64")

def prepare(args):
    h = pd.read_parquet(OUT / "lip" / "history.parquet")
    h = h[(h.incentive_type == "liquidity")]
    h["end"] = pd.to_datetime(h.end_date, utc=True, format="ISO8601")
    h = h[h.end < pd.Timestamp("2026-12-10", tz="UTC")]
    rng = np.random.default_rng(7)
    # series: the top --top-series by total reward, plus --rand-series drawn at random from the rest
    tot = h.groupby("series_ticker").reward_usd.sum().sort_values(ascending=False)
    rest = tot.index[args.top_series:].to_numpy()
    keep = set(tot.index[:args.top_series]) | set(rng.choice(rest, min(args.rand_series, len(rest)), replace=False))
    h = h[h.series_ticker.isin(keep)]
    ev = h.drop_duplicates("event_ticker").assign(u=lambda d: rng.random(len(d)))
    ev = ev.sort_values("u").groupby("series_ticker").head(args.per_series)
    cand = h[h.event_ticker.isin(set(ev.event_ticker))]
    # one market per sampled event (random), so events are independent clusters
    cand = cand.assign(u=rng.random(len(cand))).sort_values("u").drop_duplicates("event_ticker")
    k = Kalshi(rate=1.5, auth=False)
    s = pd.read_parquet(OUT / "series.parquet").set_index("series")
    meta = []
    tick = cand.market_ticker.tolist()
    import time
    for i in range(0, len(tick), 50):
        chunk = ",".join(tick[i:i + 50])
        for path, tier in (("/historical/markets", "hist"), ("/markets", "live")):
            for attempt in range(5):
                try:
                    j = k.get(path, tickers=chunk, limit=1000) or {}
                    break
                except RuntimeError:
                    time.sleep(60)
            else:
                continue
            for m in j.get("markets") or []:
                r = {c: (None if m.get(c) is None else str(m.get(c))) for c in FIELDS}
                r["tier"] = tier
                meta.append(r)
    m = pd.DataFrame(meta).drop_duplicates("ticker")
    m = m[m.result.isin(["yes", "no"]) & (m.market_type == "binary")]
    m["series"] = m.ticker.map(dict(zip(cand.market_ticker, cand.series_ticker)))
    m = m.merge(s[["category", "fee_type", "fee_multiplier"]], left_on="series", right_index=True, how="left")
    m["want_trades"] = True
    m.to_parquet(OUT / "lip_sample.parquet")
    print(f"{len(m)} settled incentivised markets from {m.series.nunique()} series "
          f"(programs sampled: {len(cand)})")


def simulate(args):
    pd.set_option("display.width", 250)
    m = pd.read_parquet(OUT / "lip_sample.parquet")
    h = pd.read_parquet(OUT / "lip" / "history.parquet")
    h = h[h.incentive_type == "liquidity"]
    h["st"] = epoch_s(h.start_date)
    h["en"] = epoch_s(h.end_date)
    prog = h[h.market_ticker.isin(set(m.ticker))][["market_ticker", "st", "en", "reward_usd", "target_size"]]
    prog = prog.rename(columns={"market_ticker": "ticker"})
    m["close_ts"] = epoch_s(m.close_time)
    m["yes_won"] = (m.result == "yes").astype(float)
    m["mfee"] = np.where(m.fee_type.str.contains("maker", na=False), 0.0175 * m.fee_multiplier.astype(float), 0.0)
    meta = pd.read_csv(OUT / "trades_meta.csv").drop_duplicates("ticker", keep="last")
    meta["oldest_s"] = epoch_s(meta.oldest.fillna("2100-01-01T00:00:00Z"))
    con = duckdb.connect()
    con.execute("set threads to 4")
    con.register("m", m[["ticker"]])
    c = con.execute(f"""select c.ticker, c.ts, c.bid_c / 1e4 as bid, c.ask_c / 1e4 as ask
                        from read_parquet('{OUT.as_posix()}/candles60/*.parquet') c join m using (ticker)
                        order by 1, 2""").df()
    t = con.execute(f"""select t.ticker, t.ts_us // 1000000 as ts, t.yes_px / 1e4 as yp, t.count / 100.0 as c, t.taker_yes
                        from read_parquet('{OUT.as_posix()}/trades/*.parquet') t join m using (ticker)""").df()
    S = args.size
    rows = []
    for r in m.itertuples():
        pr = prog[prog.ticker == r.ticker]
        if pr.empty:
            continue
        cm = c[c.ticker == r.ticker]
        tm = t[t.ticker == r.ticker]
        mt = meta[meta.ticker == r.ticker]
        oldest = int(mt.oldest_s.iloc[0]) if len(mt) and mt.truncated.iloc[0] == 1 else 0
        for p in pr.itertuples():
            st, en = max(p.st, oldest), min(p.en, r.close_ts)
            if en - st < 3 * 3600:
                continue
            hours = np.arange(st - st % 3600 + 3600, en, 3600)
            q = pd.merge_asof(pd.DataFrame({"ts": hours}), cm[["ts", "bid", "ask"]], on="ts")
            q = q[(q.bid > 0) & (q.ask < 1) & (q.ask > q.bid)]
            if q.empty:
                continue
            tt = tm[(tm.ts > q.ts.min()) & (tm.ts <= en)].copy()
            tt["hr"] = q.ts.values[np.clip(np.searchsorted(q.ts.values, tt.ts.values, side="left") - 1, 0, len(q) - 1)]
            tt = tt.merge(q, left_on="hr", right_on="ts", suffixes=("", "_q"))
            # our YES bid at bid - off; our NO bid at 1 - (ask + off), i.e. a YES offer at ask + off
            off = args.offset * 0.01
            tt["pb"], tt["pa"] = (tt.bid - off).round(4), (tt.ask + off).round(4)
            res = dict(ticker=r.ticker, series=r.series, category=r.category, hours=len(q),
                       reward=p.reward_usd * (en - st) / max(p.en - p.st, 1), days=(en - st) / 86400,
                       spread=(q.ask - q.bid).mean(), mid=((q.ask + q.bid) / 2).mean(),
                       post_oct28=p.st >= 1793145600)
            hrs = q.ts.values
            for rule, cmp_b, cmp_a in (("opt", tt.yp <= tt.pb + 1e-9, tt.yp >= tt.pa - 1e-9),
                                       ("pes", tt.yp < tt.pb - 1e-9, tt.yp > tt.pa + 1e-9)):
                pnl = cost = filled = rest = 0.0
                for side, sel, pcol in (("b", (~tt.taker_yes) & cmp_b, "pb"), ("a", tt.taker_yes & cmp_a, "pa")):
                    f = tt[sel].groupby("hr").agg(v=("c", "sum"), px=(pcol, "first")).reindex(hrs).fillna(0)
                    n = np.minimum(f.v.values, S)
                    if args.cap > 0:   # stop quoting this side once cap * S contracts are filled
                        cum = np.cumsum(n)
                        n = np.clip(np.minimum(cum, args.cap * S) - np.concatenate([[0], np.minimum(cum, args.cap * S)[:-1]]), 0, None)
                        stop = np.searchsorted(cum, args.cap * S - 1e-9)
                        rest += min(stop + 1, len(hrs)) / len(hrs) / 2
                    else:
                        rest += 0.5
                    pxv = f.px.values
                    if side == "b":
                        pnl += (n * (r.yes_won - pxv - r.mfee * pxv * (1 - pxv))).sum()
                        cost += (n * pxv).sum()
                    else:
                        pnl += (n * ((1 - r.yes_won) - (1 - pxv) - r.mfee * pxv * (1 - pxv))).sum()
                        cost += (n * (1 - pxv)).sum()
                    filled += n.sum()
                res[f"filled_{rule}"], res[f"pnl_{rule}"], res[f"cost_{rule}"] = filled, pnl, cost
                res[f"rest_{rule}"] = rest
            rows.append(res)
    d = pd.DataFrame(rows)
    for rule in ("opt", "pes"):
        d[f"be_share_{rule}"] = np.where(d[f"pnl_{rule}"] < 0, -d[f"pnl_{rule}"] / d.reward, 0.0)
        d[f"fills_day_{rule}"] = d[f"filled_{rule}"] / d.days
        d[f"pnl_day_{rule}"] = d[f"pnl_{rule}"] / d.days
    d["reward_day"] = d.reward / d.days
    tag = f"off{args.offset}_cap{args.cap:g}"
    d.to_csv(RES / f"structure_lip_backtest_{tag}.csv", index=False)
    print(f"variant {tag}: mean resting fraction opt {d.rest_opt.mean():.2f}, pes {d.rest_pes.mean():.2f}")
    for k, g in d.groupby("post_oct28"):
        tt_ = g[["reward", "pnl_opt", "pnl_pes", "cost_opt", "cost_pes"]].sum()
        print(f"  post_oct28={k}: n={len(g)} reward {tt_.reward:,.0f} fill pnl opt {tt_.pnl_opt:,.0f} pes {tt_.pnl_pes:,.0f}"
              f" -> break-even share opt {-tt_.pnl_opt / tt_.reward:.3f} pes {-tt_.pnl_pes / tt_.reward:.3f}")
    print(f"{len(d)} program-markets, {d.series.nunique()} series, {d.days.sum():.0f} market-days")
    cols = ["reward_day", "spread", "fills_day_opt", "pnl_day_opt", "be_share_opt", "fills_day_pes", "pnl_day_pes",
            "be_share_pes"]
    print(d[cols].describe(percentiles=[.1, .25, .5, .75, .9]).round(3).to_string())
    tot = d[["reward", "pnl_opt", "pnl_pes", "cost_opt", "cost_pes", "days", "filled_opt", "filled_pes"]].sum()
    print("\npooled:", tot.round(1).to_dict())
    print(f"pooled fill P&L per $ filled: opt {tot.pnl_opt / tot.cost_opt:+.3f}, pes {tot.pnl_pes / tot.cost_pes:+.3f}")
    print(f"pooled break-even share of pool: opt {-tot.pnl_opt / tot.reward:.3f}, pes {-tot.pnl_pes / tot.reward:.3f}")
    g = d.groupby("category")[["reward", "pnl_opt", "pnl_pes", "cost_opt", "cost_pes", "days"]].sum()
    g["ret_fill_opt"], g["ret_fill_pes"] = g.pnl_opt / g.cost_opt, g.pnl_pes / g.cost_pes
    g["be_opt"], g["be_pes"] = -g.pnl_opt / g.reward, -g.pnl_pes / g.reward
    print(g.round(3).to_string())
    g = d.groupby("series")[["reward", "pnl_opt", "pnl_pes", "cost_pes", "days"]].sum()
    g["be_pes"] = -g.pnl_pes / g.reward
    g["n"] = d.groupby("series").size()
    print(g.sort_values("reward", ascending=False).head(40).round(2).to_string())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prepare", "simulate"])
    ap.add_argument("--per-series", type=int, default=4)
    ap.add_argument("--top-series", type=int, default=150)
    ap.add_argument("--rand-series", type=int, default=100)
    ap.add_argument("--size", type=float, default=1000.0)
    ap.add_argument("--offset", type=int, default=0, help="ticks behind the touch (0 = at best bid)")
    ap.add_argument("--cap", type=float, default=0, help="stop a side after cap*size filled (0 = never)")
    args = ap.parse_args()
    prepare(args) if args.cmd == "prepare" else simulate(args)


if __name__ == "__main__":
    main()
