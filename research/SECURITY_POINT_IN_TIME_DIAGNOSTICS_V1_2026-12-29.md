# Point-in-time security evidence diagnostics — 2026-12-29

## Purpose

The security evidence contract validates a snapshot's internal consistency. This adapter adds the missing historical-decision binding: exact mint identity and comparison of the record and every check's observed slot with the decision slot.

## Rules

- Invalid security records remain unknown.
- A mint mismatch is rejected.
- A record or individual check observed after the decision slot is rejected as future evidence.
- A prior-slot record is still unknown because the repository has no approved maximum-age/freshness policy. Slot ordering alone does not establish freshness.
- The adapter reports the source policy result and check statuses but never converts them into an entry authorization.
- Missing records remain unknown. No security facts are inferred from market or wallet data.

## Readiness audit integration

The archive readiness audit accepts an optional `--security-evidence` JSONL file and reports per-decision `security_source_diagnostics`, plus summary status counts. Records are indexed by mint; the latest prior-slot record is selected when available, otherwise a future record is surfaced as rejected. This is diagnostic only and does not change the integrated strategy's security gate.

## Validation

Unit tests cover missing evidence, malformed contract, mint mismatch, future record slot, future per-check slot, and prior evidence with no freshness policy. No RPC calls, live trading, signing, or historical security claims are made.
