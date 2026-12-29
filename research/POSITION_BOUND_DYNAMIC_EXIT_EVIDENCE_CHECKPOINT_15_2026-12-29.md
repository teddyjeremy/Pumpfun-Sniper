# Position-Bound Dynamic Exit Evidence Checkpoint 15 — 2026-12-29

## Changes

Completed the decision evidence integration beyond the event schema.

### Selective entry consumes typed evidence
`evaluate_selective_entry(...)` no longer accepts raw security, sellability, execution-cost, or capacity status strings. It now requires three typed evidence envelopes:
- Security decision, bound to mint, decision timestamp, observed slot, evidence ID and source-manifest digest.
- Execution/sellability/cost evidence, with an explicit execution reference ID and reference timestamp equal to the decision timestamp.
- Portfolio capacity evidence, bound to the same mint and decision timestamp, with a non-negative portfolio version.

The pipeline extracts gate values only after provenance validation. It returns the evidence IDs, execution reference ID and portfolio version used by the decision. Invalid or cross-mint evidence abstains.

### Dynamic exit consumes position-bound quote evidence
Added `validate_exit_quote_evidence(...)` and changed `evaluate_exit_with_evidence(...)`:
- An open position requires a quote record with matching mint and position ID.
- Quote timestamp must equal the decision timestamp; observed slot cannot be in the future.
- Quote ID, source-manifest SHA-256, supported quote basis and finite net exit value are mandatory.
- The wrapper derives executable exit-now value from the validated quote record; caller-supplied status/value fields cannot override it.
- Emergency invalidation bypasses continuation calibration, but not quote validation.
- A no-position result needs neither quote evidence nor a continuation estimator.
- No minimum or maximum hold-time rule was added.

## Adversarial tests

Added tests proving:
- Selective entry rejects stale execution references even when sellability/cost statuses say pass.
- Selective entry rejects portfolio evidence for another mint.
- Dynamic exit rejects quote evidence for another position.
- No-position evaluation works without manufacturing quote evidence.
- Emergency exit still requires valid quote evidence.

## CI verification on code head `3b1683a915ddfa46c8cd93f1a82f3ee3f9de96ad`

- Collector/source suite: **593 passed, 5 skipped**.
- Security evidence contract: **76 passed**.
- Durable portfolio ledger: **78 passed**.
- Bounded security and PumpSwap fixture workflows succeeded using existing fixture decode-only paths.
- Gated RPC capture, account enumeration and archive replay steps remained skipped.

## Boundaries

No Session6 access, new RPC collection, archive replay, live signing, live execution or deployment. The independent estimator registry remains empty in production. These changes improve evidence integrity; they do not establish a profitable strategy or authorize a live trade.
