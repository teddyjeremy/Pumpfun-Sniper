# Session-4 reserve-chain recovery and dynamic fixed-fee sizing audit — 2026-12-27

## Executive result

The repeated, bounded historical backfills have now recovered a continuous post-entry reserve chain for **all 73 session-4 matched entries**. The final archive contains 5,552 unique recovered Pump.fun TradeEvents. The post-entry gap audit reports zero entries without a continuous later-slot chain and zero entries without fee-complete later states.

This closes the data-continuity blocker for this 73-entry replay cohort. It does **not** establish a profitable strategy. With the recovered data, the cumulative session-risk replay resolves all 73 entries but produces 3 wins and 70 losses, mean net return -32.45%, and realized net PnL -$0.9469 under the illustrative $1 cumulative risk budget.

The recovered replay also exposed a sizing defect: as cumulative risk is depleted, the allocator can create dust-sized positions whose round-trip fixed network fee is many times the stake. A dynamic fixed-fee-share abstention floor was added as an optional research control and tested at 2%, 5%, and 10%. The 5% and 10% cases reduce losses and worst percentage outcomes by abstaining from small trades, but both remain net-negative. No setting is promoted as a trading rule.

## 1. Historical recovery and chain continuity

- Final recovery workflow: [run 52019208374](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52019208374), artifact session4-thirty-fourth-recovery-52019208374.
- 5,552 unique recovered TradeEvents across the bounded backfill sequence.
- Final merged event tape: 64,892 rows, including original observations and recovered rows/duplicates.
- Historical timestamps were not fabricated. Recovered events were accepted as chain links only where exact virtual-reserve transitions matched.
- No session-6 data was read.

| Post-entry continuity measure | Final result |
|---|---:|
| Matched session-4 entries audited | 73 |
| Entries with zero continuous post-entry chain | 0 |
| Entries with no later-slot state | 0 |
| Entries with no fee-complete later state | 0 |
| Minimum post-entry chain states | 2 |
| Median post-entry chain states | 45 |
| Maximum post-entry chain states | 899 |

The gap count fell from 28 in the twenty-first merged recovery to zero in the thirty-fourth. This was achieved by recovering exact Pump.fun TradeEvents, not by approximating reserve transitions or sorting by receipt time.

## 2. Outcomes after the data gap was closed

Replay assumptions: all-screen entry mode, event-specific fees, 100 bps adverse slippage per side, fixed 65,000-lamport network fee per side, constant-product reserve quote approximation, and adaptive-v3 dynamic exits. The cumulative session-risk simulation used a $1 total risk budget, 100% stress loss, and up to three concurrent positions.

### Cumulative session-risk replay

| Measure | Result |
|---|---:|
| Entries | 73 |
| Resolved | 73 |
| Unresolved | 0 |
| Wins / losses | 3 / 70 |
| Mean / median net return | -32.45% / -12.58% |
| 10th percentile | -41.35% |
| Worst resolved return | -873.94% |
| Realized net PnL | -$0.946922 |
| Realized loss | $1.004970 |
| Estimated peak mark-to-market drawdown | $0.961815 |
| Peak concurrent positions | 3 |
| Peak committed stake | $0.585154 |

Exit reasons: 63 hard-loss-cap exits, 6 adaptive protective stops, 3 adaptive trailing stops, and 1 entry-flow thesis invalidation.

The concurrent-risk-budget view is distinct: 47 resolved, 23 capacity abstentions, and 3 unresolved entries (all had later chain states but no exit trigger observed). Its resolved-only mean was -9.06%, median -7.98%, and 4 wins / 43 losses. Do not blend the two portfolio sizing modes.

## 3. Fixed network-fee burden

The replay charges 65,000 lamports per side, or 130,000 lamports round trip, regardless of stake. The cumulative allocator can shrink the stake toward zero as the session budget is consumed.

In the baseline cumulative-risk replay:
- Stake range: 14,929 to 5,747,126 lamports; median 1,942,094 lamports.
- Round-trip fixed-fee share of stake: 2.26% to 870.79%; median 6.69%.
- The worst trade used 14,929 lamports (about $0.000866 at the replay's $58/SOL assumption). The 130,000-lamport fixed round-trip fee alone was 870.8% of stake, explaining the -873.94% net return. This is a fee-denominator/position-size failure, not evidence of a market move that lost nine times the capital.

A cost-aware floor is computed dynamically from the actual fixed network fee:

\[
\text{minimum stake lamports}
=
\left\lceil
\frac{2 \times \text{network fee lamports} \times 100}
{\text{maximum fixed-fee share percent}}
\right\rceil
\]

At 65,000 lamports per side:
- 10% maximum fee share requires at least 1,300,000 lamports (about $0.0754).
- 5% requires at least 2,600,000 lamports (about $0.1508).
- 2% requires at least 6,500,000 lamports (about $0.377), greater than the initial per-slot stake available under this $1 / three-position budget, so all 73 candidate entries are rejected.

## 4. Fixed-fee floor sensitivity

The same recovered reserve chains and same adaptive-v3/session-risk assumptions were replayed. The fee-share limit is a cost-feasibility control, not a market signal.

| Maximum round-trip fixed-fee share | Resolved | Abstained by fee floor | Mean net return | Median net return | Worst return | Realized net PnL | Estimated max drawdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| No floor | 73 | 0 | -32.45% | -12.58% | -873.94% | -$0.946922 | $0.961815 |
| 10% | 49 | 24 | -9.10% | -9.77% | -17.53% | -$0.718982 | $0.733864 |
| 5% | 29 | 44 | -8.30% | -8.96% | -17.53% | -$0.505491 | $0.520373 |
| 2% | 0 | 73 (pre-entry sizing rejection) | n/a | n/a | n/a | $0 | $0 |

All 49 entries under the 10% floor and all 29 entries under the 5% floor resolved; neither setting left unresolved positions. Both still lost money. The reduction in total loss partly reflects much lower participation and exposure; it is not proof that the retained subset has positive expectancy. The 2% setting is infeasible under the current budget and maximum stake.

Sensitivity artifact: [run 52020006861](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52020006861), artifact session4-fixed-fee-floor-sensitivity-v3-52020006861.

## 5. Cross-session check on archived session 5

The same unmodified 10%, 5%, and 2% fee-share settings were then applied to the archived session-5 raw TradeEvents with the same $1 cumulative risk budget, event fees, 100 bps slippage per side, 65,000-lamport network fee per side, and adaptive-v3 exits. No threshold was retuned between sessions.

| Maximum round-trip fixed-fee share | Resolved | Unresolved | Fee-floor abstentions | Mean net return | Median net return | Worst return | Realized net PnL |
|---|---:|---:|---:|---:|---:|---:|---:|
| No floor | 53 | 1 | 0 | -10.46% | -10.94% | -34.74% | -$0.498614 |
| 10% | 37 | 1 | 16 | -6.82% | -8.72% | -25.68% | -$0.364115 |
| 5% | 25 | 1 | 28 | -3.57% | -6.16% | -23.94% | -$0.205043 |
| 2% | 0 | 0 | 54 pre-entry sizing rejections | n/a | n/a | n/a | $0 |

The unresolved session-5 position remains unresolved and is not counted as a win or loss. Both 5% and 10% again reduce absolute losses by abstaining from small positions, but the retained cohorts remain negative. The 2% floor again rejects every entry because its minimum stake exceeds the available initial per-slot budget.

Session-5 sensitivity artifact: [run 52020387047](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52020387047), artifact session5-fixed-fee-floor-sensitivity-52020387047.

This is a useful cross-session consistency check, but session 5 has already been used in earlier research and is not a pristine holdout. The result is not proof of positive edge or an approved threshold. Session 6 remains sealed.

## 6. Code and decision

- analysis/dynamic-exit-replay.py now supports optional --max-fixed-fee-share-pct. The default is None, preserving existing replay behavior.
- When enabled, the replay abstains if the actual dynamically sized stake would make round-trip fixed network fees exceed the configured share. The session-risk path applies the floor after cumulative risk allocation, not just at initial sizing.
- tests/test_fixed_fee_floor.py covers fee-floor arithmetic and invalid inputs.
- The per-policy summary reports fee-floor abstentions separately; the common coverage counter is not multiplied by the number of exit policies.

**Decision:** keep the floor as a research-only operational guard, not an approved strategy parameter. The 5% and 10% sensitivities still have negative PnL in both sessions 4 and 5. Session 5 is not an untouched holdout. Before any use, apply a frozen fee-share setting to a separate untouched session and include priority fees, ATA/rent, instruction-specific costs, actual execution, and wallet-level capital constraints. Session 6 remains sealed.

No live signing or real-money execution is enabled.
