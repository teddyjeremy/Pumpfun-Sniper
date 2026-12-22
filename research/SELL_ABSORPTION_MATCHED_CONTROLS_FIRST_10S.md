# Sell absorption: matched controls and price-hold check — first 10 seconds

Date: 2026-12-22  
Status: exploratory replication and matched event study; no active strategy rule.

## Question

Does a sell followed by at least two independent external buyers and positive net SOL flow create a more durable price floor than a similar sell with no follow-up buyers? The comparison is restricted to the first 10 seconds after launch.

This test separates:
1. the immediate reserve-implied price impact of the sell;
2. whether the price remains above the post-sell price after the 500ms flow window;
3. price movement after the flow window, rather than counting the same-window rebound as predictive evidence.

## Data and reproducibility note

Used the existing replay artifact `17475553911`; no new collection. The independent rerun used `price_movement_profile.json`, retaining normal-mode (`mayhem_mode=false`), non-creator (`is_creator_trade=false`) trades within 0–10,000ms. The first qualifying sell per mint had sell pressure ≥1% of reconstructed pre-sell virtual SOL depth and reserve-implied immediate curve-price impact ≤−1%.

**Important count discrepancy:** the earlier `SELL_ABSORPTION_RECOVERY_SEQUENCE_FIRST_10S.md` report records 153 qualifying mints, 149 with both later marks, and flow-group counts 38 / 51 / 77 / 21. This independent rerun from the same named artifact's `price_movement_profile.json` produces 170 qualifying first sells, 148 with both later marks, and group counts 42 / 53 / 77 / 18. The cohort is therefore not an exact reproduction of the earlier report. Do not combine these counts or treat this as a correction until the earlier extraction is reconciled. This report preserves the independent extraction and makes the difference explicit.

The price-hold and matching results below use the 148-mint independently reconstructed cohort. Price marks are the first observed trade at or after the requested offset, not exact-time quotes. All timing is local confirmed-notification receipt time, not chain execution time.

## Independent cohort results

| First-500ms flow group | Mints | Median sell impact | Price stayed above post-sell mark through +500 to +1,000ms | +500 to +1,000ms median return | Positive later moves |
|---|---:|---:|---:|---:|---:|
| 2+ buyers and positive net SOL | 42 | −8.81% | 29/42 (69.0%) | 0.00% | 11/42 (26.2%) |
| Any buyers and positive net SOL | 53 | −7.51% | 35/53 (66.0%) | 0.00% | 13/53 (24.5%) |
| No follow-up buyers | 77 | −5.30% | 13/77 (16.9%) | 0.00% | 17/77 (22.1%) |
| Buyers, non-positive net SOL | 18 | −10.19% | 0/18 | 0.00% | 7/18 (38.9%) |

The multi-buyer group is much more likely to hold above the post-sell price mark during the later observation interval. However, it also had larger sell shocks (median −8.81% versus −5.30% in the no-buyer group). The raw group comparison is confounded.

The immediate post-sell rebound is not the key result: the multi-buyer group had median +5.92% from the post-sell mark to the first mark at/after +500ms, but that move overlaps the flow-confirmation period. From the +500ms mark to the +1,000ms mark, its median was 0.00%, with only 11/42 positive. The median therefore does not show persistent continuation.

## Matched comparison: multi-buyer positive flow versus no follow-up buyers

A greedy one-to-one match was made between the 42 multi-buyer positive-net cases and the 77 no-buyer controls. Match constraints:
- launch age at sell within ±500ms;
- reserve-implied sell impact within 3 percentage points;
- reconstructed pre-sell virtual SOL depth within ±20%;
- each control used once.

This produced 26 pairs. Median matched differences were 135.5ms in launch age, 0.89 percentage points in sell impact, and 4.45% in reserve depth.

| Forward interval | Pairs with both marks | Multi-buyer mean / median | No-buyer mean / median | Paired difference mean / median | Pairs favouring multi-buyer |
|---|---:|---:|---:|---:|---:|
| +500ms to +1,000ms | 26 | −0.28% / 0.00% | +2.70% / 0.00% | −2.98pp / +0.37pp | 13/26 |
| +1,000ms to +2,000ms | 25 | −2.39% / −1.87% | +4.45% / 0.00% | −6.84pp / 0.00pp | 12/25 |
| +1,000ms to +3,000ms | 24 | +1.56% / −0.70% | +2.02% / −5.98% | −0.47pp / +4.81pp | 14/24 |
| +1,000ms to +5,000ms | 20 | −3.41% / −3.47% | +4.17% / −8.65% | −7.58pp / +2.24pp | 11/20 |

The mean/median disagreement is substantial. A few large moves move the means; the median paired difference and pair-win count do not show a consistent multi-buyer advantage. The +5s horizon has only 20 pairs, and every horizon is subject to sparse event marks.

### Price-hold comparison

Using the first observed mark at/after +500ms through the first mark at/after +1,000ms, the minimum observed price remained above the post-sell spot-price mark in:
- multi-buyer positive-net side: 16/26 matched pairs;
- no-buyer control side: 5/26.

There were 14 pairs where only the multi-buyer side held above the post-sell mark, versus 3 where only the control did. This is a notable descriptive association with short-term floor-holding, but it did not translate into a consistent later return advantage.

### Match sensitivity

| Match limits (age / impact / depth) | Pairs | Price-hold: multi-buyer / control | Median paired return difference +500→+1,000ms | +1,000→+2,000ms | +1,000→+3,000ms | +1,000→+5,000ms |
|---|---:|---:|---:|---:|---:|---:|
| ±250ms / 1.5pp / 10% | 18 | 10 / 4 | −1.09pp | −0.90pp | +0.95pp | −4.43pp |
| ±500ms / 3pp / 20% | 26 | 16 / 5 | +0.37pp | 0.00pp | +4.81pp | +2.24pp |
| ±750ms / 5pp / 25% | 31 | 20 / 5 | 0.00pp | +0.25pp | +3.66pp | +0.42pp |
| ±1,000ms / 5pp / 30% | 32 | 21 / 5 | +0.17pp | +0.51pp | +4.30pp | +0.74pp |

The price-hold difference survives these matching sensitivities, but the forward-return results do not become consistently positive. Wider matching also weakens comparability. These are post-hoc robustness checks on one session, not independent validation.

## Interpretation

1. Multiple independent buyers with positive net SOL flow are associated with a higher chance that the observed price does not revisit the immediate post-sell price during the next observed interval.
2. That association is not equivalent to a profitable entry. Once the flow window ends, subsequent returns are mostly flat-to-negative by the median and highly sensitive to outliers.
3. Matching on launch age, sell impact and reserve depth reduces obvious shock-size confounding, but only 26 pairs remain and no stable forward-return advantage appears.
4. The best-supported use of this feature is descriptive: it may help identify whether a sell shock is being temporarily defended. It is not a buy trigger and should not be promoted to an active filter.
5. A causal $1 simulation would need a clearly defined entry after the hold confirmation, a fixed latency delay, realistic curve execution, fees, priority fees, failed transactions and sellability. The present event study does not supply those.

## Decision

**Do not activate a sell-absorption entry rule.** Keep multi-buyer positive flow plus short-term price-hold as a research feature only. First reconcile the 153/149 cohort in the earlier report with this 170/148 independent extraction. Until that mismatch is explained, avoid treating the two reports as a single continuous statistical series.

The dataset remains one collection session, with provisional receipt-time ordering, sparse price marks and correlated market conditions. No strategy profitability is established.
