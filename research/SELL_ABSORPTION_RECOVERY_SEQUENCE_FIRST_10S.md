# Sell absorption and recovery sequence — first 10 seconds

Date: 2026-12-22  
Status: exploratory event study; no active strategy rule.

## Question

After a meaningful external sell reduces the bonding-curve price, does independent buying within the next 500ms absorb the sell and produce a recovery that persists into the following 500ms?

This is deliberately separated into:
1. immediate reserve-implied sell impact;
2. buy/sell flow during the first 500ms after the sell;
3. price movement after that flow window, from the first observed trade at/after +500ms to the first observed trade at/after +1,000ms.

The third measurement is the important predictive check. Measuring the price move during the same interval used to classify absorption would be partly circular.

## Data and method

Used the existing historical replay only. No new collection. Normal-mode successful Pump.fun TradeEvents were retained; Mayhem, creator trades and create-transaction trades were excluded. Only events in the first 10 seconds after launch were used.

For each external sell:
- pre-trade virtual SOL reserve = post-trade virtual SOL reserve + SOL out;
- pre-trade virtual token reserve = post-trade virtual token reserve - tokens in;
- sell pressure = SOL out / pre-trade virtual SOL reserve;
- reserve-implied immediate price impact = (post-trade virtual SOL/token reserve price ÷ pre-trade virtual SOL/token reserve price - 1) × 100.

A qualifying sell had sell pressure of at least 1% and reserve-implied immediate price impact of at least a 1% decline. Only the first qualifying sell per mint was retained. The post-sell flow window was the next 500ms of local receipt-time events. The two later price marks were the first observed trade at or after +500ms and the first observed trade at or after +1,000ms. A mint was included in the strict lag test only if both marks existed within the 10-second window.

The data uses local confirmed-notification receipt time, not exact chain execution time. Parsed Streams is confirmed-only and does not provide exact transaction indexes for same-slot ordering. Thus the sub-second sequence is provisional.

## Coverage

- 153 mints had a first qualifying sell under the definition above.
- 149 had both later price marks required for the strictly separated lag test.
- One first qualifying sell per mint; no overlapping sell-event observations in the reported main comparison.

The observed marks were sparse and later than the nominal boundaries:
- Across the 149 mints, median first mark delay was 812ms after the sell for the +500ms mark and 1,274ms for the +1,000ms mark.
- In the two-or-more-buyer positive-net group, those medians were 754ms and 1,163ms.
- In the no-follow-up-buyer group, they were 850ms and 1,373ms.

These are first observed trade marks at or after the requested offsets, not exact 500ms and 1,000ms quotes.

## Flow groups and results

During the first 500ms after the sell, independent external buy and sell SOL were summed. The groups were:

- **Multi-buyer positive absorption:** at least two distinct external buyers and net SOL flow (buy SOL minus sell SOL) greater than zero.
- **Any positive absorption:** at least one distinct buyer and net SOL flow greater than zero.
- **No follow-up buyers:** no external buy observed in the 500ms window.
- **Buyers but non-positive net flow:** at least one buyer, but net SOL flow zero or negative.

| First-500ms flow group | Mints | Median immediate move, post-sell to +500ms mark | Mean next move, +500ms to +1,000ms mark | Median next move | Positive next moves |
|---|---:|---:|---:|---:|---:|
| 2+ buyers and positive net flow | 38 | +5.39% | -1.72% | 0.00% | 11/38 (28.9%) |
| Any buyers and positive net flow | 51 | +4.54% | +2.11% | 0.00% | 14/51 (27.5%) |
| No follow-up buyers | 77 | -3.23% | -0.95% | 0.00% | 16/77 (20.8%) |
| Buyers, but non-positive net flow | 21 | -6.63% | +0.11% | 0.00% | 8/21 (38.1%) |
| All qualifying mints | 149 | -1.05% | +0.25% | 0.00% | 38/149 (25.5%) |

The mean in the any-positive-flow group is outlier-sensitive: its median next move is still zero and fewer than three in ten cases are positive. The stricter multi-buyer positive-flow group has a negative mean in the subsequent interval. This is not evidence of reliable continuation.

## Important confound: the groups did not experience the same sell shock

The multi-buyer positive-flow group had a median immediate reserve-implied sell impact of -7.59%, compared with -4.04% in the no-follow-up-buyer group. It therefore contains materially larger sell shocks. This is not a matched comparison, and differences in launch state, sell size, depth, timing and subsequent activity remain uncontrolled.

The immediate rebound comparison is also not an independent prediction test: the buy/sell flow and price movement both occur during the same 500ms interval. The strictly later +500ms-to-+1,000ms comparison is the more relevant test, and it is weak.

## Interpretation

1. A sell followed by multiple independent buyers and positive net SOL flow often coincides with an immediate observed rebound.
2. That rebound does not reliably persist into the next observed interval. For the strict multi-buyer group, only 11 of 38 next-interval moves were positive; the median was zero and the mean was -1.72%.
3. No-follow-up-buyer cases were weaker during the first post-sell interval, but the later interval also had a zero median. The difference is not enough to establish a dependable predictive rule.
4. “Two buyers plus positive net flow” should not be used as a buy trigger. The current evidence is descriptive and same-session, and the group is not matched for sell shock size or launch state.
5. A recovery sequence should require a later independent price-structure confirmation, not merely positive flow and a price bounce in the same window.

## Decision

**Do not promote sell → multi-buyer absorption → recovery as an entry strategy.** Keep it as a descriptive market-state feature only. No threshold has been validated, and no $1 trade simulation is justified by these event-level results.

The next valid test, if a later independent session is collected, should pre-register the event definition and compare candidates matched on sell impact, launch age and reserve depth. It should then evaluate a causal entry only after the flow window and a separate higher-low / price-hold confirmation, with explicit delay, 1.25% per-side fee proxy, $1 size impact, and the remaining time before the 10-second cutoff. No threshold should be tuned on this same sample and described as validated.


## Longer-horizon hold check

To see whether any immediate rebound survived beyond the first post-flow interval, the same first qualifying sell per mint and the same first-500ms flow classification were retained. Returns below are from the first observed mark at/after +1,000ms to the first observed mark at/after +2,000ms, +3,000ms or +5,000ms. Each horizon has fewer usable mints because the mark must occur before the 10-second cutoff.

| Flow group | +1s to +2s N | Mean / median | Positive | +1s to +3s N | Mean / median | Positive | +1s to +5s N | Mean / median | Positive |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2+ buyers, positive net | 38 | +3.38% / -0.62% | 14/38 | 37 | +2.78% / -1.74% | 12/37 | 34 | -1.44% / -2.42% | 11/34 |
| Any buyers, positive net | 51 | +0.90% / -0.12% | 14/51 | 49 | -0.26% / -1.96% | 14/49 | 43 | -2.15% / -3.64% | 13/43 |
| No follow-up buyers | 71 | +1.79% / 0.00% | 22/71 | 65 | +1.43% / -0.65% | 22/65 | 52 | -0.79% / -4.42% | 22/52 |
| Buyers, non-positive net | 20 | +1.90% / -0.23% | 6/20 | 20 | +5.11% / +0.42% | 10/20 | 20 | +7.77% / -0.82% | 8/20 |
| All qualifying mints | 142 | +1.49% / 0.00% | 42/142 | 134 | +1.36% / -0.79% | 46/134 | 115 | +0.19% / -2.44% | 43/115 |

The multi-buyer positive-flow group does not show a stable advantage as the horizon extends. Its median return from +1s deteriorates from -0.62% by +2s to -2.42% by +5s; only 11 of 34 usable cases are positive at the +5s mark. The any-positive-flow group is also negative by the +5s mark (median -3.64%). Mean values fluctuate because a small number of large outliers move them; medians and positive counts are more cautious summaries.

These are still sparse observed-price marks, not exact-time quotes or executable returns. The comparison is not matched, and the first-500ms flow grouping remains observational. The longer-horizon check strengthens the decision not to use this sequence as a buy trigger.
