# First-10s Atomic Batch Pullback/Reclaim Audit — 2026-12-22

## Question

After an atomic multi-wallet buy in the first 500 ms, does a pullback followed by a reclaim with fresh independent buying create an executable opportunity within the first 10 seconds?

This audit uses the existing Dec 21 replay and Dec 22 collection only. No new Helius collection was performed. Mayhem-mode events were excluded.

## Frozen exploratory rule tested

For each mint:

1. Identify the earliest successful atomic buy transaction received within the first 500 ms, containing at least two distinct external TradeEvent users (creator excluded).
2. Use the last internal TradeEvent instruction in that transaction as the batch-end price mark.
3. Wait for a later mark to pull back 2%–20% from the post-batch high.
4. Require a subsequent reclaim at least 0.5% above the highest mark in the preceding 500 ms.
5. At the reclaim, require at least two distinct non-batch external buyers and at least 0.25 SOL net external buy flow in the trailing 500 ms.
6. Enter on the next non-batch external buy with a strictly later receipt timestamp.
7. Simulate +8% TP / -5% SL, subtracting a 2.5 percentage-point round-trip cost proxy. If no barrier is reached, use the last available first-10s mark.

The rule is exploratory, not a pre-registered or validated strategy. The 0.25 SOL threshold is a test setting, not an optimized threshold.

## Results

| Session | Entries | Mean net | Median net | Positive | TP | SL |
|---|---:|---:|---:|---:|---:|---:|
| Dec 21 | 10 | -2.30% | -7.50% | 40.0% | 4 | 6 |
| Dec 22 | 1 | -7.50% | -7.50% | 0.0% | 0 | 1 |

The independent second-wave buying condition did not produce a positive result. Dec 22 yielded only one qualifying entry, so it cannot establish replication; Dec 21 was negative.

## Execution-delay sensitivity

The entry was moved to the first qualifying non-batch external buy strictly after the reclaim plus the specified delay.

| Additional delay | Dec 21 n | Dec 21 mean net | Dec 21 positive | Dec 22 n | Dec 22 mean net | Dec 22 positive |
|---|---:|---:|---:|---:|---:|---:|
| 0 ms | 10 | -2.30% | 40.0% | 1 | -7.50% | 0.0% |
| 100 ms | 10 | -2.05% | 40.0% | 1 | -5.94% | 0.0% |
| 250 ms | 10 | -2.05% | 40.0% | 1 | -5.94% | 0.0% |
| 500 ms | 9 | -1.72% | 44.4% | 1 | -5.94% | 0.0% |
| 1,000 ms | 9 | -3.40% | 22.2% | 0 | — | — |

The small changes in Dec 21 do not alter the conclusion. The single Dec 22 trade remains negative at every tested delay where an entry exists.

## Interpretation

- Atomic multi-wallet batches remain a useful descriptive alert, not a demonstrated entry.
- A subsequent pullback/reclaim plus independent buying did not rescue the batch signal in this test.
- The rule produced very few entries, but selectivity alone is not evidence of profitability.
- The result does not justify lowering thresholds until a positive result appears; that would risk fitting two short sessions.
- Do not infer common ownership or coordination from atomic participation. Distinct users signing in one transaction proves co-execution, not identity or relationship.

## Data and limitations

- Dec 21 source: `reconstructed_tape.jsonl`; Dec 22 source: `trade_events.jsonl`.
- Only successful normal-mode TradeEvents were used.
- Within-transaction ordering used instruction and inner-instruction indices.
- Across transactions, `elapsed_ms` is local notification receipt time. Transaction index is unavailable; same-timestamp cross-signature ordering is not established.
- Entry and exit prices are reserve-ratio spot marks, not executable $1 curve quotes or confirmed fills.
- The 2.5 percentage-point cost is a coarse proxy. Actual quote impact, priority fees, latency, failed sells and sellability are not fully modeled.
- Multiple events from one mint are not independent; this report uses one first qualifying signal per mint.
- Small samples and one-session concentration mean no statistical edge claim is warranted.

## Decision

**Do not promote this module.** Keep atomic batches as a watchlist/diagnostic feature only. Do not combine it into a live strategy. Further research should prioritize realistic transaction-level quote reconstruction and independent holdout sessions rather than threshold tuning on these two datasets.
