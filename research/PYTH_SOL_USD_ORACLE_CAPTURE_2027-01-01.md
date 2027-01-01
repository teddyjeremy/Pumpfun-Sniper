# Pyth SOL/USD Oracle Capture Integration — 2027-01-01

## Implemented

- Added `collector/pyth-sol-usd.mjs`, a bounded one-second poller for the documented Pyth Hermes latest-price endpoint.
- Feed ID is configured through repository variable `PYTH_SOL_USD_FEED_ID`; it is never hardcoded or guessed.
- API credential is read from Actions secret `PYTH_API_KEY`.
- Every observation records provider, feed ID, decoded price and confidence, exponent, Pyth publication timestamp, local receipt timestamp, and provider slot when supplied.
- Publication time is kept separate from receipt time. Updates more than five seconds old or materially future-dated are rejected as unknown.
- Missing feed ID or API credential produces explicit UNKNOWN rows, not fabricated prices.
- Collector writes `sol_usd_observations.jsonl` for every session and stops the poller during shutdown.
- Workflow syntax validation includes the module and its unit test.

## Required repository configuration

1. Add Actions secret `PYTH_API_KEY`.
2. Add Actions variable `PYTH_SOL_USD_FEED_ID` containing the verified Pyth Hermes SOL/USD 32-byte feed ID. Obtain it from Pyth's official feed list / symbology endpoint and verify the returned symbol is SOL/USD. Do not paste a guessed ID.

Official references:
- Pyth Hermes latest updates: https://docs.pyth.network/api-reference/hermes/latest-price-updates
- Pyth feed list and metadata: https://docs.pyth.network/api-reference/hermes/price-feeds
- Pyth feed-ID guidance: https://docs.pyth.network/pro/price-feed-ids

## What this does NOT establish

This is an oracle input, not a complete USD market-data source. It does not yet produce validated token circulating supply, token/USD price, or complete 30-second USD trade volume. In particular:

- Native SOL TradeEvent volume must be converted event-by-event using a contemporaneous SOL/USD observation, with strict time alignment and full event-window coverage.
- Market cap needs a defensible circulating-supply definition and a timestamped supply observation. Total supply or virtual-reserve ratios are not substitutes.
- The current Parsed Streams collector has no provider-backed gap-free stream watermark. A one-second oracle poll does not prove complete market-event capture.
- Therefore the existing USD evidence builder remains fail-closed and production market-cap/volume eligibility remains UNKNOWN until the remaining evidence is wired and coverage is proven.

## Creator distribution status

The existing creator adapter continues to veto direct successful sells by the immutable launch creator when observed before the decision. Absence of a direct sell remains UNKNOWN because token-transfer coverage and beneficial ownership are not proven. No correlation-based wallet attribution or inferred PASS has been introduced.

## Validation

The collection workflow's syntax validation now executes the Pyth normalizer tests. The collector also writes raw oracle observations so actual receipt timing, stale rates, and coverage can be measured on the next fresh collection. Do not treat the provider integration as a strategy approval or as evidence that any token passes the full production gate.
