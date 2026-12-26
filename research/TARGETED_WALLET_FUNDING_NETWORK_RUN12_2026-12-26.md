# Targeted wallet funding network: run12 historical backfill — 2026-12-26

## Scope and method

This investigation expanded beyond raw transactions attached to TradeEvent signatures. It used Helius \`getTransactionsForAddress\` full transaction history for selected wallets, bounded to the slot windows in the target JSON files, then decoded System Program transfers and SPL Token transfer instructions. The full transaction responses include \`transactionIndex\`, allowing deterministic ordering across transactions in the same slot.

This is historical backfill for collection session \`2026-12-26T11-13-48-438Z\`, not a new live collection and not the sixth strategy holdout.

## Reproducible runs

- Initial 11-wallet pretrade history: [backfill run 51956407275](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51956407275), artifact \`17914638271\`.
- Initial transfer analysis: [run 51957055688](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51957055688), artifact \`17915682140\`.
- Counterparty follow-up (FPr, 3Xt, ARu4): [backfill run 51957288145](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51957288145), artifact \`17915501720\`.
- Counterparty analysis: [run 51957415130](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51957415130), artifact \`17915622894\`.
- Funding-source/recipient follow-up (EjaQw8, E25R3, 8EY, 6o29): [backfill run 51957751573](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51957751573), artifact \`17915439416\`.
- Funding-network analysis: [run 51958007588](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51958007588), artifact \`17915248822\`.
- The Python validation workflow passed after adding the index builder and transfer decoder.

The analysis is reproducible with:
- \`analysis/build-wallet-history-index.py\`
- \`analysis/analyze-targeted-wallet-history.py\`
- \`tests/test_targeted_wallet_history.py\`

## 1. Pretrade SOL transfers to observed traders

The first targeted history cohort found five direct pre-first-trade SOL transfers, four sender/recipient pairs, totalling 0.050328394 SOL:

| Sender | Recipient | Transfers | Total SOL | Recipient first observed buy | Last transfer lead |
|---|---|---:|---:|---:|---:|
| AgmLJB…zN51 | DedCS3…DHbQa | 2 | 0.020000000 | slot 486177852 | 4,978 slots |
| ARu4n5…5SZn | DedCS3…DHbQa | 1 | 0.001855569 | slot 486177852 | 2,972 slots |
| FHpcNS…7wCT | FPrWHs…febNs | 3 | 0.046703075 | slot 486179741 | 1 slot |
| FHpcNS…7wCT | 3XtNJq…DYm4 | 1 | 0.013560475 | slot 486177215 | 2 slots |

The FPr follow-up established three FHpc transfers totalling 0.046703075 SOL, with the final transfer immediately preceding the first observed buy. The first cohort had captured only one of those three transfers.

Agm is especially notable:
- It directly sent 0.02 SOL to Ded.
- It paid the transaction fee for an additional ARu4-to-Ded transfer.
- It also paid fees on Ded's later TradeEvent transactions across two mints.
- Agm is not itself a TradeEvent trader in this session, but it appears as a fee payer for multiple trader wallets.

FHpc is also a non-TradeEvent trader in this session. It appears as a fee payer for 26 trader wallets across six mints and directly transferred SOL to FPr and 3Xt before their first observed buys. This is consistent with a funding or execution-support role, but does not establish ownership.

## 2. ARu4 is a high-connectivity transfer hub, but its purpose is unresolved

ARu4 is a TradeEvent trader (24 events across nine mints in this session), not a declared launch creator or observed TradeEvent creator.

The follow-up history found:
- 54 distinct source addresses sent 72 native transfers totalling 0.935281886 SOL to ARu4 before its first observed TradeEvent (slot 486177014).
- None of those 54 source addresses appeared as a TradeEvent user, declared creator/observed creator, or fee payer in this session's indexed cohort.
- The two largest source addresses contributed 0.424047557 SOL (three transfers) and 0.180750737 SOL (one transfer). Together they account for about 64.7% of the observed inbound amount.
- ARu4 also sent SOL to other wallets before its own first observed trade. This is not a one-way deposit pattern.

### Larger two-way flows

The third backfill exposed flows that the initial trader-only graph did not include because the counterparties were not TradeEvent traders:

- ARu4 sent 32.420794346 SOL and 0.310325474 SOL to EjaQw8 (32.731119820 SOL total) in two transfers.
- EjaQw8 later sent 0.424047557 SOL back to ARu4 in three transfers.
- E25R3 received 21.267545725 SOL from Dii6, then sent 0.180750737 SOL to ARu4.
- EjaQw8 and E25R3 were not TradeEvent users or creator values in this session.

These are large two-way and upstream flows. They could represent treasury movements, payments, service relationships, exchange activity or another arrangement. The data does not establish their purpose. In particular, the earlier 0.935 SOL of inbound transfers to ARu4 is not a complete accounting of ARu4's funding or balance history.

## 3. ARu4 funded 8EY before its first observed buy

The third backfill found four direct transfers from ARu4 to 8EY:

| Slot | SOL |
|---:|---:|
| 486167620 | 0.377457054 |
| 486170092 | 0.282858595 |
| 486174129 | 0.260053738 |
| 486176460 | 0.562583196 |
| **Total** | **1.482952583** |

8EY's first observed TradeEvent was a buy at slot 486176920, spending 0.474932109 SOL. The final transfer was 460 slots before that buy; all four transfers were before its first observed trade.

This is a strong pretrade funding relationship. It does not prove that all transferred SOL was used for the first buy, nor that ARu4 and 8EY share an owner.

## 4. Additional transfer routing and sponsor evidence

- ARu4 sent 0.001855569 SOL to 6o29 before 6o29's first observed buy.
- Agm paid the fee for that transaction.
- The same transaction also contained a 6o29-to-AaVk transfer of the same amount, but its top-level instruction occurs before the ARu4-to-6o29 inner transfer. It is therefore **not** evidence that 6o29 forwarded the newly received amount; the instruction order prevents that conclusion.
- ARu4 sent 0.001855569 SOL to Ded in another transaction sponsored by Agm.
- The 7JCe-to-8zk token handoff remains a separate observed pattern: three transfers totalling 535,726.755799 tokens; the sender's \`buy_v3\` instruction preceded each matching \`transfer_checked\`; the recipient's first observed action on that mint was a sell.

## What this establishes — and what it does not

Established:
1. There are direct, slot-ordered pretrade SOL transfers to multiple observed trader wallets.
2. Agm and FHpc appear as non-trader fee-payer/funding participants in several of these relationships.
3. ARu4 participates in a complex multi-counterparty network with both large inflows and large outflows.
4. The HUP4 token handoff is a confirmed buy-then-transfer sequence followed by a recipient sell.

Not established:
- Common ownership, control, beneficial ownership or intent.
- Whether a transfer is trading capital, a fee/rent top-up, repayment, service payment or another purpose.
- A profitable strategy edge or predictive value at entry time.
- Complete wallet histories. The backfills are bounded slot windows and selected address cohorts. Some high-activity wallets reached the 1,000-transaction page limit; token-owner mapping also remains incomplete for some instructions.

## Next research

1. Test whether Agm/FHpc/ARu4 relationship patterns recur in another independent session, using only information available before each candidate entry.
2. Build point-in-time features for direct pretrade funding, funder diversity, fee-payer reuse, transfer-to-first-buy lag and token handoffs.
3. Compare those features against market-only and flow-only baselines; do not promote wallet relationships without incremental out-of-sample lift.
4. Preserve the sixth session as untouched confirmation. This backfill is historical participant-intelligence research only.