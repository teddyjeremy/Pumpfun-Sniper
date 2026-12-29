# Frozen selective strategy confirmation protocol — 2026-12-28

## Purpose

Confirm whether the selective entry and event-driven exit hypotheses generalize to a chronologically later, untouched archive. This protocol is frozen before acquiring or opening any new confirmation data.

The goal is positive conservative net expectancy from a small favourable subset. Trade count is not an objective. Zero candidates is an acceptable result.

## Frozen hypotheses

### Entry candidate screen

At chain position 1 of the earliest exact linear reserve component per mint:

`cumulative_external_net_sol / (post_virtual_sol_reserves / 1e9) > 0.02`

- External flow excludes the declared launch creator and event-creator wallets.
- Only native-SOL quote events are included.
- Use one earliest component per mint.
- No threshold tuning on the confirmation archive.

### Dynamic exit baseline

Exit at the first later state in the same exact reserve chain where:
- a complete five-external-event window exists; and
- the sum of external SOL buys minus sells over that window is non-positive.

There is no maximum holding time. If the trigger never occurs before archive end, retain the position as unresolved; do not force-close or score it as a loss/win.

The optional requirement for at least two external sells is a sensitivity variant only. It is not part of the frozen baseline because the two-session comparison did not show a consistent improvement.

## Mandatory entry eligibility gates

The market-flow candidate screen is not sufficient by itself. A candidate may proceed to strategy evaluation only when all required point-in-time gates are proven:

1. Verified Pump.fun curve/pool identity and native-SOL quote asset.
2. Security evidence is complete and valid for the decision slot; known hard failures reject, unknown evidence abstains.
3. Sellability is verified for the intended stake and token amount; unknown or failed sellability abstains.
4. Entry and exit quote/cost estimates include protocol and creator fees, network and priority fees, impact, slippage, and delay uncertainty.
5. The conservative net-utility lower bound is positive after all modeled costs.
6. Portfolio risk budget and concurrent-position capacity are available.
7. Entry age is proven to be within five minutes of launch using trustworthy launch and transaction timestamps. If timestamp evidence is missing, abstain.

No unknown state is silently treated as safe, zero cost, or zero risk.

## Confirmation data requirements

Use a new immutable archive collected after this protocol is frozen. Required fields include:
- launch timestamp and slot;
- transaction block time and transaction index where available;
- signature, instruction index, inner instruction index;
- exact quote mint and reserve transitions;
- protocol and creator fee schedules at each state;
- transaction fee, priority fee and fee payer evidence;
- wallet identity and strict point-in-time cross-mint history;
- point-in-time security and sellability evidence;
- official quote or a defensible execution-impact/slippage model.

Do not use an archive whose identity or session label is uncertain. Session 6 remains sealed and must not be opened, replayed, or used for tuning.

## Evaluation

Report the complete candidate funnel:
- total launches and valid native-SOL launches;
- security/sellability/cost/capacity abstentions;
- flow-screen candidates;
- executable entry candidates;
- dynamic exit resolved and unresolved counts;
- conservative net-return distribution, positive rate, p10, CVaR, worst loss;
- sensitivity to higher network/priority fees, impact, slippage, and delay;
- wallet-context incremental value beyond market-flow features;
- portfolio-level exposure and concurrent positions.

Do not report only resolved winners. Preserve unresolved and abstained counts beside every return summary.

A candidate screen is retained only if it improves conservative net outcomes on the untouched archive after all mandatory gates and costs. A positive mean alone is insufficient; inspect lower-tail risk and confidence intervals. If the evidence fails, reject or revise the hypothesis using training data only, then require another untouched confirmation archive.

## Approval boundary

No new RPC collection, historical backfill, live signing, trading, or deployment is authorized by this document. Obtain explicit user approval before starting a new collection. Existing Run13 and Session5 archives remain unchanged.
