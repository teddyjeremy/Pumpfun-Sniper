# Walk-forward strategy adapter — 2026-12-28

**Status:** Integrated, fail-closed adapter; no calibrated strategy and no approved entry-gate provider.
**Scope:** Offline walk-forward diagnostics and deterministic contract evaluation only.

## Why this adapter exists

The existing `dynamic_walkforward.py` constructs causal first-10-second feature snapshots, applies prior-only robust normalization, classifies regimes using structural experts, and maintains a chronological outcome ledger.

Its legacy `policy_decision` output is a diagnostic `paper_candidate`, not an executable entry signal. It depends on fixed TP/SL payoff assumptions and a regime outcome ledger. It does not calculate a calibrated net return distribution, executable quotes, sellability, or complete transaction costs. Its legacy lower-confidence utility is never promoted into the new entry contract.

## Entry adapter inputs

The adapter still receives a per-snapshot `strategy_context`, but it no longer trusts loose context booleans for the four hard gates. The old fields `security_decision`, `sellability_status`, `execution_cost_status`, and `capacity_available` are ignored.

The adapter requires a `gate_evidence` envelope with schema `pumpfun-strategy-gate-evidence-v1` containing:
- provider ID/version and validation ID/report SHA-256;
- an exact `snapshot_ms` match to the decision row;
- non-empty lineage IDs for security, sellability, execution, and portfolio reservation evidence;
- explicit security, sellability, execution-cost, and capacity results.

The envelope must match `APPROVED_STRATEGY_GATE_PROVIDERS`, a code-controlled registry keyed by provider ID/version. **That registry is intentionally empty.** Therefore no caller-supplied boolean, even a complete set of plausible-looking claims, can currently pass the four hard gates. The lineage IDs are references, not proof by themselves; a future provider must be independently validated and its output pipeline reviewed before code approval.

This is a deliberate fail-closed boundary, not a claim that the underlying evidence pipeline is already implemented. In particular:
- security evidence records have structural/source-attribution checks, but are not cryptographically authenticated by the strategy adapter;
- the current security builder deliberately emits unknown sellability because it does not simulate a sell;
- execution-cost arithmetic checks required numeric components but does not prove those numbers came from an executable quote, fee schedule, or measured delay;
- portfolio capacity is not yet backed by an atomic, time-consistent reservation controller.

Until those gaps are closed, the gate provider registry must remain empty.

## Gross-edge model approval

Forecast payload flags such as `calibration_status=validated` and `entry_authorization=true` are not sufficient evidence. The adapter requires a matching entry in `APPROVED_GROSS_EDGE_MODELS`, keyed by method ID/version, with exact validation ID, protocol, report SHA-256, training dataset ID, validation dataset ID, and minimum distinct holdout-mint count. That registry is also intentionally empty. The current gross-edge model cannot authorize entries.

## Utility arithmetic

When a forecast is approved, the estimator subtracts protocol/creator fees, entry/exit impact, entry/exit slippage, delay adverse selection, and round-trip network fees from expected gross edge, then applies the configured uncertainty penalty. This is arithmetic only. The gross-edge model and uncertainty are not calibrated; the default 1.645 multiplier is not evidence of a calibrated 95% bound.

## Tests

Tests cover:
- legacy snapshots and raw utility scalars abstain;
- self-asserted forecast validation cannot authorize entry;
- raw security/sellability/cost/capacity booleans cannot authorize entry;
- unapproved gate provider, registry mismatch, stale/different snapshot, and missing lineage IDs abstain;
- a synthetic provider and model can pass only through temporary test-only registry patches;
- negative conservative net utility does not enter;
- missing utility components abstain.

## Research boundaries

No calibrated utility estimator or complete historical per-snapshot security/sellability/execution/portfolio context is wired into the archived walk-forward manifest. Existing historical runs should abstain. This is intended.

Do not calibrate on Session 6 or infer profitability from the legacy TP/SL ledger. No RPC collection, historical backfill, wallet signing, live trading, deployment, or Session 6 access is authorized.


## Lamport amount validation hardening (2026-12-29)

The utility estimator now treats entry/exit network fees and stake as exact Solana lamport quantities: Python integers only, booleans and floats rejected, network fees non-negative, stake positive, and every amount bounded by the Solana `u64` maximum. Fractional lamports and out-of-range amounts abstain instead of being converted to floats. Numeric finiteness checks also catch overflow from extremely large integers rather than raising during validation.

This validates units and numeric ranges only. It does not establish the provenance or correctness of network fee estimates, priority fees, impact, slippage, delay, gross-edge forecasts, or uncertainty. Those upstream values still require independent evidence and approval; the gate-provider registry remains empty.


## Execution-cost provenance gate (2026-12-29)

Added `analysis/dynamic_strategy_execution_cost_evidence.py` and integrated it into the walk-forward adapter. Every cost component used by the arithmetic estimator must now be accompanied by a field-level source record with a source kind, source reference, exact value, observation timestamp, and expiry. The envelope is bound to mint, quote mint, ordered route program IDs, stake size, and exact decision snapshot. Network-fee fields remain exact integer lamports; other cost fields must match the estimator inputs exactly. Missing, mismatched, stale, future-dated, malformed, or incomplete evidence abstains.

The adapter additionally checks a code-controlled provider approval registry. `APPROVED_EXECUTION_COST_PROVIDERS` is intentionally empty. Therefore no caller-supplied envelope, even a structurally complete fixture, can authorize utility evaluation unless a provider/version and validation report are independently reviewed and explicitly registered in code. Synthetic unit tests temporarily patch the registry only to exercise the positive structural path; this is not production approval.

This is a provenance contract, not a quote engine or proof that a cited source is truthful. The current repository does not yet produce these per-field cost records from actual executable quotes or independently measured transaction outcomes. In particular, network/priority fees, route impact, slippage, adverse delay, protocol/creator fees, and uncertainty still require source-specific measurement and independent validation. The gate remains fail-closed until those pipelines exist.


### Uncertainty provenance is included in the same gate

The field-level evidence contract also covers `uncertainty_sd_bps`, not just fees and execution frictions. It requires an explicit `uncertainty_calibration` source record bound to the exact numeric uncertainty input. This prevents an arbitrary caller-supplied uncertainty value from being treated as a calibrated standard deviation. The current model's uncertainty is not calibrated, and no provider is approved; this field therefore remains a hard abstention until independently validated.
