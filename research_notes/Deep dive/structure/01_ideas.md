# Idea inventory: horizon and maker structure (working list, 2026-12-13)

Each idea: mechanism → who pays → test → status. Status is updated in the report.

## A. Horizon / calibration
1. Long-horizon favourite-longshot bias by category (Le on Kalshi, mid-based, event-clustered, ex-ante anchor).
2. Carry-neutral long-dated favourite buying: on Kalshi a position earns the same 3.5% as cash (on last-traded value),
   so the Gebele-Matthes lock-up wedge should be near zero; any remaining long-dated FLB is closer to real mispricing.
3. Zero-fee long-dated series (fee_multiplier 0: KXTRUMPOUT, KXGREENLAND, KXBTCY, KXETHY, KXGDPYEAR, KXDOED, ...): taker
   strategies there pay only the spread.
4. "By date X" hazard decay: with no event, P(YES) should decay roughly with remaining time; stale quotes would
   under-decay → sell YES / buy NO as the deadline nears.
5. Newly listed markets (first hours after open): initial maker quotes anchored at round numbers / 50¢?
6. Settlement-day / final-hour stale quotes (last hour before scheduled end).
7. Early-close look-ahead trap: close_time moves on early close (KXEOWEEK); anchor on ex-ante scheduled end. (Method.)
8. Weekend / holiday staleness of long-dated books.
9. Event-level vs contract-level FLB in multi-outcome events (Cardozo): sell-the-field across all longshots of an
   event vs single contracts.
10. Time-varying FLB: 2024-25 vs 2026 (Becker sign flip; BDW shrinking).

## B. Maker structure ("who makes money")
11. Maker vs taker returns by category × horizon × price band on the cross-category tape.
12. Trade size: are 1-lot / small takers less informed (better counterparties)?
13. Time of day / weekend flow (retail evenings, weekends).
14. Markouts (+1h, +1d, +1w) of maker fills: where is adverse selection smallest?
15. Liquidity tercile of the market: thin markets = less competition, wider spreads, less informed?
16. Side asymmetry for makers: resting on the favourite vs the longshot side (H14 says the underdog side in sports).
17. Resting-order simulation (H14 method) at 1d/1w/1m/3m horizons, favourite vs longshot side, opt/pes fills.
18. Maker fee map: only ~160 series charge makers (mostly sports, plus Fed/CPI/GDP/payrolls/Emmys/GPU); quoting
    elsewhere is fee-free.

## C. Liquidity Incentive Program (LIP)
19. Reward per $ of resting collateral per series from live books (pro-rata competition assumption).
20. Historical break-even: reward share needed to cover fill P&L (adverse selection) for a two-sided touch quoter.
21. Far-from-touch scoring: rest 1-2 ticks behind the reference price (score × 0.5 per tick) to cut fill risk.
22. Target-size gaming: snapshots are excluded when either side lacks the target; markets near that edge pay
    whoever keeps both sides above target (one-sided books pay nobody).
23. Series where the pool is large relative to depth (weekly politics: Hormuz/Suez/Babel-Mandeb, Truth Social,
    Trump-act; new series in their first days).
24. Interplay with interest: resting bids lock collateral; Kalshi pays APY on cash and positions → LIP yield is on
    top of 3.5%.
25. Program schedule prediction: programs renew weekly; positioning before new programs start.

## D. Consistency / cross-venue
26. Threshold ladders: monotonicity (bid of higher strike > ask of lower strike).
27. Bracket events: sum of asks < 1 or sum of bids > 1 after fees.
28. Kalshi vs Polymarket on non-sports (Fed, CPI, elections, geopolitics).
29. Combo/MVE legs vs single markets (combos are RFQ; prices implied by legs).

## E. Other structural
30. Interest on position at last trade price: positions whose last trade is stale/high earn more interest (tiny).
31. Fee rounding per order: 1-lot takers at extreme prices pay 1¢ on a 2¢ contract → flow at extremes is
    fee-dominated; makers at extremes in no-maker-fee series capture it.
32. Settlement disputes / rule ambiguity premia (e.g. mentions) – out of scope (other agents).
