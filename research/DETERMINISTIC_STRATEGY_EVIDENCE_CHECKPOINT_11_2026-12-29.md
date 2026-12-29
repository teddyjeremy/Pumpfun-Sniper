# Checkpoint 11 — deterministic strategy evidence and wallet context (2026-12-29)

## Net-utility evidence gate

Added `analysis/dynamic_strategy_evidence_gate.py`. The strategy entry/exit wrappers now require an explicit evidence record before an estimated utility lower bound can reach the decision contract.

Evidence must declare:
- A calibrated deterministic estimator family (`deterministic_rules` or `deterministic_statistics`); AI decision modes and other estimator families reject.
- Online learning, automatic retraining and policy self-modification explicitly disabled.
- A strict chronological boundary: training cutoff < holdout start <= holdout end <= decision as-of time.
- Independent holdout, mint-disjointness, and policy frozen before holdout.
- A predeclared minimum count of holdout and resolved holdout mints.
- Executable quote replay or paper-fill measurement basis; constant-product reserve marks alone cannot authorize.
- Explicit net coverage for entry/exit protocol fees, network and priority fees, slippage, price impact, failed/unfilled orders, and latency/adverse selection.
- Calibration report, dataset manifest, and frozen policy SHA-256 lineage.

This gate validates the evidence contract and lineage fields; it does not independently audit the truth of a calibration report. It is not evidence that a strategy is profitable. The current gross-edge forecast remains rejected and the continuation-value model remains uncalibrated, so neither can pass the gate today.

## Dynamic exit semantics

The evidence-gated exit wrapper compares an independently supported continuation-value lower bound with the current executable exit-now net value. It contains no minimum-hold or maximum-hold timer. Emergency invalidation is handled separately: it may exit without a calibrated continuation estimate, but only when an executable exit quote is available.

## Wallet intelligence is now first-class, point-in-time context

The decision event schema is version 2 and requires a `wallet_intelligence` snapshot. The snapshot contract includes causal as-of timestamp and slot, mint binding, source-manifest and wallet-set hashes, and explicit coverage for:
- Creator prior launch count, net selling, and sell-pressure ratio.
- Early-wallet concentration and top-buyer share.
- Known-sniper and fresh-wallet buy shares.
- Repeat-wallet buy share.
- Linked creator-wallet count and cross-mint history coverage.
- Wallet graph cluster count.

Each feature must declare `complete`, `partial`, or `unknown` coverage. Partial/unknown values must be null; an unknown feature cannot be silently represented as zero. Wallet intelligence is recorded for diagnostics and future controlled tests; it is not currently used as an unvalidated standalone winner predictor or to bypass security/sellability gates.

## Validation

- Full collector/source workflow run `52508046170`: **572 tests passed, 5 skipped**.
- Durable portfolio ledger workflow run `52508046186`: **78 tests passed**.
- Security evidence contract and bounded fixture workflows completed successfully.
- Archive replay steps in the collector workflow were skipped by branch conditions. RPC capture, account enumeration and new pool-history fetch steps were skipped; existing fixture decode-only steps passed.

## Current research status

No profitable dynamic policy has been proven. The 2% normalized external-flow entry threshold and recent-five-event non-positive-flow exit remain exploratory hypotheses only; their threshold selection was not independent of Run13 inspection. No fixed hold timer is introduced. Selectivity remains the objective: no trade is preferable to a weak candidate, and low trade frequency is acceptable.

Next research work is to add the point-in-time market/launch snapshot contract (launch age, market cap, volume, reserve-normalized flow, buyer breadth, concentration and executable cost coverage), then separate candidate screening from validated entry authorization. No archive replay or new data collection will be started without explicit approval.

No provider registry was populated. No RPC request, new market-data collection, archive replay, Session6 access, signing, live execution or deployment occurred in this checkpoint. Session6 remains sealed; Run13 and prior archives are unchanged. PR #46 remains open, draft and unmerged.
