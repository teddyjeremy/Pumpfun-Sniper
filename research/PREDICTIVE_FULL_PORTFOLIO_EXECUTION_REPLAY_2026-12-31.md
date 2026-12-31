# Predictive Pressure — Full Portfolio Execution Simulation on Latest Paired Cohort

Date: 2026-12-31
Status: **Predictive V1 rejected on this cohort; not deployment evidence**

## Purpose

This run carries the position-zero predictive pressure signal through simulated buy execution, the existing flow-exhaustion exit, fee/slippage scenarios, chronological one-position admission, and SOL wallet accounting. It is compared with the frozen strict-pressure baseline on the exact same paired dataset.

This is the simulation the earlier threshold-only report did not complete. It is still a reserve-state execution reconstruction, not historical signed fills.

## Input and wallet

- Paired dataset artifact: `18311579493`; source raw collector artifact: `18311051841`.
- 98,623 decision examples; 97,740 resolved chain states; 883 chain components; 736 mints with their first two exact component states.
- Starting wallet: **0.100 SOL**.
- Fixed stake: **0.015 SOL** per trade.
- Initial maximum concurrency: **1 open position**.
- Assumed network fee: **65,000 lamports per attempt per side**.
- Protocol/creator fee: each chain state's recorded `fee_bps`.
- Slippage: explicit adverse haircut to token output / SOL proceeds.
- No compounding or stake increase; no position-size ladder.

## Rules compared

**Predictive entry:** calculate `external_net_sol / (post-event virtual SOL reserves / 1e9)` at chain position 0. Test thresholds 0.5%, 1%, 2%, 5%, and 10%. Signal at position 0; buy at position 1 plus scenario delay and failed-attempt events.

**Baseline:** calculate the same pressure ratio at position 1, require strictly greater than 10%, then buy at position 2 plus scenario delay and failed-attempt events.

**Exit for both:** first later decision position with a complete five-external-event window, external net SOL <= 0, and at least two external sells. Exit at the first subsequent state plus scenario delay/failure events.

**Portfolio:** process signals chronologically; admit only while the one-position cap and SOL cash requirement allow. Unresolved inventory remains locked and is not counted as a win or loss. Blocked signals are not treated as trades.

## Main results — 100 bps adverse haircut each side, no extra event delay

| Strategy | Threshold | Signals | Accepted | Blocked | Resolved | Unresolved | Wins | Losses | W/L | Mean net return | Ending free SOL |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Predictive | 0.5% | 7 | 4 | 3 | 3 | 1 | 1 | 2 | 0.50:1 | -3.07% | 0.083552 |
| Predictive | 1% | 5 | 3 | 2 | 3 | 0 | 1 | 2 | 0.50:1 | -3.07% | 0.098617 |
| Predictive | 2% | 3 | 3 | 0 | 3 | 0 | 1 | 2 | 0.50:1 | -0.84% | 0.099621 |
| Predictive | 5% | 1 | 1 | 0 | 1 | 0 | 1 | 0 | Not meaningful (n=1) | +14.90% | 0.102235 |
| Predictive | 10% | 1 | 1 | 0 | 1 | 0 | 1 | 0 | Not meaningful (n=1) | +14.90% | 0.102235 |
| Strict-pressure baseline | 10% | 22 | 22 | 0 | 22 | 0 | 6 | 16 | 0.375:1 | -3.42% | 0.088727 |

The 5% and 10% predictive thresholds each select the same single trade. That isolated win is not evidence of a repeatable edge. The best predictive threshold by sample size (1% or 2%) remains at 1 win to 2 losses and negative mean net return.

## Delay and failure sensitivity

| Strategy | Threshold | Scenario | Resolved | Unresolved | Wins | Losses | W/L | Mean net return | Ending free SOL | Locked unresolved stake |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| Predictive | 1% | +1 event entry and +1 event exit; 100 bps/side | 2 | 1 | 0 | 2 | 0:1 | -12.36% | 0.081227 | 0.015 |
| Predictive | 1% | One failed buy and sell attempt; 100 bps/side | 2 | 1 | 0 | 2 | 0:1 | -13.23% | 0.080902 | 0.015 |
| Predictive | 1% | +2 events each side; 200 bps/side | 2 | 1 | 0 | 2 | 0:1 | -19.05% | 0.079221 | 0.015 |
| Predictive | 2% | +1 event entry and +1 event exit; 100 bps/side | 3 | 0 | 0 | 3 | 0:1 | -11.02% | 0.095040 | 0 |
| Strict-pressure baseline | 10% | +1 event entry and +1 event exit; 100 bps/side | 22 | 0 | 5 | 17 | 0.294:1 | -14.10% | 0.053456 | 0 |
| Strict-pressure baseline | 10% | +2 events each side; 200 bps/side | 21 | 0 | 4 | 17 | 0.235:1 | -19.03% | 0.040069 | 0 |

## Decision

**Do not adopt Predictive Pressure V1.** On the latest paired cohort it did not reach the 3:1 win/loss objective, and its small apparent advantage over the baseline disappears under one-event entry and exit delay. The single-trade 5%/10% threshold result is too small to count as validation.

This agrees with the prior two-cohort predictive experiment: position-zero pressure thresholds did not improve the delayed baseline. The predictor is rejected as a standalone entry rule, not merely awaiting a higher threshold.

## Important limits

- This is a complete portfolio-level replay of the predictive entry and current flow-exhaustion exit on the available paired reserve data. It is **not** a complete discovery-to-trade eligibility funnel: point-in-time market-cap, USD volume, verified age, mint/freeze authority, creator-risk and locked-liquidity gates were not applied because the paired dataset does not provide complete point-in-time evidence for them.
- Buy/sell prices use constant-product reserve quote reconstruction and recorded fee bps. They are not official Pump.fun SDK quotes or signed fills.
- The 100/200 bps haircuts are explicit stress assumptions, not measured historical slippage.
- The 65,000-lamport network fee is assumed; actual priority fees, inclusion latency and historical failed hypothetical transactions are not observed. Failed-attempt scenarios add one assumed network fee and advance the fill state by one event.
- Event-count delay is not milliseconds. Same-slot cross-mint ordering remains approximate.
- Ending free SOL excludes the value of unresolved inventory; unresolved stake is reported separately and not marked to a fabricated exit price.

## Source

- Latest paired-dataset artifact: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52922451160
- Prior predictive pressure report: `research/PREDICTIVE_PRESSURE_ENTRY_REPLAY_RESULTS_2026-12-30.md`
