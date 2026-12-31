# Broad-Pressure Entry Attribution — Latest Short Cohort (2026-12-30)

## Scope and provenance

This is an entry-time attribution of the six trades selected by the existing `pressure_broad` route in the latest raw collection replay.

- Raw collection artifact: `18266004047`
- Replay run: `52821926222`
- Replay output artifact: `18270066787`
- Paired dataset: 14,958 decision examples, 14,958 chain states, 136 unique mints, 142 chain components.
- Collection quality caveat: only 12 of 321 evaluated launches passed collector eligibility; 20,664 trade-event rows were captured, repeated stream disconnects occurred, and the observed event span was short (median about 69 seconds across mints with events). This is not a clean 30-minute holdout.

The replay's broad-pressure entry is at chain position 1 (two observed chain events), with:
`external_net_sol / (post_virtual_sol_reserves / 1e9) > 0.08`.
The strict-pressure route uses the same entry position and requires the ratio to be strictly greater than 0.10. Both use the existing first later complete five-event exhaustion exit: external net SOL <= 0 and at least two external sells.

Returns below are the existing reserve-quote proxy net returns after the recorded per-side fees and 65,000-lamport network fee per side. They are not observed live fills.

## The six broad-pressure trades

| Mint (prefix) | Pressure ratio | External buyers | Top-buyer share | Creator net sell SOL* | Reserve spot-price change | Net proxy return | Outcome |
|---|---:|---:|---:|---:|---:|---:|---|
| `5FgZPUjg` | 11.13% | 1 | 100.0% | -0.55 | +31.30% | +20.19% | Win |
| `B2dT88Rv` | 8.03% | 1 | 100.0% | -14.81 | +163.81% | -2.75% | Loss |
| `Dsuq38zN` | 16.67% | 2 | 51.11% | 0.00 | +44.01% | +3.37% | Win |
| `7jDc1GbJ` | 32.04% | 2 | 99.21% | 0.00 | +116.50% | +25.68% | Win |
| `7HyDgMut` | 8.58% | 1 | 100.0% | -1.25 | +29.83% | +5.61% | Win |
| `DccrJoM8` | 9.72% | 1 | 100.0% | -5.00 | +66.99% | +24.43% | Win |

*The creator feature is launch-creator net sell SOL on this mint within the captured events through the entry decision. Negative means net creator buying, not creator selling. It is not a measure of holdings, other mints, linked wallets, or complete developer activity.

## What the entry-time evidence says

1. **The only loss is in the broad-only 8%-to-10% pressure band.** Raising the existing pressure threshold from >8% to >10% removes the loss, but also removes two winners (`7HyDgMut` and `DccrJoM8`). On this cohort, strict pressure is 3 wins / 0 losses; broad pressure is 5 wins / 1 loss. This is a trade-frequency versus hit-rate trade-off, not proof that either threshold generalizes.
2. **Buyer count and concentration do not explain the loss.** The loser has one external buyer and 100% top-buyer share, but four of the five winners have exactly the same values. The remaining winner has two buyers but 99.21% concentration. A multi-buyer requirement or concentration veto would reject winners and is not supported here.
3. **The loser has two unusual diagnostics, but neither is a validated gate.** It has the largest magnitude of captured creator net buying (-14.81 SOL) and the largest entry-time reserve spot-price change (+163.81%). However, a winner also entered after a +116.50% reserve spot-price change and another winner had creator net buying of -5.00 SOL. The sample is too small to establish a safe cutoff.
4. **Do not infer creator selling from a negative value.** The sign is easy to misread: the loser’s -14.81 SOL means the launch creator was a net buyer in the captured first two events. A threshold that removes this one loss would be an in-sample fit unless frozen and tested on an untouched cohort.
5. **The broad-only additions are mixed.** They contribute two winners (+5.61% and +24.43%) and one loser (-2.75%). Removing all broad-only trades improves the observed win/loss count but sacrifices profitable opportunities.

## Decision

- Keep strict pressure >10% as the frozen research baseline; do not replace it with >8% based on this short cohort.
- Keep broad pressure >8% as an exploratory candidate family only. Its 5:1 count ratio is based on six trades and is not evidence of a durable 5:1 strategy.
- Do not add buyer-count, top-buyer-share, creator-flow, or reserve-momentum gates from this six-trade comparison. The creator and momentum differences are hypotheses for a separately frozen transfer test, not rules to deploy.
- Do not merge pullback/reclaim into this entry family. Its broad-cohort results in the same replay were materially weaker.
- Next validation must use an independently collected, adequately captured cohort and replay nonzero entry delay, adverse slippage, transaction failures, and realistic fees. The current reserve proxy and short collection do not establish executable profitability.

## Execution caveat

This replay uses constant-product reserve quotes, recorded fee basis points, a fixed network-fee assumption, and the existing event-derived exit. It does not contain official Pump.fun SDK-sized quotes, measured priority fees, signed fills, measured transaction inclusion latency, or empirical failed-transaction behavior. The entry decision is only available after the triggering events have been observed; a zero-delay reserve-state fill is not a demonstrated achievable live fill.
