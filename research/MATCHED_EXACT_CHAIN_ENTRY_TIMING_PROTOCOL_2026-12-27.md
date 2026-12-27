# Matched exact-chain entry-timing experiment — protocol

Date: 2026-12-27

## Question

Does entering on a later external-buy confirmation or waiting additional slots improve executable entry outcomes relative to the current first external buy after the two-slot launch-screen wait?

This is a per-mint execution comparison. It is not a live trading strategy and does not use Session 6.

## Fixed cohort and trigger variants

For each session, every variant receives the exact same candidate mint universe from the strict replay's `screen_mode=all` cohort: mints with at least one valid observation in the first 2,000 ms. No variant-specific pre-entry filters are applied.

Each trigger is selected from successful, non-Mayhem TradeEvents in the interval `2000 < elapsed_ms < 10000`. External buys exclude both the immutable declared launch creator (when present) and the creator role on the individual TradeEvent.

| Variant | Trigger |
|---|---|
| Baseline | First external buy at least 2 slots after the latest first-2s observation |
| Confirmation 2 | Second external buy meeting the same 2-slot eligibility rule |
| Confirmation 3 | Third external buy meeting the same 2-slot eligibility rule |
| Wait 4 | First external buy at least 4 slots after the latest first-2s observation |
| Wait 6 | First external buy at least 6 slots after the latest first-2s observation |

Candidate events are ordered by receipt elapsed time, then slot, then source line. The trigger must map to a member of a linear exact-reserve component. The hypothetical entry is quoted at that trigger event's post-reserve state, never its pre-state.

## Fixed execution and exit assumptions

- Stake: $1 at $58/SOL.
- Protocol plus creator fee basis points are taken from the selected entry TradeEvent and each later exit TradeEvent.
- Adverse slippage: 100 bps on each side.
- Fixed network fee: 65,000 lamports per side.
- Exit: first fee-complete state in the same linear reserve component, in a strictly later slot, that reaches +8% net TP or -5% net SL.
- No stale mark, disconnected component, missing fee schedule, or same-slot state is treated as an executable exit.
- A missing trigger is a no-entry abstention. A selected trigger without a valid chain quote, or with no later TP/SL successor, remains unresolved.

The exit rule is deliberately held constant so the comparison changes entry timing only. This is a strict-chain constant-product reserve approximation, not a Pump SDK quote or actual transaction simulation.

## Reporting

For every variant, retain the full candidate denominator and report:
- no-entry abstentions;
- entry attempts;
- resolved TP and SL counts;
- entered-unresolved counts and reasons;
- resolved-only mean and median net return;
- paired outcome differences against the baseline for mints resolved under both variants;
- median entry-slot displacement for the paired resolved cohort.

Resolved-only statistics are descriptive, not whole-cohort expectancy. Paired resolved comparisons are also subject to selection because a mint must resolve under both variants. The script does not apply the three-position portfolio cap; portfolio scheduling and slot occupancy must be evaluated separately before drawing operational conclusions.

## Interpretation guardrails

- Sessions 1–5 are exploratory and have already informed prior research; they are not an independent holdout.
- Do not select a winner from resolved-only averages or a small paired subset.
- Do not tune slot waits, ordinal triggers, TP/SL, stake, or slippage after seeing these results and then call the same sessions confirmation.
- If one trigger family is worth pursuing, freeze its exact definition and execution assumptions before any independent Session 6 confirmation.
- No Helius calls, new collection, wallet signing, or live trades are part of this experiment.
