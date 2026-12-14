"""Section 5.4: who earns on the trade tape? Price level versus the maker role.

Every sampled trade with taker side: the maker buys the opposite contract at q = 1 - p (p = taker price). Both
positions are held to settlement:
  maker return per $ = (win_m - q - f_m(q)) / q,   taker return per $ = (win_t - p - f_t(p)) / p,
with f = coefficient * q (1 - q) and coefficients in force at the trade time (common.fees_at, documented fee history;
sensitivities: today's fees on every trade, no maker fees). No per-order rounding.

Decomposition (referee M1): positions are classified by the price of the contract each side ends up HOLDING
(holding band). Within a band, maker and taker hold contracts at the same price, so the maker-minus-taker gap is
the role component (spread and fee capture, selection); the variation across bands is the price-level
(favourite-longshot) component. Maker aggregate = sum_b c_b^m R_b^m; price-level counterfactual = sum_b c_b^m R_b^t;
role component = difference. Contract(dollar)-weighted and event-weighted versions, event bootstrap.

Period of a trade = trade time. Horizon = ex-ante scheduled end A minus trade time. Markouts: hourly-candle mid
1h / 1d / 1w after the trade, signed for the maker, only if the candle is fresh (age <= 2h / 6h / 24h) and the window
ends before A.

Outputs: data/cache/pop.parquet (git-ignored), data/cache/pop_*.csv, tables/tab_pop_role.tex, tab_pop_role_period.tex,
         tab_pop_side.tex, tab_pop_cat.tex, tab_pop_hz.tex, tab_pop_trunc.tex, tab_pop_cells.tex,
         tab_pop_takerrec.tex, tables/num_pop.tex, figures/fig_pop_band_hz.pdf
"""
from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd

from common import (CACHE, CATS, CATSHORT, PALETTE, SHORT_SPORTS, SPLIT, TAB, band_maker, candle_glob, epoch_s,
                    fees_at, load_sample, ratio_boot, save_numbers, savefig, sql_list, style, trade_glob, trades_meta)

HZ = ["<1d", "1d-1w", "1w-1m", "1-3m", "3m+"]
BANDS = ["<5", "5-15", "15-30", "30-50", "50-70", "70-85", "85-95", "95+"]
REPS = 500


def load_pop(include_short_sports=False) -> pd.DataFrame:
    s = load_sample(include_short_sports=include_short_sports)
    s["A_ts"] = epoch_s(s.A)
    s["yes_won"] = s.result == "yes"
    con = duckdb.connect()
    con.execute("set threads to 3")
    con.execute("set memory_limit = '2500MB'")
    con.register("s", s[["ticker", "event_ticker", "series", "cat", "stratum", "A_ts", "fee_type", "fee_mult",
                         "yes_won", "volume"]])
    df = con.execute(f"""
        with t as (select t.ticker, t.yes_px / 1e4 as yp, t.count / 100.0 as c, t.ts_us // 1000000 as ts, t.taker_yes,
                          s.* exclude (ticker)
                   from read_parquet({sql_list(trade_glob())}) t join s using (ticker)
                   where t.yes_px between 100 and 9900),
        c as (select ticker, ts, (bid_c + ask_c) / 2e4 as mid from read_parquet({sql_list(candle_glob())})
              where bid_c > 0 and ask_c < 10000 and ask_c > bid_c),
        x as (select t.*, case when taker_yes then 1 - yp else yp end as q, (taker_yes <> yes_won) as mwin,
                     t.ts + 3600 as t1, t.ts + 86400 as t2, t.ts + 7 * 86400 as t3 from t)
        select x.* exclude (t1, t2, t3), c0.mid as m0, x.ts - c0.ts as age0,
               c1.mid as m1, x.t1 - c1.ts as age1, c2.mid as m2, x.t2 - c2.ts as age2, c3.mid as m3, x.t3 - c3.ts as age3
        from x
        asof left join c c0 on x.ticker = c0.ticker and c0.ts <= x.ts
        asof left join c c1 on x.ticker = c1.ticker and c1.ts <= x.t1
        asof left join c c2 on x.ticker = c2.ticker and c2.ts <= x.t2
        asof left join c c3 on x.ticker = c3.ticker and c3.ts <= x.t3
    """).df()
    df["p"] = 1 - df.q
    w = df.mwin.astype(float)
    for mode in ("history", "current", "nomaker"):
        tf, mf = fees_at(df.series, df.ts, df.fee_type, df.fee_mult, mode)
        sfx = "" if mode == "history" else f"_{mode}"
        df["mpnl" + sfx] = df.c * (w - df.q - mf * df.q * (1 - df.q))
        df["tpnl" + sfx] = df.c * ((1 - w) - df.p - tf * df.p * (1 - df.p))
    df["mpnl_gross"] = df.c * (w - df.q)
    df["tpnl_gross"] = df.c * ((1 - w) - df.p)
    df["mcost"], df["tcost"] = df.c * df.q, df.c * df.p
    hd = (df.A_ts - df.ts) / 86400
    df["hd"] = hd
    for k, a, d, mx in (("m1", "age1", 1 / 24, 7200), ("m2", "age2", 1, 6 * 3600), ("m3", "age3", 7, 86400)):
        side_mid = np.where(df.taker_yes, 1 - df[k], df[k])     # value of the maker's contract at the later mid
        mk = side_mid - df.q
        mk[(hd < d) | (df[a] > mx)] = np.nan
        df[f"mk_{k}"] = mk
    # taker's contract valued at the pre-trade mid (fresh candle only): the price a taker would pay with no spread
    ok0 = df.age0.le(7200) & df.m0.notna()
    df["p_mid0"] = np.where(ok0, np.where(df.taker_yes, df.m0, 1 - df.m0), np.nan)
    df["hz"] = pd.cut(hd, [-1e9, 1, 7, 30, 91, 1e9], labels=HZ)
    df["qband"] = band_maker(df.q)            # maker's holding band
    df["pband"] = band_maker(df.p)            # taker's holding band
    df["maker_no"] = df.taker_yes            # maker holds NO when the taker bought YES
    df["split"] = np.where(df.ts < SPLIT.timestamp(), "train", "test")
    tm = trades_meta()
    df["trunc_mkt"] = df.ticker.isin(set(tm.ticker[tm.truncated == 1]))
    et = pd.to_datetime(df.ts, unit="s", utc=True).dt.tz_convert("America/New_York")
    df["hour"] = pd.cut(et.dt.hour, [-1, 5, 11, 17, 23], labels=["0-6", "6-12", "12-18", "18-24"])
    df["weekend"] = np.where(et.dt.dayofweek >= 5, "Weekend", "Weekday")
    df["size"] = pd.cut(df.c, [0, 1, 10, 100, 1e12], labels=["1", "2-10", "11-100", ">100"])
    vt = df.groupby("ticker").volume.first().rank(pct=True)
    df["voltercile"] = pd.cut(df.ticker.map(vt), [0, 1 / 3, 2 / 3, 1], labels=["Low", "Mid", "High"])
    return df


def positions(df: pd.DataFrame, fee: str = "") -> pd.DataFrame:
    """Stack maker and taker positions: one row per (trade, role) with the holding band."""
    m = pd.DataFrame({"event_ticker": df.event_ticker.values, "cat": df.cat.values, "split": df.split.values,
                      "band": df.qband.values, "role": "maker", "pnl": df["mpnl" + fee].values, "cost": df.mcost.values,
                      "hz": df.hz.values, "hold_no": df.maker_no.values, "trunc": df.trunc_mkt.values})
    t = pd.DataFrame({"event_ticker": df.event_ticker.values, "cat": df.cat.values, "split": df.split.values,
                      "band": df.pband.values, "role": "taker", "pnl": df["tpnl" + fee].values, "cost": df.tcost.values,
                      "hz": df.hz.values, "hold_no": ~df.maker_no.values, "trunc": df.trunc_mkt.values})
    return pd.concat([m, t], ignore_index=True)


class EB:
    """Event-level sums by (band, role) for fast bootstrap of decompositions."""

    def __init__(self, pos: pd.DataFrame):
        g = pos.groupby(["event_ticker", "band", "role"], observed=True)[["pnl", "cost"]].sum().reset_index()
        self.ev, codes = np.unique(g.event_ticker, return_inverse=True)
        self.nb = len(BANDS)
        bi = g.band.astype(str).map({b: i for i, b in enumerate(BANDS)}).values
        ri = (g.role == "taker").values.astype(int)
        E = len(self.ev)
        self.P = np.zeros((E, self.nb, 2))
        self.C = np.zeros((E, self.nb, 2))
        np.add.at(self.P, (codes, bi, ri), g.pnl.values)
        np.add.at(self.C, (codes, bi, ri), g.cost.values)

    def stats(self, wts=None):
        w = np.ones(len(self.ev)) if wts is None else wts
        P = (self.P * w[:, None, None]).sum(0)
        C = (self.C * w[:, None, None]).sum(0)
        with np.errstate(invalid="ignore", divide="ignore"):
            R = P / C                                   # band x role returns
        Rm, Rt = P[:, 0].sum() / C[:, 0].sum(), P[:, 1].sum() / C[:, 1].sum()
        cm = C[:, 0] / C[:, 0].sum()
        Rt_f = np.nan_to_num(R[:, 1])
        pl = (cm * Rt_f).sum()                          # makers' bands at taker returns
        both = (C[:, 0] > 0) & (C[:, 1] > 0)
        wb = (C.sum(1) * both) / (C.sum(1) * both).sum()
        gap = np.nansum(wb * (R[:, 0] - R[:, 1]))
        return dict(Rm=Rm, Rt=Rt, PL=pl, role=Rm - pl, gap=gap, R=R)

    def boot(self, reps, rng):
        E = len(self.ev)
        out = []
        for _ in range(reps):
            w = np.bincount(rng.integers(0, E, E), minlength=E).astype(float)
            out.append(self.stats(w))
        return out

    def ew(self):
        """Event-weighted: mean over events of each event's band x role return (events with that cell)."""
        with np.errstate(invalid="ignore", divide="ignore"):
            r = self.P / self.C
        return r


def ew_stats(r):
    """r: events x bands x roles returns (nan if empty). Event-weighted band returns and gap."""
    Rb = np.nanmean(r, axis=0)
    both = np.isfinite(r[:, :, 0]) & np.isfinite(r[:, :, 1])
    d = np.where(both, r[:, :, 0] - r[:, :, 1], np.nan)
    nb = both.sum(0)
    gap_b = np.nanmean(d, axis=0)
    wb = nb / nb.sum()
    return Rb, np.nansum(wb * np.nan_to_num(gap_b)), gap_b


def cell_stats(g: pd.DataFrame, rng) -> dict:
    e = g.groupby("event_ticker")[["mpnl", "mcost", "tpnl", "tcost"]].sum()
    lo, hi = ratio_boot(e[["mpnl", "mcost"]].values, rng)
    tlo, thi = ratio_boot(e[["tpnl", "tcost"]].values, rng)
    er = (e.mpnl / e.mcost).values
    k = rng.integers(0, len(er), (REPS, len(er)))
    ewb = er[k].mean(1)
    w = g.c.values
    def mk(col):
        ok = g[col].notna().values
        return np.average(g[col].values[ok], weights=w[ok]) if ok.any() else np.nan
    return dict(trades=len(g), events=len(e), contracts=w.sum(), q=np.average(g.q, weights=w),
                maker=g.mpnl.sum() / g.mcost.sum(), lo=lo, hi=hi,
                maker_ew=er.mean(), ew_lo=np.quantile(ewb, .025), ew_hi=np.quantile(ewb, .975),
                taker=g.tpnl.sum() / g.tcost.sum(), tlo=tlo, thi=thi,
                mk1h=mk("mk_m1"), mk1d=mk("mk_m2"), mk1w=mk("mk_m3"), mk1d_share=g.mk_m2.notna().mean())


def summarize(df, keys, rng, min_ev=10):
    rows = []
    for k, g in df.groupby(keys, observed=True):
        k = k if isinstance(k, tuple) else (k,)
        if g.event_ticker.nunique() < min_ev:
            continue
        rows.append(dict(**dict(zip(keys, map(str, k))), **cell_stats(g, rng)))
    return pd.DataFrame(rows)


def pos_cells(pos, keys, rng, min_ev=10):
    rows = []
    for k, g in pos.groupby(keys, observed=True):
        k = k if isinstance(k, tuple) else (k,)
        if g.event_ticker.nunique() < min_ev:
            continue
        e = g.groupby("event_ticker")[["pnl", "cost"]].sum()
        lo, hi = ratio_boot(e.values, rng)
        er = (e.pnl / e.cost).values
        kk = rng.integers(0, len(er), (REPS, len(er)))
        ewb = er[kk].mean(1)
        rows.append(dict(**dict(zip(keys, map(str, k))), events=len(e), cost=g.cost.sum(),
                         ret=g.pnl.sum() / g.cost.sum(), lo=lo, hi=hi, ew=er.mean(),
                         ew_lo=np.quantile(ewb, .025), ew_hi=np.quantile(ewb, .975)))
    return pd.DataFrame(rows)


def pct(v, lo=None, hi=None, d=1):
    if lo is None:
        return f"{100 * v:+.{d}f}"
    return f"{100 * v:+.{d}f} [{100 * lo:+.{d}f}, {100 * hi:+.{d}f}]"


def main():
    rng = np.random.default_rng(31)
    df = load_pop()
    df.to_parquet(CACHE / "pop.parquet")
    print(f"tape: {len(df):,} trades, {df.c.sum():,.0f} contracts, {df.ticker.nunique():,} markets, "
          f"{df.event_ticker.nunique():,} events")
    nums = {}

    # ---------------- decomposition: holding band x role
    pos = positions(df)
    eb = EB(pos)
    st = eb.stats()
    bs = eb.boot(REPS, rng)
    q = lambda key: np.quantile([b[key] for b in bs], [.025, .975])  # noqa: E731
    Rb = np.array([b["R"] for b in bs])                                  # reps x bands x roles
    gap_b = Rb[:, :, 0] - Rb[:, :, 1]
    r_ev = eb.ew()
    Rb_ew, gap_ew, gapb_ew = ew_stats(r_ev)
    E = r_ev.shape[0]
    ew_bs = [ew_stats(r_ev[rng.integers(0, E, E)]) for _ in range(REPS)]
    Rb_ew_bs = np.array([x[0] for x in ew_bs])
    gapb_ew_bs = np.array([x[2] for x in ew_bs])
    gap_ew_bs = np.array([x[1] for x in ew_bs])
    # maker / taker event-weighted aggregate
    em = pos[pos.role == "maker"].groupby("event_ticker")[["pnl", "cost"]].sum()
    et = pos[pos.role == "taker"].groupby("event_ticker")[["pnl", "cost"]].sum()
    erm, ert = (em.pnl / em.cost).values, (et.pnl / et.cost).values
    kk = rng.integers(0, len(erm), (REPS, len(erm)))
    cb = pos.groupby(["band", "role"], observed=True).cost.sum()
    lines = []
    for i, b in enumerate(BANDS):
        lines.append(
            f"{b} & {cb.get((b, 'maker'), 0) / 1e6:.1f} & {pct(st['R'][i, 0], *np.nanquantile(Rb[:, i, 0], [.025, .975]))} & "
            f"{pct(Rb_ew[i, 0])} & {cb.get((b, 'taker'), 0) / 1e6:.1f} & "
            f"{pct(st['R'][i, 1], *np.nanquantile(Rb[:, i, 1], [.025, .975]))} & {pct(Rb_ew[i, 1])} & "
            f"{pct(st['R'][i, 0] - st['R'][i, 1], *np.nanquantile(gap_b[:, i], [.025, .975]))} & "
            f"{pct(gapb_ew[i], *np.nanquantile(gapb_ew_bs[:, i], [.025, .975]))} \\\\")
    lines.append("\\midrule")
    lines.append(f"All & {pos[pos.role == 'maker'].cost.sum() / 1e6:.1f} & {pct(st['Rm'], *q('Rm'))} & "
                 f"{pct(erm.mean(), *np.quantile(erm[kk].mean(1), [.025, .975]))} & "
                 f"{pos[pos.role == 'taker'].cost.sum() / 1e6:.1f} & {pct(st['Rt'], *q('Rt'))} & "
                 f"{pct(ert.mean())} & {pct(st['gap'], *q('gap'))} & "
                 f"{pct(gap_ew, *np.quantile(gap_ew_bs, [.025, .975]))} \\\\")
    (TAB / "tab_pop_role.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    nums.update(makerAll=pct(st["Rm"]), takerAll=pct(st["Rt"]), makerAllCI=pct(st["Rm"], *q("Rm")),
                makerAllEW=pct(erm.mean(), *np.quantile(erm[kk].mean(1), [.025, .975])),
                takerAllEW=pct(ert.mean()), makerPL=pct(st["PL"], *q("PL")), makerRole=pct(st["role"], *q("role")),
                roleGap=pct(st["gap"], *q("gap")), roleGapEW=pct(gap_ew, *np.quantile(gap_ew_bs, [.025, .975])),
                roleShare=f"{100 * st['role'] / st['Rm']:.0f}" if st["Rm"] > 0 else "--")
    for i, (b, key) in enumerate(zip(BANDS, ["Lt", "Five", "Fifteen", "Thirty", "Fifty", "Seventy", "EightyFive", "NinetyFive"])):
        nums[f"mBand{key}"] = pct(st["R"][i, 0])
        nums[f"tBand{key}"] = pct(st["R"][i, 1])
        nums[f"gBand{key}"] = pct(st["R"][i, 0] - st["R"][i, 1], *np.nanquantile(gap_b[:, i], [.025, .975]))
        nums[f"gEWBand{key}"] = pct(gapb_ew[i], *np.nanquantile(gapb_ew_bs[:, i], [.025, .975]))
        nums[f"mEWBand{key}"] = pct(Rb_ew[i, 0])
        nums[f"tEWBand{key}"] = pct(Rb_ew[i, 1])
        nums[f"tBandCI{key}"] = pct(st["R"][i, 1], *np.nanquantile(Rb[:, i, 1], [.025, .975]))

    # gross of fees (spread capture only) and fee sensitivities
    for fee, key in (("_gross", "Gross"), ("_current", "Current"), ("_nomaker", "NoMaker")):
        e2 = EB(positions(df, fee))
        s2 = e2.stats()
        b2 = e2.boot(200, rng)
        qq = lambda k: np.quantile([b[k] for b in b2], [.025, .975])  # noqa: E731
        nums[f"makerAll{key}"] = pct(s2["Rm"], *qq("Rm"))
        nums[f"roleGap{key}"] = pct(s2["gap"], *qq("gap"))
        nums[f"makerRole{key}"] = pct(s2["role"], *qq("role"))
        sp = positions(df, fee)
        for spl, sk in (("train", "Early"), ("test", "Late")):
            g = sp[(sp.role == "maker") & (sp.split == spl)]
            nums[f"maker{sk}{key}"] = pct(g.pnl.sum() / g.cost.sum())

    # weighted regression: (event, band, role) cells, band fixed effects + maker dummy
    def reg(dfc, weight):
        X = np.column_stack([pd.get_dummies(dfc.band).values.astype(float), (dfc.role == "maker").values.astype(float)])
        w = np.sqrt(weight)
        beta = np.linalg.lstsq(X * w[:, None], dfc.ret.values * w, rcond=None)[0]
        return beta[-1]
    cellsd = pos.groupby(["event_ticker", "band", "role"], observed=True)[["pnl", "cost"]].sum().reset_index()
    cellsd = cellsd[cellsd.cost > 0]
    cellsd["ret"] = cellsd.pnl / cellsd.cost
    evs = cellsd.event_ticker.unique()
    grp = {e: g for e, g in cellsd.groupby("event_ticker")}
    beta_d, beta_e = reg(cellsd, cellsd.cost.values), reg(cellsd, np.ones(len(cellsd)))
    bd, be = [], []
    for _ in range(200):
        smp = pd.concat([grp[e] for e in rng.choice(evs, len(evs))], ignore_index=True)
        bd.append(reg(smp, smp.cost.values))
        be.append(reg(smp, np.ones(len(smp))))
    nums.update(regRoleDollar=pct(beta_d, *np.quantile(bd, [.025, .975])),
                regRoleEqual=pct(beta_e, *np.quantile(be, [.025, .975])))

    # by period
    pp = pos_cells(pos, ["band", "role", "split"], rng)
    pp.to_csv(CACHE / "pop_role_period.csv", index=False)
    PPi = pp.set_index(["band", "role", "split"])
    lines = []
    for b in BANDS:
        cells = []
        for role in ("maker", "taker"):
            for spl in ("train", "test"):
                k = (b, role, spl)
                cells.append(pct(PPi.loc[k].ret, PPi.loc[k].lo, PPi.loc[k].hi) if k in PPi.index else "--")
        lines.append(f"{b} & " + " & ".join(cells) + " \\\\")
    (TAB / "tab_pop_role_period.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for spl, sk in (("train", "Early"), ("test", "Late")):
        sub = pos[pos.split == spl]
        e3 = EB(sub)
        s3 = e3.stats()
        b3 = e3.boot(300, rng)
        q3 = lambda k: np.quantile([b[k] for b in b3], [.025, .975])  # noqa: E731
        nums[f"maker{sk}"] = pct(s3["Rm"], *q3("Rm"))
        nums[f"taker{sk}"] = pct(s3["Rt"], *q3("Rt"))
        nums[f"roleGap{sk}"] = pct(s3["gap"], *q3("gap"))
        nums[f"makerRole{sk}"] = pct(s3["role"], *q3("role"))
        for i, (b, key) in enumerate(zip(BANDS, ["Lt", "Five", "Fifteen", "Thirty", "Fifty", "Seventy", "EightyFive", "NinetyFive"])):
            if (b, "taker", spl) in PPi.index:
                nums[f"t{sk}Band{key}"] = pct(PPi.loc[(b, "taker", spl)].ret)
            if (b, "maker", spl) in PPi.index:
                nums[f"m{sk}Band{key}"] = pct(PPi.loc[(b, "maker", spl)].ret)

    # ---------------- concentration (referee M6)
    mev = df.groupby("event_ticker").agg(pnl=("mpnl", "sum"), cost=("mcost", "sum"), cat=("cat", "first"))
    tot_pnl, tot_cost = mev.pnl.sum(), mev.cost.sum()
    top = mev.sort_values("pnl", ascending=False)
    loo = {k: (tot_pnl - top.pnl.iloc[:k].sum()) / (tot_cost - top.cost.iloc[:k].sum()) for k in (1, 5, 10, 20)}
    absrank = mev.reindex(mev.pnl.abs().sort_values(ascending=False).index)
    loo_abs = {k: (tot_pnl - absrank.pnl.iloc[:k].sum()) / (tot_cost - absrank.cost.iloc[:k].sum()) for k in (10,)}
    loc = {c: (tot_pnl - g.pnl.sum()) / (tot_cost - g.cost.sum()) for c, g in mev.groupby("cat")}
    cost95 = df[df.qband == "95+"].mcost.sum() / df.mcost.sum()
    nums.update(topTenShare=f"{100 * top.pnl.iloc[:10].sum() / tot_pnl:.0f}",
                looOne=pct(loo[1]), looFive=pct(loo[5]), looTen=pct(loo[10]), looTwenty=pct(loo[20]),
                looTenAbs=pct(loo_abs[10]),
                locMin=pct(min(loc.values())), locMax=pct(max(loc.values())),
                locMinCat=CATSHORT[min(loc, key=loc.get)], locMaxCat=CATSHORT[max(loc, key=loc.get)],
                medEventRet=pct(np.median(mev.pnl / mev.cost)),
                shareEventsPos=f"{100 * (mev.pnl > 0).mean():.0f}",
                costShareNinetyFive=f"{100 * cost95:.0f}",
                costShareElecEcon=f"{100 * mev[mev.cat.isin(['Elections', 'Economics'])].cost.sum() / tot_cost:.0f}")

    # ---------------- holders of NO vs YES by horizon and role
    side = pos_cells(pos, ["hold_no", "role", "hz"], rng)
    side.to_csv(CACHE / "pop_side_role.csv", index=False)
    SI = side.set_index(["hold_no", "role", "hz"])
    lines = []
    for hz in HZ:
        cells = []
        for hn in ("True", "False"):
            for role in ("maker", "taker"):
                k = (hn, role, hz)
                cells.append(pct(SI.loc[k].ret, SI.loc[k].lo, SI.loc[k].hi) if k in SI.index else "--")
        lines.append(f"{hz.replace('-', '--')} & " + " & ".join(cells) + " \\\\")
    (TAB / "tab_pop_side.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for hn, hk in (("True", "No"), ("False", "Yes")):
        for role, rk in (("maker", "M"), ("taker", "T")):
            for hz, zk in (("<1d", "Short"), ("3m+", "Long")):
                if (hn, role, hz) in SI.index:
                    r = SI.loc[(hn, role, hz)]
                    nums[f"hold{hk}{rk}{zk}"] = pct(r.ret, r.lo, r.hi)

    # ---------------- truncated-tape robustness for side and horizon tables
    sidet = pos_cells(pos[~pos.trunc], ["hold_no", "role", "hz"], rng)
    ST = sidet.set_index(["hold_no", "role", "hz"])
    hzr = pos_cells(pos[pos.role == "maker"], ["hz"], rng).set_index("hz")
    hzt = pos_cells(pos[(pos.role == "maker") & ~pos.trunc], ["hz"], rng).set_index("hz")
    lines = []
    for hz in HZ:
        cells = [pct(hzr.loc[hz].ret), pct(hzt.loc[hz].ret)]
        for hn in ("True", "False"):
            k = (hn, "maker", hz)
            cells += [pct(SI.loc[k].ret) if k in SI.index else "--", pct(ST.loc[k].ret) if k in ST.index else "--"]
        lines.append(f"{hz.replace('-', '--')} & " + " & ".join(cells) + " \\\\")
    (TAB / "tab_pop_trunc.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    nt = df[~df.trunc_mkt]
    nums["makerNoTrunc"] = pct(nt.mpnl.sum() / nt.mcost.sum())

    # ---------------- maker holding band x horizon (appendix)
    HQ0 = pos_cells(pos[pos.role == "maker"], ["hz", "band"], rng).set_index(["hz", "band"])
    HQT = pos_cells(pos[pos.role == "taker"], ["hz", "band"], rng).set_index(["hz", "band"])
    lines = []
    for hz in HZ:
        cells = []
        for b in BANDS:
            m_ = f"{100 * HQ0.loc[(hz, b)].ret:+.0f}" if (hz, b) in HQ0.index else "--"
            t_ = f"{100 * HQT.loc[(hz, b)].ret:+.0f}" if (hz, b) in HQT.index else "--"
            cells.append(f"{m_} / {t_}")
        lines.append(f"{hz.replace('-', '--')} & " + " & ".join(cells) + " \\\\")
    (TAB / "tab_pop_hz.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ---------------- by category: maker, taker, band-adjusted role gap
    C = summarize(df, ["cat"], rng).set_index("cat")
    lines = []
    gaps = {}
    for c in CATS:
        if c not in C.index:
            continue
        r = C.loc[c]
        e4 = EB(pos[pos.cat == c])
        s4 = e4.stats()
        b4 = e4.boot(200, rng)
        lo4, hi4 = np.quantile([b["gap"] for b in b4], [.025, .975])
        gaps[c] = (s4["gap"], lo4, hi4)
        lines.append(f"{CATSHORT[c]} & {r.contracts / 1e6:.1f} & {int(r.events):,} & {100 * r.q:.0f} & "
                     f"{pct(r.maker, r.lo, r.hi)} & {pct(r.maker_ew)} & {pct(r.taker)} & "
                     f"{pct(s4['gap'], lo4, hi4)} & {100 * r.mk1d:+.1f} \\\\")
    (TAB / "tab_pop_cat.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    C.to_csv(CACHE / "pop_cat.csv")
    nums.update(nCat=str(len(C)), nCatPos=str(int((C.maker > 0).sum())), nCatPosSig=str(int((C.lo > 0).sum())),
                nCatGapPos=str(int(sum(v[0] > 0 for v in gaps.values()))),
                nCatGapSig=str(int(sum(v[1] > 0 for v in gaps.values()))),
                nCatGapNeg=str(int(sum(v[2] < 0 for v in gaps.values()))),
                mkMentions=f"{100 * C.loc['Mentions'].mk1d:+.1f}", mkCommodities=f"{100 * C.loc['Commodities'].mk1d:+.1f}",
                mkShare=f"{100 * C.mk1d_share.mean():.0f}")

    # ---------------- taker reconciliation: actual takers vs the stylised buy-at-the-ask strategy
    tk = df[df.p_mid0.notna()]
    rows = []
    for b in BANDS:
        g = tk[tk.pband == b]
        if g.event_ticker.nunique() < 10:
            continue
        w_ = (1 - g.mwin).astype(float)
        cost_mid = (g.c * g.p_mid0).sum()
        r_mid = (g.c * (w_ - g.p_mid0)).sum() / cost_mid
        r_act = g.tpnl.sum() / g.tcost.sum()
        half = np.average(g.p - g.p_mid0, weights=g.c)
        rows.append(dict(band=b, events=g.event_ticker.nunique(), cost=g.tcost.sum(), r_act=r_act, r_mid=r_mid,
                         half=half, near=np.average(g.hd < 1, weights=g.c),
                         med_hd=float(np.median(np.repeat(g.hd.values, 1)))))
    tr = pd.DataFrame(rows)
    tr.to_csv(CACHE / "pop_taker_rec.csv", index=False)
    lines = []
    for r in tr.itertuples():
        lines.append(f"{r.band} & {r.events:,} & {pct(r.r_act)} & {pct(r.r_mid)} & {100 * r.half:+.1f} & "
                     f"{100 * r.near:.0f} & {r.med_hd:.1f} \\\\")
    (TAB / "tab_pop_takerrec.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    nums.update(nTakerMid=f"{100 * len(tk) / len(df):.0f}",
                halfFav=f"{100 * np.average(tk[tk.p >= 0.5].p - tk[tk.p >= 0.5].p_mid0, weights=tk[tk.p >= 0.5].c):.1f}",
                nearShare=f"{100 * np.average(df.hd < 1, weights=df.c):.0f}")
    TR = tr.set_index("band")
    for b, key in (("70-85", "Seventy"), ("85-95", "EightyFive")):
        if b in TR.index:
            nums[f"recMid{key}"] = pct(TR.loc[b].r_mid)
            nums[f"recHalf{key}"] = f"{100 * TR.loc[b].half:.1f}"
            nums[f"recNear{key}"] = f"{100 * TR.loc[b].near:.0f}"

    # ---------------- pre-registered Test-4 cells (appendix): size, hour, weekend, volume tercile
    lines = []
    for key, lab in (("size", "Trade size (contracts)"), ("hour", "Hour of day (ET)"), ("weekend", "Day"),
                     ("voltercile", "Market volume tercile")):
        t4 = summarize(df, [key], rng)
        lines.append(f"\\multicolumn{{5}}{{l}}{{\\emph{{{lab}}}}} \\\\")
        for r in t4.itertuples():
            lines.append(f"\\quad {r[1]} & {r.contracts / 1e6:.1f} & {r.events:,} & {pct(r.maker, r.lo, r.hi)} & "
                         f"{pct(r.taker, r.tlo, r.thi)} \\\\")
    (TAB / "tab_pop_cells.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ---------------- short-dated sports reported separately (referee M5)
    ds = load_pop(include_short_sports=True)
    ds = ds[ds.cat == SHORT_SPORTS]
    pre = ds.series.str.contains("PREPACK")
    sev = ds.groupby("event_ticker").mpnl.sum().sort_values(ascending=False)
    nums.update(ssMaker=pct(ds.mpnl.sum() / ds.mcost.sum()), ssTaker=pct(ds.tpnl.sum() / ds.tcost.sum()),
                ssContracts=f"{ds.c.sum() / 1e6:.0f}", ssEvents=f"{ds.event_ticker.nunique():,}",
                ssPrePackPnl=f"{100 * ds[pre].mpnl.sum() / ds.mpnl.sum():.0f}",
                ssPrePackMaker=pct(ds[pre].mpnl.sum() / ds[pre].mcost.sum()),
                ssPnlVsMain=f"{100 * ds.mpnl.sum() / (ds.mpnl.sum() + df.mpnl.sum()):.0f}")
    nums.update(nTapeTrades=f"{len(df) / 1e6:.2f}", nTapeContracts=f"{df.c.sum() / 1e6:.0f}",
                nTapeMarkets=f"{df.ticker.nunique():,}", nTapeEvents=f"{df.event_ticker.nunique():,}")
    save_numbers(nums, "pop")

    # ---------------- Figure: holding band x role
    import matplotlib.pyplot as plt
    style()
    fig, ax = plt.subplots(1, 2, figsize=(6.5, 2.6), sharey=False)
    x = np.arange(len(BANDS))
    for j, (role, lab, col, mk) in enumerate((("maker", "Maker holds", PALETTE[0], "o"), ("taker", "Taker holds", PALETTE[1], "s"))):
        v = st["R"][:, j]
        lo, hi = np.nanquantile(Rb[:, :, j], .025, axis=0), np.nanquantile(Rb[:, :, j], .975, axis=0)
        ax[0].errorbar(x + (j - 0.5) * 0.18, 100 * v, yerr=[100 * (v - lo), 100 * (hi - v)], fmt=mk + "-", color=col,
                       mfc="white" if role == "taker" else col, label=lab, elinewidth=0.6, lw=0.9)
        v = Rb_ew[:, j]
        lo, hi = np.nanquantile(Rb_ew_bs[:, :, j], .025, axis=0), np.nanquantile(Rb_ew_bs[:, :, j], .975, axis=0)
        ax[1].errorbar(x + (j - 0.5) * 0.18, 100 * v, yerr=[100 * (v - lo), 100 * (hi - v)], fmt=mk + "-", color=col,
                       mfc="white" if role == "taker" else col, label=lab, elinewidth=0.6, lw=0.9)
    for a_, t_ in ((ax[0], "(a) Contract-weighted"), (ax[1], "(b) Event-weighted")):
        a_.axhline(0, color="0.5", lw=0.5, ls=":")
        a_.set_xticks(x, [b.replace("-", "–") for b in BANDS], rotation=40)
        a_.set_xlabel("Price of the contract held (cents)")
        a_.set_title(t_, loc="left")
        a_.set_ylim(-100, 60)
    ax[0].set_ylabel("Return per dollar to settlement (%)")
    ax[0].legend(loc="lower right")
    fig.tight_layout()
    savefig(fig, "fig_pop_band_hz")
    print(pd.DataFrame(st["R"], index=BANDS, columns=["maker", "taker"]).round(3))
    print(tr.round(3).to_string())
    print(nums)


if __name__ == "__main__":
    main()
