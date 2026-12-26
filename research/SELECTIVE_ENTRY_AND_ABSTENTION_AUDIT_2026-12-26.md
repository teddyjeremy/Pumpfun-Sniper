# Selective entry and abstention audit — 2026-12-26

## Decision

The bot must be allowed to reject launches and remain inactive when evidence is weak. Passing a filter is not a promise of success, and a candidate is not automatically a buy. The correct objective is not 100% accuracy or maximum trade count. It is positive, robust net expectancy at tolerable tail risk, with explicit opportunity cost and unresolved exposure.

This audit evaluates the existing five binary first-two-second checks without changing their thresholds. It is a diagnostic of the current screen, not a parameter search.

## Method

- Sessions: December 25 (session 4) and December 26 (session 5).
- Features: first-two-second successful TradeEvents, using the same row eligibility and external-participant definition as the strict reserve-chain replay.
- Existing checks:
  1. At least two distinct external buyers.
  2. Net external buy flow at least 2% of the initial 30 SOL virtual reserve.
  3. External sell flow no more than 2% of initial virtual SOL reserve.
  4. Largest buyer no more than 90% of external buy volume.
  5. Last 500 ms of the screen window has net buy flow at least 0.5% of initial virtual SOL reserve.
- Outcome: fixed +8% / -5% exit baseline from the all-mint exact-linear-chain replay, event-specific protocol + creator fee, 100 bps adverse slippage per side, $1 nominal stake. Only next executable reserve-chain states count. Unresolved entries remain unresolved.
- The screen is evaluated against the replay's actual matched entries. A selected mint without a matched entry is not counted as a trade.

## Selectivity and outcomes

| Screen requirement | Session 4 selected / entries | Session 5 selected / entries |
|---|---:|---:|
| Any first-two-second observation (no filter) | 246 / 73 | 112 / 54 |
| All 5 checks | 1 / 1 | 3 / 3 |
| At least 4 of 5 | 23 / 10 | 32 / 25 |
| At least 3 of 5 | 73 / 53 | 66 / 47 |

Across both sessions:

| Cohort | Matched entries | Resolved | Unresolved | Positive / negative resolved | Realized paper PnL |
|---|---:|---:|---:|---:|---:|
| No filter | 127 | 67 | 60 | 16 / 51 | -$2.21 |
| All 5 checks | 4 | 2 | 2 | 1 / 1 | +$0.03 |
| At least 4 of 5 | 35 | 25 | 10 | 6 / 19 | -$1.02 |
| At least 3 of 5 | 100 | 56 | 44 | 13 / 43 | -$1.94 |

The 5-of-5 result is not evidence of a usable edge: only two trades resolved, one positive and one negative, and two remained unresolved. The 4-of-5 and 3-of-5 groups still lost money on the resolved paper outcomes. The stricter checks did reduce the number of selected launches, but selectivity alone did not establish profitability.

Session dependence is pronounced. Session 4 had no positive resolved trades in the no-filter baseline; session 5 had 16 positive and 36 negative resolved outcomes. The selected groups inherit this regime dependence.

## What this means for dynamic rules

Do not turn the current five checks into a mandatory all-or-nothing gate. They are candidate evidence inputs, not a validated rule set. The bot should make a staged decision:

1. **Hard safety vetoes:** unsupported quote asset, invalid reserve state, insufficient executable depth, impossible fee/quote, stale or contradictory inputs, excessive impact, or risk budget already exhausted. These can force abstention.
2. **Setup assessment:** continuous market/curve, buy/sell flow, launch-age, liquidity, volatility, participant and creator evidence. A weak or mixed score means wait/observe, not forced entry.
3. **Entry confirmation:** a candidate becomes eligible only when the setup is still valid at the actual decision/quote point. A screen pass alone is not an order.
4. **Adaptive sizing:** size from executable depth, estimated net edge, uncertainty and portfolio exposure. Weak but acceptable evidence may justify a smaller position; strong evidence is not allowed to exceed hard risk limits.
5. **Dynamic management:** re-evaluate the thesis as flow, reserves, participant distribution, volatility and executable liquidation depth change. Reduce, exit, trail profits or invalidate the thesis when evidence changes. Never widen a stop merely to avoid realizing a loss.
6. **Abstention and re-entry:** no trade is a valid action. A rejected launch can be reconsidered if new information creates a fresh setup; do not chase a move simply because it was previously skipped.

## Evaluation scorecard required from now on

Every candidate filter/policy comparison must report:
- number of launches observed, selected, entry-eligible, actually entered and rejected at each stage;
- rejection reason and data coverage, including unknown wallet/creator coverage;
- resolved and unresolved positions separately, with unresolved capital and last-mark age;
- net executable PnL after all modelled fees, slippage, network costs and delay;
- win/loss distribution, payoff ratio, expectancy, drawdown and tail loss;
- good opportunities missed by the filter, and bad opportunities it avoided;
- performance by session/regime and cold-start status;
- sensitivity to costs and uncertainty intervals.

Do not rank filters by resolved-only win rate. Do not count an unresolved path as a flat position or a successful abstention without evaluating the opportunity cost. Do not tune on the sixth untouched session.

## Limitations

- Only sessions 4 and 5 are included; these are not independent holdout confirmation.
- The exit baseline is a research replay, not live execution. Constant-product quoting, priority fees, all transaction costs, inclusion delay and actual submission failures are not fully represented.
- Reserve-chain coverage is incomplete, particularly in session 4. The large unresolved count makes the no-filter and selective-cohort realized PnL incomplete.
- The five checks were designed earlier and are not optimized here. Their thresholds remain unvalidated.
- The result does not establish that the five features have no value; it establishes that the current binary combinations have not demonstrated a robust edge in these two sessions.

## Reproducibility

- Script: `analysis/selection-abstention-audit.py`
- Tests: `tests/test_selection_abstention_audit.py`
- Source raw sessions: collection runs [51750382583](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51750382583) and [51939600353](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51939600353).
- Dynamic replay artifacts: session 4 artifact [17912679945](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51952482486/artifacts/17912679945); session 5 artifact [17913319900](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51952482460/artifacts/17913319900).
- No new Helius collection calls were made.
