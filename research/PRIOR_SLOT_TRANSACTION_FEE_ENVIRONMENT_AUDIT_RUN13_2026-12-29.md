# Prior-slot transaction-fee environment audit — Run13, 2026-12-29

## Scope and source

Offline audit of the already archived Run13 Parsed Streams artifact from workflow run 52148521337, joined to the paired decision dataset from run 52569037290. No RPC calls, new collection, wallet signing, or live execution.

The compact TradeEvent tape contains 43,157 rows and 42,960 unique transaction signatures. The collector explicitly repeats transaction-level metadata on each TradeEvent emitted by one signature; all fee statistics below deduplicate by signature.

## Exact transaction-fee metadata

- 43,157/43,157 TradeEvent rows contain `transaction_fee_lamports`.
- 42,960 unique signatures have one valid fee and one consistent slot.
- 70 signatures have repeated TradeEvent rows; there are 197 rows beyond one row per signature.
- Zero signatures have conflicting fee values or conflicting slots.
- All 43,157 rows contain a transaction fee payer.
- Transaction compute units consumed are null throughout this artifact. Do not infer compute-unit price or priority fee from total transaction fee.
- The source field is transaction-level metadata repeated per TradeEvent, not a strategy-specific order quote.

Unique-signature fee distribution (lamports):

| Statistic | Value |
|---|---:|
| Minimum | 5,000 |
| P50 | 18,449 |
| P90 | 529,292 |
| P95 | 1,005,000 |
| P99 | 5,005,000 |
| Maximum | 1,950,525,000 |

The tail is very large. Do not cap, winsorize, or replace high values without a separate, predeclared data-quality rule. A high fee may reflect a genuinely expensive transaction, a provider anomaly, or an exceptional transaction; this audit does not classify the cause.

## Strictly prior fee environment

For each of the 41,966 paired Run13 decisions, the audit selected unique transaction signatures in the latest 32 distinct slots strictly before the decision slot. Same-slot and future transactions were excluded.

- 41,960/41,966 decisions had at least five prior fee observations.
- Six early decisions abstain because the prior sample was insufficient.
- Median prior sample count: 185 signatures.
- P90 prior sample count: 291 signatures.
- Median per-decision prior p50: 17,951 lamports.
- Median per-decision prior p90: 505,000 lamports.
- P90 across per-decision prior p90 estimates: 972,646 lamports.

The paired decision stake is 17,241,379 lamports (the historical $1 stake assumption at the replay's $58/SOL conversion). Applying the same prior percentile to both hypothetical transaction legs gives the following **sensitivity proxy**, not an execution quote:

| Fee environment | Median round-trip share of $1 stake | P90 across decisions |
|---|---:|---:|
| Prior p50 on each leg | 0.208% | 0.629% |
| Prior p90 on each leg | 5.858% | 11.283% |

This shows why small-stake scalping is sensitive to fee conditions. It does **not** establish that the bot would pay these amounts: the observed signatures belong to other market participants and may have different transaction instructions, compute requirements, priority bids, account creation, and routes. This diagnostic must not populate `network_fee_entry_lamports` or `network_fee_exit_lamports` in the approved execution-cost contract, and it must not authorize an entry.

## Pump fee schedule and other fee fields

Protocol and creator fee basis points are present on all 43,157 rows. The most common pair is 95 protocol + 30 creator bps (41,581 rows). Other observed pairs include 0+30, 195+30, 0+100, 95+100, 0+98, 95+0, 195+100, and 95+98.

Keep protocol and creator fee basis points separate and bind them to the exact event. The buyback basis-point field is an allocation share, not an additional fee to add on top of protocol/creator fees. Do not double-count buyback allocations.

Additional fields are present, but their correct strategy accounting is not established by this audit:
- `block0_fee` is non-zero on 624 rows.
- `holder_rewards` is non-zero on 6,424 rows.
- `quote_transfer_fee` is non-zero on 8 rows.
- `cashback` and `cashback_fee_basis_points` are zero on all rows.
- `buyback_fee_basis_points` is 5,000 on all rows.

The quote mint is the native SOL system-program identifier on 41,966 rows. The remaining 1,191 rows have other quote mints and must not be silently treated as SOL-denominated curve events. Quote transfer fees require quote-mint-aware denomination and instruction accounting.

## Decision

1. Preserve exact historical transaction fee observations as telemetry only.
2. Add a strictly prior, signature-deduplicated fee-environment diagnostic to readiness output. It reports p50/p90 and fee-share sensitivities but explicitly marks `strategy_order_fee_estimate=false`, `execution_cost_evidence_complete=false`, and `entry_authorization=false`.
3. Keep actual strategy-order fees unknown until the strategy's transaction shape, compute budget, priority-fee quote, route, and account-creation requirements are measured or quoted.
4. Keep protocol/creator fees separate from network transaction fees.
5. Keep non-SOL quote mints outside the SOL curve strategy until a quote-specific model is implemented and validated.
6. Do not convert these fee environment statistics into a live fee assumption or change entry/exit rules on this single archive.

No strategy is approved by this audit. The existing integrated policy remains fail-closed.
