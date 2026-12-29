# Checkpoint 9 — atomic zero-balance position closure (2026-12-29)

## Implemented

The durable portfolio ledger schema is now version 3. The v2-to-v3 migration adds nullable closure evidence fields to positions; the v1 migration remains sequential (v1 token-context migration, then v2 closure migration). Partial closure-column migrations fail closed.

Added `DurablePortfolioLedger.close_position_with_balance_proof(...)`. The transition requires:
- An open position with persisted token owner and canonical token program context.
- The accepted manifest for that position, with canonical payload hash, provider approval, complete finalized validation, identity-set equality and watermark coverage rechecked at closure time.
- The accepted reconciliation for the same position and manifest, with canonical proof hash, current provider approval, finalized complete account enumeration, reviewed token extensions, owner/program binding and a proof still fresh at closure time.
- Revalidation of every persisted event payload, event claim, row binding and execution coordinate.
- Exact zero aggregate balance and exact zero reconstructed event exposure.

The position status, remaining token amount, closure timestamp, manifest/proof references, and portfolio version update atomically in one `BEGIN IMMEDIATE` transaction. Exact same-evidence retries are idempotent; changed closure identity reuse rejects. Fault injection covers failure after the position status update and after the version update.

Recovery no longer treats a `closed` status as sufficient evidence. It independently validates closure references against accepted manifest/proof evidence, checks that closure time falls within the proof freshness interval, and reconstructs zero event exposure. Invalid or unverifiable closed rows are conservatively counted as allocated stake and produce an explicit closure abstention. New reservations are blocked when recovery identifies invalid closed-position evidence.

## Tests added

- Valid zero-balance closure and recovery.
- Nonzero accepted balance proof rejection.
- Stale-at-closure proof rejection.
- Exact retry and changed closure identity rejection.
- Atomic rollback after status update.
- Recovery retains stake for a tampered closure reference.
- Schema migration expectation updated to v3; legacy positional test insert changed to explicit columns.

## Trust boundary and limitations

This remains a local ledger transition, not an independent Solana verifier. The completeness of token-account enumeration and extension review still depends on an independently audited provider implementation. Both event-manifest and balance-proof provider registries remain empty by default. No provider was approved, no RPC or account enumeration was performed, and no signing/live execution was enabled.

The closure tests use isolated fixture providers with test-only approvals. Passing them would validate local invariants only, not real-world account coverage or trading profitability.

## Validation status

The first workflow run for this implementation failed: it exposed an invalid placeholder mint in the new closure fixtures and a legacy test using positional insertion against the expanded positions schema. Both fixtures have since been corrected and additional stale-proof/identity tests added. A fresh CI run against the corrected branch head is still required; do not treat the earlier failed run as validation.

The paired Run13/Session5 dataset workflow was cancelled in that run, and all archive replay steps were skipped. No new market-data collection or archive replay is claimed.

PR #46 remains open, draft, and unmerged. Session6 remains sealed. Existing Run13 and earlier archives are unchanged.
