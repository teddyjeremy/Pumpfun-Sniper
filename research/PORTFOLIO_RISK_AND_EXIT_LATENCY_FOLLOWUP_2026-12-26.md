# Portfolio risk-budget and exit-latency follow-up — 2026-12-26

## Scope

This follow-up uses the latest recovered session-4 tape and archived session-5 tape. It evaluates the integrated adaptive exit policy `adaptive_combined_v3`, event-specific protocol + creator fees, 100 bps adverse slippage per side, $1,000 illustrative equity, three concurrent slots, and 100% stake-loss stress sizing. USD conversion is fixed at $58/SOL. These are offline paper replays, not live execution.

## Cumulative session-risk budget

The cumulative mode reserves risk for open positions and subtracts realized losses before sizing later entries. Profits do not replenish the budget. At the 0.1% equity budget ($1), the latest audit reports:

| Session | Resolved | Unresolved | Abstained | Mean resolved net | Worst resolved | Realized net PnL | Realized loss + terminal reserve |
|---|---:|---:|---:|---:|---:|---:|---:|
| Session 4 (recovered) | 37 | 3 | 33 | -8.94% | -17.53% | -$0.607 | $0.901 / $1.00 |
| Session 5 | 53 | 1 | 0 | -10.46% | -34.74% | -$0.499 | $0.920 / $1.00 |

The cumulative budget stayed below its nominal $1 stress budget in both audit inputs, while retaining open-position reserves. This is a risk-allocation result, not evidence of profitable entries. Mean resolved returns remain negative, and unresolved positions remain open rather than being marked flat.

For comparison, the concurrent-only budget reuses its full allocation after positions close. In the same session-4 risk grid, the 0.1% concurrent configuration had 35 resolved, 3 unresolved and 35 abstentions; realized losses plus terminal reserve were $2.278 against a $1 budget (2.28x). It therefore does not cap cumulative session loss.

## Exit-delay sensitivity: a result requiring replication

The recovered session-4 cumulative-risk replay was repeated with 0, 1, 2 and 3 additional eligible reserve-chain states between observing an exit trigger and executing the simulated exit. The same entry boundary and policy were retained.

| Additional exit states | Resolved | Unresolved | Abstained | Mean resolved net | Realized net PnL |
|---:|---:|---:|---:|---:|---:|
| 0 | 37 | 3 | 33 | -8.94% | -$0.607 |
| 1 | 36 | 3 | 34 | -8.76% | -$0.569 |
| 2 | 34 | 3 | 36 | +4.00% | +$0.877 |
| 3 | 32 | 3 | 38 | +3.43% | +$0.867 |

This is a striking one-session sensitivity, not a recommendation to delay exits. The result changes because later chain states can be better or worse; delaying also changes which trades resolve and which opportunities are abstained due to portfolio occupancy. It is vulnerable to small-sample selection and cannot be promoted without the same predeclared test on session 5 and a genuinely later untouched session. It must not be confused with entry latency.

## Creator concentration / distribution diagnostic

A separate session-5 audit used the immutable declared creator argument from the create instruction, not mutable `TradeEvent.creator`, and compared creator net buy as a share of the entry virtual quote reserve.

At a 10% concentration threshold under default sizing:
- High-concentration cohort: 20 entries, 18 resolved, mean -8.44%, median -4.21%, worst -52.58%.
- Lower-concentration cohort: 34 entries, 32 resolved, mean -1.44%, median -6.18%, worst -20.49%.

Both groups lost on average; the high-concentration cohort was worse on this session. But this is a single-session descriptive split, and the measured creator flow is SOL flow rather than verified token ownership/supply. Future creator sells are outcomes, not entry-time features. This does not justify a creator-concentration veto or threshold.

## Decisions

1. Keep cumulative session-risk budgeting as the stronger risk-control candidate; do not use concurrent-only budgeting as a session-loss cap.
2. Keep 100% stake-loss stress as a conservative allocation assumption, while explicitly acknowledging that gaps, fees and unmodeled costs can still exceed it.
3. Do not promote adaptive trailing/protective stops, creator-concentration filters, or delayed exits as profitable rules.
4. Replicate the 0–3-state exit-delay sensitivity on session 5 with identical definitions, then freeze the hypothesis before a later independent session.
5. Keep session 6 untouched. No live signing or real-money trading.

## Reproduction and validation

- Risk-budget audit: [run 51985567609](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51985567609), artifact 17925974208.
- Recovered session-4 exit-delay replay: [run 51985562824](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51985562824), artifact 17926711826.
- Declared-creator concentration audit: [run 51985665872](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51985665872), artifact 17926902030.
- All three analysis jobs completed successfully. The risk audit uses the exact committed replay outputs; creator cohort comparisons remain exploratory.
