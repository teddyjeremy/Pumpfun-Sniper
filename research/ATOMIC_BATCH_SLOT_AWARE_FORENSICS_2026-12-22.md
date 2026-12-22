# Atomic multi-wallet batch forensic review — 2026-12-22

## Scope

Offline analysis of the Dec 21 baseline replay profile and Dec 22 untouched holdout trade-event tape. This is research only. No transactions were sent.

A qualifying batch is a single Solana transaction signature containing at least two distinct non-creator `user` accounts in Pump.fun TradeEvent records, with all observed TradeEvents for that mint/signature being buys and the batch occurring in the first 500ms of the local launch window. This is a decoded multi-user transaction pattern, not proof that the wallets share an owner or coordinated intent.

## What the data actually shows

| Metric | Dec 21 baseline | Dec 22 holdout |
|---|---:|---:|
| Qualifying mints | 15 | 14 |
| Two-buyer batches | 11 | 3 |
| Three-buyer batches | 4 | 6 |
| Four-buyer batches | 0 | 5 |
| Distinct batch buyer wallets | 28 | 41 |
| Wallet appearances | 34 | 44 |
| Wallets appearing in multiple batches | 6 | 3 |

The holdout contains a particularly interesting repeated trio: the same three `user` accounts appear in two different mint transactions, with the same three SOL input amounts repeated in both. That is evidence of a repeated execution pattern. It is not sufficient to establish common ownership, a shared controller, or a causal price effect.

The 14 holdout batch volumes ranged from about 2.15 to 9.02 SOL. The two repeated-batch mints shared the same three buyer accounts and repeated the same total SOL amount (about 3.139 SOL).

## Critical timing correction

The original replay's 0ms result used local confirmed-notification receipt timestamps to order different transactions. Parsed Streams records have slots, but transactionIndex is null in this collection. Receipt order does not establish transaction execution order inside one slot.

For the first subsequent event used as the original replay entry:
- 11 of 13 previously evaluable holdout batches had the candidate entry in the same slot as the batch.
- 14 of 15 baseline batches also had the candidate entry in the same slot.

Those entries cannot be trusted as post-batch entries. The 0ms replay's roughly +13% to +15% mean is therefore not an executable result.

## Slot-conservative replay

A stricter replay was run using only later slots. A slot was eligible only when all observed trade events for that mint in that slot belonged to one signature; within that signature, the final instruction-indexed event was used as the state. Entry was delayed by at least 1, 2, 4, 8, or 16 slots after the batch. Assumptions remained $1 stake, SOL=$58, 65,000 lamports per transaction, +8% TP / -5% SL, and last unambiguous later-slot state as the time exit. This still is not an executable fill model.

| Minimum slot delay | Baseline n | Baseline mean | Baseline median | Baseline positive | Holdout n | Holdout mean | Holdout median | Holdout positive |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 15 | -5.34% | -11.06% | 20.0% | 11 | +8.86% | -10.49% | 18.2% |
| 2 | 15 | -6.77% | -11.42% | 20.0% | 11 | +9.24% | -10.48% | 18.2% |
| 4 | 15 | -3.53% | -9.38% | 26.7% | 10 | +13.71% | -8.46% | 20.0% |
| 8 | 15 | -6.09% | -9.72% | 20.0% | 9 | +9.38% | -16.17% | 22.2% |
| 16 | 14 | -7.46% | -8.72% | 14.3% | 8 | +17.21% | -10.61% | 25.0% |

The holdout means are misleading: only two holdout batches were positive in the +1 through +16 slot tests. One large winner dominates the mean. The median remained negative at every tested delay. The baseline was negative at every tested delay. This is not cross-session evidence of a robust strategy.

## Wallet intelligence

The repeated trio in the holdout is a useful lead for future analysis, but the sample is too small to infer ownership. The next collection should test:
- whether the same wallet sets recur across independent mints;
- whether their buy sizes and instruction ordering repeat;
- whether those wallets are funded by common sources or share transaction fee-payer / funding patterns, if independently available;
- whether their batches are followed by later-slot net buying, rather than merely a short-lived price jump;
- whether creator accounts recur as buyers in other launches.

Do not label a wallet cluster as insider-controlled without funding or control evidence.

## Collection/replay requirements for the next 30-minute sample

1. Keep the first-10-second boundary and exclude Mayhem mode.
2. Preserve signature, slot, transactionIndex when supplied, instructionIndex, innerInstructionIndex, user, creator, buy/sell direction, SOL/token amounts, all reserve fields, fee fields, and receipt timestamp for every compact TradeEvent.
3. Preserve full raw transaction records for every transaction containing two or more distinct user accounts in same-mint Pump buy TradeEvents during the first 500ms, even if the launch fails the ordinary early screen. Preserve the transaction's fee payer and complete account-key representation.
4. Do not infer transaction order within a slot when transactionIndex is absent. Treat those states as ambiguous.
5. Report same-slot and later-slot replay separately. Use later-slot entries as the primary conservative test, and test several slot delays.
6. Keep the next 30-minute sample untouched. Do not tune buyer-count, volume, or wallet-overlap thresholds against it and then call it validation.

## Decision

The multi-wallet same-signature batch is a real, observable transaction structure and a reasonable research feature. Its apparent immediate-entry advantage does not survive the timing audit. Slot-aware replay has negative medians in both sessions and poor positive rates. Do not deploy this as a strategy. The next 30-minute sample should be a fresh validation of batch recurrence, wallet reuse, and post-batch later-slot behavior—not a threshold-optimization exercise.
