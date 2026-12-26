# Exit-gap and position-risk audit — 2026-12-26

## Purpose

The adaptive trailing-stop experiment showed that a stop trigger does not guarantee the loss boundary will be respected. This audit separates:
1. loss already present when the trigger becomes observable;
2. additional deterioration between trigger state and next eligible successor fill;
3. dollar loss scaling with position size;
4. open/unresolved exposure.

Data are the session-4 and session-5 exact-reserve-chain replay artifacts from the adaptive trailing v2 experiment. All headline comparisons below use 100 bps adverse slippage per side, event-specific protocol + creator fees, USD 58/SOL conversion and the same frozen entry cohorts.

## Trigger-to-successor gap

The gap is `exit_net_pct - trigger_net_pct`. Negative means the next eligible fill was worse than the executable quote at the trigger state.

| Session | Policy | Resolved exits | Median gap | P10 gap | Worst gap |
|---|---|---:|---:|---:|---:|
| 4 | Fixed +8/-5 | 15 | +0.02 pp | -0.51 pp | -2.65 pp |
| 4 | Adaptive trailing v2 | 5 | +2.54 pp | +0.18 pp | +0.18 pp |
| 5 | Fixed +8/-5 | 52 | +0.02 pp | -4.89 pp | -6.80 pp |
| 5 | Adaptive trailing v2 | 50 | -1.15 pp | -5.61 pp | -10.19 pp |

Adaptive trailing v2 session 5:
- 32 hard-cap exits: mean trigger-to-fill gap -0.32 percentage points.
- 18 adaptive-trailing exits: mean gap -2.24 percentage points.
- Worst trigger-to-fill gap: -10.19 percentage points.

**Critical distinction:** the worst adaptive-v2 resolved loss (-52.58%) was not caused by a large trigger-to-fill gap. The stop first became observable at approximately **-52.56%** net on that trade, after the reserve state had already collapsed; the successor fill was approximately -52.58%. The hard cap was breached before the decision point. This is a pre-trigger event/state gap, not a failure of the successor-fill calculation.

This means a more sophisticated trailing percentage cannot guarantee an -8% loss boundary when the market jumps from a modest drawdown to a catastrophic state between observable reserve transitions.

## Position-size sensitivity

Session 5, adaptive trailing v2, 100 bps per side:

| Fixed stake | Resolved / 54 | Mean resolved net | Worst resolved net | Worst resolved loss in USD |
|---:|---:|---:|---:|---:|
| $0.25 | 50 | -8.45% | -54.82% | -$0.137 |
| $0.50 | 50 | -7.70% | -53.32% | -$0.267 |
| $1.00 | 50 | -7.39% | -52.58% | -$0.526 |
| $2.00 | 50 | -6.67% | -52.23% | -$1.045 |
| $5.00 | 50 | -6.69% | -52.10% | -$2.605 |

Smaller stake reduces absolute dollars lost, but does not remove the percentage collapse. The smallest stake also suffers more proportionally from fixed network costs. Do not infer that $0.25 is a good stake: its resolved mean remains negative and four paths remain unresolved.

## Entry depth-cap sensitivity

Session 5, adaptive trailing v2, maximum stake $5:

| Maximum estimated immediate sell impact | Median actual stake | Worst resolved loss in USD |
|---:|---:|---:|
| 5 bps | $1.155 | -$0.665 |
| 10 bps | $2.313 | -$1.326 |
| 20 bps | $4.634 | -$2.605 |
| 50 bps | $5.000 | -$2.605 |

The entry-time depth cap scales exposure down but does not prevent a later collapse in the token reserve. Entry liquidity is not a guarantee of future exit liquidity.

## Portfolio exposure and unresolved risk

At $1 fixed stake and 100 bps:
- Session 4 adaptive v2: 5 resolved, 68 unresolved; terminal unresolved stake approximately $68. The majority of these entries have no post-entry chain state, so this is principally a historical coverage limitation, not a valid current mark.
- Session 5 adaptive v2: 50 resolved, 4 unresolved; peak concurrent positions 6, peak committed stake approximately $6, terminal unresolved stake approximately $4.
- Session 5 legacy pure trailing: 27 unresolved positions remained; their median last observed mark was approximately -30.27%. This explains why its positive resolved-only mean (+7.06%) is not a usable strategy result.

Unresolved stake is not assumed to be flat or liquidated. Portfolio drawdown estimates based on stale last marks remain diagnostics, not executable equity.

## Conclusions

1. A dynamic trailing stop is useful as a decision boundary, but it cannot cap losses across unobserved jumps.
2. Trailing-stop formulas alone are not enough. Position size must be based on a conservative loss-at-next-state / gap-risk budget, not only entry-time impact.
3. Depth caps at entry do not protect against later reserve collapse.
4. The legacy trailing policy's positive resolved mean is selection-biased by unresolved positions.
5. Neither adaptive v1 nor v2 is promoted. No live execution is enabled.

## Next implementation

- Estimate loss-at-next-observed-state distributions by token reserve regime, volatility, trade concentration and entry size.
- Add a pre-entry risk budget that caps dollar exposure using conservative tail loss, with a separate portfolio-wide concurrent exposure cap.
- Add a kill/abstain condition when reserve continuity, fee data or sell quote reliability is inadequate.
- Preserve hard safety vetoes and staged decisions; unknown liquidity is not treated as healthy liquidity.
- Do not tune trailing percentages further on sessions 4/5. Freeze any candidate before the untouched sixth-session confirmation.

## Reproduction

- Analysis: `analysis/exit_gap_risk_audit.py`
- Tests: `tests/test_exit_gap_risk_audit.py`
- Session-4 artifact: [17920611705](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51969983424)
- Session-5 artifact: [17920286951](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51969983413)
- Validation: [51970385607](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51970385607)


### Session-4 targeted historical TradeEvent recovery

- [Targeted backfill results](research/SESSION4_TARGETED_HISTORICAL_TRADEEVENT_BACKFILL_2026-12-26.md) records the first recovery of an actually opened unresolved portfolio position.
- The earliest open position (`D6f...`, slot 485720427) was expanded from 2 to 32 continuous post-entry reserve states using 17 new unique historical TradeEvents; 16 duplicates were enriched.
- The replay then resolved it via the hard-loss path at about -69.44% net on the risk-budget stake (approximately -$0.231 on a $0.333 stake). The -8% nominal stop was already deeply breached when observable.
- The portfolio cap released the slot only after this successor-state exit, then admitted one new candidate; 3 positions remain unresolved and 69 candidates abstained.
- A separate broad-gap technical pilot recovered 728 new events for a mint outside the three admitted portfolio positions; it is not a strategy result.
- The first broad pilot exceeded its 120-credit soft cap (129 charged); the credit guard was fixed to reserve up to 20 credits before each request. The targeted portfolio pilot used 14 credits under the hard cap.
- A second bounded workflow is recovering the next unresolved portfolio position. No rule promotion and no live trading.
