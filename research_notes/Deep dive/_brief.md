# Deep-dive brief (phase 3, started 2026-12-13)

You are one of three senior quant researchers, each running a deep dive on one area that a 10-category screen
flagged as the most promising place to find real, tradable alpha in prediction markets. **Be maximally
ambitious.** The user is explicit about this:
- think hard and originally about where an edge can exist and why;
- generate as many ideas as possible;
- go far beyond the obvious;
- find out what has already been done and what professionals probably miss;
- then actually *test* the best ideas on real data.

We are not writing a literature review. We are trying to find edges we can trade.

## Read first
- `reports/Alpha scan by category.md`: the ranking and the cross-cutting conclusions.
- Your category's screen notes in `research_notes/Alpha scan by category/` (listed in your prompt). Treat
  their facts as leads to verify, not as truth: several came from secondary or promotional sources.
- `reports/Results log.md`: what we found in sports, including the pitfalls (timestamp artifacts, look-ahead)
  and H14, our maker fill simulation (optimistic vs pessimistic fills, adverse selection).
- `reports/Mentions log.md`: a worked example of a pre-registered test.

## Who we are, and the constraints
- A small independent trader. Capital ranges from thousands to low hundreds of thousands of dollars.
- Trades mainly on Kalshi, with Polymarket secondary. **Free data only.** Public APIs, scraping public pages
  and free government or academic archives are all fine.
- The user's prior: taker edges after fees are rare, and realistic alpha is mostly on the **maker** side. That
  means resting orders where the flow is uninformed, collecting a few percent many times. Mechanical, rule-based
  or settlement-based edges are the other main hope. Test both; don't assume.
- Fees:
  - **Kalshi taker fee:** ceil(0.07·C·p·(1−p)).
  - **Kalshi maker fee:** 0.0175·C·p·(1−p), only on series that charge it.
  - Check each series' `fee_type` and `fee_multiplier` in `/series`.
  - Kalshi pays about 3.5% interest on cash and positions; verify this.

## Tools already in the repo
- **Kalshi client:** `pmlab/kalshi.py`. `Kalshi(rate=..., auth=False)` covers public market data: `get`,
  `paginate`, `markets(series, historical=...)`, `trades(...)` and `candles(...)`.
  - `historical=True` hits the historical tier for older markets.
  - Candles are 1-minute or 1-hour, with bid, ask and price close; units are explained in the backfill script.
- **Helpers:** `scripts/kalshi_backfill.py` (`process_market`, `trade_rows`, `candle_rows`) and
  `scripts/kalshi_mention_prices.py` (a small example of using them for chosen events).
- **Polymarket client:** `pmlab/polymarket.py`. **Storage helpers:** `pmlab/store.py`. `pmlab.DATA` is the data
  root.
- **Python:** `.venv/Scripts/python`. Packages include pandas, pyarrow, numpy, scipy, statsmodels, sklearn and
  requests. If you truly need another free package, `pip install` it into the venv and note it.
- **Data on disk:** sports-only Kalshi history (`data/kalshi/...`, about 2 GB) and mention-market data
  (`data/kalshi/mentions/`, `data/mentions/`).

## Hard rules
- **Never** read, print or copy anything in `.env` or `secrets/`. Use `auth=False`; no authenticated calls and no
  orders. This is research only.
- `data/` is git-ignored. Put downloaded data under `data/<your area>/`. Put code under `models/<your area>/` or
  `analysis/`. **Do not commit or push**; the coordinator does that after review.
- The user's PC is easily overloaded. In practice:
  - Kalshi `rate` ≤ 5 requests/s per agent (three of you run at once);
  - at most one heavy process at a time;
  - prefer sampling to exhaustive downloads when a sample answers the question;
  - keep memory modest.
- Never stop or touch python processes you didn't start: the user runs another project.
- Don't install scheduled tasks or long-running services. If an edge needs forward logging, write the logger
  script, run it once to prove it works, and describe the schedule it needs. The user will install it.
- Don't create a file you weren't asked for outside your own areas, and don't edit existing analysis files.
- Today is 2026-12-13. Search for 2025–2026 developments; your knowledge may be stale.

## Research standards (we learned these the hard way)
- **Point-in-time correctness.** Every signal may use only information available at decision time. Watch for
  timezone traps, settlement-time vs close-time, revised data and candles labelled at period end.
- **Pre-register** the main tests in your notes before you look at outcomes:
  - the train/test split by time;
  - the decision rule;
  - the benchmark, usually the market mid at the decision time.
- Report:
  - Brier / log loss against the market;
  - returns at the ask (taker) **and** in a maker simulation with optimistic and pessimistic fills (H14
    method), after fees;
  - bootstrap CIs clustered by event;
  - a capacity estimate (volume, depth).
- Separate evidence, test results and conjecture. A null result, clearly shown, is valuable. Don't oversell.

## Deliverables
1. `reports/Deep dive - <area>.md`, the main write-up:
   - executive summary with a verdict for each idea (tested / promising / dead);
   - the full idea list (aim for 25+ ideas, ranked);
   - what was tested and how, with results tables;
   - fact verification;
   - a concrete plan for live trading or further tests (what to log, what to build, expected edge and
     capacity).
2. Code in `models/<area>/` (or `analysis/`), runnable, with a docstring on how to run it.
3. Working notes, if useful, in `research_notes/Deep dive/<area>/`.
4. Final reply: a dense summary of 15–25 lines covering the top findings, the best edges with numbers, what's
   still untested, and recommended next steps.
