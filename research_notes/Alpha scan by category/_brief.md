# Shared brief: where is the alpha in prediction markets? (category scan, 2026-12-13)

You are one of 10 researchers. Each covers one category of event contracts. The goal is a **high-level
but honest screen**: which categories deserve a deep follow-up study, and which specific edges in them are
most promising. A later phase will dig deep into the 2–3 best categories, so your job is to rank and
justify, not to prove.

## Who we are
- A small independent trader with retail-sized capital (thousands to tens of thousands of dollars).
- We trade **Kalshi** mainly (CFTC-regulated, US), plus **Polymarket** (international and the US app)
  and **Novig** where relevant.
- **Free data only.** No paid feeds or subscriptions. Public APIs, scraping of public pages and free
  government or academic data are fine.
- We can write Python, pull Kalshi's full public history (markets, trades, 1-minute candles, order
  book snapshots going forward) and build models.

## Kalshi mechanics you should know
- **Taker fee** = ceil(0.07 · C · p · (1−p)) dollars per order; that is 1.75¢ per contract at 50¢.
- **Maker fee** = 0.0175 · C · p · (1−p) on series that charge it. Many series charge makers nothing.
- Fees are rounded up per order, so small orders pay more per contract.
- Prices run 1–99¢. Spreads in liquid markets are 1¢; thin markets are wide.
- Series → events → markets. Many categories use "bracket" or "strike" ladders, e.g. CPI ranges,
  temperature ranges, S&P close ranges.
- Kalshi has incentive and liquidity programs (maker rebates, volume incentives) on some series. If
  that's relevant to your category, look them up.

## What we already found (do not redo; use as priors)
**Sports** (millions of markets, 2024–2026):
- Takers lose after fees almost everywhere.
- Pre-game takers overpay for moderate favourites (50–80¢) by about −7% out of sample.
- Pre-game prices are well calibrated at the mid.
- In-play prices react efficiently within about 5 s.
- Kalshi and Polymarket agree to about 1¢ (no cross-venue arbitrage at 1-minute resolution).
- Our own NBA and MLB models did not beat Kalshi's price.
- **Maker side:** resting orders buying underdogs earn about +2–3% under optimistic fill
  assumptions, but adverse selection costs about 4 points. When you get filled, it's often because
  informed flow is about to move the price.

**Mentions** (10-event pilot):
- Mechanical base rates from earlier transcripts (share of the last 20 speeches containing the word)
  lost clearly to the market price 30 min before the start (Brier 0.203 against 0.149).
- Kalshi picks topical strike words, and the market already prices them well.

**Lessons:**
- Most apparent edges were artifacts of bad timestamps, or of using information not available at the
  time.
- The price before the event is hard to beat with public information.
- The user's working hypothesis is that **realistic alpha is mostly on the maker side**: quoting
  where flow is uninformed and collecting a few percent many times. Alternatives are structural or
  rule-based quirks, or slow repricing to scheduled public information.

## What to look for (for your category)
1. **Structure:** what the markets are, how they settle (source and timing), how liquid they are, who
   likely trades them (retail fans? hedgers? quants? insiders?), and how many events there are per
   year (sample size matters for testing).
2. **Efficiency prior:** is there a deep outside market or a public forecast that already prices this
   (futures, options, sportsbooks, forecasts, polls)? If yes, the edge is about *mismatch*, not
   forecasting.
3. **Literature and evidence:** academic papers (SSRN, arXiv, NBER, journals), practitioner write-ups,
   blog posts and threads from traders who claim (or disprove) edges, Kalshi/Polymarket data studies,
   and older prediction-market literature (Iowa Electronic Markets, Intrade, PredictIt, Betfair) where
   it carries over. Cite URLs. Note publication dates. Be skeptical of self-promotion.
4. **Candidate edges:** for each, give:
   - the mechanism (why would it exist, and who is on the other side);
   - taker or maker;
   - the free data needed;
   - how we would test it on Kalshi history;
   - a rough size and capacity;
   - the main reason it might be fake.
   Use your own judgment too, not just what's published. Original, plausible ideas are welcome, if you
   label them as your own conjecture.
5. **Red flags:**
   - insider information or manipulation risk;
   - resolution ambiguity;
   - small sample;
   - capacity too small to matter;
   - competition from professional market makers (e.g. Susquehanna and others are known to make
     markets on Kalshi).

## Rules
- Web research is your main tool. You *may* make a small number of read-only calls to public,
  unauthenticated APIs to spot-check liquidity or spreads (e.g. `https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=...`,
  Polymarket's gamma API). Keep it under about 40 requests, add pauses, and **no bulk downloads**.
- Do **not** read or use anything in `.env` or `secrets/`, do not run heavy local processes, and do not
  write anywhere except your own notes file.
- Today is 2026-12-13. Your training knowledge may be out of date: search for 2025–2026 developments
  (new contract types, fee changes, volume figures, regulatory events).
- Separate **evidence** (cited) from **conjecture** (yours).

## Output: save to your notes file in exactly this structure
```
# <Category>
## Verdict
- Alpha potential score: N/5 (5 = strong reason to believe a retail-sized, testable edge exists)
- Testability with free data: N/5
- One-paragraph bottom line.
## Market structure and liquidity
## Efficiency prior (outside prices/forecasts)
## Literature and evidence (cited, dated)
## Candidate edges (ranked)
### 1. <name>
- Mechanism / counterparty:
- Taker or maker:
- Free data:
- Test on Kalshi history:
- Rough size and capacity:
- Why it might be fake:
(repeat)
## Red flags
## Sources (URL list)
```
Aim for 1,500–3,000 words of dense content. End your final reply with a 5-line summary: the score,
and the top 2 edges.
