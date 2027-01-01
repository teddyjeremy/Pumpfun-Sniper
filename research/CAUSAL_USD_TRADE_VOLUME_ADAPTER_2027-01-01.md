# Causal USD Trade-Volume Adapter — 2027-01-01

## Implemented

Added `analysis/build_usd_volume_evidence.py` to convert each observed successful Pump.fun SOL-quoted TradeEvent into USD gross volume using a causally valid Pyth SOL/USD observation.

The adapter:
- Restricts quote asset to wrapped SOL (WSOL); unknown/non-WSOL quote rows are excluded.
- Uses the event's on-chain timestamp and slot, not notification receipt time, for the 30-second window.
- Uses only Pyth observations published no later than the event timestamp, received no later than the launch decision, and at most two seconds old at the event.
- Converts each trade independently (lamports / 1e9 × contemporaneous SOL/USD), then aggregates gross buy-plus-sell USD volume.
- Enforces the launch decision slot; events beyond it cannot leak into the snapshot.
- Preserves event-level lineage: signature, slot, instruction index, event timestamp, lamports, oracle publication/receipt times, and converted USD.
- Emits an audit and explicit UNKNOWN status when oracle alignment or stream coverage is insufficient.

## Critical fail-closed rule

The Parsed Streams collector currently writes `stream_coverage_status=unknown`. Therefore this adapter will not label any real session's 30-second volume as complete or PASS. Local event counts are not proof of expected event counts. A provider-backed gap-free watermark or independently validated coverage audit is still required.

## What remains separate

This module does not create market-cap evidence. A valid market-cap observation still needs a defensible circulating-supply definition and contemporaneous token price. Total mint supply, FDV, virtual reserves, and reserve-derived proxies are not accepted as circulating supply.

The existing `build_market_usd_evidence.py` continues to require independently source-attributed cap, supply, token-price, SOL/USD and complete-volume fields. The new adapter is an upstream volume component, not a shortcut around those requirements.

## Tests

Added tests for causal oracle joins, future oracle exclusion, stale oracle exclusion, unknown stream coverage, decision-slot exclusion, quote-asset validation, failed-event exclusion and exact 30-second window boundaries.
