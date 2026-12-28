# Run 13 late-entry replay: 10 seconds to 5 minutes — 2026-12-28

## Research question

The earlier matched Run 13 entry study selected first external buys only before 10 seconds. The intended strategy can enter up to five minutes after launch. This replay tests the first eligible external buy strictly after 10,000ms and strictly before 300,000ms, using the existing ten-minute exact reserve chains.

This is a timing-window diagnostic, not a selective entry signal.

## Frozen entry and execution rules

- Same approved Run 13 complete-ten-minute non-Mayhem cohort: 281 launches.
- 205 mints had usable positive reserve transitions on exact linear chains.
- Preserve the existing first-two-second maximum-slot screen and two-slot delay.
- Select the first external buy with `10,000 < elapsed_ms < 300,000`, one entry per mint.
- Screen mode is `all`; no new feature gate is introduced.
- 126 entry candidates; 79/205 usable mints abstained because no qualifying external buy occurred in the window.
- All 126 selected entries had immutable declared launch-creator identity; no creator was selected as an external buyer.
- 11 entries had no later executable reserve state; these and all other unresolved outcomes remain unresolved.

Exits are the existing event-driven dynamic policies. `exit_horizon_ms=0`; no timed max-hold exit is used. Trigger and next-executable fill remain separate. Disconnected reserve components are never stitched.

## Fee-model correction

The first exploratory replay used exact transaction fees from the observed signature supplying the event/fill. That is not the hypothetical bot's own fee. One observed transaction carried 1.611005 SOL in fees. This exact-signature fee mode is retained only as a diagnostic and is **not used for profitability conclusions**.

The corrected replay uses two causal hypothetical fee estimates:
- `prior_slot_p50`: median unique transaction fees across the latest 32 strictly prior slots.
- `prior_slot_p90`: 90th percentile across the latest 32 strictly prior slots.

The current event's exact signature fee is excluded. A slot cache preserves the fee estimator's latest-32-prior-slots and nearest-rank semantics. Event protocol/creator fees remain enabled. Priority fees are represented by the prior-slot distribution; ATA/rent and other instruction-specific costs may remain absent.

At the 100bps setting, the v6 resolved-entry fee estimates had:
- p50 mode: median entry fee 30,228 lamports and median exit fee 29,250 lamports.
- p90 mode: median entry fee 555,000 lamports and median exit fee 512,512 lamports.

The difference matters materially for a $1 stake. A real bot's priority-fee policy must be fixed before claiming live expectancy.

## Adaptive combined v6 results

All returns below are **resolved-only**. Unresolved positions are not assigned terminal returns.

| Fee estimate | Slippage each side | Resolved / 126 | Unresolved | Wins / losses | Mean net return | Median net return | Profit factor |
|---|---:|---:|---:|---:|---:|---:|---:|
| Prior-slot p50 | 50bps | 88 | 38 | 23 / 65 | +1.55% | -4.05% | 1.30 |
| Prior-slot p50 | 100bps | 88 | 38 | 21 / 67 | +0.74% | -4.93% | 1.13 |
| Prior-slot p50 | 200bps | 90 | 36 | 20 / 70 | -1.04% | -6.77% | 0.84 |
| Prior-slot p90 | 50bps | 90 | 36 | 14 / 76 | -5.84% | -10.59% | 0.45 |
| Prior-slot p90 | 100bps | 91 | 35 | 13 / 78 | -6.75% | -11.39% | 0.40 |
| Prior-slot p90 | 200bps | 93 | 33 | 10 / 83 | -8.55% | -12.68% | 0.33 |

The p50 50bps and 100bps resolved-only means are slightly positive, but this is not a robust edge:
- The median is negative at every p50 slippage setting.
- At 100bps, only 21 of 88 resolved entries were winners.
- The same four large winners account for most of the positive mean. Removing those four leaves a mean of -3.88% at 100bps and -3.13% at 50bps.
- At 200bps the p50 mean and profit factor are already negative.
- All three p90 scenarios are negative on both mean and median.
- Approximately 29–30% of all entries remain unresolved, so resolved-only results are not full-cohort expectancy.

Pure trailing and pure flow-exhaustion policies show high conditional means, but resolve only 38/126 and 43/126 entries in the p50 100bps run. Their unresolved rates make those conditional returns selection-biased; neither is promoted.

## Entry-age distribution

| Launch age at entry | Entries | Resolved v6 outcomes at p50 / 100bps |
|---|---:|---:|
| 10–30 seconds | 86 | 73 |
| 30–60 seconds | 18 | 9 |
| 1–3 minutes | 19 | 5 |
| 3–5 minutes | 3 | 1 |

Most candidates occurred shortly after ten seconds. The 1–3 minute group has only five resolved outcomes, with a negative median; the 3–5 minute group has only three candidates. There is not enough evidence to identify a profitable later sub-window.

## Decision

**Do not promote the first-external-buy 10s–5m rule.** It is not sufficiently selective and does not demonstrate robust positive expectancy after conservative costs. The small positive p50 resolved-only mean is driven by four large winners, disappears when those four are removed, and turns negative at 200bps. The p90 fee scenarios are negative throughout.

No entry threshold, exit formula, or holding timer is changed. No new feature grid is justified by this result. The existing studies on early sell pressure, pullback/reclaim, creator behaviour, buyer concentration and wallet intelligence should not be repeated under new names.

There is currently **no Run 13 strategy candidate that meets the promotion standard**. Keep the live bot disabled and Session 6 sealed. Before using an independent holdout, a genuinely new, pre-registered selective entry hypothesis and its fee/execution protocol must be defined. Do not keep searching thresholds on this same cohort.

## Reproduction and safeguards

- Dynamic replay supports configurable exclusive entry bounds; defaults remain 2,000ms–10,000ms.
- Validation: [GitHub Actions run 52265086529](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52265086529), artifact `run13-late-entry-10s-to-5m`.
- Six corrected runs: p50 and p90 prior-slot fees at 50, 100 and 200bps adverse slippage per side.
- Research-only; no RPC, new collection, historical backfill, wallet signing, or live trading.
