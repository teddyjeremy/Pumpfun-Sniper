 > **SUPERSEDED — DO NOT USE THE RETURN-IMPROVEMENT FIGURES BELOW.** The audit priced the hypothetical entry using the event pre-state rather than the actual replay post-state. This overstates the creator-aware exit return. The corrected post-state portfolio replay withdraws the reported +1.92 pp pooled improvement and finds no portfolio edge. See [corrected report](CORRECTED_CREATOR_SELL_PORTFOLIO_REPLAY_2026-12-27.md) and [corrected implementation](../analysis/corrected_creator_sell_portfolio_audit.py).

# Creator sell size-threshold audit — exact-chain matched exits (2026-12-26)

## Executive result

A stricter creator-sell-aware exit test was run on the existing session-4 and session-5 portfolio replay artifacts. It requires a confirmed launch creator identity (`creator == create_user`), a creator sell strictly after the bot entry, and that sell to occur in a strictly earlier slot than the baseline adaptive-v3 exit. The fill is the first fee-complete reserve state in a later slot.

There were **12 unambiguous matched positions**: 4 in session 4 and 8 in session 5. The first-later-slot creator-aware exit had a higher modeled net return than adaptive-v3 in all 12:
- Session 4: mean improvement **+0.23 percentage points**, median +0.15 pp.
- Session 5: mean improvement **+2.76 pp**, median +2.79 pp.
- Pooled: mean +1.92 pp, median +0.63 pp.

This is a promising hypothesis, not an approved edge. The sample is tiny, all observations are selected on having a creator sell before the baseline exit, thresholds are exploratory, and the test does not reallocate freed portfolio capacity.

## Data and execution

Inputs are existing artifacts only:
- Session 4 final recovered chain and session-risk-budget replay: run 51993901922 / artifact 17928559529, plus chain archive artifact 17929202744.
- Session 5 adaptive-v3 delay-0 replay and exact chains: artifact 17929278445.
- Session 4 and 5 launch metadata: raw artifacts 17836143698 and 17908963578.

The audit retains every reserve-chain component per mint and locates the entry in the exact component. This avoids silently overwriting one component with another. Entry matching uses the replay's source line; only if that line namespace differs does it accept a unique exact slot + entry wallet + buy match.

Execution assumptions:
- Same entry candidates, position sizes and stakes as the adaptive-combined-v3 session-risk-budget replay.
- Launch creator is accepted only when launch `creator` equals `create_user`; the mutable TradeEvent creator field is not used as the identity.
- Only linear reserve components are used.
- Trigger must be strictly after entry and strictly before the v3 exit slot. Creator sales in the same slot as the v3 exit are not ordered against that exit.
- Fill is the first complete-fee reserve state in a strictly later slot.
- Event protocol + creator fees, 100 bps adverse slippage on each side and 65,000 lamports network fee on each side.
- Constant-product reserve quote approximation using the same integer arithmetic as the existing replay; this is not the official Pump SDK quote.

## Trigger characteristics

| Metric | Session 4 (n=4) | Session 5 (n=8) |
|---|---:|---:|
| Median creator SOL sold | 0.358 SOL | 0.903 SOL |
| Median creator sale / pre-sale virtual SOL reserve | 0.97% | 1.99% |
| Median creator share of same-slot sell SOL | 100% | 100% |
| Median reserve-derived price move on creator sell | -1.92% | -3.94% |

All 12 strict-before-slot creator sells were the first confirmed creator sale after entry and before the v3 exit slot. In 3 session-4 paths and 8 session-5 paths, a creator sale was also observed in the same slot as the v3 exit. Same-slot transaction order is unavailable, so those same-slot events were not treated as earlier warnings. The counts can overlap with paths that also had a separate earlier-slot trigger.

## Threshold sensitivity

Thresholds were evaluated on the 12 strict-trigger positions. They are sensitivity checks, not optimized cutoffs.

| Trigger threshold | Positions | Session 4 | Session 5 | Mean improvement, pooled | Better / worse |
|---|---:|---:|---:|---:|---:|
| Any confirmed creator sale | 12 | 4 | 8 | +1.92 pp | 12 / 0 |
| Sale >=0.5% of virtual SOL reserve | 10 | 2 | 8 | +2.24 pp | 10 / 0 |
| Sale >=1% of virtual SOL reserve | 10 | 2 | 8 | +2.24 pp | 10 / 0 |
| Sale >=2% of virtual SOL reserve | 5 | 1 | 4 | +2.09 pp | 5 / 0 |
| Sale >=5% of virtual SOL reserve | 0 | 0 | 0 | Not estimable | — |
| Creator >=80% of same-slot sell SOL | 11 | 4 | 7 | +1.80 pp | 11 / 0 |

The 0.5% and 1% cutoffs select the same ten observations. Raising the threshold to 2% reduces the cohort to five. A 5% threshold has no observations, so no conclusion can be drawn there. The creator share-of-flow threshold also adds little discrimination because the creator is usually the only observed seller in that slot.

## Interpretation and limitations

1. The result suggests that **creator sell size relative to the reserve** may be more useful than a binary creator-sold flag. A 0.5%–2% reserve-relative sell was common in the observed triggers.
2. The apparent benefit is an earlier exit at the next eligible later-slot reserve state. It is not proof the creator sell predicts further decline; the creator sale itself has already moved the curve.
3. This is conditional analysis of the subset with a confirmed creator sell strictly before v3 exit. It does not estimate the false-alarm rate across all entries, winners sacrificed across the full candidate universe, or portfolio-level expectancy.
4. It does not re-run the full entry queue after earlier exits free slots. Therefore it does not measure capacity reallocation or whether newly admitted candidates improve total portfolio PnL.
5. Same-slot ordering, unresolved paths and chain-component coverage remain explicit. The 12 counted positions were resolved and had an eligible later-slot fill; this does not establish that unresolved cases would also be executable.
6. Thresholds were inspected on the same 12 observations. They must be frozen before any independent confirmation.

## Decision and next test

- **Do not promote** a creator-sale exit or any threshold yet.
- Carry a continuous creator-sell pressure feature: creator SOL sold / pre-sale virtual SOL reserve, creator token amount / virtual token reserve, creator share of same-slot sell SOL, and price/impact change.
- Next, run a full chronological portfolio replay with the same entry queue, max concurrent slots and risk budget. When a creator exit frees a slot, allow the next eligible candidate to enter only if its entry time is still valid and its exact chain is executable. Compare no creator rule, 0.5% reserve-relative threshold, 1% threshold and 2% threshold. Report new entries admitted, capacity conflicts, false alarms, winners sacrificed, losses avoided, unresolved exposure and portfolio net PnL.
- Freeze the threshold definitions before using session 6. Session 6 remains untouched for independent confirmation.

No new data collection was required. No live signing or real-money execution is enabled.
