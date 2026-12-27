# Session-4 dynamic-exit trigger and fixed-fee attribution audit — 2026-12-27

## Executive result

The recovered session-4 replay does **not** primarily show that adaptive stop logic is too slow. It shows that the stop is being evaluated on a net-return denominator heavily distorted by fixed network fees when the cumulative risk allocator has reduced the stake.

For the adaptive-combined-v3 cumulative session-risk replay (73 matched entries; 100 bps modeled slippage per side; 65,000 lamports fixed network fee per side):

- 63/73 exits were labelled `hard_loss_cap`.
- Mean net exit return was -32.45%; median -12.58%.
- The round-trip fixed network fee share averaged 28.03% of stake (median 6.69%; p90 36.36%; maximum 870.79%).
- Adding back **only** the modeled 130,000-lamport round-trip network fee gives mean return -4.42% and median -4.32%. These adjusted returns still include modeled curve/protocol fees and slippage; they are not pure price returns.
- Across all trades, fixed-fee share and net return have Pearson correlation -0.999. This near-perfect relationship is a mechanical denominator effect, not evidence of a market predictor.
- Mean trigger-to-fill gap was +0.087 percentage points; median +0.049 points; p90 +2.74 points. This is material for some trades, but far smaller than the fee distortion in the extreme outcomes.

The previous -873.94% worst outcome is therefore not a nine-times capital market loss. The position stake was only 14,929 lamports while the modeled round-trip network fee was 130,000 lamports (870.79% of stake). After adding back that fixed fee, its exit return was -3.16% under the replay's other modeled costs.

## 1. Why 63 exits are called hard-loss-cap exits

The policy checks the hard loss cap against net return after subtracting the fixed round-trip network fee. Because the allocator's stake shrinks as the cumulative session budget is consumed, the same fixed fee represents a different percentage of each position.

Among the 63 hard-loss-cap exits:
- Mean net exit return: -37.20%.
- Mean exit return after adding back only the fixed network fee: -5.20%.
- Median fixed network-fee share: 8.01%.

The stop reason is therefore not equivalent to a uniform underlying token-price drawdown of 8%. The net threshold is fee-sensitive. It can fire when the underlying modeled trade, before fixed network fee, has lost materially less; for very small stakes the fee itself can dominate the return.

This does not mean the trades were profitable. The fee-adjusted-back mean for the hard-cap group remains negative, and the overall cohort remains negative.

## 2. Trigger-to-fill execution gap

The policy triggers on an observed event and fills at the next eligible exact-reserve-chain successor. The distribution across all 73 adaptive-v3 trades:

| Measure | Trigger-to-fill gap |
|---|---:|
| Mean | +0.087 pp |
| Median | +0.049 pp |
| p90 | +3.82 pp |
| Minimum | -14.97 pp |
| Maximum | +9.29 pp |

Positive values mean the successor fill was worse than the trigger mark; negative values mean the fill improved. The broad tails show that a trigger is not a guaranteed executable stop. However, the mean and median are small relative to the fee-share distortion. Do not attempt to solve the -873.94% outlier by merely tightening the trailing formula.

## 3. Other exit types

| Exit reason | Count | Mean net exit | Mean after adding back fixed network fee |
|---|---:|---:|---:|
| Hard loss cap | 63 | -37.20% | -5.20% |
| Adaptive protective stop v3 | 6 | -6.97% | -4.33% |
| Adaptive trailing stop v3 | 3 | +7.58% | +11.52% |
| Entry-flow thesis invalidated v3 | 1 | -6.40% | -4.09% |

The trailing winners are only three observations. They do not establish a trailing-stop edge. The protective-stop group is six observations. No threshold or policy is promoted.



## 4. What was present at the trigger

The replay stores the last-five-external-event flow state and position-specific precise reserve-impact ratio at each adaptive trigger. This helps separate a price-loss trigger from evidence of an active sell wave. Counts below are descriptive, not causal; creator identity mismatches can contaminate external-flow classification, and reserve impact is a constant-product approximation.

| Session / exit reason | Count | Negative last-five-event net flow | At least 2 external sells | Median precise exit-impact ratio vs entry |
|---|---:|---:|---:|---:|
| Session 4 hard-loss cap | 63 | 25 | 2 | 0.28 |
| Session 4 adaptive protective | 6 | 6 | 6 | 0.88 |
| Session 4 adaptive trailing | 3 | 2 | 3 | 0.82 |
| Session 5 hard-loss cap | 35 | 12 | 2 | 0.23 |
| Session 5 adaptive protective | 5 | 2 | 3 | 0.37 |
| Session 5 adaptive trailing | 9 | 3 | 6 | 0.99 |
| Session 5 flow-thesis invalidation | 4 | 4 | 4 | 0.97 |

The hard-loss-cap exits in both sessions were rarely accompanied by two or more external sells in the last-five-event window. Their median position-specific exit-impact ratio was below entry (0.28 in session 4; 0.23 in session 5), so the model does not show a broad deterioration in immediate liquidation impact for these exits. By contrast, the small protective-stop and flow-thesis groups more often coincide with negative flow and multiple sells. This supports keeping flow/thesis invalidation distinct from the hard price-loss boundary; it does **not** prove that the flow condition predicts profitable exits.

## 5. Archived session-5 cross-check

The same attribution was run on the archived session-5 adaptive-combined-v3 cumulative-risk replay, using the same 65,000-lamport-per-side fixed network fee. This is a cross-session consistency check, not a pristine holdout: session 5 has already been used in earlier research.

- 54 entries: 53 resolved and 1 unresolved. The unresolved position remains unclassified.
- Exit reasons among the 53 resolved trades: 35 hard-loss-cap, 5 adaptive protective, 9 adaptive trailing, and 4 entry-flow thesis invalidation.
- Mean net exit return: -10.46%; median -10.94%.
- Adding back only the fixed network fee gives mean -2.32%; median -4.07%. This still includes modeled curve/protocol fees and slippage and remains negative.
- Fixed network-fee share across all 54 entries: mean 8.07%, median 6.15%, p90 16.48%, maximum 30.54%.
- Trigger-to-fill gap among resolved exits: mean -1.41 pp, median -0.85 pp, p90 +3.08 pp. A negative average indicates the next eligible successor often improved relative to the trigger mark in this session; it is not a guarantee of execution quality.
- Fee-share/net-return Pearson correlation across the 53 resolved pairs: -0.628, weaker than session 4's -0.999. The session-4 extreme relationship is therefore partly driven by the very small late-session stakes and should not be generalized as a universal correlation.

The cross-session conclusion is narrow: fixed network fees materially distort percentage returns in both sessions, but removing only that fixed fee does not turn either cohort profitable. Keep fee feasibility separate from market/exit signals.

## 6. Decision and next experiments

1. Keep fixed-fee share as a separate **position feasibility / sizing constraint**, not as a market signal and not as a stop-loss substitute.
2. Do not compare stop policies solely on net percentage returns when stake sizes differ; report dollar PnL, fee dollars, fee share, modeled reserve-price return, and trigger-to-fill gap separately.
3. A future dynamic risk allocator must not silently shrink stake below the cost-feasible minimum. If the risk budget cannot support that minimum, abstain rather than enter dust positions.
4. Re-evaluate entry selection and participant/flow context on fee-feasible entries; the fee floor did not create positive expectancy in either session 4 or 5.
5. Next exit research should stratify trigger-to-fill gaps by reserve depth deterioration and sell-flow state, then compare alternative successor latency only where exact chain states exist. Do not tune against session 6; it remains sealed.

No live signing or real-money execution is enabled.
