# Transaction-fee-aware dynamic replay protocol — corrected 2026-12-29

## Scope

The replay keeps network fees separate from Pump protocol and creator fees. Its network-fee modes are research proxies only:

- `fixed`: fixed 65,000-lamport-per-side comparison assumption.
- `event_fee_proxy`: exact fee on a historical market-participant transaction, used as a proxy only.
- `prior_slot_p50` / `prior_slot_p90`: unique-signature fee percentiles from the latest 32 distinct slots strictly before the event slot.

The old CLI value `transaction` remains as a backward-compatible alias for `event_fee_proxy`. Output metadata is normalized to `event_fee_proxy`.

## Critical interpretation correction

A historical TradeEvent is an already-observed transaction by another market participant. Its exact `transaction_fee_lamports` is **not** the fee our hypothetical strategy order would pay. The same is true of the exact fee on a later participant's TradeEvent used to label a hypothetical exit state.

Therefore:
1. The exact event fee may be retained as historical transaction telemetry or used in a clearly labelled event-fee proxy sensitivity.
2. It must never be described as the strategy's exact entry or exit transaction fee.
3. Prior-slot p50/p90 values are market-participant fee-environment proxies, not calibrated quotes for our strategy transaction.
4. Neither proxy can populate approved execution-cost evidence or authorize an entry.
5. Strategy-specific network costs remain unknown until an order-shaped transaction/route, compute budget, priority-fee quote, account-creation requirements and measurement/quote provenance are available.

The replay's legacy output field names `entry_transaction_fee_lamports` and `exit_transaction_fee_lamports` are retained for compatibility. Interpret them only together with `network_fee_mode` and `network_fee_mode_semantics`; when mode is `event_fee_proxy`, these values are participant-fee proxies, not bot fees.

## Causal prior-slot proxy

1. Deduplicate transaction-level fees by signature.
2. Reject conflicting fee or slot observations for a signature.
3. Use unique signatures in the latest 32 distinct slots strictly before the event slot.
4. Require at least five prior signature observations; otherwise abstain.
5. Use nearest-rank p90 as the conservative environment proxy; p50 is a diagnostic comparison.
6. Exclude same-slot and future observations.
7. Do not infer priority-fee price from total transaction fee when compute-unit consumption or compute-unit price is absent.

## Data coverage

The older S1–S5 compact archives did not carry transaction fee fields on every TradeEvent; their historical raw-transaction join was only 33.33% of unique signatures. The newer Run13 Parsed Streams artifact contains 43,157 TradeEvent rows, 42,960 unique signatures, and a transaction fee on every row; all repeated-signature observations agree on fee and slot. The Run13 prior-slot fee environment audit is documented in `research/PRIOR_SLOT_TRANSACTION_FEE_ENVIRONMENT_AUDIT_RUN13_2026-12-29.md`.

Full metadata coverage does not turn participant fees into bot execution quotes.

## Safety

Research only. No transaction signing, live trading, wallet access, Helius/RPC calls or production execution is enabled. The integrated rule strategy's approved utility-estimator registry remains empty until independently validated strategy-order execution evidence exists.
