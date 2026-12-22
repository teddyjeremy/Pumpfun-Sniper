# Second-Wave Wallet Novelty Audit — First 10 Seconds (2026-12-22)

## Question

Does the arrival of *new* external wallets during a breakout signal improve the quality of a potential second-wave entry?

This is a follow-up exploratory test on the existing Dec 21 and Dec 22 datasets. It does not collect new data and does not change the frozen strategy rules.

## Method

- Mayhem-mode events excluded.
- Use the existing breakout event detector: a price break above the preceding 1-second high, with at least two external buys from at least two wallets in the trailing 500ms and at least 0.15 SOL net external buying.
- At each signal, define an early-wallet set from external buyers observed in the first 2 seconds.
- Define second-wave wallets as external buyers in the trailing 500ms at signal time.
- A **fresh wallet** is a second-wave wallet not observed buying in the first 2 seconds. This is only a behavioural novelty label; it does not imply a new participant, independent owner, or coordinated wallet.
- Entry is the first external buy with a strictly later receipt timestamp than the signal. Same-timestamp events are not treated as ordered.
- Exit simulation: +8% take-profit, -5% stop-loss, otherwise last observed price mark in the first 10 seconds. Subtract a coarse 2.5 percentage-point round-trip cost proxy.
- Simulated price marks are reserve-ratio observations, not guaranteed executable fills. Receipt-time ordering is provisional; transaction indices are unavailable.

## Results

| Dataset | Cohort | n | Mean net return | Median | Positive |
|---|---|---:|---:|---:|---:|
| Dec 21 | All eligible breakout entries | 67 | -1.15% | +1.04% | 52.2% |
| Dec 21 | At least 2 fresh wallets | 59 | -1.76% | -2.56% | 47.5% |
| Dec 21 | Fewer than 2 fresh wallets | 8 | +3.41% | +4.22% | 87.5% |
| Dec 21 | At least 2 fresh wallets and >=50% fresh-wallet buy volume | 53 | -1.14% | +5.66% | 50.9% |
| Dec 22 | All eligible breakout entries | 18 | -3.18% | -6.52% | 38.9% |
| Dec 22 | At least 2 fresh wallets | 13 | -3.70% | -7.89% | 30.8% |
| Dec 22 | Fewer than 2 fresh wallets | 5 | -1.82% | +2.32% | 60.0% |

### Exit composition

- Dec 21, >=2 fresh wallets: 28 TP, 26 SL, 5 time exits.
- Dec 22, >=2 fresh wallets: 4 TP, 7 SL, 2 time exits.

The >=2-fresh-wallet subgroup did not improve results in either dataset. Its mean and positive rate were worse than the overall eligible cohort in both sessions. The small fewer-than-two subgroup looked better, but contains only 8 and 5 observations and cannot support a filter.

## Interpretation

**Reject fresh-wallet count as a positive second-wave entry feature for now.** The intuitive claim that a wave of new wallets is stronger than repeat participation did not replicate. In these samples, the arrival of multiple wallets that had not bought in the first 2 seconds was not evidence of better follow-through.

This does not establish that repeat buyers are beneficial, nor that fresh wallets are harmful. It only rejects this particular simple threshold as a validated positive filter.

## Limitations

1. Only two collection sessions; the Dec 22 cohort is especially small.
2. The event detector and wallet novelty definition are receipt-time based.
3. Same-slot transaction ordering is unknown.
4. A wallet absent from the first 2 seconds may have participated before the observed window or through an unobserved event.
5. No proof of common ownership, independence, or coordination is inferred from wallet addresses.
6. The 2.5pp cost is a coarse proxy; actual $1 bonding-curve quote, priority fees, latency, failed execution, and sellability are not modelled.
7. The test is exploratory and has not been promoted to the strategy scorecard.

## Decision

No new strategy module. Keep the existing conclusion: no approved profitable edge has been established. The next useful data improvement remains exact transaction index within each slot and complete, consistently timed first-10-second TradeEvent coverage.
