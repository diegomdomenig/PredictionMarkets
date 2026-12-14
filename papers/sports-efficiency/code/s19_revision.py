"""Checks added in response to the referee report (light; reads work/ files written by earlier steps).

  1. Favourite premium: dollar- versus game-weighted decomposition, concentration of notional across games,
     leave-top-k-out, gross return by game-volume quintile, 5c buckets and band-edge sensitivity
     -> tables/tab_fav_weighting.tex, tables/tab_decomp_full.tex, work/rev_*.csv
  2. Popular-team residuals: game-clustered difference, per-game volume ranking, 2025 pattern, underdogs and a
     control for team strength -> tables/tab_popular.tex, work/rev_popular.csv
  3. Clocks: scheduled end versus start and versus the last play; share of close-clock snapshots after the last
     play -> work/rev_clock.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import s11_calibration as s11
import s12_decomp_results as s12
from common import SOCCER, TABLES, WORK, boot_mean, boot_ratio, markets

TERMS = ["spread", "drift", "resid", "fee", "total"]
LAB = {"spread": "Half-spread", "drift": "Drift", "resid": "Residual", "fee": "Fee", "total": "Net", "gross": "Gross"}
PER = {"train": "2025", "test": "2026"}


def per_game(d: pd.DataFrame) -> pd.DataFrame:
    ev = d.groupby("event_ticker")[TERMS + ["cost_ok"]].sum()
    ev = ev[ev.cost_ok > 0]
    ev["gross"] = ev.total - ev.fee
    return ev


def both_weights(ev: pd.DataFrame, comps=("spread", "drift", "resid", "fee", "total", "gross"), n=1000) -> dict:
    r = dict(games=len(ev), usd=ev.cost_ok.sum())
    for c in comps:
        r[c], r[c + "_lo"], r[c + "_hi"] = boot_ratio(ev[c].values, ev.cost_ok.values, n=n, seed=11)
        x = (ev[c] / ev.cost_ok).values
        r["ew_" + c], r["ew_" + c + "_lo"], r["ew_" + c + "_hi"] = boot_mean(x, n=n, seed=11)
    return r


def concentration(w: np.ndarray) -> dict:
    w = np.sort(np.asarray(w, float))[::-1]
    s = w.sum()
    k1, k5 = max(1, int(round(0.01 * len(w)))), max(1, int(round(0.05 * len(w))))
    return dict(top1=w[:k1].sum() / s, top5=w[:k5].sum() / s, neff=s ** 2 / (w ** 2).sum())


def favourite(d: pd.DataFrame):
    rows, conc, trim, quint, sens, b5rows = [], [], [], [], [], []
    for band in ("20-50c", "50-80c"):
        for sp in ("train", "test"):
            ev = per_game(d[(d.band == band) & (d.split == sp)])
            rows.append(dict(band=band, split=sp, **both_weights(ev)))
            conc.append(dict(band=band, split=sp, games=len(ev), **concentration(ev.cost_ok.values)))
            order = ev.cost_ok.sort_values(ascending=False).index
            for frac in (0.0, 0.01, 0.05):
                k = int(round(frac * len(ev)))
                e = ev.drop(order[:k])
                r = dict(band=band, split=sp, drop=frac, games=len(e))
                for c in ("total", "gross", "resid"):
                    r[c], r[c + "_lo"], r[c + "_hi"] = boot_ratio(e[c].values, e.cost_ok.values, seed=11)
                trim.append(r)
    # game-volume quintiles: total pre-game notional of the game (all bands), favourite band 50-80c
    for sp in ("train", "test"):
        allv = d[d.split == sp].groupby("event_ticker").cost_ok.sum()
        q = pd.qcut(allv.rank(method="first"), 5, labels=[1, 2, 3, 4, 5])
        ev = per_game(d[(d.band == "50-80c") & (d.split == sp)])
        ev["q"] = q.reindex(ev.index).astype(int)
        for qq, g in ev.groupby("q"):
            r = dict(split=sp, q=qq, games=len(g), usd=g.cost_ok.sum())
            for c in ("gross", "resid", "total"):
                r[c], r[c + "_lo"], r[c + "_hi"] = boot_ratio(g[c].values, g.cost_ok.values, seed=11)
            quint.append(r)
        # Q5 - Q1 difference in gross return, resampling games within each quintile
        rng = np.random.default_rng(5)
        a, b = ev[ev.q == 5], ev[ev.q == 1]
        bs = []
        for _ in range(1000):
            ia, ib = rng.integers(0, len(a), len(a)), rng.integers(0, len(b), len(b))
            bs.append(a.gross.values[ia].sum() / a.cost_ok.values[ia].sum() - b.gross.values[ib].sum() / b.cost_ok.values[ib].sum())
        est = a.gross.sum() / a.cost_ok.sum() - b.gross.sum() / b.cost_ok.sum()
        quint.append(dict(split=sp, q="Q5-Q1", gross=est, gross_lo=np.percentile(bs, 2.5), gross_hi=np.percentile(bs, 97.5)))
    # band-edge sensitivity and 5c buckets
    for lab, lo, hi in (("50-80c", 10, 15), ("50-65c", 10, 12), ("55-70c", 11, 13), ("65-80c", 13, 15), ("55-80c", 11, 15)):
        for sp in ("train", "test"):
            ev = per_game(d[(d.b5 >= lo) & (d.b5 <= hi) & (d.split == sp)])
            sens.append(dict(cut=lab, split=sp, **both_weights(ev, comps=("resid", "total"), n=500)))
    for b in range(6, 17):
        for sp in ("train", "test"):
            ev = per_game(d[(d.b5 == b) & (d.split == sp)])
            r = dict(b5=b, split=sp, games=len(ev), usd=ev.cost_ok.sum())
            for c in ("total", "gross", "resid"):
                r[c], r[c + "_lo"], r[c + "_hi"] = boot_ratio(ev[c].values, ev.cost_ok.values, n=500, seed=11)
            b5rows.append(r)
    out = {k: pd.DataFrame(v) for k, v in
           dict(weights=rows, conc=conc, trim=trim, quint=quint, sens=sens, b5=b5rows).items()}
    for k, v in out.items():
        v.to_csv(WORK / f"rev_fav_{k}.csv", index=False)
        print(k, "\n", v.to_string(), flush=True)
    return out


def ci(r, c, nd=1, pre=""):
    return f"{100 * r[pre + c]:+.{nd}f} [{100 * r[pre + c + '_lo']:+.{nd}f}, {100 * r[pre + c + '_hi']:+.{nd}f}]"


def write_fav_tex(o):
    w, conc, trim, quint = o["weights"], o["conc"], o["trim"], o["quint"]
    L = [r"\begin{tabular}{l l r r}", r"\toprule",
         r" & & \multicolumn{1}{c}{2025} & \multicolumn{1}{c}{2026} \\", r"\midrule",
         r"\multicolumn{4}{l}{\emph{(a) Concentration of pre-game taker notional across games, 50-80\textcent{} band}} \\"]
    c = conc[conc.band == "50-80c"].set_index("split")
    L.append(f"Games & & {c.loc['train', 'games']:,} & {c.loc['test', 'games']:,} \\\\")
    L.append(f"Share of notional in top 1\\% of games & & {100 * c.loc['train', 'top1']:.0f}\\% & {100 * c.loc['test', 'top1']:.0f}\\% \\\\")
    L.append(f"Share of notional in top 5\\% of games & & {100 * c.loc['train', 'top5']:.0f}\\% & {100 * c.loc['test', 'top5']:.0f}\\% \\\\")
    L.append(f"Effective number of games & & {c.loc['train', 'neff']:,.0f} & {c.loc['test', 'neff']:,.0f} \\\\")
    for band, title in (("50-80c", "(b) Favourites, 50-80\\textcent"), ("20-50c", "(c) Underdogs, 20-50\\textcent")):
        L += [r"\midrule", f"\\multicolumn{{4}}{{l}}{{\\emph{{{title}: return per dollar, \\%}}}} \\\\"]
        x = w[w.band == band].set_index("split")
        for comp in ("total", "gross", "resid"):
            for pre, wl in (("", "dollar-weighted"), ("ew_", "game-weighted")):
                L.append(f"{LAB[comp]} & {wl} & {ci(x.loc['train'], comp, pre=pre)} & {ci(x.loc['test'], comp, pre=pre)} \\\\")
        t = trim[trim.band == band]
        for frac, fl in ((0.01, "1\\%"), (0.05, "5\\%")):
            y = t[t["drop"] == frac].set_index("split")
            L.append(f"Residual & dollar, top {fl} of games dropped & {ci(y.loc['train'], 'resid')} & {ci(y.loc['test'], 'resid')} \\\\")
    L += [r"\midrule", r"\multicolumn{4}{l}{\emph{(d) Favourites, 50-80\textcent: gross return by quintile of the game's pre-game notional, \%}} \\"]
    q = quint.copy()
    for qq, ql in ((1, "Quintile 1 (smallest games)"), (3, "Quintile 3"), (5, "Quintile 5 (largest games)"), ("Q5-Q1", "Quintile 5 $-$ quintile 1")):
        a = q[(q.q.astype(str) == str(qq)) & (q.split == "train")].iloc[0]
        b = q[(q.q.astype(str) == str(qq)) & (q.split == "test")].iloc[0]
        L.append(f"{ql} & & {ci(a, 'gross')} & {ci(b, 'gross')} \\\\")
    L += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_fav_weighting.tex").write_text("\n".join(L) + "\n")


def write_decomp_full(d: pd.DataFrame):
    """Appendix: every term of the decomposition with a CI, dollar- and game-weighted, all four bands."""
    L = [r"\begin{tabular}{l l l r r r r r}", r"\toprule",
         r"Band & Period & Weight & \multicolumn{1}{c}{Half-spread} & \multicolumn{1}{c}{Drift} & "
         r"\multicolumn{1}{c}{Residual} & \multicolumn{1}{c}{Fee} & \multicolumn{1}{c}{Net} \\", r"\midrule"]
    rows = []
    for band in ("01-20c", "20-50c", "50-80c", "80-99c"):
        for sp in ("train", "test"):
            ev = per_game(d[(d.band == band) & (d.split == sp)])
            r = both_weights(ev, comps=TERMS, n=500)
            r.update(band=band, split=sp)
            rows.append(r)
            for pre, wl in (("", "Dollar"), ("ew_", "Game")):
                est = " & ".join(f"{100 * r[pre + c]:+.2f}" for c in TERMS)
                cis = " & ".join(f"\\scriptsize[{100 * r[pre + c + '_lo']:+.1f}, {100 * r[pre + c + '_hi']:+.1f}]" for c in TERMS)
                lead = f"{band.replace('c', chr(92) + 'textcent')} & {PER[sp]}" if pre == "" else " & "
                L.append(f"{lead} & {wl} & {est} \\\\")
                L.append(f" & & & {cis} \\\\")
        L.append(r"\addlinespace")
    L[-1:] = [r"\bottomrule", r"\end{tabular}"]
    pd.DataFrame(rows).to_csv(WORK / "rev_decomp_full.csv", index=False)
    (TABLES / "tab_decomp_full.tex").write_text("\n".join(L) + "\n")


# ---------------------------------------------------------------------------------------------------------
def popular():
    s = s11.load()
    c = s[(s.h == 0) & s.side.isin(["home", "away"]) & (s.sport == "us")].copy()
    c["r"] = c.win - c.mid
    m = markets()
    vol = pd.read_parquet(WORK / "team_volume_train.parquet").merge(m[["ticker", "series", "yes_sub_title"]], on="ticker")
    tv = vol.groupby(["series", "yes_sub_title"]).agg(contracts=("contracts", "sum"), games=("ticker", "nunique")).reset_index()
    tv["per_game"] = tv.contracts / tv.games
    tv["pct_tot"] = tv.groupby("series").contracts.rank(pct=True, ascending=False)
    tv["pct_pg"] = tv.groupby("series").per_game.rank(pct=True, ascending=False)
    key = list(zip(c.series, c.yes_sub_title))
    pop_tot = set(map(tuple, tv[tv.pct_tot <= 0.2][["series", "yes_sub_title"]].values))
    pop_pg = set(map(tuple, tv[tv.pct_pg <= 0.2][["series", "yes_sub_title"]].values))
    c["pop_tot"] = [k in pop_tot for k in key]
    c["pop_pg"] = [k in pop_pg for k in key]
    # team strength: 2025 (train) win rate of the team in its own markets
    tm = m[(m.split == "train") & m.side.isin(["home", "away"])]
    wr = tm.groupby(["series", "yes_sub_title"]).yes_won.mean().rename("wr")
    c = c.merge(wr, left_on=["series", "yes_sub_title"], right_index=True, how="left")
    c["fav"] = c.mid >= 0.5
    rows = []

    def diff(g, col, label, side, split):
        """Mean residual of popular minus other markets; bootstrap over games."""
        games, idx = np.unique(g.event_ticker.values.astype(str), return_inverse=True)
        r, p = g.r.values, g[col].values.astype(bool)
        G = len(games)
        rp = np.bincount(idx, weights=r * p, minlength=G)
        np_ = np.bincount(idx, weights=p.astype(float), minlength=G)
        ro = np.bincount(idx, weights=r * ~p, minlength=G)
        no = np.bincount(idx, weights=(~p).astype(float), minlength=G)
        rng = np.random.default_rng(3)
        bs = np.empty(1000)
        for i in range(1000):
            j = rng.integers(0, G, G)
            bs[i] = rp[j].sum() / np_[j].sum() - ro[j].sum() / no[j].sum()
        rows.append(dict(ranking=label, side=side, split=split, n_pop=int(p.sum()), n_other=int((~p).sum()),
                         pop=rp.sum() / np_.sum(), other=ro.sum() / no.sum(), diff=rp.sum() / np_.sum() - ro.sum() / no.sum(),
                         lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5)))

    for col, label in (("pop_tot", "total volume"), ("pop_pg", "volume per game")):
        for split in ("test", "train"):
            for side, f in (("fav", True), ("dog", False)):
                diff(c[(c.split == split) & (c.fav == f)], col, label, side, split)
    t = pd.DataFrame(rows)
    # strength control: residual ~ popular + 2025 win rate + mid, favourites, 2026; bootstrap over games
    g = c[(c.split == "test") & c.fav & c.wr.notna()]
    X = np.column_stack([np.ones(len(g)), g.pop_tot.astype(float), g.wr.values, g.mid.values])
    y = g.r.values
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    games, idx = np.unique(g.event_ticker.values.astype(str), return_inverse=True)
    members = pd.Series(np.arange(len(g))).groupby(idx).apply(np.array).values
    rng = np.random.default_rng(4)
    bs = []
    for _ in range(500):
        j = np.concatenate([members[k] for k in rng.integers(0, len(games), len(games))])
        bs.append(np.linalg.lstsq(X[j], y[j], rcond=None)[0][1])
    ctrl = dict(ranking="total volume, controlling for 2025 win rate and mid", side="fav", split="test",
                n_pop=int(g.pop_tot.sum()), n_other=int((~g.pop_tot).sum()), diff=beta[1],
                lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5))
    t = pd.concat([t, pd.DataFrame([ctrl])], ignore_index=True)
    t.to_csv(WORK / "rev_popular.csv", index=False)
    print(t.to_string(), flush=True)
    L = [r"\begin{tabular}{l l r r r r}", r"\toprule",
         r"Popularity ranking (2025 volume) & Period & \multicolumn{1}{c}{Markets} & \multicolumn{1}{c}{Popular} & "
         r"\multicolumn{1}{c}{Other} & \multicolumn{1}{c}{Difference [95\% CI]} \\", r"\midrule"]
    for side, title in (("fav", "Favourites (closing mid $\\geq$ 50\\textcent)"), ("dog", "Underdogs (closing mid $<$ 50\\textcent)")):
        L.append(f"\\multicolumn{{6}}{{l}}{{\\emph{{{title}: outcome $-$ mid, \\textcent}}}} \\\\")
        for _, r in t[(t.side == side) & t["pop"].notna()].iterrows():
            L.append(f"{r.ranking.capitalize()} & {PER[r.split]} & {r.n_pop:,}/{r.n_other:,} & {100 * r['pop']:+.2f} & "
                     f"{100 * r.other:+.2f} & {100 * r['diff']:+.2f} [{100 * r.lo:+.2f}, {100 * r.hi:+.2f}] \\\\")
        if side == "fav":
            L.append(f"Total volume, regression with 2025 win rate and mid & 2026 & {ctrl['n_pop']:,}/{ctrl['n_other']:,} & & & "
                     f"{100 * ctrl['diff']:+.2f} [{100 * ctrl['lo']:+.2f}, {100 * ctrl['hi']:+.2f}] \\\\")
            L.append(r"\midrule")
    L += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "tab_popular.tex").write_text("\n".join(L) + "\n")


# ---------------------------------------------------------------------------------------------------------
def clocks():
    m = markets()
    q = pd.read_parquet(WORK / "inplay_snap.parquet")
    ge = pd.read_parquet(WORK / "game_end.parquet")[["espn_id", "last_play"]].rename(columns={"last_play": "lp"})
    mm = m.merge(ge, on="espn_id", how="left")
    mm["sport"] = np.where(mm.series.isin(SOCCER), "soccer", "us")
    sch = q[(q.clock == "sched") & (q.k == 2)][["ticker", "t"]].assign(exp_ts=lambda x: x.t + 120)
    a = mm.merge(sch[["ticker", "exp_ts"]], on="ticker", how="left")
    a["exp_minus_start_h"] = (a.exp_ts - a.start_ts) / 3600
    a["end_minus_exp_min"] = (a.lp - a.exp_ts) / 60
    rows = []
    for sp, g in a.groupby("sport"):
        h = g.exp_minus_start_h.dropna()
        rows.append(dict(sport=sp, what="markets with exp = start + 3h (+-1 min)", value=float((h.sub(3).abs() <= 1 / 60).mean()), n=len(h)))
        e = g.end_minus_exp_min.dropna()
        rows.append(dict(sport=sp, what="median last play minus scheduled end, min", value=float(e.median()), n=len(e)))
        rows.append(dict(sport=sp, what="share of games over >10 min before scheduled end", value=float((e < -10).mean()), n=len(e)))
    for clock in ("close", "sched"):
        for k in (2, 5, 10, 30):
            x = q[(q.clock == clock) & (q.k == k) & q.two_sided].merge(mm[["ticker", "lp", "sport"]], on="ticker")
            x = x[x.lp.notna()]
            for sp, g in x.groupby("sport"):
                rows.append(dict(sport=sp, what=f"{clock} k={k}: two-sided snapshots after last play", value=float((g.t > g.lp).mean()), n=len(g)))
                share = len(g) / max(1, len(q[(q.clock == clock) & (q.k == k)].merge(mm[["ticker", "sport"]], on="ticker").query("sport == @sp")))
                rows.append(dict(sport=sp, what=f"{clock} k={k}: share of markets two-sided", value=share, n=len(g)))
    t = pd.DataFrame(rows)
    t.to_csv(WORK / "rev_clock.csv", index=False)
    print(t.to_string(), flush=True)


def main():
    d = s12.load()
    o = favourite(d)
    write_fav_tex(o)
    write_decomp_full(d)
    popular()
    clocks()


if __name__ == "__main__":
    main()
