# Predictive Pressure Entry Replay — Results (2026-12-30)

## Decision

**Reject Predictive Pressure Entry V1 as a trading rule.** The experiment did not improve the delayed-entry baseline. No tested threshold approached the 3:1 win/loss target, and every combined threshold had negative mean net return under the configured replay assumptions.

This is a research rejection, not proof that prediction is impossible. The tested predictor was deliberately simple: one observed event's cumulative external net SOL divided by post-event virtual SOL reserves. It was not a multi-event forecast model.

## Reproducibility

Two manually dispatched workflow runs completed successfully:

- Cohort artifact `18183172109`: [run 52777022338](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52777022338), output artifact `18251053112`.
- Cohort artifact `18179381228`: [run 52778706242](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52778706242), output artifact `18253320666`.

Both used stake 17,241,379 lamports, 100 bps synthetic slippage haircut on each side, 65,000 lamports network fee per side, one observed-event entry delay after the signal, the unchanged V1 flow-exhaustion exit, and max three concurrent positions.

The paired inputs contained 76,169 and 45,583 decision/chain-state rows respectively. Position-zero components with a following state were 503 and 397.

## Predictor tested

At chain position 0, calculate:

`external_net_sol / (post_event_virtual_sol_reserves / 1e9)`

If the ratio is strictly greater than the threshold, signal immediately. Simulate the entry at position 1. No position-1 feature is used to decide the signal.

Thresholds: 0.5%, 1%, 2%, 5%, and 10%.

## Combined results across both cohorts

| Position-zero threshold | Signals | Accepted | Capacity blocked | Wins | Losses | Unresolved | W/L | Mean net % | Median net % | Trades >=50% |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.5% | 17 | 14 | 3 | 4 | 5 | 5 | 0.80:1 | -7.91% | -8.05% | 0 |
| 1% | 14 | 14 | 0 | 5 | 5 | 4 | 1.00:1 | -1.59% | -2.23% | 1 |
| 2% | 12 | 12 | 0 | 4 | 5 | 3 | 0.80:1 | -2.17% | -8.05% | 1 |
| 5% | 8 | 8 | 0 | 2 | 4 | 2 | 0.50:1 | -7.61% | -16.91% | 1 |
| 10% | 4 | 4 | 0 | 2 | 2 | 0 | 1.00:1 | -2.70% | -3.26% | 1 |

Mean and median are calculated over resolved accepted trades only. Unresolved trades are shown separately and are not counted as wins or losses.

## Delayed baseline comparison

The frozen strict-pressure baseline signals at position 1 and fills at position 2. Under the same 100 bps per-side synthetic slippage and fee assumptions:

| Cohort | Candidates | Resolved | Wins | Losses | W/L | Mean net % |
|---|---:|---:|---:|---:|---:|---:|
| `18183172109` | 19 | 18 | 8 | 10 | 0.80:1 | +4.26% |
| `18179381228` | 18 | 18 | 8 | 10 | 0.80:1 | -4.71% |
| Combined | 37 | 36 | 16 | 20 | 0.80:1 | -0.22% |

The predictor did not improve the result. The best combined predictive W/L was only 1.00:1 at 1% and 10%; the 10% result is just four trades. Every predictive threshold had negative mean net return. The 0.5% threshold also triggered portfolio-capacity blocking.

## Interpretation

1. A single early event's net-flow/reserve ratio is not a sufficiently reliable predictor of subsequent profitable continuation.
2. Lowering the threshold does not create a useful early-entry edge; it mostly admits weaker setups and creates more unresolved exposure.
3. Raising the threshold produces too few observations to establish a stable result.
4. The three-position cap blocked three of the 0.5% candidates in cohort `18183172109`; it did not block any other threshold's combined candidates.
5. The existing five-event flow-exhaustion exit was held constant, so this test isolates the change in entry timing as intended.

## Execution and data limitations

- The simulated entry at position 1 is one observed event after the position-zero signal. This is event-count latency, not measured milliseconds or actual transaction inclusion.
- Reserve quotes are reconstructed size-dependent constant-product quotes, not historical Pump.fun SDK quotes or signed fills.
- The 100 bps per-side slippage is a synthetic haircut, not measured fill slippage.
- Network fees are assumed; priority fees, failed transaction rates, actual inclusion delay, and gap-through behavior are not measured.
- Same-slot cross-mint ordering is approximate.
- These two cohorts have already been used in strategy research. Threshold results are exploratory and not untouched validation.
- This replay does not apply the complete point-in-time launch-age, market-cap, volume, mint-authority, and liquidity/security screening stack.

## Conclusion / next research direction

Do not deploy these thresholds and do not replace the frozen V1 baseline with this predictor. The next useful experiment must use a genuinely different kind of pre-trigger information, such as a rolling multi-event buy-flow acceleration/decay and sell-response feature, calculated strictly from prior events. It must be evaluated on a new untouched cohort and retain realistic execution-delay testing. Do not tune thresholds on these two cohorts and call the result validated.
