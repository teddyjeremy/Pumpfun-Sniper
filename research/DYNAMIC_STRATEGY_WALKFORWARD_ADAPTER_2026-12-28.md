# Walk-forward strategy adapter — 2026-12-28

**Status:** Integrated, fail-closed adapter; no calibrated strategy.
**Scope:** Offline walk-forward diagnostics and deterministic contract evaluation only.

## Why this adapter exists

The existing `dynamic_walkforward.py` already constructs causal first-10-second feature snapshots, applies prior-only robust normalization, classifies regimes using the existing structural experts, and maintains a chronological outcome ledger.

Its legacy `policy_decision` output is named `paper_candidate`, but it is not an executable entry signal. It depends on fixed TP/SL payoff assumptions, structural expert weights and a regime outcome ledger. It does not calculate a calibrated net return distribution, executable quotes, sellability, or full transaction costs. Therefore its lower-confidence utility is deliberately **not** passed into the new entry contract.

## Integration

`analysis/dynamic_strategy_walkforward_adapter.py` maps an optional per-snapshot `strategy_context` into `evaluate_entry`.

Expected context fields:

| Field | Required value to pass |
|---|---|
| `security_decision` | Exact `eligible_for_strategy_screen` status from the security policy |
| `sellability_status` | `pass` backed by an independently validated sellability result |
| `execution_cost_status` | `pass` only when the required cost/quote inputs are complete |
| `capacity_available` | Boolean `true` from the portfolio controller |
| `entry_utility_lcb` | Independently computed conservative **net** utility lower bound |

The regime state is supplied by the existing walk-forward classifier. Missing context fields default to unknown/missing and fail closed. The adapter never maps legacy `lower_confidence_utility` into `entry_utility_lcb`.

Each walk-forward prediction now retains both:
- `decision`: the legacy regime-ledger diagnostic, preserved for comparison;
- `contract_decision`: the canonical gate result and reason codes.

Per-session `contract_actions` counts enter/monitor/abstain/reject separately. These counts are not trade counts or evidence of profitability.

## Tests

The adapter tests cover:
- legacy snapshots without security/sellability context abstain;
- a large legacy utility cannot substitute for a missing net-utility estimate;
- complete explicit context can pass the contract;
- missing capacity or unknown regime abstains.

## Current limitation and next dependency

No calibrated utility estimator or complete historical per-snapshot security/sellability/execution/portfolio context is currently wired into the archived walk-forward manifest. Existing historical runs will therefore produce contract abstentions unless those inputs are explicitly supplied. This is intended: missing evidence must not be silently inferred from market features.

The next research dependency is a separately tested net-utility estimator and causal context join. It must include fee/impact/uncertainty and preserve missingness. Only then should we run a development-only whole-cohort replay. Do not calibrate it on Session 6 or infer profitability from the legacy TP/SL ledger.

No RPC collection, historical backfill, wallet signing, live trading, deployment, or Session 6 access is authorized.


## Code-controlled model approval boundary

Forecast payload flags such as `calibration_status=validated` and `entry_authorization=true` are not sufficient evidence. The adapter additionally requires a matching entry in `APPROVED_GROSS_EDGE_MODELS`, a code-controlled registry keyed by method ID/version. The approved validation ID, protocol, report SHA-256, training dataset ID, validation dataset ID and minimum distinct holdout-mint count must match exactly. The registry is intentionally empty at present. Thus the current gross-edge model cannot authorize entry; the positive registry path exists only as a unit-test fixture and does not populate production approval. A reviewed code change after independent chronological validation is required to add an approved model.
