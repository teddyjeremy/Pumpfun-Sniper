# Decision Evidence Provenance Checkpoint 14 — 2026-12-29

## Scope

Strengthened `validate_decision_event` so security, execution and portfolio gate records cannot be represented by empty dictionaries or unbound status strings.

Each gate now requires a typed evidence envelope with:
- an explicit schema version;
- the exact decision mint;
- an as-of timestamp equal to the decision timestamp;
- an observed slot that is valid and not later than the decision slot;
- a non-empty evidence identifier; and
- a lowercase SHA-256 source-manifest digest.

Domain-specific checks:
- Security evidence must carry a recognized decision: eligible for strategy screening, reject, or abstain.
- Execution evidence must explicitly report sellability and cost status, and identify executable-quote replay or paper-fill basis.
- Portfolio evidence must carry a boolean capacity result and a non-negative portfolio version.

This closes a provenance gap in the decision-event audit contract: a stale or other-mint security/execution/capacity result can no longer be silently attached to a current decision row.

## Tests and CI

Added tests for:
- rejecting empty/unbound security, execution and portfolio evidence;
- rejecting a security envelope whose mint differs from the decision mint;
- rejecting a security envelope whose timestamp differs from the decision timestamp.

The collector validation workflow completed successfully:
- 589 tests passed;
- 5 tests skipped.

The durable portfolio ledger workflow completed successfully:
- 78 tests passed.

The security evidence contract workflow completed successfully:
- 76 tests passed.

Bounded fixture workflows also completed successfully. Their existing fixture decode paths ran; gated new RPC/account-enumeration and archive-capture paths remain skipped by the branch conditions.

## Safety boundaries

No new RPC collection, archive replay, Session6 access, signing, live execution, or deployment was performed. The estimator approval registry remains empty. This is evidence-contract hardening only; it does not establish a profitable strategy or authorize entries.
