# USD Market Evidence Separation and Fail-Closed Validation — 2027-01-01

## Why this change was necessary

The collector's existing `market_snapshots.jsonl` contains post-instruction Pump.fun virtual-curve reserve state and the market-window file contains gross observed native-SOL volume. Neither is USD market capitalization or 30-second USD volume. Passing reserve snapshots directly to the USD eligibility gate obscured the distinction between raw measured chain data and the required USD evidence.

## Changes

Added `analysis/build_market_usd_evidence.py`. It accepts only explicitly sourced point-in-time USD market records and validates:
- Market cap in USD.
- 30-second rolling volume in USD.
- Exact 30-second window and USD units.
- Explicit circulating-supply basis.
- Separate token price, circulating-supply, and SOL/USD source identifiers and timestamps.
- Observed timestamp and slot.
- Complete sample coverage.

It does not:
- Convert native-SOL volume using a current or stale SOL/USD price.
- Treat virtual reserve ratios as market cap.
- Treat total token supply or FDV as circulating market cap.
- Fill missing fields with estimates.

Invalid and incomplete rows are rejected with a reason in `market_usd_evidence_audit.json`.

The collection workflow now writes `market_evidence.jsonl` from a distinct `market_usd_source.jsonl` input and passes that normalized file to the production eligibility gate. Raw `market_snapshots.jsonl` and `market_window_metrics.jsonl` remain available for diagnostics, but they are no longer passed as if they were USD evidence.

## Current status

The collector does not yet produce `market_usd_source.jsonl`. Therefore the new adapter produces an empty normalized evidence file and the market gate remains UNKNOWN. This is intentional. No USD source has been fabricated or inferred from native-SOL measurements.

The policy's `min_volume_30s_usd` is also still null pending evidence-based calibration, so even a source record with cap and volume values cannot pass the market policy until that threshold is established.

## Tests

Seven tests cover:
1. Complete point-in-time USD evidence.
2. Native-SOL volume rejected as USD.
3. Virtual-reserve proxy rejected as market cap.
4. Total supply rejected as circulating supply.
5. Incomplete rolling-window coverage rejected.
6. Missing contemporaneous SOL/USD timestamp rejected.
7. Incorrect volume window or unit rejected.

## Validation

- Full eligibility gate and market adapter tests: run 53168972329, success.
  https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53168972329
- Collector validation: run 53168972362, success.
  https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53168972362

## Remaining work

A real provider-backed market source still needs to be implemented. It must deliver a decision-time token price, circulating supply, contemporaneous SOL/USD conversion, and fully covered rolling 30-second USD volume with timestamps/slots and source lineage. Until that exists and the volume threshold is calibrated, the production market gate must remain closed.

No fresh collection, strategy replay, or live trade was run.
