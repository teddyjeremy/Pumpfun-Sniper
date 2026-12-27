# Parsed-stream timing and metadata coverage audit — 2026-12-27

Source: the five archived session artifacts already used by the research workflow:
- S1: run 51083999841, artifact 17560408172
- S2: run 51107721959, artifact 17570136244
- S3: run 51121288970, artifact 17576887354
- S4: run 51750382583, artifact 17836143698
- S5: run 51939600353, artifact 17908963578

No new Helius requests were made. Session 6 was not accessed.

## Finding

The archives contain enough reserve-state continuity to recover the order of many trades inside a linear reserve component, including thousands of same-slot cross-signature transitions. But the stored Parsed Streams data does **not** contain a transaction index or chain block time, and the raw transaction file is only retained for a filtered subset of trade signatures.

This matters for both execution timing and fees:
- receipt elapsed time is local notification arrival time, not chain execution time;
- transaction_index is null on every archived TradeEvent;
- block_time is null on every archived raw transaction;
- actual transaction fees are present in raw metadata, but only for 7,761 of 23,282 distinct TradeEvent signatures (33.33%);
- compute-unit usage and pre/post SOL balance arrays are absent from the parsed-stream raw records.

The current matched timing experiment's 65,000-lamport network fee assumption is therefore a fixed proxy, not a historical per-trade fee measurement.

## Five-session coverage

| Session | TradeEvent rows | Unique trade signatures | Raw transaction rows | Trade signatures with raw metadata | Join coverage |
|---|---:|---:|---:|---:|---:|
| S1 | 2,757 | 2,334 | 2,118 | 989 | 42.37% |
| S2 | 1,981 | 1,827 | 2,955 | 852 | 46.63% |
| S3 | 2,895 | 2,676 | 3,394 | 1,009 | 37.71% |
| S4 | 6,220 | 6,001 | 1,599 | 1,599 | 26.65% |
| S5 | 10,569 | 10,444 | 3,372 | 3,312 | 31.71% |
| **Total** | **24,422** | **23,282** | **13,438** | **7,761** | **33.33%** |

Across all 24,422 TradeEvent rows:
- signature, slot, instruction_index and inner_instruction_index were present on 100%;
- protocol fee basis points and creator fee basis points were present on 100%;
- transaction_index was present on 0%;
- every row used `local_confirmed_notification_receipt` as its timestamp basis.

Across all 13,438 retained raw transaction rows:
- transaction-level fee_lamports and fee_payer were present on 100%;
- block_time, transaction_index, compute_units_consumed, pre_balances and post_balances were present on 0%.

The raw-transaction retention rule in `collector/parsed-stream.mjs` is selective: it writes detailed raw transactions for the early screening window and for launches that pass the filter. The compact TradeEvent tape is broader. Therefore raw fee coverage must be measured by joining TradeEvent signatures to raw transaction signatures; counting raw rows alone overstates fee coverage for the TradeEvent cohort.

## Reserve-state ordering already available

The zero-tolerance reserve reconstruction summaries from the successful five-session workflow report:

| Session | Exact reserve edges | Events in linked components | Isolated eligible events | Multi-event components | Cross-signature edges | Same-slot cross-signature edges | Receipt-time inversions |
|---|---:|---:|---:|---:|---:|---:|---:|
| S1 | 1,304 | 1,726 | 900 | 422 | 884 | 555 | 0 |
| S2 | 742 | 1,055 | 700 | 313 | 589 | 362 | 0 |
| S3 | 1,231 | 1,718 | 1,014 | 487 | 1,012 | 588 | 0 |
| S4 | 3,023 | 4,146 | 2,023 | 1,123 | 2,804 | 1,411 | 0 |
| S5 | 10,234 | 10,344 | 19 | 110 | 10,110 | 5,010 | 0 |
| **Total** | **16,534** | **18,989** | **4,656** | **2,455** | **15,399** | **7,926** | **0** |

At zero reserve tolerance there were no branch nodes or cycles in these summaries. The reconstruction links a TradeEvent's post-reserve state to the next event's pre-reserve state. That supplies a defensible event order inside a connected linear component, including same-slot cross-signature edges. It does not order disconnected components, isolated events, or events excluded from price-transition linking. Zero receipt-time inversions on linked edges is a consistency check, not proof that the whole tape is complete or that receipt time equals execution time.

## What this changes

1. **Do not use notification receipt order as the authoritative order of entry triggers** when the reserve chain provides a linear order.
2. The next matched timing replay should select eligible triggers by reserve-chain position within each linear component, with explicit abstention when candidate events cannot be ordered across components. Keep the 2s/10s receipt-time window labelled as provisional observation-window eligibility unless chain-time is backfilled.
3. Add transaction-level fee and fee-payer fields directly to every compact TradeEvent as a separate, clearly named metadata pair. This avoids losing fee evidence merely because the detailed raw transaction retention filter rejected a launch.
4. Keep compute-unit and priority-fee details nullable; do not fabricate them from total transaction fees.
5. If historical per-signature fee reconstruction is needed, backfill only the missing signatures with a resumable, cached and rate-limited RPC process after its cost/credit budget is approved. Do not silently issue thousands of RPC calls.

## Reproducibility

The new `analysis/parsed_stream_metadata_coverage_audit.py` reports TradeEvent/raw-transaction coverage, signature-join coverage, transaction-level fee coverage and reserve-chain ordering diagnostics. The archived workflow now runs it on each of the same five sessions and includes the JSON outputs in its artifact.

This audit changes no trading rules. No Session 6 access, new collection, Helius backfill or live execution was performed.
