# Independent per-entry v3/v5 exit shadow — 2026-12-27

## Question

Does the fee-independent v5 exit logic improve per-entry exit outcomes when portfolio capacity and cumulative session-loss recycling are removed from the comparison?

This is a controlled shadow experiment, not a deployable portfolio simulation.

## Design

- Replayed every eligible candidate from the archived session 4 and session 5 candidate sets: 73 and 54 respectively.
- Both v3 and v5 received the exact same entry candidates, same per-entry stake, same tokens, same entry fee, same reserve path, same event-fee schedule, same 100 bps modeled slippage per side, and same 130,000-lamport round-trip network fee.
- Each candidate received the initial per-position risk slice: 5,747,126 lamports (about $0.333 at the replay's $58 SOL assumption). The round-trip fixed network fee was 2.262% of stake.
- The three-position limit was used only to calculate the initial risk slice. There was no slot-cap blocking, no concurrent portfolio simulation, and no recycling/reduction of later risk slices after realized losses.
- Every candidate was replayed independently under both policies. This isolates exit mechanics from slot capacity, but results can overlap in time and cannot be interpreted as aggregate account PnL.
- Full economic returns retain network fees, curve/protocol fees, and modeled slippage. Unresolved outcomes remain unresolved.

## Session 4 — 73 candidates

| Metric | v3 | v5 fee-independent |
|---|---:|---:|
| Resolved | 66 | 64 |
| Unresolved | 7 | 9 |
| Mean resolved net return | -9.18% | -8.44% |
| Median resolved net return | -8.21% | -8.47% |
| 10th percentile | -14.09% | -15.71% |
| Worst resolved return | -54.25% | -54.25% |
| Mean trigger-to-fill gap | -0.383 pp | -0.502 pp |
| Median holding duration | 12.5 slots | 13.5 slots |
| Mean holding duration | 28.39 slots | 38.19 slots |
| 90th-percentile holding duration | 55 slots | 142 slots |

Among the 64 entries resolved by both policies, 52 produced exactly the same exit return, v5 was better on 5 and worse on 7. The mean paired return difference (v5 minus v3) was +0.78 percentage points, while the median was zero. Among 65 candidates that triggered under both policies, v5 triggered later in 8, at the same slot in 55, and earlier in 2. Among 64 jointly resolved entries, v5 exited later in 8, at the same slot in 54, and earlier in 2; maximum later exit displacement was 140 slots.

The better v5 mean is not robust: median and lower-tail returns were worse, two additional candidates remained unresolved, and 52 of 64 paired exits were identical.

## Session 5 — 54 candidates

| Metric | v3 | v5 fee-independent |
|---|---:|---:|
| Resolved | 50 | 50 |
| Unresolved | 4 | 4 |
| Mean resolved net return | -5.28% | -5.53% |
| Median resolved net return | -6.66% | -6.86% |
| 10th percentile | -18.31% | -18.31% |
| Worst resolved return | -54.06% | -54.06% |
| Mean trigger-to-fill gap | -2.573 pp | -1.966 pp |
| Median holding duration | 5 slots | 5 slots |
| Mean holding duration | 21.48 slots | 23.38 slots |
| 90th-percentile holding duration | 36 slots | 56 slots |

All 54 candidates had the same resolved/unresolved status under both policies. Among the 50 jointly resolved entries, 32 produced exactly the same exit return, v5 was better on 7 and worse on 11. The mean paired return difference was -0.254 percentage points and the median was zero. Among 52 candidates that triggered under both policies, v5 triggered later in 13, at the same slot in 38, and earlier in 1. Among the 50 jointly resolved entries, v5 exited later in 10 and at the same slot in 40; none exited earlier.

The improved average trigger-to-fill gap did not translate into improved exit returns: v5's mean and median net returns were slightly worse, while the 10th percentile and worst outcome were unchanged.

## Interpretation

1. Removing portfolio slot blocking does not reveal a robust v5 exit advantage. Session 4 has a slightly better v5 mean but worse median, worse 10th percentile and more unresolved positions. Session 5 has slightly worse v5 mean and median with the same tail quantiles and coverage.
2. A large majority of matched exits were identical: 52/64 in session 4 and 32/50 in session 5. Where v5 changed the outcome, improvements did not consistently outnumber deteriorations.
3. V5's duration tail is longer: session 4's 90th-percentile holding duration increased from 55 to 142 slots; session 5 from 36 to 56 slots. This aligns with the portfolio audit's slot-occupancy problem.
4. The independent shadow removes capacity constraints, so it cannot explain or replace the real three-slot portfolio result. It shows that the longer occupancy is a consequence of exit timing, not solely an artifact of capacity accounting.
5. Neither policy has positive expectancy in these samples. This is not sufficient evidence to promote v5, change stop thresholds, or increase portfolio capacity.

## Decision and next work

- Keep v3 as the comparison baseline and v5 as research-only; promote neither.
- Do not tune thresholds on sessions 4/5. A new candidate must be frozen before evaluation on genuinely separate data.
- The next useful experiment is to classify the exact v3/v5 changed-exit subset by what caused the policy divergence: fixed-fee share, risk-boundary crossing, flow state, volatility, reserve-impact ratio, and successor fill. Focus on the 12 changed paired exits in session 4 and 18 in session 5; do not rerun the 100+ unchanged outcomes as a broad parameter sweep.
- Session 6 remains sealed. Live signing/trading remain disabled.

## Code, artifacts and validation

- Script: `analysis/adaptive_exit_independent_shadow.py`.
- Tests: `tests/test_adaptive_exit_independent_shadow.py`.
- Session 4 workflow: [run 52069929402](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52069929402).
- Session 5 workflow: [run 52069933463](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52069933463).
- Validation: [run 52069942933](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52069942933), 172 tests passed.
