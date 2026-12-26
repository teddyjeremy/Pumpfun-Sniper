# Archived TradeEvent metadata coverage audit — 2026-12-26

## Status

Completed offline audit of the four archived collection artifacts used by the dynamic walk-forward. No Helius requests or new collection were made.

| Session | Collection run | TradeEvent rows | Unique mints | Raw transaction rows | TradeEvent rows matched in raw subset | Raw subset coverage |
|---|---:|---:|---:|---:|---:|---:|
| Dec 22 14:35 | 51083999841 | 2,757 | 411 | 2,118 | 1,262 | 45.8% |
| Dec 22 16:19 | 51107721959 | 1,981 | 324 | 2,955 | 995 | 50.2% |
| Dec 22 17:19 | 51121288970 | 2,895 | 445 | 3,394 | 1,202 | 41.5% |
| Dec 25 07:51 | 51750382583 | 6,220 | 278 | 1,599 | 1,650 | 26.5% |
| **Total** | — | **13,853** | **1,458 session-mint appearances** | **10,066** | **5,109** | **36.9%** |

The raw transaction subset is selected by the collector's detailed-transaction policy. It is not a random or complete sample, so instruction counts from it must not be treated as full-session prevalence.

## 1. Metadata completeness in the compact TradeEvent tape

All 13,853 rows had non-null values for:
- `fee_basis_points`
- `creator_fee_basis_points`
- `buyback_fee_basis_points`
- `quote_transfer_fee`
- generic `instruction_name`

However, the following fields were absent or null in all 13,853 historical rows:
- `trade_instruction_name`
- `quote_mint`
- `virtual_quote_reserves`
- `real_quote_reserves`
- `transaction_index` (the field was present in the schema, but every value was null)
- `block0_fee`
- `cashback`
- `holder_rewards`

The generic `instruction_name` value was `TradeEvent` on every row. It identifies the event record, not the outer Pump instruction variant that caused it. Consequently, the compact historical tape cannot be grouped reliably by `buy`, `buy_v2`, `buy_v3`, `sell_v2`, and other instruction variants.

The lack of a non-null transaction index means exact cross-signature ordering within a slot cannot be recovered from these records alone. The reserve graph can establish exact reserve-state continuity, but same-slot chronological order remains uncertain where multiple events could follow the same state.

## 2. Observed protocol and creator fee schedule

The combined fee is calculated as protocol `fee_basis_points` plus `creator_fee_basis_points`. Across all 13,853 TradeEvents:

| Protocol + creator bps | Combined bps | Events |
|---:|---:|---:|
| 95 + 30 | 125 | 12,853 |
| 195 + 30 | 225 | 701 |
| 95 + 100 | 195 | 238 |
| 0 + 30 | 30 | 41 |
| 0 + 100 | 100 | 13 |
| 195 + 100 | 295 | 4 |
| 95 + 0 | 95 | 2 |
| 0 + 50 | 50 | 1 |
| **Total** | — | **13,853** |

There are **943 events (6.8%) above 125 combined bps**. The event-fee replay therefore must continue to use the fee schedule on each individual entry and exit event; applying one flat 125-bps assumption would still misprice a material minority of the historical tape.

The buyback fee field is present, but buyback allocation is a subset of the protocol fee and must not be added again as an independent fee. `quote_transfer_fee` is non-zero on 17 rows across the first three sessions; because quote-mint metadata is absent, its denomination and correct conversion cannot be inferred safely from this tape.

The 1%-slippage event-fee walk-forward resolved 68 attempts, all with 125 bps on entry and exit. This does not mean every event in the four sessions used 125 bps; the broader tape contains 943 events with higher combined fee schedules.

## 3. Quote-only event candidates

The audit found events with:
- `sol_amount = 0`
- positive `quote_amount`
- zero `virtual_sol_reserves`

| Session | Quote-only candidate rows | Mints with quote-only rows | Such mints with no valid SOL-reserve event in that session |
|---|---:|---:|---:|
| Dec 22 14:35 | 130 | 59 | 59 |
| Dec 22 16:19 | 226 | 84 | 84 |
| Dec 22 17:19 | 163 | 76 | 76 |
| Dec 25 07:51 | 51 | 27 | 27 |
| **Total** | **570** | **246 session-mint appearances** | **246** |

These are **non-SOL quote candidates**, not confirmed quote-asset classifications: the old tape does not retain `quote_mint` or quote reserve values. None of these candidate mints has a valid SOL-reserve transition elsewhere in its corresponding session tape. Keep them outside the SOL curve replay until quote denomination and quote reserves are decoded.

## 4. What the selected raw transaction subset tells us

The raw transaction files contain parsed Pump instructions for only 5,109 of the 13,853 compact TradeEvent rows (36.9% overall). The selected subset includes examples of:
- `buy`
- `buy_v2`
- `buy_exact_sol_in`
- `buy_exact_quote_in_v2`
- `sell`
- `sell_v2`
- `sell_v3`
- `buy_v3`

Across the four raw subsets, the observed counts include 1,303 `sell`, 1,281 `buy_exact_sol_in`, 975 `buy_exact_quote_in_v2`, 830 `sell_v2`, 508 `buy`, 197 `buy_v2`, 14 `sell_v3`, and one `buy_v3`. These counts include only selected raw transactions and are not full-session instruction frequencies. In particular, the single `buy_v3` example does not establish that the newer variant was rare in the full stream.

## 5. Collector changes already present on main

The current `collector/parsed-stream.mjs` now attempts to preserve:
- transaction index when the notification supplies it;
- outer Pump instruction name via `trade_instruction_name`;
- quote mint and virtual/real quote reserves;
- protocol, creator, buyback, cashback, holder-reward, Block0 and quote-transfer fee fields.

The Parsed Streams payload may still omit transaction index. The collector correctly retains null rather than inventing an order. The older four artifacts predate the new compact fields and cannot be retroactively repaired by changing the collector.

A reproducible script was added at `analysis/archived_tradeevent_metadata_audit.py`. It accepts repeated `--session NAME=DIR` inputs with `trade_events.jsonl` and optional `raw_transactions.jsonl` files and emits JSON coverage summaries.

## 6. Research decisions

1. Do not infer transaction order within a slot when `transaction_index` is null.
2. Do not infer the quote mint from zero SOL amount alone. Keep all 570 historical candidates outside SOL strategy labels.
3. Do not assume a uniform 125-bps fee. Use per-event protocol + creator fee fields; keep other fee components and network costs explicit.
4. Do not use the selected raw-transaction subset to estimate instruction-variant prevalence.
5. Preserve the current collector's richer fields and validate their non-null coverage on a future session.
6. Do not spend more collection credits merely to repeat the four-session strategy replay. A future bounded collection should be used specifically to validate the new metadata and instruction allowlist.

## Next step

The next collection, when authorized, should be a bounded parsed-stream session with full compact TradeEvent capture. Its acceptance checks should report non-null coverage for `trade_instruction_name`, `quote_mint`, quote reserves and transaction index, plus per-instruction counts and quote-only cohorts. If transaction index remains null, document that as a provider limitation and keep reserve continuity separate from chronological ordering.

No strategy is approved. No live trading or wallet signing is enabled.
