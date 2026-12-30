# Run16 Constructed Trade Replay — Unified Candidate Engine V0.4

Date: 2026-12-30  
Collection: [Run #16](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52637027253), 30-minute cohort  
Status: exploratory historical paper replay; **not validated for live execution**.

## What was actually replayed

This is a constructed trade replay, not a chart-only winner scan. It uses the Run16 direct-SOL Pump.fun TradeEvent tape, groups multiple TradeEvent rows with the same mint and transaction signature into one atomic transaction, computes entry features from the preceding 10 seconds, enters on the first qualifying transaction per mint, and simulates exits against subsequent reserve-implied prices.

- Main normal-mode cohort: 974 launches.
- Direct-SOL quote coverage: 437 mints, 46,650 TradeEvent rows.
- Transaction-atomic groups: 44,858.
- Multi-row atomic groups: 271. They are not treated as independent arrival signals.
- Feature-qualified mints under the best entry configuration: 95.
- Portfolio replay accepted 87 after enforcing at most 3 simultaneously open positions; 8 were skipped due to concurrency.
- Entries were restricted to launch age 5–300 seconds.
- Each trade uses a fixed 3.2 percentage-point round-trip cost haircut as an illustrative assumption. This is not a verified fill-cost calculation.

The replay clock uses local confirmed-notification receipt elapsed time. Same-slot cross-signature ordering remains ambiguous because transaction_index and block_time are missing.

## Entry configuration with the strongest result in this grid

The following was the best mean-return configuration among 96 tested combinations on this same cohort:

| Feature | Threshold |
|---|---:|
| Rolling 10s buy volume | >= 0.30 SOL |
| Buy / (sell + 0.02 SOL) ratio | >= 2.0 |
| Distinct buyers in 10s | >= 5 |
| Largest buyer share of 10s buy volume | <= 85% |
| Original launch creator sells in 10s | < 0.25 SOL |
| Price rise over preceding 10s | <= 50% |
| Entry age | 5–300 seconds |
| Entries per mint | First qualifying entry only |

This is a **candidate baseline**, not a proven optimum. It was selected and evaluated on the same single cohort, so the grid ranking is exposed to selection bias. The 85% concentration ceiling is permissive; this run does not prove it is the right wallet-concentration limit.

## Exit grid

For the above fixed entry set, 25 combinations were tested: net take-profit targets of +15%, +20%, +30%, +40%, +50%, crossed with net stop levels of -6%, -8%, -10%, -12%, -15%. Every exit used a maximum 180-second holding window and the same 3.2-point cost haircut. The portfolio cap of 3 open positions was enforced.

Best observed combination by mean net return:

| Exit | Result |
|---|---:|
| Net take profit | +20% |
| Net stop trigger | -12% |
| Maximum hold | 180 seconds |
| Accepted trades | 83 |
| Win rate (net return > 0) | 31.3% |
| Mean net return per $1 notional | +17.05% |
| Median net return | -12.92% |
| Sum of independent $1 trade returns | +$14.15 |
| TP exits | 25 |
| Stop exits | 53 |
| Timeouts | 5 |
| Trades whose subsequent 180s path showed >= +50% net MFE | 20 |

The positive mean is strongly skewed by a small number of very large reserve-price moves. The median is negative. One simulated stop outcome was approximately -86.8% net because the next observed reserve mark had already gapped through the stop. A stop threshold is not a guaranteed fill price.

## What this says about the 50% opportunity objective

- The selected entry rules admitted 95 candidate mints; the three-position concurrency replay accepted 87.
- 20 of those 87 accepted trades later showed at least +50% net maximum favourable excursion within the 180-second lookahead, after the illustrative cost haircut.
- This is not the same as 20 trades being sellable at +50%. It is a reserve-implied path label, not a position-sized executable quote.
- The +20% / -12% exit configuration closed 25 trades at +20% before a stop; the other 58 exited by stop or timeout. It did not hold winners for +50%.
- The current entry filter is still too permissive for the desired small shortlist. It generates many losing trades, and a simple feature-rank score did not reliably place the +50% path winners at the top. Do not impose a top-5 or top-9 quota using that score.

## Retrospective +50% net-MFE candidates

These are 25 raw candidates before portfolio concurrency arbitration. They are **labels for studying what happened**, not a tradable shortlist: the future MFE column is only known after the entry and must never be used in a live entry score.

| Mint | Entry age s | Buy SOL / 10s | Buyers | Top buyer share | Creator sell SOL / 10s | 10s price change | Net MFE |
|---|---:|---:|---:|---:|---:|---:|---:|
| `Hb6gRWSRr6wuk4Cq4fAYtwKTrxZPBQzSCo5S6AFUpump` | 5.31 | 6.93 | 15 | 71.2% | 0.00 | 11.7% | 866.5% |
| `CjhGY8HfTsatYHaUPgcoTfcLPgscsnPe1c1aUD1apump` | 5.02 | 7.95 | 19 | 63.5% | 0.00 | 16.2% | 823.4% |
| `9EpVoTAV8sBf2UsXLS7DEj4wB1vCEMHL4GSyAFVbpump` | 5.16 | 8.34 | 15 | 78.7% | 0.17 | 4.5% | 700.4% |
| `GWCRdnmoct5J1W9H5eELou3ZeesZZ2GRZMw3yWvQpump` | 6.21 | 7.26 | 14 | 81.5% | 0.00 | 6.8% | 457.7% |
| `3sYt6Htx8ATm2YudpWBpWpQzHqKNeQW36wecSapUpump` | 5.10 | 8.14 | 21 | 72.8% | 0.00 | 10.9% | 443.5% |
| `AQgdenuKVxXeXpMFaHXqfJCibFUJPjrAfpaZNcswSwBK` | 10.56 | 0.48 | 23 | 17.1% | 0.00 | 1.7% | 439.2% |
| `EiLs4YwH7k4qUh8dwpXTZg2VxfNpnzaSz46y6K5pump` | 10.03 | 0.70 | 25 | 14.1% | 0.00 | 1.7% | 429.4% |
| `Pbm4DdEsRwqdgECRPonxuusgboq2fu7eTJbkwi8pump` | 11.04 | 0.39 | 18 | 13.6% | 0.00 | 0.9% | 419.6% |
| `JQdb87DnRQbmpn5cHb9sWKb7bRd8hjLXWP3vG6Kpump` | 5.01 | 10.99 | 17 | 26.7% | 0.00 | 46.1% | 240.6% |
| `5oDq6CiUwJqP2s7T2kRrfD4mpma6QATtEow2NHbZpump` | 145.00 | 7.66 | 5 | 40.1% | 0.00 | 18.0% | 219.8% |
| `CutEXvt7zGnQP3E5CJTzvPhHfopCHJKy9xjMAP1Vpump` | 5.10 | 11.89 | 18 | 12.3% | 0.00 | 49.6% | 183.6% |
| `AAppNZ3dH3NF1LtcqDsMmbgGf14RMyW9ef7aeTvqpump` | 6.48 | 4.88 | 6 | 51.4% | 0.00 | 9.0% | 179.1% |
| `Bhj9EyCV6LUvT5NVJMNxsDcSxro5ryM24jdbLJ5mpump` | 76.37 | 4.46 | 6 | 34.5% | 0.00 | 21.2% | 154.0% |
| `24oLLTmoBngVuxHZQbwkLDzwegZU7MbxA6FFwPFVpump` | 6.65 | 6.59 | 5 | 50.0% | 0.00 | 32.3% | 126.8% |
| `ESDVdAco5qikU6eTqFAWSf6SNNWrcKAVBfeiEUAjpump` | 18.93 | 3.71 | 5 | 52.7% | 0.00 | 21.2% | 119.5% |
| `5iDVp9AQkQ3iBpToWyLqw7oiVe3aaXaebCfnriypump` | 5.77 | 9.34 | 10 | 36.7% | 0.00 | 23.0% | 96.5% |
| `4R9zQwkdNHEVN4BmnL7uutDu3aUPKNALhigskeompump` | 61.12 | 14.58 | 27 | 30.9% | 0.00 | 38.1% | 89.5% |
| `DhvbFcrvh7foVkMCKYi2wDZ1MyPikhfXA4nqCHG4pump` | 16.43 | 9.15 | 23 | 21.5% | 0.00 | 38.4% | 79.1% |
| `6CTitkVxTiXjSttZtvhU5f1rpwvb45N16WnRBEHnpump` | 5.15 | 14.71 | 19 | 26.8% | 0.00 | 28.5% | 71.1% |
| `4W4tVm9EFc4aqDu7HxcDKqVNfNogsrVrLX2WY3ozpump` | 51.29 | 20.23 | 47 | 24.2% | 0.00 | 36.1% | 68.8% |
| `4WE6rq5rKruq4hjdPtPeEGM6pv1QJvgbMQvC5Q1Lpump` | 5.33 | 12.53 | 6 | 55.2% | 0.00 | 22.2% | 61.5% |
| `2CQ8yAFXg8jLU8iVYVu2RMHwggufxvRXT4wQFjAGpump` | 6.15 | 7.24 | 9 | 24.3% | 0.00 | 33.3% | 55.8% |
| `6yUuVw1Z1wP5afcKvsyugPfrErNVYSRC1b6Xs8B2hq8c` | 23.16 | 1.27 | 5 | 72.3% | 0.00 | 5.5% | 54.5% |
| `d8mwALnHk3ucAP2xteJxWamE5mFn6fkqkYJESvPpump` | 5.54 | 10.59 | 10 | 46.6% | 0.00 | 14.4% | 54.0% |
| `Fqzep3U1s7GJAuemYRHgGq9rBdq1RRmNwTVqpXwJpump` | 7.62 | 3.32 | 5 | 30.1% | 0.00 | -0.4% | 50.2% |

## What must not be claimed

This replay does not prove exact executable +50% exits, exact market-cap eligibility, exact trade-size impact, or exact net fills. Reserve-implied price ratios are not SDK quotes. The 3.2% haircut is illustrative. Non-SOL quote routes are excluded from this SOL-only replay. The cohort is one sample and has no independent holdout yet.

## Decision

Keep this entry configuration and +20% / -12% exit pair as a **challenger to compare**, not as the approved final strategy. The most important result is not the +17.05% mean by itself: it is the mismatch between a positive mean and a -12.92% median, 53 stop exits, and gap-through-stop losses. The next replay should improve the selection mechanism and model sellability/impact before calling any candidate a genuine +50% opportunity.
