# Realized wallet P&L as a predictive signal — first 10 seconds

Date: 2026-12-22  
Dataset: replay artifact `17475553911`; no new collection  
Scope: normal-mode only; Mayhem excluded; first 10 seconds after launch.

## Question

A wallet's price-path performance is not the same as its actual trading performance. This audit estimates realised P&L from decoded buys and sells, then asks whether wallets that previously realised profits tend to make better next-launch entries.

## Method

For each external wallet/mint, process successful decoded TradeEvents in receipt-time order. Buys add token quantity and SOL cost. Sells reduce the tracked token inventory and allocate weighted-average cost basis to the sold quantity. Realised P&L is SOL proceeds less allocated SOL cost basis. The realised return is P&L divided by cost basis of the tokens sold.

This is a within-window realised estimate only. It excludes inventory carried into the window, sales after 10 seconds, external transfers, transaction-level fees not included in the TradeEvent SOL amount, failed transactions and any wallet activity missing from the tape. Receipt-time order is provisional; same-slot transaction index is unavailable. It is not a complete wallet P&L statement.

For predictive testing, a wallet's current first-buy signal was scored using only its realised outcomes on earlier launches. The current signal's outcome was the final reserve-derived spot mark within the remaining first-10-second window. This is still not an executable $1 fill.

## Realised P&L distribution

There were 1,782 wallet/mint positions with at least one observed sell in the first 10 seconds, across 694 distinct wallets and 217 mints.

- 924 positions had positive estimated realised P&L; mean realised return +22.32%, median +10.96%.
- 858 positions had zero or negative estimated realised P&L; mean -11.77%, median -6.66%.
- Sum of estimated realised P&L across the positive group: +251.5008 SOL.
- Sum across the non-positive group: -63.5410 SOL.

These totals are not strategy P&L and are dominated by differing position sizes. They should not be interpreted as a deployable wallet ranking.

## Does prior realised profitability predict the next entry?

There were 1,088 walk-forward next-signal observations with at least one earlier realised wallet result.

| Prior wallet record | Next signals | Mean next spot return | Median | Positive |
|---|---:|---:|---:|---:|
| Prior mean realised return >0 | 737 | -0.62% | -6.86% | 34.7% |
| Prior mean realised return >10% | 188 | -2.99% | -8.60% | 35.1% |
| Prior profitable-position rate ≥60% | 459 | +0.19% | -5.82% | 36.4% |
| Prior mean realised return ≤0 | 351 | -0.01% | -4.50% | 36.2% |

The historical realised-profit score did not identify wallets with better next-launch spot outcomes. The ≥60% prior profitable-position group had essentially the same positive rate as the non-positive mean group. More stringent profit ranking performed worse by mean and median next return.

## Interpretation

A wallet can realise a profit on one launch without having predictive skill on the next launch. It may be exploiting a specific coin, using a different entry timing, scaling position sizes, or simply benefiting from a favourable launch. Realised profitability is useful for describing what a wallet did, but this sample does not support blindly copying its next buy.

The next research direction should focus on *behavioural context* rather than wallet fame:
- whether a wallet's first sell is partial or near-full;
- whether it buys again after selling;
- whether multiple historically profitable wallets enter before or after the current sell pressure;
- whether their buys are followed by new independent buyers;
- whether the current launch has enough bonding-curve depth for a $1 fill and exit.

## Decision

Do not add a "copy profitable wallets" module to the strategy. Keep estimated realised P&L as a wallet-history feature for future tests, but require independent-session validation and actual $1 executable fill simulation before promotion.

## Limitations

One short historical session; only first-10-second wallet activity; inferred weighted-average cost basis; incomplete wallet histories; receipt-time ordering; no full token-account balance verification; no actual transaction fee/priority fee or $1 impact model; wallet and launch observations are dependent.
