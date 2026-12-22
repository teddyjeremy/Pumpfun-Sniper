# First-10s First-Large-Sell Per-Mint Follow-Through — 2026-12-22

## Question
After a meaningful sell shock, how often does a launch recover, and does external buying arrive early enough to be useful inside the first 10 seconds?

Mayhem-mode launches are excluded. No new data was collected.

## Cohort and method
- Select only each mint's first sell of at least 1% of reconstructed pre-sell virtual SOL reserve.
- Require the sell to occur no later than 8 seconds after launch and at least one later observed event.
- Reconstruct pre-sell reserves and price from post-sell TradeEvent data and decoded amounts.
- Recovery = first later price mark, at a strictly greater receipt timestamp, returning to or exceeding the pre-sell price within two seconds.
- Measure external buy timing and volume after the selected sell.

## Results

| Metric | Dec 21 | Dec 22 |
|---|---:|---:|
| First-large-sell mints | 199 | 56 |
| Recovered within 2s | 82 / 199 (41.2%) | 17 / 56 (30.4%) |
| Median delay to first subsequent external buy, recovered | 233ms | 416.5ms |
| Median delay to first subsequent external buy, not recovered | 928ms | 388ms |

The delay relationship does not replicate: recovered mints saw earlier buying in Dec 21, but not in Dec 22.

## External buying within 500ms after the sell

| Session / group | Mints with ≥1 external buy | Median external buy volume | Median distinct buyers |
|---|---:|---:|---:|
| Dec 21 recovered | 62.2% | 0.677 SOL | 1 |
| Dec 21 not recovered | 38.5% | 0 SOL | 0 |
| Dec 22 recovered | 47.1% | 0 SOL | 0 |
| Dec 22 not recovered | 35.9% | 0 SOL | 0 |

This is post-sell information and overlaps the two-second recovery window. It is descriptive/confirmatory, not a predictor available before the sell.

## Interpretation
- Dec 21 suggests faster external re-bidding may accompany recovery.
- Dec 22 does not replicate the timing relationship, and its recovery rate is lower.
- One subsequent buyer is not necessarily meaningful demand; volume, buyer novelty and price response need to be considered together.
- Recovery to the pre-sell mark is not proof of a profitable entry.
- A valid strategy test must enter only after a strictly later observable confirmation and measure TP/SL/time-exit outcomes before the 10-second deadline.

## Limitations
Receipt timestamps are not exact chain execution timestamps. Transaction indices were unavailable, so same-slot order cannot be resolved. Reserve-ratio prices are spot marks, not guaranteed fills. No exact curve quote, priority-fee, landing-latency, failed-sell or sellability model is included. Samples are short and may represent different market regimes.

## Research decision
Do not promote post-sell external buying as a validated strategy module. Next test: event-driven entry only after the first strictly later price reclaim plus external-buy confirmation, with all entry and exit events constrained to the first 10 seconds and execution-cost sensitivity reported.