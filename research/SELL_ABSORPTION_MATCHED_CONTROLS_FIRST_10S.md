# Sell absorption: matched controls and price-hold check — first 10 seconds

Date: 2026-12-22  
Status: exploratory replication and matched event study; no active strategy rule.

## Question

Does a sell followed by at least two independent external buyers and positive net SOL flow create a more durable price floor than a similar sell with no follow-up buyers? The comparison is restricted to the first 10 seconds after launch.

This test separates:
1. the immediate reserve-implied price impact of the sell;
2. whether the price remains above the post-sell price after the 500ms flow window;
3. price movement after the flow window, rather than counting the same-window rebound as predictive evidence.

## Data and cohort reconciliation

Used the existing replay artifact `17475553911`; no new collection. The independent rerun used `price_movement_profile.json`, retaining normal-mode (`mayhem_mode=false`), non-creator (`is_creator_trade=false`) trades within 0–10,000ms. A qualifying sell had sell pressure ≥1% of reconstructed pre-sell virtual SOL depth and reserve-implied immediate curve-price impact ≤−1%.

A creator-attribution audit also found an important parser trap. In 74 normal-mode mints, `TradeEvent.args.creator` changes between at least two addresses during the 10-second window. Across the raw transaction tape, accumulating every observed `args.creator` into a set and excluding any matching user would wrongly remove 238 otherwise external trade events across 66 mints and 35 wallets. The correct exclusion is based on the stable launch creator identity (`creator_wallet` / `is_creator_trade`) rather than every changing per-event creator field. The independent rerun below uses the price profile's `is_creator_trade` flag. The committed wallet/baseline scripts inspected during this audit initialize creator identity once rather than unioning every value, so this finding does not by itself demonstrate that those scripts have the same issue.

The earlier `SELL_ABSORPTION_RECOVERY_SEQUENCE_FIRST_10S.md` report records 153 qualifying mints. This count is now explained: the profile contains 170 first qualifying sells when all launch ages are allowed; excluding mints whose **first** qualifying sell occurred before 500ms leaves exactly 153. The 500ms age cutoff is now explicit in the reproducible script. It is important not to replace an excluded pre-500ms first sell with a later sell from the same mint.

However, the earlier report's 149 usable later-price observations do not reproduce under the strict mark definition used here. Of the 153 age-eligible candidates, 133 have both a first observed mark at/after +500ms and a first observed mark at/after +1,000ms within the 10-second window. The other 20 comprise 17 with no subsequent trade after the sell and 3 without a +1,000ms mark before the 10-second cutoff. The earlier 149 figure therefore remains unresolved; it may reflect a different price-mark or event extraction rule. Do not merge the old and new result tables as if they were exact replications.

The primary analysis below uses the 133-mint independently reconstructed cohort. All timestamps are local confirmed-notification receipt times, not exact chain execution times. Price marks are first observed trades at or after the requested offsets, not exact-time quotes.

## Independent cohort results

| First-500ms flow group | Mints | Median sell impact | Price stayed above post-sell mark through +500 to +1,000ms | +500 to +1,000ms median return | Positive later moves |
|---|---:|---:|---:|---:|---:|
| 2+ buyers and positive net SOL | 37 | −7.67% | 25/37 (67.6%) | 0.00% | 10/37 (27.0%) |
| Any buyers and positive net SOL | 46 | −7.40% | 30/46 (65.2%) | 0.00% | 12/46 (26.1%) |
| No follow-up buyers | 72 | −5.31% | 11/72 (15.3%) | 0.00% | 16/72 (22.2%) |
| Buyers, non-positive net SOL | 15 | −10.65% | 0/15 | 0.00% | 5/15 (33.3%) |

The multi-buyer group is much more likely to hold above the post-sell price mark during the later observation interval. However, it also had a larger median sell shock (−7.67% versus −5.31% in the no-buyer group). The raw comparison is confounded.

The multi-buyer group had a median +5.32% move from the post-sell mark to the first mark at/after +500ms, but this overlaps the flow-confirmation window. From the +500ms mark to the +1,000ms mark, its median was 0.00%, with only 10/37 positive. The immediate bounce is therefore not evidence of persistent continuation.

## Matched comparison: multi-buyer positive flow versus no follow-up buyers

A greedy one-to-one match was made between the 37 multi-buyer positive-net cases and the 72 no-buyer controls. Match constraints:
- launch age at sell within ±500ms;
- reserve-implied sell impact within 3 percentage points;
- reconstructed pre-sell virtual SOL depth within ±20%;
- each control used once.

This produced 25 pairs. Median matched differences were 130ms in launch age, 0.95 percentage points in sell impact, and 4.60% in reserve depth.

| Forward interval | Pairs with both marks | Multi-buyer mean / median | No-buyer mean / median | Paired difference mean / median | Pairs favouring multi-buyer |
|---|---:|---:|---:|---:|---:|
| +500ms to +1,000ms | 25 | −0.60% / 0.00% | +1.73% / 0.00% | −2.33pp / 0.00pp | 12/25 |
| +1,000ms to +2,000ms | 23 | −1.30% / −1.79% | −0.05% / 0.00% | −1.25pp / +2.55pp | 12/23 |
| +1,000ms to +3,000ms | 22 | +3.62% / −0.06% | −4.07% / −5.98% | +7.69pp / +5.63pp | 14/22 |
| +1,000ms to +5,000ms | 18 | −0.71% / −2.29% | −3.50% / −8.65% | +2.80pp / +7.12pp | 11/18 |

The matched medians suggest the multi-buyer group may avoid some later downside relative to no-buyer controls, especially at the +3s and +5s marks. But absolute median returns for the multi-buyer group remain negative at each of those horizons. A simplified 2.5% round-trip fee haircut would leave the multi-buyer median approximately −4.29%, −2.56% and −4.79% at the +2s, +3s and +5s marks respectively, before $1 curve impact, priority fees, latency or failed exits. This is not a profitable-entry result.

The means are sensitive to outliers. The +5s matched sample has only 18 pairs. The pair-win count is also modest and not consistently above half.

### Price-hold comparison

Using the first observed mark at/after +500ms through the first mark at/after +1,000ms, the minimum observed price remained above the post-sell spot-price mark in:
- multi-buyer positive-net side: 16/25 matched pairs;
- no-buyer control side: 5/25.

There were 14 pairs where only the multi-buyer side held above the post-sell mark, versus 3 where only the control did. This is a notable descriptive association with short-term floor-holding, but it did not establish positive absolute returns after the confirmation point.

### Match sensitivity

| Match limits (age / impact / depth) | Pairs | Price-hold: multi-buyer / control | Median paired return difference +500→+1,000ms | +1,000→+2,000ms | +1,000→+3,000ms | +1,000→+5,000ms |
|---|---:|---:|---:|---:|---:|---:|
| ±250ms / 1.5pp / 10% | 17 | 10 / 4 | ~0.00pp | −0.68pp | +3.02pp | −4.31pp |
| ±500ms / 3pp / 20% | 25 | 16 / 5 | 0.00pp | +2.55pp | +5.63pp | +7.12pp |
| ±750ms / 5pp / 25% | 29 | 19 / 5 | 0.00pp | +3.05pp | +5.33pp | +2.56pp |
| ±1,000ms / 5pp / 30% | 30 | 20 / 5 | +0.17pp | +3.18pp | +5.63pp | +4.05pp |

The price-hold difference survives these matching sensitivities. The forward-return medians are more favourable in the wider matches, but the tightest match does not retain that pattern. Wider matching also weakens comparability. These are post-hoc checks on one session, not independent validation.

## Interpretation

1. Multiple independent buyers with positive net SOL flow are associated with a higher chance that the observed price does not revisit the immediate post-sell price during the next observed interval.
2. The association appears more robust for short-term price holding than for actual forward returns.
3. Matching on launch age, sell impact and reserve depth reduces obvious shock-size confounding, but only 25 pairs remain and the strictest matching sensitivity is mixed.
4. The absolute multi-buyer-group median return remains negative after the simple fee proxy. Relative outperformance against a weak control group is not a trading edge.
5. The best-supported use of this feature is descriptive: it may help identify whether a sell shock is being temporarily defended. It is not a buy trigger and should not be promoted to an active filter.
6. A causal $1 simulation would need a clearly defined entry after the hold confirmation, a fixed latency delay, realistic curve execution, fees, priority fees, failed transactions and sellability. The present event study does not supply those.

## Decision

**Do not activate a sell-absorption entry rule.** Keep multi-buyer positive flow plus short-term price-hold as a research feature only. The 153-candidate count is explained by the 500ms first-sell age cutoff, but the previous 149-mark count remains unreconciled with the strict 133-mark reconstruction. Keep this discrepancy visible in future analyses.

The dataset remains one collection session, with provisional receipt-time ordering, sparse price marks and correlated market conditions. No strategy profitability is established.

## Follow-up audit: correction to the previous cohort explanation

A further rerun shows that the previous statement that the 153/149 discrepancy was "explained" by the 500ms age cutoff was too strong. The age cutoff explains only the **candidate count**: the current profile has 170 first qualifying sells at any age, of which 153 occur at or after 500ms. But it also changes the usable two-mark cohort from 148 at any age to 133 at/after 500ms, because 15 of the pre-500ms first-sell launches have both later marks.

| Current profile extraction | First qualifying sells | Both +500ms and +1,000ms marks |
|---|---:|---:|
| All launch ages | 170 | 148 |
| First qualifying sell at/after 500ms | 153 | 133 |
| Pre-500ms first qualifying sell | 17 | 15 |

The earlier report's 153 candidates / 149 usable observations therefore cannot be reconciled by the age cutoff alone. Its group counts (38 multi-buyer positive-net, 77 no-buyer, 21 buyer/non-positive-net, and 13 single-buyer positive-net) also differ from the current all-age profile extraction (42, 77, 18 and 11 respectively; N=148). The exact no-buyer count matches, but the remaining categories differ. This points to an additional difference in event inclusion, wallet classification, or cohort/mark handling. We do not yet have the original analysis script that produced the earlier 149 table, so its exact cohort cannot be reconstructed.

**Correction:** do not say that the 153/149 discrepancy is resolved. The 153 candidate count is reproducible under an age cutoff; the 149 usable count and earlier flow-group partition remain unreconciled. The latest age-restricted matched analysis (N=133) remains a separate, explicitly defined extraction and must not be presented as a direct replication of the earlier N=149 report.

## Price-mark coverage audit

The updated script now reports each coverage stage rather than only the final usable count. Under the current profile extraction:

| First qualifying sell cohort | Candidate sells | Any later trade | Mark at/after +500ms | Mark at/after +1,000ms |
|---|---:|---:|---:|---:|
| All ages | 170 | 162 | 152 | 148 |
| First sell at/after 500ms | 153 | 145 | 136 | 133 |

For the 153 age-eligible candidates, the 20 exclusions from the strict two-mark cohort break down as:
- 8 have no later trade at all within the retained 10-second tape;
- 9 have a later trade, but none reaches sell time +500ms;
- 3 have a +500ms mark but no +1,000ms mark before the 10-second cutoff.

For the 133 usable age-eligible cases, the median observed mark delays are 812ms for the nominal +500ms mark and 1,285ms for the nominal +1,000ms mark. The marks are therefore materially later than their nominal boundaries, and this must be considered when interpreting the flow window and "hold" test.

The 500ms flow window still uses local receipt-time events. Because the +500ms mark is often delayed, the observed price-hold interval is not a fixed 500ms quote-to-quote interval; it is the interval between two delayed first-observed marks. This is a further reason not to interpret the association as an executable trigger.

