# Run 13 per-launch completeness audit — 2026-12-27

## Source and method

Audited the downloaded raw artifact from [GitHub Actions run 52148521337](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52148521337), not a copied summary. The artifact contains `launches.jsonl`, `trade_events.jsonl`, `events.jsonl`, `raw_transactions.jsonl`, `collector_status.json`, and `parsed_stream_metadata_coverage.json`.

A launch is counted as having a **nominally complete first-ten-minute observation window** when its local confirmed-notification receipt time plus ten minutes is at or before the collector's 30-minute deadline. The ten-second shutdown tail is not used to extend the window. TradeEvents are assigned to a launch by mint and receipt time, and only events in the half-open interval [launch receipt, launch receipt + 10 minutes) are counted.

This corrects the misleading shortcut of requiring a trade to exist ten minutes after launch. A quiet mint can still have a complete observation opportunity if the collector remained subscribed.

## Collection integrity

- Collector started 2026-12-27 17:56:37.275 UTC; deadline 18:26:37.275 UTC.
- Seven WebSocket connections, six automatic reconnects.
- Reconnect gaps measured from event timestamps: 1.144, 1.100, 1.092, 1.108, 1.141 and 1.096 seconds; total 6.681 seconds.
- 120,094 notifications delivered, zero duplicate notifications, zero failed transactions and zero subscription errors.
- The observation windows are therefore nominally complete, with brief reconnect gaps; they are not literally gap-free.

## Launch coverage

| Cohort | Count |
|---|---:|
| Total launches detected | 1,149 |
| Mayhem launches excluded from trade capture | 699 |
| Non-Mayhem launches | 450 |
| Non-Mayhem launches with a nominally complete first 10 minutes | 281 |
| Non-Mayhem launches too late for a complete first 10 minutes | 169 |

Of the 281 full-window launches, 246 had at least one TradeEvent in their first ten minutes and 35 had none. No TradeEvent means no matching Pump.fun TradeEvent was observed in this capture window; it does not establish inactivity on other venues.

## Filter decision coverage

The v0.2 launch-retention filter produced 393 decisions: 51 passed and 342 failed. Across the complete-window non-Mayhem cohort:

| Decision | Count |
|---|---:|
| Passed | 27 |
| Failed | 215 |
| No decision recorded | 39 |
| Total | 281 |

The 51 overall passes include 24 late launches without a complete ten-minute observation opportunity. The 27 complete-window passes are the appropriate screened subset for a full ten-minute comparison. Keep all 281 launches in the analysis so failed and undecided launches remain controls; the filter is not a security or profitability label.

## First-ten-minute TradeEvent coverage for the 281-launch cohort

| Measure | Count |
|---|---:|
| TradeEvent rows | 25,755 |
| Unique TradeEvent signatures | 25,607 |
| Buy rows | 12,988 |
| Sell rows | 12,767 |
| Mints with 1 row | 11 |
| Mints with 2–9 rows | 104 |
| Mints with 10+ rows | 131 |
| Rows with transaction fee | 25,755 / 25,755 |
| Rows with all four reserve fields | 25,755 / 25,755 |
| Unique signatures joined to retained raw transactions | 7,241 / 25,607 (28.27%) |

The detailed raw transaction archive is selective. Full fee and reserve coverage on compact TradeEvents does not imply that every signature has its full parsed transaction payload.

## Data limitations

- `received_at` and `elapsed_ms` are local confirmed-notification receipt timestamps, not exact chain execution timestamps.
- `block_time`, `transaction_index` and `transaction_compute_units_consumed` are null in this collection.
- The raw transaction join covers only 28.27% of unique signatures in this first-ten-minute cohort.
- Reconnect gaps total 6.681 seconds; no interpolation or fabricated events are added.
- Filter passes are cohort-selection evidence only. They do not certify mint security, locked liquidity, or a profitable entry.

## Next analysis gate

1. Reconstruct reserve paths for each of the 281 mints using the existing final-transaction-state rule.
2. Quantify disconnected/isolated reserve components and event gaps per mint.
3. Compare the 27 filter-pass mints against the 215 failures and 39 undecided launches using identical outcome definitions.
4. Do not tune filter thresholds on this one collection. Treat it as a fresh research sample, not an independent holdout for strategy claims.
5. Only then run fee-aware replay, preserving missing-data abstentions and the 3-position capacity constraint.

No additional Helius/RPC collection, wallet signing, or live trading was performed. Session 6 remains sealed.
