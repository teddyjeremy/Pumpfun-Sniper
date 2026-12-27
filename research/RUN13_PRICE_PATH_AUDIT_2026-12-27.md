# Run 13 first-ten-minute price-path audit — 2026-12-27

## Method

This audit uses the 281 non-Mayhem launches with a nominally complete first-ten-minute window. It reconstructs each mint's full exact virtual-reserve transition graph first. Only mints with one linear connected component are included; fragmented or ambiguous mints are not stitched together.

To respect the repository's transaction-final-state rule, the full chain is ordered first and then only the final same-mint TradeEvent for each transaction signature is retained as an executable observation. This matters because choosing the final TradeEvent before reconstructing the chain would replace the transaction's true starting state with an intermediate instruction state and incorrectly break reserve continuity.

Price is marked as \`virtual_sol_reserves / virtual_token_reserves\`. The baseline is the first connected chain event's inferred pre-state price. The decision point is the last final-transaction state with local launch-relative \`elapsed_ms <= 2,000\`. This matches the v0.2 filter's two-second decision point. The collection's receipt-time order had zero inversions along the included reserve chains.

## Coverage

- 281 complete-window launches entered the audit.
- 185 had one exact linear reserve path after final-transaction-state selection.
- 20 were excluded because their reserve histories remained fragmented across multiple components.
- 76 had no valid positive reserve transitions (35 had no TradeEvents; 41 had only zero-amount events).

The 185 analyzable paths comprise 22 filter passes, 152 filter failures and 11 launches without a recorded filter decision.

## All single-linear paths

| Measure | Filter passed (n=22) | Filter failed (n=152) | No decision (n=11) |
|---|---:|---:|---:|
| Median price at 2s vs first observed pre-price | 2.330x | 1.076x | 1.000x |
| Median maximum additional multiple after 2s | 1.061x | 1.000x | 1.000x |
| Median final multiple vs 2s price | 0.721x | 0.959x | 1.000x |
| Additional upside of at least 50% after 2s | 2 | 8 | 0 |
| Additional upside of at least 100% after 2s | 2 | 2 | 0 |
| Ended at or above the 2s price | 7 | 36 | 11 |

## Cleaner launch-baseline subset

Some first connected events are not marked as create transactions, so their first observed pre-price may already be after part of the launch move. Restricting the comparison to paths whose first chain event is the create transaction gives:

| Measure | Filter passed (n=16) | Filter failed (n=145) | No decision (n=11) |
|---|---:|---:|---:|
| Median price at 2s vs first observed pre-price | 2.056x | 1.085x | 1.000x |
| Median maximum additional multiple after 2s | 1.061x | 1.000x | 1.000x |
| Median final multiple vs 2s price | 0.622x | 0.959x | 1.000x |
| Additional upside of at least 50% after 2s | 0 | 7 | 0 |
| Ended at or above the 2s price | 3 | 35 | 11 |

## Interpretation

The v0.2 filter is strongly associated with a large move having already happened by its two-second decision point. In the 16 passing paths with a create-transaction baseline, the median reserve-price multiple was already 2.056x at the decision point. None then gained another 50% from that decision price, and the median final reserve-price mark was only 0.622x of the decision price by the end of the ten-minute window.

This suggests the current screen is a late momentum confirmation, not evidence of a good entry at two seconds. It may identify launches that have already experienced an early surge, but that is not the same as identifying a profitable continuation entry. The rejected group also contains later upside cases; the screen should not be treated as a winner/loser label.

## Limits

- These are reserve-price marks, not SDK-exact quotes, executable fills or net returns.
- Network fees, Pump protocol fees, creator fees, buyback/cashback/transfer fees, slippage, latency, priority fees and failed execution are not deducted.
- Only single-component linear mints are included; 96/281 launches are excluded from this price-path comparison.
- Receipt-time \`elapsed_ms\` is local observation timing, not exact chain execution time.
- This collection has no complete 30-minute post-launch observation windows. It cannot establish whether a coin reached 1.5x or 2x within 30 minutes.
- The passing create-baseline sample is only 16 mints. This is a diagnostic finding, not a validated trading rule or statistical proof.

## Research decision

Do not use the v0.2 two-second pass as an entry trigger. Preserve it as an audited collection cohort label. The next experiment should test whether a later pullback/reclaim entry after the initial surge offers any post-decision continuation, using the same exact reserve paths, final-transaction states, transaction fees and portfolio capacity. Keep all filter failures as controls. No new collection, RPC backfill, signing or live trading was performed; Session 6 remains sealed.
