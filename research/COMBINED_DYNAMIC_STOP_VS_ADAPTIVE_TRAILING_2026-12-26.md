# Combined dynamic protective exit versus adaptive trailing v2 — 2026-12-26

## Question

Does adding an adaptive protective stop from the start of a trade improve on a trailing-only rule that activates after +4% net profit?

The existing combined policy uses:
- a volatility-scaled protective boundary;
- a hard -8% net-loss floor;
- a 65%-of-peak giveback once peak net return reaches +4%;
- external-flow exhaustion / thesis invalidation when the last-five-event external net flow is non-positive and at least two sells occur.

It is a useful comparator, not a promoted rule. Unlike adaptive trailing v2, its protective stop is not a monotonic ratchet and its trailing giveback fraction is fixed.

## Matched results

All comparisons use the same entry candidates within each replay configuration, event-specific fees, 100 bps adverse slippage and the existing portfolio admission rules.

| Cohort | Policy | Resolved | Unresolved | Abstained | Mean net % | Median net % | Worst net % | Realized net PnL |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Session 4 concurrent-risk | Adaptive trailing v2 | 18 | 3 | 52 | -18.52% | -12.85% | -69.44% | -$1.111 |
| Session 4 concurrent-risk | Combined | 18 | 3 | 52 | -6.94% | -6.54% | -15.99% | -$0.416 |
| Session 4 cumulative-risk | Adaptive trailing v2 | 18 | 3 | 52 | -15.46% | -10.56% | -69.44% | -$0.474 |
| Session 4 cumulative-risk | Combined | 18 | 3 | 52 | -7.75% | -8.18% | -19.83% | -$0.285 |
| Session 5 cumulative-risk | Adaptive trailing v2 | 53 | 1 | 0 | -11.32% | -11.62% | -53.84% | -$0.592 |
| Session 5 cumulative-risk | Combined | 53 | 1 | 0 | -10.59% | -10.94% | -34.74% | -$0.520 |

### Paired trade-level comparison: combined minus adaptive trailing v2

| Cohort | Paired resolved trades | Mean difference | Median difference | Combined better | Combined worse |
|---|---:|---:|---:|---:|---:|
| Session 4 concurrent-risk | 18 | +11.58 pp | 0.00 pp | 7 | 2 |
| Session 4 concurrent-risk, excluding extreme D6f | 17 | +8.51 pp | 0.00 pp | 6 | 2 |
| Session 4 cumulative-risk | 18 | +7.71 pp | +4.13 pp | 17 | 1 |
| Session 4 cumulative-risk, excluding extreme D6f | 17 | +4.41 pp | +3.50 pp | 16 | 1 |
| Session 5 cumulative-risk | 53 | +0.73 pp | +0.38 pp | 44 | 9 |

D6f is a major tail observation: adaptive trailing v2 exited at -69.44%, while the combined policy exited at -5.64% under concurrent-risk sizing and -5.64% under cumulative-risk sizing. Excluding that single position, the combined policy still has a positive paired mean difference in both session-4 configurations. The improvement is smaller on session 5.

## Why the combined policy differs

For session 4 concurrent-risk sizing, the combined policy's 18 exits were:
- 6 entry-flow thesis invalidations;
- 7 hard-loss-cap exits;
- 3 peak-giveback exits;
- 2 volatility-scaled stops.

For session 4 cumulative-risk sizing:
- 4 entry-flow thesis invalidations;
- 10 hard-loss-cap exits;
- 2 peak-giveback exits;
- 2 volatility-scaled stops.

For session 5 cumulative-risk sizing:
- 4 entry-flow thesis invalidations;
- 35 hard-loss-cap exits;
- 6 peak-giveback exits;
- 3 positive-flow-exhaustion exits;
- 5 volatility-scaled stops.

This suggests earlier protective exits can reduce the severe losses that trailing-only logic misses before its profit activation. It does not prove the exact thresholds are optimal or robust.

## Limitations

- Only sessions 4 and 5; session 6 remains untouched.
- The combined policy has fixed thresholds and no monotonic protective-stop ratchet.
- Flow invalidation can be noisy; the last-five-event external flow is a small local sample.
- Portfolio replay outcomes are stake-dependent; modeled fees and price impact change with stake.
- Resolved-only metrics are incomplete when unresolved positions remain. Session 4 has 3 unresolved positions and session 5 has 1.
- No statistical significance or independent holdout claim is made.
- The experiment is research-only; no live trading.

## Next experiment

Keep both existing policies frozen. Test a new adaptive-combined candidate that:
1. starts with a volatility-scaled protective stop before the trailing activation;
2. tightens that boundary with observed exit-impact deterioration and external sell pressure;
3. ratchets the protective boundary monotonically so it never widens;
4. uses the adaptive peak-relative trailing boundary from v2 after +4% net peak;
5. retains the -8% hard-loss floor as a last-resort decision boundary;
6. executes only at the next eligible exact-reserve successor, with the 0–3 successor latency sensitivity retained.

Compare it against both frozen baselines on the same sessions, then freeze all rules before session-6 confirmation. No live trading.


## Adaptive combined v3 result — completed

The v3 candidate was implemented and replayed on the recovered session-4 tape and archived session 5. It adds a monotonic protective stop from entry, tightened by observed volatility, exit-impact deterioration and negative external sell flow, then uses the v2 adaptive peak-relative trailing boundary after +4% net peak. The -8% hard-loss floor remains a last-resort decision boundary.

| Cohort | Policy | Resolved | Unresolved | Abstained | Mean net % | Worst net % | Realized net PnL |
|---|---|---:|---:|---:|---:|---:|---:|
| Session 4 concurrent-risk | Adaptive trailing v2 | 19 | 3 | 51 | -18.00% | -69.44% | -$1.140 |
| Session 4 concurrent-risk | Combined | 19 | 3 | 51 | -7.03% | -15.99% | -$0.445 |
| Session 4 concurrent-risk | Adaptive combined v3 | 19 | 3 | 51 | -6.65% | -15.99% | -$0.421 |
| Session 4 cumulative-risk | Adaptive trailing v2 | 19 | 3 | 51 | -15.81% | -69.44% | -$0.484 |
| Session 4 cumulative-risk | Combined | 19 | 3 | 51 | -8.02% | -19.83% | -$0.300 |
| Session 4 cumulative-risk | Adaptive combined v3 | 19 | 3 | 51 | -7.64% | -19.83% | -$0.282 |
| Session 5 cumulative-risk | Adaptive trailing v2 | 53 | 1 | 0 | -11.32% | -53.84% | -$0.592 |
| Session 5 cumulative-risk | Combined | 53 | 1 | 0 | -10.59% | -34.74% | -$0.520 |
| Session 5 cumulative-risk | Adaptive combined v3 | 53 | 1 | 0 | -10.46% | -34.74% | -$0.499 |

### Incremental value of v3 over the existing combined rule

Paired mean return differences (v3 minus combined) were +0.38 pp on session 4 concurrent-risk, +0.38 pp on session 4 cumulative-risk, and +0.12 pp on session 5 cumulative-risk. Only 1 of 19, 1 of 19 and 2 of 53 paired trades improved respectively; most trades were unchanged. Thus the larger improvement is from adding an initial protective/flow stop compared with trailing-only v2. The adaptive depth/flow tightening in v3 adds only a small incremental difference over the existing combined rule in these samples.

V3 exit reasons were:
- Session 4 concurrent-risk: 5 adaptive protective stops, 3 adaptive trailing stops, 3 flow-thesis invalidations, 8 hard-loss exits.
- Session 4 cumulative-risk: 5 adaptive protective stops, 2 adaptive trailing stops, 1 flow-thesis invalidation, 11 hard-loss exits.
- Session 5 cumulative-risk: 5 adaptive protective stops, 9 adaptive trailing stops, 4 flow-thesis invalidations, 35 hard-loss exits.

This is promising downside containment, not a proven profitable strategy. All portfolio mean returns remain negative, unresolved exposure persists, and session 6 remains untouched. Freeze v3 as a candidate; do not optimize its thresholds against sessions 4/5. Validate code and compare on the untouched confirmation session only after the entry, sizing and execution assumptions are frozen.

Implementation: adaptive_protective_boundary() and policy adaptive_combined_v3 in analysis/dynamic-exit-replay.py. Validation: [run 51982140011](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51982140011), successful. Session-4 recovered replay: [run 51982387268](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51982387268). Session-5 archived replay: [run 51982084914](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51982084914).


## Updated session-4 v3 result after merged twenty-first recovery

The v3-priority and v2-priority backfills were merged before replay. The adaptive combined v3 portfolio now has 28 resolved, 3 unresolved and 42 abstentions under concurrent-risk sizing (mean -9.04%, median -8.56%, worst -54.07%, realized net PnL about -$0.84), and 29 resolved, 3 unresolved and 41 abstentions under cumulative session-risk sizing (mean -8.30%, median -8.96%, worst -17.53%, realized net PnL about -$0.51). The 21st recovery resolved two additional positions: one by hard-loss cap and one by flow-thesis invalidation.

This remains a negative-expectancy result with three unresolved positions. The worst concurrent-risk loss remains severe; the cumulative risk budget contains dollar loss more effectively but does not establish positive expectancy. The remaining open positions must continue to reserve capacity.
