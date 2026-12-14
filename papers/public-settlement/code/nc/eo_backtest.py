"""KXEOWEEK (Kalshi "how many executive orders this week", strikes >0, >1, >2) vs a count nowcast.

    .venv/Scripts/python models/nowcast/eo_backtest.py

Needs: data/nowcast/politics/markets.parquet + evcandles_60.parquet (kalshi_pull.py evcandles --series KXEOWEEK),
data/nowcast/eo/fr_eo.parquet (Federal Register API: executive_order_number, signing_date, publication_date).

Settlement (rules): numbered EOs whose Federal Register *signing date* falls in the Sun-Sat week; the market stays
open until the Federal Register publishes (median 5 days after signing), so the outcome is usually knowable from
whitehouse.gov (EO texts are posted there on or shortly after the signing day) days before settlement.

Point in time: an EO is assumed public at 10:00 ET the day after its signing date (conservative; most are posted on
the signing evening). Decision times: 12:00 ET each day from Monday of the week to the close.
Model: n_t known EOs + remaining ~ Poisson(rate x remaining weekday weights), rate = trailing-8-week mean EOs/week
(from FR signing dates known by t, i.e. signed before t - 1 day), weekday weights from the trailing 26 weeks.
After the week ends the model is the observed count (P = 0/1). Benchmark: Kalshi mid (last 1-hour candle).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from onc import ONC, FACTBASE_CUTOFF  # noqa: E402
from count_common import kalshi_taker_fee  # noqa: E402
from pmlab import DATA  # noqa: E402

POL = DATA / "nowcast" / "politics"
TZ = "America/New_York"
EDGE = 0.03


def main():
    fr = pd.read_parquet(DATA / "nowcast" / "eo" / "fr_eo.parquet")
    fr["sd"] = pd.to_datetime(fr.signing_date)
    fr["public"] = (fr.sd + pd.Timedelta("1D") + pd.Timedelta("10h")).dt.tz_localize(TZ)
    m = pd.read_parquet(POL / "markets.parquet")
    m = m[(m.series == "KXEOWEEK") & m.result.isin(["yes", "no"])]
    c = pd.read_parquet(POL / "evcandles_60.parquet")
    c = c[c.ticker.str.startswith("KXEOWEEK-")]
    rows = []
    for ev, g in m.groupby("event_ticker"):
        mm = re.search(r"during (\w+ \d+, \d{4}) to (\w+ \d+, \d{4})", g.rules_primary.iloc[0])
        if not mm:
            continue
        ws, we = pd.Timestamp(mm[1]), pd.Timestamp(mm[2]) + pd.Timedelta("1D")
        n_final = int(((fr.sd >= ws) & (fr.sd < we)).sum())
        close = pd.Timestamp(g.close_time.max())
        t = (ws + pd.Timedelta("1D") + pd.Timedelta("12h")).tz_localize(TZ)
        while t.tz_convert("UTC") < close:
            known = fr[fr.public <= t]
            n_t = int(((known.sd >= ws) & (known.sd < we)).sum())
            hist = known[(known.sd < ws) & (known.sd >= ws - pd.Timedelta("56D"))]
            rate = len(hist) / 8
            h26 = known[(known.sd < ws) & (known.sd >= ws - pd.Timedelta("182D"))]
            wd = np.bincount(h26.sd.dt.day_of_week, minlength=7) + 0.5
            wd = wd / wd.sum()
            # days of the week whose EOs are not yet public at t: signing day d is public at d+1 10:00
            pending = [d for d in pd.date_range(ws, we - pd.Timedelta("1D"))
                       if (d + pd.Timedelta("34h")).tz_localize(TZ) > t]
            lam = rate * sum(wd[d.day_of_week] for d in pending)
            for r in g.itertuples():
                K = 0.0 if pd.isna(r.floor_strike) else r.floor_strike  # "above K" -> >= K+1; old "any EO" = K 0
                need = int(K) + 1 - n_t
                p = 1.0 if need <= 0 else float(stats.poisson.sf(need - 1, lam)) if lam > 0 else 0.0
                tt = t.tz_convert("UTC").timestamp()
                q = c[(c.ticker == r.ticker) & (c.ts <= tt) & (c.ts > tt - 3 * 3600)].sort_values("ts")
                bid = ask = np.nan
                if len(q):
                    bid, ask = q.bid_c.iloc[-1], q.ask_c.iloc[-1]
                rows.append({"event": ev, "t": t, "days_after_ws": (t.tz_localize(None) - ws).days,
                             "post_week": t.tz_localize(None) >= we + pd.Timedelta("34h") - pd.Timedelta("1D"),
                             "K": K, "n_t": n_t, "lam": lam, "n_final": n_final, "y": float(r.result == "yes"),
                             "p_model": p, "bid": bid, "ask": ask, "vol": r.volume_fp})
            t += pd.Timedelta("1D")
    d = pd.DataFrame(rows)
    chk = d.drop_duplicates(["event", "K"])
    print(f"{d.event.nunique()} events; FR count reproduces Kalshi result on "
          f"{((chk.n_final > chk.K) == (chk.y == 1)).mean():.1%} of strikes")
    d.to_parquet(ONC / "bt_KXEOWEEK.parquet")
    q = d[d.bid.notna() & d.ask.notna() & (d.ask > d.bid)].copy()
    q["mid"] = (q.bid + q.ask) / 2
    print(f"rows with a two-sided quote: {len(q)} of {len(d)}; median spread {(q.ask - q.bid).median():.3f}")
    rng = np.random.default_rng(0)
    for pw, g in q.groupby("post_week"):
        pm, pk = g.p_model.clip(0.01, 0.99), g.mid.clip(0.01, 0.99)
        g = g.assign(llm=-(g.y * np.log(pm) + (1 - g.y) * np.log(1 - pm)),
                     llk=-(g.y * np.log(pk) + (1 - g.y) * np.log(1 - pk)))
        by = g.p_model - g.ask - kalshi_taker_fee(g.ask) >= EDGE
        bn = (1 - g.p_model) - (1 - g.bid) - kalshi_taker_fee(1 - g.bid) >= EDGE
        t = pd.concat([g[by].assign(cost=g.ask, pnl=lambda z: z.y - z.cost - kalshi_taker_fee(z.cost)),
                       g[bn].assign(cost=1 - g.bid, pnl=lambda z: (1 - z.y) - z.cost - kalshi_taker_fee(z.cost))])
        line = (f"{'post-week' if pw else 'in-week  '}: n={len(g)} ev={g.event.nunique()} logloss model "
                f"{g.llm.mean():.3f} market {g.llk.mean():.3f}; Brier model {((g.p_model - g.y) ** 2).mean():.3f} "
                f"market {((g.mid - g.y) ** 2).mean():.3f}")
        if len(t):
            e = t.groupby("event").agg(pnl=("pnl", "sum"), cost=("cost", "sum"))
            bs = [e.sample(len(e), replace=True, random_state=int(rng.integers(1e9)))
                  .pipe(lambda s: s.pnl.sum() / s.cost.sum()) for _ in range(1000)]
            line += (f"\n   taker edge>={EDGE}: {len(t)} trades, {len(e)} events, ret/$ {e.pnl.sum() / e.cost.sum():+.3f} "
                     f"[{np.percentile(bs, 2.5):+.3f},{np.percentile(bs, 97.5):+.3f}], pnl/contract {t.pnl.mean():+.3f}, "
                     f"mean cost {t.cost.mean():.2f}")
        print(line)
    # how much does the market still misprice once the count is knowable?
    pwq = q[q.post_week]
    if len(pwq):
        pwq = pwq.assign(err=np.abs(pwq.mid - pwq.y))
        print("post-week |mid - outcome| by days since week start:")
        print(pwq.groupby("days_after_ws").agg(n=("err", "size"), mean_err=("err", "mean"),
                                               spread=("ask", lambda s: (s - pwq.loc[s.index, "bid"]).median()),
                                               vol=("vol", "median")).round(3).to_string())


if __name__ == "__main__":
    main()
