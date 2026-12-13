# Mention markets: base-rate test

Started 2026-12-13. Question: can a mechanical base rate from a speaker's earlier transcripts beat Kalshi's price
on mention markets ("Will X say Y during Z")?

## Design (written before any prices were downloaded)

**Data**
- Catalog: every settled Kalshi market in the Mentions category, 481 series, 88,771 markets in 4,431 events
  (`scripts/kalshi_mentions.py` → `data/kalshi/mentions/markets.parquet`).
  - Volume is dominated by Trump (KXTRUMPMENTION, KXTRUMPSAY), World Cup announcers, NBA/NFL announcers.
- Transcripts:
  - Trump and the press secretary: Roll Call Factbase JSON API, speaker-labelled segments
    (`scripts/factbase.py`), plus the Factbase White House calendar for scheduled start times.
  - Earnings calls and Bernie Sanders: collected by Sonnet agents that never saw the strike list. They were
    barred from anything dated on or after the event, and saved verbatim text with speaker labels.

**Pilot events**

10 liquid events after the model's training data (July–November 2026), chosen for transcript availability:

| Event | Speaker / format | Comparable set |
|---|---|---|
| KXTRUMPMENTION-26JUL16 | Trump, Address to the Nation | Trump non-rally speeches |
| KXTRUMPMENTION-26JUL27 | Trump, GM Milford remarks | Trump non-rally speeches |
| KXTRUMPMENTION-26AUG14 | Trump, Nassau County remarks | Trump non-rally speeches |
| KXTRUMPMENTION-26OCT09 | Trump, Syracuse rally | Trump rallies |
| KXTRUMPMENTION-26OCT27 | Trump, Lubbock rally | Trump rallies |
| KXTRUMPMENTION-26NOV08 | Trump, CBS 60 Minutes | Trump interviews |
| KXSECPRESSMENTION-26JUL17 | Leavitt, press briefing | Leavitt briefings |
| KXEARNINGSMENTIONTSLA-26JUL22 | Tesla earnings call | previous 8 Tesla calls |
| KXEARNINGSMENTIONNVDA-26NOV18 | NVIDIA earnings call | previous 8 NVIDIA calls |
| KXBERNIEMENTION-26JUL18 | Sanders, Detroit rally | earlier Sanders rallies |

**Comparable set**
- Same speaker, same format, dated strictly before the event day.
- The most recent 20 documents (all collected ones for earnings calls and Sanders).
- Documents with fewer than 300 words from the speaker are excluded.
- Only the target speaker's words are counted:
  - Factbase speaker label;
  - for earnings calls, company representatives and the operator, not analysts.

**Matching (Kalshi rules)**
- Case-insensitive whole words.
- The exact word or phrase, or its plural or possessive form (s, es, y→ies, 's, s'), applied to the last word
  of a phrase. No other inflections.
- "A / B" means either term counts.
- "X (N+ times)" means the total count must be at least N.
- "Event does not qualify" strikes are excluded.

**Probability rules, fixed in advance**
- **R1 (primary):** p = (k + 1) / (n + 2), where k = number of comparable documents in which the condition was
  met and n = number of documents.
- **R2 (secondary), rate model:**
  - λ = total occurrences / total speaker words in the comparable set;
  - W = median speaker words per document;
  - p = P(Poisson(λW) ≥ N), with N = 1 unless the strike says N+.

**Market benchmark**
- Kalshi mid at the scheduled start minus 30 minutes, from 1-minute candles.
- The quote must be no more than 6 hours old, with a two-sided book.
- Scheduled start comes from the Factbase calendar, or for the agent events from the pre-event announcement.

**Evaluation**
- Brier score and log loss of R1, R2 and the market over all strikes. Strikes within an event are correlated,
  so intervals come from a bootstrap over events.
- **Taker trading:**
  - buy YES at the ask if p − ask − fee ≥ e;
  - buy NO at 1 − bid if (1 − p) − (1 − bid) − fee ≥ e;
  - e ∈ {5¢, 10¢}; fee 0.07·P(1−P); held to settlement.
- **Results by base-rate bucket** (k/n = 0, up to 0.3, 0.3–0.7, above 0.7). The k = 0 bucket is mostly
  topical or "news" words that earlier transcripts cannot anticipate.
- A pilot of 10 events gives a rough read, not a significant result. A promising result means extending to all
  Trump events (Factbase covers all of them).

## Pilot result (2026-12-13)

**Data collected**
- Trump and Leavitt: 882 Factbase transcripts.
- Agents:
  - **NVIDIA:** 8 calls.
  - **Tesla:** 7 calls. Q1 2026 was not found, and three 2025 Fool transcripts look abridged.
  - **Sanders:** 10 speeches, 7 of them 2026 rallies, mostly from YouTube captions.
- Two agents saw post-event text in web-search snippets but saved nothing from it. The counts come only from
  earlier transcripts, so this cannot leak into the base rates.
- Start times were checked against Kalshi volume: trading surges at or after every scheduled start.

**Accuracy**

337 strikes with a quote, 10 events, 51% resolved yes.

| | Brier | Log loss | Brier minus market (event bootstrap) |
|---|---|---|---|
| R1 base rate | 0.2026 | 0.601 | **+0.054 [+0.030, +0.079]** |
| R2 rate model | 0.2061 | 0.674 | +0.057 [+0.033, +0.080] |
| Kalshi mid, T-30 min | **0.1489** | **0.457** | |

The market beats the base rate at every event except Trump's 60 Minutes interview (a tie).

**Base rates miss topical words.** Kalshi picks the strike list for each event, and picks topical words.

| k/n bucket | Strikes | Said | R1 | Market |
|---|---|---|---|---|
| 0 | 39 | 18% | 7% | 24% |
| up to 0.3 | 113 | 31% | 21% | 34% |
| 0.3–0.7 | 117 | 63% | 52% | 61% |
| above 0.7 | 68 | 81% | 82% | 79% |

The Kalshi mid is well calibrated in every price band.

**Taker trades** (held to settlement, bootstrap over events)
- R1, edge ≥ 5¢: −0.9% [−19.7, +17.4] over 240 bets. Edge ≥ 10¢: −3.3%.
- R2, edge ≥ 5¢: +7.1% [−1.8, +15.3] over 250 bets. Edge ≥ 10¢: +8.3% [−4.8, +20.6].
- R2 is worse calibrated than R1, so the R2 trading result is most likely noise.

**Exploratory: does the base rate add anything to the price?**
- Logistic regression of the outcome on logit(mid) plus logit(base rate), leave-one-event-out.
- Base-rate coefficients are small, 0.16–0.17. Out-of-sample Brier is 0.150–0.153, against 0.149 for the market
  alone.
- No added information.

**Verdict.** A mechanical base rate from earlier transcripts does not beat Kalshi before the event. The
pre-event price already includes the speaker's habits and the current news.

**Where an edge could still be**
- **During the event.** Factbase segments are time-stamped, so earlier speeches show how the chance of a first
  mention changes with elapsed time. That can be compared with live prices as a speech runs: do prices of
  words not yet said fall too slowly or too fast?
- **Resolution rules.** Plural and possessive forms, "Event does not qualify", and length or format of the
  event (for example a 60 Minutes edit).
- **Being the maker** on thin strikes.
