# Run16 constructed trade discovery — 2026-12-30

## Scope and method

Source: GitHub Actions Run16 artifact `pumpfun-raw-52637027253-1` (run `52637027253`).
Used successful normal-mode (`mayhem_mode=false`) direct-SOL quote TradeEvents; 95,880 usable event rows across 802 mints.
Constructed one candidate per mint: first external buy observed from 5s through 300s after launch, with preceding 10-second external buy/sell flow, distinct buyers, top-buyer share, and immutable launch-creator sell volume.
Simulated a $1 stake using the recorded reserve state, recorded protocol+creator fee bps, assumed SOL=$58, and 130,000 lamports round-trip network cost. Exit at first observed reserve quote reaching +50% net, -15% net, or at last observed state within 180s.

**Important:** this is a reserve-quote paper replay, not an SDK-executable fill. Local `elapsed_ms` is notification receipt time; same-slot ordering is ambiguous and multi-instruction transactions can be atomic. It is a discovery pass, not a validated strategy.

## Results

- Normal launch records: 1,651
- Direct-SOL event rows used: 95,880
- Mints with usable direct-SOL rows: 802
- First-entry candidates: 434
- Resolved trade paths: 429; unresolved: 5
- Positive outcomes: 90; negative: 339; win/loss count ratio: 0.265:1
- +50% net reserve-quote TP exits: 62
- -15% stop exits: 220
- 180s time exits: 147
- Mean net return proxy: 7.51%; median: -15.09%
- Profit factor: 1.517

## The 62 +50% target-reaching trades

All rows below reached the simulated +50% net target before the -15% stop or 180s time exit. Returns are simulated reserve-quote net returns and can exceed +50%.

| Mint | Entry age (s) | 10s buy SOL | 10s sell SOL | Buyers | Top buyer share | Creator sell SOL | Net return | Hold (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `FmAVVyiZ7eZwoRjjYSUzJQGmzHSYiMpqfW3AUwFypump` | 6.68 | 0.010 | 0.000 | 1 | 100.0% | 0.018 | 719.1% | 0.01 |
| `4oNgtuVerEcBqqKFcySBCSBTTWhffgKZHCURGkgmpump` | 6.27 | 0.010 | 0.000 | 1 | 100.0% | 0.176 | 608.8% | 0.39 |
| `6AJQmhZ5wkTfGCGGbpiPmchLw1JJaTN1jJTWhkojpump` | 6.29 | 0.263 | 0.252 | 3 | 62.8% | 0.205 | 591.8% | 0.36 |
| `EpoJsu7zba37JqNLrT9t6gC6Vdip9TN1vvUvEnYApump` | 5.02 | 0.535 | 0.000 | 9 | 43.0% | 0.230 | 549.0% | 5.30 |
| `6XSuVeTKToCyCTjpTVAVkcf9cpiEimCbA3QuXoApump` | 5.69 | 0.633 | 0.000 | 9 | 31.0% | 0.114 | 537.0% | 1.69 |
| `9EpVoTAV8sBf2UsXLS7DEj4wB1vCEMHL4GSyAFVbpump` | 5.16 | 1.776 | 0.882 | 14 | 16.7% | 0.165 | 517.5% | 12.59 |
| `GWCRdnmoct5J1W9H5eELou3ZeesZZ2GRZMw3yWvQpump` | 5.17 | 0.593 | 0.109 | 9 | 17.8% | 0.000 | 462.1% | 7.33 |
| `3iFWc4EqpeMr2bYCUhbAwQoGXoGouaMwBcQMiZiCpump` | 5.28 | 1.230 | 0.000 | 8 | 31.1% | 0.268 | 456.1% | 15.01 |
| `HuVerZmBTVqRcN1hyrYXH3KRGgpxfDhjinSUehcuB3Ac` | 5.96 | 0.619 | 0.246 | 21 | 15.9% | 0.000 | 417.4% | 16.80 |
| `AQgdenuKVxXeXpMFaHXqfJCibFUJPjrAfpaZNcswSwBK` | 7.64 | 0.424 | 0.048 | 21 | 19.3% | 0.000 | 417.2% | 35.92 |
| `2KkVPzAYr4h8Q8U2R63KzYZmei1ysdckTP3z4JLmxpde` | 5.38 | 0.395 | 0.000 | 18 | 12.5% | 0.000 | 417.0% | 0.61 |
| `EiLs4YwH7k4qUh8dwpXTZg2VxfNpnzaSz46y6K5pump` | 5.01 | 0.557 | 0.108 | 20 | 17.7% | 0.000 | 406.0% | 134.09 |
| `Pbm4DdEsRwqdgECRPonxuusgboq2fu7eTJbkwi8pump` | 5.21 | 0.503 | 0.063 | 19 | 19.4% | 0.000 | 396.5% | 135.92 |
| `4HyZp92d55XG3Zv4VsnRA1bMwyhwu6PCeRKVy6YRpump` | 6.03 | 42.217 | 19.772 | 41 | 10.5% | 4.167 | 65.8% | 1.87 |
| `5iDVp9AQkQ3iBpToWyLqw7oiVe3aaXaebCfnriypump` | 8.36 | 8.177 | 6.003 | 9 | 41.9% | 0.000 | 65.5% | 8.51 |
| `9aVugY79sEnB3q6upv67p1Xq3Jd9oLgEQ9omrN3xpump` | 5.58 | 30.050 | 6.810 | 41 | 29.3% | 1.819 | 63.4% | 6.05 |
| `2MXv89RgheTwYVAmZ1ZsMXvftUxoTtiTfF1rrCLnpump` | 5.27 | 54.470 | 0.000 | 5 | 99.7% | 0.000 | 60.4% | 64.24 |
| `4WE6rq5rKruq4hjdPtPeEGM6pv1QJvgbMQvC5Q1Lpump` | 6.89 | 5.613 | 1.722 | 5 | 26.1% | 0.000 | 59.7% | 12.30 |
| `DhvbFcrvh7foVkMCKYi2wDZ1MyPikhfXA4nqCHG4pump` | 5.08 | 0.699 | 0.250 | 3 | 49.8% | 0.432 | 58.2% | 7.06 |
| `CmYCrYw71Pjsbn1jy24ddEHUaMxzBwpKyYt4ktNpump` | 5.52 | 52.648 | 21.759 | 79 | 7.4% | 32.355 | 57.6% | 112.43 |
| `6yDr1G1h6w5sp7WdZJ6XQgKL11XgPH7Gk7mm4wq72xRM` | 6.17 | 5.171 | 2.070 | 7 | 24.6% | 1.323 | 57.0% | 0.01 |
| `BppyC91WAunPkCZi959SohjG1bf8mnL61W373xChpump` | 5.14 | 15.648 | 5.902 | 15 | 18.7% | 0.000 | 56.5% | 7.26 |
| `6jys8uvcaUUJxP3ZugxctkDaCnswiSyAbfr4DS4tpump` | 5.43 | 9.430 | 4.339 | 13 | 31.3% | 1.818 | 56.5% | 13.32 |
| `BnhQpUkD8eJXvywvh2nrKajXTP5jRVUvikAEwHgBpump` | 5.81 | 6.509 | 0.127 | 25 | 23.9% | 5.040 | 55.7% | 2.68 |
| `HfaTN5BrpxXYEfFk6PbX4926QSUmBbfTJvUv1VYxpump` | 5.10 | 19.011 | 10.369 | 33 | 17.0% | 0.314 | 54.8% | 27.61 |
| `9D1vMKCHxfQBju7bqTCMuYQTetGdkRZT4NZ3buHUpump` | 5.10 | 106.448 | 54.072 | 83 | 17.3% | 0.000 | 54.3% | 5.29 |
| `ESDVdAco5qikU6eTqFAWSf6SNNWrcKAVBfeiEUAjpump` | 7.70 | 7.502 | 5.085 | 8 | 45.6% | 0.000 | 54.1% | 14.55 |
| `4Hxgg7jZVyDzKucTy9PbE5dDBPDgQR5GwrHMTPWCpump` | 5.00 | 13.349 | 2.471 | 22 | 13.2% | 2.324 | 53.9% | 11.87 |
| `24oLLTmoBngVuxHZQbwkLDzwegZU7MbxA6FFwPFVpump` | 6.63 | 0.131 | 0.000 | 2 | 67.9% | 0.000 | 53.6% | 17.53 |
| `HdfwLerU7mrqaFS3Z8TTcP3WM1PS6r613gcAtKmnpump` | 5.08 | 34.386 | 13.351 | 41 | 8.5% | 4.128 | 53.6% | 22.77 |
| `6FTxUuhtmL5WBgmkQnrz3ZRjG67JMXXQa9c3p8h8pump` | 5.26 | 16.447 | 4.664 | 20 | 17.2% | 0.000 | 53.5% | 4.07 |
| `9D33uDuQXxEcqo1xoNUPdoJrxwgChgYqTwqPJ4zBpump` | 5.18 | 56.897 | 34.781 | 82 | 4.8% | 0.000 | 53.3% | 7.95 |
| `d8mwALnHk3ucAP2xteJxWamE5mFn6fkqkYJESvPpump` | 6.38 | 5.649 | 3.705 | 9 | 48.9% | 0.000 | 53.3% | 116.25 |
| `AXygms1j9dMrK4VfeMwHbQSmg9gvjfzQEr9NpZYppump` | 7.43 | 0.196 | 0.000 | 1 | 100.0% | 8.074 | 53.3% | 116.92 |
| `BJ8X5b9HjN3oinCupfNRyCJR7NQYKtZkGdPnK6m5pump` | 5.08 | 66.889 | 37.534 | 65 | 16.1% | 23.561 | 52.9% | 8.56 |
| `5oDq6CiUwJqP2s7T2kRrfD4mpma6QATtEow2NHbZpump` | 13.68 | 0.747 | 0.978 | 1 | 100.0% | 0.000 | 52.8% | 149.47 |
| `9mwiNUNv54Cedxo3z2D7LZQyAdWF9tGShMT944jVpump` | 8.11 | 5.106 | 0.495 | 10 | 22.9% | 6.049 | 52.8% | 69.03 |
| `GdBrHxHN2bXE6PJzcLDHcfDG1o9EYLptDtvhqyGYpump` | 5.36 | 43.085 | 19.479 | 63 | 11.1% | 0.000 | 52.6% | 6.05 |
| `AAppNZ3dH3NF1LtcqDsMmbgGf14RMyW9ef7aeTvqpump` | 20.95 | 1.327 | 0.205 | 1 | 100.0% | 0.000 | 52.1% | 72.47 |
| `Go98pcFYy5CNnQFK3iJDipY1Ak1rrr2LUKDzvZXCpump` | 6.65 | 8.785 | 2.147 | 7 | 50.1% | 4.535 | 52.0% | 9.83 |
| `GH3up5LuHGEiHhCLT3qNW7jq5qKBgGMX26twn1m7pump` | 14.36 | 0.002 | 0.001 | 1 | 100.0% | 0.000 | 51.8% | 0.02 |
| `6yUuVw1Z1wP5afcKvsyugPfrErNVYSRC1b6Xs8B2hq8c` | 10.13 | 0.020 | 0.000 | 1 | 100.0% | 0.000 | 51.4% | 102.87 |
| `3vqEZhWEHyRUNMcHqCDSignmemHBgLSZgPC7VgVxpump` | 5.18 | 27.345 | 2.648 | 36 | 32.2% | 2.905 | 51.3% | 3.25 |
| `Eq5BGaz1tgBmne26LAXHbdWpfqCDd13czAxWURMrpump` | 6.03 | 17.245 | 8.832 | 18 | 28.4% | 0.000 | 51.2% | 7.30 |
| `ECkSvbU6pv7ZFFv3Nu1QiPx8gnfiefejsLD21wKnpump` | 5.77 | 37.945 | 21.895 | 19 | 18.3% | 0.000 | 51.2% | 16.55 |
| `DgvUthYQQSAzkPUQYRokdkHX1nu7oewAFVyYxJ8dpump` | 5.10 | 23.620 | 1.420 | 23 | 37.2% | 1.377 | 51.1% | 15.40 |
| `2CQ8yAFXg8jLU8iVYVu2RMHwggufxvRXT4wQFjAGpump` | 6.20 | 6.693 | 1.971 | 8 | 26.3% | 0.000 | 51.1% | 11.94 |
| `ATaPApzCbuL1kY4LkcLAHdqacEGNMJYLGuMpGZbppump` | 44.42 | 0.029 | 0.516 | 1 | 100.0% | 0.043 | 51.1% | 59.23 |
| `CutEXvt7zGnQP3E5CJTzvPhHfopCHJKy9xjMAP1Vpump` | 5.11 | 11.489 | 4.709 | 17 | 12.8% | 0.000 | 51.1% | 4.43 |
| `CXAWQA2NQpeWKLfwcxaTAY47GJyFuzbSU7E9TCiFpump` | 5.02 | 71.959 | 28.414 | 76 | 13.6% | 19.177 | 51.1% | 1.65 |
| `3QEeYyKmeLoMan7yzLmLNdMr8xPGAWjKpxWW6k6mpump` | 5.16 | 22.232 | 3.190 | 22 | 39.5% | 0.000 | 50.9% | 15.02 |
| `4wW1rNL5X2AsaSSSHLzAK6s4oPseznd9pZ6S7Uq5f7QG` | 6.29 | 22.468 | 9.713 | 16 | 26.4% | 2.351 | 50.6% | 2.10 |
| `DL5GgJgpu9qx9CzfoNU5y87xVrDVmSRrs7wt3rdKpump` | 8.87 | 0.570 | 0.000 | 6 | 58.2% | 0.000 | 50.4% | 102.49 |
| `CeTfZ9mUDkyPeUZju9jp71Xwv9bf4mTF35vTkGKnCAT` | 7.10 | 8.219 | 5.603 | 3 | 47.6% | 1.568 | 50.4% | 4.35 |
| `3TkwGCp8gDNgivbbneWpq8kirT6s9BA2oVMbe9Qgpump` | 5.16 | 55.683 | 0.072 | 14 | 97.6% | 0.000 | 50.4% | 134.46 |
| `2xeNcxNhM9LfjnNfSWFTwo33AHH1FxP6WU1NcDrzpump` | 7.21 | 23.176 | 14.901 | 43 | 21.1% | 6.458 | 50.3% | 20.46 |
| `6CTitkVxTiXjSttZtvhU5f1rpwvb45N16WnRBEHnpump` | 5.34 | 10.764 | 6.984 | 18 | 22.9% | 0.000 | 50.2% | 25.89 |
| `JQdb87DnRQbmpn5cHb9sWKb7bRd8hjLXWP3vG6Kpump` | 5.01 | 10.234 | 3.833 | 16 | 28.7% | 0.000 | 50.2% | 4.83 |
| `9REveP7EeftzbCR2AbD3HpedMecBfHB8XJSmkUo7pump` | 5.19 | 28.284 | 3.632 | 31 | 15.7% | 3.394 | 50.2% | 15.69 |
| `FfLSv6txHtd8uKAb9YaaZBfmvRrePSoQvfJM4fTfpump` | 97.59 | 0.982 | 0.000 | 1 | 100.0% | 2.873 | 50.1% | 6.21 |
| `4Hzy7M5jWpThiGkQG3HpoHtCKXFxqtoG56N3uNntpump` | 7.50 | 8.945 | 1.877 | 13 | 10.9% | 2.163 | 50.1% | 25.27 |
| `BhpV82aanMSwVbzPCZmFf4MGEttW6dsptvtBMcbjpump` | 5.36 | 27.202 | 4.004 | 33 | 32.3% | 2.064 | 50.1% | 9.59 |

## What the first pass says

- The raw 434-candidate rule is not selective enough: only 90/429 resolved outcomes are positive; 339 are negative. It does, however, surface 62 +50% target hits.
- A blanket creator-sell veto would have removed winners: 30 of the 62 +50% target hits had zero creator sells in the preceding 10s, while 32 had some creator selling. Creator flow needs magnitude/timing/identity context, not a simplistic zero/nonzero switch.
- A universal low-concentration rule is not justified by this replay: the +50% list includes both highly concentrated and broadly distributed buys. Top-buyer share must be interpreted with wallet history and funding/relationship evidence.
- Run16's own current-session data can expose current creator selling and participant flows, but it cannot magically provide complete prior wallet reputation. Prior wallet intelligence must be joined from earlier archived sessions with strict earlier-slot/time cutoffs; missing history stays unknown.
- This replay does not meet the 3:1 win/loss count objective. Do not call it the strategy. It is a concrete candidate ledger for the next intelligence-based paired test.

## Reproducibility

- Artifact: `pumpfun-raw-52637027253-1` (ID `18197965634`).
- Run: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52637027253
- Candidate ledger CSV: `run16_constructed_trades.csv` (434 rows; includes all resolved/unresolved candidates and entry features).
- Cost assumptions: $1 stake, $58/SOL, recorded event fee bps, 130,000 lamports round-trip network fee; no independent slippage/latency haircut.