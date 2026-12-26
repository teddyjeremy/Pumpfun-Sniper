# Corrected creator-sell portfolio replay — 2026-12-27

## Decision

**Reject the apparent creator-sell exit edge from the earlier threshold audit.** That audit used the entry event's `pre_state` to price the hypothetical buy. The committed dynamic-exit evaluator enters against the entry event's `post_state`. The mismatch changed the simulated token quantity and overstated the creator-aware exit return. The earlier +1.92 percentage-point pooled improvement is not a valid matched comparison.

The corrected replay uses the exact post-entry reserve state, the existing event-fee schedule, 100 bps slippage on each side, and 65,000 lamports network fee on each side. It retains confirmed creator identity (`creator == create_user`), linear reserve components, strict-before-baseline-exit creator triggers, and next-later-slot fills.

## Portfolio results

The matched candidate queue contains 127 entry candidates across sessions 4 and 5. Under the existing cumulative session risk budget (0.1% of $1,000), three concurrent slots, 100% stress-loss sizing and 20-bps entry depth cap:

| Measure | No creator rule | Creator sale >=0.5% reserve | >=1% reserve | >=2% reserve |
|---|---:|---:|---:|---:|
| Accepted positions | 89 | 89 | 89 | 89 |
| Resolved | 85 | 85 | 85 | 85 |
| Unresolved | 4 | 4 | 4 | 4 |
| Capacity/budget abstentions | 38 | 38 | 38 | 38 |
| Wins / losses | 9 / 76 | 9 / 76 | 9 / 76 | 9 / 76 |
| Realized net PnL | -$1.044610 | -$1.046102 | -$1.046102 | -$1.044610 |
| PnL change vs baseline | — | -$0.001491 | -$0.001491 | $0.000000 |

Session-level PnL:
- Session 4 baseline: -$0.545997. The two admitted positions meeting the 0.5%/1% threshold fill at the same slot as the baseline dynamic exit; there is no earlier slot release.
- Session 5 baseline: -$0.498614. Eight admitted positions meet the 0.5%/1% threshold. Seven fill at the same slot as baseline; one exits one slot earlier, reducing a profitable result from +17.50% to +17.04%.
- At the 2% threshold, five admitted positions trigger (one in session 4, four in session 5), but none changes the baseline fill slot or portfolio PnL.

There are no additional entries admitted by capacity reallocation. Session 4, the capacity-constrained session, has no admitted position exiting earlier under the corrected trigger/fill comparison. Session 5 has no baseline capacity abstentions. Therefore no freed slot is available to admit an additional candidate in either session.

## What the corrected result says

- Creator sales can occur before the dynamic-exit fill, but in these observations the next-later-slot fill is usually the same slot the existing dynamic exit already uses.
- The only earlier fill under the 0.5%/1% rule sacrifices a small part of a winner; no losing position is rescued by an earlier fill.
- The 2% threshold produces no portfolio-level change.
- No threshold improves total realized PnL, resolved count, unresolved exposure, or admission count.
- This is a negative result for this particular rule and these two sessions, not proof creator behaviour has no informational value.

## Correction to the previous threshold audit

The earlier report `CREATOR_SELL_SIZE_THRESHOLD_AUDIT_2026-12-26.md` stated a +1.92 pp pooled improvement across 12 positions and +2.24 pp for the 0.5%/1% subset. Those return deltas are invalid because the hypothetical buy was quoted at `pre_state`, not the actual replay's `post_state`. Do not use those improvements in strategy decisions. The trigger inventory and reserve-relative sale-size descriptions may still be used as descriptive observations, but the return comparison is superseded by this corrected report.

## Reproducibility and limits

- Corrected audit implementation: `analysis/corrected_creator_sell_portfolio_audit.py`.
- Inputs: session-4 replay artifact 17928559529 and chain/launch archives 17929202744 / 17836143698; session-5 replay/chain artifact 17929278445 and launch archive 17908963578.
- The corrected portfolio comparison reuses the existing chronological admitted-entry queue and its recorded stake allocation. It checks whether creator-aware fills occur earlier than the baseline exits; because no earlier fill occurs in the capacity-constrained session, no previously abstained entry can become eligible. This establishes zero capacity reallocation for these observed queues without inventing hypothetical fills for capacity-abstained entries.
- Quote arithmetic remains a constant-product approximation, not the official Pump SDK quote. Priority fees, ATA/rent and other omitted costs remain outside the model.
- This is research-only. No live signing or real-money execution is enabled. Session 6 remains untouched.

## Decision

Do not use creator-sale thresholds as an exit rule or veto. Preserve creator sell size, timing and reserve-relative pressure as descriptive features for future incremental-value tests. The earlier positive edge claim is withdrawn.
