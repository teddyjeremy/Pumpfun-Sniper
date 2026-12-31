# Causal market-window metrics v2 — 2026-12-31

## Why the collector changed

The earlier rolling-volume tracker used notification receipt order and a rolling event array. If a later chain event was delivered before an earlier event, the later event could be included in the earlier event's cumulative volume or event count. That is a lookahead risk.

## V2 ordering contract

The tracker now receives and uses:
- on-chain TradeEvent timestamp;
- chain slot;
- transaction index, when supplied;
- instruction index and inner-instruction index, when supplied.

Rules:
1. A lower slot is prior to a higher slot.
2. Within a slot, transaction index is required to order different transactions.
3. Within the same transaction, instruction and inner-instruction indexes are used when available.
4. Same-slot events without enough order metadata are excluded from the current event's totals and mark the row `ordering_coverage=partial`.
5. Timestamp-only fallback is strict: a same-second event is not treated as prior.
6. Live stream completeness is always `unknown_live_stream_no_slot_watermark`. A row may be correctly ordered relative to observed events without proving that every earlier notification has arrived.

The emitted metrics retain raw lamports and native-SOL values, record transaction/instruction order, and explicitly state that USD conversion, market cap, migrated-pool volume and executable liquidity are not supplied.

## Reserve snapshot v2

Curve snapshots now retain transaction/instruction ordering metadata and use schema `pumpfun-curve-reserve-snapshot-v2`. They remain post-instruction virtual-curve reserve states, not executable quotes, fills, USD market cap or migrated-pool liquidity.

## Validation

- `collector/test-market-window-metrics.mjs` tests rolling 30-second windows, since-first-captured-trade totals, reserve snapshots, out-of-order delivery, same-slot ambiguity, and same-slot transaction-index ordering.
- Collector validation run **52994008626** passed the v2 market-window tests.
- Real-world evidence audit run **52994101811** passed the updated audit tests.

## Important limitation

The tracker cannot prove stream completeness without a slot watermark or an offline gap audit. The real-world evidence audit therefore reports observed curve reserve snapshots separately from complete market-state snapshots and adds a blocker when volume-stream completeness is unproven. It does not treat reserve snapshots or partial volume as complete market eligibility evidence.
