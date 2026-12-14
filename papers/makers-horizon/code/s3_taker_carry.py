"""Section 5.1: the favourite side as a taker vs at the mid, and the carry arithmetic.

At t = A - h buy the favourite side (YES if mid >= 0.5, else NO) at its ask (YES ask or 1 - YES bid), pay the taker
fee 0.07 * fee_multiplier * p (1 - p) per contract (no per-order rounding), hold to settlement. Also the same
position valued at the mid (no spread, no fee) and the longshot side. Returns per $, event-bootstrap CIs.

Carry: Kalshi pays a variable APY (4.05% at launch on 2024-10-10, 3.50% in Dec 2026) on cash AND on open positions
valued at the last traded price, so a position earns approximately what the cash would have earned: the return
per $ above is already an excess return over Kalshi cash. We report the annualised mid-based return of the
favourite side, i.e. the lock-up wedge an investor would need to be indifferent, and compare it with the plausible
outside-rate wedge.

Outputs: tables/tab_taker.tex, tables/num_taker.tex, figures/fig_taker.pdf, data/cache/taker.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import CACHE, HLAB, PALETTE, TAB, fees_at, ratio_boot, save_numbers, savefig, style


def positions(q: pd.DataFrame, side: str) -> pd.DataFrame:
    fav_yes = q.mid >= 0.5
    buy_yes = fav_yes if side == "fav" else (~fav_yes if side == "dog" else pd.Series(False, index=q.index))
    out = q[["ticker", "event_ticker", "series", "cat", "h", "h_days", "split", "days_to_settle", "days_to_E", "spread",
             "tfee"]].copy()
    out["px"] = np.where(buy_yes, q.ask, 1 - q.bid)
    out["pay"] = np.where(buy_yes, q.yes, 1 - q.yes).astype(float)
    out["midp"] = np.where(buy_yes, q.mid, 1 - q.mid)
    out["pnl"] = out.pay - out.px - out.tfee * out.px * (1 - out.px)
    out["pnl_mid"] = out.pay - out.midp
    out["side"] = side
    return out[(out.px > 0) & (out.px < 1)]


def main():
    rng = np.random.default_rng(21)
    q = pd.read_parquet(CACHE / "quotes_A.parquet")
    q["h"] = q.h.astype(str)
    q["tfee"], _ = fees_at(q.series, q.t, q.fee_type, q.fee_mult)    # taker fee in force at t (documented history)
    rows = []
    for side in ("fav", "dog", "no"):
        r = positions(q, side)
        for keys in (["h"], ["h", "split"]):
            for k, g in r.groupby(keys):
                k = k if isinstance(k, tuple) else (k,)
                if g.event_ticker.nunique() < 15:
                    continue
                e = g.groupby("event_ticker")[["pnl", "px"]].sum().values
                em = g.groupby("event_ticker")[["pnl_mid", "midp"]].sum().values
                lo, hi = ratio_boot(e, rng)
                mlo, mhi = ratio_boot(em, rng)
                d = g.days_to_E.clip(lower=1 / 24).mean()      # scheduled holding period (outcome-independent)
                rm = g.pnl_mid.sum() / g.midp.sum()
                rows.append(dict(side=side, keys="+".join(keys), h=k[0], split=k[1] if len(k) > 1 else "all",
                                 n=len(g), events=g.event_ticker.nunique(), px=g.px.mean(), midp=g.midp.mean(),
                                 ret=g.pnl.sum() / g.px.sum(), lo=lo, hi=hi, ret_mid=rm, mlo=mlo, mhi=mhi,
                                 spread=g.spread.mean(), half_spread_pct=(g.spread / 2).sum() / g.midp.sum(),
                                 days=d, days_settle=g.days_to_settle.mean(), ann_mid=rm * 365 / d))
    t = pd.DataFrame(rows)
    t.to_csv(CACHE / "taker.csv", index=False)
    F = t[(t.side == "fav") & (t["keys"] == "h")].set_index("h").reindex(HLAB)
    D = t[(t.side == "dog") & (t["keys"] == "h")].set_index("h").reindex(HLAB)
    N = t[(t.side == "no") & (t["keys"] == "h")].set_index("h").reindex(HLAB)
    lines = []
    for h in HLAB:
        f, d, nn = F.loc[h], D.loc[h], N.loc[h]
        if not np.isfinite(f.n):
            continue
        lines.append(f"{h} & {int(f.events):,} & {100 * f.midp:.0f} & {100 * f.spread:.1f} & "
                     f"{100 * f.ret_mid:+.1f} [{100 * f.mlo:+.1f}, {100 * f.mhi:+.1f}] & "
                     f"{100 * f.ret:+.1f} [{100 * f.lo:+.1f}, {100 * f.hi:+.1f}] & {f.days:.0f} & "
                     f"{100 * d.ret:+.0f} [{100 * d.lo:+.0f}, {100 * d.hi:+.0f}] & "
                     f"{100 * nn.ret_mid:+.1f} [{100 * nn.mlo:+.1f}, {100 * nn.mhi:+.1f}] & {100 * nn.ret:+.1f} \\\\")
    (TAB / "tab_taker.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    nums = dict(takerFavMin=f"{100 * F.ret.min():+.1f}", takerFavMax=f"{100 * F.ret.max():+.1f}",
                midFavOneW=f"{100 * F.loc['1w'].ret_mid:+.1f}", midFavOneM=f"{100 * F.loc['1m'].ret_mid:+.1f}",
                midFavThreeM=f"{100 * F.loc['3m'].ret_mid:+.1f}", annMidThreeM=f"{100 * F.loc['3m'].ann_mid:.0f}",
                annMidSixM=f"{100 * F.loc['6m'].ann_mid:.0f}", annMidOneM=f"{100 * F.loc['1m'].ann_mid:.0f}",
                spreadOneW=f"{100 * F.loc['1w'].spread:.1f}", spreadThreeM=f"{100 * F.loc['3m'].spread:.1f}",
                noMidThreeM=f"{100 * N.loc['3m'].ret_mid:+.1f}", noMidSixM=f"{100 * N.loc['6m'].ret_mid:+.1f}",
                noMidOneM=f"{100 * N.loc['1m'].ret_mid:+.1f}", noAskThreeM=f"{100 * N.loc['3m'].ret:+.1f}",
                annNoMidOneM=f"{100 * N.loc['1m'].ann_mid:.0f}", annNoMidThreeM=f"{100 * N.loc['3m'].ann_mid:.0f}", annNoMidSixM=f"{100 * N.loc['6m'].ann_mid:.0f}",
                nTakerNeg=str(int((F.hi < 0).sum())), nTakerH=str(int(F.n.notna().sum())),
                spreadMinShort=f"{100 * F.loc[HLAB[:7]].spread.min():.0f}", spreadMaxShort=f"{100 * F.loc[HLAB[:7]].spread.max():.0f}",
                spreadMinLong=f"{100 * F.loc[HLAB[4:]].spread.min():.1f}", spreadMaxLong=f"{100 * F.loc[HLAB[4:]].spread.max():.1f}",
                midFavMinShort=f"{100 * F.loc[HLAB[:7]].ret_mid.min():.1f}", midFavMaxShort=f"{100 * F.loc[HLAB[:7]].ret_mid.max():.1f}",
                noMidMin=f"{100 * N.loc[HLAB[:9]].ret_mid.min():.1f}", noMidMax=f"{100 * N.loc[HLAB[:9]].ret_mid.max():.1f}",
                negHorizons=", ".join(h for h in HLAB if np.isfinite(F.loc[h].hi) and F.loc[h].hi < 0))
    save_numbers(nums, "taker")

    import matplotlib.pyplot as plt
    style()
    x = np.arange(len(HLAB))
    fig, axs = plt.subplots(1, 2, figsize=(6.5, 2.5), sharey=True)
    for ax, T, title in ((axs[0], F, "(a) Favourite side"), (axs[1], N, "(b) NO side (always)")):
        ax.errorbar(x - 0.08, 100 * T.ret_mid, yerr=[100 * (T.ret_mid - T.mlo), 100 * (T.mhi - T.ret_mid)], fmt="o-",
                    color=PALETTE[0], label="Valued at the mid", elinewidth=0.6)
        ax.errorbar(x + 0.08, 100 * T.ret, yerr=[100 * (T.ret - T.lo), 100 * (T.hi - T.ret)], fmt="s--",
                    color=PALETTE[1], mfc="white", label="Bought at the ask, after taker fee", elinewidth=0.6)
        ax.axhline(0, color="0.5", lw=0.5, ls=":")
        ax.set_xticks(x, HLAB)
        ax.set_xlabel("Horizon before scheduled end")
        ax.set_title(title, loc="left")
        ax.set_ylim(-16, 16)
    axs[0].set_ylabel("Return per dollar to settlement (%)")
    axs[0].legend(loc="lower left")
    fig.tight_layout()
    savefig(fig, "fig_taker")
    print(t.round(3).to_string())
    print(nums)


if __name__ == "__main__":
    main()
