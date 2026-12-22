# First-10s Atomic Multi-Wallet and Wallet-Choreography Audit — 2026-12-22

## Executive finding

A stronger form of wallet coordination appears in the existing datasets: **one Solana transaction signature can contain multiple Pump.fun buy instructions, each using a different external `user` wallet**. This is materially stronger evidence of joint execution than two wallets merely appearing in the same slot or within a few milliseconds.

The pattern is real in both sessions, but **it is not yet a tradable edge**. Post-batch spot prices often rise, yet the apparent opportunity deteriorates sharply when entry is delayed by even 100ms. The Dec 21 and Dec 22 latency tests do not produce a replicated positive result.

Mayhem-mode launches are excluded. No new Helius collection was performed.

## 1. Detection and verification

A multi-wallet atomic transaction is defined here as:
- one transaction signature;
- one mint;
- at least two distinct external `TradeEvent.user` addresses, excluding the recorded creator;
- each external user has a buy or sell TradeEvent in that same signature.

Counts across the first 10 seconds:
| Session | Signatures with ≥2 distinct external users | All-buy transactions | Other direction mix |
|---|---:|---:|---:|
| Dec 21 | 23 | 22 | 1 all-sell |
| Dec 22 | 23 | 22 | 1 all-sell |

All 23 per session concern one mint per signature. The Dec 22 raw-transaction records verified six repeated three-wallet batch signatures: each of the three Pump `buy_exact_sol_in` instructions had a distinct `user` account marked `isSigner=true`. These transactions used ordinary Pump buy instructions; the six verified examples did not require a custom batch-router program.

This proves multiple distinct wallet signers participated in one atomic transaction. It does **not** prove common ownership, common funding, insider status, or who organized the transaction.

## 2. Early atomic batch vs ordinary dispersed buying

For this comparison, the signal must occur within the first 500ms:
- **Atomic:** at least two distinct external buyers trade in the same transaction. Signal price is the final instruction's post-trade mark within that transaction, using instruction order.
- **Dispersed:** at least two distinct external buyers appear in separate transactions. Signal is the second distinct buyer's mark; cases where the first two buyers share the same receipt timestamp are excluded because cross-transaction ordering is unknown.
- Forward price marks must have a strictly later receipt timestamp than the signal.

| Session | Signal type | n | Median signal time | Median post-signal last-mark return | Mean | Positive | Median MFE | Median MAE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Dec 21 | Atomic | 15 | 1ms | +23.42% | +37.98% | 73.3% | +95.67% | +4.01% |
| Dec 21 | Dispersed | 120 | 24ms | +0.05% | +17.73% | 50.8% | +23.78% | -10.82% |
| Dec 22 | Atomic | 14 | 0ms | +10.53% | +19.87% | 92.9% | +17.47% | +4.73% |
| Dec 22 | Dispersed | 32 | 20.5ms | +2.95% | +10.99% | 59.4% | +5.67% | -3.15% |

This is a promising **descriptive association**: the atomic group has better post-signal mark behaviour in both sessions. But the samples are small, the cohorts are not matched for volume or market activity, and the signal price is already after all buys in the atomic transaction. It cannot be read as an executable return.

## 3. Execution-delay test

To test whether there is still room after the batch:
- use only atomic batches detected within 500ms;
- enter at the first observed price mark strictly later than the batch receipt timestamp and at or after the requested extra delay;
- if several marks share the entry timestamp, use the lowest mark as a conservative entry proxy;
- exit at +8%, -5%, or the last mark by launch second 10;
- deduct 2.5 percentage points as a simplified round-trip cost proxy.

| Extra delay after batch | Dec 21 n | Dec 21 mean net | Dec 21 median | Dec 21 positive | Dec 22 n | Dec 22 mean net | Dec 22 median | Dec 22 positive |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Next observed mark | 15 | +3.8% | +5.5% | 86.7% | 14 | -1.0% | -1.8% | 35.7% |
| 100ms | 15 | -2.3% | -7.5% | 40.0% | 13 | -4.9% | -7.5% | 7.7% |
| 250ms | 15 | -3.2% | -7.5% | 33.3% | 13 | -4.9% | -7.5% | 7.7% |
| 500ms | 15 | -2.3% | -7.5% | 40.0% | 13 | -2.9% | -5.4% | 23.1% |
| 1,000ms | 15 | -3.7% | -7.5% | 26.7% | 10 | -2.6% | -3.0% | 20.0% |

At 100ms, both sessions are negative. The next-observed-mark row is not a true zero-latency fill; it is simply the first later mark available in the tape. No actual order, curve quote, or execution was simulated.

**Interpretation:** atomic multi-wallet buying may identify a launch whose price is already moving, but the signal appears to be consumed very quickly. Copying the batch after observing it is not validated.

## 4. Repeated wallet choreography inside Dec 22

Three repeated three-wallet groups stood out. They repeatedly submitted same-mint atomic buys using exactly the same per-wallet SOL amounts across multiple launches.

### Group A — repeated on three launches
- Three wallets.
- Same per-wallet buy sizes on each launch: 0.782396 SOL, 0.782396 SOL, and 0.584841 SOL.
- Total per launch: approximately 2.149633 SOL.
- Batch receipt times: 0ms, 3ms, and 0ms.
- The same group appeared on three launches with three different recorded creators.

### Group B — repeated on the same three launches
- Three different wallets.
- Same per-wallet buy sizes on each launch: 0.963325 SOL, 0.682641 SOL, and 0.743276 SOL.
- Total per launch: approximately 2.389242 SOL.
- Batch receipt times: 4ms, 14ms, and 1ms.
- This second group appeared in the same three launches as Group A, shortly after Group A's batch.

The two groups share no wallet addresses. Their repeated presence on the same three mints is evidence of repeated, highly templated participation; it is not proof that the groups share an owner or are acting for the creators.

After the first atomic batch, those three launches had last-mark returns of approximately +55.6%, +11.6%, and +13.3% by the end of the observed 10-second window. However, at a 100ms delayed entry proxy, only one of the three reached the +8% target; two hit the -5% stop. The large early movement was not reliably capturable after observation.

### Group C — repeated small batch on six launches
- Three wallets.
- Same per-wallet amounts on all six launches: 0.079012 SOL, 0.059259 SOL, and 0.059259 SOL.
- Total per launch: approximately 0.197531 SOL.
- Appeared at 0ms on six launches with six different recorded creators.
- None of these three wallets sold within the observed first 10 seconds on those launches.

The six post-batch last-mark returns were approximately +8.9%, +1.2%, +2.2%, -0.1%, +3.3%, and +9.4%. Median post-batch MFE was about +8.8%. This repeated low-size pattern is not strong enough to justify following.

For all three repeated groups, the member wallets had no observed sells during the first 10 seconds on the launches listed. This only describes the captured window; it says nothing about later exits.

## 5. Cross-session wallet history: copy the wallet or fade it?

Across the two sessions:
- 71 external wallets seen in Dec 21 also appeared as external buyers in Dec 22.
- Those wallets generated 206 Dec 22 wallet-launch appearances.
- Other Dec 22 external wallets generated 439 appearances.

The returning-wallet cohort entered later:
| Metric | Seen in Dec 21 | New to Dec 21 sample |
|---|---:|---:|
| Median first-buy time | 2,455ms | 896ms |
| Median first-buy size | 0.202 SOL | 0.384 SOL |
| Sold at least once within first 10s | 34.0% | 21.9% |
| Median buy-to-last-mark return | +0.02% | +3.83% |
| Positive buy-to-last-mark outcomes | 45.6% | 60.4% |

The returning wallets were later and more likely to sell within the short window. Across the atomic-batch participants themselves, 57 distinct wallets appeared in Dec 21 and 30 in Dec 22, with no address overlap between sessions. Their lower post-buy return is partly explained by entry timing, so it is not proof that the wallets are bad actors. Still, prior participation or historical wallet P&L is not a reliable copy-trading signal in this sample.

A further check found 35 Dec 22 launches with at least one Dec 21-seen wallet buying within the first 500ms. At the launch level these mints looked stronger, but a direct entry proxy on the first such wallet buy produced only 31 entries: mean net proxy -0.87%, median -2.36%, and 48.4% positive. A baseline first external buy strictly after 0ms produced 67 entries: mean -0.43%, median +2.22%, and 50.7% positive. The apparent launch-level association did not translate into a better entry.

## 6. Funding graph and attribution limits

The current first-10-second transaction windows do not include enough pre-launch SOL funding history to construct reliable wallet funding ancestry. Transfers inside a Pump trade transaction are not a substitute for the wallets' earlier funding trees.

A shared first funder alone is also weak evidence: it may be an exchange, wallet service, relayer, or common infrastructure. Structural clustering and real-world ownership attribution are separate claims. Keep labels such as "repeated atomic group" or "shared observed funder" rather than "same owner" or "insider" unless independent evidence supports that conclusion.

## 7. Research decision

**Do not promote atomic-batch copying as an entry module.** Its post-signal association is interesting in both sessions, but the 100ms delay test fails in both, and the no-delay results do not replicate.

Keep these as research features:
1. Number of distinct external signer wallets in one transaction.
2. Total SOL per atomic batch and per-wallet size vector.
3. Repeated exact per-wallet amount fingerprints across launches.
4. Whether two separate atomic groups target the same mint within a short interval.
5. Whether fresh independent buyers arrive after the batch, rather than merely counting the batch's own wallets.

The next useful test is not to copy the first batch. It is to test whether a later, independent second wave or a pullback-and-reclaim after a large atomic batch offers a slower, observable entry. That must be evaluated on an unseen session and with actual bonding-curve buy/sell quotes before any module is promoted.

## Method caveats
- All times are local notification receipt times, not exact chain execution times.
- Within a transaction, instruction order is available and was used; across transactions sharing a receipt timestamp, ordering remains unknown.
- Reserve-ratio prices are spot marks, not guaranteed fills.
- The fixed 2.5pp round-trip cost is only a proxy. Exact curve quotes, fees, priority fees, landing latency, failed transactions, and sellability are not modelled.
- Small samples and session-regime differences make all positive findings provisional.


## 4A. Raw transaction fee-payer fingerprint check

A follow-up inspected the raw transaction records available for six signatures belonging to two of the repeated three-wallet groups (three launches per group).

- In all six inspected transactions, the same wallet within each trio was the transaction fee payer.
- The fee payer was one of the three participating buyer wallets in each transaction.
- The recorded network transaction fee was 915,000 lamports in all six.
- Each of the three buyer wallets also had its own outgoing native transfer in each transaction, with the same per-wallet buy funding amounts repeated across the three launches within that group.
- The fee payer identity differed between the two trios.
- The repeated six-launch small-size trio could not be checked for fee-payer identity because corresponding raw transaction records were not present in this raw-transaction subset.

This strengthens the description of the two observed trios as repeatable multi-signer transaction templates with a consistent fee-paying participant. It does **not** establish a common owner: one participant may simply be the batch submitter or coordinator, while each buyer wallet separately funds its own trade. It also does not establish a creator relationship. No in-window buyer-to-buyer funding transfer was identified in these transaction records.

**Potential feature to retain for later research:** repeated atomic group + stable fee payer + repeated per-wallet buy amounts. Treat this as an execution-template fingerprint, not an ownership label or an entry signal. The pullback/reclaim follow-up report found no profitable entry edge from the tested second-wave condition.
