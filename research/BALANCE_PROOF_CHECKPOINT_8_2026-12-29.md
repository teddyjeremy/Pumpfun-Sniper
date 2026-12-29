# Checkpoint 8 — finalized token-balance proof evidence contract (2026-12-29)

## Implemented

Added:
- `analysis/dynamic_strategy_balance_proof_evidence.py`
- `tests/test_dynamic_strategy_balance_proof_evidence.py`

The new contract requires a provider-reviewed proof to bind to the persisted position ID, mint, token owner, and canonical SPL Token or Token-2022 program. It requires finalized commitment, observation slot, timestamps and expiry, explicit complete account enumeration, complete pagination with no next cursor, exact account count, unique token-account addresses, and per-account mint/owner/program/state/amount validation.

The contract sums every enumerated raw token amount using exact bounded integers and compares the sum with the declared aggregate. It hashes a canonical, sorted representation of the full account set. A zero aggregate is only structurally acceptable when the provider declares a complete zero-account enumeration; an incomplete or paginated account list is rejected. Token-2022 extension review must be explicitly complete and report no unsupported extensions.

The balance-proof provider approval registry is empty by default. Tests patch approval only within isolated test cases. The implementation does not query RPC, enumerate live accounts, approve a provider, close a position, release capacity, or enable execution.

## Important trust boundary

This is an evidence contract, not an independent on-chain verifier. The account-coverage and extension-completeness assertions still depend on a future separately reviewed provider implementation and its validation report. The registry must remain empty until that implementation is independently audited. A structurally valid proof must not be treated as proof of zero balance until that approval exists.

## Not yet implemented

- Atomic persistence of accepted balance proofs in the durable ledger.
- Revalidation of stored proofs during recovery.
- Comparison of the accepted aggregate with exposure reconstructed from a currently accepted complete finalized event manifest.
- Atomic reconciliation, position closure, and capacity release.

No closure or capacity release is permitted in this checkpoint. The next ledger step must require an accepted complete manifest first, revalidate the entire stored event stream and manifest, validate the balance proof against the immutable position owner/program, and persist the proof plus portfolio-version update in one transaction. It must not close the position or release capacity. A later separate transition may consider closure only when all independent evidence gates pass.

## Scope controls

No RPC calls, historical collection/backfill, archive rewrite, Session 6 access, wallet signing, live trading, or production deployment. Existing Run13 and earlier archives remain unchanged. PR #46 remains open, draft, and unmerged.
