# Integrated strategy causal slot-binding correction — 2026-12-31

## Summary

A review of the integrated rule facade found that supplemental entry-family evidence, flow-exhaustion evidence and exit-quote evidence could be accepted when their chain slot was earlier than the current decision slot. Their timestamps were bound to the current decision time, but their slot binding was only an upper-bound check. This permitted stale evidence to pass a point-in-time contract and did not reject a mismatched earlier slot.

The contracts now require exact equality between the evidence slot and the decision's observed slot:

- Entry-family evidence: `as_of_slot == market_snapshot.as_of_slot`.
- Flow-exhaustion evidence: `as_of_slot == observed_slot`.
- Position-bound exit quote evidence: `as_of_slot == observed_slot`.

Both stale and future slots are rejected. Missing, non-integer and boolean slot values remain invalid. The policy does not silently accept a prior-slot value just because it is not from the future.

## Code changes

- `analysis/integrated_rule_strategy.py`
  - Exact slot equality for supplemental entry-family evidence.
  - Exact slot equality for flow-exhaustion evidence.
- `analysis/dynamic_strategy_evidence_gate.py`
  - Exact slot equality for position-bound exit quote evidence.
- `tests/test_integrated_rule_strategy.py`
  - Added stale-slot and lookahead-slot tests for entry-family and flow-exhaustion evidence.
- `tests/test_dynamic_strategy_evidence_gate.py`
  - Added stale-slot and lookahead-slot tests for exit quote evidence.
- `.github/workflows/test-integrated-strategy.yml`
  - Runs both integrated policy and evidence-gate test modules.

## Validation

GitHub Actions run **52991208853** completed successfully. The integrated strategy and evidence-gate suites ran **37 tests**, all passing.

This is a causal evidence-integrity correction. It does not establish profitability, improve an entry signal, approve an estimator, or authorize trading.

## Current strategy safety status

- The independent net-utility estimator approval registry remains empty by default.
- Entry and continuation decisions still require independently approved, point-in-time evidence.
- Security, sellability, execution and portfolio gates remain mandatory.
- No live signing, real-money execution or automatic strategy modification is enabled.
