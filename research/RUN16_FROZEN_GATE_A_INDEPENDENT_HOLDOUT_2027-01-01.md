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
