# Wallet relationship graph: archived session 5 — 2026-12-26

## Purpose

This analysis looks for observable wallet-to-wallet flows, fee-payer relationships and token handoffs. It does not infer common ownership, control or intent from co-activity. Direct transfers are flow evidence; fee-payer mismatches can be relayers or sponsored transactions.

## Reproducibility and coverage

- Builder: \`analysis/build-wallet-relationship-graph.py\`
- Inputs: session-5 TradeEvents and the archived raw-transaction subset.
- Workflow: [Replay existing Pump.fun dataset run 51955532722](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51955532722), artifact ID \`17915017452\`.
- Validation: [run 51955546475](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51955546475), successful.
- This was an offline replay of the existing archive; no new Helius collection calls were made.

| Coverage metric | Result |
|---|---:|
| TradeEvent rows | 10,569 |
| Unique TradeEvent signatures | 10,444 |
| Unique trader wallets | 1,967 |
| Unique traded mints | 3,990 |
| Raw transaction details | 3,372 |
| Raw signatures matched to TradeEvents | 3,312 |
| Raw signature coverage | 31.71% |
| Distinct raw fee payers | 928 |
| Native transfer edges in raw subset | 8,808 |
| Token transfer edges in raw subset | 4,402 |

The raw subset is partial. Missing transfer edges are unknown, not evidence that a wallet had no funding or relationship.

## 1. Native transfers: no pre-first-trade funding edge established

- Zero successful native-transfer events in the raw subset were strictly earlier by slot than the recipient wallet's first observed trade.
- 93 native-transfer events shared the recipient's first observed trade slot; without transaction_index, they remain ambiguous.
- 632 native-transfer events occurred after the recipient's first observed trade.
- Zero pretrade direct transfers from a declared or previously observed creator to a trader were found.

This does **not** prove that traders were not funded by other wallets. The collector only has raw detail for 31.71% of TradeEvent signatures and does not collect full wallet transaction histories. The current archive is not sufficient to answer who funded whom before trading.

## 2. Fee-payer relationships: repeated execution-infrastructure candidates

The raw subset contains 364 fee-payer/trader mismatches, aggregated into 178 fee-payer/trader/mint relationships and 81 distinct fee-payer-to-trader pairs. There are 29 distinct fee-payer addresses and 79 distinct trader wallets in these mismatches. Forty-two pairs appear in at least two distinct signatures; nine appear in at least five. Thirteen of the 29 fee payers also appear as TradeEvent trader wallets elsewhere in the archive.

Examples of repeated patterns (addresses abbreviated here; full addresses are in the CSV):

- Fee payer \`9RegTx…2RcM\` paid for trader \`GcxTEc…i6EX\` across 27 mints and 146 signatures.
- Fee payer \`5HnPQ2…Kvy6\` paid for trader \`HaiRCD…U81j\` across 22 mints and 41 signatures.
- Fee payer \`AKsZjK…7TJ9\` also paid for \`HaiRCD…U81j\` across 22 mints and 31 signatures.
- Fee payer \`FHpcNS…7wCT\` paid for 26 distinct trader wallets across six mints and 47 signatures.
- Fee payer \`AgmLJB…zN51\` paid for 11 trader wallets across two mints and 18 signatures.

These are strong candidates for a shared relayer, fee-sponsorship service, transaction executor or rotating fee-payer infrastructure. They are **not** proof that the traders share an owner. The next test should compare fee-payer behavior with entry timing, instruction composition, buy/sell outcomes and whether the payer also appears as a trader.

## 3. Token transfers: one concrete buy-then-handoff pattern

There are 4,113 token-transfer records involving at least one known trader wallet. Only 24 records have both endpoints among known trader wallets; nine of those are non-self transfers. Eight token-transfer records were strictly earlier by slot than the recipient's first observed trade, and three belong to one wallet pair and mint.

### Observed case

- Sender: \`7JCe3GHwkEr3feHgtLXnmuJ1yB3A7coSeyynxTBgd8k\`
- Recipient: \`8zkNFuz1BQGvJcbvrGYdmnHE9EmsDq7cSpAq8DrUi4wF\`
- Mint: \`HUP4dyTPzhNKnoDt36iGFmQ4hXgzRcM2Jyn4ywgpump\`
- Three token transfers, total 535,726.755799 tokens (six decimals).
- Transfer slots: 486178479, 486179397 and 486179840.
- Recipient's first observed TradeEvent for this mint was a sell at slot 486180039, 199 slots after the last transfer.
- Sender had three buy TradeEvents in the same slots, spending 0.059402999 SOL in total.
- All three transfer records match a decoded \`transfer_checked\` instruction. In each raw transaction, the \`buy_v3\` inner instruction precedes the matching sender-to-recipient \`transfer_checked\` instruction (three of three transactions).

This is a verified buy-then-token-handoff sequence followed by the recipient's first observed action being a sell. It is a useful wallet-intelligence candidate: one wallet acquires tokens and routes them to another wallet that sells. It could represent a delegated execution path, distribution, coordinated wallets or another arrangement. One case does not establish common ownership or a repeatable trading edge.

The generated \`wallet_token_handoff_patterns.csv\` preserves the pair, mint, token amount, transfer slots, recipient's first action and same-transaction instruction-order confirmation.

## Strategy implications

1. **Fee-payer identity is currently the strongest recurring relationship signal.** Treat it as execution-infrastructure intelligence, not an owner label.
2. **Token handoff followed by recipient selling is a promising participant-behavior hypothesis**, but this archive has only one clear pre-first-trade trader-to-trader pattern. It needs replication across independent sessions.
3. **Pretrade native funding cannot be answered from the current raw subset.** A targeted wallet-history backfill is required for a selected cohort of repeated fee payers, traders and token-handoff participants.
4. Keep wallet relationship features point-in-time and compare them against market/flow-only baselines. Do not use future transfers or later creator values as entry-time features.

## Files produced

- \`wallet_trade_profiles.csv\`
- \`pretrade_native_transfer_edges.csv\`
- \`same_slot_native_transfer_ambiguities.csv\`
- \`posttrade_native_transfer_edges.csv\`
- \`creator_to_trader_pretrade_transfer_edges.csv\`
- \`wallet_token_transfer_edges.csv\`
- \`wallet_token_handoff_patterns.csv\`
- \`fee_payer_relationships.csv\`
- \`wallet_relationship_summary.json\`

## Next data requirement

The next targeted collection should follow selected fee-payer/trader pairs and the observed token-handoff wallets beyond the existing TradeEvent signatures, retrieving successful transaction history with slot, signature, native/token transfers, fee payer, decoded instruction indexes and account roles. Keep it as a separate relationship-intelligence dataset; do not contaminate the sixth untouched strategy-confirmation session.

## Addendum — targeted address-history backfill supersedes the raw-subset coverage limitation

The earlier zero-pretrade-native-transfer result in this report was specific to the partial raw-transaction subset (31.71% signature coverage). Targeted \`getTransactionsForAddress\` backfills subsequently found pretrade SOL transfers and a wider funding network. See [the full targeted wallet funding-network report](TARGETED_WALLET_FUNDING_NETWORK_RUN12_2026-12-26.md).

Key corrections and extensions:
- Five direct pretrade SOL transfers to traders were found in the initial targeted cohort (0.050328394 SOL total).
- ARu4 received 0.935281886 SOL across 72 transfers from 54 source addresses before its first observed trade, while also making large outgoing transfers.
- ARu4 sent 1.482952583 SOL to 8EY across four transfers before 8EY's first observed buy.
- ARu4 and EjaQw8 had large two-way flows (32.731119820 SOL from ARu4 to EjaQw8; 0.424047557 SOL returned).
- Agm and FHpc show both fee-payer and direct-transfer relationships with observed traders.

These remain transfer-flow observations, not proof of ownership or intent. The targeted histories are bounded and selected; they are not complete wallet histories.
