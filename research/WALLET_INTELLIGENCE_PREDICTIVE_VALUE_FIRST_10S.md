# Wallet intelligence predictive-value audit — first 10 seconds

Date: 2026-12-22  
Dataset: existing replay artifact `17475553911`; no new collection  
Scope: normal-mode Pump.fun launches only; Mayhem excluded; first 10 seconds only.

## Question

Can we identify wallets from their *previous* first-10-second launch behaviour, then use their next appearance as a profitable entry signal?

This is stricter than selecting wallets because they co-buy frequently. The score for a wallet must be based only on its earlier launches, before the current signal.

## Reconstruction

For each mint, successful decoded TradeEvents were ordered by local confirmed-notification receipt elapsed time. Launches were ordered using the earliest received-at timestamp in the tape. The first external buy by each wallet on a mint was treated as that wallet's signal. The entry mark is the post-trade virtual-reserve price. The outcome mark is the final observed reserve-derived price within the remaining first-10-second window.

The reconstructed subset contained 3,565 first-buy observations with a later price mark, across 237 mints and 1,421 distinct wallets. 501 wallets had at least two such observations; 305 had at least three.

These are not executable $1 fills. The outcome mark does not model bonding-curve impact, priority fees, transaction landing delay, failed swaps, sellability or exact transaction order. Receipt-time ordering is provisional.

## Walk-forward wallet scoring

Wallet history was updated chronologically. A current signal was scored only using that wallet's outcomes from earlier launches. Signals were eligible after at least two prior observations; stricter tests required at least three prior observations. The current launch's result was added only after its signal was scored.

Among 1,642 signals with at least two prior wallet observations:
- Prior wallet mean return >0: 775 signals; next-signal mean +2.63%, median -3.88%, positive 39.4%.
- Prior wallet mean return ≤0: 867 signals; next-signal mean +2.06%, median -2.14%, positive 43.0%.
- Prior wallet win rate ≥60%: 343 signals; next-signal mean +1.70%, median -0.31%, positive 48.4%.
- Prior wallet win rate <60%: 1,299 signals; next-signal mean +2.50%, median -3.88%, positive 39.4%.
- Prior wallet median return >0: 584 signals; next-signal mean +2.40%, median -2.14%, positive 44.5%.
- Prior wallet median return ≤0: 1,058 signals; next-signal mean +2.29%, median -3.95%, positive 39.5%.

The positive-mean score did not separate the next signals convincingly. A prior win rate ≥60% raised the observed positive-outcome share, but did not raise mean return and is still a weak, in-sample descriptive result.

## Fixed-$1 exit-proxy stress test

For each signal, the first observed mark reaching TP or SL was used; otherwise the final mark in the remaining 10-second window was used. A simplified 2.5 percentage-point round-trip fee haircut was subtracted. This remains a price-path proxy, not a real $1 curve-fill simulation.

To avoid repeated entries on one coin, the earliest qualifying signal per mint was retained. Only wallets with at least three prior observations were eligible.

| Prior-wallet filter | Unique mints | TP 5% / SL 5% mean net | TP 10% / SL 5% mean net | TP 15% / SL 8% mean net |
|---|---:|---:|---:|---:|
| Any prior win rate | 183 | -2.25% | -1.35% | -1.09% |
| Prior win rate ≥60% | 96 | -2.31% | -1.31% | -0.44% |
| Prior win rate ≥70% | 59 | -1.46% | -1.07% | -1.38% |
| Prior median return >0 | 114 | -2.54% | -1.39% | -1.28% |
| Prior win rate <40% | 158 | -2.80% | -1.99% | -1.80% |

No tested wallet-history filter produced a positive mean after the simplified fee haircut. The ≥70% prior-win-rate group had a 49.2% positive net rate under TP 5% / SL 5%, but still averaged -1.46% net. The filter does not establish an edge.

## What the cluster audit adds

The earlier repeated-cluster audit found six recurring wallet clusters. Five were flat-to-negative on their post-quorum 10-second spot outcomes. One three-wallet cluster had four launches with a 75% positive rate, mean +14.42% and median +19.87%; its four observations were highly variable, including one approximately -36.95% outcome. Four launches are not enough to establish a predictive cluster, and this result was identified in the same session used to discover the cluster.

The strongest synchronised trio previously examined (wallets `2cuDd...`, `FaNa...`, and `6aZvw...`) should not be promoted as a profitable wallet group: their individual first-buy histories in this replay were weak, and the repeated-pair study did not produce a profitable general signal.

## Decision

1. **Do not use historical wallet win rate as a standalone entry rule.** The chronological test did not show a reliable improvement in net outcome.
2. **Do not buy solely because a known pair or cluster appears.** Repeated synchrony is not the same as profitable forward behaviour.
3. Keep wallet intelligence as a *context/risk feature*: detect wallets with repeated rapid exits, consistently poor post-entry paths, or high early sell pressure; use this to veto or downgrade a candidate only after a separate holdout test.
4. The next useful experiment is a causal wallet-behaviour model that combines each wallet's prior first-10s exit timing and sell fraction with current-launch reserve-relative sell pressure, buyer breadth and net SOL flow. Evaluate it on an independent session, with a frozen model and actual $1 curve-fill simulation.

## Limitations

One short collection session; only 237 mints had a usable later price mark in this reconstruction; wallet histories are sparse; wallets and launches are not independent; multiple wallet signals may refer to the same mint; reserve-derived spot marks are not executable fills; receipt-time ordering is provisional. This is a diagnostic rejection of simple wallet-performance ranking, not proof that all wallet intelligence is useless.
