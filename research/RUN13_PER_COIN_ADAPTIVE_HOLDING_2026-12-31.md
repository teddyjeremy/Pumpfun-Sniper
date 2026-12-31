# Per-coin adaptive holding experiment — Run13

Date: 2026-12-31  
Source paired-data artifact: `18343494170`  
Experiment workflow run: `53020599329`  
Experiment artifact: `18353066751`

## Objective

Replace a universal holding period with a coin-specific controller. The controller recalculates continuation quality at every observed chain event and allows a coin to remain open longer only while its own price momentum and external flow support continuation. Risk protection is independent of the time allowance.

## Policy tested

The second policy version was used:

- **Weak:** six-event allowance; 15% peak-profit giveback after trailing activation.
- **Moderate:** twelve-event allowance; 25% peak-profit giveback.
- **Strong:** twenty-four-event allowance; 35% peak-profit giveback.
- Tier is recalculated at every event.
- Strong continuation requires a complete five-event window, normalized external net flow at least 1% of post-event virtual SOL reserves, more external buys than sells, and three-event reserve-spot momentum at least +1.5%.
- Moderate continuation requires positive normalized flow with three-event momentum above -1%, or a net mark of at least +8% with five-event momentum above -3%.
- Otherwise the coin is weak.
- Protective floor: -8% net mark.
- Trailing protection activates at +10% peak net mark.
- Two consecutive bad five-event flow windows trigger an exit while the coin is weak and has not activated trailing protection.
- Absolute safety horizon: 40 events.

The six/twelve/twenty-four values are continuation allowances, not unconditional fixed exits. A coin can continue beyond its allowance while it remains moderate or strong. If it deteriorates into the weak tier after its allowance, it becomes eligible for the weakness-time exit. The absolute 40-event horizon always applies.

## Execution comparison

The same 224 entry candidates were replayed with one-event entry delay, one-event exit delay, 0.015 SOL stake, 65,000 lamports network fee per side, three-position portfolio capacity, and the same entry rule. The baseline exits at the first complete five-external-event window with non-positive external net flow and at least two sells.

| Exit slippage each side | Policy | Accepted | Resolved | Wins/losses | Mean net % | Median net % | Worst trade | CVaR10 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 0 bps | Baseline | 55 | 52 | 34/18 | 9.86 | 6.39 | -37.61 | -22.42 |
| 0 bps | Adaptive | 27 | 24 | 12/12 | 11.89 | 2.46 | **-14.54** | **-13.89** |
| 100 bps | Baseline | 55 | 52 | 30/22 | 7.66 | 4.25 | -38.87 | -23.98 |
| 100 bps | Adaptive | 152 | 149 | 84/65 | 9.55 | 3.07 | **-29.91** | **-19.49** |
| 200 bps | Baseline | 55 | 52 | 30/22 | 5.48 | 2.14 | -40.11 | -25.53 |
| 200 bps | Adaptive | 162 | 159 | 85/74 | 8.19 | 1.09 | **-31.33** | **-20.54** |

The adaptive controller reduces the worst single-trade loss and CVaR10 in every tested scenario. However, its win/loss ratio is lower than baseline at 100 and 200 bps. Its capacity usage is highly sensitive to the slippage assumption: at 0 bps it admitted only 27 positions, compared with 152 at 100 bps and 162 at 200 bps. The same slippage haircut is currently used both for the mark-to-liquidate decision and the assumed fill. Consequently, changing the stress assumption changes the controller's exit decisions, not just the execution outcome.

## Funded-wallet comparison

The wallet replay used 0.1 SOL starting capital, 0.015 SOL minimum initial trade, 0.1 SOL maximum trade, 0.005 SOL fee reserve, position sizing of max(0.015 SOL, 15% of cost-basis equity rounded down to 0.001 SOL), and concurrency of one position below 0.2 SOL, two at/above 0.2 SOL, and three at/above 0.3 SOL.

| Exit slippage each side | Policy | Accepted | Closed | W/L | Realized PnL SOL | Ending cost-basis equity SOL | Max drawdown SOL | Worst closed trade | CVaR10 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 bps | Baseline | 10 | 9 | 6/3 | 0.011529 | 0.111464 | 0.004314 | -19.77% | -19.77% |
| 0 bps | Adaptive | 16 | 15 | 7/8 | **0.019245** | **0.119180** | 0.005233 | **-14.38%** | **-13.57%** |
| 100 bps | Baseline | 10 | 9 | 5/4 | 0.008717 | 0.108652 | 0.004678 | -21.43% | -21.43% |
| 100 bps | Adaptive | 16 | 15 | 7/8 | **0.013565** | **0.113500** | 0.006925 | **-16.10%** | **-15.31%** |
| 200 bps | Baseline | 10 | 9 | 5/4 | 0.005657 | 0.105592 | 0.005414 | -23.03% | -23.03% |
| 200 bps | Adaptive | 16 | 15 | 7/8 | **0.011177** | **0.111112** | 0.006742 | **-17.81%** | **-17.03%** |

The adaptive version increases accepted wallet positions and realized PnL, and improves worst-trade and CVaR10 outcomes. But it also increases maximum portfolio drawdown and reduces the win/loss ratio. It therefore does not yet meet the desired risk profile.

## Interpretation

1. **Individual risk protection improved.** The worst closed trade and lower-tail average were less severe in all three execution scenarios.
2. **Portfolio risk did not improve uniformly.** More trades and longer capital occupancy increased maximum drawdown in the funded wallet.
3. **The controller is too sensitive to the slippage assumption.** The current mark-to-liquidate calculation uses the same synthetic haircut as the execution scenario. This means the stress test changes both the assumed fill and the policy's decision path.
4. **A hard stop is not a guaranteed loss cap.** One-event exit delay and sharp reserve changes can produce realized losses well beyond the -8% trigger. The worst execution-grid adaptive trade at 100 bps was -29.91%.
5. **No 3:1 win/loss ratio has been demonstrated.** The adaptive funded-wallet variant was 7 wins and 8 losses in each stress scenario.

## Decision

Keep the per-coin controller as a research candidate, not a production strategy. Do not deploy or promote it.

The next experiment should decouple:
- entry fill slippage,
- the controller's expected liquidation mark,
- realized exit slippage.

Use a fixed expected liquidation-cost assumption to make the decision path stable, keep entry fill assumptions fixed, and vary realized exit execution from 0/100/200 bps. Then replay the funded wallet again. This will reveal whether the adaptive exit genuinely improves the strategy or merely exits sooner under a pessimistic mark haircut.

The next iteration should also log trigger-time mark, protective boundary, delayed-fill mark, gap loss, tier history, and time spent in each tier. Those fields are necessary to diagnose why the -8% protective trigger sometimes realizes much larger losses.

## Limitations

- This is Run13 development data, not an independent chronological holdout.
- Reserve states are reconstructed constant-product proxies, not official SDK quotes or signed historical fills.
- Synthetic slippage is a stress assumption, not measured historical slippage.
- Event-count delays are not measured transaction-inclusion latency.
- Cross-mint same-slot ordering remains ambiguous.
- Unresolved positions are retained at cost basis in wallet equity and are not marked to market.
- The experiment does not establish point-in-time market cap, USD volume, liquidity or full security evidence.


## Follow-up experiment: decoupled execution slippage

Date: 2026-12-31  
Workflow run: `53026817826`  
Result artifact: `18354528496`  
Workflow conclusion: success.

The previous experiment was confounded because the same slippage assumption affected both the controller's liquidation mark and the realised fill. This follow-up fixes **entry-fill slippage at 100 bps** and **controller decision-mark slippage at 100 bps**, then varies only realised exit-fill slippage at 0, 100 and 200 bps. Entry delay and exit delay remain one event each. The same Run13 paired evidence and 224 candidates are used.

### Execution-grid results

The controller decision path is invariant across the three exit-fill scenarios: all 152 accepted trade identities have identical trigger positions, trigger marks, exit reasons and fill positions. Only the realised exit proceeds and net returns change. This is the key isolation check.

| Realised exit slippage | Policy | Accepted | Resolved | W/L | Mean net % | Median net % | Worst trade | CVaR10 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 0 bps | Baseline | 55 | 52 | 33/19 | 8.76 | 5.31 | -38.24 | -23.20 |
| 0 bps | Adaptive | 152 | 149 | 86/63 | 10.66 | 4.12 | **-29.19** | **-18.67** |
| 100 bps | Baseline | 55 | 52 | 30/22 | 7.66 | 4.25 | -38.87 | -23.98 |
| 100 bps | Adaptive | 152 | 149 | 84/65 | 9.55 | 3.07 | **-29.91** | **-19.49** |
| 200 bps | Baseline | 55 | 52 | 30/22 | 6.56 | 3.19 | -39.49 | -24.76 |
| 200 bps | Adaptive | 152 | 149 | 83/66 | 8.43 | 2.02 | **-30.62** | **-20.31** |

The adaptive policy improves mean return and tail loss versus the baseline in all three execution cases. It does not improve the win/loss ratio: 1.37, 1.29 and 1.26 respectively, versus 1.74, 1.36 and 1.36 for baseline. The 3:1 target remains unmet by a wide margin. Adaptive capacity acceptance is much higher (152 versus 55), so the higher mean is not a result of testing fewer adaptive candidates.

### Funded-wallet results

| Realised exit slippage | Policy | Accepted | Closed | W/L | Realised PnL SOL | Ending cost-basis equity SOL | Max drawdown SOL | Worst trade | CVaR10 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 bps | Baseline | 10 | 9 | 6/3 | 0.010211 | 0.110146 | 0.004395 | -20.63% | -20.63% |
| 0 bps | Adaptive | 16 | 15 | 7/8 | **0.016025** | **0.115960** | 0.005937 | **-15.25%** | **-14.44%** |
| 100 bps | Baseline | 10 | 9 | 5/4 | 0.008717 | 0.108652 | 0.004678 | -21.43% | -21.43% |
| 100 bps | Adaptive | 16 | 15 | 7/8 | **0.013565** | **0.113500** | 0.006925 | **-16.10%** | **-15.31%** |
| 200 bps | Baseline | 10 | 9 | 5/4 | 0.007021 | 0.106956 | 0.005099 | -22.23% | -22.23% |
| 200 bps | Adaptive | 16 | 15 | 7/8 | **0.011158** | **0.111093** | 0.007925 | **-16.96%** | **-16.17%** |

Adaptive produces more realised PnL and better worst-trade/CVaR10 outcomes, but portfolio maximum drawdown is worse in all three cases. It also has 7 wins and 8 losses in every funded-wallet scenario (0.875:1). This remains an unacceptable hit rate for the stated 3:1 requirement.

### Trigger-to-fill gap diagnostics

The adaptive policy exits with the same trigger metadata in all scenarios. The difference between trigger-time net mark and realised net return (trigger mark minus realised return, in percentage points) is:

| Realised exit slippage | Mean gap | Median gap | Largest adverse gap |
|---:|---:|---:|---:|
| 0 bps | +0.29 pp | -0.64 pp | 31.53 pp |
| 100 bps | +1.40 pp | +0.32 pp | 32.88 pp |
| 200 bps | +2.52 pp | +1.65 pp | 34.23 pp |

A negative gap means the realised fill was better than the trigger mark. The large positive tail confirms that the one-event delay plus abrupt reserve movement can overwhelm the protective boundary. The -8% trigger is therefore not a reliable maximum-loss guarantee.

The 152 accepted adaptive replays had the following exit reasons: 132 protective/trailing, 12 weakness-time, 4 confirmed flow exhaustion, 1 absolute safety horizon, 2 no exit before archive end and 1 exit delay beyond observed chain. Exit tier at resolution was weak 100, moderate 45, strong 4, with three unresolved cases lacking a final exit tier. Hold duration after entry fill had median 7 events, 90th percentile 16 and maximum 41 (the maximum includes the exit-delay event).

### Updated decision

The decoupled test confirms that the adaptive decision path is stable and that its improved mean and tail outcomes are not caused by the stress slippage changing its decisions. This is a real improvement over the earlier confounded experiment.

However, it is still **not a deployable strategy**:
- The funded-wallet win/loss ratio is only 0.875:1, far below 3:1.
- Maximum portfolio drawdown is consistently worse than baseline.
- The worst realised losses remain around 15–17% in the funded wallet and around 29–31% in the execution grid.
- The replay still uses reconstructed constant-product reserve quotes and synthetic slippage, not historical signed fills.

Do not promote the adaptive controller as the complete strategy. Retain it as a candidate risk-management component. The next experiment should focus on the actual reason for poor funded-wallet performance: determine whether the added accepted trades are lower-quality entries, whether sizing/concurrency amplifies drawdown, and whether an independent entry-quality gate can improve W/L without simply suppressing all trades. Keep the exit controller fixed during that entry-quality experiment so attribution remains clean.
