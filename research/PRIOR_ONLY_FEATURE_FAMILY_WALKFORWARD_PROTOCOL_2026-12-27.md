# Prior-only feature-family walk-forward ablation — protocol

Date: 2026-12-27

## Question

Do market/curve, external-flow, participant, creator and chain-observability features contain distinct predictive information about outcomes under the existing first-external-buy entry family?

This is deliberately a pre-entry context ablation. It is not yet a comparison of alternative executable entry timings.

## Information cutoff and cohort

- One feature snapshot per mint: `snapshot_ms = 2000`.
- The strict replay requires the entry to occur after the two-slot wait, so the 2-second receipt-time snapshot precedes the evaluated entry family.
- Outcomes are joined by mint from the same session's strict exact-linear-chain event-fee replay at 100 bps adverse slippage per side.
- All replay rows are retained. No-entry abstentions, entered-unresolved paths and resolved TP/SL outcomes are reported separately.
- Only resolved outcomes enter the predictive rank/AUC statistics. Unresolved paths are not relabelled as losses.

## Families and fixed directional hypotheses

| Family | Features | Direction |
|---|---|---|
| Market / curve | price impact, price reclaim | Higher is favourable |
| External flow | net buy depth, buy depth, sell depth, buy acceleration, late net flow, sell acceleration, buy-flow decay, negative net flow | Demand/acceleration positive; selling/decay/negative flow negative |
| Participant | unique buyer rate, effective buyers, same-slot buyer breadth, top-buyer share | Breadth/diversity positive; concentration negative |
| Creator | declared launch creator net sell | Creator selling negative |
| Chain observability | connected event coverage, largest linked chain, creator identity coverage | Better evidence coverage positive |

The creator family uses the immutable declared launch creator field. The per-TradeEvent creator remains separate and is not treated as the original launch creator.

## Normalization and scoring

For each test session, each feature's median and 1.4826×MAD are computed from feature snapshots in earlier sessions only. If MAD is zero, IQR/1.349 is used; if that is also zero, scale 1.0 is used. Z-scores are clipped to [-4, 4]. Each family score is the unweighted mean of its available signed normalized features.

No labels, current-session distributions, fitted coefficients or threshold optimization enter score construction. Session 1 is a warm-up and receives no family scores. Prior-session feature statistics update only after the current session has been scored.

## Evaluation

- Sample-size-weighted mean of within-session Spearman correlations between family score and resolved net exit return.
- Session-stratified AUC, averaged only over sessions containing both positive and non-positive resolved outcomes. Sessions with one outcome class are explicitly non-evaluable; no cross-session pooled AUC is reported.
- Within-session outcome permutation test with a fixed seed and 2,000 permutations.
- Benjamini-Hochberg q-values across the five family tests.
- Per-session sample counts and association statistics.
- Full cohort accounting: candidate rows, no-entry abstentions, entry attempts, resolved outcomes and entered-unresolved paths.

## Interpretation limits

This test evaluates feature-family ranking on one fixed entry family. It cannot establish that a family produces a better executable entry time, fill, portfolio outcome or profitable strategy. It is a diagnostic for whether a family warrants a separate entry-construction experiment.

Repeated wallet participation across launches can violate independence. The small number of resolved winners also limits statistical power. A pooled AUC across sessions can be confounded by session-level outcome prevalence and score-distribution shifts, so the corrected implementation reports within-session AUC only. No family is promoted on this audit alone.

No Helius calls, new data collection, wallet signing or live trading. Session 6 remains untouched.
