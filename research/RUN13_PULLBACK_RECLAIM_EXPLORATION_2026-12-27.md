# Run 13 pullback/reclaim exploration — 2026-12-27

## Purpose and method

The two-second v0.2 filter appears to identify launches after a large initial price move. This exploratory audit asks whether a later pullback followed by a reclaim produced useful continuation in the same first-ten-minute reserve paths.

It uses the 185 mints with one exact linear reserve component after the full reserve chain is reconstructed and each transaction is reduced to its final same-mint TradeEvent. Starting immediately after the two-second decision state:

1. Track the running reserve-price peak.
2. Wait for a drawdown of 10%, 20% or 30% from that peak.
3. Track the subsequent trough.
4. Enter at the first later reserve mark at least 5%, 10% or 15% above that trough.
5. Measure the remaining observed path from that hypothetical entry mark to the maximum and final reserve marks.

Only the first pullback/reclaim is counted for each mint/configuration. Entries without a later observation are not scored. All results are gross reserve-price multiples, not simulated fills or net PnL.

## Results

| Pullback / reclaim | Pass entries | Pass median max after entry | Pass median final after entry | Pass +50% | Failed entries | Failed median max after entry | Failed median final after entry | Failed +50% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 10% / 5% | 10 | 1.096x | 0.860x | 0 | 52 | 1.097x | 0.897x | 4 |
| 10% / 10% | 8 | 1.080x | 0.846x | 0 | 43 | 1.092x | 0.857x | 3 |
| 10% / 15% | 7 | 1.072x | 0.827x | 0 | 38 | 1.095x | 0.841x | 3 |
| 20% / 5% | 5 | 1.027x | 0.882x | 0 | 40 | 1.097x | 0.939x | 3 |
| 20% / 10% | 4 | 1.016x | 0.846x | 0 | 34 | 1.089x | 0.949x | 4 |
| 20% / 15% | 3 | 1.014x | 0.827x | 0 | 31 | 1.063x | 0.904x | 3 |
| 30% / 5% | 3 | 1.000x | 0.839x | 0 | 23 | 1.100x | 0.949x | 2 |
| 30% / 10% | 2 | 1.015x | 0.812x | 0 | 20 | 1.089x | 0.949x | 2 |
| 30% / 15% | 1 | 1.014x | 0.782x | 0 | 18 | 1.057x | 0.921x | 1 |

No v0.2-pass pullback/reclaim entry in this grid achieved another 50% upside after entry. The failed cohort had a small number of such cases, but also ended below entry at the median for every tested configuration. These counts are exploratory and not statistically conclusive.

## Interpretation

This does not support keeping v0.2 as a required entry gate. Its pass cohort is already extended by the two-second decision point; a later pullback/reclaim did not create meaningful continuation in this sample. The failed group contains more subsequent upside cases than the pass group, so rejecting all failed launches would discard some potential opportunities.

Do not select the best-looking threshold from this grid and promote it as a rule. The grid was evaluated on one small collection and needs an independent sample. These are reserve marks with no network/protocol/creator fees, buyback or transfer fees, slippage, latency, execution failures or three-position capacity applied.

## Next evidence requirement

The research target includes outcomes over 30 minutes after launch. This collection lasted 30 minutes, so no launch has a complete 30-minute post-launch observation window. A separate 40-minute collection would allow launches in its first ten minutes to receive a full 30-minute observation period. That would require a separate explicit collection approval. Keep Session 6 sealed until the observation and evaluation protocol is frozen; do not enable wallet signing or live trading.
