# Wallet sell behaviour audit — first 10 seconds

Date: 2026-12-22  
Dataset: replay artifact `17475553911`; no new collection  
Scope: normal-mode Pump.fun launches only; Mayhem excluded; successful decoded trades in first 10 seconds.

## Question

Does a wallet's first-10-second sell behaviour reveal useful information about launch quality, and can prior wallet sell habits predict the next launch?

## Method

For each external wallet/mint, identify its first buy and subsequent sells in the first 10 seconds. Use decoded TradeEvent token amounts to estimate token inventory: add tokens on buys and subtract on sells. First-sell fraction is the first sell's token amount divided by the estimated wallet token inventory immediately before that sell. This is an event-derived estimate, not a verified token-account balance; same-slot ordering is unresolved.

The first-buy outcome is the final observed reserve-derived price in the 10-second window relative to the post-first-buy mark. This is a descriptive mark-to-market outcome, not an executable trade return. It includes price changes after the wallet's sell, so it must not be interpreted as the wallet's realised P&L.

## Main observations

There were 3,559 wallet/mint first-buy observations with a later trade mark, covering 1,420 wallets and 237 mints.

| Wallet behaviour | Observations | Mean final mark return | Median | Positive |
|---|---:|---:|---:|---:|
| At least one sell in 10s | 1,782 | +0.30% | -6.40% | 35.5% |
| No sell in 10s | 1,777 | +6.41% | +0.05% | 50.8% |
| First sell within 500ms | 307 | +3.28% | -7.95% | 33.9% |
| First sell within 1s | 559 | +2.07% | -6.59% | 35.2% |
| First sell after 1s | 1,223 | -0.51% | -6.30% | 35.6% |

The no-sell group looks materially better in the unadjusted comparison. This is not a causal finding: sellers and non-sellers differ in wallet type, buy timing, launch conditions and position strategy. A wallet selling may be responding to price weakness, taking profit, or doing both.

## First-sell size

Using estimated inventory immediately before the first sell:
- First sell below 80% of estimated holdings: 232 observations; mean final mark +20.29%, median +3.90%, positive 58.2%.
- First sell at least 80%: 1,550 observations; mean final mark -2.69%, median -8.34%, positive 32.1%.

The smaller first-sell group is only 232 observations and may contain partial-profit-taking behaviour. It is not a validated signal. The final mark includes subsequent market movement and is not the wallet's realised return.

## Same-launch near-time control

To reduce launch-quality and launch-age confounding, compare a wallet that sells with a wallet that does not sell on the same mint, where their first buys occurred within 250ms.

There were 3,249 such sold/no-sell wallet pairs:
- Sold-wallet mean final mark return: +10.42%.
- No-sell-wallet mean final mark return: +10.90%.
- Median paired difference (no-sell minus sold): 0.00 percentage points.
- No-sell wallet had the higher final mark in 50.1% of pairs.

This matched comparison does not show a useful separation. The large difference in the unadjusted groups is likely substantially confounded by which wallets enter which launches and when. The matching still does not control exact transaction order, buy size, reserve depth, or wallet selection.

## What happens after the wallet's first sell?

Among wallets with a first sell:
- When the first sell occurred at a mark above the wallet's first-buy mark (750 observations), median subsequent price change from the sell mark to the final 10s mark was -3.73%; 38.8% had a higher final mark.
- When the first sell occurred at or below the first-buy mark (1,032 observations), median subsequent price change was -4.66%; 31.8% had a higher final mark.

This is not a test of whether the wallet made a good exit: the final market mark is not a fill, and the wallet may retain inventory or make later buys. It does show that a first sell, whether in profit or loss, often precedes further price weakness in this sample.

## Prior wallet sell habits as a forward feature

Wallet histories were updated chronologically; current signals were scored only from earlier wallet/mint observations. Requiring at least two prior observations and retaining the earliest qualifying signal per mint:

- Wallets whose prior median first-sell delay was ≤1s: 99 mints; mean final mark +1.17%, median -0.43%, positive 38.4%.
- Wallets whose prior median first-sell delay was >1s: 174 mints; mean +0.10%, median -3.68%, positive 39.1%.
- Wallets whose prior median first-sell fraction was ≥80%: 183 mints; mean -0.30%, median -3.41%, positive 37.7%.

These are weak, overlapping, one-session observations. They do not establish that a wallet's historical sell style predicts a profitable next entry.

## Decision

1. Do not copy a wallet simply because it sells early or holds longer.
2. Do not treat no-sell wallets as a buy signal; the same-mint near-time control did not show an advantage.
3. Partial first sells are an interesting descriptive behaviour, but the cohort is small and inventory is event-derived. Do not use it as a strategy rule yet.
4. Wallet sell behaviour may be useful as a *risk context feature* only when combined with current-launch reserve-relative sell pressure, net flow, buyer breadth and actual execution simulation.
5. Before combining any components into the final strategy, keep each candidate module separate, freeze definitions, and test each on independent sessions. Only modules with positive net performance after executable $1 impact, fees, latency and failed-sell modelling should be combined.

## Limitations

One historical collection session; receipt-time order is provisional; no transaction indexes; inventory is inferred from decoded events rather than verified token-account balances; outcomes are reserve-derived spot marks; no actual wallet realised P&L; wallet/mint observations are dependent. This report is diagnostic, not a profitable strategy claim.

## Reproducibility

Script: `analysis/wallet-sell-behaviour-first-10s.py`  
Input: `reconstructed_tape.jsonl` from replay artifact `17475553911`.
