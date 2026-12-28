# Paired causal feature and future reserve-path dataset — 2026-12-28

## Implementation

Added \`analysis/dynamic_strategy_paired_dataset.py\`. It consumes only existing Run 13 \`trade_events.jsonl\` and \`launches.jsonl\` files. It does not call RPC, fetch history or alter source archives.

The builder:
- accepts successful normal-mode events with the exact native-SOL quote mint only;
- deduplicates by mint, signature and instruction indices and records conflicting duplicates;
- reconstructs reserve continuity from exact two-coordinate post-to-pre matches;
- retains only unbranched, acyclic, single-root linear components;
- orders events only through reserve continuity, never local receipt time or line order;
- emits causal chain-order features for each observed post-event decision state;
- stores each future chain state once and references every later successor in the same component, rather than materializing a quadratic decision × future-state table;
- preserves the terminal state as unresolved because no later successor is observed;
- separates gross reserve-quote labels from fee-only net quote labels.

## Quote definitions

For stake \(S\), current post-state reserves \((x,y)\), and future post-state reserves \((x_f,y_f)\):

- Gross entry tokens: \(T_g = \lfloor S y/(x+S) \rfloor\).
- Gross future proceeds: \(P_g = \lfloor T_g x_f/(y_f+T_g) \rfloor\).
- Gross edge: \((P_g-S)/S \times 10,000\) bps.

Gross edge deliberately excludes protocol/creator fees, network fees, slippage haircuts and delay adverse selection. The curve impact of the constant-product reserve quote remains embedded. It is a reserve quote proxy, not an official SDK quote or signed fill.

Fee-only net quote separately applies the current event's combined protocol + creator fee to entry spend, and the future state's combined protocol + creator fee to exit proceeds. If either fee schedule is missing, that net label remains unresolved. Network fees and slippage are not included in this partial net proxy.

## Dataset shape

- \`decision_examples.jsonl\`: one row per observed state with point-in-time features, decision identity, entry quote and a \`future_path_ref\`.
- \`chain_states.jsonl\`: one row per state with component, chain position, slot, reserves and fee schedule.
- \`summary.json\`: input filtering, chain reconstruction, label coverage and output counts.

A decision's future path is every later position in its exact linear component. There is no artificial maximum holding time. Downstream dynamic exit research can compare the next executable successor and the remaining observed continuation path without imposing a fixed timer.

## Limitations and next validation

- A reserve component is only an observed continuity component, not proof that no unobserved events occurred before its root.
- Intra-slot and cross-mint transaction ordering is not inferred.
- A reserve quote proxy is not exact SDK fill simulation; transaction-level network fees, slippage, priority fees, and execution delay still need separate evidence.
- Feature schema v1 is intentionally compact and is not interchangeable with existing receipt-time feature schema v2.
- Run 13 is one session, not enough to calibrate a general predictor or establish profitability.
- Before using the empirical forecast harness, build deterministic, versioned feature strata from these features, validate chronological session boundaries, and preserve unresolved labels separately.
- Session 6 remains sealed. No new RPC, historical backfill, live trading, signing or deployment is part of this research.
