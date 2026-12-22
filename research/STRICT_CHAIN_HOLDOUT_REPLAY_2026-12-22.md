# Strict reserve-chain $1 holdout replay — 2026-12-22

## Run and input

- Replay workflow run: `51148916019` (successful).
- Holdout collection run: `51121288970`.
- Replay artifact: `17583339474`.
- Frozen baseline input: replay run `51106776663`.
- No new Helius collection or queries were used for this replay.

The collection produced 1,338 launch records; 793 Mayhem launches and 2 completion-tail launches were excluded, leaving 543 launches in the replay audit. The audit matched 1,002 successful transactions to launch windows (650 buys, 352 sells), and processed 2,895 compact TradeEvent rows. There were no malformed matched transactions, failed matched transactions, missing slots, or missing receipt timestamps. Parsed Streams still provides confirmed-notification receipt time, not block time or transaction index.

## Reserve reconstruction coverage

The exact two-coordinate reserve graph reported:

- 2,895 input TradeEvent rows.
- 163 zero-amount / zero-reserve events excluded from price-state linking.
- 2,732 eligible events across 369 mints.
- 1,231 exact reserve transitions; 1,718 events linked to at least one other event.
- 1,014 eligible events isolated.
- 1,501 connected components, of which 487 contain multiple events.
- Largest component: 92 events.
- 588 exact transitions connect different signatures in the same slot.

The graph can order many same-slot transactions, but most eligible observations still do not belong to a continuous chain. A component boundary is a missing-state boundary for this replay; receipt-time proximity is not enough to bridge it.

## Frozen candidate replay

The strict replay re-applied the existing 2-second external-flow screen on priceable events:

- At least 2 distinct external buyers.
- External net buy flow / 30 SOL initial virtual reserve >= 2%.
- External sell flow / 30 SOL <= 2%.
- Largest external buyer share <= 90%.
- Net external flow in the final 500ms / 30 SOL >= 0.5%.

**7 of 369 priceable mints passed.** All 7 produced an entry attempt after the two-slot wait. This count differs from the earlier broad reconstruction screen count because this replay only screens rows that survive its positive-amount and positive-reserve priceability filters; do not mix the two denominators.

Entry was quoted hypothetically from the trigger buy's post-reserve state. An exit counted only if a later-slot event in that same exact linear reserve chain reached +8% TP or -5% SL. Same-slot events were not treated as a later exit opportunity, and disconnected observations were never used as exits.

| Entry mint (short) | Entry receipt ms | Later raw later-slot observations | First later observed spot change | Observed range vs entry |
|---|---:|---:|---:|---:|
| `6fQzaoHU…` | 2,807 | 17 | +9.36% after 208ms | +0.65% to +36.05% |
| `ACvwZPz5…` | 2,381 | 43 | +6.20% after 205ms | -10.14% to +74.51% |
| `xiUrgpD8…` | 2,546 | 122 | +1.58% after 421ms | -64.92% to +39.81% |
| `2NZhTcs1…` | 2,575 | 35 | +5.02% after 440ms | +5.02% to +69.62% |
| `7iN7AQDL…` | 2,707 | 31 | +3.27% after 508ms | +3.27% to +36.74% |
| `4hwtwnMn…` | 2,493 | 5 | -11.40% after 1,233ms | -29.71% to -11.40% |
| `c89FvVS6…` | 2,423 | 18 | +5.65% after 255ms | -38.45% to +12.55% |

These spot changes are descriptive reserve-ratio marks only. They are **not** executable P&L, not a sell quote, and not a valid substitute for a continuous path. The large discontinuities are precisely why they must not be used to claim a TP or SL.

### Strict result across all slippage settings

| Adverse slippage each side | Screen passes | Entry attempts | Resolved TP | Resolved SL | Unresolved |
|---:|---:|---:|---:|---:|---:|
| 0.5% | 7 | 7 | 0 | 0 | 7 |
| 1.0% | 7 | 7 | 0 | 0 | 7 |
| 2.0% | 7 | 7 | 0 | 0 | 7 |
| 3.0% | 7 | 7 | 0 | 0 | 7 |

All seven entries had zero later-slot continuous states in their entry component. Therefore there are **zero resolved trades**, and mean return, median return, and win rate are undefined. The seven are unresolved—not seven losses and not seven wins. Since no exit state was reached, slippage sensitivity cannot change the outcome.


### Entry-to-next-observation reserve gaps

For each entry, I inferred the first later-slot event's pre-state from its reported post-state and swap amounts, then compared that inferred pre-state with the entry event's post-state. The first later observation arrived 205–1,233ms after entry. The reserve gaps were:

| Mint | First later event | Virtual SOL pre-state gap | Virtual token pre-state gap |
|---|---:|---:|---:|
| `6fQzaoHU…` | 3,015ms | +2.581% | -2.516% |
| `ACvwZPz5…` | 2,586ms | -0.518% | +0.521% |
| `xiUrgpD8…` | 2,967ms | +0.614% | -0.610% |
| `2NZhTcs1…` | 3,015ms | +2.279% | -2.229% |
| `7iN7AQDL…` | 3,215ms | +1.248% | -1.232% |
| `4hwtwnMn…` | 3,726ms | -5.222% | +5.509% |
| `c89FvVS6…` | 2,678ms | +3.242% | -3.140% |

The signs are consistent with a curve moving between the two observed states, but the gap is not itself a reconstructed trade. It may represent one or more omitted swaps, a non-TradeEvent reserve mutation, or a field/amount semantic difference. We cannot select among those explanations from the reserve graph alone.

Two entries have same-slot exact successors after the entry event (one successor for `6fQzaoHU…`, two for `4hwtwnMn…`); the other five have no successor in their entry component. **None has a later-slot exact successor.** This isolates the immediate engineering target: explain the first post-entry state discontinuity, rather than changing entry thresholds or exit levels.

## What this tells us

1. **The frozen screen is selective but not validated.** It selected 7 of 369 priceable mints in this holdout. A small selected set is not evidence of positive expectancy.
2. **The bottleneck is still the tape after entry.** All seven candidates had later raw trade observations, but none had a continuous later-slot reserve path from its entry event.
3. **Discontinuous spot marks can be violently misleading.** Some disconnected later marks are tens of percent away from the entry mark. Treating them as if they were reachable fills would fabricate performance and hide gap risk.
4. **A hard -5% stop is not demonstrated.** One candidate's first later observed spot mark was already -11.4%, but the missing transition prevents us from knowing the actual path or executable stop fill.
5. **No edge is established.** This run does not validate the dynamic screen or the +8%/-5% exit policy. Keep the strategy research-only.

## Next engineering work

Do not loosen the continuity rule or mark at disconnected prices. Instead, investigate why the reserve graph splits after entry:

- For each of the seven mints, compare the entry event's exact post-state with the inferred pre-state of the first subsequent event, and quantify the two reserve-coordinate gaps separately.
- Check whether the gap can be explained by missing TradeEvent notifications, non-TradeEvent curve mutations, parser amount semantics, or an incomplete event stream.
- Use the already-collected raw transaction artifact to recover any missing swaps and test whether the recovered transitions bridge the gap. Do not spend Helius credits for this step.
- Preserve multiple plausible paths as ambiguous; do not greedily join by receipt time.
- Only after a continuous post-entry chain is recovered should the fixed-$1 TP/SL replay be rerun.

## Replay assumptions and limitations

- Hypothetical $1 stake; SOL/USD fixed at $58.
- 65,000 lamports network fee per side.
- Pump curve fee approximated once at 95 bps per side; creator/buyback allocation is not added again.
- Adverse slippage haircuts of 0.5%, 1%, 2%, or 3% on both sides.
- Constant-product curve approximation, not exact SDK quotes.
- No priority-fee variability, ATA/rent costs, transaction inclusion or latency model, failed submissions, or actual sellability.
- Entry and exit are hypothetical paper fills; no wallet signing or live trading.
