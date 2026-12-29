# Sell-simulation evidence contract — offline v1

Status: implemented as a deterministic offline validator and policy integration. No RPC calls, route discovery, wallet signing, or live execution are performed.

## Why this contract exists

A boolean `success=true`, route label, amount, and slot are not enough to establish that a sell simulation applies to the position being evaluated. The policy now requires a simulation result to match the intended mint, token account, quote mint, exact raw token amount, ordered route program IDs, and exact snapshot slot.

## Required expected context

The caller must independently supply:

- `mint`: intended token mint.
- `token_account`: exact token account whose balance is being sold.
- `quote_mint`: exact output asset mint; SOL and WSOL are not interchangeable labels.
- `input_amount_raw`: exact positive integer amount in token base units.
- `route_program_ids`: non-empty, ordered program ID sequence (repeated program IDs are permitted when the route invokes a program more than once) expected for the route.
- `snapshot_slot`: exact slot of the state snapshot against which the simulation was evaluated.
- `evaluated_at`: timezone-aware ISO-8601 timestamp for the decision evaluation.

If this expected context is absent or incomplete, sellability is unknown and the policy abstains.

## Required simulation evidence

The evidence must include:

- `status=simulated` and explicit boolean `success=true`.
- Exact `mint`, `token_account`, `quote_mint`, and `input_amount_raw`.
- Exact ordered `route_program_ids`.
- `simulation_slot` equal to the expected snapshot slot.
- Commitment of `confirmed` or `finalized`; processed-only evidence is insufficient.
- Positive integer `output_amount_raw` and `min_output_amount_raw`, with minimum output no greater than simulated output.
- Non-empty `provider_id`, `provider_version`, and `simulation_id`.
- Timezone-aware `observed_at` and `expires_at`; evidence must not be from the future and must remain unexpired at evaluation time.

Raw amounts accept only exact Python integers (booleans excluded) or digit-only ASCII decimal strings. Floats, booleans, signed/whitespace/decimal strings, zero, and negative values abstain.

## Policy outcomes

- Explicit `success=false` is a verified simulation failure and rejects.
- Missing, malformed, mismatched, stale, expired, or unsupported evidence is unknown and abstains.
- A complete exact-context match passes the sellability check for that snapshot only.

The policy evaluator accepts the optional `sellability_context`. The current evidence builder does not produce this context and continues to pass none, so archived security records remain unknown for sellability. Existing builder output therefore cannot become eligible merely because a caller inserts a successful-looking simulation object.

## What a pass does not prove

A successful simulation is not a signed transaction, accepted transaction, actual fill, guaranteed route availability, or guaranteed output. State can change after the snapshot; priority fees, transaction landing delay, slippage, account locks, compute limits, transfer hooks, token transfer fees, and provider/runtime differences can still cause execution failure or materially different output.

Provider identity fields are lineage metadata, not cryptographic authentication. No provider is approved by this change. The strategy gate provider allowlist remains empty, and independent provider validation and code-controlled approval remain mandatory before any evidence can authorize a strategy gate.

## Tests

Offline tests cover exact binding, missing expected context, mint/account/quote mismatches, amount mismatch and malformed amounts, route-order mismatch, snapshot-slot mismatch, weak commitment, failed simulation, output/minimum validation, provider lineage, timestamp timezone requirements, expiry, and future-dated evidence.

No Session6 artifacts were accessed. No new chain data was collected. No live trading or signing was enabled.
