# Data and API availability for studying sports markets on Kalshi, Polymarket and Novig, plus benchmark odds and event data

Research date: 2026-12-09. About 22 tool calls. Official docs were used where they could be reached: docs.kalshi.com, docs.polymarket.com, the data-api.polymarket.com OpenAPI spec and docs.novig.com. Third-party and vendor claims are marked as such. Anything from background knowledge that this session did not verify is labelled "unverified" and placed under Inferences or Gaps.

## Kalshi API: endpoints, historical trades and taker side, candlesticks, orderbook, websockets, rate limits, auth, demo, bulk data

### Takeaway
Kalshi's public REST market data needs no key. It covers markets, events, series, trades with an explicit taker side, 1m/1h/1d candlesticks and orderbook snapshots. Data older than a rolling cutoff moves to separate `/historical/*` endpoints. Kalshi does not serve historical orderbook depth, so depth has to be recorded live from the websocket or bought from a vendor. Kalshi offers no official bulk dump.

### Cited Findings
- Base URLs: production is `https://external-api.kalshi.com/trade-api/v2`, also reachable as `https://api.elections.kalshi.com/trade-api/v2`. Demo is `https://external-api.demo.kalshi.co/trade-api/v2`, also `https://demo-api.kalshi.co/trade-api/v2`. — [Kalshi Get Trades](https://docs.kalshi.com/api-reference/market/get-trades)
- Endpoint catalogue:
  - Markets: Get Markets, Get Market, Get Series, Get Series List, Get Series Fee Changes.
  - Events: Get Events, Get Event, Get Event Metadata, Get Multivariate Events, Get Event Fee Changes, Get Event Forecast Percentile History.
  - Trades: Get Trades.
  - Candlesticks: Get Market Candlesticks, Batch Get Market Candlesticks, Get Event Candlesticks.
  - Orderbook: Get Market Orderbook, Get Multiple Market Orderbooks.
  - Demo environment page: `/getting_started/demo_env`.
  - Source: [Kalshi docs index (llms.txt)](https://docs.kalshi.com/llms.txt)
- `GET /markets/trades`:
  - Parameters: `limit` (default 100, max 1000), `cursor`, `ticker`, `min_ts`/`max_ts` (Unix seconds; milliseconds return 400) and `is_block_trade`.
  - Trade fields: `trade_id`, `ticker`, `count_fp`, `yes_price_dollars`, `no_price_dollars`, `created_time` (ISO 8601) and `is_block_trade`.
  - Source: [Kalshi Get Trades](https://docs.kalshi.com/api-reference/market/get-trades)
- **Taker side is exposed.** `taker_outcome_side` (yes/no) and `taker_book_side` (bid/ask) are required fields. The older `taker_side` is deprecated and was "not removed before May 28, 2026". Prices are now fixed-point dollar strings, not integer cents. The OpenAPI spec sets `security: []`, meaning no auth. — [Kalshi Get Trades](https://docs.kalshi.com/api-reference/market/get-trades)
- Candlesticks are served at `GET /series/{series_ticker}/markets/{ticker}/candlesticks`.
  - `period_interval` must be 1, 60 or 1440 minutes. One request covers at most 5,000 periods, about 3.5 days of 1-minute candles.
  - Each candle carries OHLC for `yes_bid` and `yes_ask`, OHLC plus mean and previous for traded `price`, `volume_fp` and `open_interest_fp`.
  - Markets that settled before the historical cutoff are only available from `GET /historical/markets/{ticker}/candlesticks`.
  - No auth is declared.
  - Source: [Kalshi Get Market Candlesticks](https://docs.kalshi.com/api-reference/market/get-market-candlesticks)
- Historical split: `GET /historical/cutoff` returns `market_settled_ts`, `trades_created_ts`, `orders_updated_ts` and `market_positions_last_updated_ts`. Records older than the cutoff move from the live endpoints to these:
  - `GET /historical/markets`
  - `GET /historical/markets/{ticker}`
  - `GET /historical/markets/{ticker}/candlesticks`
  - `GET /historical/trades`
  - `GET /historical/fills`, `/historical/orders`, `/historical/positions`
  - Events and series stay on their original endpoints. Pagination is the same cursor scheme. The page gives no lookback depth; the cutoffs "advance forward over time".
  - Source: [Kalshi Historical Data](https://docs.kalshi.com/getting_started/historical_data)
- Public websocket channels:
  - Orderbook Updates (snapshot plus delta)
  - Market Ticker
  - Public Trades
  - Market Positions
  - Market & Event Lifecycle, including multivariate and cover variants
  - CF Benchmarks and Pyth value feeds
  - Authenticated channels: User Fills, User Orders, Order Group Updates, Communications
  - The specs are at `/asyncapi.yaml` and `/openapi.yaml`.
  - Source: [Kalshi docs index](https://docs.kalshi.com/llms.txt)
- Rate limits use a token model. Each authenticated request costs 10 tokens by default, and Read and Write budgets are separate.
  - Prediction-market Read/Write budgets in tokens per second: Basic 200/100, Advanced 300/300, Expert 600/600, Premier 1,200/1,200, Paragon 2,400/2,400, Prime 4,800/4,800, Prestige 12,000/9,600.
  - Basic comes with signup. Advanced is unlocked by calling "Upgrade Account API Usage Level" after placing an API order.
  - Websocket connections: 200 for Basic through Expert, 500 for Premier, 750 for Paragon, 1,000 for Prime and Prestige.
  - A 429 comes with no Retry-After header, so use exponential backoff.
  - Unauthenticated public requests have separate limits. Publicly cacheable market data responses (`Cache-Control: public`) carry no rate-limit headers.
  - Source: [Kalshi Rate Limits](https://docs.kalshi.com/getting_started/rate_limits)
- Third-party vendors say Kalshi's public market data needs no auth, and that Kalshi does not republish historical book depth, so depth cannot be backfilled. — [Probalytics](https://www.probalytics.io/); [TickFoundry](https://tickfoundry.com/)

### Inferences
- The taker-vs-maker hypothesis can be tested directly on Kalshi, and for free. Every public trade records which side was the aggressor (`taker_outcome_side`). The taker's return is the payoff of that side minus the price paid, and the maker earns the mirror image.
- For "convergence to kickoff", 1-minute candles with bid and ask OHLC are enough, and they come with spreads. A 3-hour game window fits easily inside the 5,000-period cap.
- For in-play reaction to goals, raw trades (second-resolution `created_time`) and 1-minute bid/ask candles exist historically. Sub-minute quote changes do not. You must record the `orderbook_delta` / ticker websocket yourself going forward, or buy tick data from a vendor (see the third-party section).
- No key is needed for market data. Keys (RSA-signed) are only needed for portfolio endpoints, user websocket channels and trading. Authenticating also gives a known budget instead of the unauthenticated public limit, which the docs do not quantify.

### Gaps
- I did not verify which websocket channels can be subscribed to without auth. Historically the Kalshi WS connection itself required signed headers even for public channels. Check `/websockets/websocket-connection`.
- I found no documented lookback depth for historical trades and no unauthenticated rate-limit number.
- I found no official bulk download (S3, flat files) from Kalshi.
- The Get Market Orderbook depth parameter was not checked. It is only a current snapshot.

## Polymarket: Gamma, CLOB, Data API, websockets, on-chain data, maker vs taker, Polymarket US

### Takeaway
Polymarket market data is fully public with no keys: Gamma for metadata, CLOB for books and price history, and the Data API v2 for trades and price history. The Data API v2 `/v2/trades` defaults to taker-only rows. Full fill-level history with maker and taker wallets can be rebuilt from Polygon `OrderFilled` events via Dune, Hugging Face dumps or RPC. Polymarket US (the CFTC-regulated exchange) is a separate API with a different protocol.

### Cited Findings
- Base URLs: Gamma `https://gamma-api.polymarket.com`, Data API `https://data-api.polymarket.com`, CLOB `https://clob.polymarket.com`. All limits are per IP and enforced by Cloudflare, which throttles (delays or queues) rather than rejects. — [Polymarket Rate Limits](https://docs.polymarket.com/api-reference/rate-limits)
- Rate limits per 10 seconds:
  - Gamma: general 4,000; `/events` 500; `/markets` 300; `/public-search` 350; `/tags` 200.
  - Data API v1: general 1,000; `/trades` 200.
  - Data API v2: general 800; `/v2/trades` 300; `/v2/prices-history` 200.
  - CLOB: `/book` 1,500; `/books` 500; `/price` and `/midpoint` 1,500; `/prices-history` 1,000; `/data/trades` 500.
  - Websocket limits are not on this page.
  - Source: [Polymarket Rate Limits](https://docs.polymarket.com/api-reference/rate-limits)
- CLOB `GET /prices-history`:
  - Parameters: `market` (asset/token ID), `startTs`, `endTs`, `interval` (`max`, `all`, `1m`, `1w`, `1d`, `6h`, `1h`) and `fidelity` in minutes (default 1).
  - Returns `history: [{t, p}]`. The spec has `security: []`.
  - Source: [Polymarket timeseries docs](https://docs.polymarket.com/developers/CLOB/timeseries)
- Known limitation: GitHub issue #216 reports that CLOB prices-history for **resolved** markets only returns data at 12-hour or coarser granularity; 1-hour requests come back empty. No maintainer fix was seen. — [py-clob-client issue #216](https://github.com/Polymarket/py-clob-client/issues/216)
- Data API v2 `/v2/prices-history` (OpenAPI spec 0.1.0):
  - `token_id` is required. Use exactly one of `start`/`end`, `interval` or `as_of`. `start` alone is capped at 15 days back.
  - `bucket_seconds` runs from 60 to 86400. If omitted, the server picks a width that keeps the series under about 2,500 points.
  - **Retention floors:** 3-hour and 12-hour buckets go back to 2022-11-18. 1-minute data covers at least 7 days, 5-minute at least 60 days, 30-minute at least 90 days.
  - `limit` is capped at 10,000, with cursor paging. Resolved markets get a settlement point.
  - Source: [Data API v2 OpenAPI](https://data-api.polymarket.com/v2/openapi.json)
- Data API v2 `/v2/trades`:
  - Filters: `user`, `condition`/`condition_id`, `event_id` and `side` (BUY/SELL). `limit` max 1000, cursor paging; `offset` is rejected with 400.
  - **`taker_only` defaults to true**, so each fill appears once, on its taker side. Set it to false to include maker rows.
  - Rows (per the activity schema) include `proxy_wallet`, `side`, `size`, `usdc_size`, `price`, `token_id`, `timestamp` and `transaction_hash`.
  - Windows: condition and event queries use a fixed 3-year window; the bare feed covers the current and previous month.
  - Source: [Data API v2 OpenAPI](https://data-api.polymarket.com/v2/openapi.json)
- A third-party migration guide refers to a Data API v1 to v2 migration "before October 24" and to replacing `fidelity` with `bucket_seconds`. I could not load the page (SSL error), so this is unverified. — [Bravado blog via search snippet](https://www.bravadotrade.com/blog/polymarket-data-api)
- Websocket specs:
  - Market channel: `asyncapi.json`
  - Sports channel: `asyncapi-sports.json`
  - User channel: `asyncapi-user.json`
  - RFQ channels
  - The docs index includes a page titled "Migrate from RTDS to PolyBolt", which suggests the RTDS real-time data service is being superseded by "PolyBolt".
  - Source: [Polymarket docs index](https://docs.polymarket.com/llms.txt)
- On-chain data:
  - Dune decodes the CTF Exchange. `polymarket_polygon.market_trades` holds fills with price, shares, USD amount, fee, maker and taker wallets, and tx hash.
  - Each trade emits several `OrderFilled` events: one pairs the resting maker with the taker wallet, another lists the exchange contract as taker. Naive maker/taker labels can therefore mislabel the active trader as the "maker".
  - Source: [Dune prediction markets](https://dune.com/data/prediction-markets); [onchaindivers substack](https://onchaindivers.substack.com/p/decoding-polymarket-how-a-7400-usdc)
- Hugging Face `SII-WANGZJ/Polymarket_data` has a raw `orderfilled.parquet` of about 689M records, a processed `trades.parquet` and a `users.parquet` that splits fills into maker and taker rows. `TimeSeventeen/Polymarket-v1` covers only the first-generation CTF Exchange. GitHub `rocklabs-io/polymarket-dataset` advertises tick-level data. — [HF SII dataset](https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data/blob/main/README.md); [HF TimeSeventeen](https://huggingface.co/datasets/TimeSeventeen/Polymarket-v1); [rocklabs GitHub](https://github.com/rocklabs-io/polymarket-dataset)
- Dwellir published a guide to rebuilding full trade history from Polygon logs via RPC. — [Dwellir blog](https://www.dwellir.com/blog/polymarket-historical-data)
- Polymarket US:
  - Unofficial SDKs (Rust `polymarket-us`, Go) use `gateway.polymarket.us` for public market data and `api.polymarket.us` for authenticated calls, which are Ed25519-signed with `X-PM-*` headers. Keys come from polymarket.us/developer.
  - The Go client warns that the US exchange "is a different protocol from the crypto Polymarket CLOB API".
  - Source: [docs.rs polymarket-us](https://docs.rs/crate/polymarket-us/latest/source/README.md); [Go client](https://pkg.go.dev/github.com/jaracah/polymarket-us-go)
- A third-party guide says the Polymarket US public gateway covers markets, events, books, BBO and price history with no key, at about 25 req/s per IP. — [QuantVPS](https://www.quantvps.com/blog/polymarket-us-api-available) (secondary source)

### Inferences
- Taker vs maker on Polymarket: `/v2/trades` (taker side by default) gives the aggressor direction straight from the API. For full maker attribution and fees, the on-chain `OrderFilled` data is the gold standard, but it needs deduplication of the exchange-as-taker leg. Using the transaction-level event where the taker is not the exchange contract is the usual fix.
- For pre-kickoff convergence on resolved markets, the CLOB endpoint is effectively limited to 12-hour bars. Better options: Data API v2 (1-minute data guaranteed only for 7 days, so collect promptly), rebuilding a price series from on-chain fills (every trade, block timestamp at about 2-second resolution), or recording live websocket data.
- Historical orderbook depth is not available from Polymarket. It has to be recorded live from the market websocket, or bought (see the third-party section).
- No API key is needed for any Polymarket international read endpoint. Keys (L1/L2 CLOB creds) are only needed for trading and the user channel. Polymarket US appears to need Ed25519 keys for authenticated endpoints, but its public gateway is reportedly open.

### Gaps
- I did not inspect the Gamma sports endpoints (`/sports`, sport tag IDs, `gameStartTime` fields) or the sports websocket payload, which reportedly pushes live scores. The asyncapi-sports spec exists but I did not read it.
- I did not confirm Goldsky subgraph availability or URLs (search returned nothing specific).
- The official Polymarket US docs could not be reached. Its endpoint list, websocket URL and history depth are unverified.
- The deprecation date for Data API v1 is unconfirmed.

## Novig: public or partner API, historical data, websockets

### Takeaway
Novig (relaunched on 2026-08-04 as a CFTC DCM, Ludlow Exchange LLC) has a self-serve trading API documented at docs.novig.com, with signed REST, an OpenAPI 3.1 spec and a websocket for the book and fills. I found no evidence of public unauthenticated market data or historical trade endpoints, so plan to supply keys and record live.

### Cited Findings
- Every request is signed with Ed25519 or P-256 (test with `POST /v3/echo`). There are two key types: a management key (opens and funds subaccounts, cannot trade) and a per-subaccount trading key. REST covers the market catalog and orders. One websocket streams the order book and your fills, and there is a private order stream. Base URLs are on an "Environments" page. — [Novig docs](https://docs.novig.com)
- A third-party listing says account holders create keys in their settings with no approval step or fee. It also mentions a play-money paper exchange for testing and fee rebates for active market makers. — [apis.io Novig](https://apis.io/providers/novig/); [sportsapis.dev](https://sportsapis.dev/novig-api) (secondary)
- Novig launched nationwide on 2026-08-04 as a sports-focused prediction market for users aged 21 and over. — [Covers](https://www.covers.com/industry/novig-launches-sports-focused-prediction-market-platform-nationwide-aug-4-2026); [casino.org](https://casino.org/news/prediction-markets-novig-launches-nationwide)
- SportsGameOdds and OddsPapi re-serve Novig prices in a sportsbook-style odds schema. — [SportsGameOdds](https://sportsgameodds.com/bookmakers/novig-odds-api); [OddsPapi blog](https://oddspapi.io/blog/?p=4689)

### Inferences
- Novig data almost certainly requires the user's own account and API key. Historical Novig prices would come from self-recording or from aggregators like SportsGameOdds/OddsPapi, whose snapshot history depth was not verified.
- Novig is the smallest, newest venue. Expect thinner history (only since August 2026) and lower statistical power.

### Gaps
- `docs.novig.com/environments` returned 404, so hostnames are unconfirmed.
- Rate limits, public trade tape and historical endpoints are undocumented in what I could read. I found no Novig taker/maker field.

## Third-party datasets and aggregators (dumps, Dune, vendors, academic data)

### Takeaway
Free options are Dune (Polymarket on-chain) and Hugging Face Polymarket dumps. For Kalshi, the free route is to crawl the official API yourself. Many commercial vendors now sell tick and L2 data for both venues. I did not confirm public replication data from the academic Kalshi papers.

### Cited Findings
- TickFoundry sells full-depth books and trades for Polymarket and Kalshi as parquet or CSV plus REST, with Kalshi trades from 2021 and some book capture starting in late 2026. Probalytics sells normalized trades and books, and states that books cannot be backfilled. Kingsets and DeltaBase sell bulk CSV and BigQuery access; DeltaBase's free beta covers the last 7 days only. PredictionData.dev and KalshiEye sell tick-level books, with KalshiEye's Polymarket data in daily Parquet. Also listed: LycheeData, CryptoStruct, NarwhalAPI comparison. — [TickFoundry](https://tickfoundry.com/); [Probalytics](https://www.probalytics.io/); [Kingsets](https://kingsets.com/); [DeltaBase](https://www.deltabase.tech/); [PredictionData.dev](https://predictiondata.dev/); [KalshiEye](https://kalshieye.com/data/polymarket/); [LycheeData](https://lycheedata.com/kalshi-historical-data); [CryptoStruct](https://cryptostruct.com/prediction-markets); [Narwhal compare](https://narwhalapi.com/compare/kalshi-polymarket-historical-data)
- Hugging Face Polymarket dumps and Dune tables: see the Polymarket section. — [HF SII](https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data/blob/main/README.md); [Dune](https://dune.com/data/prediction-markets)

### Inferences
- Historical L2 depth (needed for maker-queue and liquidity studies) is only available for periods when a vendor or the user was recording. The cheapest path is to start a websocket recorder now for Kalshi, Polymarket and Novig sports markets.

### Gaps
- Bürgi, Deng and Whelan's Kalshi study is known (unverified) as "Makers and Takers: The Economics of the Kalshi Prediction Market" (2025). I could not confirm a public replication dataset; search returned nothing.
- I did not find Kaggle Kalshi datasets, PolymarketAnalytics or Oddpool data terms, and I did not verify vendor pricing.

## Sportsbook odds benchmarks (The Odds API, Pinnacle, Betfair, football-data.co.uk, others)

### Takeaway
Betfair Exchange historical data (free 1-minute Basic tier; paid 1-second and 50ms tiers with volume) is the best timestamped benchmark for soccer. The Odds API has 5-minute historical snapshots on paid plans. Pinnacle's public API closed on 2025-07-23, so Pinnacle closing lines now come from football-data.co.uk (soccer) or resellers.

### Cited Findings
- Betfair historic data portal tiers: Basic is free at 1-minute intervals with no volume (last traded price). Advanced is paid at 1-second intervals with volume (top-3 ladder). Pro is paid at 50ms with volume (full ladder). — [Betfair Hub](https://www.betfair.com.au/hub/education/how-to-model/historical-data-sources/); [historicdata.betfair.com](https://historicdata.betfair.com/); [Feed spec PDF](https://historicdata.betfair.com/files/Betfair-Historical-Data-Feed-Specification.pdf)
- Secondary sources quote Betfair soccer at about £69/month (Advanced) and £230/month (Pro). This is not confirmed on the official site. — [botblog](https://botblog.co.uk/betfair-api-key/); [GitHub issue Acusick1/odds #507](https://github.com/Acusick1/odds/issues/507)
- A Betfair live API key reportedly involves a one-off £499 fee, with delayed keys free. — [botblog](https://botblog.co.uk/betfair-api-key/) (secondary)
- The Odds API has historical snapshots at 5-minute intervals from September 2022 and 10-minute intervals from June 2020, on paid plans only. — [The Odds API historical](https://the-odds-api.com/historical-odds-data/); [V4 docs](https://the-odds-api.com/liveapi/guides/v4/)
- Pinnacle: "access to Pinnacle API suite has been closed for the general public since July 23rd, 2025". Bespoke data is offered to select bettors, partners and academic researchers via api@pinnacle.com. — [Pinnacle API docs GitHub](https://github.com/pinnacleapi/pinnacleapi-documentation); [sportsapis.dev](https://sportsapis.dev/pinnacle-api)
- A sports-modelling knowledge base recommends football-data.co.uk's Pinnacle closing-odds columns as a fallback. Resellers such as SharpOddz and PinnOdds re-serve Pinnacle lines; some scrape them, which adds delay, and PinnOdds says it does not provide historical or closing lines. — [sports-models-kb](https://sports-models-kb.pages.dev/pinnacle-api); [PinnOdds review](https://sportsapis.dev/apis/pinnodds); [SharpOddz](https://sportsapis.dev/apis/sharpoddz)
- TheRundown and OddsPapi also offer historical and closing-line APIs. — [TheRundown](https://therundown.io/historical-odds-api); [OddsPapi](https://oddspapi.io/blog/historical-odds-api/)

### Inferences
- For favourite-longshot bias tests, de-vig against Pinnacle closing odds (football-data.co.uk for soccer) or Betfair last traded price at kickoff. For US sports, The Odds API historical snapshots (paid) are the most accessible multi-book source.
- Betfair Pro (50ms) is the best benchmark for in-play goal-reaction timing. Betfair suspends markets on goals, and the suspension timestamp is itself a useful event-time proxy.

### Gaps
- I did not verify OddsJam, SportsDataIO, OpticOdds or Unabated pricing or granularity.
- I did not verify football-data.co.uk's current Pinnacle columns after the API closure, and exact The Odds API plan prices were not captured.
- Betfair historic data access from outside UK/Ireland or Australia accounts may be restricted (forum thread seen, not read). — [Betfair forum](https://forum.betangel.com/viewtopic.php?t=32489)

## Timestamped in-game event data (goals and plays with wall-clock timestamps)

### Takeaway
Second-level wall-clock event times are reliably available from paid feeds (Sportradar has `wall_clock` and created/updated times, and Opta/Stats Perform is similar). Free open datasets mostly give game-clock rather than wall-clock times. For goal event studies, combining a free source's match-minute with an exchange-suspension timestamp (Betfair) or a self-recorded live feed is the practical approach.

### Cited Findings
- Sportradar NFL/NCAAFB play-by-play includes `wall_clock` ("timestamp of the start of a play or event entry"), a `sequence` field usable as a Unix-style ordering timestamp, and created and updated times. Sportradar basketball APIs have a changelog entry on a new timestamp format. — [Sportradar NFL PBP](https://developer.sportradar.com/football/reference/nfl-play-by-play); [Sportradar basketball timestamp changelog](https://developer.sportradar.com/sportradar-updates/changelog/basketball-apis-new-timestamp-format)
- Latency figures are vendor marketing: iSports says under 10s for most events, sportapi claims 500ms on its real-time tier and 1 to 5s on standard, LSports claims 0 to 1s. Streaming video runs 20 to 30s behind. — [iSports](https://www.isportsapi.com/en/blog/others-2323-2026-guide:-optimize-sports-data-api-latency,-reliability-&-real-time-performance.html); [sportapi](https://www.sportapidata.com/); [LSports](https://www.lsports.eu/blog/best-sports-data-apis)
- An Apify NBA play-by-play scraper exposes `time_wallclock` (UTC). The NBA Stats PlayByPlayV3 endpoint is wrapped by `nba_api` and by hoopR. — [Apify scraper](https://apify.com/sportsverse/nba-play-by-play-scraper?fpr=p2hrc6); [hoopR](https://rdrr.io/cran/hoopR/man/nba_live_boxscore.html)

### Inferences
- These points are from background knowledge and were not verified in this session:
  - StatsBomb open data event `timestamp` is elapsed time within the period (millisecond precision), not wall-clock. Kickoff wall-clock time must be estimated separately.
  - nflfastR includes a `time_of_day` (UTC) field per play.
  - ESPN's undocumented site APIs give play-by-play with `wallclock` for some sports.
  - API-Football gives the event minute only.
- Polymarket's sports websocket and Kalshi lifecycle events may help align market time with game time. This is unverified.

### Gaps
- I could not verify the nba_api, nflfastR, StatsBomb, API-Football or ESPN timestamp fields or their accuracy, and I found no published accuracy or latency audits.
- I did not capture Opta/Stats Perform access terms or costs.

## Which sources need user-supplied API keys

### Takeaway
No key is needed for: Kalshi public market data REST, all Polymarket international read APIs (Gamma, CLOB market data, Data API), Dune browsing, Hugging Face dumps, and the Betfair Basic historical tier (a Betfair account is likely needed; unverified). Keys or accounts are needed for: Kalshi portfolio/trading and user websocket channels, Polymarket trading/user channel and Polymarket US authenticated endpoints, all Novig API use, The Odds API (key on every request; history only on paid plans), Betfair paid tiers and live API, Sportradar and Opta, and the Dune API.

### Cited Findings
- Kalshi trades and candlesticks declare `security: []`. — [Kalshi Get Trades](https://docs.kalshi.com/api-reference/market/get-trades); [Kalshi candlesticks](https://docs.kalshi.com/api-reference/market/get-market-candlesticks)
- Polymarket prices-history declares `security: []`, and limits are per IP. — [Polymarket timeseries](https://docs.polymarket.com/developers/CLOB/timeseries); [Polymarket rate limits](https://docs.polymarket.com/api-reference/rate-limits)
- Novig requires every request to be signed. — [Novig docs](https://docs.novig.com)
- The Odds API historical data is only on paid plans. — [The Odds API](https://the-odds-api.com/historical-odds-data/)
- Polymarket US authenticated endpoints use Ed25519 keys from polymarket.us/developer. — [Go client](https://pkg.go.dev/github.com/jaracah/polymarket-us-go)

### Inferences
- A minimal free pipeline:
  - Kalshi REST crawl of trades (with taker side) and 1-minute candles for sports series.
  - Polymarket Gamma metadata plus Data API v2 trades, plus Dune or Hugging Face on-chain fills.
  - Betfair Basic for soccer benchmarks.
  - football-data.co.uk closing odds.
  - Self-recorded websockets for depth and in-play data.
- Paid upgrades with the most value: Betfair Pro or Advanced (in-play timing), The Odds API paid (US sports lines), and a Sportradar or vendor feed for wall-clock event times.

### Gaps
- Unverified: whether the Kalshi websocket needs auth for public channels, whether Polymarket US public endpoints are open in practice, and whether Novig has any read-only public endpoints.
