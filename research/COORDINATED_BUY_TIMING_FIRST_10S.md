# Coordinated-buy timing audit — first 10 seconds

Date: 2026-12-22  
Dataset: existing replay artifact `17475553911` (`reconstructed_tape.jsonl`)  
Scope: successful normal-mode Pump.fun buys in the first 10 seconds; creator buys excluded using launch-creator identity. No new collection.

## Main answer

Buying activity does not follow one universal schedule. We see two distinct patterns:

1. **Fast arrival bursts:** a second independent wallet often buys within milliseconds of the first buyer.
2. **Delayed participation / repeated purchases:** other wallets and even the same wallet may arrive or buy again hundreds of milliseconds to several seconds later.

The evidence supports a mixture of launch-time bursts and later follow-through. It does not prove that the wallets are coordinated, share an owner, or are executing a bundle.

## Dataset and definitions

The reconstructed tape contains 5,679 successful external buy TradeEvents across 466 mint keys; after removing launches with no remaining external buy, 351 mints have at least one external buyer. The tape has receipt timestamps and slots, but not transaction index. Equal receipt times and same-slot trades cannot be reliably ordered.

For each mint, each wallet's first observed external buy is used once to measure arrival. A pair's gap is the absolute difference between the two wallets' first-buy receipt times on that mint. Repeated-pair statistics describe wallet pairs that both bought the same mint within 10 seconds on at least two launches; this is a co-occurrence definition, not proof of coordination.

## 1. How quickly does the second wallet arrive?

Among 351 mints with at least one external buyer:
- 279 had at least two distinct external buyers within 10 seconds.
- First-to-second distinct-wallet arrival gap: median **4ms**, p25 1ms, p75 185ms, p90 602ms.
- 59.9% of these first-to-second gaps were ≤10ms.
- 67.0% were ≤50ms.
- 83.5% were ≤250ms.
- 88.9% were ≤500ms.
- 92.8% were ≤1,000ms.

Measured from the first buyer (not from launch), at least two buyers arrived within:
- 50ms in 187/351 mints (53.3%);
- 250ms in 233/351 (66.4%);
- 500ms in 248/351 (70.7%);
- 1,000ms in 259/351 (73.8%).

The first external buyer itself arrived very early in this tape: median receipt elapsed time 0ms; 75th percentile 9ms. This likely reflects same-slot / same-receipt batching and should not be interpreted as exact chain execution time.

## 2. Same-slot bursts

For adjacent first-buy arrivals in a mint:
- 2,550/4,340 adjacent pairs (58.8%) had the same slot.
- Within those same-slot adjacent pairs, 84.6% had receipt-time gaps ≤10ms; median gap 1ms.
- For different-slot adjacent pairs, median receipt-time gap was 395ms; none were ≤50ms in this dataset.

This is evidence that many rapid arrival bursts are concentrated within a single Solana slot. It is not evidence of a Jito bundle or shared control: transaction index and bundle metadata are unavailable, and provider receipt times are not chain execution timestamps.

## 3. Are repeated wallet pairs consistently buying together?

Across the 10-second tape, 9,636 distinct wallet pairs both bought the same mint on at least two launches, producing 28,415 pair-launch observations. 3,628 pairs appeared together on at least three launches.

For pair-launch observations among pairs seen at least twice:
- Median separation between the two wallets' first buys: **1,779ms**.
- 6.9% were within 10ms.
- 9.7% within 50ms.
- 15.8% within 250ms.
- 22.2% within 500ms.
- 35.1% within 1 second.

Among the 3,628 pairs seen on at least three launches:
- Only 99 pairs (2.7%) had at least 80% of their co-buy appearances within 100ms.
- 185 pairs (5.1%) had at least 80% within 500ms.
- 1,528 pairs (42.1%) had the same wallet appear first in at least 80% of their observed co-buy launches, but ties and same-slot ordering make leader attribution provisional.

Interpretation: repeated co-buying is common in this tape, but repeated, tightly synchronized timing is much rarer. A pair that buys the same token across launches is not necessarily a coordinated pair.

## 4. Do the same wallets buy again after the first purchase?

There were 436 wallet-mint cases with at least one repeated buy by the same wallet, containing 691 subsequent buy events after that wallet's first buy.

Delay from a wallet's first buy to its later buy:
- Median: 1,744ms.
- 7.2% within 50ms.
- 15.1% within 250ms.
- 22.0% within 500ms.
- 33.0% within 1 second.
- 53.5% within 2 seconds.
- 84.1% within 5 seconds.

This shows that repeat buying is often a later action rather than an immediate multi-transaction burst. It is distinct from a second wallet joining.

## 5. What this means for the sniper

The evidence suggests three observable patterns worth keeping separate:

- **Same-slot burst:** several independent wallets appear within a few milliseconds and share a slot. This is a rapid arrival cluster, but its true transaction order is unknown.
- **Fast follow-through:** a new wallet arrives within roughly 50–500ms of the first buyer. This is more useful as a participation-timing description than as proof of insider activity.
- **Delayed participation / re-buy:** new wallets or existing buyers appear 1–5 seconds later. This can be follow-through, late chasing, or unrelated activity; timing alone cannot distinguish them.

The earlier known-pair study found that a pair signal by itself lost money in the 119-mint simulation cohort. That remains an important warning: synchronization and repeated co-occurrence do not establish a profitable entry signal.

## Strategy decision

Do not add a wallet-cluster entry rule to the frozen strict early-impulse candidate yet. Do not label wallets as insiders from co-arrival alone.

For future independent data, record these as descriptive features without changing entry eligibility:
- first external buyer receipt time;
- second distinct buyer delay from first;
- number of distinct buyers within 50ms, 250ms, 500ms and 1s after the first buyer;
- whether adjacent first buyers share a slot;
- repeated-wallet re-buy delay;
- each wallet's SOL size and buy/sell inventory trajectory.

A meaningful coordination test needs transaction index / reliable chain ordering, and ideally bundle or funding-source evidence. A predictive test must then compare coordinated-looking launches against matched non-coordinated launches at the same launch age, reserve depth and buy volume, with executable $1 fills and costs.

## Limitations

- One historical collection session only.
- Receipt-time milliseconds are not chain execution timestamps.
- Same-slot transaction ordering is unavailable.
- No Jito bundle metadata or common-funder attribution was established.
- Wallet co-occurrence does not prove common ownership, intent or coordination.
- The reconstructed tape is not a complete independent sample of all Pump.fun activity.
- Repeated wallet pairs and pair-launch observations are dependent, not independent statistical trials.
