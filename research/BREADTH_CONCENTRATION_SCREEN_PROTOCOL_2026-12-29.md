# Early demand breadth + concentration screen — protocol (2026-12-29)

**Status:** Development experiment added; results pending.
**Scope:** `teddyjeremy/Pumpfun-Sniper` only. Offline market-selection research.
**Training:** Existing Session5 archive.
**Evaluation:** Existing Run13 archive.
**Holdout:** Session6 remains sealed and is not accessed.

## Question

Among launches already passing the existing normalized external-buy-pressure screen, does requiring at least two distinct external buyers and lower top-buyer concentration improve first-successor outcomes?

This tests a specific interaction that was not answered by the standalone feature-family ablation. It is not a search over arbitrary score weights or thresholds.

## Frozen definitions

1. Use the earliest exact linear reserve component per mint.
2. Use chain position 1 as the decision point (the second observed event in that component).
3. Pressure screen: cumulative external net SOL flow divided by post-decision virtual SOL reserves, strictly greater than 0.02.
4. Breadth: at least two distinct external buyers at the decision point.
5. Concentration: top external buyer's share of cumulative external buy volume.
6. Learn one concentration cutoff as the median concentration among Session5 pressure-qualified decisions with a known first successor. Require at least 20 such training decisions; otherwise disable the composite screen.
7. Evaluation composite: pressure screen AND breadth >= 2 AND top-buyer share <= the frozen Session5 median.
8. Outcome: fee-adjusted constant-product liquidation mark at the first later state in the same exact reserve component. Missing successor or quote remains unresolved.

## Accounting

- One earliest decision per mint; disconnected components do not multiply a mint's weight.
- Keep all evaluation launches in the denominator and report selected, resolved and unresolved counts separately.
- Report mean, median, positive rate, p10, worst and CVaR10.
- Subtract the existing 65,000-lamport-per-side network-fee proxy.
- Repeat the same cohort accounting with additional 50 bps and 100 bps cost haircuts.
- Compare all launches, pressure-only, and pressure + breadth + low concentration.
- Do not impute unresolved returns or call reserve marks executable fills.

## Interpretation rules

- This is an exploratory replication, not independent confirmation: both Session5 and Run13 have already appeared in prior research.
- The 2% pressure threshold is carried forward unchanged; it is not re-optimized here.
- The Session5 concentration median is a training-only cutoff. Run13 must not influence it.
- Wallet count/concentration are participation descriptors, not proof of bot activity, insider status, common ownership, skill or profitability.
- No security, sellability, execution-provider or portfolio-capacity authorization is supplied by this screen. It cannot trigger an entry.
- A smaller cohort is not automatically better. The composite must improve net outcome distribution without hiding unresolved exposure or unacceptable opportunity loss.

## Implementation

- Script: `analysis/dynamic_strategy_breadth_concentration_audit.py`
- Tests: `tests/test_dynamic_strategy_breadth_concentration_audit.py`
- Inputs: existing paired-dataset `decision_examples.jsonl` and `chain_states.jsonl` for Session5 and Run13.
- Output: one JSON report with the frozen training cutoff, cohort coverage and cost-stress metrics.

## Decision

Results remain pending until the script is run against the two existing immutable archives. Do not promote the composite screen from a positive mean or win rate alone. Reject or mark inconclusive if support is inadequate, unresolved coverage is material, the edge disappears under cost stress, or the improvement is not stable by session. No Session6 access, RPC collection, backfill, signing, live execution or deployment is part of this experiment.