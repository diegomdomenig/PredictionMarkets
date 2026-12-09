# Cross-Venue Arbitrage and Microstructure: Kalshi vs Polymarket vs Novig (Sports), as of Dec 2026

Research date: 2026-12-09. About 20 tool calls. Several primary pages (polymarket.us docs, CryptoSlate, Gambling Insider) returned 403 or did not appear in search, so some Polymarket US details rest on secondary sources and are flagged below. Each source carries a date where one could be found.

## Kalshi: fee formula, maker fees, market maker program, sports structure, liquidity, regulatory/legal status

### Takeaway
Kalshi is a CFTC-regulated exchange (DCM) and by far the largest US venue for sports volume. Takers pay ceil(0.07·C·P·(1−P)). About 106 sports series also charge makers a quarter of that rate (0.0175). Liquidity comes from designated market makers, beginning with Susquehanna in 2024. Its sports offering is under heavy state legal attack, and the federal appeals courts are now split.

### Cited Findings
- **Fee formulas (schedule effective Feb 5, 2026).** Taker fee = round up(0.07 × C × P × (1−P)). On maker-fee series, maker fee = round up(0.0175 × C × P × (1−P)). Example: 100 contracts at $0.50 cost $1.75 in taker fees vs $0.44 in maker fees. — [Kalshi fee schedule PDF](https://kalshi.com/docs/kalshi-fee-schedule.pdf); summarized in [OddsShopper, Aug 12 2026](https://www.oddsshopper.com/articles/prediction-markets/kalshi-fee-schedule-by-market)
- **Taker fees are charged per order and rounded up to the next cent.** They apply only to orders that match immediately against resting orders. Maker fees are charged only on execution, so a cancelled resting order pays nothing. If rounding causes maker-fee overpayment above $10, Kalshi reimburses it in the first week of the next month. — [OddsShopper, Aug 12 2026](https://www.oddsshopper.com/articles/prediction-markets/kalshi-fee-schedule-by-market); [Kalshi help: Market Specific Fees](https://help.kalshi.com/getting-started/market-specific-fees)
- **Maker fees fall mostly on sports.** OddsShopper pulled the API on Aug 11, 2026: of 12,699 series, 129 carry maker fees, and 106 of those are sports. They include NFL, NBA, NHL and college football game/spread/total markets, tennis, the Premier League, the Champions League, the Super Bowl, March Madness and F1. — [OddsShopper, Aug 12 2026](https://www.oddsshopper.com/articles/prediction-markets/kalshi-fee-schedule-by-market). Some other guides say most markets have no maker fees. That is true across all series but misleading for major sports. — [search summary of third-party guides, e.g., Deadspin](https://deadspin.com/prediction-markets/kalshi/fees/)
- **Some MLB series charge half rates.** 18 MLB derivative series (F5, spreads, totals, player props, first-inning runs) use a 0.5 multiplier. The flagship MLB game series charges maker fees at the half multiplier. World Series and pennant futures pay the full rate. — [OddsShopper, Aug 12 2026](https://www.oddsshopper.com/articles/prediction-markets/kalshi-fee-schedule-by-market)
- **Rotowire (Aug 2026) says sports and crypto sit at the higher end of Kalshi's fee schedule.** — [Rotowire trading-fees guide](https://www.rotowire.com/prediction-markets/trading-fees)
- **No settlement or membership fee.** ACH deposits and withdrawals are free. Card deposits cost up to 2%. Wire withdrawals are not supported below $500,000. — [OddsShopper, Aug 12 2026](https://www.oddsshopper.com/articles/prediction-markets/kalshi-fee-schedule-by-market)
- **Kalshi paused market-maker fees on NFL combo trades** (date not captured). — [Deadspin](https://deadspin.com/prediction-markets/trending/nfl/kalshi-pauses-nfl-combo-trade-market-maker-fees/)
- **Market maker program.** Designated market makers commit to steady two-sided quotes. In return they get reduced fees and adjusted position limits if they meet quoting and volume requirements. Admission depends on a review of financial resources and trading experience. — [Kalshi help: Market Maker Program](https://help.kalshi.com/en/articles/13823819)
- **Susquehanna Government Products became Kalshi's first committed institutional market maker in April 2024.** — [Business Wire, Apr 3 2024](https://businesswire.com/news/home/20240403664852/en/Kalshi-Onboards-Its-First-Dedicated-Institutional-Market-Maker); [Bloomberg, Apr 3 2024](https://www.bloomberg.com/news/articles/2024-04-03/susquehanna-starts-trading-desk-for-event-contracts-on-kalshi)
- **Kalshi files sports-specific liquidity incentives with the CFTC.** One is a "Sports Prop Combo Component Legs Liquidity Incentive Program." A later filing renames the May 2026 Liquidity Provider Program the "Designated Liquidity Provider Market Making Program." Current terms were not verified. — [CFTC filing](https://www.cftc.gov/filings/orgrules/rules11022642102.pdf); [CFTC filing](https://www.cftc.gov/filings/orgrules/rules10142633803.pdf)
- **Named market makers in prediction markets (FOS, Sep 22 2026):** Susquehanna, Jump Trading, and in-house market-making arms of Kalshi, Polymarket, DraftKings and FanDuel. — [Front Office Sports](https://frontofficesports.com/article/demystifying-the-role-of-market-makers-in-prediction-markets/)
- **Volume.** Kalshi's monthly notional volume rose from about $30B (Jun 2026) to $98B (Oct 2026). Parlays/combos went from about 50% of volume during the World Cup to 68% in October 2026. — [Sacra](https://sacra.com/research/kalshi-at-74-percent-of-us-prediction-markets). Artemis data for Oct 2026: Kalshi $98.15B, Polymarket $20.32B, total $121.28B. — [VIP-Grinders prediction markets report](https://www.vip-grinders.com/research/prediction-markets-report/)
- **Kalshi's market share depends on the source:** 74% of US prediction markets per [Sacra](https://sacra.com/research/kalshi-at-74-percent-of-us-prediction-markets) vs 89% per [CoinMarketCap](https://coinmarketcap.com/academy/article/kalshi-controls-89percent-of-us-prediction-markets-as-legal-battles-mount). Methods and dates are unclear.
- **Sports share of volume.** Sports was 43.6% of volume but only 35.4% of open interest over the trailing 12 months. In Aug 2026, during the World Cup, it was 69.6% of volume. — [VIP-Grinders](https://www.vip-grinders.com/research/prediction-markets-report/). Per Pew (through Jul 2026), sports is the top volume source on both Kalshi and Polymarket. — [Pew Research](https://www.pewresearch.org/?p=539694)
- **Legal status (federal appeals courts now split):**
  - Third Circuit (Apr 2026), 2–1 for Kalshi vs New Jersey: sports event contracts are swaps on a DCM, so the CFTC has exclusive jurisdiction. NJ has asked the Supreme Court to review. — [The Block, Apr 6 2026](https://www.theblock.co/news/regulation/2026-04-06-kalshi-wins-appeal-new-jersey-sports-event-contracts-396437); [Bloomberg Law](https://news.bloomberglaw.com/esg/kalshi-beats-new-jerseys-appeal-on-prediction-markets-dispute)
  - Ninth Circuit (Aug 28 2026), KalshiEX v. Assad: Nevada may apply its gaming laws to Kalshi's sports contracts. — [Bloomberg Law](https://news.bloomberglaw.com/litigation/kalshi-takes-hit-as-appeals-court-says-sports-bets-arent-swaps)
  - Sixth Circuit (Sep 2026): upheld the denial of a preliminary injunction against Ohio and vacated Kalshi's injunction against Tennessee. Kalshi can now face enforcement in both states. — [Courthouse News](https://courthousenews.com/articles/sixth-circuit-says-states-can-regulate-kalshis-prediction-market); [Bloomberg Law](https://news.bloomberglaw.com/litigation/kalshi-subject-to-ohio-tennessee-enforcement-after-new-ruling); [PYMNTS](https://pymnts.com/legal/2026/a-second-federal-appeals-court-rules-sports-event-contracts-are-not-swaps)
  - The CFTC filed an amicus brief supporting Kalshi and has separately sued nine states over their efforts to regulate prediction markets. — [search summary of Bloomberg Law / Proskauer coverage](https://www.proskauer.com/insights/get-pdf/30193)
  - A Minnesota law effective Aug 1, 2026 creates felony-level exposure for platforms operating there. — [OddsShopper arbitrage article](https://www.oddsshopper.com/articles/prediction-markets/prediction-market-arbitrage)

### Inferences
- At P = 0.50, a Kalshi taker pays about 1.75¢ per contract, and a resting maker on a major sports series pays about 0.44¢. At P = 0.20 the taker fee is about 1.12¢. Per-order round-up makes small orders relatively more expensive, so a 1-lot at 50¢ pays a full 1¢ (0.0175 rounded up).
- Kalshi is more expensive to trade in sports than in most other categories: sports carries both maker fees and the top of the multiplier range. Making markets on Kalshi sports costs money rather than earning a rebate, unlike Polymarket and Novig. That pushes Kalshi quotes slightly wider relative to fair value.
- Parlays/combos at 68% of volume point to heavily retail, entertainment-style flow on Kalshi. Combos are a classic retail product with embedded margin.
- Legal risk: the circuit split makes it likely the Supreme Court takes up the issue. Nevada, Ohio and Tennessee are now positions in which enforcement is possible. A sudden geo-restriction could strand one leg of a cross-venue position.

### Gaps
- Current terms of Kalshi's designated market maker fee discounts or rebates are not public in detail.
- No source gives Susquehanna's or Kalshi in-house market making's share of sports volume.
- No December 2026 information on Supreme Court cert status (NJ petition) was found.
- The exact date Kalshi paused NFL combo market-maker fees, and whether the pause is still in effect, were not captured.
- Kalshi withdrawal processing times were not verified in this session.

## Polymarket: international vs Polymarket US, sports fees, CLOB, rebates, UMA resolution risk

### Takeaway
Polymarket now runs two venues. The international venue is a crypto CLOB on Polygon that settles in USDC and resolves through the UMA oracle. Its sports taker fee formula is 0.05·C·p·(1−p) (1.25¢ per share at 50¢), makers pay nothing, and makers earn rebates. Polymarket US is a CFTC-regulated venue built on the QCEX acquisition: USD funding, central clearing, no UMA, and available in roughly 49 states. Its official fee schedule could not be verified, and secondary sources conflict.

### Cited Findings
- **International sports fees.** fee = C × feeRate × p × (1 − p). The sports taker feeRate is 0.05 and the maker feeRate is 0 (makers are never charged). On 100 shares the fee peaks at $1.25 at a 50¢ price and is $0.05 at 1¢ or 99¢. Fees are rounded to 5 decimals, with a minimum of 0.00001 USDC. — [Polymarket docs: Fees](https://docs.polymarket.com/trading/fees) (fetched Dec 9 2026, undated page)
- **Other international categories:** 0.01 for most other categories including non-election politics, 0.05 for elections, finance and combos, 0 for geopolitics. Combos pay 0.05 regardless of their legs. — [Polymarket docs: Fees](https://docs.polymarket.com/trading/fees)
- **Rebates.** Taker fees fund a Maker Rebates Program, paid daily and set by maker tier. There is also a tiered Taker Rebate Program. Combos and fee-free trades earn no maker rebates. — [Polymarket docs: Fees](https://docs.polymarket.com/trading/fees); [Maker Rebates](https://docs.polymarket.com/programs/maker-rebates)
- **Rebate rate for sports and the Nov 2026 change.** A search summary of official docs and iGaming Business says sports makers get 25% of fees (fee-curve weighted). The Nov 2026 notice reportedly moves rebates from daily pools to volume tiers; its example is a Tier 4 maker whose fills generate $100 in taker fees and earns $15. — [Polymarket docs: Fee and rebate changes Nov 2026](https://docs.polymarket.com/programs/fee-and-rebate-changes-november-2026); [iGaming Business: Polymarket sports fee hike 2026](https://igamingbusiness.com/prediction-markets/polymarket-sports-fee-hike-2026/). Caveat: when fetched directly, the Nov 2026 page showed only the fee table. The tier and percentage figures are unverified.
- **Earlier sports fee.** iGaming Business reported a sports peak effective fee of 0.75%. That corresponds to a feeRate of about 0.03, which suggests the sports rate was raised to 0.05 during 2026 (the "sports fee hike"). — [iGaming Business](https://igamingbusiness.com/prediction-markets/polymarket-sports-fee-hike-2026/). Polymarket first added taker fees on 15-minute crypto markets in Jan 2026 to fund liquidity rebates. — [The Block, Jan 6 2026](https://www.theblock.co/news/business/2026-01-06-polymarket-adds-taker-fees-to-15-minute-crypto-markets-to-fund-liquidity-rebates-384461)
- **Polymarket US history.** Polymarket bought QCEX, a CFTC-licensed exchange and clearinghouse, for $112M in July 2025. The US iOS app launched in Dec 2025, Android followed, and sports opened to beta users in Jan 2026. — [Bitcoin Magazine](https://bitcoinmagazine.com/markets/polymarket-rolls-out-us-app); [search summary of reviews incl. CryptoSlate](https://cryptoslate.com/prediction-markets/polymarket-us-review/) (fetch blocked, 403)
- **Polymarket US availability.** Reported as 49 states, excluding Nevada (the only state with an order in force). Minnesota is listed as available but with the law blocked. MA and NJ are under scrutiny without prohibitive rulings. — [CryptoSlate via search snippet](https://cryptoslate.com/prediction-markets/polymarket-us-review/); [Deadspin: Polymarket legal](https://deadspin.com/prediction-markets/polymarket/legal/). FOS (Oct 26 2026) reports that Polymarket has largely avoided the legal pushback Kalshi faces. — [Front Office Sports](https://frontofficesports.com/polymarket-avoided-legal-pushback-kalshi-sports-betting/)
- **Polymarket US fees: sources conflict.**
  - [Action Network](https://www.actionnetwork.com/news/polymarket-fees-explained-how-polymarket-trading-fees-work-in-2026): one uniform taker formula across all markets plus a maker rebate.
  - [KuCoin news flash](https://www.kucoin.com/news/flash/polymarket-us-announces-0-01-taker-fee-on-total-contract-premium): a 0.01% taker fee on total contract premium (likely an early-launch figure).
  - [Saturday Down South](https://www.saturdaydownsouth.com/prediction-markets/polymarket-promo-code/deposits-withdrawals/): a $0.75 peak per 100 shares for sports.
  - Other reviews: about 0.75% for sports with a 1.25% maker rebate, $0.0005–$0.0125 per contract, or up to 1.74¢ per contract.
  - None of these could be reconciled against docs.polymarket.us.
- **Polymarket US funding.** Deposits are dollars moving through approved financial intermediaries under federal derivatives regulation, and those intermediaries may charge fees. — [OddsShopper: Kalshi/Polymarket fees](https://www.oddsshopper.com/articles/prediction-markets/kalshi-polymarket-fees). On the international venue, intermediaries such as Coinbase or MoonPay may charge their own fees. — [Polymarket docs](https://docs.polymarket.com/trading/fees)
- **Resolution.** International Polymarket uses UMA's Optimistic Oracle: at least about 2 hours if uncontested, but days or weeks if a dispute escalates. Anyone can dispute by posting a bond, and UMA token holders vote. Critics note those voters can hold positions in the markets they decide. Polymarket US does not use UMA; Polymarket Clearing settles centrally under a published rulebook. — [DeFi Rate: How contracts settle](https://defirate.com/prediction-markets/how-contracts-settle/); [Steptoe: risks of ambiguity in prediction markets](https://www.steptoe.com/en/news-publications/its-not-on-the-house-the-risks-of-ambiguity-in-prediction-markets.html). Polymarket also has a dedicated UMA sports oracle contract. — [ChainSecurity UMASportsOracle audit](https://reports.chainsecurity.com/Polymarket/ChainSecurity_Polymarket_UMASportsOracle_Audit.pdf)
- **Volume.**
  - Polymarket Oct 2026: $20.32B. — [VIP-Grinders/Artemis](https://www.vip-grinders.com/research/prediction-markets-report/)
  - NBA volume on Polymarket grew from $51M (2024) to $0.89B (2025), and NBA was nearly 30% of Polymarket's sports activity in 2025. — [Cheng, Yang, Zou, arXiv 2605.00864 (Apr 2026)](https://arxiv.org/html/2605.00864v1)
  - In one undated 30-day window, Kalshi did about $6.03B and Polymarket about $3.30B of $9.33B combined sports volume. — [Crypto Briefing](https://cryptobriefing.com/polymarket-kalshi-football-volume/)
  - Polymarket US's share of total Polymarket volume reportedly rose from 4% (Jan) to 39%. — [Sacra](https://sacra.com/research/kalshi-at-74-percent-of-us-prediction-markets) (snippet truncated; treat cautiously)
- **Polymarket US reportedly laid off 30% of its workforce in early Nov 2026.** — [Sacra](https://sacra.com/research/kalshi-at-74-percent-of-us-prediction-markets) (single secondary source; unverified)

### Inferences
- On the international venue at P = 0.50, a sports taker pays 1.25¢ per share vs 1.75¢ on Kalshi. Makers pay 0 and receive rebates on Polymarket, but pay about 0.44¢ on Kalshi. Polymarket international is therefore structurally cheaper to provide liquidity on, which should mean tighter quotes. That matters only if the user can legally access it.
- A US-based user should assume access only to Polymarket US. The international venue has historically blocked US persons; that was not re-verified in this session. Cross-venue arbitrage for a US user is in practice Kalshi vs Polymarket US vs Novig. All three settle in USD, so the USDC-vs-USD friction applies only to non-US users of the international venue.
- UMA settlement on international markets adds hours to weeks of capital lockup and some non-zero risk of an adverse vote. Kalshi and Polymarket US settle centrally and typically faster.

### Gaps
- Official Polymarket US fee schedule and rebate program (docs.polymarket.us not retrieved). This is the largest open item. The current Polymarket US sports taker rate needs direct verification.
- Polymarket US liquidity depth in sports relative to Kalshi; no order-book depth comparison was found.
- Polymarket US withdrawal times and KYC specifics.
- Whether the Nov 2026 rebate-tier changes also apply to Polymarket US.

## Novig: how the peer-to-peer "no-vig" exchange works, fees, states, regulatory status, liquidity, API

### Takeaway
Novig gave up its sweepstakes model. Through its subsidiary Ludlow Exchange it became a CFTC DCM on Jun 16 2026 and launched nationwide as a sports-only prediction market on Aug 4 2026 (21+). Makers pay zero, pregame straight trades are reportedly free to takers too, and fees apply to live, futures and parlay takers. Liquidity is materially thinner than on Kalshi.

### Cited Findings
- **Regulatory history.** Ludlow Exchange LLC applied for DCM status in Jan 2026 (filing dated Jan 21) and was designated by the CFTC on Jun 16 2026. — [Covers, Jan 26 2026](https://www.covers.com/industry/novig-seeks-cftc-approval-to-operate-prediction-markets-jan-26-2026); [Covers, Jun 2026](https://www.covers.com/industry/novig-cftc-approval-prediction-market-designation-launch-june-2026); [SBC Americas, Jun 17 2026](https://sbcamericas.com/2026/06/17/novig-prediction-market-cftc-approval/); [Casino.org](https://www.casino.org/news/novig-lands-prediction-market-regulatory-approval/)
- **Launch.** Novig launched nationwide on Aug 4 2026 as a sports-exclusive prediction market, dropping its sweepstakes platform. Age 21+. — [Rotowire](https://www.rotowire.com/article/novig-launches-sports-exclusive-prediction-market-126110); [Covers, Aug 4 2026](https://www.covers.com/industry/novig-launches-sports-focused-prediction-market-platform-nationwide-aug-4-2026); [Gambling.com](https://www.gambling.com/us/news/novig-launches-nationwide-as-federally-regulated-sports-prediction-market). SBC Americas' headline says "47 states", which conflicts with "all 50 states" claims elsewhere. — [SBC Americas, Aug 4 2026](https://sbcamericas.com/2026/08/04/novig-prediction-markets-relaunch/)
- **Litigation.** Within a week of launch Novig sued states to protect its products: MA, NM, WA and NY per [Deadspin](https://deadspin.com/prediction-markets/legal-news/novig-sues-to-defend-cftc-exclusive-authority-over-prediction-markets/), while [ON360](https://on360.ca/?p=678) gives a different count. It also filed a Wisconsin complaint, [Novig v. Kaul](https://www.wpr.org/wp-content/uploads/2026/08/Novig-v-Kaul-complaint.pdf). The Missouri AG asserted state requirements apply regardless of CFTC designation. — [court filing, E.D. Mo.](https://www.sportsbettingdime.com/app/uploads/2026/10/gov.uscourts.moed_.232176.1.0.pdf); [Finance Magnates](https://financemagnates.com/fintech/novigs-prediction-market-launch-beat-kalshis-its-legal-fight-is-just-starting)
- **Fees.** Only takers pay; makers pay zero on every trade type, and maker orders earn Novig Points. Taker fees apply to live, futures and parlays, while pregame straight trades are free, including via the API (per a Sacra analysis). — [Football365](https://www.football365.com/reviews-us/novig/fees); [Sacra](https://sacra.com/chat/h/a3bff7db-eef7-42de-86fc-edb7455907c4/); [Sacra: pregame vs live](https://sacra.com/chat/h/194ac5e4-0390-4bbb-8abc-0de992cf31ae/)
- **The live-taker coefficient is disputed.**
  - 0.06 × P × (1−P) vs 0.03 × P × (1−P) (max $0.0075/contract), per [Dimers](https://www.dimers.com/prediction-markets/novig/fees) and [Phandroid](https://phandroid.com/prediction-markets/novig/fees/).
  - Another source says under $0.03 per contract with a time-varying coefficient. — [Gambling.com review](https://www.gambling.com/us/prediction-markets/reviews/novig)
  - Unresolved.
- **Novig as house market maker.** If a straight market is thin, Novig may fill the order itself at a small spread instead of charging commission. A planned fee for institutional market makers (access, data, faster execution) is reported but not live. — [Casino.org Novig review](https://www.casino.org/us/predictions/novig/); [Sacra: Novig's cost of durable liquidity](https://sacra.com/chat/h/1fbb0b36-995b-4eb5-9042-aba21575569a/); [Sacra: API liquidity](https://sacra.com/chat/h/b5a5d69f-16c1-4f6e-b26d-f49a211b253e/)
- **Liquidity.** Novig is smaller than Kalshi and its liquidity is lower, though its fees are "a lot more favorable." — [SailGP guide: Kalshi vs Novig](https://sailgp.com/prediction-markets/guide/kalshi-vs-novig)
- **Novig's Jacob Fortinsky (Sep 2026):** the institutional firms "still sitting on the sidelines" are "two orders of magnitude more than the participants in the market now." — [Front Office Sports](https://frontofficesports.com/article/demystifying-the-role-of-market-makers-in-prediction-markets/)

### Inferences
- Zero fees for both sides on pregame straights make Novig the cheapest venue for the closing leg of a pregame cross-venue arbitrage. Thin depth caps the size, though, and Novig acting as house market maker means some fills face the platform rather than retail.
- Novig's sweepstakes-era user base came from DFS and sportsbook customers, so its flow is likely retail-heavy. Its low fees also suit sharps. No data quantifies the mix.

### Gaps
- No public figures on Novig volume or open interest after the Aug 2026 launch.
- API documentation and rate limits were not verified directly; only the Sacra claim that pregame API trades are free.
- The exact current live/futures fee coefficient, and the exact number of states with active state-level actions.

## Evidence on cross-venue price discrepancies and arbitrage (Kalshi, Polymarket, sportsbooks)

### Takeaway
No rigorous public study measures Kalshi-vs-Polymarket price gaps in sports markets. The best academic evidence is on non-sports markets, where execution-adjusted gaps of about 2–4% persist, and on within-Polymarket NBA markets, where arbitrage is rare, lasts seconds, and is capped at retail size by shallow books. Practitioner sources describe gross gaps of 1–5¢ that fall to about 0–1.5¢ after fees.

### Cited Findings
- **Gebele & Matthes, "Semantic Non-Fungibility and Violations of the Law of One Price in Prediction Markets" (TU Munich, arXiv 2601.01706, Jan 5 2026).**
  - Data: 102,275 events across 10 platforms (including Kalshi, Polymarket, PredictIt), 2018 to Aug 2025. Sports are excluded.
  - About 8% of Polymarket markets and about 2% of Kalshi markets have a counterpart on another platform.
  - Price leadership between Kalshi and Polymarket is "nearly balanced."
  - Even among the most liquid constructions, median prices sit 2–4% from execution-adjusted parity.
  - 2024 election: execution-adjusted spreads averaged about $0.03 and reached $0.07 for sustained intervals. Annualized returns ranged from single digits to several hundred percent depending on how long capital was locked up.
  - A naive strategy of always taking the highest-yield arbitrage returned 1,218.66% cumulatively over 800 days across 15 trades.
  - — [arXiv 2601.01706](https://arxiv.org/html/2601.01706v1)
- **Cheng, Yang & Zou, "Arbitrage Analysis in Polymarket NBA Markets" (UCLA, arXiv 2605.00864, submitted Apr 22 2026).**
  - Data: 75.1M order-book snapshots from 173 NBA games, Feb 4–Mar 4 2026, polled every 3.6–5.5 s.
  - Single-market arbitrage: only 7 valid episodes across 3,042 markets. Markets were in arbitrage 0.0001% of the time, the median duration was 3.6 s, and 81% of raw detections were post-game and excluded.
  - Combinatorial arbitrage (moneyline vs spread): 290 executable episodes (median 2 per game), in arbitrage 0.176% of the time in-game. Median duration was 16 s, median yield 101 bps, and total profit was $559.59 capped at $100 per episode.
  - 76.9% of combinatorial episodes could not absorb $100, with average executable size about 14.8 shares.
  - The authors conclude that depth limits execution to retail scale (Shleifer–Vishny limits to arbitrage).
  - — [arXiv 2605.00864](https://arxiv.org/html/2605.00864v1); related UCLA thesis by Jiaxin Yang (2026) — [eScholarship](https://escholarship.org/content/qt67x6v3qd/qt67x6v3qd.pdf)
- **Practitioner estimates.** Gross gaps of 1–5¢ per contract on flagship markets often shrink to about 0.5–1.5¢ after fees (unverified against data). — [Tech-Insider: prediction market arbitrage](https://tech-insider.org/prediction-markets/prediction-market-arbitrage/); [SailGP guide](https://sailgp.com/prediction-markets/guide/kalshi-vs-polymarket/arbitrage)
- **Exchange vs sportsbook example (illustrative, not live data).** Kalshi YES at 53¢ plus a sportsbook +130 on the other side (43.5¢) sums to 96.5¢, a gross 3.5¢ gap. After frictions it is "often a fraction of a cent, sometimes zero, occasionally underwater." Sportsbook prices embed vig and drift with public money, and books limit or close accounts that arbitrage consistently. — [OddsShopper: Prediction market arbitrage](https://www.oddsshopper.com/articles/prediction-markets/prediction-market-arbitrage)
- **Tooling.** Hobbyist cross-venue dashboards exist (e.g., the Devpost "PredFi" project) and dev blogs on Kalshi and Polymarket fee mechanics. — [Devpost PredFi](https://devpost.com/software/predfi); [dev.to/polytrage on Kalshi fees](https://dev.to/polytrage/kalshis-fee-structure-explained-55lg)

### Inferences
- **Fee hurdle (computed from the formulas above).** A pure two-taker cross-venue trade at P ≈ 0.50 (buy YES on one venue, NO on the other) costs:
  - Kalshi + Polymarket international: 1.75¢ + 1.25¢ = 3.0¢ per $1 pair.
  - Kalshi + Novig pregame straight: about 1.75¢ + 0¢ ≈ 1.75¢.
  - Kalshi maker + Polymarket international taker: about 0.44¢ + 1.25¢ ≈ 1.7¢, though the maker leg carries fill risk.
  - At P ≈ 0.20/0.80 the hurdles shrink to about 1.1¢ + 0.8¢ = 1.9¢.
  - So the 1–5¢ gross gaps practitioners cite mostly vanish at coin-flip prices for taker-taker execution. What remains is mainly for those making markets on one leg, or at lopsided prices.
- Given 2–4% parity deviations in liquid non-sports markets and the 1–5¢ practitioner figures, sports gaps of a few cents are plausible but probably short-lived in liquid NFL/NBA moneylines. They are likely larger in thin props and futures, where lockup is also longer.
- The NBA paper's finding that within-venue arbitrage is near-nonexistent suggests professional bots keep liquid Polymarket NBA markets internally consistent. Cross-venue edges would then come from slower venues (Novig, Polymarket US) or from in-game latency.

### Gaps
- No public dataset quantifies how often or how large Kalshi vs Polymarket US vs Novig sports price gaps are. This would need original data collection, for example by polling all three APIs on the same NFL/NBA games.
- I did not fetch "Unravelling the Probabilistic Forest: Arbitrage in Prediction Markets" (Saguillo et al., arXiv 2508.03474, Aug 2025, on Polymarket) — [arXiv 2508.03474](https://arxiv.org/html/2508.03474v1). From memory, it estimates roughly $40M of realized arbitrage profit on Polymarket from Apr 2024 to Apr 2025, split between single-market and combinatorial arbitrage. That figure is unverified here; check it before citing.
- A Dagstuhl AFT 2025 paper on prediction-market arbitrage was found but not read. — [LIPIcs AFT 2025](https://drops.dagstuhl.de/storage/00lipics/lipics-vol354-aft2025/html/LIPIcs.AFT.2025.27/LIPIcs.AFT.2025.27.html)

## Frictions that erode cross-venue arbitrage: resolution mismatches, capital lockup, withdrawals, KYC/geo, USDC vs USD

### Takeaway
Cross-venue sports "arbitrage" is not riskless. The main frictions are:
- Differences in settlement sources, cancellation/void and timing rules (basis risk).
- Capital that must be pre-funded and sit unnetted on two venues.
- UMA dispute delay and vote risk on Polymarket international.
- State geo-restrictions that can change mid-position.
- Fee convexity peaking at 50¢.

### Cited Findings
- Kalshi and Polymarket can differ on the settlement source, the deadline, and how each handles a cancellation or void. A near-match on the headline question is "basis risk", not an arbitrage. — [OddsShopper, 2026](https://www.oddsshopper.com/articles/prediction-markets/prediction-market-arbitrage)
- **A real cross-venue settlement divergence:** a Super Bowl halftime (Cardi B) market was settled inconsistently between Kalshi and Polymarket, followed by a CFTC complaint. Only the headline was retrieved (page 403). — [Gambling Insider](https://www.gamblinginsider.com/news/110468/kalshi-polymarket-cardi-b-halftime-settlement-cftc-complaint)
- Kalshi writes its own contract rules and decides settlement centrally. A Massachusetts AG complaint criticizes this. — [DeFi Rate](https://defirate.com/?p=5575)
- Polymarket's rules do not always spell out these distinctions explicitly, and the burden falls on proposers to interpret them. There is a body of resolution precedents. — [Polymarket guide: All precedents](https://polymarketguide.gitbook.io/polymarketguide/resolution/all-precedents); [Steptoe](https://www.steptoe.com/en/news-publications/its-not-on-the-house-the-risks-of-ambiguity-in-prediction-markets.html)
- UMA disputes can stretch settlement to days or weeks. There are controversial non-sports cases: the UFO market and the $200M Zelensky "suit" market. — [DeFi Rate](https://defirate.com/prediction-markets/how-contracts-settle/); [CryptoSlate: Zelensky suit](https://cryptoslate.com/?p=488527); [CryptoSlate: UFO vote](https://cryptoslate.com/?p=510377)
- Positions on different venues are not netted, so each venue must be funded for the full stake, which "doubles the capital each opportunity ties up." Slippage (e.g., +130 moving to +118) can erase a gap. — [OddsShopper](https://www.oddsshopper.com/articles/prediction-markets/prediction-market-arbitrage)
- Kalshi: ACH is free, and wires are unavailable below $500k. — [OddsShopper fee schedule](https://www.oddsshopper.com/articles/prediction-markets/kalshi-fee-schedule-by-market). Polymarket US uses USD via regulated intermediaries. — [OddsShopper fees](https://www.oddsshopper.com/articles/prediction-markets/kalshi-polymarket-fees). Polymarket international uses USDC on Polygon, with on-ramp fees from Coinbase or MoonPay. — [Polymarket docs](https://docs.polymarket.com/trading/fees)
- **Geo/legal friction:**
  - Nevada (9th Cir.), Ohio and Tennessee (6th Cir.) can enforce against Kalshi. — [Bloomberg Law](https://news.bloomberglaw.com/litigation/kalshi-subject-to-ohio-tennessee-enforcement-after-new-ruling)
  - Polymarket US excludes Nevada. — [CryptoSlate snippet](https://cryptoslate.com/prediction-markets/polymarket-us-review/)
  - Minnesota's felony law took effect Aug 1 2026. — [OddsShopper](https://www.oddsshopper.com/articles/prediction-markets/prediction-market-arbitrage)
  - Novig is litigating with several states. — [Deadspin](https://deadspin.com/prediction-markets/legal-news/novig-sues-to-defend-cftc-exclusive-authority-over-prediction-markets/)

### Inferences
- **Typical sports rule-mismatch risks:**
  - Whether overtime or extra innings count.
  - Postponement windows: Kalshi often uses a fixed expiry date, while Polymarket uses a "resolves 50-50 or by date X" style.
  - Abandoned or shortened games (rain-shortened MLB, tennis retirements).
  - Official-source differences, such as a league stat correction.

  I found no documented sports-specific mismatch case in this session. These are inferred from the general rule-difference findings and should be checked contract by contract.
- **Lockup economics.** A same-day NBA arbitrage netting 1¢ per $1 pair on about $2 of deployed capital (both venues funded) earns about 0.5% per cycle. That is attractive only if capital recycles daily and withdrawals or rebalancing between venues are cheap. Moving money between Kalshi (ACH) and Polymarket international (USDC) adds on-ramp cost and days of float.
- **For a US-based user:** Polymarket international is likely inaccessible, so the USDC-vs-USD friction largely drops out. The practical trio is Kalshi, Polymarket US and Novig, all USD-funded, KYC'd and 21+ (Novig) or 18+ depending on venue (unverified). Rebalancing then depends on ACH timing.

### Gaps
- Withdrawal processing times for Kalshi, Polymarket US and Novig were not verified.
- No specific documented case of the same sports game settling differently across Kalshi and Polymarket, beyond the halftime prop.
- Minimum ages and KYC requirements by venue were not verified (Novig is 21+ per Gambling.com).

## Which venues likely have more "dumb money" vs professional market makers

### Takeaway
Kalshi has the most professional liquidity (Susquehanna, Jump, an in-house market maker, incentive programs). It also carries the largest retail, parlay-heavy flow (68% combos in Oct 2026), so its retail volume is large in absolute terms. Within-venue NBA pricing on Polymarket looks efficient. Novig and Polymarket US are smaller and thinner, so they are more likely to lag in price, but their counterparties are less well documented.

### Cited Findings
- Kalshi market makers include Susquehanna (since Apr 2024), and the industry list includes Jump Trading and in-house arms of Kalshi, Polymarket, DraftKings and FanDuel. — [Business Wire](https://businesswire.com/news/home/20240403664852/en/Kalshi-Onboards-Its-First-Dedicated-Institutional-Market-Maker); [Front Office Sports, Sep 22 2026](https://frontofficesports.com/article/demystifying-the-role-of-market-makers-in-prediction-markets/). Jump Trading has taken small equity stakes in Kalshi and Polymarket. — [Casino.org](https://www.casino.org/news/jump-trading-taking-small-stakes-in-kalshi-polymarket/)
- More third-party liquidity providers may ease concerns that platforms' in-house market-making units trade against retail. — [search summary of Front Office Sports reporting](https://frontofficesports.com/?p=250264)
- Kalshi parlays/combos rose to 68% of volume (Oct 2026). — [Sacra](https://sacra.com/research/kalshi-at-74-percent-of-us-prediction-markets)
- Sports is 43.6% of 12-month volume but 35.4% of open interest, consistent with high-turnover, short-horizon retail betting. — [VIP-Grinders](https://www.vip-grinders.com/research/prediction-markets-report/)
- Polymarket NBA markets were almost never internally arbitrageable (0.0001% of the time), with arbitrage episodes lasting seconds. — [arXiv 2605.00864](https://arxiv.org/html/2605.00864v1)
- Novig: lower liquidity than Kalshi. — [SailGP](https://sailgp.com/prediction-markets/guide/kalshi-vs-novig). Novig may itself act as market maker on thin straights. — [Casino.org](https://www.casino.org/us/predictions/novig/)

### Inferences
- Retail-heavy flow is most exploitable where prices are set by retail demand and not quickly corrected. Candidates are Kalshi combos and props, and thin Novig and Polymarket US markets. Main-line Kalshi and Polymarket moneylines are probably near-efficient.
- Kalshi's maker fees on sports discourage tight quoting at the margin. That may leave wider spreads than on Polymarket international or Novig, which is a structural reason for persistent small price differences.

### Gaps
- No source quantifies the retail vs professional share of volume on any of the three venues.
- No evidence was found on how Polymarket US order-book depth compares with the international book. Thin depth would be expected if liquidity is split across the two.
