# Corrected Multi-Event Buy-Flow Acceleration Replay — 2026-12-30

## Decision

Reject this predictor version. The corrected implementation removes the zero-buy/epsilon-division bug, but the genuine positive-to-positive acceleration condition is too rare in these cohorts and does not produce a useful win/loss profile.

Do not combine this predictor with Strict Pressure V1 or promote it to a live entry rule.

## Replays

Both corrected workflow runs completed successfully on commit `563c558b27c7ced04c905b6ebc33a2de849a20d6`.

| Raw cohort artifact | Workflow run | Diagnostic mints | Valid positive buy in both events | Signals at default threshold | Resolved | Wins | Losses | Unresolved | W/L |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `18183172109` | [52803095221](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52803095221) | 427 | 9 | 3 | 2 | 1 | 1 | 1 | 1.00:1 |
| `18179381228` | [52803147461](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52803147461) | 332 | 3 | 0 | 0 | 0 | 0 | 0 | N/A |
| **Combined** | | **759** | **12** | **3** | **2** | **1** | **1** | **1** | **1.00:1** |

## Fixed execution assumptions

- Signal after chain position 1; fill at position 2 (one-event entry delay).
- Entry pressure strictly greater than 2% of post-event virtual SOL reserves.
- Both first and second event external buy increments must be strictly positive.
- Second-event buy / first-event buy must be at least 1.25.
- Second-event sell / buy at most 0.5 (the 1.0 variant did not add signals).
- Exit uses the unchanged strict-pressure five-event flow-exhaustion rule.
- Stake 17,241,379 lamports; 100 bps synthetic slippage haircut on each side; 65,000 lamports network fee per side; maximum three concurrent positions.

## What the diagnostics show

The previous implementation's inflated acceleration values came from dividing a positive second-event buy by an epsilon when the first-event buy was zero. After requiring positive buys in both events:

- Only 9 of 427 diagnostic mints in cohort 1 and 3 of 332 in cohort 2 had positive external buys in both events.
- In cohort 2, the largest valid acceleration ratio was only about 0.0333; none met the 1.25 threshold.
- Cohort 1 produced only three default-threshold signals. Two resolved: +1.56% and −3.58% net; the third remained unresolved at the capture/horizon boundary.
- Raising the acceleration threshold to 2.0 reduced cohort 1 to two signals, with zero wins, one loss and one unresolved. Cohort 2 still produced none.
- Changing the second-event sell/buy cap from 0.5 to 1.0 did not increase the signal count.

## Interpretation

The corrected calculation is now internally consistent, but the observed data does not support this particular two-event acceleration setup. The signal is extremely sparse and its resolved outcomes do not approach the project's 3:1 win/loss target. This is a rejection based on the two tested development cohorts, not proof that all multi-event buy-flow features are useless.

The replay still uses reserve-reconstructed constant-product quotes and synthetic slippage. Event-count delay is not measured transaction inclusion latency; it does not model actual SDK quotes, signed fills, observed priority fees, or real failed-transaction telemetry. These are development cohorts, not untouched out-of-sample validation.

## Artifacts

- Cohort `18183172109`: artifact `18261019289`, workflow run [52803095221](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52803095221).
- Cohort `18179381228`: artifact `18261299989`, workflow run [52803147461](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52803147461).
- Corrected implementation: [multi_event_buy_flow_acceleration_replay.py](https://github.com/teddyjeremy/Pumpfun-Sniper/blob/main/analysis/multi_event_buy_flow_acceleration_replay.py).
