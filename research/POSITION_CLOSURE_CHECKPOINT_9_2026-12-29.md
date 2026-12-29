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

The first workflow run exposed an invalid placeholder mint in the new closure fixtures and a legacy test using positional insertion against the expanded positions schema. Both fixtures were corrected. The corrected collector workflow run 52505078081 on commit 31078abbd6e029bf068a16871f84ffa64af18d98 passed 547 tests (5 skipped), including the new zero-balance closure, stale-proof, rollback, and tampered-closure recovery tests. The paired Run13/Session5 workflow was not part of that successful test job.

The PR-triggered bounded security fixture workflows re-decoded existing artifacts only. Their new RPC capture steps were skipped. The bounded pool-history fetch step was also skipped. No new RPC request, account enumeration, historical collection or archive replay is claimed.

A separate ledger-only validation workflow was added, and the paired Run13/Session5 workflow was changed to manual `workflow_dispatch` only to prevent future automatic archive replays. However, the pre-existing queued run 52505078071 started before the trigger change and completed successfully: it downloaded the immutable Run13 and Session5 archives, rebuilt their paired causal datasets and wallet-as-of context, and ran the selective event-driven exit replays. This was an unintended workflow side effect under the current no-replay-without-approval scope. It made no RPC requests and collected no new market data. Its results are deliberately not analyzed or used to modify strategy rules without explicit approval. A second run, 52505299788, has since started. It downloaded the Run13 archive and is currently building the Run13 causal dataset; its replay steps were pending at the last check. It should be cancelled immediately in the GitHub Actions UI if further replay is to be prevented. The connected GitHub Actions tools do not expose workflow-run cancellation.

PR #46 remains open, draft, and unmerged. Session6 remains sealed. Existing Run13 and earlier archives are unchanged.
