# Three-session dynamic regime walk-forward — 2026-12-24

Status: completed research replay. This is not a profitable strategy finding. No live execution, signing, or new Helius collection was used.

## Run and reproducibility

- Workflow run: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51617638163
- Artifact: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51617638163/artifacts/17781716094
- Artifact ID: 17781716094
- Source commit: 165ba82721a2ac6781581170bf620528987e9eee
- Sessions, in chronological order:
  1. Dec 22 14:35 UTC — collection run 51083999841
  2. Dec 22 16:19 UTC — collection run 51107721959
  3. Dec 22 17:19 UTC — collection run 51121288970

The workflow downloaded the existing raw artifacts, reconstructed reserve transitions, generated causal first-10-second features, ran strict-chain replay at 50/100/200/300 bps adverse slippage per side, and then ran the chronological evaluator. It made no Helius requests.

## Cohort and feature coverage

| Session | Eligible launches | Feature-bearing launches | Coverage |
|---|---:|---:|---:|
| 14:35 | 432 | 349 | 80.8% |
| 16:19 | 368 | 238 | 64.7% |
| 17:19 | 543 | 367 | 67.6% |
| **Total** | **1,343** | **954** | **71.0%** |

The pipeline emitted 19,070 causal snapshots. A launch without a usable positive-amount, positive-reserve trade event in the first 10 seconds has no feature row; this is not automatically a bearish label.

### Regime composition at the 2-second attribution checkpoint

The attribution checkpoint is 2,000ms; if absent, the evaluator uses the first available snapshot at or after 1,500ms.

| Regime hypothesis | Launches | Share |
|---|---:|---:|
| Organic expansion | 294 | 30.8% |
| Unknown / abstain | 276 | 28.9% |
| Whale impulse | 193 | 20.2% |
| Exhaustion | 112 | 11.7% |
| Distribution | 41 | 4.3% |
| Coordinated accumulation | 29 | 3.0% |
| Second wave | 9 | 0.9% |

The mix changed by session. Organic expansion rose from 27.2% to 31.9% to 33.5%; unknown fell from 34.4% to 28.2% to 24.3%; exhaustion rose to 15.5% in the last session. These are outputs of transparent, hand-weighted structural hypotheses, not calibrated probabilities or verified market truths.

## Two replay cohorts: frozen screen versus all-mint labels

The frozen cohort preserves the previous five-condition 2-second early-flow screen. It produced 25 attempts across the three sessions (13, 5, 7).

The all-mint diagnostic cohort bypasses that early-flow screen. It includes every mint with at least one first-2-second observation, then uses the same conservative hypothetical entry: first external buy after the 2-second checkpoint and at least two slots after the maximum observed first-2-second slot. It produced 960 attempts (352, 240, 368). This is a label-generation benchmark, not a proposed strategy.

### Frozen-screen cohort

| Slippage per side | Attempts | TP | SL | Unresolved |
|---:|---:|---:|---:|---:|
| 0.5% | 25 | 0 | 0 | 25 |
| 1.0% | 25 | 0 | 0 | 25 |
| 2.0% | 25 | 0 | 5 | 20 |
| 3.0% | 25 | 0 | 5 | 20 |

The old screen still has no confirmed TP on a continuous later-slot reserve chain in these sessions.

### All-mint diagnostic cohort

| Slippage per side | Attempts | TP | SL | Unresolved | Mean resolved net | Median resolved net |
|---:|---:|---:|---:|---:|---:|---:|
| 0.5% | 960 | 1 | 23 | 936 | -13.71% | -8.49% |
| 1.0% | 960 | 1 | 24 | 935 | -14.22% | -9.03% |
| 2.0% | 960 | 0 | 61 | 899 | -8.76% | -6.55% |
| 3.0% | 960 | 0 | 62 | 898 | -10.56% | -8.45% |

The resolved subset is heavily negative. The worst resolved net returns were approximately -66% to -68%, confirming that a nominal -5% stop is not a hard maximum loss when reserve states gap or execution paths are incomplete.

The unresolved rate is very high, so resolved-only win rates and means are conditional on observing a continuous exit path. They are not unbiased estimates of all-launch expectancy.

### Why so many labels remain unresolved

Across the 960 all-mint attempts:

- 657 had no external buy after the two-slot wait.
- 279 had an entry but no continuous later-slot reserve-chain TP/SL at 0.5% slippage.
- 278 had no continuous later-slot TP/SL at 1.0%.
- 242 had no continuous later-slot TP/SL at 2.0%.
- 241 had no continuous later-slot TP/SL at 3.0%.

Higher slippage causes more observed paths to cross the -5% stop threshold. The resulting increase in resolved losses is not improved data quality or better performance.

## What the regime labels say about resolved outcomes

At 1.0% slippage, the 25 resolved all-mint outcomes were:

- Organic expansion: 7 resolved, all 7 SL.
- Exhaustion: 13 resolved, all 13 SL.
- Whale impulse: 1 TP and 1 SL.
- Unknown: 2 SL.
- Coordinated accumulation: 1 SL.
- Distribution and second wave: no resolved exits.

At 2.0% slippage, there were no TPs. Organic expansion had 34 resolved exits and all 34 were SL; exhaustion had 15 SL; the remaining regimes had only 1–7 resolved outcomes each, all SL.

The one whale-impulse TP at 0.5–1.0% slippage does not survive the 2.0% slippage replay. It is one observation, not evidence of a robust whale strategy.

## Why the adaptive policy abstained

The evaluator produced zero paper candidates across all 19,070 snapshots at every slippage setting.

This is the intended conservative behaviour:

- At 0.5–1.0% slippage, no expert accumulated 20 resolved TP/SL outcomes, so the estimates remained uncalibrated and could not claim a positive edge.
- At 2.0–3.0%, organic expansion crossed the 20-resolved-observation threshold, but its resolved outcomes were 34/34 SL and 35/35 SL respectively. Its estimated utility was therefore negative.
- Other regimes remained too sparse to establish a positive edge.
- Time and unresolved outcomes were not converted into TP or SL labels.

This is not a model failure. It is evidence that the current sample does not justify a positive expected-utility entry decision.

## Reserve reconstruction quality

Exact reserve-transition summaries (zero-tolerance edges):

| Session | TradeEvent rows | Exact edges | Linked events | Isolated events | Largest component | Same-slot cross-signature links |
|---|---:|---:|---:|---:|---:|---:|
| 14:35 | 2,757 | 1,304 | 1,726 | 900 | 73 | 555 |
| 16:19 | 1,981 | 742 | 1,055 | 700 | 41 | 362 |
| 17:19 | 2,895 | 1,231 | 1,718 | 1,014 | 92 | 588 |

The reserve graph recovers meaningful same-slot order, but many events remain isolated. Exact reserve continuity is still the bottleneck for trustworthy exit labels.

## Conclusions

1. No positive dynamic strategy has been established.
2. The frozen screen has zero continuous-chain TPs across these three sessions.
3. The all-mint first-buy-after-wait diagnostic is strongly negative on its resolved subset, with 0–1 TP and 23–62 SL depending on slippage.
4. Organic expansion and exhaustion account for most resolved losses; the single low-slippage whale TP is not robust to higher slippage.
5. The model abstains on every snapshot because the evidence does not support positive conservative utility.
6. The unresolved rate and reserve-chain fragmentation prevent strong claims about total expectancy. Do not count unresolved cases as wins, losses, or zero-return exits.

## Next research priority

Do not loosen the screen or tune weights against these same three sessions. The next step is to improve missing-event and reserve-transition recovery, then freeze the model and evaluate on a genuinely later untouched session. In parallel, compare fixed, session-adaptive, coin-regime and hierarchical policies on identical entry/exit labels. Keep the first-10-second boundary, exact reserve-chain exit requirement, fees, slippage sensitivity, and abstention rule intact.

No live trading or additional Helius collection is warranted from these results.


## Follow-on model correction after this run

The archived walk-forward above used the v0.5 expert utility, which kept unresolved outcomes separate but did not yet subtract an explicit unresolved-path risk cost. A follow-on code revision adds a Beta-smoothed unresolved/time-path probability and an explicit gap-risk penalty to expert utility. It does not relabel unresolved paths as losses. That correction was added after run 51617638163, so the numerical results above do not include it; a new walk-forward is required before comparing its effect.


## Gap-risk-aware utility rerun

A second run used the updated expert utility, which now estimates the probability of an unresolved/time path with a Beta-smoothed prior and subtracts an explicit gap-risk penalty (default equal to the nominal SL amount). Unresolved outcomes remain a separate state; they are not relabelled as losses.

- Workflow run: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51618279231
- Artifact: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51618279231/artifacts/17781636157
- Artifact ID: 17781636157
- Evaluator commit: 000f91b8dd83926f59f57de4174e0977b062b241
- Workflow summary commit: 7e55435ecc7bd526f9c2a93eb75319bea3410268

The rerun produced the same 19,070 snapshots and zero paper candidates at all four slippage levels. This is expected: the earlier utility was already non-positive or uncalibrated, and the explicit gap penalty can only make the unresolved-path treatment more conservative.

At 2.0% slippage, the Beta-smoothed unresolved-path estimates after all labels were observed were approximately:
- Organic expansion: 88.2% unresolved/time path probability (260 unresolved, 34 SL).
- Exhaustion: 86.0% (97 unresolved, 15 SL).
- Whale impulse: 98.5% (191 unresolved, 2 SL).
- Coordinated accumulation: 93.5% (28 unresolved, 1 SL).
- Distribution: 95.3% (40 unresolved, 1 SL).
- Second wave: 80.0% (7 unresolved, 1 SL).

These are small-sample, model-based uncertainty estimates, not calibrated real-world execution probabilities. They reinforce the central point: reserve-chain exit evidence is too sparse to support positive conservative utility.

Validation after the gap-risk implementation: [run 51618279232](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51618279232), 35 unit tests passed.
