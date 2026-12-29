# Point-in-time gross-edge forecast calibration — v1

**Status:** Calibration harness implemented; not yet wired to a data labeler or entry adapter. No gross-edge forecast is promoted to strategy utility.

## Why this is deliberately narrow

The archived exit replay has executable connected-chain marks and policy-specific net exit results, but those net results are not automatically clean gross-edge labels. They include quote assumptions, protocol/creator fee treatment, network-fee proxies and slippage haircuts. Reusing a policy's net return as gross edge would double-count or misclassify costs. Existing feature snapshots are receipt-time causal, not chain execution-time causal.

The new analysis/dynamic_strategy_forecast.py defines a strict example contract and prior-session empirical calibration harness. It does not invent missing labels, infer a label from unresolved trades, or promote old TP/SL outcomes.

## Required upstream label contract

One row per decision point must include:
- schema/version, session index, mint, decision ID;
- point-in-time as_of_ms, exact linear reserve-chain component and position;
- feature schema v2 and a deterministic, versioned stratum derived only from features available at that decision;
- label_status of resolved or unresolved;
- for resolved rows only, gross_edge_bps from a declared future executable reserve-chain mark/exit rule, before all protocol, creator, network, impact and slippage costs;
- label_available_session_index, strictly later than the decision session.

The label builder must specify its future endpoint. It must use only final transaction states on the same exact linear reserve chain, never stale/disconnected marks, and must preserve missing-fee/quote cases as unresolved. Gross and net quantities must be independently reconstructable from the same raw reserves and fee schedule.

## Estimator

- Fits empirical gross-edge distributions by deterministic stratum using resolved labels from strictly earlier sessions only.
- Reports mean, median, empirical p10/p90 and predictive dispersion.
- Requires a minimum prior sample count per stratum; no global fallback.
- Counts unresolved prior examples separately; they never enter the return distribution.
- Emits diagnostic_only; predictive dispersion is not a calibrated confidence interval and cannot yet feed the 1.645 utility multiplier.

## Validation still required

1. Implement and independently test the upstream gross-label builder against exact chain states and quote arithmetic.
2. Freeze the stratum mapper before evaluating later development sessions.
3. Run the harness on existing archived sessions only; no new RPC or backfill.
4. Report per-session coverage, MAE and p10–p90 empirical coverage, plus abstention/unresolved rates.
5. Keep any final untouched confirmation session sealed until the user reviews and approves the protocol.
6. Only after calibration passes may a versioned forecast feed the utility estimator; entry and exit remain gated by security, sellability, executable cost and portfolio capacity.

No new data collection, RPC, Session 6 access, live trading, signing or deployment is part of this change.
