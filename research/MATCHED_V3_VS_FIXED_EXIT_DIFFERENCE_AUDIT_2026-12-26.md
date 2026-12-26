# Matched-entry audit: adaptive combined v3 versus fixed exits — 2026-12-26

## Question

On identical entries and identical next-successor execution delay, where does `adaptive_combined_v3` improve or damage the exit compared with the fixed +8% take-profit / -5% stop baseline? This isolates exit-policy differences from entry selection, portfolio capacity and successor-delay changes.

## Method

- Reused the exact archived session-4 and session-5 latency artifacts; no new collection.
- Compared delay-0 outputs (the first eligible exact-reserve successor after a trigger).
- Matched by mint/session and retained only cases where both policies produced resolved exits.
- Compared net executable-model exit return per matched entry: v3 exit net % minus fixed exit net %.
- This is a paired exit comparison, not an independently validated strategy PnL. It does not correct the reserve quote, fee or ordering limitations listed below.

## Paired results

| Session | Paired resolved entries | V3 better | V3 worse | Equal | Mean paired difference | Median paired difference |
|---|---:|---:|---:|---:|---:|---:|
| 4 | 37 | 24 | 12 | 1 | +0.14 pp | +0.03 pp |
| 5 | 53 | 8 | 45 | 0 | -5.44 pp | -4.38 pp |

The session-4 marginal improvement did not replicate. In session 5, v3 produced a worse exit on 45 of 53 paired trades. This explains why session-5 v3 underperformed the fixed baseline even though both used the same entry cohort.

## Session-5 difference by v3 exit reason

| V3 exit reason | Paired trades | Mean v3-minus-fixed | Median v3-minus-fixed | V3 better / worse |
|---|---:|---:|---:|---:|
| Hard loss cap | 35 | -5.97 pp | -4.85 pp | 2 / 33 |
| Adaptive protective stop v3 | 5 | -8.44 pp | -9.10 pp | 1 / 4 |
| Adaptive trailing stop v3 | 9 | -3.10 pp | -2.49 pp | 3 / 6 |
| Entry flow thesis invalidated v3 | 4 | -2.29 pp | -1.57 pp | 2 / 2 |

The dominant failure mode is not a subtle trailing-stop calibration issue: 35 of 53 v3 resolved trades exited via the hard-loss cap, and 33 of those 35 were worse than the fixed baseline. The five protective-stop exits also underperformed fixed on four of five trades. This indicates the current v3 protective logic often did not get the position out early enough to beat the fixed -5% stop under this session's path and execution assumptions.

This is a diagnostic of the current implementation and sample, not proof that a tighter stop will generalize. Tightening thresholds on these same sessions would be in-sample tuning.

## Session-4 difference by v3 exit reason

| V3 exit reason | Paired trades | Mean v3-minus-fixed | Median v3-minus-fixed | V3 better / worse |
|---|---:|---:|---:|---:|
| Hard loss cap | 28 | -0.79 pp | +0.03 pp | 19 / 9 |
| Adaptive protective stop v3 | 6 | -0.44 pp | -0.13 pp | 2 / 3 |
| Adaptive trailing stop v3 | 2 | +14.94 pp | +14.94 pp | 2 / 0 |
| Entry flow thesis invalidated v3 | 1 | +0.06 pp | +0.06 pp | 1 / 0 |

Session 4's small paired mean improvement is concentrated in two trailing-stop exits. The protective-stop and hard-cap groups did not show a consistent advantage. This further cautions against using the pooled session-4 mean as evidence for v3.

## Representative session-5 divergences

- V3 materially improved a few exits: `5n1KbreX` by +6.78 pp, `3r7ibD5x` by +6.41 pp, and `5J8xcno6` by +3.92 pp versus fixed.
- V3 materially worsened several exits: `8xYhsAeu` by -22.16 pp (fixed take-profit versus v3 trailing exit), `G8mLrz5L` by -20.02 pp, `FdRNUVfP` by -19.91 pp, `HVN5fLQL` by -19.53 pp, and `5c15pjZc` by -17.34 pp.
- These examples show both premature giveback of winners and delayed loss realization. They are selected illustrations, not a separate statistical test.

## Decisions

1. Keep `adaptive_combined_v3` unapproved. The session-5 paired evidence is materially negative.
2. Do not respond by simply tightening the hard cap or protective-stop threshold on sessions 4–5. That would be in-sample optimization.
3. Preserve the fixed baseline as a benchmark, not as an approved trading rule.
4. Separate three mechanisms in future tests: initial protective stop, thesis invalidation and post-profit trailing. Each must show incremental benefit on identical entries, with tail outcomes and missed winners reported.
5. Investigate why the adaptive protective boundary failed to pre-empt the hard cap on the session-5 paths. Record the boundary value, preceding mark, trigger mark, next executable mark and fill gap for each stop.
6. Keep session 6 untouched. Freeze the definitions before evaluating it.

## Limitations

- Only sessions 4 and 5; small, non-independent cohorts.
- The session-4 input includes targeted historical backfills; session 5 is the archived capture.
- Constant-product reserve quote approximation, not official Pump SDK quote.
- Event-specific protocol and creator fees are included, but priority fees, ATA/rent and some instruction-specific costs are omitted.
- Receipt-time ordering limitations and missing transaction_index remain.
- Creator identity mismatches can contaminate external-flow classification.
- A next-successor fill is a conservative state-based replay, not a measured wall-clock latency or live execution simulation.
- Paired resolved-only comparisons omit cases where one policy remained unresolved; the complete entry/resolution/abstention accounting remains in the latency replication report.
- No live signing or real-money execution.

## Source artifacts

- Session 4: recovered latency artifact 17926711826, `session4-session_risk_budget-delay-0.json`.
- Session 5: matched v3 latency artifact 17928481460, `session5-adaptive-v3-delay-0.json`.
- Session-5 workflow: [51989819147](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51989819147).
- Full latency replication: `research/SESSION5_ADAPTIVE_V3_EXIT_LATENCY_REPLICATION_2026-12-26.md`.
