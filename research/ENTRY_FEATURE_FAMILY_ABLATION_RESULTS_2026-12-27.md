> **Superseded pending corrected replay (2026-12-27):** The strict-chain outcome replay used to produce this report did not receive `launches.jsonl`. It therefore excluded only the per-TradeEvent creator role and could misclassify the immutable declared launch creator as an external buyer after creator-field changes. The feature snapshots in this report used schema v2 and already excluded both creator identities, but the entry triggers and outcome labels may be contaminated. Do not use the reported family associations or counts as final. The corrected replay now accepts launch metadata and the S1–S5 development walk-forward is being rebuilt before Session 6 is opened. See [Session 6 confirmation protocol](SESSION6_FEATURE_FAMILY_CONFIRMATION_PROTOCOL_2026-12-27.md).

# Prior-only feature-family ablation results — 2026-12-27

## Execution

- Feature-family ablation implementation merged in PR [#10](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/10).
- Session-stratified metric correction merged in PR [#11](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/11).
- Validation for the corrected metrics: [52110714716](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52110714716), successful.
- Five-session rebuild and ablation: [run 52110787399](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52110787399), successful.
- Artifact: [17975634809](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52110787399/artifacts/17975634809).
- No Helius requests or new data collection. Session 6 was not accessed.

## Cohort accounting

| Measure | Count |
|---|---:|
| Strict replay candidate rows | 1,318 |
| No-entry abstentions (no external buy after two-slot wait) | 888 |
| Entry attempts | 430 |
| Resolved outcomes | 121 |
| Entered but unresolved | 309 |

The family analysis uses the 2-second pre-entry snapshot and a prior-session-only normalizer. Session 1 is a warm-up and receives no scores. In sessions 2–5, 959 feature-bearing mint snapshots were scored; 7 replay candidate rows in those sessions lacked a 2-second feature snapshot. Of the scored cohort, 110 entries had resolved outcomes: 15 positive net returns and 95 non-positive returns. Unresolved entries remain unresolved and are not relabelled.

## Family results

Scores are deterministic signed means of prior-session median/MAD-normalized features. The evaluation reports a sample-size-weighted mean of within-session Spearman correlations against resolved net exit return, within-session outcome permutations, and Benjamini-Hochberg q-values across five families.

| Family | Resolved n | Weighted within-session rho | Permutation p | BH q | AUC |
|---|---:|---:|---:|---:|---:|
| Market / curve | 110 | +0.038 | 0.705 | 0.705 | 0.351 |
| External flow | 110 | −0.054 | 0.586 | 0.705 | 0.472 |
| Participant | 110 | +0.074 | 0.470 | 0.705 | 0.482 |
| **Declared creator** | **110** | **+0.270** | **0.0035** | **0.0175** | **0.522** |
| Chain observability | 110 | +0.160 | 0.097 | 0.244 | 0.519 |

AUC is calculated only within sessions that contain both positive and non-positive resolved outcomes, then averaged across those sessions. **Only the Dec 26 session met that requirement**, so the AUC column is based on 52 scored entries in that one session (15 positive and 37 non-positive). It is not a multi-session winner-classification validation.

## What the creator result means

The creator family contains one feature: `launch_creator_net_sell`. Its direction is negative, so a higher family score means less selling by the declared launch creator relative to the earlier-session feature distribution.

The association with continuous net exit return was positive in all four scored sessions:

| Test session | Resolved n | Within-session rho |
|---|---:|---:|
| Dec 22 16:19 | 10 | +0.381 |
| Dec 22 17:19 | 26 | +0.269 |
| Dec 25 07:51 | 22 | +0.604 |
| Dec 26 11:13 | 52 | +0.114 |

This is the only family to survive the five-family permutation/BH correction. However, its AUC in the only session with both outcome classes is 0.522, close to chance. The current evidence therefore supports a possible association with *less adverse continuous returns / loss severity*, not a reliable classifier of winners or a proven profitable entry signal.

The result is exploratory because:
- there are only 110 resolved scored entries and 15 positive outcomes;
- all positive outcomes in the scored cohort occur in the Dec 26 session;
- unresolved entries (309 in the full cohort) are excluded from the resolved-return correlation and remain a major execution/coverage limitation;
- repeated wallet and creator participation across mints may create dependence;
- the creator feature is a single measured role, not beneficial ownership or a generalized creator-skill score.

## Other families

Market/curve, external flow and participant scores show no reliable association after within-session evaluation. Chain observability has a positive but non-significant association; it is a data-quality measure, not an economic entry signal.

## Decision

1. Do not promote any feature family to an entry rule from this result.
2. Keep declared launch creator and per-TradeEvent creator separate.
3. Treat launch-creator selling as a candidate risk/context feature for an independently preregistered confirmation test, not as a winner predictor.
4. Do not tune a creator threshold on sessions 1–5. Use Session 6 only after the feature definition and test protocol are frozen.
5. The current first-external-buy entry family remains the only executable entry family tested here. Alternative entry timing/trigger families have **not** yet been compared on matched exact reserve chains.

No entry, exit, sizing, fee or portfolio rule was changed. No live signing or real-money execution occurred.
