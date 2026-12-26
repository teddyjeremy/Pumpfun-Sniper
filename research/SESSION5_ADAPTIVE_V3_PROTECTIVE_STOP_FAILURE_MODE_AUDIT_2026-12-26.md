# Session-5 adaptive v3 protective-stop failure-mode audit — 2026-12-26

## Finding

The session-5 v3 underperformance is not only an exit-delay issue. The supposedly adaptive initial protective stop was frequently sitting at its -8% hard floor, so in most losing paths it behaved like the hard cap rather than a meaningfully adaptive stop.

At delay 0, among the 53 resolved v3 exits:
- 35 exited via `hard_loss_cap`.
- In 32/35 hard-cap exits, the final protective boundary was still exactly -8%.
- Only 3/35 hard-cap exits had a tightened boundary above -8%; all three still crossed the hard cap between observed states before the stop could execute.
- Five exits were explicitly classified as `adaptive_protective_stop_v3`; their trigger-to-fill gaps were materially adverse.

This is consistent with the paired-entry result: v3 was worse than fixed on 45/53 resolved session-5 entries.

## Hard-cap path details

For the 35 hard-cap exits:
- 32 had no effective tightening beyond the -8% floor.
- The three exceptions had boundaries of -1.00%, -6.89% and -4.94%, but the observed trigger marks were -18.08%, -10.52% and -9.10%, respectively.
- The gap from the previous observed mark to the trigger was -11.77 pp, -3.12 pp and -2.64 pp. The first is an especially severe discontinuity; all three had already crossed the nominal protective boundary before the next observable state.

The current function computes its base protective boundary as:

`-max(2%, hard_loss_cap - 1.5 \times observed\_volatility)`

It then adds up to three percentage points of tightening based on integer estimated exit-impact deterioration and recent external net-sell flow. In the session-5 hard-cap cohort, the diagnostics show that these inputs almost always left the boundary at -8%. The impact deterioration ratio was 1.0 in the three tightened hard-cap examples; the tightening came from the volatility and/or flow terms, not depth deterioration.

## Explicit protective-stop exits

Five entries triggered the adaptive protective stop:
- Trigger marks ranged from -6.29% to -7.97%.
- Median trigger-to-fill deterioration was -3.45 pp.
- The 10th-percentile trigger-to-fill deterioration was -14.94 pp; worst was -16.73 pp.
- Four of the five paired exits were worse than the fixed baseline. Their mean v3-minus-fixed difference was -8.44 pp.

Thus even when the adaptive boundary did tighten enough to trigger before the hard cap, the next executable reserve state could be much worse. The stop boundary is a decision threshold, not a guaranteed fill.

## Why the present adaptive logic is not sufficiently adaptive

The current implementation uses a short history of executable net marks to estimate volatility. Volatility is set to zero until at least two mark-to-mark changes exist. A fast early collapse can therefore arrive before the volatility estimate becomes informative. The depth adjustment uses an integer estimated impact ratio, which can remain at 1.0 despite small but meaningful depth deterioration. Flow tightening requires the last five external events to have non-positive net SOL and at least two sells; that condition may arrive only after price deterioration.

This audit identifies plausible mechanisms, but does not establish which input caused each individual stop to remain loose: the current output records diagnostics at the trigger, not the full per-state boundary history. Do not claim the three mechanisms are separately proven.

## Decisions

1. Do not promote v3. It did not beat the fixed baseline on session 5.
2. Do not simply reduce the -8% hard cap or tune the 1.5 volatility multiplier on sessions 4–5. That would be in-sample optimization.
3. Improve observability before changing behavior: retain per-state volatility, current impact, impact ratio, flow net/sell count, protective boundary, trailing boundary, previous mark and current mark.
4. Add a diagnostic label for a stop boundary crossed by a single observed jump, separate from a gradual boundary breach.
5. Compare stop trigger time and next-state fill separately. A better boundary cannot solve missing intermediate reserve states or a large trigger-to-fill gap.
6. Keep session 6 untouched for independent confirmation after the diagnostics and hypotheses are frozen.

## Limitations

- Single session-5 replay at delay 0, with a small session-5 cohort.
- Trigger/fill states are exact-reserve-chain successors, not wall-clock execution simulation.
- Constant-product reserve quote approximation; network and some instruction costs omitted.
- Receipt-time ordering and missing transaction_index remain.
- The report uses the saved trigger diagnostics; it does not reconstruct the entire per-event boundary path.
- No live signing or real-money execution.

## Source

- Session-5 artifact 17928481460, `session5-adaptive-v3-delay-0.json`.
- Workflow [51989819147](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51989819147).
- Paired comparison: `research/MATCHED_V3_VS_FIXED_EXIT_DIFFERENCE_AUDIT_2026-12-26.md`.
- Implementation: `adaptive_protective_boundary()` in `analysis/dynamic-exit-replay.py`.
