# Dec 22 Only — First-10-Second Candidate Strategy Search (2026-12-22)

## Scope and safety

Offline replay of the existing Dec 22 session only. No new collection, RPC, Helius history request, wallet signing, or live transaction. Mayhem-mode launches excluded. This is a small-sample research exercise, not a live-trading recommendation.

Session: `2026-12-22T09-41-15-315Z`
- 323 explicitly normal-mode launches detected.
- 245 had compact TradeEvent coverage in the collector audit; 78 had no retained compact-event coverage.
- 1,436 successful normal-mode compact TradeEvents retained.
- 230 normal launches had usable reserve-price marks in the earlier independent-session audit; 112 had at least three marks.
- Receipt-time ordering only; cross-signature transaction index is unavailable.
- Price is virtual-SOL / virtual-token reserve ratio, not an executable fill.

## Candidate 1 — quiet start → second-wave external buying

Frozen exploratory rule from the deep-structure audit:
1. First 2-second price change no more than +5%.
2. At/after 2 seconds, price breaks at least 0.5% above its preceding 1-second high.
3. In the trailing 500ms, at least two external buys from at least two external wallets.
4. Trailing-500ms net external buy flow at least 0.50 SOL.
5. Enter on the next external buy with a strictly later receipt timestamp.
6. Exit on first observed +8% target or -5% stop; otherwise last observed mark before 10 seconds.
7. Deduct 2.5 percentage points as a simplified round-trip cost proxy.

Reported Dec 22 result:
- 8 entries.
- Mean: +3.37%.
- Median: +5.37%.
- Positive: 5/8 (62.5%).
- Worst: -9.43%.
- This is a spot-mark replay with simplified cost haircut, not a fixed-$1 executable curve-fill simulation.

The sample is too small to establish an edge. It was discovered after examining the dataset and is therefore in-sample. It must not be described as a validated winning strategy.

## Candidate 2 — stricter flat/negative start and broader 1-second flow

A local exploratory grid search varied quiet-start caps, breakout thresholds, flow thresholds, and 500ms/1,000ms windows. The best small cell in that grid was:
- First-2-second mark return <=0%.
- At/after 2 seconds, price at/above the prior 1-second high.
- At least two external buys from at least two external wallets in the trailing 1,000ms.
- Net external buying >=0.25 SOL.
- Entry on the next strictly later external buy.
- Same +8% / -5% mark exits and 2.5pp cost proxy.

Observed result in that selected grid cell:
- n=6.
- Mean: +6.29%.
- Median: +9.61%.
- Positive: 4/6.
- Worst: -9.43%.

This is a post-search, highly selected in-sample result. The grid contains many overlapping configurations and the best cell is subject to multiple-testing/selection bias. It is not stronger evidence than Candidate 1 and must not be promoted.

## Execution sensitivity and data-quality caution

The quiet-start candidate is sensitive to entry timing. The existing deep-structure audit reports that the +500ms delayed version turns negative (reported mean -1.45%). A separate local rerun of the archived raw artifact produced a less negative estimate (approximately -0.39%) under its current event ordering. This discrepancy has not been reconciled; therefore the exact +500ms figure is flagged as unresolved. Both calculations show deterioration relative to the zero-delay candidate, and neither establishes an executable edge.

The signal-to-entry gap is not a guaranteed fill latency. Receipt time is not execution time; same-slot order is unknown. The dataset has compact-event coverage gaps.

## Other apparent winners rejected

- Atomic multi-wallet batches: the Dec 22 fixed-$1 curve replay had a next-observed-state mean of +8.84% over 13 trades, but median -2.20% and only 38.5% positive. At +100ms additional delay, mean fell to -7.62% and no trades were positive. Not executable/robust.
- Broad external-buy baseline: negative in Dec 22.
- Strict Early Impulse v0.3: 0/323 normal launches passed.
- The earlier collector v0.2 shortlist had 5 entry proxies; only 1/5 positive after simplified cost, mean -1.01%.

## Conclusion

**There is one Dec 22 research candidate worth carrying forward: quiet-start → second-wave external buying.** A stricter flat/negative-start variant also looks positive in a six-trade grid cell, but is even more vulnerable to selection bias.

Neither is a demonstrated profitable strategy. The next correct step is to freeze both candidate definitions, replay them with the validated fixed-$1 bonding-curve quote model, and test on a new untouched session with consistent event coverage and transaction ordering. Do not retune these thresholds on Dec 22.
