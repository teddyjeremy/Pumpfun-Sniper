# Run13 entry-quality gate experiment

Date: 2026-12-31  
Source paired-data artifact: `18343494170`  
Workflow run: `53027195155`  
Result artifact: `18353864368`  
Workflow conclusion: success.

## Objective

The decoupled exit replay established that the adaptive exit controller's decision path is stable when entry and decision-mark slippage are held constant. It also showed that the controller's improved mean return does not translate into the required win/loss ratio or lower portfolio drawdown.

This experiment keeps the exit controller unchanged and tests whether a simple, point-in-time entry-quality gate can improve the candidate pool. Every scenario uses 100 bps entry-fill slippage, 100 bps controller liquidation-mark slippage, 100 bps realised exit-fill slippage, one-event entry delay, one-event exit delay and the same Run13 paired dataset.

The pressure ratio is the entry snapshot's external net SOL flow divided by the contemporaneous post-event virtual SOL reserve. It is a dataset-derived screening feature, not USD volume, market cap or liquidity.

## Gates tested

- **Gate A:** retain candidates with pressure ratio above the existing 0.02 lower threshold and at or below 0.04.
- **Gate B:** same lower threshold, pressure ratio at or below 0.05.
- **Gate C:** pressure ratio at or below 0.05 and entry fee at least 200 bps.

The fee condition is exploratory only. Its positive in-sample association must not be interpreted as a causal reason to prefer higher fees or as a permanent strategy rule.

## Execution-grid results

| Gate | Policy | Eligible candidates | Capacity accepted | Resolved | W/L | Mean net % | Median net % | Worst trade | CVaR10 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | Baseline | 129 | 31 | 28 | 20/8 | 11.20 | 8.89 | -14.17 | -11.83 |
| A | Adaptive | 129 | 91 | 88 | 56/32 | 13.21 | 6.09 | -14.48 | -11.96 |
| B | Baseline | 152 | 39 | 36 | 22/14 | 6.73 | 5.65 | -35.16 | -22.12 |
| B | Adaptive | 152 | 108 | 105 | 62/43 | 11.24 | 5.24 | -25.12 | -14.28 |
| C | Baseline | 135 | 41 | 38 | 25/13 | 7.53 | 6.42 | -35.16 | -22.28 |
| C | Adaptive | 135 | 122 | 120 | 77/43 | 13.34 | 8.03 | -29.95 | -17.84 |

The pressure cap of 0.04 produces the strongest execution-grid tail protection. The adaptive version's worst trade is -14.48%, compared with -29.91% in the ungated decoupled replay. However, the baseline under Gate A has a better win/loss ratio (2.50:1 versus 1.75:1) and slightly better CVaR10. The adaptive policy accepts more than twice as many trades, but that additional throughput does not produce a better win/loss ratio.

Gate B is weaker on win/loss ratio than Gate A and permits materially worse tail losses. Gate C has a higher mean return than A in the adaptive grid, but its worst trade and CVaR10 are worse; its extra fee condition also lacks a defensible causal interpretation.

## Funded-wallet results

| Gate | Policy | Accepted | Closed | W/L | Realised PnL SOL | Ending cost-basis equity SOL | Max drawdown SOL | Worst trade |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A | Baseline | 9 | 8 | 5/3 | 0.017302 | 0.117237 | 0.001877 | -10.66% |
| A | Adaptive | 12 | 11 | 6/5 | 0.018444 | 0.118379 | 0.002156 | -12.43% |
| B | Baseline | 10 | 9 | 6/3 | 0.020283 | 0.120218 | 0.001977 | -10.62% |
| B | Adaptive | 13 | 12 | 7/5 | 0.019429 | 0.119364 | 0.002156 | -12.43% |
| C | Baseline | 10 | 9 | 6/3 | 0.020283 | 0.120218 | 0.001977 | -10.62% |
| C | Adaptive | 7 | 6 | 4/2 | 0.006159 | 0.106094 | 0.001692 | -11.28% |

Gate A's adaptive wallet has slightly higher PnL and ending equity than its baseline, but its win/loss ratio is worse (1.20:1 versus 1.67:1), maximum drawdown is higher, and worst closed trade is worse. Gate B's baseline beats the adaptive wallet on PnL, equity, drawdown and win/loss ratio. Gate C substantially reduces adaptive trade count and PnL; it is not a useful improvement.

## Decision

Gate A (pressure ratio 0.02–0.04) is the best candidate entry filter among these three in-sample variants for limiting severe losses. It does **not** solve the strategy's core requirement:
- Best observed funded-wallet win/loss ratio in this experiment is 2:1, still below 3:1.
- The adaptive wallet does not consistently outperform the baseline on risk-adjusted measures.
- The highest-throughput adaptive variant still has worse funded-wallet drawdown and win/loss ratio than the baseline in Gate A.
- The fee-based Gate C is not retained as a rule.

Do not promote Gate A or any other gate to production from this single Run13 sample. It is a candidate for a frozen, independent chronological holdout. The next valid experiment should apply Gate A without retuning to a different time period, preserving the exact execution assumptions and comparing baseline versus adaptive exits. If no independent dataset with complete point-in-time fields exists, collect one before making a deployment decision.

## Limitations

- All results are from the same Run13 sample used to select and evaluate the gates; selection bias is likely.
- The pressure ratio is not a substitute for verified USD volume, market cap or executable liquidity.
- The fee association is descriptive and may reflect protocol state or sample composition.
- Constant-product reserve reconstruction and synthetic slippage are not historical signed fills.
- Funded-wallet unresolved positions remain valued at cost basis, not marked to market.
- Same-slot ordering and event-count latency remain limitations.
