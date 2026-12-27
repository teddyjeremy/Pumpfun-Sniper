# Adaptive v5 matched trigger, fill and occupancy audit — 2026-12-27

## Purpose

The prior v3/v5 replay showed fewer v5 exits and more unresolved positions. This audit checks whether the difference is driven by trigger timing, next-successor execution, or portfolio-slot occupancy. It matches the same candidate entry by `(mint, entry_source_line)`, then reopens the exact linear reserve component and independently recalculates the trigger and next executable successor quotes.

The audit does not use session 6.

## Method and integrity checks

- Reused the archived baseline replay output for each session, with the same event-fee model, 100 bps modeled slippage per side, 130,000 lamports round-trip fixed network fee, session-risk sizing, and three-position cap.
- Matched v3 and v5 by mint plus raw TradeEvent source line.
- Reconstructed entry token quantities using the actual stake recorded for each policy and the original entry reserve state.
- Recomputed trigger and next fee-complete successor quotes from the exact linear reserve chain.
- Replayed the same conservative same-slot occupancy convention as the strategy replay: same-slot entry batches are atomic; an exit in a slot does not free capacity for another entry in that same slot; unresolved positions retain their slot.
- Recalculated trigger and fill quotes matched the replay values to floating-point rounding only. Maximum absolute discrepancy was (1.14\times10^{-13}) percentage points for session 4 and (1.42\times10^{-14}) for session 5. There were no missing entry/chain mappings in the audited candidate sets.

## Session 4 — 73 matched candidates

| Measure | v3 | v5 fee-independent |
|---|---:|---:|
| Resolved | 73 | 35 |
| Unresolved | 0 | 3 |
| Capacity-blocked later candidates | 0 | 35 |
| Median entry-to-exit slots (resolved only) | 5 | 14 |
| Median trigger-to-fill gap | +0.0485 pp | -0.0008 pp |
| Median trigger-to-fill slots | 1 | 1 |
| Median trigger risk mark | -12.35% | -5.50% |
| Median economic net mark at trigger | -12.35% | -10.78% |

All 35 v5-triggered positions also triggered under v3. V5 triggered later in 17 and at the same slot in 18; it did not trigger earlier in this matched group. The maximum later trigger/exit displacement was 173 slots. V5's three unresolved positions had no exit trigger observed; they remained open and continued to consume capacity. The 35 later candidates blocked by the three-position cap account for the rest of the candidate set.

V5's resolved exit reasons were 15 flow-thesis invalidations, 6 trailing stops, 5 protective stops and 9 hard-loss caps. V3 had 63 hard-loss caps, 6 protective stops, 3 trailing stops and 1 flow-thesis invalidation. The changed mix reflects the fee-independent risk basis and the different flow state reached at later trigger times; it is not proof that the new reasons are more predictive.

## Session 5 — 54 matched candidates

| Measure | v3 | v5 fee-independent |
|---|---:|---:|
| Resolved | 53 | 44 |
| Unresolved | 1 | 3 |
| Capacity-blocked later candidates | 0 | 7 |
| Median entry-to-exit slots (resolved only) | 3 | 5 |
| Median trigger-to-fill gap | -0.8484 pp | -1.2611 pp |
| Median trigger-to-fill slots | 1 | 1 |
| Median trigger risk mark | -10.14% | -4.34% |
| Median economic net mark at trigger | -10.14% | -11.27% |

Among 45 candidates that triggered under both policies, v5 triggered later in 22, at the same slot in 20, and earlier in 3; the maximum later displacement was 252 slots. Among 44 positions resolved by both, v5's exit was later in 20, the same slot in 23, and earlier in 1; the maximum later exit displacement was 251 slots.

The three v5 unresolved positions comprised two with no exit trigger observed and one with a trigger but no later fee-complete executable successor. They remain unresolved. V5 capacity-blocked seven later candidates.

V5's 44 resolved reasons were 16 trailing stops, 8 protective stops, 7 flow-thesis invalidations, 12 hard-loss caps and 1 positive-flow exhaustion. The one trigger-without-successor is unresolved and is not counted among resolved exit reasons.

## Trigger-to-fill execution

The median trigger-to-fill slot distance remained one slot for both policies and both sessions, so the main change is not the configured successor rule. However, the economic gap from trigger mark to successor fill remained adverse or highly variable:

- Session 4 median gap: v3 +0.0485 pp; v5 -0.0008 pp.
- Session 5 median gap: v3 -0.8484 pp; v5 -1.2611 pp.

Session 5 v5 had a worst trigger-to-fill gap of -48.40 percentage points, versus -16.73 pp for v3. This is a severe tail execution outcome in the observed sample. A one-slot successor can still be a large price move; slot distance alone is not an execution-quality guarantee.

## Findings

1. **Portfolio occupancy is the dominant v5 operational failure in session 4.** The median resolved holding duration rose from 5 to 14 slots, and unresolved positions retained their slots. This caused 35 of 73 candidates to be blocked by the three-position cap.
2. Session 5 shows the same direction but a smaller effect: median duration rose from 3 to 5 slots and 7 candidates were blocked.
3. V5 generally reaches triggers at the same or later chain state than v3. This is consistent with its risk mark adding back fixed network-fee share, but the timing changes are not uniform across all trades.
4. The trigger-to-fill rule is still next-successor execution. Median gap did not improve, and session 5 contains a much worse v5 adverse tail. More careful exit-boundary accounting does not solve abrupt successor-state price moves.
5. The three-position cap magnifies the cost of slow exits: even if a trade eventually closes, its occupied slot prevents later candidate entries. This is a portfolio-level opportunity cost, not an entry filter result.
6. The audit verifies quote reconstruction but does not establish causality, future performance, or a positive expectancy. Both sessions are negative overall. Session 5 is not a pristine holdout.

## Decision

- Do not promote v5 or its exit reasons.
- Do not simply shorten the stop or raise the position cap to make the activity look better; neither change is validated and raising capacity changes portfolio risk.
- The next test should separate the exit rule from the slot policy: run a *shadow, non-portfolio-constrained per-entry comparison* on the same exact candidates to measure exit quality independent of blocked entries, while separately reporting the real three-slot portfolio result. Then evaluate a frozen candidate on genuinely separate data before any promotion.
- Session 6 remains sealed. Live signing/trading remain disabled.

## Code, artifacts and validation

- Audit script: `analysis/adaptive_v5_occupancy_audit.py`.
- Tests: `tests/test_adaptive_v5_occupancy_audit.py`.
- Session 4 audit: [workflow run 52069541373](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52069541373).
- Session 5 audit: [workflow run 52069541352](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52069541352).
- Validation: [workflow run 52069541338](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52069541338), 171 tests passed.
