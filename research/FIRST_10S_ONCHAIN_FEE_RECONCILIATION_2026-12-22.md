# First-10s On-Chain Fee Reconciliation — 2026-12-22

## Purpose

Replace the blanket round-trip cost assumption with fees observed in the actual Pump.fun TradeEvents and raw Solana transaction records. This is a cost audit, not a trading recommendation or proof of strategy profitability.

Sources: existing Mayhem-excluded Dec 21 reconstructed tape and Dec 22 compact TradeEvents/raw transaction capture. No new collection was performed.

## 1. Trade fee fields reconcile to two observed schedules

For external trades with positive SOL amounts in the first 10 seconds:

| Session | Fee basis points | Events | Buys | Sells | SOL volume | Protocol fee | Creator fee | Combined |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Dec 21 | 95 | 6,797 | 3,928 | 2,869 | 4,742.926 | 0.95% | ~0.30% | ~1.25% |
| Dec 21 | 195 | 495 | 487 | 8 | 616.863 | 1.95% | 0.30% | 2.25% |
| Dec 22 | 95 | 1,056 | 622 | 434 | 711.738 | 0.95% | ~0.30% | ~1.25% |
| Dec 22 | 195 | 133 | 133 | 0 | 121.052 | 1.95% | 0.30% | 2.25% |

Amounts are SOL-denominated TradeEvent volume, not wallet deposits inclusive of every account-rent or network cost.

The official Pump.fun fee schedule published 7 December 2026 lists 0.95% protocol + 0.30% creator = 1.25% standard bonding-curve fees. It also documents a Block0 fee added to the protocol fee, at 1% as of that date. The observed 195-bps protocol field plus 30-bps creator field therefore reconciles to 2.25% total. The 95-bps field plus 30-bps creator field reconciles to 1.25%.

In the Dec 21 full decoded TradeEvents, all 495 external 195-bps events had an explicit `block0_fee` equal to approximately 1% of trade amount. All 95-bps external events had `block0_fee=0`. In Dec 22, all 133 external 195-bps events were in the launch slot; the compact TradeEvent export does not expose the separate `block0_fee` field.

**Important anomaly:** same-slot events are not a safe substitute for reading the fee fields. There were also 103 Dec 21 and 68 Dec 22 external 95-bps events sharing the recorded launch slot. The model must use the observed fee fields; the same-slot/95-bps cases need a separate raw-instruction audit before inferring why Block0 was not reflected.

### Do not double-count buyback fee

For both sessions, the recorded `buyback_fee` was approximately 50% of the `fee` field. It is a share/subset of the protocol fee in these records, not an additional fee to add on top of `fee + creator_fee`. Adding it again would overstate costs.

## 2. What this means for round-trip assumptions

For an ordinary 95-bps entry and 95-bps exit, the observed protocol + creator fee rates are approximately 1.25% on each side. A 2.5-percentage-point round-trip deduction is a reasonable first-order approximation for that fee-only case, but it is not exact and does not include curve impact, priority fees, failed execution or other interface charges.

For a 195-bps Block0 entry followed by a normal 95-bps exit, the fee-only rate is approximately 2.25% + 1.25% = 3.50 percentage points before compounding. If both sides are Block0-priced, it is approximately 4.50 percentage points. Use each trade's actual fee fields rather than a fixed cost.

For a more consistent proportional calculation, with gross price ratio (G=P_{exit}/P_{entry}), entry fee (f_b), and exit fee (f_s), the simplified net return is:

[
R_{net}=G\frac{1-f_s}{1+f_b}-1
]

This assumes the entry fee is an additional cost on the quote amount and the exit fee is deducted from proceeds. It remains an approximation until the exact instruction-level quote path is reconstructed.

Pump.fun also documents a 0.45% platform fee for trades placed through its web/mobile apps (0.40% where a referral code applies), in addition to protocol/creator fees. It says that fee does not apply when accessing the contracts through Terminal or a third-party interface. The captured on-chain TradeEvent data does not identify the trading interface, so this platform fee is not included in the calculations above and must be modeled as a separate scenario if applicable.

## 3. Raw Solana transaction network fees

The Dec 22 raw transaction file matched 412 first-10s external-trade transactions:

| Transaction group | Transactions | Median recorded network fee | Mean | Fee payer was an external buyer |
|---|---:|---:|---:|---:|
| One external buyer | 398 | 0.000065 SOL | 0.0001584 SOL | 389 |
| Multiple external buyers | 14 | 0.000915 SOL | 0.0006161 SOL | 14 |

All 14 multi-buyer transactions had the recorded fee payer among the participating external buyers. Several repeated three-wallet transactions used a 900,000 compute-unit limit and 1,000,000 micro-lamports per compute unit; their recorded network fee was 0.000915 SOL.

Network fees are charged once per transaction to the fee payer, not independently to every TradeEvent participant. For a multi-wallet transaction, do not allocate that fee equally unless the cost-sharing arrangement is known. The payer's observed network cost is real; who ultimately bears it economically is not established by the transaction alone.

The 14 multi-buyer sample is small and should not be treated as a universal atomic-batch fee benchmark.

## 4. Repricing the frozen Strict Early Impulse v0.3 in-sample replay

The original Dec 21 replay had 9 screen passes and 8 entry-eligible launches. Re-running the same 8 paths using each entry and exit TradeEvent's recorded `fee_basis_points + creator_fee_basis_points` rather than subtracting a flat 2.5 percentage points gave:

| Metric | Flat 2.5pp proxy | Proportional observed-fee model |
|---|---:|---:|
| Entries | 8 | 8 |
| Mean net return | +17.96% | +17.48% |
| Median net return | +17.81% | +17.34% |
| Positive | 7/8 (87.5%) | 7/8 (87.5%) |
| TP / SL | 7 / 1 | 7 / 1 |
| Sum of $1 notional return proxies | +$1.437 | +$1.399 |

All eight simulated entry and exit events had 95-bps protocol + 30-bps creator fees. Thus the old 2.5pp fee proxy was directionally close for these specific paths. It did not materially change the in-sample conclusion.

Delay sensitivity with the proportional observed-fee model:

| Additional delay | Entries | Mean net | Median net | Positive |
|---|---:|---:|---:|---:|
| 0 ms | 8 | +17.48% | +17.34% | 87.5% |
| 100 ms | 8 | +15.52% | +16.21% | 87.5% |
| 250 ms | 8 | +2.55% | +13.52% | 75.0% |
| 500 ms | 7 | +11.89% | +13.49% | 85.7% |

This remains an eight-entry in-sample result from one session. It is not independently validated; the frozen screen passed 0/323 normal-mode launches in the Dec 22 holdout. Spot-mark exits are not guaranteed fills, and the model still lacks fixed-$1 curve quotes, priority fees for every entry/exit, sellability and failure handling.

## 5. Research decisions

1. Replace the blanket 2.5pp fee assumption with per-event protocol + creator fee fields wherever available.
2. Treat the 195-bps group as a 2.25% total fee event; do not add `buyback_fee` a second time.
3. Keep network transaction fee separate from trade fees and charge it to the actual fee payer.
4. Add a separate platform-fee scenario only where the execution interface incurs it.
5. Investigate same-slot 95-bps events from raw instructions; do not infer Block0 solely from slot equality.
6. Do not promote Strict Early Impulse: its independent holdout remains 0/323. Correcting the fee model does not solve the replication failure.
7. Do not promote atomic-batch copying. Its transaction-level network costs and delayed-entry failure remain important execution warnings, not evidence of a profitable signal.

## Data limitations

- Dec 21 source: `reconstructed_tape.jsonl`; Dec 22 sources: `trade_events.jsonl`, `launches.jsonl`, and `raw_transactions.jsonl`.
- Mayhem-mode trades excluded; only successful trades with positive SOL amounts and first-10s receipt-time windows included.
- Dec 22 raw transaction file is a subset of all compact TradeEvent signatures (412 matched external-trade transactions); network-fee summaries are therefore not full-session estimates.
- Parsed Streams receipt timestamps are not chain execution timestamps; transaction_index is unavailable.
- The fee calculation is not a full executable $1 quote model. Curve impact, priority fees for every event, failed transactions, sellability, rent/account costs and any third-party interface charges remain outside the simulation.
