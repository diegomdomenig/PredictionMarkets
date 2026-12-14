"""Mention markets pilot: mechanical base rates from earlier transcripts vs the Kalshi price.

Rules fixed in reports/Mentions log.md before prices were downloaded:
  comparable set = same speaker + format, dated strictly before the event day, most recent 20 with >= 300 words
                   from the speaker (all agent-collected files for earnings calls / Sanders)
  R1 = (k + 1) / (n + 2), k = documents meeting the strike condition, n = documents
  R2 = P(Poisson(lambda * W) >= N), lambda = occurrences per speaker word, W = median speaker words per document
  market = Kalshi mid at scheduled start - 30 min (1-min candles, quote <= 6 h old, two-sided)

    .venv/Scripts/python papers/public-settlement/code/mentions_pilot.py   (copy of models/mentions/run.py; output -> out/)
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import poisson

ROOT = Path(__file__).resolve().parents[3]
OUTP = Path(__file__).resolve().parents[1] / "out"
DATA = ROOT / "data"
FB = DATA / "mentions" / "factbase"
EVDIR = DATA / "mentions" / "events"
KM = DATA / "kalshi" / "mentions"
N_DOCS, MIN_WORDS = 20, 300

# event -> (source, comparable-set selector, speaker, scheduled start ET)
EVENTS = {
    "KXTRUMPMENTION-26JUL16": ("fb", "speech", "Donald Trump", "2026-07-16 21:00"),
    "KXTRUMPMENTION-26JUL27": ("fb", "speech", "Donald Trump", "2026-07-27 14:50"),
    "KXTRUMPMENTION-26AUG14": ("fb", "speech", "Donald Trump", "2026-08-14 15:00"),
    "KXTRUMPMENTION-26OCT09": ("fb", "rally", "Donald Trump", "2026-10-09 19:30"),
    "KXTRUMPMENTION-26OCT27": ("fb", "rally", "Donald Trump", "2026-10-27 19:00"),
    "KXTRUMPMENTION-26NOV08": ("fb", "interview", "Donald Trump", "2026-11-08 19:00"),
    "KXSECPRESSMENTION-26JUL17": ("fb", "leavitt", "Karoline Leavitt", "2026-07-16 13:00"),
    "KXEARNINGSMENTIONTSLA-26JUL22": ("agent", None, None, None),
    "KXEARNINGSMENTIONNVDA-26NOV18": ("agent", None, None, None),
    "KXBERNIEMENTION-26JUL18": ("agent", None, None, None),
}
EVENT_DAY = {"KXTRUMPMENTION-26JUL16": "2026-07-16", "KXTRUMPMENTION-26JUL27": "2026-07-27",
             "KXTRUMPMENTION-26AUG14": "2026-08-14", "KXTRUMPMENTION-26OCT09": "2026-10-09",
             "KXTRUMPMENTION-26OCT27": "2026-10-27", "KXTRUMPMENTION-26NOV08": "2026-11-08",
             "KXSECPRESSMENTION-26JUL17": "2026-07-16"}


# ---------- matching ----------
def norm(text: str) -> str:
    text = text.replace("’", "'").replace("‘", "'").replace("‐", "-").replace("‑", "-")
    return re.sub(r"\bA\.I\.", "AI", text)


def term_regex(term: str) -> re.Pattern:
    toks = [t for t in re.split(r"[\s\-]+", term.strip()) if t]
    last = toks[-1]
    if last[-1:].lower() == "y" and len(last) > 2:
        lastp = re.escape(last[:-1]) + r"(?:y|ies)"
    else:
        lastp = re.escape(last) + r"(?:s|es)?"
    body = r"[\s\-]+".join([re.escape(t) for t in toks[:-1]] + [lastp + r"(?:'s|')?"])
    acronym = len(toks) == 1 and last.isupper() and len(last) <= 5
    return re.compile(r"(?<![\w])" + body + r"(?![\w])", 0 if acronym else re.IGNORECASE)


def parse_strike(s: str):
    m = re.search(r"\((\d+)\+\s*times?\)", s)
    need = int(m.group(1)) if m else 1
    s = re.sub(r"\(.*?\)", "", s).strip()
    return [term_regex(t) for t in s.split("/") if t.strip()], need


def count(pats, text: str) -> int:
    return sum(len(p.findall(text)) for p in pats)


# ---------- documents ----------
def fb_docs(selector: str, speaker: str, before: str) -> list[tuple[str, str]]:
    idx = pd.read_parquet(FB / "index_trump.parquet")
    idx = idx[(idx.date < before) & (idx.media_type != "Text")]
    title = idx.record_title.fillna("")
    sel = {"rally": (idx.record_type == "Speech") & title.str.contains("Rally"),
           "speech": (idx.record_type == "Speech") & ~title.str.contains("Rally"),
           "interview": idx.record_type == "Interview",
           "leavitt": (idx.record_type == "Press Briefing") & title.str.contains("Leavitt")}[selector]
    out = []
    for r in idx[sel].sort_values("date", ascending=False).itertuples():
        f = FB / "docs" / f"{r.document_id}.parquet"
        if not f.exists():
            continue
        d = pd.read_parquet(f)
        text = " ".join(d.loc[d.speaker == speaker, "text"])
        if len(text.split()) >= MIN_WORDS:
            out.append((r.date, norm(text)))
        if len(out) == N_DOCS:
            break
    return out


def agent_docs(event: str) -> list[tuple[str, str]]:
    out = []
    for f in sorted((EVDIR / event / "prior").glob("*.txt")):
        raw = f.read_text(encoding="utf-8")
        head, _, body = raw.partition("\n---")
        date = re.search(r"date:\s*(\d{4}-\d{2}-\d{2})", head).group(1)
        keep = []
        for para in body.split("\n"):
            m = re.match(r"\s*([^:\[\n]{1,80}?)\s*(?:\[(\w+)\])?\s*:\s(.*)", para)
            if not m:
                continue
            name, role, txt = m.group(1), (m.group(2) or "").lower(), m.group(3)
            if "EARNINGS" in event:
                ok = role in ("company", "operator")
            else:
                ok = "sanders" in name.lower() or name.lower().strip() == "bernie"
            if ok:
                keep.append(txt)
        text = " ".join(keep)
        if len(text.split()) >= MIN_WORDS:
            out.append((date, norm(text)))
    return out


# ---------- prices ----------
def market_quotes(event: str, t_ref: int) -> pd.DataFrame:
    c = pd.read_parquet(KM / "candles" / f"{event}.parquet")
    c = c[(c.ts <= t_ref) & (c.bid_c > 0) & (c.ask_c < 10000) & (c.ask_c > c.bid_c)]
    q = c.sort_values("ts").groupby("ticker").tail(1)
    q = q[t_ref - q.ts <= 6 * 3600]
    return pd.DataFrame({"ticker": q.ticker, "bid": q.bid_c / 1e4, "ask": q.ask_c / 1e4, "age_min": (t_ref - q.ts) / 60})


def main():
    m = pd.read_parquet(KM / "markets.parquet")
    rows = []
    for ev, (src, sel, spk, start) in EVENTS.items():
        meta = {}
        if src == "agent":
            import json
            meta = json.loads((EVDIR / ev / "meta.json").read_text(encoding="utf-8"))
            start = meta["scheduled_start_et"]
        day = EVENT_DAY.get(ev) or start[:10]
        docs = fb_docs(sel, spk, day) if src == "fb" else [d for d in agent_docs(ev) if d[0] < day]
        n = len(docs)
        words = np.array([len(t.split()) for _, t in docs])
        t_ref = int(pd.Timestamp(start, tz="America/New_York").timestamp()) - 30 * 60
        q = market_quotes(ev, t_ref)
        mk = m[(m.event_ticker == ev) & ~m.yes_sub_title.str.contains("does not qualify", case=False)]
        for r in mk.itertuples():
            pats, need = parse_strike(r.yes_sub_title)
            cnt = np.array([count(pats, t) for _, t in docs])
            k = int((cnt >= need).sum())
            lam = cnt.sum() / max(words.sum(), 1)
            rows.append(dict(event=ev, ticker=r.ticker, strike=r.yes_sub_title, need=need, n=n, k=k,
                             recent5=int((cnt[:5] >= need).sum()) if src == "fb" else np.nan,
                             p_r1=(k + 1) / (n + 2), p_r2=float(poisson.sf(need - 1, lam * np.median(words))) if n else np.nan,
                             outcome=int(r.result == "yes"), volume=r.volume))
        print(f"{ev}: {n} prior docs ({docs[-1][0] if docs else '-'} .. {docs[0][0] if docs else '-'}), "
              f"median words {np.median(words) if n else 0:.0f}, start {start} ET, quotes {len(q)}/{len(mk)}", flush=True)
        rows_ev = pd.DataFrame([x for x in rows if x["event"] == ev])
        rows = [x for x in rows if x["event"] != ev] + rows_ev.merge(q, on="ticker", how="left").to_dict("records")
    df = pd.DataFrame(rows)
    df["mid"] = (df.bid + df.ask) / 2
    df.to_parquet(OUTP / "mentions_pilot.parquet")
    evaluate(df)


# ---------- evaluation ----------
def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(p, 0.01, 0.99)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def fee(p):
    return 0.07 * p * (1 - p)


def trades(d: pd.DataFrame, col: str, e: float) -> pd.DataFrame:
    p = d[col]
    by = p - d.ask - fee(d.ask) >= e
    bn = (1 - p) - (1 - d.bid) - fee(1 - d.bid) >= e
    t = d[by | bn].copy()
    yes = by[t.index]
    t["cost"] = np.where(yes, t.ask + fee(t.ask), (1 - t.bid) + fee(1 - t.bid))
    t["pnl"] = np.where(yes, t.outcome, 1 - t.outcome) - t.cost
    t["side"] = np.where(yes, "yes", "no")
    return t


def boot_events(d: pd.DataFrame, f, n=2000):
    evs = d.event.unique()
    g = {e: d[d.event == e] for e in evs}
    rng = np.random.default_rng(0)
    vals = []
    for _ in range(n):
        s = pd.concat([g[e] for e in rng.choice(evs, len(evs))])
        vals.append(f(s))
    return np.nanquantile(vals, [0.025, 0.975])


def evaluate(df: pd.DataFrame):
    pd.set_option("display.width", 250)
    d = df.dropna(subset=["mid", "p_r1", "p_r2"]).copy()
    print(f"\n{len(d)} strikes with a quote, {d.event.nunique()} events; yes rate {d.outcome.mean():.2f}")
    for col in ("p_r1", "p_r2", "mid"):
        lo, hi = boot_events(d, lambda s: brier(s[col], s.outcome) - brier(s.mid, s.outcome))
        print(f"  {col:5s} Brier {brier(d[col], d.outcome):.4f}  log loss {logloss(d[col], d.outcome):.4f}  "
              f"Brier minus market {brier(d[col], d.outcome) - brier(d.mid, d.outcome):+.4f} [{lo:+.4f}, {hi:+.4f}]")
    d["bucket"] = pd.cut(d.k / d.n, [-0.01, 0.0, 0.3, 0.7, 1.0], labels=["k=0", "<=0.3", "0.3-0.7", ">0.7"])
    print("\nby base-rate bucket (k/n):")
    print(d.groupby("bucket", observed=True).agg(strikes=("outcome", "size"), yes=("outcome", "mean"), r1=("p_r1", "mean"),
                                                  mid=("mid", "mean")).round(3).to_string())
    print("\ntaker trades, held to settlement (fee 0.07 p(1-p)):")
    for col in ("p_r1", "p_r2"):
        for e in (0.05, 0.10):
            t = trades(d, col, e)
            if not len(t):
                continue
            lo, hi = boot_events(t, lambda s: s.pnl.sum() / s.cost.sum())
            print(f"  {col} edge>={e:.2f}: {len(t)} bets ({(t.side == 'yes').sum()} yes / {(t.side == 'no').sum()} no), "
                  f"return {t.pnl.sum() / t.cost.sum():+.1%} [{lo:+.1%}, {hi:+.1%}]")
    print("\nper event (Brier):")
    print(d.groupby("event").apply(lambda s: pd.Series(dict(strikes=len(s), r1=brier(s.p_r1, s.outcome),
                                                             r2=brier(s.p_r2, s.outcome), mid=brier(s.mid, s.outcome))),
                                   include_groups=False).round(4).to_string())


if __name__ == "__main__":
    main()
