# Three-session dynamic-rule audit — 2026-12-22

## Executive conclusion

No deployable or validated profitable strategy has been established. A narrow first-2-second flow filter produced positive exploratory averages in all three prior datasets under a simplified reserve-curve replay, but a stricter reserve-continuity audit showed that **18 of its 23 apparent trades were not verifiably exitable from the observed tape**. The positive averages are therefore not evidence of a real edge.

The most important result of this investigation is a data/replay finding: the earlier replay could skip discontinuous reserve observations and later mark a position at a stale state. In meme-coin launch trading, this can turn an unobservable dump or missing sequence into an apparently small loss or profitable exit. Any strategy report that ignores this is invalid.

## Data examined

Three previously collected datasets were inspected:

- Dec 21 baseline: 30-minute raw transaction dataset, reconstructed tape artifact.
- Dec 22 14:35 session: 30-minute Parsed Streams dataset.
- Dec 22 16:19 session: 15-minute Parsed Streams dataset.

Mayhem-mode events were excluded from the normalized analysis. Only Pump bonding-curve trade events in the first 10 seconds were used. The raw data have different schemas and collection completeness, so cross-session comparisons remain provisional.

## Candidate rule tested

A first-2-second filter was explored:

1. At least 2 distinct external buyer wallets.
2. External net buy volume / initial virtual SOL reserve >= 2%.
3. External sell volume / initial virtual SOL reserve <= 2%.
4. Largest external buyer share <= 90%.
5. Net flow in the most recent 500ms / initial virtual SOL reserve >= 0.5%.
6. Effective buyer count >= 1 (redundant once two buyers are required; retain only as a diagnostic, not a meaningful independent gate).

Entry was simulated only after a two-slot delay from the trigger slot. This is a conservative timing proxy, not a guaranteed execution model.

Exit assumptions: +12% take profit, -8% stop, otherwise time exit before 10 seconds. $1 stake, SOL=$58, 95 bps Pump fee on each side, 65,000 lamports network fee per side, and additional adverse slippage on each side. Curve entry/exit was approximated from virtual reserves using constant-product math.

The rule selected 23 candidate mints: 9 / 8 / 6 across the three sessions.

## Exploratory results before strict tape validation

| Additional slippage per side | Dec 21 mean | Dec 22 14:35 mean | Dec 22 16:19 mean | Combined mean |
|---:|---:|---:|---:|---:|
| 0.5% | +7.59% | +3.50% | +12.21% | +7.37% |
| 1.0% | +6.51% | +1.75% | +11.08% | +6.05% |
| 2.0% | +4.38% | -0.79% | +4.09% | +2.50% |
| 3.0% | +2.29% | -4.94% | +1.17% | -0.52% |

These figures are **not validated performance**. They are included to show how the candidate behaved under the earlier permissive replay. The rule was selected after examining these same datasets, so the figures are in-sample/exploratory.

Leave-one-session-out threshold selection (with the exit policy fixed) selected approximately the same first-2-second filter in each fold. The held-out exploratory means were positive, but the Dec 21 median remained negative and the sample sizes were only 5–9 trades. Exit-policy selection was not fully nested inside each fold, so this is not an unbiased cross-validation estimate.

## Critical correction: reserve-continuity audit

A stricter audit started from each simulated entry reserve state and required every subsequent observed trade to connect to the preceding reserve state. If the next event's inferred pre-trade reserves did not match the previous post-trade reserves within 3%, the price path was marked unresolved instead of skipping the gap and using a stale mark.

For the 23 candidates:

- 18 became unresolved due to a reserve-state discontinuity before a verifiable TP/SL/time exit.
- 5 had a fully verifiable path under this strict check.
- Only 1 of the 5 resolved paths hit TP; 2 hit SL and 2 ended as time exits.
- This is far too little evidence to claim profitability.

A particularly revealing example was a creator sell followed by a large reserve discontinuity. Using the creator-sale event's own post-state suggested an exit around +6%, while the next unambiguous later reserve state implied a loss around -66%. Because same-slot transaction ordering and execution timing are not fully known, neither price is a safe assumed fill. This demonstrates why same-slot and missing-event uncertainty must be modelled explicitly.

## Meme-coin-specific findings

1. **Creator inventory and exits matter more than a generic momentum score.** Several launches had large creator initial buys followed by substantial creator sells. Creator sales can precede abrupt curve repricing; a stop cannot guarantee its nominal loss limit when the next executable state is far below the trigger.
2. **The first 2 seconds can be misleading.** A launch can show multiple external buyers, positive net flow and no external selling, then experience a creator dump a few seconds later.
3. **Reserve-normalized flow is more useful than raw SOL volume**, but it is not enough without reliable reserve continuity and a creator/cluster risk model.
4. **A multi-wallet batch is not automatically independent demand.** Distinguish wallets, signatures, same-slot batches, and repeated wallet groups. Same-slot transaction index is unavailable in Parsed Streams, so receipt-time order must not be treated as chain order.
5. **A fixed stop is not a hard risk cap.** Meme-coin curve depth and transaction gaps can cause a stop to execute far below its nominal threshold or not be verifiable at all.

## Mathematical features worth retaining

- Reserve-normalized net flow: (external buys - external sells) / virtual SOL reserve.
- Buyer concentration: HHI and effective buyer count.
- Largest buyer share and top-2/top-3 volume shares.
- Late-window flow acceleration and event inter-arrival distributions.
- Creator buy/sell amount and creator share of early flow.
- Wallet recurrence and repeated co-buy graph features, computed strictly from prior launches only.
- Price impact per unit of normalized net flow, only on reserve-continuous segments.
- Change-point / second-wave features based on fresh-wallet arrival and renewed net flow.
- Fourier/wavelet descriptors only as secondary features. The first 10 seconds are short, sparse and non-stationary; spectral features must prove incremental value over event-rate and flow features.

## Required next model

Build a sequential, risk-first model, not a static classifier:

1. First 2 seconds: compute flow, buyer concentration, creator exposure, batch structure and data-quality confidence.
2. Candidate gate: require positive net flow, fresh-wallet breadth, low external sell pressure and a non-fragile price/flow relationship.
3. Confirmation: observe the next 1–2 slots; reject if creator selling, sell acceleration, reserve discontinuity, or buyer-flow collapse appears.
4. Entry: only after the confirmation event is actually observable; do not use same-slot receipt order as execution order.
5. Exit: TP/SL plus immediate creator-sell / flow-collapse exit triggers, but evaluate fills at the next executable state and report unresolved exits as unresolved or worst-case, never at stale prices.
6. Risk governor: cap session loss and exposure; stop opening new positions when execution quality or realized performance deteriorates. This can reduce losses but cannot guarantee a positive 30-minute result.

## What must be fixed before the next holdout

- Reconstruct transaction order using reserve-state transitions where possible, including same-slot events; retain ambiguous branches rather than silently discarding them.
- Track reserve-chain coverage from entry through exit. Any gap before exit invalidates the mark unless a defensible executable quote exists.
- Preserve per-event signature, instruction index, inner instruction index, slot, local receipt time and reserve pre/post state.
- Add creator-sell and repeated-wallet evidence without look-ahead.
- Add realistic priority-fee, ATA/rent, failed-inclusion and sellability scenarios. The current simulation does not model these.
- Freeze the rule and simulator before opening the currently running 30-minute collection.

## Decision

Do not deploy the candidate rule. It is a research lead only. The apparent positive return is overturned by the unresolved-exit audit. The next collection should test a revised reserve-continuity-aware sequential model, not validate the current candidate as profitable.
