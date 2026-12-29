# Causal transaction-fee estimator protocol — corrected 2026-12-29

## Purpose

This module deduplicates and summarizes observed transaction fees from historical TradeEvents. It provides source telemetry and a causal prior-slot fee-environment proxy. It does not estimate the exact fee of a hypothetical strategy order.

## Rules

1. Deduplicate transaction fees by signature because the collector repeats transaction-level metadata on each TradeEvent.
2. If rows for one signature disagree on fee or slot, exclude that signature rather than selecting a value.
3. An exact signature fee describes that historical participant transaction only.
4. For a fee-environment proxy, use unique signatures in the latest 32 distinct slots strictly before the decision/event slot.
5. Require at least five prior signature observations. Otherwise return no estimate and abstain.
6. Use nearest-rank p90 as the conservative environment proxy; p50 is a diagnostic comparison.
7. Exclude same-slot observations to avoid intra-slot lookahead.
8. Do not infer compute-unit price or priority-fee bid from total transaction fee when compute-unit consumption/price metadata is absent.

## Critical limitation

Historical participant transactions may have different instruction complexity, route, compute budget, priority bid, account creation and fee payer arrangements from a hypothetical strategy order. Exact event fees and prior-slot distributions are not strategy-specific execution-cost evidence.

## Integration

The old replay's `transaction` network-fee mode is now normalized to `event_fee_proxy`. It uses the exact fee on the observed market-participant event only as a labelled proxy. `prior_slot_p50` and `prior_slot_p90` use strictly prior market-participant fee distributions. None of these modes is an exact bot fee quote.

The new Run13 readiness audit reports a per-decision prior-slot fee environment and round-trip fee-share sensitivity while explicitly setting:
- `strategy_order_fee_estimate = false`
- `execution_cost_evidence_complete = false`
- `entry_authorization = false`

## Next evidence required

To estimate the strategy's own cost, obtain a transaction-shaped quote/measurement matching the intended buy/sell instructions, route/program IDs, stake, compute budget, priority fee, ATA/account creation and quote mint. Bind it to the exact candidate and snapshot, validate freshness and provider lineage, and independently approve the estimator on untouched data. Until then, execution-cost evidence remains unknown and entry authorization remains blocked.
