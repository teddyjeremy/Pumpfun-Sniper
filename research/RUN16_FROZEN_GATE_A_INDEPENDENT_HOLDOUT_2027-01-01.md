# Frozen Gate A independent Run16 holdout

Date: 2027-01-01  
Holdout workflow run: `53092943447`  
Source workflow run: `52637027253`  
Source artifact: `18197965634`  
Result artifact: `18383430749`  
Workflow conclusion: success  
Policy selection source: Run13 only  
Holdout source: Run16 (2026-12-29 collection)

## Purpose and protocol

This is the first independent chronological holdout of Gate A. The gate was selected from Run13 and frozen before evaluating Run16:

- Existing lower external-pressure threshold: strictly greater than 0.02.
- Frozen upper external-pressure threshold: at or below 0.04.
- No minimum entry-fee condition.
- Baseline first-flow exit and per-coin adaptive exit are compared on the same Run16 input.
- Entry delay: one observed event.
- Exit delay: one observed event.
- Entry-fill slippage: 100 bps.
- Controller decision-mark slippage: 100 bps.
- Realised exit-fill slippage: 100 bps.
- Network fee: 65,000 lamports per side.
- Funded-wallet replay: 0.1 SOL starting cash, initial stake 0.015 SOL, maximum stake 0.1 SOL, 0.005 SOL fee reserve, dynamic 15% cost-basis sizing, progressive concurrency rules.

No threshold or exit-policy parameter was tuned on Run16.

## Input and reconstruction coverage

| Measure | Run16 |
|---|---:|
| Successful rows seen | 143,679 |
| Eligible SOL rows before deduplication | 95,880 |
| Excluded non-SOL quote rows | 47,797 |
| Invalid/nonpositive reserve rows excluded | 2 |
| Unique eligible events | 95,880 |
| Decision examples | 95,880 |
| Resolved decision examples | 94,989 |
| Unresolved decision examples | 891 |
| Linear reserve-chain components | 891 |
| Exact reserve edges | 94,989 |
| Ambiguous components | 0 |
| Isolated components | 44 |
| Duplicate conflicts | 0 |
| Missing entry fee states | 0 |
| Missing creator identities | 0 |
| Missing future fee states | 0 |

These are reserve-chain reconstruction coverage figures. They do not establish global transaction ordering, executable liquidity or official SDK fills. The paired replay uses constant-product reserve reconstruction.

## Gate A execution-grid results

Gate A produced 127 eligible candidates before the replay's capacity filter.

| Metric | Baseline first-flow exit | Per-coin adaptive exit |
|---|---:|---:|
| Capacity accepted | 26 | 48 |
| Capacity blocked | 101 | 79 |
| Resolved | 23 | 46 |
| Unresolved | 3 | 2 |
| Wins | 12 | 25 |
| Losses | 11 | 21 |
| Win/loss ratio | 1.09:1 | 1.19:1 |
| Win rate | 52.17% | 54.35% |
| Mean net return | +8.18% | +9.84% |
| Median net return | +0.29% | +2.91% |
| 10th percentile | -24.48% | -18.89% |
| Worst trade | -49.77% | -49.77% |
| CVaR10 | -36.02% | -26.21% |

Adaptive exits improved mean and median net returns and the CVaR10 estimate. The W/L ratio improved only from 1.09:1 to 1.19:1 and remains far below the 3:1 target. The worst trade was unchanged at approximately -49.8%. The adaptive policy also accepted more trades under the event-capacity replay, so this is not a fixed-trade-count paired comparison.

## Funded-wallet results

The funded-wallet replay produced a different accepted trade set because positions occupy wallet capital for different durations and capacity is path-dependent.

| Metric | Baseline | Adaptive |
|---|---:|---:|
| Accepted positions | 22 | 11 |
| Closed trades | 21 | 10 |
| Unresolved positions | 1 | 1 |
| Wins / losses | 11 / 10 | 6 / 4 |
| W/L ratio | 1.10:1 | 1.50:1 |
| Realised net PnL | +0.020796 SOL | +0.030578 SOL |
| Ending available cash | 0.102731 SOL | 0.111513 SOL |
| Unresolved cost basis | 0.018 SOL | 0.019 SOL |
| Ending equity at cost basis | 0.120731 SOL | 0.130513 SOL |
| Maximum drawdown at cost basis | 0.016730 SOL | 0.007121 SOL |
| Worst closed trade | -49.72% | -21.09% |
| CVaR10 | -35.96% | -21.09% |
| Network fees | 0.002795 SOL | 0.001365 SOL |

The adaptive wallet result is encouraging on realised PnL, drawdown and worst closed trade, but it closed fewer than half as many trades as baseline (10 versus 21). Its 1.50:1 W/L ratio is still below target. Ending equity includes the unresolved position at cost basis; it is not a mark-to-market liquidation value. Do not interpret the higher cost-basis equity as fully realised withdrawable profit.

## What this holdout establishes

1. Gate A's positive Run13 pattern did not produce a 3:1 win/loss ratio on Run16.
2. Adaptive exits again improved execution-grid mean return and CVaR10 versus the baseline, but the W/L improvement was small and the worst loss remained severe.
3. In the funded-wallet replay, adaptive exits produced higher realised PnL with fewer completed trades, lower modelled drawdown and a less severe worst closed trade.
4. The adaptive wallet W/L ratio was 1.50:1, not 3:1.
5. The result supports continued research into adaptive exits, but does not justify live deployment or claiming that Gate A is a validated profitable entry strategy.

## Required next work

Do not retune Gate A on Run16. Keep Run13 as the policy-selection sample and Run16 as a consumed holdout. A new threshold chosen after seeing Run16 would require a third, untouched chronological cohort for validation.

Before considering deployment, address the following evidence gaps:

- Validate point-in-time mint/freeze authority, creator and insider exposure, and liquidity/security state for every candidate.
- Add verified point-in-time market cap using supply and contemporaneous SOL/USD; do not substitute virtual-reserve ratios.
- Add real rolling volume with explicit units and source.
- Validate migrated-pool liquidity and lock state, and distinguish it from Pump.fun bonding-curve reserves.
- Test exact entry and exit feasibility using transaction-level quote/fill evidence or a conservative, calibrated execution model, including same-slot ordering, priority fees, failed transactions and size-dependent impact.
- Mark unresolved positions to realistic liquidation value or report them separately without adding cost basis to a headline equity/profit figure.
- Run a further untouched chronological holdout before selecting any revised policy.

## Reproducibility

- Workflow: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53092943447
- Source artifact: `18197965634`
- Result artifact: `18383430749`
- Frozen workflow: `.github/workflows/frozen-gate-a-run16-holdout.yml`
- Execution output: `results/gate-a-execution.json`
- Funded-wallet output: `results/gate-a-funded-wallet.json`
- Manifest: `results/holdout-manifest.json`

All outputs are research-only. No live signing or trading was performed.

## Exit-trigger-to-fill failure diagnostic

The adaptive execution-grid trade records expose why the protective boundary is not a guaranteed maximum loss:

| Example | Trigger mark net | Realised exit net | Adverse trigger-to-fill gap |
|---|---:|---:|---:|
| Worst adaptive trade | -8.92% | -49.77% | 40.85 percentage points |
| Another severe loss after a profitable peak | +22.50% | -21.25% | 43.75 percentage points |
| Weak-tier loss after a large peak | -16.73% | -20.97% | 4.24 percentage points |

The first case triggered near the nominal -8% protective level, but the next observed fill state was roughly 40.85 percentage points worse. The second case had a strong positive trigger mark before the delayed exit fill crossed into a loss. These are modelled reserve-chain transitions, not proof of a real transaction's attainable fill, but they show that a one-event exit delay can overwhelm the controller boundary.

This is a structural execution risk, not something that can be fixed by merely changing the displayed stop percentage. The next execution work must test faster/earlier sell submission, multiple exit-latency states, and conservative adverse-move assumptions while keeping decision marks separate from realised fills. Do not tune the Run16 policy on these diagnostics; use them to define the next experiment and reserve a fresh holdout for any changed policy.

## Exit-fill slippage sensitivity (same frozen Run16 policy)

A follow-up stress workflow replayed the exact same immutable Run16 source artifact (18197965634) and the same frozen Gate A/adaptive policy. It changed only realised exit-fill slippage. Entry-fill slippage and controller decision-mark slippage remained fixed at 100 bps each; entry and exit delays remained one observed event; network fees remained 65,000 lamports per side. No thresholds or policy parameters were changed.

### Adaptive execution-grid sensitivity

| Realised exit slippage | Resolved | Wins / losses | W/L ratio | Mean net | Median net | 10th percentile | Worst trade | CVaR10 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 bps | 46 | 26 / 20 | 1.30:1 | +10.96% | +3.96% | -18.06% | -49.26% | -25.45% |
| 100 bps | 46 | 25 / 21 | 1.19:1 | +9.84% | +2.91% | -18.89% | -49.77% | -26.21% |
| 200 bps | 46 | 24 / 22 | 1.09:1 | +8.73% | +1.86% | -19.71% | -50.29% | -26.96% |

The same 48 candidates were capacity-accepted at every slippage level, with 46 resolved and two unresolved. The W/L ratio fell from 1.30:1 at zero realised exit slippage to 1.09:1 at 200 bps. Mean return fell by 2.24 percentage points and median return by 2.10 points from 0 to 200 bps. CVaR10 worsened by 1.51 points. The worst loss also deteriorated, from -49.26% to -50.29%.

### Baseline execution-grid sensitivity

| Realised exit slippage | Resolved | Wins / losses | W/L ratio | Mean net | Median net | 10th percentile | Worst trade | CVaR10 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 bps | 23 | 13 / 10 | 1.30:1 | +9.28% | +1.31% | -23.70% | -49.26% | -35.37% |
| 100 bps | 23 | 12 / 11 | 1.09:1 | +8.18% | +0.29% | -24.48% | -49.77% | -36.02% |
| 200 bps | 23 | 11 / 12 | 0.92:1 | +7.08% | -0.73% | -25.25% | -50.29% | -36.68% |

The baseline W/L ratio falls below 1:1 at 200 bps. Adaptive is more resilient than baseline on mean return and CVaR10 at each tested slippage level, but neither policy approaches the 3:1 target.

### Funded-wallet sensitivity

| Exit slippage | Policy | Closed W/L | W/L ratio | Realised PnL | Ending cost-basis equity | Max drawdown | Worst closed trade |
|---:|---|---:|---:|---:|---:|---:|---:|
| 0 bps | Baseline | 11 / 10 | 1.10:1 | +0.024077 SOL | 0.124012 SOL | 0.015009 SOL | -49.20% |
| 0 bps | Adaptive | 6 / 4 | 1.50:1 | +0.033127 SOL | 0.133062 SOL | 0.006817 SOL | -20.29% |
| 100 bps | Baseline | 11 / 10 | 1.10:1 | +0.020796 SOL | 0.120731 SOL | 0.016730 SOL | -49.72% |
| 100 bps | Adaptive | 6 / 4 | 1.50:1 | +0.030578 SOL | 0.130513 SOL | 0.007121 SOL | -21.09% |
| 200 bps | Baseline | 9 / 12 | 0.75:1 | +0.017035 SOL | 0.116970 SOL | 0.018629 SOL | -50.24% |
| 200 bps | Adaptive | 6 / 4 | 1.50:1 | +0.028661 SOL | 0.128596 SOL | 0.007213 SOL | -21.93% |

The wallet replay kept the same accepted-position counts at all three slippage levels: 22 baseline positions and 11 adaptive positions, with one unresolved position in each policy. Adaptive realised PnL remained higher and modelled drawdown lower at each level, but it did so with fewer completed trades. Its 1.50:1 wallet W/L ratio is still not the required 3:1. Ending equity includes the unresolved position at cost basis and must not be represented as liquidation value.

### Invariance and interpretation

The stress run kept the adaptive execution-grid candidate set, capacity acceptance, resolved/unresolved count, entry fills, exit trigger positions, exit fill positions and exit reasons unchanged across the three exit-slippage scenarios. The controller did not react to the realised-fill stress; only realised proceeds and return classification changed. This confirms that the stress isolates fill-price sensitivity rather than silently changing the strategy's decisions.

The stress does not prove that 0, 100 or 200 bps is the true live slippage distribution. The replay remains a constant-product reserve reconstruction, not an official Pump.fun SDK quote or transaction-level fill simulation. It does show that the current result depends materially on exit execution quality, and that a nominal stop cannot cap losses when the next available exit state is much worse.

**Decision:** retain the adaptive policy as a research comparator, not a deployable strategy. Do not tune it on this consumed Run16 holdout. The next experiment should isolate exit latency (zero-, one- and two-event delay) using the same frozen policy and separately record controller trigger mark versus realised fill. Any policy change selected from these results must be validated on a third untouched chronological cohort.

### Stress-run reproducibility

- Stress workflow: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53109047382
- Stress result artifact: 18389462556
- Stress workflow commit: 32ee202314f18babe2654d068f29567d98074ca1
- Source Run16 workflow: 52637027253
- Source Run16 artifact: 18197965634
- Output files: results/execution-exit-0bps.json, results/execution-exit-100bps.json, results/execution-exit-200bps.json, results/wallet-exit-0bps.json, results/wallet-exit-100bps.json, results/wallet-exit-200bps.json, and results/slippage-stress-summary.json.


## Exit-latency sensitivity (zero, one and two observed events)

A further stress workflow replayed the same immutable Run16 source artifact (18197965634), the same 127 frozen Gate A candidates, and the unchanged baseline/adaptive controller policies. It varied only the delay between controller exit trigger and realised exit fill: zero, one or two observed events. Entry delay remained one event; entry-fill and decision-mark slippage remained 100 bps; realised exit slippage remained 100 bps; network fees remained 65,000 lamports per side. The quote model remained constant-product reserve reconstruction. No threshold or policy parameter was tuned.

### Execution-grid results

| Exit delay | Policy | Resolved | Wins / losses | W/L ratio | Mean net | Median net | P10 | Worst | CVaR10 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 events | Baseline | 39 | 23 / 16 | 1.44:1 | +20.12% | +9.51% | -19.90% | -29.04% | -23.44% |
| 0 events | Adaptive | 121 | 60 / 61 | 0.98:1 | +11.68% | -0.19% | -17.43% | -32.43% | -21.59% |
| 1 event | Baseline | 23 | 12 / 11 | 1.09:1 | +8.18% | +0.29% | -24.48% | -49.77% | -36.02% |
| 1 event | Adaptive | 46 | 25 / 21 | 1.19:1 | +9.84% | +2.91% | -18.89% | -49.77% | -26.21% |
| 2 events | Baseline | 17 | 9 / 8 | 1.13:1 | +8.10% | +0.83% | -30.36% | -49.95% | -40.15% |
| 2 events | Adaptive | 23 | 12 / 11 | 1.09:1 | +11.53% | +1.41% | -21.25% | -49.95% | -31.89% |

Capacity accepted/blocked changed materially with delay. Baseline accepted 42/127, 26/127 and 20/127 at zero, one and two events respectively. Adaptive accepted 122/127, 48/127 and 26/127. The zero-delay adaptive replay's 121 resolved trades are therefore not a like-for-like trade-count comparison with the baseline's 39. Adaptive mean return was lower than baseline at zero delay, higher at one event, and higher at two events; its W/L ratio stayed around 1:1 and never reached the 3:1 target. At two events, adaptive CVaR10 was -31.89%, still materially adverse.

### Funded-wallet replay

| Exit delay | Policy | Accepted positions | Closed | Wins / losses | W/L ratio | Realised PnL | Ending cost-basis equity | Max drawdown | Worst closed |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 events | Baseline | 10 | 9 | 6 / 3 | 2.00:1 | +0.019400 SOL | 0.119335 SOL | 0.005203 SOL | -28.90% |
| 0 events | Adaptive | 119 | 119 | 60 / 59 | 1.02:1 | +0.622296 SOL | 0.722296 SOL | 0.114329 SOL | -31.94% |
| 1 event | Baseline | 22 | 21 | 11 / 10 | 1.10:1 | +0.020796 SOL | 0.120731 SOL | 0.016730 SOL | -49.72% |
| 1 event | Adaptive | 11 | 10 | 6 / 4 | 1.50:1 | +0.030578 SOL | 0.130513 SOL | 0.007121 SOL | -21.09% |
| 2 events | Baseline | 5 | 4 | 3 / 1 | 3.00:1 | +0.017940 SOL | 0.117875 SOL | 0.003145 SOL | -18.50% |
| 2 events | Adaptive | 4 | 3 | 3 / 0 | Not estimable (zero losses) | +0.029171 SOL | 0.129106 SOL | 0.000065 SOL | +17.26% |

These wallet figures are especially path- and capacity-sensitive. The zero-delay adaptive result (119 accepted and closed trades, +0.622296 SOL realised PnL) is an extreme discontinuity relative to one-event adaptive (10 closed trades, +0.030578 SOL). It must not be interpreted as evidence of a robust live edge: the model is a reserve-chain reconstruction, zero delay is an idealised execution assumption, and the zero-delay replay has a 0.114329 SOL maximum drawdown. The two-event adaptive wallet result has only three closed trades, all winners; it is far too small to establish a meaningful win/loss ratio or 3:1 edge. In all cases, ending cost-basis equity includes unresolved positions at cost basis where present and is not liquidation value.

### Controller-trigger invariance audit

The first audit implementation incorrectly included fill-resolution labels in the controller signature. A missing or out-of-archive delayed fill can change a trade's resolution reason without changing the controller's trigger. The corrected audit compares the controller trigger position and controller reason independently of fill-resolution status.

| Exit delay | Baseline candidates compared | Baseline mismatches | Adaptive candidates compared | Adaptive mismatches |
|---:|---:|---:|---:|---:|
| 0 events | 127 | 0 | 127 | 0 |
| 1 event | 127 | 0 | 127 | 0 |
| 2 events | 127 | 0 | 127 | 0 |

The corrected audit confirms that the controller trigger paths are invariant across the three fill-delay scenarios for all 127 candidates under each policy. The earlier reported mismatch concern was an audit-definition problem, not evidence that realised fill delay changed the controller decisions. Delayed fills still change realised returns, unresolved outcomes and funded-wallet capital recycling.

### Interpretation and decision

Exit latency is a first-order variable in this replay. At one event, the adaptive policy's execution-grid mean and CVaR10 exceed the baseline; at zero events, baseline mean is substantially higher; at two events, both policies have severe tails and adaptive W/L remains only 1.09:1. The large zero-delay adaptive wallet PnL is coupled to much higher turnover and drawdown and is not a defensible deployment estimate. These are not proof of attainable transaction-level fills because the underlying model is still constant-product reserve reconstruction rather than official SDK quotes or signed transaction fills.

The test does not identify a new preferred exit delay or justify changing the strategy. Zero delay is an idealised lower bound, while one- and two-event delays show how quickly outcomes can deteriorate. Keep the adaptive controller as a research comparator only. Do not tune Gate A or the exit policy on consumed Run16. Any changed policy must be assessed on a third untouched chronological cohort with calibrated transaction-level latency, priority-fee, failure and size-dependent impact evidence.

### Latency-stress reproducibility

- Corrected stress workflow: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53130223755
- Corrected result artifact: 18397244198
- Workflow commit: bbfa99993b5e7d9ba320b58e38c0ece85f0825dc
- Source Run16 workflow: 52637027253
- Source Run16 artifact: 18197965634
- Output: results/exit-latency-stress-summary.json
- Rebuilt paired dataset: paired-run16/summary.json


## Important scope correction — Gate A is not the production candidate filter

The Run16 latency and exit-slippage experiments in this report are conditional tests of the frozen Gate A pressure cohort. They are **not** a replay of the full intended live-trading universe and must not be described as performance on production-eligible coins.

The latency workflow selected candidates with only the frozen pressure condition (external pressure >0.02 and <=0.04), then applied its replay capacity filter. The paired dataset builder separately excluded non-normal-mode rows, non-SOL quote rows, invalid reserves and ambiguous/non-linear reserve components. Those data-integrity exclusions are not equivalent to the complete trader eligibility gates.

In particular, this replay did not establish for each candidate, at the historical decision timestamp:

- verified $5,000–$10,000 market cap using token supply and contemporaneous SOL/USD;
- explicit rolling USD/SOL volume in a defined window;
- <=300-second token age at actual entry;
- point-in-time mint/freeze authority and complete security evidence;
- creator/early-wallet distribution vetoes using validated attribution;
- actual-route, exact-size buy and sell quotes with quote freshness;
- size-dependent impact, no-fill probability and transaction-level execution feasibility.

Missing evidence for any of these must be classified UNKNOWN/FAIL-CLOSED, not assumed to pass. The report's 127 Gate A candidates and all latency metrics are therefore research diagnostics for the pressure-filtered reserve-chain cohort only. They cannot be used as production-strategy win rate, expected return or portfolio performance.

The next production-relevant replay must first construct a point-in-time eligibility ledger for every launch/candidate, with one row per mint and explicit PASS/FAIL/UNKNOWN for each hard gate. Only candidates passing every required hard gate may enter the paired strategy replay. The report must show attrition by gate, the final eligible count, rejected-candidate outcomes for diagnostic purposes, and strategy results on the eligible set only. Where Run16 lacks historical evidence (especially USD market cap/volume, security snapshots or executable quotes), those candidates remain UNKNOWN and must not be silently included. If the required evidence cannot be reconstructed, a separate adequately instrumented cohort must be collected before making production claims.
