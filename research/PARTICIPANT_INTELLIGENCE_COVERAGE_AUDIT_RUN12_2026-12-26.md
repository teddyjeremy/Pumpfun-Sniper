# Parsed Streams collection #12 — participant intelligence coverage audit

Date: 2026-12-26  
Run: [GitHub Actions #12](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51939600353)  
Artifact: `pumpfun-raw-51939600353-1` (29.0 MB compressed; 233.0 MB uncompressed)  
Mode: Helius Parsed Streams, 15-minute session plus 10-second completion tail, no delivered-event cap.

## 1. Collection result

The run completed successfully. Collector status reports:

| Measure | Result |
|---|---:|
| Delivered notifications / unique signatures | 45,564 |
| Duplicate notifications | 0 |
| Detected launches | 532 |
| Compact TradeEvent rows retained | 10,569 |
| Distinct TradeEvent signatures | 10,444 |
| Detailed raw transaction records | 3,372 |
| Reconnects | 3 |
| WebSocket connections | 4 |
| Subscription errors | 0 |
| Failed transactions observed | 0 |
| Launches evaluated by existing cohort filter | 118 |
| Passed / rejected by that filter | 21 / 97 |
| Mayhem launches excluded by collector policy | 359 |
| Session duration | 910 seconds including tail |

The collection captured 7,765 TradeEvents outside the original launch window; none were skipped by the configured TradeEvent capture window. The three reconnects were clean/normal close events in the collector status, and the collector resumed receiving notifications. These figures establish a useful participant tape, but not complete chain history.

## 2. TradeEvent identity and market-data coverage

The 10,569 compact TradeEvent rows contain non-null values for:

- `user`, `creator`, `mint`, `signature`, `slot`;
- `instruction_name`, `trade_instruction_name`, instruction indexes;
- `quote_mint`, quote reserves, SOL reserves and token reserves;
- buy/sell direction, SOL/token/quote amounts;
- protocol fee, creator fee, buyback fee, cashback, holder rewards, Block0 fee and quote transfer fee fields.

Observed cardinalities:

| Field | Observed coverage |
|---|---:|
| Unique participant wallets (`user`) | 1,967 |
| Unique creator values in TradeEvents | 133 |
| Unique traded mints | 135 |
| Unique TradeEvent signatures | 10,444 |
| Unique slots | 3,052 |
| `transaction_index` non-null | 0 / 10,569 |
| TradeEvent timestamp basis | local confirmed-notification receipt on all rows |

Trade direction counts: 5,746 buy rows and 4,823 sell rows. Instruction variants observed: `sell` 4,736; `buy_exact_quote_in` 4,214; `buy` 1,117; `buy_exact_sol_in` 320; `multi_hop_swap` 182.

The system-program sentinel `11111111111111111111111111111111` appears as quote_mint on 10,364 rows. The remaining 205 rows have 15 other quote-mint values. Do not interpret all non-sentinel values as supported quote assets without classifying each mint and validating its reserve denomination.

## 3. Wallet intelligence: what this sample supports

- 1,967 wallets traded in the observed cohort.
- 1,664 wallets had at least two TradeEvent rows; 192 had at least ten.
- 681 wallets appeared on more than one mint during this short session; 151 appeared on at least five mints and 50 on at least ten.
- The most active observed wallet had 243 event rows across 45 mints; the next had 176 rows across 29 mints.

This gives enough data to begin **session-level behavioural fingerprints**: repeat participation, buy/sell mix, trade cadence, sizing, first observed entry, scaling, and whether a wallet sells after buying. It is not yet enough to call a wallet profitable, skilled, wealthy, a sniper, or a manipulator. Those labels require point-in-time historical outcomes, complete enough executable price paths, and confidence/sample-size controls.

## 4. Creator intelligence: what this sample supports

The launch tape contains 532 launches and 155 distinct launch creator values. 59 creators launched more than once during the observed 15-minute sample; the most frequent creator value appeared on 32 launch records. This is a strong reason to build longitudinal creator/deployer histories across sessions, not to infer quality from this short sample.

In the TradeEvent tape, 133 distinct creator values occur. On 315 TradeEvent rows the `user` equals the TradeEvent `creator` field. However, a cross-check against the corresponding launch record's creator field found only 6,345 / 10,569 TradeEvent rows with an exact creator match. The remaining 4,224 rows are a material identity-field inconsistency requiring investigation before creator-wallet selling or creator-associated wallet features are trusted. It may reflect different semantics or parsing/association issues; this audit does not assume which.

Launch creator and create_user fields matched on 528 / 532 launch records. The four exceptions must be inspected separately.

## 5. Raw transaction detail and relationship graph coverage

There are 3,372 detailed raw transaction records. Their signatures intersect 3,312 of the 10,444 unique TradeEvent signatures (31.7%). The raw subset contains 928 distinct fee payers, 8,808 native-transfer edges and 4,402 token-transfer edges. It exposes transaction summaries, account keys, fee payer and transfer endpoints for the selected subset.

This is useful for **candidate relationship evidence** (funding/transfer links, repeated counterparties, transaction participants, and instruction/account roles). It is not a representative census: raw detail was selectively retained by launch/decision gates. Do not use the raw subset alone to estimate the prevalence of wallet relationships or infer that absent edges do not exist.

## 6. Important limitations

1. `transaction_index` is null on every TradeEvent. Same-slot ordering cannot be reconstructed from this field.
2. All timestamps use local confirmed-notification receipt; `block_time` is null in all launch and raw transaction rows. Receipt order is not guaranteed execution order.
3. 3,372 detailed raw transactions cover only 31.7% of unique TradeEvent signatures.
4. The current collection is a short sample. It does not supply full wallet histories, historical balances, complete funding provenance, or all creator-linked accounts.
5. 359 Mayhem launches were excluded by the current collector policy. The current dataset is not a complete census of Pump.fun launch modes.
6. 97 of the 118 launches evaluated by the existing cohort filter were rejected. The 21 passed launches are a selected cohort; do not generalize their participant distribution to all launches.
7. A creator-field mismatch affects 40.0% of TradeEvent rows when compared to the launch creator field. Resolve this before building creator attribution features.
8. Exact reserve continuity and executable outcomes still need to be audited; do not treat event count or reserve snapshots as proof of a continuous executable path.

## 7. Next research tasks — participant intelligence first

### Priority 1: resolve identity semantics
- Inspect the Pump TradeEvent decoder and raw transaction/event account mapping for the 4,224 creator mismatches.
- Produce a mint-level mismatch table: one creator per mint, multiple creator values per mint, creator changes over time, and launch creator versus TradeEvent creator.
- Determine whether `creator` in each schema means deployer, current creator authority, event account, or another role. Keep separate fields until proven equivalent.
- Validate the four launch creator/create_user mismatches.

### Priority 2: wallet profiles and point-in-time history
- Build per-wallet/per-mint event timelines with first/last observation, buys, sells, amounts, average/median size, size dispersion, buy/sell cadence, repeat buys, partial exits, and observed net flow.
- Build cross-launch wallet recurrence, but keep this session-only score separate from true historical skill.
- Join earlier archived sessions and later future sessions by wallet address. At each simulated decision, use only launches and events that occurred before that decision.
- Add executable realized/unrealized outcome labels only where valid reserve chains and event fee data permit; otherwise label outcome coverage as unknown.

### Priority 3: creator/deployer intelligence
- Build creator launch histories across all archived and future sessions: launch count, repeat frequency, launch spacing, launch mode, token distribution and lifecycle outcomes.
- Add creator-associated wallet activity only after resolving the creator-field mismatch and establishing direct evidence.
- Inspect funding provenance and creator-linked wallets from transaction/account history; distinguish direct transfer edges from temporal co-occurrence.
- Measure creator and associated-wallet selling relative to launch age, buyer demand, reserve depth and later drawdown.

### Priority 4: participant graph
- Create a time-aware graph with typed edges: deploys, funds, transfers, buys, sells, same-transaction participation, and repeated behavioural co-arrival.
- Store evidence source, timestamp, direction, confidence and edge type. Do not infer common ownership from co-occurrence alone.
- Run graph analysis only on evidence coverage that can be measured; disclose the selective raw-transaction capture.

### Priority 5: intelligence value tests
- Compare market-flow-only, wallet-history-only, creator-history-only, graph-only and combined models.
- Report cold-start coverage, identity uncertainty, false-link sensitivity, and incremental out-of-sample net value after costs and delays.
- Do not promote wallet-following, creator reputation or cohort-copy rules based on this one session.

## Conclusion

Run #12 is a successful and materially richer collection: it captured 1,967 participant wallets, 133 TradeEvent creator values, 155 launch creator values, 10,569 trade events and a useful but selective raw transaction subset. It is sufficient to begin participant profiling and to identify concrete data-quality issues. It is **not** sufficient to establish wallet profitability, creator trustworthiness, common ownership or a profitable strategy. The next work should resolve creator identity semantics and build longitudinal wallet/creator histories, rather than tune entry thresholds.
