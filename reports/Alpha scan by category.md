# Alpha scan by category (2026-12-13)

**What this is:** a high-level screen of the 10 Kalshi market categories, made to choose 2–3 for a deep study.

**How it was done:**
- One Sonnet 5.5 research agent per category (high effort).
- Each did web and literature research, plus light read-only spot checks on Kalshi's, Polymarket's and other public APIs.
- All worked from the shared brief in `research_notes/Alpha scan by category/_brief.md`.
- Full notes, sources and ranked edges are in `research_notes/Alpha scan by category/01–10_*.md`.

**Caveat:** these are agent-compiled screens. Several 2026 figures come from secondary coverage, promotional posts or papers the agents couldn't open. Any fact a decision rests on gets re-verified in the deep dive.

## Ranking

| # | Category | Alpha | Testability | Best candidate edge | Main obstacle |
|---|---|---|---|---|---|
| 1 | **Weather and climate** | 3 | 5 | Maker quotes on thin cities and brackets from our own calibrated forecast distribution; settlement-rule quirks after the switch from the NWS climate report (CLI) to The Weather Company (TWC) (about 2026-08-14); intraday "the high is already set" repricing | Model-update bots (adverse selection); the TWC rules are undocumented; Kalshi can override settlement at its discretion |
| 2 | **Cross-cutting: horizon and makers** | 3 | 4 | Long-dated maker quoting on the favourite/NO side, adjusted for Kalshi's 3.5% interest; quoting on Kalshi's liquidity-reward (LIP) markets with uninformed flow | Most of the long-dated gap is time value; LIP pools are small and may end 2027-01-01 |
| 3 | **Company metrics** | 3 | 3 | Nowcast Carbon Arc "Prisms" markets (card spend, foot traffic, app downloads) from the public daily month-to-date series that the markets settle on | Series restated after settlement (McDonald's); about 4 months of history; thin books ($5–60k per event); others may read the same file |
| 4 | Politics and elections | 2.5 | 3.5 | Recurring mechanical series: RCP and VoteHub approval brackets, weekly Truth Social post counts, executive-order and nomination counts | Capacity in the tens of thousands of dollars a week; insider risk in departure and nomination markets |
| 5 | Sports (beyond game winners) | 2.5 | 4 | Maker quotes in thin ladders (college basketball spreads and totals, NFL props) priced off a free de-vigged consensus line; long-horizon futures | Professional market makers; single-name markets have the worst adverse selection; parlays are request-for-quote only and run by professionals |
| 6 | Market price levels | 2.5 | 4 | Maker-sell upside longshots on the Bitcoin daily ladder (about 3 points overpriced, CF Benchmarks study); model the 60-second averaged settlement near the end of the 15-minute markets | Kalshi's price already beats lognormal and realized-vol models; designated market makers; 14 h expiry gap to Deribit |
| 7 | Entertainment and culture | 2.5 | 3.5 | Rotten Tomatoes post-embargo review-pool nowcast (35 films a year, 0.3–4.5M contracts each) | Specialists already do it; no score history (must log forward); a few thousand dollars a year |
| 8 | Economics and central banks | 2 | 4 | Next-day AAA national gas ladder from free wholesale and EIA data, near the open, mostly maker (no maker fee) | Converges within about an hour of opening; designated liquidity providers; CPI has only about 45 events; markets close at 8:29 ET, before the release |
| 9 | Mentions | 2 | 4 | Maker quotes on thin earnings-call strikes; in-event hazard trading | **CFTC stayed the Trump mention contracts (2026-11-13)**; sports mentions pulled; volume about −90%; documented insiders; inconsistent rulings |
| 10 | Science, tech and AI | 2 (3 for the GPU niche) | 2 | Polymarket monthly-average GPU rental price markets (Ornn index partly known by mid-month); maker-sell early rungs of Starship and release-date ladders | Documented insider trading (Google, OpenAI); about 10 Starship flights; the leaderboard markets are efficient to 1–2¢ |

Leftovers (TSA, measles, FDA): low capacity or insider risk, 2/5.

## What the 10 screens agree on

1. **No category has a clean taker edge.** Every agent found the takers' loss after fees, or no edge at all. Bürgi, Deng & Whelan (all of Kalshi): takers about −32%, makers about −10%. Becker (72M trades): makers +1.1% gross; the sign flipped around the 2024 election. A maker premium is *not* established in general. It has to be found niche by niche, net of adverse selection, as in our H14.
2. **Prices are efficient wherever a deep outside price exists:**
   - Fed decisions vs FedWatch;
   - Bitcoin vs options;
   - Oscars vs Gold Derby;
   - Kalshi vs Polymarket;
   - headline elections.
3. **The recurring opportunity type: "partly observed settlement."** The most promising edges across categories share one structure. The market settles on a public number that builds up in public during the contract period:
   - daily temperature high (METAR observations through the day);
   - Carbon Arc month-to-date index;
   - Rotten Tomatoes review pool;
   - Truth Social post counts and the executive-order tally;
   - RCP approval;
   - GPU monthly-average index;
   - AAA gas average.

   The edge would come from tracking the running value plus a model of the remainder better than the market does. This is mechanical, needs free data only, and has many events per year for the daily and weekly series. It is also exactly what bots target, so the question is speed and depth versus the competition, not cleverness.
4. **Horizon matters more than category.** Le (arXiv 2602.19520) finds a calibration slope of about 1.0 in the last hour and about 1.3–1.7 at one month or more: longshots are overpriced far from resolution. Gebele & Matthes attribute much of this to lock-up time value. Kalshi pays 3.5% on positions, which offsets part of it. This can be tested on the Kalshi history we already have, in every category.
5. **Rules and integrity are first-order risks outside sports and weather:**
   - insiders: teleprompter operator, Google engineer, candidates betting on their own races, Coinbase CEO;
   - inconsistent resolution: mentions, the Nvidia CEO deadline;
   - regulatory removal: Trump mentions.
6. **Several edges need forward logging now**, because the history isn't stored anywhere free:
   - Carbon Arc daily month-to-date values;
   - Rotten Tomatoes scores;
   - Ornn GPU index;
   - Kalshi order books and the incentive-program list.

## Recommendation for the deep dive (Fable 5.2)

1. **Weather.** Best combination of sample (daily markets in about 10 cities, 365 days a year), free data (NWS, Open-Meteo, IEM archives), a known regime change in settlement, and thin books suited to maker quoting.
2. **Partly-observed-settlement series, as a cross-category theme:** Carbon Arc company metrics, the politics count and approval series, and optionally the Rotten Tomatoes and gas ladders. One toolkit covers all of them (running value → distribution of the final value → compare with the ladder). Start the forward loggers immediately.
3. **Horizon and maker structure, cross-category.** Measure the calibration slope against time to resolution on our existing Kalshi data, by category, net of the 3.5% carry. Then run maker fill simulations (H14 method) on the long-dated books and the reward-subsidised series. Cheapest to start: the data is already on disk.

Deprioritised: economics and central banks (as you expected), market price levels (narrow Bitcoin ladder idea only), mentions (regulatory collapse), science and AI (insiders, one-off events), sports beyond what H14 already covers.
