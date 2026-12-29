# Checkpoint 10 — durable-ledger recovery integration audit (2026-12-29)

## Audit finding: superseded evidence is historical, not current closure evidence

A position may receive multiple complete event manifests and balance snapshots as new fills/close events arrive. An earlier manifest then no longer describes the complete current event identity set, and an earlier balance snapshot no longer equals the current reconstructed event exposure. The previous recovery implementation treated every such historical snapshot as a fatal evidence abstention, even when the closed position referenced a later complete manifest and a later fresh zero-balance proof.

Recovery now retains invalidation reasons for historical manifest/proof rows but only treats them as closure failures when the closed position actually references them. For open/quarantined positions, invalid evidence continues to produce explicit evidence abstentions. For a closed position, its referenced manifest and proof must independently revalidate; superseded, unreferenced historical snapshots do not prevent a valid closure from recovering.

## Closure-time revalidation

Recovery now revalidates the closure-referenced manifest and balance proof at the persisted `closed_at_ms`, not only at their earlier acceptance timestamps. It checks:
- Manifest provider approval, complete finalized state, position/mint/route binding, report lineage and expiry at closure time.
- Balance-proof provider approval, finalized complete account enumeration, account ownership/mint/program binding, Token-2022 extension review, exact zero aggregate and proof freshness at closure time.
- The manifest was accepted no later than the proof, and both were accepted no later than closure.
- The proof and manifest rows bind to the exact closed position and closure references.
- The persisted event stream and claims remain valid, the manifest identity set covers all persisted events, and reconstructed exposure is exactly zero.

An idempotent closure retry now performs recovery validation before returning success for an already-closed row. A revoked provider or tampered closure evidence therefore cannot be masked by a same-ID retry.

The reservation preflight was also tightened. A new reservation is rejected when recovery finds ledger-integrity failure, corrupt event/manifest/proof evidence, missing token-owner/program context, invalid closed-position evidence, or a capacity/risk invariant violation. A valid open position still counts toward capacity but does not prevent reserving remaining capacity; a test covers both the allowed and rejected cases.

## Additional tests

- A position with an earlier accepted manifest and nonzero proof can later receive another event, a new complete manifest, and a final zero proof; recovery accepts the final closure without treating the superseded snapshots as fatal.
- Recovery rejects a manifest that was valid at acceptance but expired by closure time.
- Closure rejects a supplied closure timestamp earlier than the persisted proof acceptance time.
- An idempotent closure retry rejects after the proof provider approval is revoked.
- Two concurrent exact closure requests produce one atomic close and one idempotent retry.
- A crash after the portfolio-version update rolls back both the position closure and version increment.

## Validation

- Durable portfolio ledger workflow run `52507171166`: **78 tests passed**.
- Full collector/source workflow run `52507171181`: **555 tests passed, 5 skipped**.
- Collector archive replay steps were skipped because their branch conditions target other research branches.
- Bounded security/PumpSwap fixture workflows used existing fixtures; live RPC capture and account enumeration steps were skipped. Existing pool-history decode steps used previously captured files; no new RPC requests were made.
- The paired Run13/Session5 dataset workflow remains manual-dispatch-only. No new paired replay was launched by this checkpoint.

## Scope and trust boundary

The earlier queued paired-dataset workflows `52505078071` and `52505299788` did complete before the manual-only trigger change took effect. They rebuilt paired datasets and ran archived Run13/Session5 replay steps from immutable archived inputs. They did not make RPC requests or collect new market data. This was an unintended side effect under the then-current no-replay-without-approval scope; those outputs are not analyzed or used to change strategy rules in this checkpoint.

Provider approval registries remain empty by default. Fixture approvals exist only inside isolated tests. No RPC collection, live account enumeration, signing, live execution, deployment, or Session6 access occurred. Session6 remains sealed. Run13 and prior source archives remain unchanged.

PR #46 remains open, draft, and unmerged. This checkpoint does not establish a profitable strategy or authorize real-money trading.
